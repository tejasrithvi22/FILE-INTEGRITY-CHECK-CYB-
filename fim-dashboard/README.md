# FileSentinel: File Integrity Monitoring Dashboard

Changes to important files often go unnoticed. FileSentinel records a SHA-256 baseline for each
file, re-checks it on a schedule, flags anything modified, deleted or newly added, and keeps a
tamper-evident timeline of what happened.

## Run it (needs Python 3.10+)
1. In IBM Bob: **File > Open Folder** and choose `fim-dashboard`.
2. Open a terminal (**Terminal > New Terminal**).
   - Windows (PowerShell): `.\start.bat`
   - macOS / Linux: `sh start.sh`
3. Open http://127.0.0.1:8000 and create the admin account.

Node.js is only needed if you change the UI (it is already built in `frontend/dist`).

## 3-minute demo
1. `python scripts/demo.py create` (use `python3` on macOS / Linux)
2. **Folders**: paste the path the script printed, then **Monitor folder**.
3. **Files**: upload any text file and mark it critical.
4. `python scripts/demo.py tamper`
5. **Overview > Scan all files** (or wait for the automatic scan).
6. Open `etc/ssh_config` to see the differing hash blocks and the changed lines.
7. **Alerts**: mark one reviewed. **Timeline > Verify audit log**.

## Monitoring real system files
Set the allowed locations before starting, for example in PowerShell:

    $env:FIM_WATCH_ROOTS="C:\Windows\System32\drivers\etc"; .\start.bat

or on Linux: `FIM_WATCH_ROOTS=/etc sh start.sh`. Unreadable files are logged, not changed.
The app keeps copies of small files in `data/` for diffs, so protect that folder.

| Variable | Default | Purpose |
|---|---|---|
| `FIM_WATCH_ROOTS` | `./watched` | Folders that may be monitored |
| `FIM_DATA_DIR` | `./data` | Database and stored copies |
| `FIM_MAX_UPLOAD_MB` | `25` | Upload size limit |
| `FIM_WEBHOOK_URL` | empty | POST each alert here (Slack-style `text` field) |
| `FIM_SECRET` | generated | JWT signing key |

## Tests
    cd backend
    pip install -r requirements-dev.txt
    python -m pytest

API documentation: http://127.0.0.1:8000/docs
