"""REST API. Run from the backend folder:  uvicorn app.main:app --port 8000"""
import asyncio
import csv
import io
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, db, engine, security
from .security import admin, current_user


async def scheduler():
    while True:
        await asyncio.sleep(2)
        try:
            interval = int(db.one("SELECT value FROM settings WHERE key='scan_interval'")["value"])
            last = db.one("SELECT value FROM settings WHERE key='last_scan'")
            due = not last or (datetime.now(timezone.utc) -
                               datetime.fromisoformat(last["value"])).total_seconds() >= interval
            if interval and due:
                await asyncio.to_thread(engine.scan_all)
        except Exception as exc:  # keep monitoring even if one cycle fails
            print(f"Scheduled scan failed: {exc}")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.connect()
    for root in config.WATCH_ROOTS:
        if root.is_relative_to(config.PROJECT_ROOT):
            root.mkdir(parents=True, exist_ok=True)
    task = asyncio.create_task(scheduler())
    yield
    task.cancel()
    db.close()


app = FastAPI(title="File Integrity Monitoring API", version="1.0.0", lifespan=lifespan)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)


class NewUser(Credentials):
    role: str = Field(pattern="^(admin|viewer)$")


class FolderIn(BaseModel):
    path: str = Field(min_length=1)


class SettingsIn(BaseModel):
    scan_interval: int = Field(ge=0, le=86400)


class CriticalIn(BaseModel):
    critical: bool


def get_file(file_id: int) -> dict:
    f = db.one("SELECT * FROM files WHERE id=?", (file_id,))
    if not f:
        raise HTTPException(404, "File not found.")
    return f


def session(user: dict) -> dict:
    return {"token": security.make_token(user), "username": user["username"], "role": user["role"]}


def create_user(username: str, password: str, role: str) -> None:
    if db.one("SELECT 1 FROM users WHERE username=?", (username,)):
        raise HTTPException(409, "That username is already taken.")
    db.execute("INSERT INTO users(username,password,role,created_at) VALUES(?,?,?,?)",
               (username, security.hash_password(password), role, db.now()))


# ---------- accounts ----------
@app.get("/api/setup")
def setup_status():
    return {"needed": db.one("SELECT 1 FROM users") is None}


@app.post("/api/setup")
def setup(body: Credentials):
    with db.LOCK:
        if db.one("SELECT 1 FROM users"):
            raise HTTPException(409, "Setup is already complete.")
        create_user(body.username, body.password, "admin")
        db.log_event("account", "First admin account created", body.username)
    return session({"username": body.username, "role": "admin"})


@app.post("/api/login")
def login(body: Credentials):
    security.throttle(body.username)
    user = db.one("SELECT * FROM users WHERE username=?", (body.username,))
    if not user or not security.check_password(body.password, user["password"]):
        security.record_failure(body.username)
        db.log_event("login_failed", "Failed sign-in attempt", body.username)
        raise HTTPException(401, "Wrong username or password.")
    security.clear_failures(body.username)
    return session(user)


@app.get("/api/users")
def users(_=Depends(admin)):
    return db.query("SELECT id,username,role,created_at FROM users ORDER BY id")


@app.post("/api/users", status_code=201)
def add_user(body: NewUser, user=Depends(admin)):
    create_user(body.username, body.password, body.role)
    db.log_event("account", f"Added {body.role} account {body.username}", user["username"])
    return {"ok": True}


# ---------- files ----------
@app.get("/api/files")
def list_files(_=Depends(current_user)):
    return db.query(
        "SELECT * FROM files ORDER BY CASE status WHEN 'modified' THEN 0 WHEN 'missing' THEN 1 "
        "WHEN 'unreadable' THEN 2 WHEN 'new' THEN 3 ELSE 4 END, critical DESC, name")


def save_upload(upload: UploadFile, target: Path) -> None:
    size = 0
    temp = target.with_suffix(".part")
    with open(temp, "wb") as out:
        while chunk := upload.file.read(65536):
            size += len(chunk)
            if size > config.MAX_UPLOAD_BYTES:
                out.close()
                temp.unlink()
                raise HTTPException(413, f"{upload.filename} is larger than the upload limit.")
            out.write(chunk)
    temp.replace(target)


