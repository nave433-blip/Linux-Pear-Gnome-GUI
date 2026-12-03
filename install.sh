#!/usr/bin/env bash
# Pear Shell user-level installer. No sudo, nothing outside $HOME.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${PEAR_SHELL_HOME:-$HOME/.local/pear-shell}"
BIN_DIR="$HOME/.local/bin"
AUTOSTART=1
[ "${1:-}" = "--no-autostart" ] && AUTOSTART=0

echo "Pear Shell v6 installer"
echo "  source: $SRC"
echo "  dest:   $DEST"

# Dependency check (warn with exact apt line, never auto-sudo).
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
cp "$SRC/pear_shell.py" "$SRC/pear_telemetry.py" "$DEST/"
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
