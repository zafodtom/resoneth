#!/bin/sh
# Run in a privileged SSH shell on DSM. No compose mutations, no music writes.
set -eu
umask 077
fail(){ echo "STOP: $*" >&2; exit 1; }
d(){ docker "$@"; }
set -- $(d ps -q --filter label=com.docker.compose.service=import-worker)
[ "$#" = 1 ] || fail "Expected exactly one running Import Worker"
worker=$1
label(){ d inspect --format "{{index .Config.Labels \"com.docker.compose.$2\"}}" "$1"; }
project=$(label "$worker" project)
set -- $(d ps -q --filter "label=com.docker.compose.project=$project" --filter label=com.docker.compose.service=core)
[ "$#" = 1 ] || fail "Expected exactly one paired Core"
core=$1
dir=$(label "$core" project.working_dir)
cfg=$(label "$core" project.config_files)
[ -d "$dir" ] && [ -f "$cfg" ] || fail "Review project path or multiple Compose overrides locally"
(cd "$dir" && d compose -p "$project" -f "$cfg" config --quiet)
for c in "$core" "$worker"; do
  d inspect --format '{{.Config.User}} {{.Image}} {{.State.Status}} {{range .Mounts}}{{.Destination}}:rw={{.RW}} {{end}}' "$c"
done
[ "$(d inspect -f '{{.HostConfig.NetworkMode}}' "$worker")" = none ] || fail "Worker network"
[ "$(d exec "$worker" id -u)" != "$(d exec "$core" id -u)" ] || fail "UID collision"
mount_info(){ d inspect --format "{{range .Mounts}}{{if eq .Destination \"$2\"}}{{.Source}}|{{.RW}}{{end}}{{end}}" "$1"; }
for dest in /music /import-results /import-requests; do
  a=$(mount_info "$core" "$dest")
  b=$(mount_info "$worker" "$dest")
  [ -n "$a" ] && [ "${a%|*}" = "${b%|*}" ] || fail "Mount mismatch $dest"
  case "$dest" in
    /import-requests) [ "${a##*|}:${b##*|}" = true:false ] || fail "Requests permissions";;
    *) [ "${a##*|}:${b##*|}" = false:true ] || fail "Mount permissions $dest";;
  esac
done
[ -z "$(mount_info "$worker" /data)" ] || fail "Worker data mount"
music=$(mount_info "$core" /music); music=${music%|*}
if command -v synoacltool >/dev/null; then
  for p in "$music" "$music/_nove" "$music/_import"; do
    synoacltool -get "$p" >/dev/null || fail "ACL read"
  done
  echo 'ACL readable. Review inherited delete rights locally before acceptance.'
else echo 'ACL not inspected. Production gate remains closed.'; fi
d exec -i "$worker" python - <<'PY'
import os
if not __debug__:raise SystemExit('STOP: Python assertions disabled')
assert os.geteuid()!=0 and not os.path.exists('/data')
assert os.access('/import-results',os.W_OK) and not os.access('/import-requests',os.W_OK)
assert os.access('/music/_nove',os.W_OK|os.X_OK)
print('Worker effective access OK, delete rights not proven')
PY
d exec -i "$core" python - <<'PY'
import os,sqlite3,json,tempfile,shutil,urllib.request,pathlib
if not __debug__:raise SystemExit('STOP: Python assertions disabled')
def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8080/api/v1/'+path,timeout=8) as r:return json.load(r)
h=get('health')
print(h)
assert h['status']=='ok' and h['protocol']==1 and h['schema']==8 and h['version']=='0.9.0-alpha.18'
s=get('import/status')
print('Worker online:',s['online'])
assert s['online'] and s['configured']
assert os.geteuid()!=0 and not os.access('/music',os.W_OK)
assert os.access('/import-requests',os.W_OK) and not os.access('/import-results',os.W_OK)
db=pathlib.Path(os.environ['RESONETH_DB']).resolve(strict=True)
assert db.parent==pathlib.Path('/data')
src=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
def check_import_idle(db):
    if db.execute("SELECT 1 FROM jobs WHERE state IN ('running','cancelling')").fetchone():
        raise SystemExit('STOP: active indexation')
    for value, in db.execute("SELECT value FROM settings WHERE key='ingest:dr:current'"):
        dr=json.loads(value)
        if dr.get('state') in ('running','paused') or dr.get('pending'):
            raise SystemExit('STOP: unfinished DR measurement')
    if db.execute("SELECT 1 FROM import_jobs WHERE state NOT IN ('completed','cancelled','failed','rolled_back')").fetchone():
        raise SystemExit('STOP: unfinished import')
    if db.execute("SELECT 1 FROM import_reservations").fetchone():
        raise SystemExit('STOP: active import reservation')
    if db.execute("SELECT 1 FROM import_drafts WHERE state IN ('analyzing','analysis_paused','confirmed','discarding','discard_failed')").fetchone():
        raise SystemExit('STOP: unfinished preparation or draft cleanup')
    if db.execute("SELECT 1 FROM settings WHERE key GLOB 'retire-ipc:*'").fetchone():
        raise SystemExit('STOP: pending Worker IPC retirement; wait or inspect retained staging evidence')
    for value, in db.execute("SELECT value FROM settings WHERE key GLOB 'pending-source:*'"):
        item=json.loads(value)
        if item.get('request') or (item.get('cleanup') or {}).get('state') in ('pending','failed'):
            raise SystemExit('STOP: pending or unresolved source cleanup')
check_import_idle(src)
assert shutil.disk_usage(db.parent).free>3*db.stat().st_size+268435456
dest=pathlib.Path(tempfile.mkdtemp(prefix='pre-alpha19-',dir=db.parent))
print('New snapshot directory:',dest.name,flush=True)
backup=dest/'catalog.sqlite'
with sqlite3.connect(backup) as out:src.backup(out,pages=512)
out.close()
src.close()
with sqlite3.connect(backup.as_uri()+'?mode=ro',uri=True) as saved:
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        with sqlite3.connect(str(pathlib.Path(tmp)/'restore.sqlite')) as restored:
            saved.backup(restored)
            check_import_idle(restored)
            assert restored.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
            assert not restored.execute('PRAGMA foreign_key_check').fetchone()
            assert restored.execute('PRAGMA user_version').fetchone()==(8,)
            for table in ('tracks','albums','preferences','history','playlists','playlist_items','queue_entries','import_drafts','import_jobs','import_receipts','articles','external_links','contributors','roles'):
                print(table,restored.execute('SELECT count(*) FROM '+table).fetchone()[0])
        restored.close()
print('PASS: online SQLite snapshot restored in isolation. No deployment.')
PY
