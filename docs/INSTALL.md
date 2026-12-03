# Installing Pear Shell v6

## 1. Bash installer (recommended)

```bash
git clone https://github.com/nave433-blip/Linux-Pear-Gnome-GUI.git
cd Linux-Pear-Gnome-GUI
./install.sh                 # or ./install.sh --no-autostart
pear-shell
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

**Private-repo constraint:** raw GitHub URLs and unauthenticated
tarball downloads do not work for private repositories. While this
repo is private, either clone it with your own auth (option 1) or run
`GITHUB_TOKEN=<token> ./curl-install.sh`. The one-liner starts working
as-is if/when the repo is made public.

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
- **Private repo**: the tap clone and the formula's git URL need your
  GitHub authentication; unauthenticated `brew install` requires the
  repo to be public.
- **System bindings**: GTK3/gtk-layer-shell GI typelibs come from your
  distro (`apt` line above), not from Homebrew.
- Homebrew does not set up autostart; add the desktop entry from
  `data/pear-shell.desktop` yourself if wanted.

## Uninstall

```bash
./uninstall.sh
```

## Notes

- Requires a Wayland session whose compositor supports layer-shell
  (COSMIC, Sway, Hyprland, etc.). Plain GNOME Shell does not expose
  layer-shell to third-party clients, so Pear Shell cannot draw its
  surfaces there without a compositor that supports the protocol.
- Optional integrations light up when present: NetworkManager,
  BlueZ, PipeWire/PulseAudio (`pactl`), MPRIS (`playerctl`), mako
  notifications, NVIDIA GPU stats, local Ollama.