@app.post("/api/files", status_code=201)
def upload_files(files: list[UploadFile] = File(...), critical: bool = Form(False), user=Depends(admin)):
    created = []
    for upload in files:
        # The client's file name is only a label; the file on disk gets a random name.
        name = PurePosixPath((upload.filename or "file").replace("\\", "/")).name or "file"
        target = config.VAULT_DIR / uuid.uuid4().hex
        save_upload(upload, target)
        file_id = engine.register(target, name, "upload", user["username"], critical=critical)
        created.append(get_file(file_id))
    return created


@app.get("/api/files/{file_id}")
def file_detail(file_id: int, user=Depends(current_user)):
    f = get_file(file_id)
    return {
        **f,
        "events": db.query("SELECT * FROM events WHERE file_id=? ORDER BY id DESC LIMIT 50", (file_id,)),
        # File contents are sensitive, so only admins get the line-by-line diff.
        "diff": engine.diff(f) if user["role"] == "admin" and f["status"] == "modified" else None,
    }


@app.post("/api/files/{file_id}/check")
def check_file(file_id: int, user=Depends(admin)):
    get_file(file_id)
    return engine.check(file_id, user["username"])


@app.post("/api/files/{file_id}/version")
def upload_version(file_id: int, file: UploadFile = File(...), user=Depends(admin)):
    """Upload the latest copy of a file and compare it with the stored baseline."""
    f = get_file(file_id)
    if f["source"] != "upload":
        raise HTTPException(400, "Folder files are read from disk. Use Check now instead.")
    save_upload(file, Path(f["path"]))
    db.log_event("version", "New copy uploaded for comparison", user["username"], file_id, f["name"])
    return engine.check(file_id, user["username"])


@app.post("/api/files/{file_id}/accept")
def accept_file(file_id: int, user=Depends(admin)):
    get_file(file_id)
    try:
        return engine.accept(file_id, user["username"])
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.patch("/api/files/{file_id}")
def set_critical(file_id: int, body: CriticalIn, user=Depends(admin)):
    f = get_file(file_id)
    db.execute("UPDATE files SET critical=? WHERE id=?", (int(body.critical), file_id))
    db.log_event("priority", "Marked critical" if body.critical else "Removed critical mark",
                 user["username"], file_id, f["name"])
    return get_file(file_id)


def forget(f: dict) -> None:
    if f["source"] == "upload":
        Path(f["path"]).unlink(missing_ok=True)
    engine.baseline_copy(f["id"]).unlink(missing_ok=True)
    db.execute("DELETE FROM files WHERE id=?", (f["id"],))


@app.delete("/api/files/{file_id}", status_code=204)
def delete_file(file_id: int, user=Depends(admin)):
    f = get_file(file_id)
    if f["source"] == "folder":
        raise HTTPException(400, "Remove the folder to stop monitoring its files.")
    with db.LOCK:
        forget(f)
        db.log_event("removed", f"Stopped monitoring {f['name']}", user["username"], file_id, f["name"])


# ---------- monitored folders ----------
@app.get("/api/folders")
def folders(_=Depends(current_user)):
    return {
        "roots": [str(r) for r in config.WATCH_ROOTS],
        "folders": db.query("SELECT d.*, COUNT(f.id) files, "
                            "COALESCE(SUM(f.status!='intact'),0) issues FROM folders d "
                            "LEFT JOIN files f ON f.folder_id=d.id GROUP BY d.id ORDER BY d.id"),
    }


@app.post("/api/folders", status_code=201)
def create_folder(body: FolderIn, user=Depends(admin)):
    path = Path(body.path).expanduser()
    if not path.is_absolute():
        path = config.WATCH_ROOTS[0] / path
    path = path.resolve()
    if not any(path == r or path.is_relative_to(r) for r in config.WATCH_ROOTS):
        raise HTTPException(400, "That folder is outside the allowed locations (FIM_WATCH_ROOTS).")
    if path.is_relative_to(config.DATA_DIR) or config.DATA_DIR.is_relative_to(path):
        raise HTTPException(400, "The application's own data folder cannot be monitored.")
    if not path.is_dir():
        raise HTTPException(400, "That folder does not exist on the server.")
    for other in db.query("SELECT path FROM folders"):
        o = Path(other["path"])
        if path.is_relative_to(o) or o.is_relative_to(path):
            raise HTTPException(409, "That folder overlaps one that is already monitored.")
    folder_id, count = engine.add_folder(path, user["username"])
    return {"id": folder_id, "files": count}


