# Project report notes

## Abstract
FileSentinel is a web-based File Integrity Monitoring system. It computes SHA-256 baselines for
uploaded files and server folders, detects modification, deletion and creation, alerts the
administrator, shows what changed and records every action in a hash-chained audit log.

## Problem statement
Unauthorised or accidental changes to configuration and system files can stay unnoticed until they
cause an outage or a breach. Manual checking does not scale.

## Objectives
Establish trusted baselines; detect changes automatically; prioritise by severity; provide evidence
(hashes, diff, timeline); protect the monitoring record itself.

## Architecture
    React dashboard --HTTPS/JSON + JWT--> FastAPI --> Integrity engine --> monitored files
                                             |              |
                                          SQLite       alerts / webhook
                                   (files, alerts, hash-chained events)

## Detection algorithm
1. Read the file in 64 KB chunks and compute SHA-256.
2. Missing path or symlink: `missing`. Read error: `unreadable`.
3. Digest equals baseline: `intact`, otherwise `modified`.
4. Paths not seen before in a monitored folder: `new`.
5. Log and alert only on a transition, which prevents repeated alerts.

Cost per scan is proportional to the total bytes monitored.

## Audit chain
`hash(n) = SHA-256(hash(n-1), time, type, file, actor, detail)`. Editing or removing a middle entry
breaks verification at that point.

## Database
users, folders, files, events, alerts, settings (see `backend/app/db.py`).

## Testing
Automated tests cover baseline correctness, modification/accept flow, folder detection without
duplicate alerts, path restriction, audit tampering and role enforcement.

## Limitations (state these honestly)
- Polling: a change reverted between two scans is not seen.
- Someone with full control of the server could rewrite the database and the whole chain, or
  truncate the newest entries. Storing the chain head elsewhere would address this.
- It reports that a file changed, not which operating system user changed it.
- Designed for a single server; served over HTTP on localhost. Use HTTPS to expose it.

## Future work
Real-time OS file events, remote agents, email alerts, signed audit heads, PDF reports.

## Likely viva questions
- **Why SHA-256 and not MD5 or SHA-1?** Practical collision attacks exist for both older ones.
- **Hashing or encryption?** Hashing is one-way and verifies integrity; it does not hide content.
- **Why not compare modification times?** Timestamps can be forged; content hashes reflect the bytes.
- **How are passwords stored?** PBKDF2-HMAC-SHA256 with a random salt and 600,000 iterations.
- **Is the audit log a blockchain?** No. It is a single-writer hash chain with no consensus.
- **How do you stop path traversal?** Uploads get random names; folders are resolved and must lie
  inside the allowed roots; symlinks are skipped.
