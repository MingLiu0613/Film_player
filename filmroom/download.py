"""Download one NBA game per folder with libtorrent."""

from __future__ import annotations

import argparse
import base64
import json
import msvcrt
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import libtorrent as lt

ROOT = Path(__file__).resolve().parent
TRACKERS = (
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.stealth.si:80/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://open.demonii.com:1337/announce",
    "udp://exodus.desync.com:6969/announce",
    "https://bt.t-ru.org/ann?magnet",
    "https://tracker.opentrackr.org:443/announce",
)
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10))}
STOPPING = False


def clean_name(value: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", value)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name or name.upper() in RESERVED:
        raise ValueError("A valid game name is required")
    return name[:140].rstrip(" .")


def magnet_details(uri: str, override: str | None = None) -> tuple[str, str]:
    parsed = urlsplit(uri)
    if parsed.scheme != "magnet":
        raise ValueError("Expected a magnet link")
    query = parse_qs(parsed.query)
    hashes = [item[9:] for item in query.get("xt", [])
              if item.lower().startswith("urn:btih:")]
    if not hashes or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[A-Z2-7a-z2-7]{32})", hashes[0]):
        raise ValueError("Magnet link needs a valid BitTorrent info hash")
    info_hash = (
        base64.b32decode(hashes[0].upper()).hex()
        if len(hashes[0]) == 32
        else hashes[0].lower()
    )
    if override:
        return info_hash, clean_name(override)
    display = query.get("dn", [""])[0]
    matchup = next((part.strip() for part in display.split("/") if "@" in part), "")
    matchup = re.sub(r"\s*\[.*$", "", matchup).strip()
    if not matchup:
        raise ValueError("Could not find a game name in dn; pass --name")
    date_match = re.search(r"\b(\d{2})\.(\d{2})\.(\d{4})\b", display)
    if date_match:
        day, month, year = map(int, date_match.groups())
        date = datetime(year, month, day).strftime("%Y-%m-%d")
        matchup = f"{date} {matchup}"
    return info_hash, clean_name(matchup)


def game_path(name: str) -> Path:
    folder = ROOT / clean_name(name)
    if folder.resolve().parent != ROOT.resolve():
        raise ValueError(f"Game folder must be directly inside {ROOT.name}")
    return folder


def write_json(path: Path, data: dict) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def lock_file(path: Path):
    lock = path.open("a+b")
    lock.seek(0, os.SEEK_END)
    if lock.tell() == 0:
        lock.write(b"0")
        lock.flush()
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        return None
    return lock


def is_running(folder: Path) -> bool:
    if not folder.exists():
        return False
    lock = lock_file(folder / ".download.lock")
    if lock is None:
        return True
    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    lock.close()
    return False


def log(message: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}", flush=True)


def status_snapshot(status, state: str | None = None) -> dict:
    finished = state in {"stopped", "completed", "error"}
    return {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "state": state or str(status.state),
        "downloaded_bytes": status.total_wanted_done,
        "total_bytes": status.total_wanted,
        "progress_percent": round(status.progress * 100, 2),
        "peers": 0 if finished else status.num_peers,
        "seeds": 0 if finished else status.num_seeds,
        "download_kib_s": 0.0 if finished else round(status.download_rate / 1024, 1),
    }


def save_resume(alert: lt.save_resume_data_alert, folder: Path) -> None:
    resume = folder / "libtorrent.fastresume"
    temporary = folder / "libtorrent.fastresume.tmp"
    data = lt.write_resume_data_buf(alert.params)
    temporary.write_bytes(data)
    os.replace(temporary, resume)
    log(f"resume_saved bytes={len(data)}")


def handle_signal(_signal, _frame) -> None:
    global STOPPING
    STOPPING = True


