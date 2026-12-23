from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SplashContractTests(unittest.TestCase):
    def test_scripts_parse(self):
        for name in ("install-splash.sh", "uninstall-splash.sh"):
            subprocess.run(["bash", "-n", str(ROOT / "scripts" / name)], check=True)

    def test_optional_handoff(self):
        unit = (ROOT / "deployment/raspberry-pi/resoneth-splash.service").read_text()
        drop = (ROOT / "deployment/raspberry-pi/splash-kiosk.conf").read_text()
        self.assertIn("TimeoutStartSec=8", unit)
        self.assertIn("Before=resoneth-kiosk.service", unit)
        self.assertIn("ExecStartPre=-+/usr/bin/systemctl stop resoneth-splash.service", drop)
        self.assertNotIn("Requires=", drop)

    def test_install_is_opt_in(self):
        script = (ROOT / "scripts/install-splash.sh").read_text()
        self.assertIn("--sokar", script)
        self.assertIn("800,480", script)
        self.assertNotIn("systemctl restart", script)
        self.assertNotIn("/boot/firmware", script)
