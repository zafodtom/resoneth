# Alpha.19 · plán a předání / plan and handoff

**[Alpha.19 A · výsledky / evidence](ALPHA19_A.md)** · Po ručním přepnutí na GPT-6.2 Sol High pokračovat blokem B. Nejprve ověřit aktuální dev HEAD, Checks a Windows Player, načíst ALPHA19.md a výsledky A včetně omezení E00. Dokončit zbývající body B01–B07 a zastavit po předání kandidáta. / Manual switch only. Verify the current SHA before B.

[Schválený rozsah a akceptace](ALPHA19.md). 30. 12. 2026. A01 dokumentace, A02 porovnání, A03 párování, osoby a transakce, A04 Studio, A05 průvodce, A06 obaly, Artwork, Singles a cíle, A07 obnova a originály, A08 katalog/playlisty, A09 diagnostika disků, A10 izolovaná regrese a přesné CI. B01 knihovna, B02 ergonomie, B03 responzivita, B04 retest nálezů, B05 výkon, B06 regrese, B07 dokumentace, CI a kandidát. [Výchozí AT-01–14](ALPHA18.md) přebírají nové kroky z E00.3.

## 9. Dělení práce na dva modely

### BLOK A – GPT-6.3 Astra High

První fáze nového chatu, nikoli pouhá analýza po schválení E00.

1. E00: koncepce Studia/importu, potvrzení otevřených rozhodnutí, ucelený dokument a mapa ID.
2. Funkční společné komponenty porovnávání a tabulkového editoru + bezpečná práce s návrhy, párováním, uložením skutečných záznamů, importní vs studiový kontext (ST-01–05, IMP-07–15, IMP-16–19).
3. Funkční změny průvodce: výběr audio a příloh, relevantní režim, stav Workeru, bezpečná publikace, rozhodnutí o originálech (IMP-03–06, IMP-22, IMP-24–28; N-03/N-04). Základ společného layoutu tak, aby šel v B dokončit bez dalšího zásahu do logiky.
4. Základ společné architektury knihovny/playlistů, zachování stavu filtrů/řazení a funkcí front (GUI-05–09, GUI-10–12); strom Studia (GUI-15–16).
5. Diagnostika N-01/DATA-001. Pokud a pouze pokud je chyba resolveru prokazatelná, opravit s testy; nejasný konkrétní produkční případ označit k read-only podkladům vlastníka.
6. Zásadní regresní, bezpečnostní a datové testy E06. Kritické blokery, které nelze přenechat kosmetické fázi, vyřešit před předáním.
7. Skutečné commity do dev v logických celcích; ověřit relevantní Checks a Windows CI na přesném konečném SHA A (ne jiný commit). Aktualizovat docs/ALPHA19_A.md a handoff, uvést skutečný stav každého ID (dokončeno / částečně / zbývá / blokováno), důvody a reprodukci.
8. STOP. Nepřecházet do bloku B, nevytvářet finální NAS balíček.

### BLOK B – GPT-6.2 Sol High

Vlastník ve stejném novém chatu ručně přepne model teprve po dokončení A.

1. Načíst skutečný commit a výsledky handoffu A, ověřit dev HEAD a CI; dokončit všechny zbývající schválené body v rozsahu alpha.19.
2. Finální UI: rozměry a symetrie sloupců, jednořádkové hlavičky, názvy bez rámečků, mezery a akce (GUI-01–14 v části neuzavřené A). Studio layout, kompaktní DR, mobilní tabulky, sjednocení modálních oken, pravidelná mřížka obalů (IMP-01–02/20–23), ergonomie průvodce.
3. R-01, R-02, N-02, TEXT-001 a zbytkové UX vady v rozsahu reportu; ověřit N-03/N-04 a funkční integraci po změnách.
4. Cílené měření a doladění výkonu E05, celková regresní sada E06, kontroly browseru a skutečná akceptační evidence.
5. Dokumentace: docs/ALPHA19_B.md, výsledky testů, CHANGELOG, verze 0.9.0-alpha.19 a instalační/rollback instrukce; aktualizace matice všech ID a seznamu případných výjimek pro vlastníka.
6. Skutečný commit dev, přesný SHA, úspěšné Checks a relevantní Windows CI na stejném SHA. Pokud dokumentační změny vytvoří nový SHA, ověřit právě finální SHA. Teprve poté sestavit NAS/Thor kandidáta podle existujícího ověřeného postupu; ZIP, SHA-256, ověření obsahu, manifest/konfigurace, DB backup a rollback postup. Připravit krátkou akceptační sadu pro vlastníka a prompt pro Dot (read-only).
7. STOP po předání: žádný merge do main, tag, release ani nasazení. Kandidát se předává k praktické akceptaci; pokud závazný gate neprošel, kandidáta neoznačovat za ověřený a výslovně uvést blokery.

Rozdělení je záměr implementace: přesnou hranici upřesní skutečná koncepce a stav po A. Žádný požadavek nesmí zmizet jen proto, že zahrnuje obě fáze.

## 10. Pravidla práce platná pro oba modely

- Pouze izolované vývojové prostředí a GitHub. Žádné zásahy do PC vlastníka, Thor/NAS, hudební knihovny a fyzických přehrávačů, žádné nasazení.
- Destruktivní, zápisové, fault, migrace a souběhové scénáře jen synteticky. Read-only evidence reálné knihovny z reportu nebo od vlastníka; žádný nový přístup k NAS bez výslovného souhlasu.
- Zachovat Git workflow Trimenor, dev; žádný merge main, tag nebo GitHub Release.
- Po koncepčním potvrzení pracovat autonomně po funkčních celcích, bez mezilehlého schvalování již schválených bodů. Skutečné změny, commity a testy, ne pouze návrhy nebo slib jejich provedení.
- Veškeré nedokončené/jen částečně doložené body přiznat. Neoznačovat zelené CI za praktickou akceptaci skutečného NAS.

**English.** Stop after A. Switch manually only after reviewing evidence. B owns final UI, performance, regression, version and verified NAS archive. No deployment, merge, tag or release.
