from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/install-touch.sh"


class TouchInstallerTest(unittest.TestCase):
    def test_shell_syntax(self):
        subprocess.run(["bash", "-n", str(SCRIPT)], check=True)

    def test_explicit_opt_in_and_audio_isolation(self):
        source = SCRIPT.read_text()
        self.assertIn('--sokar', source)
        self.assertIn('card*-DSI-*/status', source)
        self.assertIn('--no-remove', source)
        self.assertIn('resoneth-touch.service', source)
        self.assertIn('resoneth-kiosk.service', source)
        self.assertNotIn('mpd.service', source)
        self.assertNotIn('resoneth-player.service', source)
        self.assertNotIn('install-agent.sh', source)
        self.assertNotIn('apt-get upgrade', source)
        self.assertLess(source.index('compileall'), source.index('systemctl stop'))

    def test_checks_both_services_individually(self):
        source = SCRIPT.read_text()
        self.assertIn("systemctl is-active resoneth-touch.service\n", source)
        self.assertIn("systemctl is-active resoneth-kiosk.service\n", source)
        self.assertNotIn('systemctl stop "$unit" || true', source)
