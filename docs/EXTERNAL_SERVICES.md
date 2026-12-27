# Resoneth alpha.8 · externí služby / external services

Core pracuje s originální hudbou pouze pro čtení. Dávku spouští uživatel. Pro prvotní zkoušku použijte malou oddělenou knihovnu a nechte automatické propojení vypnuté. Vyhledání předává zapnutým zdrojům jméno interpreta a název alba. Text skladby se hledá jen na vyžádání.

## Získat údaje / Quick lookup

Studio → album → Získat údaje vyhledá kandidáty pro chybějící vazby a načte dostupné náhledy již propojeného alba i jeho preferované edice. Wikidata nabídne volbu článku, u potvrzené vazby získá článek přímo. Pro hledání nové vazby specifické pro vydání použijte Vyhledat konkrétní edici. Potvrzení ID nemění ruční tagy. Krátké čekání na detail může klient jednou zopakovat. Diagnostika je v Systému.

The album action reads existing release links as well. Temporary provider previews expire and do not overwrite local edits. New links require confirmation.

## Nastavení Core

| Služba | Konfigurace | Omezení v Resonethu |
|---|---|---|
| MusicBrainz | Volitelný, výchozí stav vypnuto i při přechodu z alpha.7 | Nejvýše 30 požadavků/min. Jediný zdroj automatické shody vydání. |
| Discogs | RESONETH_DISCOGS_TOKEN_FILE nebo RESONETH_DISCOGS_TOKEN | Nejvýše 30 požadavků/min. V aplikaci nejsou potřeba údaje účtu. |
| TheAudioDB | RESONETH_AUDIODB_ENABLED=1 | Vývojový režim, nejvýše 30 požadavků/min. |
| iTunes | Vestavěný volitelný zdroj | Nejvýše 20 požadavků/min. Digitální vydání, bez ukázek a obrázků. |
| Wikidata, Wikipedia, Commons | Podle zvolené operace | Vlastní vazba Wikidata má přednost při načítání článku. |
| Cover Art Archive | Vydání s potvrzeným MBID | Vyžádaný obal konkrétního vydání. |
| LRCLIB | Na vyžádání v detailu skladby | Externí text se neukládá jako ruční údaj. |

Pro Discogs připojte do Core samostatný soubor s tokenem pouze ke čtení, například do /run/secrets/discogs_token. V konfiguraci Core nastavte RESONETH_DISCOGS_TOKEN_FILE na tuto cestu. Soubor ponechte mimo repozitář, hudební knihovnu, zálohovanou konfiguraci a sdílený webový adresář. Core jej načte při spuštění. Chybějící nebo vadný soubor službu vypne i v přítomnosti druhé proměnné. Po změně tokenu spusťte Core s novou konfigurací.

V části Systém → Externí zdroje → Nastavení poskytovatelů lze vypnout a zapnout nakonfigurované volitelné zdroje, otestovat spojení a upravit pořadí vyhledávání. Nastavení se uchová při restartu. Vypnutí zachová potvrzené vazby. Po chybě přihlášení lze zopakovat test. Při probíhajícím požadavku vyčkejte, aktivní dávku před přepnutím pozastavte. Přehled úplnosti počítá výsledky již evidované pro dané pole. Nevypovídá o počtu dosud nezpracovaných alb.

V detailu interpreta můžete načíst externí diskografii. Zdroje se zkoušejí v pořadí Discogs, MusicBrainz a TheAudioDB, vždy pouze s dostupným potvrzeným ID. Zobrazuje se nejvýše 100 položek prvního úspěšného zdroje. Výsledky mohou být neúplné a liší se podle katalogu. Nevytvářejí lokální alba. V databázi zůstává stav kontroly, čas a platnost, nikoli výpis diskografie z tohoto náhledu.

## Source and retention notes

This application uses Discogs’ API but is not affiliated with, sponsored or endorsed by Discogs. ‘Discogs’ is a trademark of Zink Media, LLC.

