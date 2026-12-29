# Dot · praktická akceptace alpha.18

Po nasazení vlastníkem ověř Core 0.9.0-alpha.18 / schema 8 / protocol 1 a Worker, GUI a dostupná zařízení. SHA dolož pouze ze skutečného předání. Vyjdi z [ALPHA18.md](ALPHA18.md) a AT-01–14, z [auditního dokumentu](ALPHA18_B.md) a původních 20 nálezů v [ALPHA17_DOT.md](ALPHA17_DOT.md); staré Vydání, volný import a manuální řazení playlistu jsou záměrně nahrazeny.

**Hranice:** skutečná knihovna/NAS pouze čtení a vratná navigace. Neměň fronty, playback, hodnocení, playlisty, soubory, tagy, externí data, konfiguraci ani indexaci. Zápis, provozní poruchy, import, úklid, mazání a zátěž pouze v explicitně oddělené syntetické instanci s vlastní DB, IPC a soubory. Bez takové instance označ test NEOVĚŘENO, nezkoušej náhradní destruktivní akci. Nic nenasazuj a neprováděj opravy. Bez povolování providerů nebo přenosu soukromých údajů. Vlastník sám posoudí zvuk a praktický import.

1. AT-01: read-only počty, více disků, staré odkazy, hodnocení, playlisty, historie, obaly, články; migraci/rollback jen v kopii.
2. AT-02 a 03: porovnej CD1/CD2, celé názvy adresářů s CD, nejasný disk, dvě stejnojmenná alba, všechny čtyři typy, interpreta/hosty, homonymní profily a aliasy. Ověř počty a identitu, ne pouze název.
3. AT-04–06: osm kroků importu, dialog v každém viewportu, jeden provider, výběr jednotlivých polí, identita, znovuotevření/F5, měření DR, náhled, explicitní potvrzení, zpoždění/504/retry, konflikty, restart a samostatná volba originálů pouze v syntetické instanci. Na živém serveru prohlížej pouze existující stav.
4. AT-07: filtrovaná Alba/Skladby/Interpreti, technické parametry, tabulky, řazení, karty, cesta ve Studiu včetně disku a skladby, otevření z Player/Knihovna/Historie/Playlist/search, back/forward/F5, focus a mobilní strom/inspektor. Neuloženou změnu prověř jen na testovacím cíli.
5. AT-08: systémové seznamy a změna z hodnocení, vlastní playlist, vytvoření při pomalé odpovědi a existujícím seznamu, filtrování/řazení a vybraný rozsah, kopie, přidání do fronty ve shodném pořadí, odebrání, přejmenování a smazání pouze v izolaci.
6. AT-09: R-01 (360/390), R-02 (pomalá odpověď při pauze), žádný cizí stav při změně zařízení, DR aktuální skladby, nezávislé tipy a jejich odkazy, 100, pět statistik, stav offline vs loading. Transport a rating pouze synteticky; fyzické přehrávače testuje vlastník.
7. AT-10–11: stránka DR, pokrytí, pause/stop, album akce, validní DR po chybě, souběh; kontrola/duplicity a Neřešit; žádné výpočty a změny na živých souborech.
8. AT-12: první a tři opakované časy Skladby/Alba/Interpreti/hledání/filtr/detail/tipy/kontrola/duplicity/náhled. Odděl klik→použitelnost, API a provider/Worker; test zátěže jen izolovaně.
9. AT-13: 390×844, 768×1024, 1024×768, 1280×720, 1366×768, 1600×900, 1920×1080 a transport 360 px; všech osm kroků, focus, scroll, tabulky, světlý/tmavý a česká čísla, neznámé hodnoty. Odděl skutečnou interakci od pouhé kontroly rozložení.
10. AT-14: ověř údaje z předání, CI nenahrazuj praktickým dojmem.

Vrať jeden Markdown report **RESONETH_ALPHA18_GUI_RETEST.md**, prostředí/čas/verze/SHA, tabulku všech AT-01–14 a všech 20 původních ID alpha.17 s výsledky OPRAVENO / ČÁSTEČNĚ / TRVÁ / NEOVĚŘENO (u záměrné náhrady popiš nový očekávaný výsledek), kroky, důkaz, četnost, prioritu a případné nové regrese. Uveď skutečné časy, matici viewportů, neprovedené testy, součty, testovací změny a obnovu. Nevkládej soukromé cesty, historii, IP a přístupové údaje do reportu pro GitHub.
