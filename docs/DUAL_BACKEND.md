# Pear Shell dual backend

One product, two native backends. Desktop detection
(`pear_backends.py`, `pear-shell --detect-backend`) picks the right
one; `PEAR_SHELL_BACKEND=layer-shell|gnome-extension` overrides.

| | Layer-shell backend | GNOME backend |
|---|---|---|
| Code | `pear_shell.py` (GTK3 + gtk-layer-shell) | `gnome-extension/pear-shell@linux-pear-gnome-gui/` (GJS ESM) |
| Desktops | COSMIC, Sway, Hyprland, other layer-shell compositors | GNOME Shell 45–49 (Wayland or Xorg session) |
| Why | Compositor exposes layer-shell surfaces | GNOME does **not** expose layer-shell to third-party clients, so the shell must be a native extension |
| Install | `./install.sh --backend cosmic` | `./install.sh --backend gnome` |
| Glass | Translucent rgba | Translucent rgba — GNOME has no public blur-behind API for extensions; no fake blur is claimed |

## GNOME backend features

- **Pear menu** (panel left): searchable launcher over the GNOME app
  registry (`Shell.AppSystem`), All Applications / Overview, Files,
  Terminal, Settings, Lock, About.
- **Workspace indicators**: live from `global.workspace_manager`,
  click to switch.
- **Open Windows**: real window enumeration
  (`Meta.TabList.NORMAL`), live `Clutter.Clone` previews with
  title-only fallback, click to activate.
- **Dock**: GNOME favorites + running apps, running dots,
  hover magnification (1.35×/1.15× neighbors), tooltips,
  primary-monitor positioning (configurable index), recomputed on
  `monitors-changed`, hidden under fullscreen via chrome tracking.
- **Quick Settings / notifications**: opens GNOME's native
  `quickSettings` and `dateMenu` status areas; if a future GNOME
  renames them, the menu reports unavailable instead of failing.
- **System controls adapters** (`lib/controls.js`): NetworkManager
  (`nmcli`), BlueZ (`bluetoothctl`), PipeWire/PulseAudio (`pactl`),
  brightness (`/sys/class/backlight`, honestly unavailable on
  TV/desktop displays), battery (UPower D-Bus). Fixed argv only.
- **PULSE telemetry** (`lib/telemetry.js`): CPU delta, RAM, network
  rates, thermal zone, NVIDIA GPU/VRAM/temp when `nvidia-smi`
  exists. Missing sources render "unavailable", never zero.
- **Fullscreen/game awareness**: while a fullscreen window is active,
  telemetry polling drops to ≥30 s and the dock is tracked/hidden by
  the compositor chrome rules.
- **Preferences**: dock icon size, magnification, monitor, PULSE
  on/off and interval (GSettings schema in `schemas/`).

Every actor, signal, and timer created in `enable()` is torn down in
`disable()`; each feature builds in isolation so one broken surface
does not kill the rest.

## Compatibility

`metadata.json` declares GNOME Shell 45–49 (the ESM extension API
era). The rig this was developed alongside runs Pop!_OS 24.04 /
COSMIC, which uses the layer-shell backend — the GNOME backend
cannot be live-tested there and must not replace that session.

## Visual QA checklist (GNOME machine)

1. `./install.sh --backend gnome`, log out/in if prompted, enable.
2. Pear menu opens; search finds and launches an app.
3. Workspace numbers track and switch workspaces.
4. Windows menu lists real windows with previews; click activates.
5. Dock shows favorites + running dots; magnification/tooltip work;
   unplug/replug a monitor — dock recenters on the chosen monitor.
6. Quick Settings and Notifications entries open the native menus.
7. PULSE lines show measured values or "unavailable".
8. Fullscreen a game/video: dock hides, polling slows.
9. Disable the extension: all Pear actors disappear, no errors in
   `journalctl --user -u gnome-shell` / Looking Glass.
