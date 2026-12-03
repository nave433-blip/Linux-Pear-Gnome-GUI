#!/usr/bin/env bash
# Pear Shell uninstaller: removes only what install.sh created.
set -euo pipefail
DEST="${PEAR_SHELL_HOME:-$HOME/.local/pear-shell}"

pkill -f "$DEST/pear_shell.py" 2>/dev/null || true
rm -rf "$DEST"
rm -f "$HOME/.local/bin/pear-shell"
rm -f "$HOME/.config/autostart/pear-shell.desktop"
echo "Pear Shell removed ($DEST, launcher, autostart entry)."
echo "Your compositor's own panel/dock were never modified by the installer;"
echo "if you hid them yourself, re-enable them in your desktop settings."
