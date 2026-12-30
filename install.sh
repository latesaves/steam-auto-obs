#!/bin/sh
# Sets up Steam Auto OBS for this user (runs from this folder). Safe to run again.
set -e
dir=$(cd "$(dirname "$0")" && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
marker="# Added by steam-auto-obs"

if [ ! -e /usr/share/vulkan/implicit_layer.d/obs_vkcapture_64.json ]; then
    echo "The game capture layer is missing. Install obs-vkcapture first; see the README." >&2
    exit 1
fi

/usr/bin/python3 "$dir/steam_auto_obs.py" setup

# A copy of Steam's menu entry that lets OBS capture games.
if [ -e "$apps/steam.desktop" ] && ! grep -qF "$marker" "$apps/steam.desktop"; then
    echo "You already have your own $apps/steam.desktop, so it was not changed." >&2
    echo "Add 'env OBS_VKCAPTURE=1' after 'Exec=' in it yourself." >&2
else
    mkdir -p "$apps"
    { echo "$marker"; sed 's|^Exec=|Exec=env OBS_VKCAPTURE=1 |' /usr/share/applications/steam.desktop; } \
        > "$apps/steam.desktop"
fi

mkdir -p "$units"
cat > "$units/steam-auto-obs.service" <<END
[Unit]
Description=Open OBS when a Steam game starts
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 "$dir/steam_auto_obs.py" watch
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
END
systemctl --user daemon-reload
systemctl --user enable --quiet steam-auto-obs.service
systemctl --user restart steam-auto-obs.service
echo "Done. Close Steam completely and open it again from the application menu."