class DownloadRetry:
    """Refresh peer discovery on startup and when wanted bytes stall."""

    def __init__(self):
        self.stage = None
        self.best_done = 0

    def check(self, torrent, status, now):
        stage = str(status.state)
        if status.paused or stage not in ("downloading_metadata", "downloading"):
            self.stage = None
            return
        done = status.total_wanted_done if status.has_metadata else 0
        # Ignore duplicate traffic and temporary drops during piece verification.
        if stage != self.stage or done > self.best_done:
            self.stage = stage
            self.best_done = done
            self.delay = 300 if done else 90
            self.deadline = now + self.delay
            self.attempt = 0
        if now < self.deadline:
            return
        self.attempt += 1
        torrent.force_reannounce()
        if not status.has_metadata or not torrent.torrent_file().priv():
            torrent.force_dht_announce()
        self.delay = min(self.delay * 2, 900)
        self.deadline = now + self.delay
        event = "stall_retry" if self.best_done else "startup_retry"
        log(f"{event} stage={stage} downloaded={done} attempt={self.attempt} next_seconds={self.delay}")


def run_worker(folder: Path) -> int:
    folder = folder.resolve()
    if folder.parent != ROOT.resolve():
        raise ValueError(f"Game folder must be directly inside {ROOT.name}")
    lock = lock_file(folder / ".download.lock")
    if lock is None:
        log("ERROR this game is already downloading")
        return 2
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    resume = folder / "libtorrent.fastresume"
    if resume.exists():
        try:
            params = lt.read_resume_data(resume.read_bytes())
        except Exception as exc:
            log(f"resume_read_error={exc}; checking existing data")
            params = lt.parse_magnet_uri(task["magnet"])
        else:
            if str(params.info_hashes.v1).lower() != task["info_hash"]:
                raise ValueError("resume data belongs to a different torrent")
            log("loaded_libtorrent_resume")
    else:
        params = lt.parse_magnet_uri(task["magnet"])
        log("starting_magnet")
    params.save_path = str(folder)
    params.storage_mode = lt.storage_mode_t.storage_mode_sparse
    params.trackers = list(dict.fromkeys(list(params.trackers) + list(TRACKERS)))
    session = lt.session({
        "announce_to_all_trackers": True,
        "announce_to_all_tiers": True,
        "alert_mask": lt.alert.category_t.all_categories,
        "download_rate_limit": 0,
        "upload_rate_limit": 0,
    })
    torrent = session.add_torrent(params)
    retry = DownloadRetry()
    log(f"started libtorrent={lt.version} info_hash={task['info_hash']}")
    last_report = 0.0
    last_save = time.monotonic()
    pending_save = False
    result = "stopped"
    try:
        while not STOPPING and not (folder / ".stop.request").exists():
            for alert in session.pop_alerts():
                if isinstance(alert, lt.save_resume_data_alert):
                    save_resume(alert, folder)
                    pending_save = False
                elif isinstance(alert, lt.save_resume_data_failed_alert):
                    log(f"resume_save_error={alert.message()}")
                    pending_save = False
                elif isinstance(alert, (lt.torrent_error_alert, lt.file_error_alert)):
                    log(f"ERROR {alert.message()}")
            status = torrent.status()
            now = time.monotonic()
            interval = 60 if status.has_metadata else 15
            if now - last_report >= interval:
                snapshot = status_snapshot(status)
                write_json(folder / "status.json", snapshot)
                log(
                    f"state={snapshot['state']} downloaded={snapshot['downloaded_bytes']}/"
                    f"{snapshot['total_bytes']} progress={snapshot['progress_percent']:.2f}%"
                    f" peers={snapshot['peers']} seeds={snapshot['seeds']}"
                    f" down={snapshot['download_kib_s']:.1f}KiB/s"
                )
                last_report = now
            if status.error:
                log(f"ERROR torrent_status={status.error}")
                result = "error"
                break
            if status.is_seeding:
                log("download_complete")
                result = "completed"
                break
            retry.check(torrent, status, now)
            if status.has_metadata and now - last_save >= 120 and not pending_save:
                torrent.save_resume_data(lt.save_resume_flags_t.save_info_dict)
                pending_save = True
                last_save = now
            time.sleep(1)
        if torrent.is_valid() and torrent.status().has_metadata:
            torrent.save_resume_data(
                lt.save_resume_flags_t.save_info_dict
                | lt.save_resume_flags_t.flush_disk_cache
            )
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                saved = False
                for alert in session.pop_alerts():
                    if isinstance(alert, lt.save_resume_data_alert):
                        save_resume(alert, folder)
                        saved = True
                    elif isinstance(alert, lt.save_resume_data_failed_alert):
                        log(f"resume_save_error={alert.message()}")
                        saved = True
                if saved:
                    break
                time.sleep(0.2)
        write_json(folder / "status.json", status_snapshot(torrent.status(), result))
        log(result)
        return 0 if result != "error" else 1
    finally:
        msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        lock.close()


