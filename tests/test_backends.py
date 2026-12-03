import json
import os
import unittest

import pear_backends

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXT = os.path.join(ROOT, "gnome-extension",
                   "pear-shell@linux-pear-gnome-gui")


class DetectionTest(unittest.TestCase):
    def test_gnome_desktop_picks_extension(self):
        env = {"XDG_CURRENT_DESKTOP": "GNOME", "XDG_SESSION_TYPE": "wayland"}
        self.assertEqual(pear_backends.detect(env)["backend"],
                         "gnome-extension")

    def test_cosmic_picks_layer_shell(self):
        env = {"XDG_CURRENT_DESKTOP": "COSMIC", "XDG_SESSION_TYPE": "wayland"}
        self.assertEqual(pear_backends.detect(env)["backend"], "layer-shell")

    def test_sway_and_hyprland_pick_layer_shell(self):
        for desktop in ("sway", "Hyprland"):
            env = {"XDG_SESSION_DESKTOP": desktop,
                   "XDG_SESSION_TYPE": "wayland"}
            self.assertEqual(pear_backends.detect(env)["backend"],
                             "layer-shell", desktop)

    def test_x11_is_unsupported_not_faked(self):
        env = {"XDG_CURRENT_DESKTOP": "XFCE", "XDG_SESSION_TYPE": "x11"}
        self.assertEqual(pear_backends.detect(env)["backend"], "unsupported")

    def test_override_wins_and_bad_override_is_unsupported(self):
        env = {"XDG_CURRENT_DESKTOP": "GNOME",
               "PEAR_SHELL_BACKEND": "layer-shell"}
        self.assertEqual(pear_backends.detect(env)["backend"], "layer-shell")
        env["PEAR_SHELL_BACKEND"] = "banana"
        self.assertEqual(pear_backends.detect(env)["backend"], "unsupported")

    def test_unknown_wayland_attempts_layer_shell_with_reason(self):
        env = {"XDG_SESSION_TYPE": "wayland"}
        result = pear_backends.detect(env)
        self.assertEqual(result["backend"], "layer-shell")
        self.assertIn("may not support", result["reason"])


class GnomeExtensionPackageTest(unittest.TestCase):
    def test_required_files(self):
        for rel in ("metadata.json", "extension.js", "prefs.js",
                    "stylesheet.css", "lib/telemetry.js",
                    "lib/controls.js",
                    "schemas/org.gnome.shell.extensions.pear-shell.gschema.xml"):
            self.assertTrue(os.path.isfile(os.path.join(EXT, rel)), rel)

    def test_metadata_uuid_and_versions(self):
        with open(os.path.join(EXT, "metadata.json")) as f:
            meta = json.load(f)
        self.assertEqual(meta["uuid"], "pear-shell@linux-pear-gnome-gui")
        self.assertEqual(meta["settings-schema"],
                         "org.gnome.shell.extensions.pear-shell")
        for version in ("45", "46", "47", "48", "49"):
            self.assertIn(version, meta["shell-version"])

    def test_extension_lifecycle_and_no_shell_strings(self):
        with open(os.path.join(EXT, "extension.js")) as f:
            src = f.read()
        self.assertIn("enable()", src)
        self.assertIn("disable()", src)
        self.assertIn("removeChrome", src)
        # Fixed-argv subprocess only; never a shell string.
        for rel in ("extension.js", "lib/telemetry.js", "lib/controls.js"):
            with open(os.path.join(EXT, rel)) as f:
                code = f.read()
            self.assertNotIn("/bin/sh", code, rel)
            self.assertNotIn("bash -c", code, rel)

    def test_honest_unavailable_states(self):
        with open(os.path.join(EXT, "lib/telemetry.js")) as f:
            self.assertIn("unavailable", f.read())
        with open(os.path.join(EXT, "stylesheet.css")) as f:
            css = f.read()
        self.assertIn("no blur-behind", css)


if __name__ == "__main__":
    unittest.main()
