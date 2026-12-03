#!/usr/bin/env python3
"""Pear Shell backend detection (stdlib only, unit-testable).

Two backends, one product:

- ``layer-shell``: the GTK3 + gtk-layer-shell shell (``pear_shell.py``)
  for compositors that expose the layer-shell protocol (COSMIC, Sway,
  Hyprland, ...). This is the original, preserved backend.
- ``gnome-extension``: the native GNOME Shell extension in
  ``gnome-extension/``. GNOME Shell does not expose layer-shell to
  third-party clients, so on GNOME the shell must live inside
  gnome-shell itself as an extension.

Detection is environment-only and honest: an unrecognised session is
reported as such instead of guessed into a fake success.
"""
import json
import os
import sys

LAYER_SHELL = "layer-shell"
GNOME_EXTENSION = "gnome-extension"
UNSUPPORTED = "unsupported"

# Desktops whose Wayland compositors are known to expose layer-shell.
_LAYER_SHELL_DESKTOPS = ("COSMIC", "SWAY", "HYPRLAND", "WAYFIRE",
                         "RIVER", "LABWC", "NIRI", "KDE", "PLASMA",
                         "XFCE", "LXQT")


def _tokens(env):
    raw = ":".join(env.get(k, "") for k in
                   ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP",
                    "DESKTOP_SESSION"))
    return [t.strip().upper() for t in raw.replace(";", ":").split(":")
            if t.strip()]


def detect(env=None):
    """Return {'backend', 'reason', 'session_type', 'desktop'}.

    ``PEAR_SHELL_BACKEND`` (layer-shell|gnome-extension) is an explicit
    user override and wins over auto-detection.
    """
    env = os.environ if env is None else env
    session = (env.get("XDG_SESSION_TYPE") or "").strip().lower()
    if not session:
        session = "wayland" if env.get("WAYLAND_DISPLAY") else \
            ("x11" if env.get("DISPLAY") else "unknown")
    desktop = ":".join(_tokens(env))

    override = (env.get("PEAR_SHELL_BACKEND") or "").strip().lower()
    if override in (LAYER_SHELL, GNOME_EXTENSION):
        return {"backend": override, "reason": "PEAR_SHELL_BACKEND override",
                "session_type": session, "desktop": desktop}
    if override:
        return {"backend": UNSUPPORTED,
                "reason": f"unknown PEAR_SHELL_BACKEND value: {override!r}",
                "session_type": session, "desktop": desktop}

    tokens = _tokens(env)
    if any("GNOME" in t for t in tokens):
        return {"backend": GNOME_EXTENSION,
                "reason": "GNOME desktop: layer-shell is not exposed to "
                          "third-party clients, use the native extension",
                "session_type": session, "desktop": desktop}
    if session == "x11":
        return {"backend": UNSUPPORTED,
                "reason": "X11 session: Pear Shell needs Wayland "
                          "(layer-shell) or GNOME Shell",
                "session_type": session, "desktop": desktop}
    if any(any(name in t for name in _LAYER_SHELL_DESKTOPS)
           for t in tokens):
        return {"backend": LAYER_SHELL,
                "reason": "layer-shell compositor desktop",
                "session_type": session, "desktop": desktop}
    if session == "wayland":
        return {"backend": LAYER_SHELL,
                "reason": "unknown Wayland desktop: attempting layer-shell "
                          "(compositor may not support the protocol)",
                "session_type": session, "desktop": desktop}
    return {"backend": UNSUPPORTED,
            "reason": "no Wayland or GNOME session detected",
            "session_type": session, "desktop": desktop}


if __name__ == "__main__":
    print(json.dumps(detect(), indent=2))
    sys.exit(0 if detect()["backend"] != UNSUPPORTED else 1)
