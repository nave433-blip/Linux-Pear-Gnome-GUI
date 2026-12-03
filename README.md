# Linux Pear GNOME GUI — Pear Shell v6

A liquid-glass desktop shell for Linux Wayland: pear menu panel,
Finder-style menus, workspace numbers, a control-center +
notifications panel, an Open Windows panel, an Applications grid, and
a magnifying glass dock. Dark violet glass with purple/orange accents.
Original implementation and artwork (the pear mark is original, not an
Apple logo).

Dual backend (see `docs/DUAL_BACKEND.md`): GTK3 + gtk-layer-shell on
COSMIC/Sway/Hyprland and other layer-shell compositors, and a native
GNOME Shell extension (GNOME 45–49) on GNOME, which does not expose
layer-shell to third-party clients. `./install.sh` auto-detects;
`--backend cosmic|gnome` forces one. It does **not** replace your
compositor or window manager.

## Requirements

- Python 3.10+
- PyGObject with GTK 3 (`python3-gi`, `gir1.2-gtk-3.0` on Debian/Ubuntu/Pop!_OS)
- gtk-layer-shell GObject introspection (`gir1.2-gtklayershell-0.1`)
- Optional, used when present: `nmcli`, `bluetoothctl`, `pactl`,
  `playerctl`, `makoctl`, `nvidia-smi`, a local Ollama

Debian/Ubuntu/Pop!_OS:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1
```

## Install

From a checkout of this repo:

```bash
./install.sh            # user-level install + autostart entry
./install.sh --no-autostart
pear-shell              # launch (needs a Wayland session)
```

Or via the curl installer:

```bash
curl -fsSL https://raw.githubusercontent.com/nave433-blip/Linux-Pear-Gnome-GUI/main/curl-install.sh | bash
```

Homebrew (Linuxbrew) formula: `Formula/linux-pear-gnome-gui.rb` —
see `docs/INSTALL.md` for tap instructions and constraints.

## Uninstall

```bash
./uninstall.sh
```

Removes `~/.local/pear-shell`, the `pear-shell` launcher, and the
autostart entry. Nothing else on your system is touched.

## Public repo

This repository is public, so the `curl … | bash` one-liner and
unauthenticated Homebrew tap installs work as-is.

## Configuration

- `PEAR_SHELL_HEALTH_URL` — optional local service health endpoint
  shown in the telemetry HUD (unset = not configured).

## Layout

- `pear_shell.py` — layer-shell backend (top bar, dock, panels)
- `gnome-extension/` — native GNOME Shell extension backend
- `pear_backends.py` — desktop detection / backend selection
- `pear_telemetry.py` — read-only system telemetry (stdlib only)
- `shell/exact_hud.py` — HUD backends (CPU/RAM/net/toggles/notifications)
- `assets/pear-mark.svg` — original pear artwork
- `theme/` — glass theme CSS
- `tests/` — stdlib unit tests (`python3 -m unittest discover tests`)

## License

All rights reserved. Public visibility is for access/install;
no license to copy, modify, or redistribute is granted.
