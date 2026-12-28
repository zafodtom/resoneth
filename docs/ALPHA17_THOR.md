# Thor · aktualizace z alpha.16 na 0.9.0-alpha.17

Balíček obsahuje zdrojový strom konkrétního commitu pro sestavení obou kontejnerů. Neobsahuje konfiguraci serveru, hudbu, databázi ani hotové obrazy. Aktualizaci provádí vlastník. Přehrávače, TLS, reverzní proxy, audio a protokol se nemění. Po dobu restartu bude Core krátce nedostupný.

## Před aktualizací

1. Zkontrolujte SHA-256 ZIP proti průvodní zprávě. V PowerShellu použijte `Get-FileHash .\nazev.zip -Algorithm SHA256`. Rozbalte do nové složky mimo data a hudbu včetně skrytých souborů. Zkontrolujte VERSION, oba Dockerfile a [výsledky](ALPHA17_RESULTS.md). Na GitHubu ověřte zelené Checks i Windows Player pro commit z předání.
2. Zastavte přísun nových alb. Dokončete nebo bezpečně uzavřete rozpracované přenosy, měření DR, indexaci, přípravu, publikaci a úklid. Uložte editace a zastavte přehrávání. Nezahajujte žádné mazání kvůli aktualizaci.
3. V privilegovaném SSH shellu DSM z kořene rozbaleného kandidáta spusťte `sh scripts/alpha16-preflight.sh`. Jméno skriptu odpovídá původní verzi. Ověří jeden běžící pár, konfiguraci, v7, práva, Worker a vytvoří online SQLite zálohu s testem obnovy. Zaznamenejte cestu výstupní složky a počty. Při STOP, nedokončeném úklidu, nejasných ACL nebo více konfiguracích zastavte postup a vyřešte konkrétní stav. Nepřepisujte záznamy v DB ani IPC. Ručně ověřte zděděná práva k mazání v DSM, čitelnost ACL sama nestačí.
4. V původním pracovním adresáři Compose ověřte projekt příkazy níže. Zaznamenejte původní ID obou obrazů a zajistěte jejich uchování pro návrat před sestavením. Používejte původní název projektu, případné původní parametry -p, -f a --env-file i při všech dalších příkazech. Pokud se výpis liší od preflight, nepokračujte.

```sh
docker compose config --quiet
docker compose ps
docker compose images
docker inspect --format '{{.Name}} {{.Image}}' $(docker compose ps -q core import-worker)
```

## Aktualizace obou služeb

1. Bezprostředně před zastavením znovu ověřte nečinnost, příprava může běžet automaticky. V původním projektu spusťte `docker compose stop core import-worker`. Ověřte zastavení. Zálohujte konzistentní sadu včetně původních zdrojů, .env, Compose, lokálních změn, /data včetně případných WAL a SHM, obou adresářů IPC s journal a receipt a práv UID/GID/ACL. Uchovejte také ověřený snapshot hudebního sdílení včetně _nove a _import. Zálohy držte mimo kontext sestavení.
2. Ponechte původní pracovní adresář a konfiguraci. Do něj přeneste z rozbalené verze adresáře core, worker, protocol, control, deployment a soubory VERSION a .dockerignore. Nahraďte jen zdrojové adresáře, nepřenášejte staré node_modules, dist ani cache. Zachovejte místní .env a Compose. Porovnejte s přiloženým compose.yaml. U vlastních build kontextů ověřte, že sestavují nové zdroje. Zachovejte proxy, port, původní mounty, různé neprivilegované UID a zákaz sítě Workeru. Core má hudbu a výsledky RO, data a požadavky RW. Worker má hudbu a výsledky RW, požadavky RO a žádný přístup k /data.
3. Po validaci spusťte ze stejného projektu následující příkazy po jednom. Při chybě zastavte postup.

```sh
docker compose config --quiet
docker compose build core import-worker
docker compose up -d --no-build core import-worker
docker compose ps
docker compose exec -T core python - <<'PY'
import json, urllib.request
for route in ('health', 'import/status'):
    with urllib.request.urlopen('http://127.0.0.1:8080/api/v1/'+route, timeout=10) as r:
        data=json.load(r)
    print(route, {k:data.get(k) for k in ('status','version','schema','protocol','configured','online') if k in data})
PY
```

4. Po startu vyčkejte na heartbeat a kontrolu případně zopakujte. Očekávejte ok, 0.9.0-alpha.17, schema 7, protocol 1 a configured/online true. V případě potíží zkontrolujte lokálně `docker compose logs --tail=80 core import-worker` bez zveřejnění soukromých údajů. Ověřte původní HTTPS adresu, tvrdé obnovení Control, počty knihovny, playlisty, historii, fronty, čekání na Play a zařízení. Nespouštějte plošnou indexaci jen kvůli aktualizaci.
5. Ověřte RT-01 až RT-14 a provozní chování při souběhu. Měřte zvlášť síť/proxy, odezvu API, vykreslení a I/O. Zápis, mazání a přerušení ověřujte výhradně v oddělené syntetické knihovně se samostatnou DB a IPC. DSD zápis zůstává uzavřený. [Prompt pro Dot](ALPHA17_DOT.md).

## Návrat

Zastavte obě služby. Zachovejte neúspěšný stav stranou. Zkontrolujte případnou publikaci od zálohy proti journal, receipt a skutečnému obsahu cíle. Při rozdílu nejprve zrekonstruujte konzistentní stav. Nikdy automaticky nemažte vydané album. Obnovte odpovídající pár obrazů pod původními jmény, zdroje, konfiguraci, data včetně odpovídajícího WAL a oba adresáře IPC společně s ACL. Nekombinujte jednotlivý starý SQLite soubor s novějším WAL nebo IPC. Spusťte původní pár přes `docker compose up -d --no-build core import-worker`. Znovu ověřte health předchozí verze, integritu DB, Worker, počty a fronty. Bez down -v nebo prune.

**English.** Owner-operated paired upgrade from alpha.16. Verify the archive and both checks, drain work and run the existing preflight. Preserve the project, environment, ACLs, data, IPC, library snapshot and both images. Build both services in the original project and verify v7/protocol 1, health and heartbeat. Reconcile any publication before restoring the complete matching set. Destructive tests require an isolated synthetic library.
