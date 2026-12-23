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
        kiosk = (ROOT / "deployment/raspberry-pi/resoneth-kiosk.service").read_text()
        for value in ("Type=forking", "DefaultDependencies=no", "WantedBy=sysinit.target", "TimeoutStartSec=5", "chvt 1", "ExecStopPost=", "Before=sysinit.target"):
            self.assertIn(value, unit)
        self.assertIn("wait_http.py", kiosk)
        self.assertIn("ExecStartPre=-+/usr/bin/timeout 5 /usr/bin/systemctl stop resoneth-splash.service", drop)
        self.assertNotIn("Wants=", drop)
        self.assertNotIn("Requires=", drop)

    def test_install_is_opt_in(self):
        script = (ROOT / "scripts/install-splash.sh").read_text()
        uninstall = (ROOT / "scripts/uninstall-splash.sh").read_text()
        for value in ("--sokar", "800,480", "console=tty3", "disable_splash=1", "mask getty@tty1.service", "enable getty@tty2.service"):
            self.assertIn(value, script)
        self.assertLess(script.index("cp -a /boot/firmware/"), script.index("p.write_text"))
        self.assertIn('cp -a "$B/config.txt" "$B/cmdline.txt"', uninstall)
        self.assertNotIn("systemctl restart", script)
        self.assertNotIn("update-initramfs", script)

    def test_terminal_splash(self):
        unit = (ROOT / "deployment/raspberry-pi/resoneth-terminal-splash.service").read_text()
        drop = (ROOT / "deployment/raspberry-pi/splash-kiosk.conf").read_text()
        source = (ROOT / "deployment/raspberry-pi/sokar-terminal.py").read_text()
        compile(source, "sokar-terminal.py", "exec")
        self.assertIn("RuntimeMaxSec=32", unit)
        self.assertNotIn("WantedBy=", unit)
        self.assertNotIn("sysinit.target", unit)
        self.assertLess(drop.index("stop resoneth-splash"), drop.index("--no-block start resoneth-terminal-splash"))
        self.assertNotIn("SYSTEM INITIALIZATION", source)
        self.assertIn("by zafod", source)
        for name in ("install-splash.sh", "uninstall-splash.sh"):
            script = (ROOT / "scripts" / name).read_text()
            self.assertIn("99-splash-test.conf", script)
            self.assertIn("resoneth-terminal-splash.service", script)
