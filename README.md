# Steam Auto OBS

**Start a Steam game on Linux and OBS opens by itself, already showing the game. You only press Start Recording.**

A small background service notices when Steam starts a game and opens OBS with a ready-made scene. The scene uses
[obs-vkcapture](https://github.com/nowrep/obs-vkcapture), which takes the picture straight from the game: no window
picker, no notifications, no desktop.

> **This runs on Linux only.** It does not run on Windows or macOS.

Made for the [Late Saves](https://www.youtube.com/@latesaves) YouTube channel.

## Requirements

- Linux with systemd and a graphical desktop. Developed on Fedora with KDE Plasma (Wayland).
- Steam for Linux, the native package. Flatpak Steam is not supported.
- OBS Studio (Flatpak or native), opened at least once. Only the Flatpak version has been tested.
- Python 3.
- obs-vkcapture, both the part for games and the OBS plugin. On Fedora with OBS from Flathub:

```sh
sudo dnf install obs-studio-plugin-vkcapture-hook-libs.x86_64 obs-studio-plugin-vkcapture-hook-libs.i686
flatpak install flathub com.obsproject.Studio.Plugin.OBSVkCapture
```

## Install

Close OBS, then:

```sh
git clone https://github.com/latesaves/steam-auto-obs.git
cd steam-auto-obs
./install.sh
```

Close Steam completely and open it again **from the application menu**. Keep the folder: the service runs from it.

`install.sh` adds three things, all for your user only:

- an OBS scene collection called **Game Recording**; your other collections and profiles are not changed
- a copy of Steam's menu entry that turns game capture on (`OBS_VKCAPTURE=1`)
- the `steam-auto-obs` systemd user service

`./uninstall.sh` removes the last two. Delete the scene collection from OBS if you no longer want it.

## Good to know

- OBS stays open when the game closes, so a recording is never interrupted.
- If OBS is already open, nothing happens. Switch to the scene collection **Game Recording** yourself.
- OBS remembers the last collection used. To go back to yours, use the *Scene Collection* menu.
- Recording uses your current OBS profile: folder, quality and format.
- **Skip a game:** put its app id (the number in its store page address) in `~/.config/steam-auto-obs/config.json`:

  ```json
  {"skip": [1145350, 1551360]}
  ```

- **Don't load the capture layer into a game**, for example an online game with strict anti-cheat: set its launch
  options to `DISABLE_OBS_VKCAPTURE=1 %command%`.

## Troubleshooting

- **OBS opens but the picture is black:** make sure Steam was started from the application menu after installing.
  Only games that use Vulkan can be captured; that includes nearly every Windows game running through Proton.
- **OBS doesn't open:** check `journalctl --user -u steam-auto-obs`.

## License

[MIT](LICENSE). Not affiliated with Valve, Steam or OBS.
