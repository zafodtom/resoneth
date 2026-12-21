import configparser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "deployment/raspberry-pi"


class TouchUnitsTest(unittest.TestCase):
    def unit(self, name):
        config = configparser.ConfigParser(interpolation=None)
        with (ROOT / name).open() as stream:
            config.read_file(stream)
        return config

    def test_independent_restart(self):
        for name in ("resoneth-touch.service", "resoneth-kiosk.service"):
            unit = self.unit(name)
            self.assertEqual(unit["Service"]["Restart"], "always")
            self.assertEqual(unit["Service"]["User"], "resoneth-touch")
            self.assertEqual(unit["Service"]["RestartSec"], "5")
            for key in ("Requires", "Wants", "After", "Before", "PartOf", "BindsTo", "Conflicts"):
                value = unit["Unit"].get(key, "")
                self.assertNotIn("mpd.service", value)
                self.assertNotIn("resoneth-player.service", value)

    def test_kiosk_readiness_and_drm(self):
        unit = self.unit("resoneth-kiosk.service")
        self.assertEqual(unit["Unit"]["Wants"], "resoneth-touch.service")
        self.assertIn("wait_http.py", unit["Service"]["ExecStartPre"])
        self.assertIn("--platform=drm", unit["Service"]["ExecStart"])
        self.assertIn("127.0.0.1:8765", unit["Service"]["ExecStart"])
        self.assertNotIn("audio", unit["Service"]["SupplementaryGroups"].split())

    def test_kiosk_bounded_shutdown(self):
        service = self.unit("resoneth-kiosk.service")["Service"]
        self.assertEqual(service["TimeoutStopSec"], "5s")
        self.assertEqual(service["KillMode"], "control-group")
