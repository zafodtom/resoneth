# Sokar boot splash (experimental)
Approved static gold Sokar emblem, dark red background, 800x480 PNG. Hardware verified by user: DSI 800x480, fb0, Debian 13.8, kernel 6.18.65+rpt-rpi-v8, Cog DRM. Seth source could not be retrieved.
Install separately with sudo bash scripts/install-splash.sh --sokar IMAGE.png. Supply approved PNG separately; binary is not in this commit. Uninstall with sudo bash scripts/uninstall-splash.sh --sokar. No boot config edits, Core changes or audio service restarts. This first iteration is userspace framebuffer splash, not firmware splash; early boot text may remain visible. Physical boot and handoff pending. Installer does not reboot.

Audit: bounded framebuffer wait, PNG dimension validation, optional package installation, repeatable removal and nonfatal kiosk stop. Existing kiosk HTTP readiness check precedes splash stop. No boot files changed; early console output and tty1 interaction remain physical test items.
