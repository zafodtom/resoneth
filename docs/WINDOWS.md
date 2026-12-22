# Resoneth Windows Player · 0.6.0-rc.1

Vývojová verze pro Windows 10 (19041+) a 11 x64. Základní praktická akceptace na Hermiodu dokončena v alpha.4.
Core 0.5.0 a Linux Agent beze změny. Windows má vlastní identitu a frontu.

## Vyzkoušení / Try it

1. Rozbal celý výstup publish do vlastní stabilní složky a spusť Resoneth.exe.
2. Zadej adresu Core, cestu ke kořeni stejné hudební knihovny ve Windows a osmimístný kód ze Studia.
   Použij sdílení pouze pro čtení, přístup řeší účet Windows. Pouze důvěryhodná LAN, přes HTTP není přenos šifrovaný.
3. Pro první test ponech Shared. Spouštění po přihlášení je volitelné, výchozí zapnuto.
   Začni malou testovací frontou přes web. Náhodný výběr po potvrzení nahradí frontu tohoto přehrávače a čeká na Play.
4. Křížek skryje okno. Skutečné ukončení je v nabídce ikony. Změny nastavení se projeví po restartu.
   Před přesunutím aplikace vypni automatické spouštění. V Exclusive nemusí fungovat systémová hlasitost.

Extract all published files, run Resoneth.exe and pair a new player using a Studio code.
Enter the Core origin and Windows library root. Use read-only SMB and a trusted network.
Start with Shared and a test queue. Close hides to tray. Exit via the tray to clear audio files.
Disable sign-in startup before removing the preview. Optional per-user installer via Windows CI. Automatic stable-release checks at startup and manually from the tray; installation is user-confirmed via the official release page.

## Build and verification / sestavení a testy

From repo root, .NET 10 SDK, Python dependencies from tests/requirements.txt.
Set PYTHONPATH to the repo root and player/linux (Windows separator is a semicolon).

```
dotnet run --project player/windows/Tests
python tests/windows_live.py
dotnet publish player/windows/Resoneth.csproj -c Release -r win-x64 --self-contained true -o build/preview
```

The loopback test uses a real isolated Core and C# WebSocket agent with fake audio.
It does not verify physical playback, the WPF window or Windows media controls.

## Scope / stav

- WP-00/01: .NET 10, WPF UI, NAudio WASAPI and Windows decoders for FLAC/MP3, WAV reader.
  Shared is default. No player gain or DSP. Decoders can change sample representation.
  No bit-perfect guarantee, native DSD or gapless acceptance. No native driver distribution.
- WP-02: temporary original files under LocalAppData/Resoneth/audio. 500 decimal MB, 0–10 ahead.
  A cache miss can open SMB directly, so an active stream may still depend on SMB.
  Large tracks stream directly. No full-library copy. Exit clears audio, next launch removes leftovers.
- WP-03/06: REST pairing, DPAPI per-user secret, protocol v1, revision checks, pending listening events,
  command replay protection, paused handoff, restart without autoplay. Core field mpd is a compatibility flag.
  Offline continuation requires complete cached files. Controls depend on Core. Test transfers both ways before use.
- WP-04/05: compact Sokar-style controls, touch endpoint, cover, ratings, seek, shuffle, random replace,
  tray, media buttons and optional sign-in launch. Verify on Windows, including scaling, long titles and DAC removal.
- WP-07: self-contained test build and unsigned Inno Setup preview. Unsigned installer; signed unattended updates remain deferred.
- Deferred: Mini Player, queue editor, Studio, Ambient, EQ, synchronized rooms.

Další ověření: FLAC 16/24 bit, WAV, MP3, DSD→PCM s indikací, DoP podle DAC, gapless,
výpadek Core a SMB zvlášť, přesuny oběma směry, historie bez duplicit, cache po pádu a výkon.
Výsledky vlastníka: viz ACCEPTANCE_0.6.md.

## DSD → PCM (experimental / experimentální)

Pro stereo DSF/DFF vyžaduje tato verze vlastní důvěryhodné nástroje
`tools/ffmpeg.exe` a `tools/ffprobe.exe` vedle Resoneth.exe. Nejsou součástí balíčku.
Výstup dekodéru je stereo PCM 24 bit / 88,2 kHz. Windows Shared může dále převzorkovat.
Při posunu se dekodér spustí znovu. DoP ani přímý DSD výstup zatím nejsou hotové.

Optional FFmpeg and FFprobe in the application tools directory enable stereo DSD conversion.
To include the generated DSF fixture and seek checks, set RESONETH_TEST_FFMPEG to the directory
containing both executables before running the .NET tests. This is a decoder test, not a DAC test.

CI uploads a portable preview and unsigned Inno Setup installer separately. Close the tray application
before upgrading or removing it. Uninstall retains user settings and pending history in LocalAppData/Resoneth.

## Aktualizace a diagnostika

Při spuštění a ručně z nabídky oznamovací oblasti se kontroluje poslední stabilní GitHub Release. Nabídka aktualizace vyžaduje novější verzi a asset Resoneth-Setup-x64.exe. Uživatel otevře oficiální stránku, ukončí přehrávač a spustí instalátor ručně. Žádné automatické spuštění nepodepsaného kódu. Vývojové prerelease se nenabízejí. Diagnostika v nabídce zobrazuje stav spojení, zvuk, režim WASAPI, velikost cache a dostupnost knihovny; kopírování je volitelné. Neobsahuje párovací token. Instalátor při stabilním vydání přiložit jako samostatný asset s přesným názvem výše.
