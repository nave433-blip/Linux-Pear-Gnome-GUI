import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pear_telemetry as pt


class TelemetryTest(unittest.TestCase):
    def test_collect_shape(self):
        t = pt.collect()
        for key in ("cpu", "ram", "gpu", "disk_root", "disk_home",
                    "service", "ollama"):
            self.assertIn(key, t)
        self.assertIsInstance(t["cpu"], int)
        self.assertIsInstance(t["ram"], int)

    def test_hud_lines(self):
        lines = pt.hud_lines(pt.collect())
        self.assertTrue(lines)
        self.assertIn("CPU", lines[0])
        self.assertLessEqual(len(lines), 7)

    def test_service_unconfigured_by_default(self):
        old = os.environ.pop("PEAR_SHELL_HEALTH_URL", None)
        try:
            svc = pt.service_health()
            self.assertFalse(svc["configured"])
            self.assertFalse(svc["ok"])
        finally:
            if old is not None:
                os.environ["PEAR_SHELL_HEALTH_URL"] = old

    def test_disk(self):
        d = pt.disk("/")
        self.assertIsNotNone(d)
        self.assertGreaterEqual(d["pct"], 0)
        self.assertLessEqual(d["pct"], 100)


if __name__ == "__main__":
    unittest.main()