@app.delete("/api/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: int, user=Depends(admin)):
    folder = db.one("SELECT * FROM folders WHERE id=?", (folder_id,))
    if not folder:
        raise HTTPException(404, "Folder not found.")
    with db.LOCK:
        for f in db.query("SELECT * FROM files WHERE folder_id=?", (folder_id,)):
            forget(f)
        db.execute("DELETE FROM folders WHERE id=?", (folder_id,))
        db.log_event("folder_removed", f"Stopped monitoring {folder['path']}", user["username"])


# ---------- scans, alerts, timeline ----------
@app.post("/api/scan")
def scan(user=Depends(admin)):
    return engine.scan_all(user["username"])


@app.get("/api/alerts")
def alerts(_=Depends(current_user)):
    return db.query("SELECT * FROM alerts ORDER BY acknowledged_at IS NOT NULL, id DESC LIMIT 500")


@app.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, user=Depends(admin)):
    a = db.one("SELECT * FROM alerts WHERE id=?", (alert_id,))
    if not a:
        raise HTTPException(404, "Alert not found.")
    if not a["acknowledged_at"]:
        db.execute("UPDATE alerts SET acknowledged_by=?,acknowledged_at=? WHERE id=?",
                   (user["username"], db.now(), alert_id))
        db.log_event("acknowledged", f"Reviewed alert: {a['message']}", user["username"],
                     a["file_id"], a["file_name"])
    return {"ok": True}


@app.get("/api/timeline")
def timeline(type: str = "", limit: int = 200, _=Depends(current_user)):
    limit = max(1, min(limit, 1000))
    if type:
        return db.query("SELECT * FROM events WHERE type=? ORDER BY id DESC LIMIT ?", (type, limit))
    return db.query("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))


@app.get("/api/audit/verify")
def audit_verify(_=Depends(current_user)):
    return db.verify_chain()


@app.get("/api/stats")
def stats(_=Depends(current_user)):
    counts = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) n FROM files GROUP BY status")}
    today = datetime.now(timezone.utc).date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
    per_day = {r["d"]: r["n"] for r in db.query(
        "SELECT substr(ts,1,10) d, COUNT(*) n FROM alerts GROUP BY d")}
    last = db.one("SELECT value FROM settings WHERE key='last_scan'")
    return {
        "total": sum(counts.values()),
        "counts": counts,
        "open_alerts": db.one("SELECT COUNT(*) n FROM alerts WHERE acknowledged_at IS NULL")["n"],
        "last_scan": last["value"] if last else None,
        "activity": [{"day": d, "alerts": per_day.get(d, 0)} for d in days],
    }


@app.get("/api/settings")
def get_settings(_=Depends(current_user)):
    return {"scan_interval": int(db.one("SELECT value FROM settings WHERE key='scan_interval'")["value"])}


@app.put("/api/settings")
def put_settings(body: SettingsIn, user=Depends(admin)):
    db.execute("UPDATE settings SET value=? WHERE key='scan_interval'", (str(body.scan_interval),))
    db.log_event("settings", f"Automatic scan interval set to {body.scan_interval}s", user["username"])
    return body


def to_csv(rows: list[dict], columns: list[str], filename: str) -> Response:
    def safe(value):  # stop spreadsheet programs treating a file name as a formula
        text = "" if value is None else str(value)
        return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    writer.writerows([safe(r[c]) for c in columns] for r in rows)
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/export/files")
def export_files(_=Depends(current_user)):
    return to_csv(db.query("SELECT * FROM files ORDER BY name"),
                  ["name", "source", "status", "critical", "baseline_hash", "current_hash", "last_checked"],
                  "integrity-report.csv")


@app.get("/api/export/timeline")
def export_timeline(_=Depends(current_user)):
    return to_csv(db.query("SELECT * FROM events ORDER BY id"),
                  ["id", "ts", "type", "file_name", "actor", "detail", "hash"], "audit-timeline.csv")


# Serve the built React app (frontend/dist). Must be mounted after the API routes.
DIST = config.PROJECT_ROOT / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
