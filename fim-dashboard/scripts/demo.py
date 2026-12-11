"""Demo helper.  python scripts/demo.py create   -> make sample "system" files
                 python scripts/demo.py tamper   -> change one, delete one, add one"""
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parents[1] / "watched" / "demo-server"

SAMPLES = {
    "etc/hosts": "127.0.0.1 localhost\n10.0.0.5 payroll.internal\n",
    "etc/ssh_config": "Port 22\nPermitRootLogin no\nPasswordAuthentication no\n",
    "app/config.ini": "[server]\ndebug = false\nadmin_email = ops@example.com\n",
    "app/backup.sh": "#!/bin/sh\ntar czf /backups/app.tgz /srv/app\n",
}


def create() -> None:
    for name, text in SAMPLES.items():
        path = DEMO / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, newline="\n")
    print(f"Sample files created. In the app, monitor this folder:\n{DEMO}")


def tamper() -> None:
    if not DEMO.exists():
        sys.exit("Run 'python scripts/demo.py create' first.")
    (DEMO / "etc/ssh_config").write_text(
        "Port 22\nPermitRootLogin yes\nPasswordAuthentication yes\n", newline="\n")
    (DEMO / "app/backup.sh").unlink(missing_ok=True)
    (DEMO / "app/update.sh").write_text("#!/bin/sh\necho unexpected script\n", newline="\n")
    print("Changed etc/ssh_config, deleted app/backup.sh, added app/update.sh.")


if __name__ == "__main__":
    actions = {"create": create, "tamper": tamper}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        sys.exit(__doc__)
    actions[sys.argv[1]]()
