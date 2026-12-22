"""A small, path-free view of one player's master queue and observed MPD state."""
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from .models import Model


class TouchAction(Model):
    action: Literal["play", "pause", "stop", "previous", "next", "seek",
                    "shuffle", "sequential", "like", "dislike", "neutral", "random"]
    revision: int = Field(strict=True, ge=0)
    entry_id: str | None = Field(max_length=64)
    state: Literal["play", "pause", "stop"]
    position: float | None = Field(default=None, strict=True, ge=0)
    confirm: bool = Field(default=False, strict=True)


def view(store, player, observed):
    # One SQL snapshot, even when a natural transition changes only the cursor.
    row = store.one("""
        SELECT q.revision, q.cursor, q.mode,
          (SELECT count(*) FROM queue_entries WHERE device_id=q.device_id) AS total,
          e.id AS entry_id, t.id, t.title, t.artist, t.album, t.genre, t.codec,
          t.bits, t.channels, t.sample_rate, t.duration, COALESCE(p.value,0) AS preference
        FROM queues q LEFT JOIN queue_entries e
          ON e.device_id=q.device_id AND e.position=q.cursor
        LEFT JOIN tracks t ON t.id=e.track_id
        LEFT JOIN preferences p ON p.track_id=t.id WHERE q.device_id=?
    """, (player,))
    if row is None:
        raise HTTPException(404, "Unknown player")
    result = {k: row.pop(k) for k in ("revision", "cursor", "mode", "total", "entry_id")}
    state = observed.get("state")
    ready = (observed.get("mpd") == "ok" and state in ("play", "pause", "stop")
             and observed.get("revision") == result["revision"]
             and observed.get("entry_id") == result["entry_id"]
             and (state == "stop" or (row["id"] and observed.get("track_id") == row["id"])))
    return {**result, "ready": bool(ready), "online": observed.get("online", True),
            "track": row if row["id"] else None, "state": state,
            "elapsed": observed.get("elapsed") or 0,
            "duration": (observed.get("duration") if state != "stop" else None) or row["duration"] or 0}


async def guard(store, conn, action):
    """Called under the same player lock as the mutation, before any write."""
    actual = await conn.request("snapshot")
    current = view(store, conn.device_id, actual)
    if not current["ready"] or any(current[k] != getattr(action, k)
                                   for k in ("revision", "entry_id", "state")):
        raise HTTPException(409, "Player changed")
    if action.action == "random":
        if not action.confirm:
            raise HTTPException(422, "Confirmation required")
    elif not current["track"]:
        raise HTTPException(409, "Queue empty")
    if action.action == "seek" and (action.state == "stop" or action.position is None
                                    or not 0 <= action.position < current["duration"]):
        raise HTTPException(422, "Invalid seek")
    return current
