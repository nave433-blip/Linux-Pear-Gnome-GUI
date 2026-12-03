#!/usr/bin/env bash
# Pear Shell curl installer.
#
#   curl -fsSL https://raw.githubusercontent.com/nave433-blip/Linux-Pear-Gnome-GUI/main/curl-install.sh | bash
#
# NOTE: that one-liner needs a PUBLIC repo. While the repo is private,
# download this script with your own auth and run it with a token:
#   GITHUB_TOKEN=<token> ./curl-install.sh
# The token is used only for the tarball download and never stored.
set -euo pipefail

REPO="${PEAR_SHELL_REPO:-nave433-blip/Linux-Pear-Gnome-GUI}"
REF="${PEAR_SHELL_REF:-main}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

URL="https://api.github.com/repos/$REPO/tarball/$REF"
echo "Downloading $REPO@$REF ..."
if [ -n "${GITHUB_TOKEN:-}" ]; then
  curl -fsSL -H "Authorization: Bearer $GITHUB_TOKEN" \
       -H "Accept: application/vnd.github+json" "$URL" -o "$TMP/pear.tar.gz"
else
  curl -fsSL "$URL" -o "$TMP/pear.tar.gz" || {
    echo "Download failed. If the repo is private, re-run with GITHUB_TOKEN set," >&2
    echo "or clone it yourself and run ./install.sh." >&2
    exit 1
  }
fi

tar -xzf "$TMP/pear.tar.gz" -C "$TMP"
SRC="$(find "$TMP" -maxdepth 1 -type d -name '*Linux-Pear-Gnome-GUI*' | head -1)"
[ -n "$SRC" ] || { echo "Unexpected tarball layout." >&2; exit 1; }
bash "$SRC/install.sh" "$@"