def start(uri: str, name: str | None, dry_run: bool) -> int:
    info_hash, game_name = magnet_details(uri, name)
    lt.parse_magnet_uri(uri)
    folder = game_path(game_name)
    task_file = folder / "task.json"
    if task_file.exists():
        existing = json.loads(task_file.read_text(encoding="utf-8"))
        if existing["info_hash"] != info_hash:
            raise ValueError("This game folder belongs to a different torrent")
    elif folder.exists() and any(folder.iterdir()):
        raise ValueError("Game folder is not empty and has no task.json")
    if dry_run:
        print(f"game_folder={folder}")
        print(f"info_hash={info_hash}")
        return 0
    folder.mkdir(exist_ok=True)
    if is_running(folder):
        print(f"already_running={folder}")
        return 0
    if not task_file.exists():
        write_json(task_file, {"info_hash": info_hash, "magnet": uri, "game_name": game_name})
    (folder / ".stop.request").unlink(missing_ok=True)
    env = os.environ.copy()
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
                "http_proxy", "https_proxy", "all_proxy"):
        env.pop(key, None)
    with (folder / "download.log").open("a", encoding="utf-8") as output, \
            (folder / "download-errors.log").open("a", encoding="utf-8") as errors:
        process = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "_run", str(folder)],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=errors,
            creationflags=subprocess.CREATE_NO_WINDOW,
            close_fds=True,
            env=env,
        )
    time.sleep(1)
    if process.poll() is not None:
        raise RuntimeError(f"libtorrent exited immediately; see {folder / 'download-errors.log'}")
    print(f"started_pid={process.pid}")
    print(f"game_folder={folder}")
    print(f"progress_log={folder / 'download.log'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Download NBA magnet links into {ROOT.name}")
    commands = parser.add_subparsers(dest="command", required=True)
    start_parser = commands.add_parser("start", help="start or resume a game download")
    start_parser.add_argument("magnet")
    start_parser.add_argument("--name", help="game folder name; otherwise derived from magnet dn")
    start_parser.add_argument("--dry-run", action="store_true", help="show destination without writing")
    status_parser = commands.add_parser("status", help="show the latest recorded progress")
    status_parser.add_argument("name", help="game folder name")
    stop_parser = commands.add_parser("stop", help="request a graceful stop")
    stop_parser.add_argument("name", help="game folder name")
    worker_parser = commands.add_parser("_run", help=argparse.SUPPRESS)
    worker_parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "start":
            return start(args.magnet, args.name, args.dry_run)
        if args.command == "_run":
            return run_worker(args.folder)
        folder = game_path(args.name)
        if not folder.exists():
            raise ValueError(f"Game folder does not exist: {folder}")
        if args.command == "status":
            status_file = folder / "status.json"
            if status_file.exists():
                print(status_file.read_text(encoding="utf-8"))
            else:
                print("No progress recorded yet")
            print(f"running={is_running(folder)}")
            return 0
        if not is_running(folder):
            print("already_stopped")
            return 0
        (folder / ".stop.request").write_text("stop\n", encoding="utf-8")
        print(f"stop_requested={folder}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
