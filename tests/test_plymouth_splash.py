from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PlymouthSplashTests(unittest.TestCase):
    def test_shell_syntax(self):
        for name in ("install-plymouth-splash.sh", "uninstall-plymouth-splash.sh"):
            subprocess.run(["bash", "-n", str(ROOT / "scripts" / name)], check=True)

    def test_migration_contract(self):
        s = (ROOT / "scripts/install-plymouth-splash.sh").read_text()
        self.assertIn("disable_splash=1", s)
        self.assertIn("update-initramfs", s)
        self.assertIn("systemctl disable resoneth-splash.service", s)
        self.assertIn("systemctl enable getty@tty2.service", s)
        self.assertNotIn("systemctl restart", s)
        self.assertLess(s.index('cp -a /boot/firmware/'), s.index('p.write_text'))

    def test_handoff(self):
        s = (ROOT / "deployment/raspberry-pi/plymouth-kiosk.conf").read_text()
        self.assertIn("quit --retain-splash", s)
        self.assertIn("timeout 5", s)
