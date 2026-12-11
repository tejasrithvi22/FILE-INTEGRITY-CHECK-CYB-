# Prompts to reuse in IBM Bob

If you already have this project folder, you do not need to rebuild it: copy the folder (or push it
to GitHub), open it in Bob under any account and use **Prompt B**. That costs far fewer Bobcoins and
keeps the exact same code. Use Prompt A only to generate the project again from nothing.

## My original request
> Give me the full stack project in the topic of "File Integrity Monitoring Dashboard" which solves
> the problem that alerts and checks the files and changed system files go unnoticed. Key feature to
> build in bob: Upload files, store SHA-256 baseline, re-check and flag modified files, timelines.
> The project must be high level for final year project. Give me the project with professional format
> of UI interface in IBM BOB software.

## Prompt A: build from scratch (Agent mode, one phase at a time)

Paste this first:

```
Build "FileSentinel", a File Integrity Monitoring Dashboard for my final year project.
Problem: changes to system files go unnoticed.
Stack: Python FastAPI + SQLite backend, React + Vite frontend, pytest.

Features:
1. First-run admin setup, JWT login, admin and read-only viewer roles, login throttling.
2. Upload files, store a SHA-256 baseline and a trusted copy.
3. Monitor server folders (restricted to allowed roots, no symlinks); detect modified,
   deleted and new files.
4. Manual and scheduled re-checks; compare a newly uploaded copy; accept a change as the new baseline.
5. Alerts with severity (critical-file flag), mark as reviewed, optional webhook.
6. Timeline stored as a hash-chained audit log with a "verify" action.
7. Line-by-line diff for text files, CSV export, 14-day alert chart.

UI: professional and responsive. Dark navy sidebar, light content, IBM Plex fonts. Pages:
Overview, Files (with detail drawer showing baseline and current hash in blocks, differences
highlighted), Folders, Alerts, Timeline, Settings.

Security: PBKDF2 passwords, parameterised SQL, random names for stored uploads, upload size limit,
CSV formula escaping.

Work in phases and stop after each so I can test: (1) backend and tests, (2) frontend,
(3) demo script, start scripts and README. Start with phase 1. Keep explanations short.
```

Then, after testing each phase: `Phase 1 works. Do phase 2.` and later `Do phase 3.`

If Bobcoins run out midway, copy the folder, open it with the other account and send:

```
Read PROMPT.md and the existing code. Tell me which phases and features in Prompt A are finished,
then continue with the next unfinished one. Do not rewrite working code.
```

## Prompt B: continue with this finished project

```
/init
```
(Skip if AGENTS.md is already present.) Then:

```
Read AGENTS.md. Explain how a modified file is detected, from the scan to the alert on screen,
naming the functions involved.
```

## Feature extensions (good for showing your own work)
- `Add email alerts over SMTP, configured by environment variables, with tests.`
- `Add real-time detection with the watchdog library, keeping scheduled scans as a fallback.`
- `Add a downloadable PDF integrity report.`
- `Sign the audit log head with a key stored outside the database, and verify it.`
