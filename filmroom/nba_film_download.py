"""PowerShell entry point for the existing filmroom downloader."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOM = Path(__file__).resolve().parent
SCRIPT = ROOM / "download.py"
REQUIREMENTS = ROOM / "requirements.txt"


def run(*args, capture=False):
    return subprocess.run(
        [sys.executable, "-X", "utf8", *args], cwd=ROOM.parent,
        stdout=subprocess.PIPE if capture else None, encoding="utf-8", check=True,
    ).stdout


def observe(folder, previous):
    deadline = time.monotonic() + 90
    while True:
        output = run(SCRIPT, "status", folder.name, capture=True)
        data, _, running = output.rstrip().rpartition("\n")
        snapshot = json.loads(data) if data.startswith("{") else {}
        fresh = snapshot and snapshot.get("time") != previous
        if running != "running=True" or fresh or time.monotonic() >= deadline:
            break
        time.sleep(2)

    print(output.rstrip())
    errors = folder / "download-errors.log"
    print("download-errors.log:", ("nonempty" if errors.stat().st_size else "empty")
          if errors.exists() else "missing")
    if not fresh:
        print("No new progress recorded. Any previous snapshot may be stale.")
    elif not snapshot.get("total_bytes"):
        print("Total size unknown.")
    elif running == "running=True":
        remaining = snapshot["total_bytes"] - snapshot["downloaded_bytes"]
        if remaining > shutil.disk_usage(folder).free:
            run(SCRIPT, "stop", folder.name)
            raise SystemExit("Insufficient disk space. Stop requested.")
    if running != "running=True" and snapshot.get("state") != "completed":
        raise SystemExit("Download is not running. Check the game logs.")


def main():
    parser = argparse.ArgumentParser(prog="nba-film-download")
    parser.add_argument("magnet", help="Single-quoted magnet link")
    parser.add_argument("--dry-run", action="store_true", help="Preview without starting")
    args = parser.parse_args()
    for path in (SCRIPT, REQUIREMENTS):
        if not path.is_file():
            parser.error(f"Missing {path}")
    if importlib.util.find_spec("libtorrent") is None:
        run("-m", "pip", "install", "--user", "-r", REQUIREMENTS)
    run("-c", "import libtorrent as lt; print('libtorrent', lt.version)")
    free = shutil.disk_usage(ROOM).free
    print(f"Free space: {free / 2**30:.2f} GiB", flush=True)
    start = (SCRIPT, "start", args.magnet)
    preview = run(*start, "--dry-run", capture=True)
    fields = dict(line.split("=", 1) for line in preview.splitlines())
    folder = Path(fields["game_folder"])
    if folder.resolve().parent != ROOM or not fields.get("info_hash"):
        parser.error("Invalid download destination or hash")
    print(preview.rstrip(), flush=True)
    if args.dry_run:
        return
    if not free:
        parser.error("No free disk space")
    status = folder / "status.json"
    previous = json.loads(status.read_text(encoding="utf-8")).get("time") if status.exists() else None
    run(*start)
    print("Checking background progress (up to 90 seconds)...", flush=True)
    observe(folder, previous)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"ERROR: {error}")
