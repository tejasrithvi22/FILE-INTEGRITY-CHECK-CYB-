# FileSentinel: File Integrity Monitoring Dashboard

Final year project. Detects modified, deleted and newly added files by comparing SHA-256 hashes
with trusted baselines, raises alerts and keeps a tamper-evident timeline.

## Stack and layout
- `backend/app/` FastAPI + SQLite (standard `sqlite3`, no ORM)
  - `main.py` routes and scheduler, `engine.py` hashing/scans/alerts,
    `db.py` schema and hash-chained event log, `security.py` auth, `config.py` env settings
- `backend/tests/` pytest
- `frontend/src/` React 18+ with Vite; no UI or chart library; hash routing in `App.jsx`
- `scripts/demo.py` creates and tampers sample files; `watched/` is the default monitored root

## Commands
- Run app: `start.bat` (Windows) or `./start.sh`, then http://127.0.0.1:8000
- Tests: `cd backend && pip install -r requirements-dev.txt && python -m pytest`
- UI development: `cd frontend && npm install && npm run dev` (API must be running)
- After UI changes: `npm run build` (the API serves `frontend/dist`)

## Rules that must stay true
- Every state change is written with `db.log_event` so the timeline and hash chain stay complete.
- Never edit or delete rows in `events`.
- Alert only when a file's status or hash changes, never on every scan.
- Monitored folders must stay inside `FIM_WATCH_ROOTS`; never follow symlinks.
- Changing data requires the admin role; viewers are read-only.
- Use parameterised SQL only.
- Add or update a test for any change in detection behaviour.
