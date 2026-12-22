# Hardware reference / referenční hardware
Observed in previous Volumio diagnostics; not verified on Resoneth. Private network addresses and paths deliberately omitted from public repo.
- Main player (Osiris): Raspberry Pi 3B rev1.2, 1.2 GHz, ~869 MB usable RAM, 16 GB microSD, 100 Mbps Ethernet, Allo Boss PCM5122 I2S, RCA to external amplifier (volume there). Existing custom stainless case, future Pi4 possible, keep DAC. HD44780 20x4 via I2C bus 1 address 0x27, own driver (not pydPiper). GPIO17 short play/pause on release; long replace with random queue and start, proposed 1500 ms, one action per hold; prepare new queue before clearing old, no destructive action if Core unavailable. LCD playing: artist + queue position, album, title, sample rate/progress/small clock; scroll long text. Paused/stopped large 24h clock using custom CGRAM, startup name/loading/IP, no volume popup. Fine tune later.
- Secondary player (Sokar): Raspberry Pi 3B+ rev1.3, 1.4 GHz, ~869 MB usable RAM, 16 GB microSD, gigabit negotiated via USB2, Allo Boss PCM5122, 800x480 touch (likely official DSI, verify). Lightweight dedicated landscape UI. Both wired LAN, no WiFi needed.
- Both previous Volumio outputs DSD64 DSF -> PCM S24_LE stereo 352800 Hz, DoP off, overlay allo-boss-dac-pcm512x-audio. Actual PCM5122 not native DSD. Mixer digital/analogue 100% in prior logs, verify direct ALSA and no software attenuation in new OS. Old MPD versions 0.23.15/0.24.6; do not copy configs blindly. Prior main RAM used 241MB, secondary 593MB (Volumio including kiosk); not comparable benchmark. Both historical undervoltage, secondary intermittent active undervoltage/throttle 600MHz, I/O wait ~24–25% unexplained; check power before judging performance. No clear storage errors in sampled logs. 
- Core reference Synology DS923+, Ryzen R1600 2C/4T, RAM capacity/config verify, Docker Container Manager, SMB library ~22.5k tracks / 1.6k albums / 1,389 hours at planning time, mostly FLAC/DSD. Source and persistent separate. 
- Optional remote worker: Windows 10/11 workstation Xeon E5-2680 v4 14C/28T, 32GB RAM, Quadro K2200 4GB, CPU-first. No need permanent worker.
- Hardware profiles configurable, not hardcoded names; generic ALSA/USB/headless possible later. No unused drivers started.

## Resoneth reference test
Sokar verified on separate 32 GB SD, Pi OS Lite arm64, 904 MiB usable RAM, MPD 0.24.4. DAC and SMB operational. DSI not detected after warm reboot; touch timeouts and historical undervoltage deferred. See PLAYER_SETUP.md.

## Osiris · Resoneth
Na samostatné kartě ověřen Allo Boss, přehrávání z NAS a statický výpis na čtyři řádky.
Separate SD, Allo Boss, NAS playback and static LCD text verified. [Live LCD acceptance pending](OSIRIS_LCD.md).

GPIO17 verified on Osiris under Resoneth: idle LOW, pressed HIGH, no current kernel consumer before installation. OS-08B uses input-only active-high with unchanged bias; separate long-press action deferred (see [GPIO](OSIRIS_GPIO.md)). / Zapojení ověřeno diagnostikou, praktická akceptace nové služby zatím neprovedena.

## Sokar · 0.5.0 verified configuration
Pi 3B+ ARM64, Debian 13, 904 MiB RAM, 5-inch 800x480 DSI clone (exact manufacturer unconfirmed), Cog/WPE direct DRM. Standard EDT touch produced invalid coordinates; opt-in userspace bridge accepted before and after reboot. Preserve KMS and audio configuration; see [touch input](SOKAR_TOUCH_INPUT.md) and [acceptance](ACCEPTANCE_0.5.md). Power supply replaced; sampled throttled=0x0.