- [Discogs terms](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use). Display source links alongside data. Cache only the selected factual release fields for up to six hours. No artist profiles or artwork in that cache. The operator snapshot removes temporary values.
- [MusicBrainz data](https://musicbrainz.org/doc/About/Data_License) and [request policy](https://musicbrainz.org/doc/Web_Service). Core data and supplementary content have different terms. Keep the application identifier and contact in outbound requests.
- [TheAudioDB free API](https://www.theaudiodb.com/free_music_api) and [terms](https://www.theaudiodb.com/docs_terms_of_use.php). Development use only in this configuration. No assumption of permission for app-store distribution.
- [Apple search API](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/). Use only identifiers and descriptive text. Do not copy previews or promotional artwork.
- [Wikimedia guidelines](https://foundation.wikimedia.org/wiki/Legal%3ADeveloper_app_guidelines). Preserve source links, license, author and modification notices. Review individual images separately.
- [Cover Art Archive](https://coverartarchive.org/) images retain their individual rights. [LRCLIB](https://lrclib.net/docs) access does not establish a right to republish lyrics. No redistribution clearance is claimed.

Use Studio → Komunikace to review outcomes and retry times. Connection tests for the four search adapters use fixed queries or account verification. They do not prove a specific album match. Review current terms and quotas before distributing content or expanding beyond personal development use.

## Alpha.11 · Audit adaptérů FIX-15

Ověřeno podle kódu adaptérů a simulovaných odpovědí. Dostupnost údajů pro konkrétní nahrávku závisí na samotné službě.

| Zdroj | Cíl a rozsah potvrzení | Omezení |
|---|---|---|
| Discogs | Interpret, album nebo edice. Jméno, profil, členové, žánry, styly, rok, kredity a vydavatel podle druhu záznamu. | Seznam skladeb je náhled. Potvrdit lze názvy u jednoznačných pozic disk + skladba. |
| iTunes | Interpret nebo album a jeho vydání. Název, žánr, u alba také datum a interpret. | Počet a výpis skladeb jsou pro porovnání. Bez audioukázek. |
| TheAudioDB | Původ, aktivita, životopis, žánr a styl interpreta. Popis, datum, štítek a kredity alba. | Pole bez vrácené hodnoty nelze vybrat. |
| MusicBrainz | ID interpreta, skupiny vydání, vydání a nahrávky. Vybraná pole včetně osobních rolí podle typu. | Jen při povoleném adaptéru. |
| Wikidata | Strukturované údaje po ověření typu položky. | Rozlišení cíle a zdroje před zápisem. |
| Wikipedia a Commons | Jazyková varianta úvodu a fotografie s uvedením zdroje a licence. | Odkaz na záznam a lokální soubor patří k sobě. |
| LRCLIB | Náhled textu skladby na vyžádání. | Automatické ukládání vzdáleného textu se nezavádí. |

Výběr se ověřuje proti krátkodobému náhledu, cílové identitě a revizi. Šestihodinová životnost se týká dočasných údajů Discogs. Výslovně potvrzená fakta zůstávají i po restartu. Automatická obnova nesmí přepsat uživatelem vymazané pole. Ruční oprava cizího textu zachovává dostupnou atribuci. UI odlišuje chybějící údaje a nepodporované položky u tří srovnávaných adaptérů.

EN · Explicitly selected fields persist independently of temporary provider responses. Offline fixtures exercise the application contract. No live entitlement, completeness or redistribution rights were verified.

Import alpha.14 využívá stejnou operaci compare. Detail vydání a seznam pozic jsou krátkodobé, bez uložení surové odpovědi. Výslovně vybraná faktická metadata do návrhu (názvy, interpreti, číslování a dostupná pole vydání) se ukládají s původem; žádné audio ukázky, vzdálené obaly ani profily se při této operaci nekopírují. MusicBrainz recording ID má samostatné potvrzení. Nenahrazuje se ručně editované pole, včetně ručně odstraněné hodnoty. Offline import zůstává nezávislý na externích službách.

Alpha.14 fourth series: explicit track-scoped factual credits / ISRC when supplied; no inference of authors from album-level credits. Local draft lyrics use existing sidecar/tag mechanism; explicit LRCLIB lookup remains transient. CAA is available only for an explicitly confirmed MusicBrainz release ID and explicit art selection. The bounded JPEG bytes and source credit are retained in draft/manifest and published as cover.jpg only on confirmed new-album import. Images retain their individual rights; no redistribution clearance is claimed. Discogs / iTunes promotional artwork is not copied.
