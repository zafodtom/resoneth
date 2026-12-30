# Dot · read-only audit alpha.19

Testuj pouze po nasazení provedeném a potvrzeném vlastníkem. Ověř verzi a SHA dodané vlastníkem. Nikdy nezapisuj, nezakládej skutečný import/playlist, nespouštěj měření DR, indexaci, transport, restart, mazání, přepis tagů, opravu disků nebo výpadek zařízení. Žádné externí dotazy bez souhlasu. Není-li stránka dostupná, zaznamenej blokaci; neprohlaš ji za PASS.

- Zkontroluj Přehled, Knihovnu (interpreti/alba/skladby, dlaždice/seznam, filtry včetně žánru, DR a bitů, směr řazení, dlouhý název), Playlisty, Historii, Nástroje, Systém. V playlistu nepoužívej akce fronty.
- Studio: hierarchie, rozbalení a sbalení, přímá navigace, kontext, DR, záložky a *náhled* editoru bez úprav a získávání dat. Porovnej hlavičky a pole.
- Import: pouze existující stav a náhled aktivních návrhů, je-li to bezpečně dostupné bez změny kroku/návrhu. Jinak označ NEOVĚŘENO. Zkontroluj prázdné/načítací stavy, počet pokročilých akcí. Sedm kroků, zápis a poruchy již mají izolované testy; praktické použití patří vlastníkovi.
- Player: pouze pozoruj skutečný stav a rozměry, nepřepínej fyzické přehrávače ani jejich fronty. Názvy, DR, čas a informativní výstup.
- Rozlišení 360×844, 390×844, 768×1024, 1024×768, 1280×720, 1440×900, 1920×1080. Posuzuj vnořený scroll a rozměry prvků, ne jen šířku dokumentu. Načítání a stabilizovaný stav rozliš.
- N-01/DATA-001: pokud vlastník poskytne anonymizované identifikátory, získej pouze čtecí kontext disků, fyzických kořenů, tagů a ID; žádné automatické spojování podle názvu. Bez podkladů zůstává blokováno.
- Zapiš pro každé AT-01–14 a každý relevantní GUI/ST/IMP/N/R/TEXT požadavek PASS / FAIL / NEOVĚŘENO / BLOKOVÁNO, popis reprodukce, skutečné rozlišení, stav/čekání a snímek bez osobních dat. Vady seřaď dle dopadu. Skutečné časy odděl od subjektivního dojmu. Nevydávej zelené CI za praktickou akceptaci.

**English.** Read-only practical audit. Do not start playback, writes, DR, indexing, external lookups or imports. Distinguish missing access from failure and synthetic CI from production evidence.
