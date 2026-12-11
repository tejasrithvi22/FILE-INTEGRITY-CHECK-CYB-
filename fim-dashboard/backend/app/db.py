"""SQLite access plus the tamper-evident (hash-chained) event log."""
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone

from . import config

LOCK = threading.RLock()  # one writer at a time: API requests and the scheduler share the connection
_conn: sqlite3.Connection | None = None
GENESIS = "0" * 64

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','viewer')), created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS folders(
  id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, added_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS files(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, path TEXT NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('upload','folder')), folder_id INTEGER,
  baseline_hash TEXT NOT NULL, current_hash TEXT, size INTEGER NOT NULL,
  status TEXT NOT NULL, critical INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, baseline_at TEXT NOT NULL, last_checked TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, type TEXT NOT NULL,
  file_id INTEGER, file_name TEXT, actor TEXT NOT NULL, detail TEXT NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS alerts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, file_id INTEGER, file_name TEXT NOT NULL,
  kind TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL,
  acknowledged_by TEXT, acknowledged_at TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> None:
    global _conn
    config.ensure_dirs()
    _conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _conn.executescript(SCHEMA)
    _conn.execute("INSERT OR IGNORE INTO settings VALUES('scan_interval','60')")
    _conn.commit()


def close() -> None:
    global _conn
    if _conn:
        _conn.close()
        _conn = None


def query(sql: str, args: tuple = ()) -> list[dict]:
    with LOCK:
        return [dict(r) for r in _conn.execute(sql, args).fetchall()]


def one(sql: str, args: tuple = ()) -> dict | None:
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql: str, args: tuple = ()) -> int:
    with LOCK:
        cur = _conn.execute(sql, args)
        _conn.commit()
        return cur.lastrowid


def _digest(prev: str, ts: str, type_: str, file_id, file_name, actor: str, detail: str) -> str:
    payload = json.dumps([prev, ts, type_, file_id, file_name, actor, detail])
    return hashlib.sha256(payload.encode()).hexdigest()


def log_event(type_: str, detail: str, actor: str = "system", file_id=None, file_name=None) -> None:
    with LOCK:
        last = one("SELECT hash FROM events ORDER BY id DESC LIMIT 1")
        prev = last["hash"] if last else GENESIS
        ts = now()
        digest = _digest(prev, ts, type_, file_id, file_name, actor, detail)
        execute(
            "INSERT INTO events(ts,type,file_id,file_name,actor,detail,prev_hash,hash) VALUES(?,?,?,?,?,?,?,?)",
            (ts, type_, file_id, file_name, actor, detail, prev, digest),
        )


def verify_chain() -> dict:
    """Recompute every link. An edited or removed row breaks the chain at that point."""
    prev, count = GENESIS, 0
    for e in query("SELECT * FROM events ORDER BY id"):
        expected = _digest(prev, e["ts"], e["type"], e["file_id"], e["file_name"], e["actor"], e["detail"])
        if e["prev_hash"] != prev or e["hash"] != expected:
            return {"valid": False, "checked": count, "broken_at": e["id"], "head": prev}
        prev, count = e["hash"], count + 1
    return {"valid": True, "checked": count, "broken_at": None, "head": prev}
