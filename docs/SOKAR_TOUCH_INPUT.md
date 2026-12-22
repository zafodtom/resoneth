# ST-03B.14 – experimental Sokar touch bridge

Sokar's 5-inch DSI panel exhibits a three-byte repeating ring at I2C address 0x38.
Observed reads start with 81 followed by rotations of C1 00 7D. Standard EDT
driver produced out-of-range coordinates and ghost contacts. Protocol reference:
https://github.com/kkobold/fysetc-5inch-dsi-touch (GPL-2.0 kernel implementation;
this bridge independently implements the documented protocol).

Keep working KMS display configuration: display_auto_detect=0,
disable_touchscreen=1, vc4-kms-dsi-7inch,disable_touch. No rpi-ft5406 overlay.
Do not modify backlight or audio. Explicit opt-in only on Sokar.
Run sudo bash scripts/install-touch-input.sh --sokar from repository root.
Single contact only; ambiguous initial phase rejected, established phase retained
while valid. Three failed samples release contact and require idle before rearming.
Both axes inverted to match previous DT. Poll interval 20 ms.
Historical planned checks: idle, corners, drag, restart, audio independence. See acceptance below.
Stop/disable with sudo systemctl disable --now resoneth-touch-input.service.
No boot config changes by installer. Bridge runs as root with restricted device
access; kiosk remains separate. No kernel compilation.

## Acceptance
CI #50930716062 passed at 0d5ee27. User confirmed touch works before and after reboot. All five services active; no failed units; throttled=0x0; 605 MiB available RAM, zero swap used. Individual gesture and audio quality measurements not recorded. Keep the opt-in bridge and working display configuration unchanged.
