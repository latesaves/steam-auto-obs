#!/usr/bin/env python3
"""Open OBS, ready to record the game, whenever Steam starts one.

    steam_auto_obs.py watch    wait for games (run by the systemd service)
    steam_auto_obs.py setup    create the OBS scene collection
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

COLLECTION = "Game Recording"
FLATPAK = "com.obsproject.Studio"
CONFIG = (Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
          / "steam-auto-obs/config.json")
INTERVAL = 2  # seconds
PROC = Path("/proc")


# ---------- watching ----------

def processes(name):
    """Folders in /proc of the live processes with this name."""
    found = []
    for folder in PROC.glob("[0-9]*"):
        try:
            if (folder / "comm").read_text().strip() != name:
                continue
            state = (folder / "stat").read_text().rpartition(")")[2].split()[0]
        except (OSError, IndexError):
            continue
        if state not in "ZX":
            found.append(folder)
    return found


def running_games():
    """{app id: /proc folder} of the games Steam is running."""
    games = {}
    for folder in processes("reaper"):
        try:
            arguments = (folder / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if b"SteamLaunch" in arguments:
            for argument in arguments:
                match = re.fullmatch(rb"AppId=(\d+)", argument)
                if match and match[1] != b"0":
                    games[match[1].decode()] = folder
                    break
    return games


def capture_enabled(folder):
    try:
        return b"OBS_VKCAPTURE=1" in (folder / "environ").read_bytes().split(b"\0")
    except OSError:
        return True  # can't tell, so don't bother the user


def skipped():
    """App ids that should not open OBS. Read each time, so edits apply at once."""
    try:
        return {str(a) for a in json.loads(CONFIG.read_text("utf-8")).get("skip", [])}
    except FileNotFoundError:
        return set()
    except (OSError, ValueError, AttributeError, TypeError) as e:
        print(f"Ignoring {CONFIG}: {e}", flush=True)
        return set()


def obs_command():
    if (obs_folder() or Path()).is_relative_to(Path.home() / ".var/app") or not shutil.which("obs"):
        return ["flatpak", "run", FLATPAK]
    return ["obs"]


def open_obs():
    # Its own systemd unit: stopping or updating the watcher must never end a recording.
    subprocess.run(["systemd-run", "--user", "--collect", "--quiet",
                    f"--unit=steam-auto-obs-window-{int(time.time())}",
                    *obs_command(), "--collection", COLLECTION], check=True)


def notify(text):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Steam Auto OBS", "Steam Auto OBS", text], check=False)


def watch():
    seen = set(running_games())  # don't react to a game that was already running
    print("Waiting for games.", flush=True)
    while True:
        time.sleep(INTERVAL)
        games = running_games()
        new = games.keys() - seen
        seen = set(games)
        new -= skipped() if new else set()
        if not new:
            continue
        print(f"Started: {', '.join(sorted(new))}", flush=True)
        if not all(capture_enabled(games[a]) for a in new):
            notify("This game can't be captured, because Steam was started without game capture. "
                   "Close Steam and open it again from the application menu.")
        if processes("obs"):
            print("OBS is already open.", flush=True)
            continue
        try:
            open_obs()
        except (OSError, subprocess.CalledProcessError) as e:
            print(f"Could not open OBS: {e}", flush=True)
            notify("Could not open OBS.")


# ---------- setup ----------

def obs_folder():
    """OBS's settings folder, or None if OBS has never been opened."""
    for folder in (Path.home() / f".var/app/{FLATPAK}/config/obs-studio",
                   Path.home() / ".config/obs-studio"):
        if (folder / "basic/scenes").is_dir():
            return folder
    return None


def audio(name, kind):
    return {"name": name, "uuid": str(uuid.uuid4()), "id": kind, "versioned_id": kind,
            "settings": {"device_id": "default"}, "mixers": 255, "volume": 1.0, "enabled": True}


def make_collection(width, height):
    """A scene collection with one scene: the running game, fitted to the canvas."""
    source, ratio = str(uuid.uuid4()), 2 * width / height
    return {
        "name": COLLECTION, "version": 2, "resolution": {"x": width, "y": height},
        "current_scene": "Game", "current_program_scene": "Game",
        "scene_order": [{"name": "Game"}],
        "DesktopAudioDevice1": audio("Desktop Audio", "pulse_output_capture"),
        "AuxAudioDevice1": audio("Mic/Aux", "pulse_input_capture"),
        "sources": [
            {"name": "Game Capture", "uuid": source, "id": "vkcapture-source",
             "versioned_id": "vkcapture-source", "settings": {"show_cursor": True}, "enabled": True},
            {"name": "Game", "uuid": str(uuid.uuid4()), "id": "scene", "versioned_id": "scene",
             "enabled": True, "settings": {"id_counter": 1, "custom_size": False, "items": [{
                 "name": "Game Capture", "source_uuid": source, "id": 1, "visible": True,
                 "locked": True, "align": 5, "rot": 0.0,
                 "scale_ref": {"x": float(width), "y": float(height)},
                 "pos": {"x": 0.0, "y": 0.0}, "pos_rel": {"x": -ratio / 2, "y": -1.0},
                 "scale": {"x": 1.0, "y": 1.0}, "scale_rel": {"x": 1.0, "y": 1.0},
                 "bounds_type": 2, "bounds_align": 0,
                 "bounds": {"x": float(width), "y": float(height)},
                 "bounds_rel": {"x": ratio, "y": 2.0}}]}},
        ],
    }


def canvas(folder):
    """Canvas size of the OBS profile in use."""
    profile = "Untitled"
    for name in ("user.ini", "global.ini"):
        try:
            match = re.search(r"^ProfileDir=(.+)$", (folder / name).read_text("utf-8-sig"), re.M)
        except OSError:
            continue
        if match:
            profile = match[1].strip()
            break
    try:
        text = (folder / "basic/profiles" / profile / "basic.ini").read_text("utf-8-sig")
        return tuple(int(re.search(rf"^{key}=(\d+)", text, re.M)[1]) for key in ("BaseCX", "BaseCY"))
    except (OSError, TypeError):
        return 1920, 1080


def setup():
    folder = obs_folder()
    if not folder:
        sys.exit("OBS settings not found. Open OBS once, close it, and run this again.")
    file = folder / "basic/scenes" / f"{COLLECTION.replace(' ', '_')}.json"
    if file.exists():
        print(f"Kept the existing OBS scene collection “{COLLECTION}”.")
        return
    if processes("obs"):
        sys.exit("Close OBS and run this again.")
    file.write_text(json.dumps(make_collection(*canvas(folder)), indent=4), "utf-8")
    print(f"Created the OBS scene collection “{COLLECTION}”.")


if __name__ == "__main__":
    commands = {"watch": watch, "setup": setup}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    try:
        commands[sys.argv[1]]()
    except KeyboardInterrupt:
        pass
