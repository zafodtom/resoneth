from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PlymouthSplashTests(unittest.TestCase):
    def test_disabled_installer(self):
        result = subprocess.run(["bash", str(ROOT / "scripts/install-plymouth-splash.sh")], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"disabled", result.stderr)

    def test_recovery_script_syntax(self):
        subprocess.run(["bash", "-n", str(ROOT / "scripts/uninstall-plymouth-splash.sh")], check=True)
