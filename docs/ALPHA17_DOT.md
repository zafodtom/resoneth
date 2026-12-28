# Prompt pro Dot · opakovaný audit Resoneth 0.9.0-alpha.17

Po nasazení vlastníkem ověř v uživatelem určeném webovém rozhraní Resoneth všech 20 původních nálezů alpha.16. Použij běžné Control a dostupné nástroje prohlížeče. Nejdřív ověř verzi Core a Control, Worker, dostupná zařízení a rozsah přístupu. Zaznamenej SHA jen pokud je doložené. Při nesprávné verzi nevydávej kontrolu za test alpha.17. Výchozí nálezy a RT-01 až RT-14 jsou v docs/ALPHA17.md. Porovnej s původní zprávou, je-li k dispozici. Nevkládej soukromé cesty, přístupové údaje ani osobní historii do výstupu pro GitHub.

Na skutečném serveru používej čtení a vratné změny zobrazení. Nepřerušuj poslech. Neměň skutečnou frontu, playlisty, hodnocení, tagy, externí data, soubory, konfiguraci ani indexaci. Veškerý zápis, simulaci výpadku, import, úklid a obnovu zkoušej jen ve výslovně označeném izolovaném testovacím projektu se syntetickými daty. Když není dostupný, označ odpovídající část NEOVĚŘENO a pokračuj ostatními body. Nepovoluj poskytovatele ani neposílej soukromá data bez souhlasu.

## Kontrolní scénáře

1. BUG-001 · Otevři nepřipravený a připravený návrh. Počkej na automatický plán, zkus ruční náhled, pomalou odpověď, 504 a retry v testovacím prostředí. Ověř jedinou relevantní odpověď, změnu návrhu během čekání a ochranu potvrzení.
2. PERF-001 · Změř první a tři opakovaná otevření Skladeb, Vydání, hledání, dalšího tipu, duplicit, kontroly a plánu, při klidném a aktivním Workeru. Odděl kliknutí až použitelnost, API a počet požadavků, pokud je vidíš. Původně přes 13 s, přes 15 s, asi 18 s a přes 30 s podle obrazovky. Lokální benchmark není měření NAS.
3. UX-001 · Sleduj indikaci konkrétní akce při získávání údajů, hledání, prázdném dialogu a náhledu. Zkontroluj chybu, zotavení a možnost dál pracovat.
4. BUG-002 · Ve Studiu porovnej počet v záhlaví a tabulce vydání s 25 skladbami, včetně načítání. Hledej undefined a null.
5. BUG-003 · F5 ve Skladbách s filtrem, řazením a pozicí, ve Studiu v detailu, v historii a importu. Zkus přímý odkaz, zpět i vpřed.
6. CONS-001 · Přepínej potvrzeně online a offline zařízení. Pomalá odpověď nesmí krátce hlásit Offline ani ukázat jiný Player.
7. CONS-002 · Při prvním otevření importu odliš čekání na konfiguraci, vypnutý a nedostupný Worker.
8. BUG-004 · V prázdném článku alba otevři Získat údaje. Porovnej Player, Knihovnu, Studio a možnosti v návrhu. Bez automatického převzetí údajů.
9. UX-002 · Porovnej seznam a karty dvou vydání a CD1/CD2. Ověř viditelné rozlišení edice, roku, disků, formátu a dostupnost celé cesty.
10. UX-003 · Ihned otevři Formát i Žánr, zkus výběr, reset, změnu při čekání a ověř počty.
11. UI-001 · Při šířce 390 px otevři strom, katalog a inspektor Studia. Ověř dostupný detail a zachování výběru po změně šířky.
12. UI-002 · Při 390 a 768 px projdi všechny hlavní sekce, vyhledávání a výběr zařízení bez vodorovného rolování stránky.
13. UX-004 · Přepni z návrhu A na Originály po importu B a na chybové úlohy. Zkontroluj oddělený detail, prázdné stavy a porovnání souborů bez odstranění.
14. UX-005 · Ověř jednu volbu u 18 skladeb stejného interpreta, hosty, různé identity, kompilaci a soundtrack. Vazbu fotografie ověř jen na testovacím albu.
15. DATA-001 · Zkontroluj vydání 2 CD, 25 skladeb, opakovaná čísla, neznámý disk, tagy a obal v Playeru i Studiu. V testu ověř pořadí při přidání celého vydání. Nezaměňuj chybná data za chybu GUI.
16. TEXT-001 · Projdi 0/1/3/5/22 566, desetinné čárky, čas, rok, bit, kHz, DR a důvody kontroly délka/žánr. Ověř nulu a neznámou hodnotu.
17. UX-006 · Jen v izolaci vytvoř druhý playlist se zpožděnou odpovědí a sleduj aktivní ID, F5, přidání, kopii fronty, přejmenování, pořadí a odstranění výhradně vlastního testovacího seznamu.
18. UX-007 · Z filtrované Historie otevři statistiky a vrať se. Z různých sekcí otevři Ctrl+K, výsledek, zpět a Esc. V testu ověř přidání do fronty bez zavření hledání.
19. IMP-001 · Samostatný Výběr hudby je skryt. Ověř ikonu 100 v Přehledu a Playeru, spuštění pouze v testu. Zkontroluj také Stop, seek, načítání fronty a upozornění na nahrazení cíle.
20. MISS-001 · Pouze v izolaci připrav legacy případ. Ověř výběr přesné složky, nový důkaz, potvrzení rozsahu a samostatné potvrzení celé složky. Při nedostatku důkazů, záměně složky, odkazu, souběhu nebo změně cíle musí operace skončit bezpečně i ve vynuceném režimu. Při přerušení se nesmí mazat automaticky. Nedostupnou přípravu označ NEOVĚŘENO.

## Výstup pro vývojový chat

Projdi Player, Studio, Import, hlavní menu, dialogy a fokus na 390×844, 768×1024, 1024×768, 1280×720, 1366×768, 1600×900 a 1920×1080 podle dostupnosti. Rozliš skutečné zařízení, emulovaný viewport a pouhý odhad. Uveď dostupné barevné režimy a čitelnost.

Vrať jeden Markdown report RESONETH_ALPHA17_GUI_RETEST.md se souhrnem prostředí, časem a tabulkou přesně 20 původních ID. Pro každý uveď původní projev, skutečné kroky, očekávání, výsledek, důkaz, počet pokusů, stav OPRAVENO / ČÁSTEČNĚ / TRVÁ / NEOVĚŘENO a prioritu. U jednorázových problémů odliš „nereprodukováno“ od doložené opravy. Přidej naměřené časy, matici RT-01–14, pokrytí rozlišení a nové regrese s reprodukcí. Součty musí souhlasit. Uveď změny a obnovu testovacího stavu, neprovedené testy a doporučené pořadí oprav. Zvuk bez fyzického poslechu nepotvrzuj. Neprováděj opravy ani nasazení.
