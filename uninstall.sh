#!/bin/sh
# Removes what install.sh added. The OBS scene collection is kept.
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
systemctl --user disable --now --quiet steam-auto-obs.service
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/steam-auto-obs.service"
systemctl --user daemon-reload
if grep -qsF "# Added by steam-auto-obs" "$apps/steam.desktop"; then rm "$apps/steam.desktop"; fi
echo "Removed. Restart Steam to turn game capture off."
