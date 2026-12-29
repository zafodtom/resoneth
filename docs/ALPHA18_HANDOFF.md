# Resoneth alpha.18 — start and model handoff

Authoritative scope: [ALPHA18.md](ALPHA18.md) E01–E07 and two-block realization in section 10. Scope approved on 2026-12-29. This is a ready-to-copy instruction, not implementation evidence.

## New chat — GPT-6.3 Astra High

Pokračuj ve vývoji Resoneth 0.9.0-alpha.18 — Library & Workflow Simplification v repozitáři **zafodtom/resoneth**, větev **dev**. První model jsem zvolil GPT-6.3 Astra High. Kompletní rozsah E01–E07 (46 požadavků) a rozdělení A/B jsou schválené.

1. Načti skutečný stav GitHubu, ověř aktuální dev HEAD a CI. Přečti nejprve docs/ALPHA18.md včetně §10, AGENTS.md, README.md, ARCHITECTURE.md, DECISIONS.md, ROADMAP.md, docs/HARDWARE.md, docs/ACCEPTANCE_0.7-0.9.md, docs/ALPHA17.md, docs/ALPHA17_RESULTS.md, docs/ALPHA16_IMPORT_REFACTORING.md a docs/ALPHA15.md. Prostuduj aktuální metodiku Trimenor (zafodtom/trimenor, docs/ai-workspace/METHODOLOGY.md a knowledge/README.md). Schválený alpha.18 rozsah má přednost před rozpornými staršími návrhy. Výchozí executable alpha.17 e8c2b65b, dokumentační commit může být novější, žádná implementace alpha.18 dosud.
2. **Proveď blok A**, nikoliv pouze analýzu nebo návrh. Prioritně nový datový model bez Vydání, bezpečná migrace v7 → v8, indexace vícediskových alb, kompletní funkční průvodce importem, existující identita interpreta, společný základ GUI a playlistů, správná hierarchie Studia, API hudebních tipů, jednotný DR lifecycle a zásadní výkon/kontrakty. Přesná alokace ID a podmínka A jsou v §10. Zachovej audio, protokol 1, track ID, všechny uživatelské údaje, Core/Worker bezpečnost, no-clobber, potvrzovaný úklid a obnovu. Pracuj po velkých funkčních celcích bez mezilehlého schvalování v rozsahu. Měř na syntetických datech před a po, přidávej potřebné regresní testy, commituj do dev.
3. Pokračuj autonomně až k funkčnímu coherent kandidátovi A. Ověř klíčové testy, Checks a relevantní Windows CI na přesném SHA. Zaznamenej výsledky, aktuální commit, úplné/částečné/neověřené ID a přesný zbytek pro B do ALPHA18.md a acceptance. Pokud se objeví skutečný blokátor/limit, dolož stav a ulož bezpečný checkpoint, žádná nepodložená tvrzení.
4. **Na gate A se zastav a ukonči odpověď.** Nepokračuj do B, nepřipravuj finální NAS ZIP. Ve stejném chatu ručně přepnu model na GPT-6.2 Sol High. Model nepřepínej sama. Dodej stručný předávací stav a pokyn k pokračování B.

Pracuj pouze v izolovaném prostředí asistenta a na GitHubu. Žádné zásahy do mého PC, NAS, fyzických playerů a skutečné knihovny. Syntetická data pro zápis, mazání a zátěž. Žádný merge main, tag, release ani produkční deploy. Zachovej read-only běžnou knihovnu, source/staging/target bezpečnost, DSD zápis uzavřený, potvrzení publikace/odstranění originálů a recoverability. NAS nasadím a otestuji sám po dokončení B.

## Same chat — after manual switch to GPT-6.2 Sol High

Přepnul jsem model na GPT-6.2 Sol High. Pokračuj **blokem B** podle [ALPHA18.md](ALPHA18.md) §10 a skutečného předávacího stavu bloku A. Načti aktuální dev, ověř HEAD, CI, evidence, zbytek požadavků a již provedené změny. Dokonči sjednocení GUI, drobné opravy Playeru a Přehledu, DR ovládání, vizuální konzistenci, cílený výkon a kompletní audit/regrese. Zkontroluj všech 46 požadavků a AT-01–14, oprav nalezené regrese, zachovej schválené kontrakty a rozhodnutí. Dokonči dokumentaci a verze, skutečné CI Checks a Windows na finálním SHA dev, ZIP Thor z přesného zeleného SHA s kontrolním součtem a upgrade/backup/rollback, cílený prompt pro Dot. Pracuj po velkých celcích do konce, v izolaci a na GitHubu. Bez nasazení, merge, tagu nebo release. Já provedu praktickou akceptaci.

Pokud A skončil dříve kvůli limitu či chybě, nejprve ověř, zda splnil gate A. Nepovažuj neprovedené zásadní změny za hotové. Závažný nedokončený kus reprojektuj pouze ve schváleném rozsahu nebo předlož konkrétní důvod potřebného silnějšího modelu. B předává finální kandidát jen s doloženým stavem.
