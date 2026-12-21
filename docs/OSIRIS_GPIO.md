# OS-08B · Physical Play/Pause / fyzické tlačítko

## Stav / status
Osiris: na Pi OS ověřen GPIO17 (BCM, fyzický pin 11), vstup volný, uvolněno LOW, stisk HIGH. LCD na I2C1 a DAC na I2S nejsou dotčeny. Implementace připravena pro samostatnou praktickou akceptaci; žádné nasazení tímto krokem.
GPIO pin and polarity confirmed on the reference device; software acceptance is separate from electrical/on-device acceptance.

## Chování / behavior
- Jeden úplný stisk a uvolnění = jedna akce. Play → Pause; Pause → Play; Stop → Play z lokální fronty podle běžné politiky Agenta. Prázdná/neověřená fronta nebo nedostupný MPD → žádná akce. Držení při startu se ignoruje až do uvolnění a nového stisku.
- libgpiod 2.x, vstup, obě logické hrany, kernel debounce 50 ms a bias AS_IS (nemění pull-up/down). Nikdy nepřepínat pin na výstup. Žádné automatické hledání GPIO, žádné root oprávnění pro Agenta.
- GPIO je součástí procesu Agenta, používá jeho zámek a stejné execute/observe jako vzdálené příkazy. Stisk během konfliktu, zastaralé/ztracené hrany nebo stisk přes hranici příkazu/guardu se zahodí; nikdy se nedohání. Core se dozví skutečný stav standardním stavovým reportem (běžně do 2 s při dostupném spojení).
- Core drží zámky a potvrzený guard při operacích nad frontou a transportu; při přesunu na obou hráčích, pokud mají GPIO zapnuté. Guard je uložen do lokálního stavu. Při ztrátě spojení během operace zůstane tlačítko zablokované až do potvrzené obnovy synchronizace. Core po lokálním Play obnoví zamknutí přehrávané části fronty, jen pro platnou revizi a položku.
- Offline je možné Play/Pause pouze po předchozím vyjednání kompatibility s Core, po boot policy a s ověřeným existujícím oknem MPD; žádné doplňování či mazání fronty, žádný nový výběr z katalogu. Připojení ke staršímu Core tlačítko deaktivuje, normální Agent funguje dál.
- Dlouhý stisk v OS-08B nemá zvláštní funkci: po uvolnění provede maximálně stejnou jedinou akci. Random/replace je odloženo.

English: optional active-high GPIO input using libgpiod 2.x, 50 ms kernel debounce, unchanged bias. One toggle on release; held-at-start, stale edges and conflicting presses are discarded. The existing Agent lock, verified local window and transport implementation are reused. Core guards multi-command operations including both transfer participants; reconnect repairs the queue before releasing uncertain guards. Offline control is limited to previously synchronized, verified local playback; no queue replacement or automatic replay of input. Unsupported or unavailable GPIO logs a short warning and leaves normal playback intact.

## Konfigurace / configuration (opt-in)
Vyžaduje současný Core s podporou button guard; nasadit Core před zapnutím tlačítka. Starý Agent zůstává s novým Core kompatibilní. Bez konfigurace či s hodnotou false se GPIO neotevře, bez další závislosti ani oprávnění.

Member of the existing local config.json (do not replace the pairing credentials or share the file):
```json
{
  "gpio_button": {
    "chip": "/dev/gpiochip0",
    "line": 17,
    "active_high": true,
    "debounce_ms": 50
  }
}
```
Pro Osiris jsou toto i výchozí hodnoty prázdného objektu. Číslo GPIO je BCM offset, nikoli číslo konektoru. Na jiné desce nejprve ověřit čip, linku a elektrické zapojení. Nastavení ignoruje bias: hardware musí poskytovat stabilní klidovou úroveň.

### Budoucí nasazení / future rollout (only after approval)
Zálohovat aktuální Agent včetně lokální konfigurace a systemd jednotky podle standardního postupu; config obsahuje token, záloha root-only. Na správném přehrávači, ze zdrojového archivu schváleného commitu:
```bash
sudo bash scripts/install-agent.sh --gpio
```
Opt-in instaluje systémový balíček python3-libgpiod, zpřístupní jej v existujícím venv přes --system-site-packages, ověří request_lines a přidá systemd drop-in SupplementaryGroups=gpio (audio zůstává). Bez --gpio se standardní instalace nemění; existující opt-in drop-in zachová podporu při aktualizaci. Vlastní aktivace vyžaduje výše uvedený člen lokální konfigurace; upravit jej v době zastavené služby bez výpisu tokenu, zachovat vlastnictví resoneth a režim 0600, potom službu spustit. Installer aktualizuje Agent a jeho existující MPD recovery/socket drop-ins, ale nerestartuje MPD; LCD není součástí instalace.

```bash
systemctl show resoneth-player.service -p ActiveState -p SupplementaryGroups -p NRestarts
sudo -u resoneth /opt/resoneth-player/.venv/bin/python -c 'import gpiod; print(gpiod.__version__); assert callable(gpiod.request_lines)'
sudo journalctl -u resoneth-player.service -b -n 25 --no-pager
gpioinfo -c gpiochip0 17
```
Disable: set gpio_button to false, restart only resoneth-player.service; optionally remove the GPIO drop-in and daemon-reload before restart. Do not remove the shared system package or change GPIO electrical settings. Do not delete Agent state: it contains queue/session data and the transfer fence.

## Praktická akceptace / on-device acceptance
1. Zapnutí a restart s uvolněným tlačítkem, i s tlačítkem drženým při startu: bez autoplay, první uvolnění bez akce.
2. Krátký stisk při Play, Pause a Stop, opakované stisky, delší držení: právě jedna akce na celý stisk. Prázdná fronta nic nedělá.
3. Web a LCD sledují změnu, fronta a historie jsou správné. Druhé zařízení bez zásahu.
4. Přesun fronty/pozice současně se stiskem: žádné opožděné přepnutí, zdroj zastaven, cíl podle původního stavu.
5. Core offline: lokální Play/Pause funguje v existujícím okně; nejistý přesun blokuje tlačítko až do synchronizace. Po reconnectu ověřit stav a frontu.
6. Kontrola MPD, Agenta, LCD a napájení; žádné chyby ani nečekané restarty. Poslech a skutečný hw debounce ověřit na zařízení.
