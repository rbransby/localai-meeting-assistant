import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil
import pygetwindow as gw
from obsws_python import ReqClient


CONFIG_PATH = Path("config.local.json")


def load_config():
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def now_label():
    return datetime.now().strftime("%Y-%m-%d %H-%M-%S")


def get_obs_client(config):
    obs = config["obs"]
    return ReqClient(
        host=obs["host"],
        port=obs["port"],
        password=obs["password"],
        timeout=5
    )


def process_is_running(process_names):
    wanted = {p.lower() for p in process_names}

    for proc in psutil.process_iter(["name"]):
        name = (proc.info.get("name") or "").lower()
        if name in wanted:
            return True

    return False


def teams_window_suggests_meeting(keywords=None):
    titles = gw.getAllTitles()

    normal_teams_sections = {
        "activity",
        "chat",
        "calendar",
        "teams",
        "teams and channels",
        "calls",
        "files",
        "onedrive",
        "apps",
        "help",
        "settings",
        "people",
        "communities",
    }

    for title in titles:
        raw = title.strip()
        lower = raw.lower()

        if not raw:
            continue

        # Only consider actual Teams windows.
        if not lower.endswith("| microsoft teams"):
            continue

        # Teams titles appear like:
        # "<section or meeting name> | <org/account> | <email> | Microsoft Teams"
        first_segment = lower.split("|")[0].strip()

        if first_segment in normal_teams_sections:
            continue

        # At this point we have a Teams window that is not Calendar/Chat/etc.
        # Treat it as a likely meeting/call window.
        print(f"[{now_label()}] Likely meeting window detected: {raw}")
        return True

    return False


def is_probably_in_teams_meeting(config):
    return teams_window_suggests_meeting()


def obs_recording_active(client):
    status = client.get_record_status()
    return bool(status.output_active)


def start_recording(client):
    if not obs_recording_active(client):
        client.start_record()
        print(f"[{now_label()}] OBS recording started")


def stop_recording(client):
    if obs_recording_active(client):
        result = client.stop_record()
        print(f"[{now_label()}] OBS recording stopped")
        return getattr(result, "output_path", None)

    return None


def latest_recording(recordings_dir):
    directory = Path(recordings_dir)
    files = []

    for extension in ("*.mkv", "*.mp4", "*.mov", "*.webm"):
        files.extend(directory.glob(extension))

    if not files:
        return None

    return max(files, key=lambda p: p.stat().st_mtime)


def wait_until_file_stable(path: Path, stable_seconds=10, timeout_seconds=300):
    start = time.time()
    last_size = -1
    stable_since = None

    while time.time() - start < timeout_seconds:
        if not path.exists():
            time.sleep(1)
            continue

        size = path.stat().st_size

        if size == last_size:
            if stable_since is None:
                stable_since = time.time()

            if time.time() - stable_since >= stable_seconds:
                return True
        else:
            stable_since = None
            last_size = size

        time.sleep(1)

    return False


def ingest_recording(config, recording_path: Path):
    paths = config["paths"]
    python_exe = paths["python_exe"]
    script = paths["process_meeting_script"]

    title = f"Teams Meeting {now_label()}"

    print(f"[{now_label()}] Waiting for recording file to settle: {recording_path}")
    wait_until_file_stable(recording_path)

    print(f"[{now_label()}] Ingesting recording: {recording_path}")

    subprocess.run(
        [
            python_exe,
            script,
            str(recording_path),
            "--title",
            title
        ],
        check=False
    )


def main():
    config = load_config()

    recordings_dir = Path(config["paths"]["recordings_dir"])
    recordings_dir.mkdir(parents=True, exist_ok=True)

    minimum_meeting_seconds = config["teams"]["minimum_meeting_seconds"]
    stop_grace_seconds = config["teams"]["stop_grace_seconds"]

    print("Connecting to OBS websocket...")
    client = get_obs_client(config)
    print("Connected to OBS.")

    print("Watching for Teams meetings...")
    print("Leave this window open.")

    recording = False
    meeting_started_at = None
    last_seen_in_meeting_at = None
    recording_path_from_obs = None

    while True:
        try:
            in_meeting = is_probably_in_teams_meeting(config)
            current_time = time.time()

            if in_meeting:
                last_seen_in_meeting_at = current_time

                if not recording:
                    meeting_started_at = current_time
                    recording_path_from_obs = None
                    start_recording(client)
                    recording = True

            if recording:
                seconds_since_seen = (
                    current_time - last_seen_in_meeting_at
                    if last_seen_in_meeting_at
                    else 999999
                )

                if seconds_since_seen >= stop_grace_seconds:
                    meeting_duration = (
                        current_time - meeting_started_at
                        if meeting_started_at
                        else 0
                    )

                    recording_path_from_obs = stop_recording(client)
                    recording = False

                    if meeting_duration < minimum_meeting_seconds:
                        print(f"[{now_label()}] Ignoring short recording under {minimum_meeting_seconds}s")
                    else:
                        if recording_path_from_obs:
                            recording_path = Path(recording_path_from_obs)
                        else:
                            recording_path = latest_recording(recordings_dir)

                        if recording_path:
                            ingest_recording(config, recording_path)
                        else:
                            print(f"[{now_label()}] No recording file found.")

            time.sleep(5)

        except KeyboardInterrupt:
            print("Stopping watcher.")
            break

        except Exception as ex:
            print(f"[{now_label()}] Error: {ex}")
            time.sleep(10)


if __name__ == "__main__":
    main()