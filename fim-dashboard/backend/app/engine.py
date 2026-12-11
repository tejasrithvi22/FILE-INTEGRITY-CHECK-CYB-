"""The integrity engine: hashing, baselines, comparison, folder scans and alerting."""
import difflib
import hashlib
import json
import os
import shutil
import threading
import urllib.request
from pathlib import Path

from . import config, db


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def baseline_copy(file_id: int) -> Path:
    return config.BASELINE_DIR / str(file_id)


def snapshot(file_id: int, path: Path, source: str) -> None:
    """Keep a trusted copy so a later change can be shown line by line."""
    target = baseline_copy(file_id)
    target.unlink(missing_ok=True)
    if source == "upload" or path.stat().st_size <= config.MAX_SNAPSHOT_BYTES:
        shutil.copyfile(path, target)


def register(path: Path, name: str, source: str, actor: str, folder_id=None,
             critical: bool = False, status: str = "intact") -> int:
    digest, ts = sha256_file(path), db.now()
    file_id = db.execute(
        "INSERT INTO files(name,path,source,folder_id,baseline_hash,current_hash,size,status,critical,"
        "created_at,baseline_at,last_checked) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (name, str(path), source, folder_id, digest, digest, path.stat().st_size, status,
         int(critical), ts, ts, ts),
    )
    snapshot(file_id, path, source)
    db.log_event("baseline", f"Baseline recorded {digest[:16]}", actor, file_id, name)
    return file_id


def _notify(alert: dict) -> None:
    if not config.WEBHOOK_URL:
        return

    def send():
        try:
            body = json.dumps({"text": f"[{alert['severity'].upper()}] {alert['message']}", **alert})
            req = urllib.request.Request(config.WEBHOOK_URL, body.encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).close()
        except Exception as exc:  # a broken webhook must never stop monitoring
            print(f"Webhook failed: {exc}")

    threading.Thread(target=send, daemon=True).start()


def raise_alert(f: dict, kind: str, message: str) -> None:
    severity = "critical" if f["critical"] else ("medium" if kind == "new" else "high")
    db.execute(
        "INSERT INTO alerts(ts,file_id,file_name,kind,severity,message) VALUES(?,?,?,?,?,?)",
        (db.now(), f["id"], f["name"], kind, severity, message),
    )
    _notify({"file": f["name"], "kind": kind, "severity": severity, "message": message})


def check(file_id: int, actor: str = "scheduler") -> dict:
    """Re-hash one file and compare it with its baseline. Alerts only when something changes."""
    with db.LOCK:
        f = db.one("SELECT * FROM files WHERE id=?", (file_id,))
        path = Path(f["path"])
        digest, size = None, f["size"]
        try:
            if path.is_symlink() or not path.is_file():
                status = "missing"
            else:
                digest, size = sha256_file(path), path.stat().st_size
                status = "intact" if digest == f["baseline_hash"] else "modified"
        except OSError:
            status = "unreadable"
        # A newly discovered file stays "new" until an admin approves it.
        if f["status"] == "new" and status == "intact":
            status = "new"

        changed = status != f["status"] or digest != f["current_hash"]
        db.execute("UPDATE files SET status=?,current_hash=?,size=?,last_checked=? WHERE id=?",
                   (status, digest, size, db.now(), file_id))
        if changed:
            if status in ("modified", "missing", "unreadable"):
                text = {"modified": "content no longer matches its baseline",
                        "missing": "was deleted, moved or replaced by a link",
                        "unreadable": "can no longer be read"}[status]
                message = f"{f['name']} {text}"
                db.log_event(status, message, actor, file_id, f["name"])
                raise_alert(f, status, message)
            elif status == "intact":
                db.log_event("restored", f"{f['name']} matches its baseline again", actor,
                             file_id, f["name"])
        return db.one("SELECT * FROM files WHERE id=?", (file_id,))


def walk(root: Path):
    count = 0
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(names):
            path = Path(base) / name
            if path.is_symlink() or not path.is_file():
                continue
            yield path
            count += 1
            if count >= config.MAX_FILES_PER_FOLDER:
                return


def add_folder(path: Path, actor: str) -> tuple[int, int]:
    with db.LOCK:
        folder_id = db.execute("INSERT INTO folders(path,added_at) VALUES(?,?)", (str(path), db.now()))
        count = 0
        for file in walk(path):
            try:
                register(file, file.relative_to(path).as_posix(), "folder", actor, folder_id)
                count += 1
            except OSError:
                db.log_event("unreadable", f"Could not read {file} while adding the folder", actor)
        db.log_event("folder_added", f"Monitoring {path} ({count} files)", actor)
        return folder_id, count


def discover(actor: str) -> int:
    """Find files that appeared inside monitored folders since the last scan."""
    found = 0
    for folder in db.query("SELECT * FROM folders"):
        root = Path(folder["path"])
        known = {r["path"] for r in db.query("SELECT path FROM files WHERE folder_id=?", (folder["id"],))}
        for file in walk(root) if root.is_dir() else []:
            if str(file) in known:
                continue
            try:
                name = file.relative_to(root).as_posix()
                file_id = register(file, name, "folder", actor, folder["id"], status="new")
            except OSError:
                continue
            f = db.one("SELECT * FROM files WHERE id=?", (file_id,))
            message = f"{name} appeared in a monitored folder"
            db.log_event("new", message, actor, file_id, name)
            raise_alert(f, "new", message)
            found += 1
    return found


def scan_all(actor: str = "scheduler") -> dict:
    with db.LOCK:
        for row in db.query("SELECT id FROM files"):
            check(row["id"], actor)
        discover(actor)
        counts = {r["status"]: r["n"] for r in
                  db.query("SELECT status, COUNT(*) n FROM files GROUP BY status")}
        total = sum(counts.values())
        summary = ", ".join(f"{n} {s}" for s, n in sorted(counts.items())) or "no files"
        # Quiet scheduled scans are not logged, so the timeline stays readable.
        if actor != "scheduler":
            db.log_event("scan", f"Checked {total} files: {summary}", actor)
        db.execute("INSERT OR REPLACE INTO settings VALUES('last_scan',?)", (db.now(),))
        return {"total": total, "counts": counts}


def accept(file_id: int, actor: str) -> dict:
    """Approve the current content as the new trusted baseline."""
    with db.LOCK:
        f = check(file_id, actor)
        if f["status"] in ("missing", "unreadable"):
            raise ValueError("The file cannot be read, so it cannot become the baseline.")
        old, ts = f["baseline_hash"], db.now()
        snapshot(file_id, Path(f["path"]), f["source"])
        db.execute("UPDATE files SET baseline_hash=current_hash,status='intact',baseline_at=? WHERE id=?",
                   (ts, file_id))
        db.log_event("accepted", f"New baseline {f['current_hash'][:16]} replaces {old[:16]}",
                     actor, file_id, f["name"])
        return db.one("SELECT * FROM files WHERE id=?", (file_id,))


def _text(path: Path) -> list[str] | None:
    try:
        if path.stat().st_size > config.MAX_SNAPSHOT_BYTES:
            return None
        data = path.read_bytes()
        return None if b"\x00" in data else data.decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def diff(f: dict) -> list[str] | None:
    before, after = _text(baseline_copy(f["id"])), _text(Path(f["path"]))
    if before is None or after is None:
        return None
    return list(difflib.unified_diff(before, after, "baseline", "current", lineterm=""))[:500]
