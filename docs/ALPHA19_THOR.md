# Thor · aktualizace z 0.9.0-alpha.18 na 0.9.0-alpha.19

**Pouze vlastník.** Kandidát je zdrojový ZIP vytvořený z úplného git stromu dev na přesném SHA, nikoli hotový obraz ani release. Protokol 1 a SQLite 8 zůstávají. Žádné automatické mazání, indexace celé knihovny nebo změny audiořetězce kvůli aktualizaci.

## Kontrola před instalací

- Stáhněte artefakt Resoneth-Thor z konkrétního úspěšného běhu Checks. Rozbalte obal Actions do pracovní složky. Obsahuje vnitřní ZIP, SHA-256 a JSON manifest. Porovnejte SHA v manifestu s přesným **dev HEAD z předávací zprávy** a ověřte, že Checks a Windows Player prošly na stejném SHA. Artefakt je dočasný a nevytváří release. Nepoužívejte mezikrok A.
- Ve Windows ověřte vnitřní ZIP pomocí `Get-FileHash .\Resoneth-0.9.0-alpha.19-Thor-*.zip -Algorithm SHA256` (porovnat celý otisk ze souboru .sha256). Rozbalte do nové složky mimo hudbu, databázi, IPC i původní zdroje. Ověřte VERSION, oba Dockerfile, compose.yaml a .dockerignore. Manifest neobsahuje konfiguraci, data ani zvukové soubory.
- Pozastavte přísun nových alb. Dokončete nebo bezpečně odložte import, zpracování obalů, měření DR, indexaci i případná rozhodnutí o originálech. Nevyvolávejte mazání kvůli aktualizaci. Uložte editaci a zastavte přehrávání.
- Z privilegovaného SSH shellu DSM v novém zdrojovém adresáři spusťte `sh scripts/alpha19-preflight.sh`. Jde o konzervativní kontrolu stavu alpha.18/v8, hranic obou služeb, nečinnosti a online zálohu SQLite s testem obnovy mimo živou DB. Při STOP nepokračujte. Ručně ověřte zděděná ACL v DSM i skutečná práva k mazání. Skript neověřuje fyzická zařízení ani neumí zaručit ACL samotného NAS.
- Zaznamenejte ID obou běžících obrazů a projekt Compose. Ponechte oba staré obrazy pro rollback. V původním pracovním adresáři a se stejnými parametry -p, -f, --env-file ověřte `docker compose config --quiet`, `docker compose ps`, `docker compose images`.

## Konzistentní záloha a aktualizace

1. Bezprostředně před zastavením znovu zkontrolujte nečinnost, příprava importu se může rozběhnout automaticky. V původním projektu zastavte obě služby (`docker compose stop core import-worker`). Ověřte zastavení. Zálohujte celý původní zdrojový strom, lokální .env a Compose, oba obrazy, /data včetně případného WAL a SHM a oba IPC adresáře včetně journal a receipt a práv UID/GID/ACL. Uchovejte také ověřený snapshot hudebního sdílení (_nove, _import i cílové stromy), mimo kontext sestavení. Online SQLite kopie z preflight sama nestačí k obnově celé soustavy. Ověřte integritu na samostatné obnovovací kopii.
2. V původním pracovním adresáři nahraďte zdrojové adresáře core, worker, protocol, control, deployment a VERSION a .dockerignore z rozbaleného kandidáta. Nepřenášejte staré node_modules, dist ani cache. Zachovejte místní konfigurační soubory a mounty. Porovnejte s přiloženým compose.yaml, **nepřepisujte vlastní nastavení**. Core: hudba RO, výsledky RO, data a požadavky RW. Worker: hudba a výsledky RW, požadavky RO, žádný /data, network_mode none, oddělené neprivilegované UID. TLS/proxy/porty zůstávají.
3. Ze stejného projektu proveďte postupně následující příkazy; při chybě zastavte.

```sh
docker compose config --quiet
docker compose build core import-worker
docker compose up -d --no-build core import-worker
docker compose ps
docker compose exec -T core python - <<'PY'
import json, urllib.request, os, sqlite3, pathlib
for route in ('health', 'import/status'):
    with urllib.request.urlopen('http://127.0.0.1:8080/api/v1/'+route, timeout=10) as r:
        data=json.load(r)
    if route=='health':
        assert data['status']=='ok' and data['version']=='0.9.0-alpha.19'
        assert data['schema']==8 and data['protocol']==1
    else:
        assert data['online'] and data['configured'], 'Počkejte na heartbeat Workeru'
    print(route, {k:data.get(k) for k in ('status','version','schema','protocol','configured','online') if k in data})
p=pathlib.Path(os.environ['RESONETH_DB'])
with sqlite3.connect(p.resolve().as_uri()+'?mode=ro', uri=True) as db:
    assert db.execute('PRAGMA user_version').fetchone()==(8,)
    assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
    assert not db.execute('PRAGMA foreign_key_check').fetchone()
    for table in ('tracks','albums','preferences','history','playlists','playlist_items','queue_entries','import_drafts','import_jobs','import_receipts','articles','external_links','contributors','roles'):
        print(table,db.execute('SELECT count(*) FROM '+table).fetchone()[0])
PY
```

Počkejte na heartbeat a kontrolu případně zopakujte. Při nesouladu zastavte a posuďte rollback. Při úspěchu ověřte původní HTTPS, tvrdé obnovení Control, počty knihovny, vazby, playlisty, historii, fronty, čekání na Play a zařízení. Proveďte akceptaci z [ALPHA19_DOT.md](ALPHA19_DOT.md) a AT-01 až AT-14. Zápisové, destruktivní a poruchové zkoušky pouze v oddělené syntetické knihovně, DB a IPC.

## Rollback na alpha.18/v8

Stejné číslo schématu **nenahrazuje konzistentní rollback**. Zastavte obě služby, uchovejte chybný stav stranou. Zkontrolujte případnou publikaci nebo čištění od zálohy proti journal, receipt a skutečnému obsahu cíle. Zvláště po append Singles nemíchejte starou DB s nově přidanými soubory. Při rozdílu nejprve rekonstruujte konzistentní stav; žádné automatické odstraňování platných alb. Obnovte odpovídající pár obrazů pod původními jmény, zdroje, konfiguraci, data včetně odpovídajícího WAL a oba adresáře IPC a potřebné ACL. Nespouštějte `down -v`, `prune` ani plošný rescan. Spusťte původní pár `docker compose up -d --no-build core import-worker` a ověřte health alpha.18/v8/1, integritu, počty, Worker a fronty. Další podrobnosti konzistentního postupu viz [alpha.18 Thor](ALPHA18_THOR.md), nikoli jeho příkazy specifické pro migraci v7.

**English.** Owner-only installation from the exact successful Actions artifact. Verify SHA-256 and both workflows, drain work, snapshot DB/IPC/music and both images, preserve mounts and privileges, rebuild both services, verify health and integrity. Restore a matching set on rollback; no automated deletion or full reindex. The build is not a release.
