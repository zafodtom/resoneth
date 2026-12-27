# Resoneth 0.9.0-alpha.13 — Library Ingest & Quality Management

Stav: schválená koncepce S01–S09, dokumentační příprava. Implementace dosud nezahájena. Výchozí kód alpha.12: 702fa6f (Checks 52029672584 PASS); údržba uzavřena v 80ed39a. Fyzické kontroly alpha.12 zůstávají dle ALPHA12.md. Česká specifikace autoritativní; English summary below.

## S01 — Příjem
- S01-01–10: automatická detekce složek v `_nove`, více alb, čekání na dokončení kopírování, předanalýza pouze čtením, rozdělení/sloučení nejasných skupin, trvalý rozpracovaný návrh, ruční potvrzení, opětovné využití Studia, žádné automatické mazání/přepisování, priorita přehrávání. Externí dotazy a DR až na vyžádání nebo v průvodci.
## S02 — Identita a struktura
- S02-01–13: Artist/Album/Release odděleně, identita a původ hodnot, konflikty k potvrzení. Interpret / Interpret - Album (původní rok) [FLAC|Hi-Res|DSD], případně označení remasteru/vydání. Hi-Res znamená >16 bit nebo >44,1 kHz, nikoli ověřený mastering. Mixed je kandidát k upřesnění. Přesné parametry a původní médium odděleně v DB.
- CD1, CD2 pro vícedisk i SACD/digital; jednodisk bez CD1. Zachovat diakritiku v metadatech, bezpečné názvy FS (AC/DC -> AC-DC). Normalizované hledání interpretů včetně obráceného pořadí jmen, aliasů a drobných překlepů; nejednoznačné identity neslučovat automaticky.
- Povinné interpret, album, typ, název a interpret skladby, čísla skladby/disku; rok a žánr doporučené, nevymýšlet hodnoty. Nezakládat nevlastněná vydání do aktivního katalogu. Zachovat existující strukturu, OST, _Singles, VariousArtists pro kompilace; _Data ignorovat.
## S03 — Duplicity a kvalita
- S03-01–14: porovnání normalizované identity, roku, počtu/délky skladeb, disků, externích ID a audio otisku; FLAC decoded audio MD5 ověřit. Porovnat technické parametry, DR, úplnost, materiály. Žádné univerzální skóre ani automatická náhrada. Zdůvodněné doporučení, uživatel rozhodne: nahradit, ponechat, obě vydání, doplnit materiály, odložit. Nemíchat mastering; zachovat uživatelské vazby.
## S04 — Metadata
- S04-01–14: Studio, jednotlivá/hromadná editace, dědičnost, konzistence, schválené změny pouze na pracovních kopiích. Zachovat neznámé tagy, ReplayGain a embedded art bez potvrzení změny. Technické hodnoty read-only; hodnocení, historie, playlisty, interní a externí informace v DB.
- Univerzální název `01 - Interpret - Název skladby.flac` (nebo .dsf), skutečný interpret skladby, nejméně dvě číslice, tři při >99 skladeb na disku. CD2/01...; _Singles původní číslo skladby ze zdrojového alba, nikoli pořadí složky; neznámé dohledat/ručně potvrdit. Kolize vyřešit před zápisem.
- ALBUMARTIST, ARTIST, ALBUM, TITLE, DATE (rok vydání), ORIGINALDATE, TRACKNUMBER/TRACKTOTAL po disku, DISCNUMBER/DISCTOTAL, GENRE, LABEL, CATALOGNUMBER; zachovat composer/ISRC/MB ID apod. Přesné DR tagy otevřené. Ověřit neměnnost dekódovaného audia, DSD zápis validovat samostatně.
## S05 — Externí informace
- S05-01–13: stávající Discogs, MB (volitelné), iTunes, TADB, LRCLIB; konfigurace, limity, cache, uložené hodnoty přednostně. Album vs Release, potvrzení hodnot, ochrana potvrzených údajů. Hlavní cover.jpg, vybrané další obaly v Artwork, embedded hlavní obal pokud bezpečné. Texty na vyžádání; AI odložena; externí diskografie není aktivní katalog.
## S06 — Analýza
- S06-01–17: sdílené analytické jádro NAS, integrita všech skladeb, formát/kodek/rate/depth/channels/duration, audio otisk, DR/peak/RMS/možný clipping. Číst existující reporty, ověřit kompatibilitu Foobar2000 DR; FFmpeg drmeter nepovažovat bez důkazu za ekvivalent. Track/album DR tagy a DB včetně metody/verze/data/audio identity. Nevytvářet resoneth_dr.txt; volitelně zachovat foo_dr.txt, porovnat rozdíly.
- DSD analýza definovanou PCM konverzí pouze pro analýzu (rate/filter/gain dokumentovat); přehrávání beze změny. Nízká priorita, jedna skladba současně, pause/resume, cache podle audio identity, žádná změna audio obsahu. Budoucí spektrální analýza/upsampling/lossy/effective bit depth/mastering mimo implementaci; cutoff není důkaz.
## S07 — Doprovodné soubory
- S07-01–15: výběr jednotlivě/hromadně, all/none/default; hlavní obal root, Artwork pouze s obsahem. JPG/JPEG/PNG/TIFF/TIF/BMP/WEBP a PDF booklet do Artwork; TXT/NFO/LOG/foo_dr root nebo CD. LRC import. Neznámé nespouštět/nemazat. CUE/M3U/M3U8 default vyloučit, ručně vybrané kopírovat beze změny; žádné speciální zpracování (-07/-08/-09 odstraněny), viewer (-12) odložen. _Singles pouze audio, metadata/embedded art. Nevybrané zůstávají v _nove.
## S08 — Náhled a potvrzení
- S08-01–13: přesný strom, skutečné změny tagů, vybrané/vyloučené soubory, DB vazby, prostor/oprávnění, kolize/integrita, blokátory vs varování, explicitní potvrzení náhrady, čekání na bezpečný okamžik přehrávání, návrat ke krokům, revalidace změněného vstupu.
- Blokovat poškozené audio, nedostatek prostoru/oprávnění, kolize a nevyřešenou ztrátu hodnocení/playlistů. Varovat chybějící obal/žánr/externí údaje, neověřené hi-res, záměrnou neúplnost, nevybrané soubory. Neodpovídající skladby vyřešit před náhradou. Zbytky _nove ponechat, explicitně smazat/ponechat/přidat později; evidovat dokončení proti opětovné detekci.
## S09 — Bezpečný import
- S09-01–18: oddělený omezený Import Worker na NAS; Core a Players nadále read-only media. _import pracovní adresář na stejném FS, editace kopií, ověření audia, _nahrazene zálohy nahrazených vydání bez automatické expirace, ruční odstranění a obnova. Trvalý journal, restart recovery, DB transakce, ochrana indexace, nezávislost na prohlížeči, provozní historie mimo katalog.
- Lock/revalidate/copy/tag/verify/structure/backup old/publish new/DB transaction/verify/cleanup successful source files. Bezpečné zrušení před kritickou výměnou; potom dokončit nebo rollback. FS rename + DB nejsou atomické, journal a recovery před indexací dotčených alb. _nove, _import, _nahrazene, _Data mimo index.
- Zachovat hodnocení, historii, playlisty, aktivní fronty, texty jen při shodě verze/časování, biografie/fakta alba/potvrzený žánr. Aktualizovat DR/technické údaje/ID vydání/cestu. Neodstraňovat automaticky playlist položku chybějící skladby. Záloha není aktivní katalog.

