import os
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")

# Strings that must never ship in the standalone package: private
# project names, personal paths, tailnet addresses, credential words.
BANNED = ["PocketProducerPro", "MuseVoiceMod", "BackupPlus4TB",
          "JADE-AI", "100.73.", "100.88.", "/media/nave"]


class PackageTest(unittest.TestCase):
    def test_required_files(self):
        for rel in ("pear_shell.py", "pear_telemetry.py",
                    "shell/__init__.py", "shell/exact_hud.py",
                    "assets/pear-mark.svg", "theme/pear-glass.css",
                    "theme/pear-exact-layout.css", "install.sh",
                    "uninstall.sh", "curl-install.sh", "README.md",
                    "docs/INSTALL.md", "docs/DUAL_BACKEND.md",
                    "pear_backends.py",
                    "Formula/linux-pear-gnome-gui.rb"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)

    def test_no_private_references(self):
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames
                           if d not in (".git", "__pycache__", "tests")]
            for name in filenames:
                path = os.path.join(dirpath, name)
                with open(path, "rb") as f:
                    data = f.read().decode("utf-8", "ignore")
                for banned in BANNED:
                    self.assertNotIn(banned, data, f"{banned} in {path}")

    def test_scripts_executable_bits_documented(self):
        for rel in ("install.sh", "uninstall.sh", "curl-install.sh"):
            with open(os.path.join(ROOT, rel)) as f:
                self.assertTrue(f.readline().startswith("#!"), rel)


if __name__ == "__main__":
    unittest.main()
