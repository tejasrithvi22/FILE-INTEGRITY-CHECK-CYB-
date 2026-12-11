import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("FIM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("FIM_WATCH_ROOTS", str(tmp_path / "watched"))
    (tmp_path / "watched").mkdir()
    from app import config, main
    importlib.reload(config)  # pick up the temporary folders
    importlib.reload(main)
    with TestClient(main.app) as client:
        token = client.post("/api/setup", json={"username": "admin", "password": "Passw0rd!"}).json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        client.put("/api/settings", json={"scan_interval": 0})
        yield client, tmp_path / "watched"


def upload(client, name="notes.txt", body=b"hello\n"):
    return client.post("/api/files", files={"files": (name, body)}).json()[0]


def test_upload_stores_sha256_baseline(ctx):
    client, _ = ctx
    f = upload(client)
    assert f["status"] == "intact"
    assert f["baseline_hash"] == "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"


def test_modified_copy_is_flagged_then_accepted(ctx):
    client, _ = ctx
    f = upload(client)
    changed = client.post(f"/api/files/{f['id']}/version", files={"file": ("notes.txt", b"hacked\n")}).json()
    assert changed["status"] == "modified"
    assert "+hacked" in client.get(f"/api/files/{f['id']}").json()["diff"]
    assert client.get("/api/alerts").json()[0]["kind"] == "modified"
    assert client.post(f"/api/files/{f['id']}/accept").json()["status"] == "intact"


def test_folder_scan_finds_modified_missing_and_new(ctx):
    client, watched = ctx
    (watched / "a.conf").write_text("a=1\n")
    (watched / "b.conf").write_text("b=1\n")
    assert client.post("/api/folders", json={"path": str(watched)}).json()["files"] == 2
    (watched / "a.conf").write_text("a=2\n")
    (watched / "b.conf").unlink()
    (watched / "c.sh").write_text("echo hi\n")
    counts = client.post("/api/scan").json()["counts"]
    assert counts == {"modified": 1, "missing": 1, "new": 1}
    client.post("/api/scan")  # a second scan must not duplicate alerts
    assert len(client.get("/api/alerts").json()) == 3


def test_folder_outside_allowed_root_is_rejected(ctx):
    client, watched = ctx
    assert client.post("/api/folders", json={"path": str(watched.parent)}).status_code == 400


def test_edited_audit_log_is_detected(ctx):
    client, _ = ctx
    upload(client)
    assert client.get("/api/audit/verify").json()["valid"]
    from app import db
    db.execute("UPDATE events SET detail='nothing happened' WHERE id=2")
    result = client.get("/api/audit/verify").json()
    assert not result["valid"] and result["broken_at"] == 2


def test_viewer_cannot_change_anything_and_anonymous_is_refused(ctx):
    client, _ = ctx
    f = upload(client)
    client.post("/api/users", json={"username": "viewer", "password": "Passw0rd!", "role": "viewer"})
    token = client.post("/api/login", json={"username": "viewer", "password": "Passw0rd!"}).json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    assert client.post(f"/api/files/{f['id']}/accept").status_code == 403
    assert client.get("/api/files").status_code == 200
    del client.headers["Authorization"]
    assert client.get("/api/files").status_code == 401