## Navržené implementační etapy (technické členění, nikoli další schválené funkce)
| Etapa | Výstup | Akceptace |
|---|---|---|
| E00 | Audit aktuálního kódu, schématu, indexace, Studio, Trimenor | doložený baseline, mapa změn a migrací |
| E01 | Model návrhu/import job, worker, hranice oprávnění | Core/Players nemohou zapisovat audio; izolované fixture |
| E02 | Detekce, stabilita kopírování, persistentní fronta | neúplná kopie neimportována; restart zachová návrh |
| E03 | Identita, duplicity, porovnání | nejednoznačnost vyžaduje potvrzení; žádná auto náhrada |
| E04 | Metadata, Studio, externí data | potvrzené hodnoty chráněny; žádný placený dotaz |
| E05 | Integrita, DR, audio identita | referenční DR validace, FLAC/DSD neměnnost; pause/resume |
| E06 | Názvy, struktura, materiály | multidisc, kompilace, Singles, kolize a výběr |
| E07 | Náhled a potvrzení | přesný diff, blokátory, revalidace, aktivní přehrávání |
| E08 | Bezpečný zápis/náhrada/recovery | fault injection v každé kritické fázi, rollback, zachované vazby |
| E09 | GUI, integrace, regrese | API/client kompatibilita, indexace, historie, playlisty, výkon |
| E10 | Praktická akceptace prvního alba | nejprve izolovaná kopie; skutečná knihovna jen po výslovném souhlasu |

## Otevřená technická rozhodnutí a hranice
Přesné ACL, uživatel/skupina/mounty, DB migrace, koordinace worker/Core a recovery kontrakt, algoritmus a licence DR, tag mapping a DSD bezpečnost vyřešit a ověřit před zápisem. Zachovat API v1 a přehrávání; případnou změnu SQLite v6 navrhnout s migrací, zálohou a testem obnovy. Žádný zápis do reálné knihovny, nasazení, merge, release, placené API bez souhlasu. Hromadná reorganizace/DR, spektrální analýza, booklet viewer, AI a starší FIX/DIAG odloženy. Všechny nové akceptační testy dosud neprovedeny.

## English summary
Approved S01–S09 cover incoming discovery, identity and naming, duplicate comparison, Studio metadata, existing external providers, integrity and validated DR analysis, selected accompanying materials, explicit preview/approval, and a restricted NAS import worker with durable recovery. Core and players remain read-only for media. No automatic replacement, destructive cleanup, audio modification, or bulk reorganization. Preserve user relationships and playback. E00–E10 are proposed implementation stages with acceptance gates above; technical decisions remain open. No implementation or production authorization is implied by this document.
