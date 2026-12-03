# Installing Pear Shell v6

## 1. Bash installer (recommended)

```bash
git clone https://github.com/nave433-blip/Linux-Pear-Gnome-GUI.git
cd Linux-Pear-Gnome-GUI
./install.sh                 # auto-detect backend (or --backend cosmic|gnome)
pear-shell                   # layer-shell backend; GNOME uses the extension
```

Installs to `~/.local/pear-shell`, launcher at `~/.local/bin/pear-shell`,
autostart at `~/.config/autostart/pear-shell.desktop`. User-level only;
the installer never uses sudo and never modifies your compositor's own
panel/dock configuration. Dependencies (distro packages):

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1
```

## 2. curl installer

```bash
curl -fsSL https://raw.githubusercontent.com/nave433-blip/Linux-Pear-Gnome-GUI/main/curl-install.sh | bash
```

This repo is public, so the one-liner works unauthenticated.

## 3. Homebrew (Linuxbrew)

The formula lives in `Formula/linux-pear-gnome-gui.rb`. Homebrew
installs formulae from taps, so you need this repo (or a copy of the
formula) in a tap Homebrew can read:

```bash
brew tap nave433-blip/linux-pear-gnome-gui https://github.com/nave433-blip/Linux-Pear-Gnome-GUI
brew install --HEAD linux-pear-gnome-gui
```

Constraints:

- **Head-only**: no tagged release tarball exists yet, hence `--HEAD`.
- The repo is public, so the tap clone and formula git URL work
  unauthenticated.
- **System bindings**: GTK3/gtk-layer-shell GI typelibs come from your
  distro (`apt` line above), not from Homebrew.
- Homebrew does not set up autostart; add the desktop entry from
  `data/pear-shell.desktop` yourself if wanted.

## Uninstall

```bash
./uninstall.sh
```

## Notes

- Layer-shell backend requires a Wayland compositor with layer-shell
  (COSMIC, Sway, Hyprland, etc.). On GNOME Shell (45–49) the installer
  installs the native extension backend instead — see
  `docs/DUAL_BACKEND.md`.
- Optional integrations light up when present: NetworkManager,
  BlueZ, PipeWire/PulseAudio (`pactl`), MPRIS (`playerctl`), mako
  notifications, NVIDIA GPU stats, local Ollama.
