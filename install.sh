#!/usr/bin/env bash
# Pear Shell user-level installer. No sudo, nothing outside $HOME.
#
# Dual backend:
#   --backend cosmic  GTK3 layer-shell shell (COSMIC/Sway/Hyprland)
#   --backend gnome   native GNOME Shell extension (GNOME 45-49)
#   --backend auto    detect from the session (default)
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${PEAR_SHELL_HOME:-$HOME/.local/pear-shell}"
BIN_DIR="$HOME/.local/bin"
EXT_UUID="pear-shell@linux-pear-gnome-gui"
EXT_DEST="$HOME/.local/share/gnome-shell/extensions/$EXT_UUID"
AUTOSTART=1
BACKEND="auto"
while [ $# -gt 0 ]; do
  case "$1" in
    --no-autostart) AUTOSTART=0 ;;
    --backend) BACKEND="${2:?--backend needs cosmic|gnome|auto}"; shift ;;
    --backend=*) BACKEND="${1#--backend=}" ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ "$BACKEND" = "auto" ]; then
  DETECTED="$(python3 "$SRC/pear_backends.py" 2>/dev/null | \
    python3 -c 'import json,sys; print(json.load(sys.stdin)["backend"])' \
    2>/dev/null || echo layer-shell)"
  case "$DETECTED" in
    gnome-extension) BACKEND="gnome" ;;
    layer-shell) BACKEND="cosmic" ;;
    *) echo "Unsupported session for Pear Shell (see: python3 pear_backends.py)" >&2
       exit 1 ;;
  esac
fi

echo "Pear Shell installer (backend: $BACKEND)"
echo "  source: $SRC"

if [ "$BACKEND" = "gnome" ]; then
  mkdir -p "$EXT_DEST/lib" "$EXT_DEST/schemas"
  cp "$SRC/gnome-extension/$EXT_UUID/extension.js" \
     "$SRC/gnome-extension/$EXT_UUID/prefs.js" \
     "$SRC/gnome-extension/$EXT_UUID/metadata.json" \
     "$SRC/gnome-extension/$EXT_UUID/stylesheet.css" "$EXT_DEST/"
  cp "$SRC/gnome-extension/$EXT_UUID/lib/"*.js "$EXT_DEST/lib/"
  cp "$SRC/gnome-extension/$EXT_UUID/schemas/"*.xml "$EXT_DEST/schemas/"
  if command -v glib-compile-schemas >/dev/null 2>&1; then
    glib-compile-schemas "$EXT_DEST/schemas"
  else
    echo "WARNING: glib-compile-schemas not found; settings schema not compiled."
  fi
  echo "Extension installed: $EXT_DEST"
  if command -v gnome-extensions >/dev/null 2>&1; then
    if gnome-extensions enable "$EXT_UUID" 2>/dev/null; then
      echo "Extension enabled. If it does not appear, log out and back in."
    else
      echo "Enable it with: gnome-extensions enable $EXT_UUID"
      echo "(a fresh install may need a logout/login first)"
    fi
  else
    echo "gnome-extensions not found — enable after installing GNOME Shell:"
    echo "  gnome-extensions enable $EXT_UUID"
  fi
  exit 0
fi

# --- layer-shell backend (COSMIC/Sway/Hyprland), unchanged behavior ---
echo "  dest:   $DEST"
if ! python3 - <<'PY' 2>/dev/null
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, GtkLayerShell  # noqa
PY
then
  echo "WARNING: GTK3 / gtk-layer-shell Python bindings not found."
  echo "  Debian/Ubuntu/Pop!_OS: sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1"
  echo "  Continuing install; pear-shell will not start until deps exist."
fi

mkdir -p "$DEST/shell" "$DEST/assets" "$DEST/theme" "$BIN_DIR"
cp "$SRC/pear_shell.py" "$SRC/pear_telemetry.py" "$SRC/pear_backends.py" "$DEST/"
cp "$SRC/shell/__init__.py" "$SRC/shell/exact_hud.py" "$DEST/shell/"
cp "$SRC/assets/pear-mark.svg" "$DEST/assets/"
cp "$SRC/theme/"*.css "$DEST/theme/"
[ -f "$SRC/VERSION" ] && cp "$SRC/VERSION" "$DEST/"

cat > "$BIN_DIR/pear-shell" <<EOF
#!/usr/bin/env bash
exec python3 "$DEST/pear_shell.py" "\$@"
EOF
chmod +x "$BIN_DIR/pear-shell"

if [ "$AUTOSTART" = "1" ]; then
  mkdir -p "$HOME/.config/autostart"
  cat > "$HOME/.config/autostart/pear-shell.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Pear Shell
Comment=Liquid-glass Wayland desktop shell
Exec=$BIN_DIR/pear-shell
Icon=$DEST/assets/pear-mark.svg
X-GNOME-Autostart-enabled=true
EOF
  echo "Autostart entry: ~/.config/autostart/pear-shell.desktop"
fi

echo "Installed. Launch with: pear-shell   (Wayland session required)"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "NOTE: $BIN_DIR is not on your PATH.";; esac
