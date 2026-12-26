import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MpdAudioConfigTests(unittest.TestCase):
    def test_default_resampler_and_direct_alsa(self):
        config = (ROOT / "player/config/mpd.conf.template").read_text()
        blocks = re.findall(r"(?m)^resampler\s*\{([^}]+)\}", config)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(dict(re.findall(r'(\w+)\s+"([^"]+)"', blocks[0])),
                         {"plugin": "soxr", "quality": "very high", "threads": "2"})
        output = re.search(r"(?m)^audio_output\s*\{([^}]+)\}", config)
        self.assertIsNotNone(output)
        settings = dict(re.findall(r'(\w+)\s+"([^"]+)"', output.group(1)))
        self.assertEqual(settings["device"], "hw:CARD=BossDAC,DEV=0")
        for key in ("auto_resample", "auto_channels", "auto_format", "dop"):
            self.assertEqual(settings[key], "no")
        self.assertEqual(settings["mixer_type"], "none")
        self.assertNotIn("format", settings)
        self.assertNotRegex(config, r"(?m)^\s*(audio_output_format|format)\s+")

    def test_install_uses_template_and_agent_update_does_not_replace_it(self):
        installer = (ROOT / "scripts/install-player.sh").read_text()
        configure = (ROOT / "scripts/configure-mpd.sh").read_text()
        agent = (ROOT / "scripts/install-agent.sh").read_text()
        self.assertIn("bash configure-mpd.sh", installer)
        self.assertIn("player/config/mpd.conf.template", configure)
        self.assertIn('install -m 644 "$template" /etc/mpd.conf', configure)
        self.assertNotIn("configure-mpd.sh", agent)
        self.assertNotIn("/etc/mpd.conf", agent)
