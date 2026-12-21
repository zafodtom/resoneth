# Osiris · HD44780 20×4

## Česky

Volitelná služba pro Osiris. Na Raspberry Pi byla ověřena statická zkouška čtyř řádků.
Živé zobrazení, časování, čitelnost a souběh s DAC čekají na akceptaci.
Standardní instalace přehrávače ji nezapíná. Na přehrávačích bez panelu ji neinstalujte.

- Po startu velký nápis OSIRIS, Loading... a dostupná IPv4 z eth0 po tři sekundy.
  Jde o úvodní obrazovku, nikoli test připojení ke Core.
- Play ukazuje interpreta a pořadí ve frontě, album, název a dole zdrojovou frekvenci
  v kHz nebo DSD, postup po pětinách znaku a místní čas. Dlouhé texty se po dvou
  sekundách posouvají samostatně. Diakritika se převádí na základní latinku.
- Pause, Stop nebo nedostupné MPD zobrazí pouze velké hodiny HH:MM.
  Časové pásmo se přebírá ze systému. GPIO a ovládání hlasitosti nejsou součástí.
- Údaje z Core se použijí jen po ověření revize, pozice, položky a skladby.
  Při nedostupnosti zůstávají místní tagy nebo název souboru, čítač bez potvrzení
  se skryje. Již ověřená položka zůstane v paměti do její změny.

## English

Opt-in Osiris service. Static text verified on hardware, live screens pending acceptance.
The three-second OSIRIS splash shows the wired IPv4 address if available. Play shows
artist and global index/total, album, title, source kHz or DSD, progress and local time.
Long fields scroll independently at four cells per second with end holds. Pause, stop
and unavailable MPD show only a two-row 24-hour clock. No button or mixer operations.

Read-only MPD status at 4 Hz in play and 1 Hz idle, currentsong on change. Agent
state maps MPD ID and file to a global queue entry. A background single-item GET to
the paired Core queue checks revision, position and both IDs before caching labels
and total. No pairing token sent, no proxy or redirect. Failed requests retry after
15 seconds. Local tags/filename remain usable offline. Never use MPD window length
as global total. No Core, protocol or Agent upgrade required for v0.3.0.

## Instalace / Installation

Pouze na spárovaném Osirisu s ověřeným zapojením, bez dalšího ovladače LCD.
Only on a paired player with a verified PCF8574 at bus 1, address 0x27, RS=P0,
E=P2, backlight=P3, data=P4–P7. Stop any previous display writer first.
Requires system Python 3.11+, python3-smbus2, group i2c and the existing audio group.
Run from the root of the reviewed source archive. The installer copies an isolated
module and MPD client, enables and restarts only the display unit. Device policy
limits hardware access to bus 1. This bus is shared with the DAC. Never scan it.
The driver writes only to the LCD. Configuration overrides for another panel require
matching systemd device permissions and --bus, --address or --interface arguments.

~~~sh
sudo bash scripts/install-display.sh
systemctl status resoneth-display.service --no-pager
sudo journalctl -u resoneth-display.service -b -n 20 --no-pager
systemctl is-active mpd.service resoneth-player.service
~~~

## Akceptace / Acceptance

1. Start a IP / Verify splash and clock, no leftover characters.
2. Play / Check all four rows, accents, long labels and a queue position above 11.
3. Seek, Next / Check progress, scroll reset, source PCM and DSD labels.
4. Pause, Stop / Check large centered time and minute rollover. Resume playback.
5. Ověřit souběh / Verify uninterrupted audio, stable service and restart recovery.
   Test Core outage only during a planned maintenance window.

Vypnutí / Disable without affecting playback (last image may remain until power-off).

~~~sh
sudo systemctl disable --now resoneth-display.service
~~~
