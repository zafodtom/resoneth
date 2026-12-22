"""One Core worker. Keep the destination master queue intact until verified handoff."""
import asyncio
import json
from fastapi import HTTPException
from protocol.messages import WINDOW
from .db import uid

PREFIX = "transfer.pending."


def pending(store):
    rows = store.all("SELECT value FROM settings WHERE key GLOB 'transfer.pending.*'")
    return [json.loads(row["value"]) for row in rows]


def reserve(store, source, target, revision):
    # A tiny write-ahead record. No queue payload, paths, or credentials.
    record = dict(source=source, target=target, revision=revision)
    store.execute("INSERT INTO settings(key,value) VALUES(?,?)",
                  (PREFIX + target, json.dumps(record)))
    return record


def check_state(state, revision, entry, expected):
    if (state.get("mpd") != "ok" or state.get("revision") != revision
            or state.get("entry_id") != entry or state.get("state") != expected):
        raise HTTPException(409, "Přehrávač nepotvrdil požadovanou skladbu nebo stav.")


async def restore(players, dst, job):
    """Retry only a stopped rollback. Never issue Play on recovery."""
    store = players.store
    target, old = job["target"], job["revision"]
    q = store.queue(target, 0, 0)
    if q["revision"] == old:
        # Fence the temporary revision even if the sync ACK never arrived.
        store.execute("UPDATE queues SET revision=revision+2 WHERE device_id=? AND revision=?",
                      (target, old))
    snap = players.snapshot(target)
    if snap["revision"] != old + 2:
        raise HTTPException(409, "Revize cíle se změnila během obnovy.")
    live = await dst.request("snapshot")
    if live.get("mpd") != "ok":
        raise HTTPException(503, "Obnova čeká na dostupný cílový přehrávač.")
    if live.get("revision", -1) > old + 2:
        raise HTTPException(409, "Cíl hlásí novější frontu.")
    if live.get("state") != "stop":
        if live.get("revision") not in (old, old + 1, old + 2):
            raise HTTPException(409, "Na cíli běží jiné přehrávání. Zkontrolujte MPD.")
        stopped = await dst.request("stop")
        if stopped.get("state") != "stop" or stopped.get("mpd") != "ok":
            raise HTTPException(503, "Cíl nepotvrdil zastavení.")
    result = await dst.request("sync", **snap)
    check_state(result, old + 2, snap["items"][0]["entry_id"] if snap["items"] else None, "stop")
    store.execute("DELETE FROM settings WHERE key=?", (PREFIX + target,))


def copy_queue(store, source, q, cursor):
    entries = store.entries(source)
    mapping = {eid: uid() for eid, _ in entries}
    copied = [(mapping[eid], tid) for eid, tid in entries]
    context = dict(q["context"])
    context.pop("stopped_reset", None)
    if "shuffle_order" in context:
        order = context["shuffle_order"]
        if len(order) != len(mapping) or set(order) != set(mapping):
            raise HTTPException(409, "Neplatné pořadí zdrojové fronty.")
        context["shuffle_order"] = [mapping[eid] for eid in order]
    window = store.queue(source, cursor, WINDOW)
    if any(e.get("unavailable") for e in window["items"]):
        raise HTTPException(409,"Okno fronty obsahuje nedostupný soubor.")
    items = [dict(entry_id=mapping[e["entry_id"]], track_id=e["id"],
                  position=e["position"], path=e["path"]) for e in window["items"]]
    return copied, context, items


async def handoff(players, src, dst, body):
    source, target = src.device_id, dst.device_id
    store = players.store
    state = await src.request("snapshot")
    live = await dst.request("snapshot")
    q, old = store.queue(source, 0, 0), store.queue(target, 0, 0)
    if q["revision"] != body.source_revision or old["revision"] != body.target_revision:
        raise HTTPException(409, "Fronta se změnila. Zkontrolujte oba přehrávače.")
    check_state(state, q["revision"], body.entry_id, body.state)
    if live.get("mpd") != "ok" or live.get("revision") != old["revision"]:
        raise HTTPException(409, "Cílový přehrávač musí být dostupný a synchronizovaný.")
    if body.state == "pause" and not dst.paused_transfer:
        raise HTTPException(409, "Pro přenos pauzy aktualizujte cílový Player Agent.")
    row = store.one("SELECT position FROM queue_entries WHERE device_id=? AND id=?", (source, body.entry_id))
    if not row:
        raise HTTPException(409, "Zdrojová skladba již není ve frontě.")
    cursor = row["position"]
    entries, context, items = copy_queue(store, source, q, cursor)
    first, revision = items[0]["entry_id"], old["revision"] + 1
    job = reserve(store, source, target, old["revision"])
    try:
        # Only the small MPD window is staged. No destructive master queue write.
        staged = await dst.request("sync", revision=revision, cursor=cursor,
                                   total=len(entries), items=items)
        check_state(staged, revision, first, "stop")
        check_state(await src.request("snapshot"), q["revision"], body.entry_id, body.state)
        if body.state != "stop":
            held = await src.request("hold")
            check_state(held, q["revision"], body.entry_id, "pause")
            position = held.get("elapsed")
            if position is None:
                raise HTTPException(409, "Zdroj nepotvrdil pozici.")
            result = await dst.request("resume_at", position=position, playing=body.state == "play",
                                       expected_entry_id=first, revision=revision)
            check_state(result, revision, first, body.state)
            if result.get("elapsed") is None or abs(result["elapsed"] - position) > 2:
                raise HTTPException(409, "Cíl nepotvrdil pozici ve skladbě.")
        if players.connections.get(target) is not dst or players.connections.get(source) is not src:
            raise HTTPException(503, "Během přesunu se změnilo spojení.")
        # Commit and remove the recovery marker in one SQLite transaction.
        store.revise_queue(target, old["revision"], entries, cursor, q["mode"], context,
                           transfer_key=PREFIX + target)
    except (Exception, asyncio.CancelledError) as exc:
        try:
            if players.connections.get(target) is not dst:
                raise ConnectionError
            await restore(players, dst, job)
        except Exception as recovery:
            raise HTTPException(503, "Přesun přerušen. Obnova čeká na cíl. Zkontrolujte obě zařízení.") from recovery
        if isinstance(exc, asyncio.CancelledError):
            raise
        raise HTTPException(503, "Přesun se nezdařil. Cílová fronta obnovena, zkontrolujte stav zdroje.") from exc

    # Past the commit point never discard the new queue or replay a transport command.
    warning = None
    try:
        stopped = await src.request("snapshot" if body.state == "stop" else "stop")
        check_state(stopped, q["revision"], body.entry_id, "stop")
    except (HTTPException, OSError):
        warning = "Přesun dokončen, zdroj nepotvrdil zastavení. Zkontrolujte jeho stav."
    return {"ok": True, "target_id": target, "cursor": cursor, "revision": revision,
            "state": body.state, "warning": warning}
