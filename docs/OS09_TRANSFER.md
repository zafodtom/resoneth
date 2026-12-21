# OS-09 · Přesun poslechu / playback handoff

## Výsledek auditu
Původní přesun kopíroval pouze aktuální a následující skladby. Po vytvoření nových
ID položek zůstávalo pořadí shuffle navázané na ID zdroje. Core přepsal cílovou
frontu ještě před ověřením MPD a zastavil zdroj před potvrzením pozice na cíli.
Při přenosu pauzy Agent ukládal pozici, ale vracel stav Stop.

## Přehrávač a API
Vyberte online cíl a stiskněte Přesunout. Cíl musí být online a synchronizován; může hrát, být pozastavený nebo zastavený.
Přesun nahradí cílovou frontu bez potvrzení.
Chcete-li starou frontu uchovat i po úspěchu, uložte ji předem jako playlist.
Zdroj si ponechá svou frontu. Po úspěchu je zastavený, web se přepne na cíl.
Oba přehrávače mají samostatná ID položek včetně duplicit a stejné pořadí,
kurzor, režim a původní pořadí pro vypnutí shuffle. Nejde o synchronizovaný poslech.

POST /api/v1/players/{key}/transfer vyžaduje target_id, source_revision,
target_revision, entry_id a state (play, pause nebo stop). replace_target je kompatibilní nepovinné pole bez vlivu na přesun. Starý web s pouhým target_id dostane 422, obnovte stránku. Změna položky,
stavu nebo revize před zahájením znamená odmítnutí. HTTP 200 s warning znamená
potvrzený cíl a nejistý Stop zdroje. Neopakujte automaticky příkaz při ztrátě HTTP odpovědi.

## Průběh a obnova
1. Core zamkne hráče ve stabilním pořadí a vyžádá potvrzení GPIO guardů OS-08B.
2. Do settings uloží transfer.pending.<target> s ID účastníků a starou revizí cíle R.
   SQLite v3 stačí. Není nutná migrace ani reindexace. Provoz je určen pro jediný Core worker.
3. Na cíl odešle nejvýše 11 položek od aktuální skladby s dočasnou revizí R+1.
   Původní cílová fronta v DB se nemění. Znovu ověří zdroj; pouze při Play/Pause jej pozastaví pro odečet času.
4. Cíl potvrdí položku, stav a pozici s tolerancí dvou sekund při Play/Pause.
   OS-09E: při Stop stačí potvrzené zastavené okno; bez Hold, Resume_at či Play.
   Neprázdná fronta a vybraná skladba se přenesou, ruční Play začne od nuly.
   Prázdný zdroj nelze přesunout. Při pauze drží Agent
   pozici lokálně a MPD zůstane zastaven do Play. Následující Seek upraví čekající pozici.
   Restart celého zařízení nadále znamená Stop bez automatického přehrávání.
5. Jediná transakce uloží úplnou cílovou frontu a odstraní záznam obnovy.
   Až potom Core pošle Stop zdroji (u již zastaveného pouze ověří stav). Pád po potvrzení DB může ponechat zdroj v pauze.
6. Před potvrzením DB se při chybě obnoví původní cílová fronta s revizí R+2 ve stavu Stop.
   Nejasně potvrzený Play se neopakuje. Zdroj po Hold zůstane v pauze.
   Při nedostupném cíli může dočasně pokračovat jeho lokální přehrávání.
   Po návratu cíle Core zastaví dočasné přehrávání, obnoví původní okno a uvolní ochrany.
   Během čekání jsou změny blokované na obou hráčích, ruční Stop z webu zůstává dostupný.
   Ověřte spojení, MPD i dostupnost souborů původního okna. Nemažte ručně záznam ani stav Agenta.

## Kompatibilita a ověření
Nasazení a praktické ověření jsou samostatný krok. Aktualizovat Core a web spolu,
pro plnou funkčnost poté oba Agenty. Starší cílový Agent bez paused_transfer může převzít
Play, přenos pauzy se odmítne před změnou fronty. Bez změny LCD, ALSA, MPD a GPIO zapojení.
Nedowngradovat během rozpracované obnovy. Pro případ návratu zálohovat zastavená data Core
a konfiguraci i kód Agentů. Starší verze nezná příznak obnovy.
Ověřit na obou zařízeních v obou směrech:
- skladba uprostřed fronty >100, pozice, předchozí skladby, duplicity, návrat ze shuffle,
- nahrazení aktivního a pozastaveného cíle bez dialogu, přepnutí webu, změna fronty ve druhém prohlížeči,
- Stop zdroj na Stop/Pause/Play cíl, bez autoplay, zachování kurzoru a ruční Play,
- pauza bez zvuku, následné Play a Seek, lokální tlačítko během přesunu a po něm,
- řízený výpadek na testovacích datech, obnova spojení, historie a nepřítomnost dvojího Play.
Automatické testy používají simulovaný MPD. Skutečná latence a případný krátký zvuk
při Play před dokončením seek vyžadují poslechový test.

## English
Core locks both players, fences GPIO and requires matching queue revisions without destination consent.
A temporary local window precedes the source hold. Verified target acceptance commits the
full queue, cursor, mapped shuffle baseline and removal of the small v3 recovery marker
atomically. The source retains its independent queue and is stopped only after commit.
Pre-commit failures roll back to the original destination with a newer revision, without
replaying Play. An unavailable target can continue locally until reconnect. Keep Core
single-worker and allow recovery to finish before downgrade. Upgrade both Agents for
bidirectional silent paused transfers. Owner confirmed functional acceptance on both devices, including stopped-source handoff. Acoustic and physical fault-injection checks remain deferred; see ACCEPTANCE_0.4.md.

