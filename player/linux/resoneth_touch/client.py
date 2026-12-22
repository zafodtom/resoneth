"""Fixed upstream, fixed player. No Agent token, MPD access, redirects or retries."""
import base64
import hashlib
import re
import http.client
import json
from threading import Lock
from urllib.parse import urlsplit
from uuid import UUID


def settings(config):
    origin = config["core_url"].rstrip("/")
    url = urlsplit(origin)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.path or url.query or url.fragment or url.port == 0):
        raise ValueError("Invalid Core origin")
    return {"core_url": origin, "id": str(UUID(config["id"]))}


class Core:
    def __init__(self, config, cache=None):
        self.slides = Slideshow(cache)
        cfg = settings(config)
        self.url = urlsplit(cfg["core_url"])
        self.path = "/api/v1/players/" + cfg["id"] + "/touch"
        self.track = None
        self.busy = Lock()

    def request(self, path, body=None, *, image=False):
        cls = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        conn = cls(self.url.hostname, self.url.port, timeout=32 if body else (6 if image else 3))
        try:
            headers = {"Content-Type": "application/json", "X-Resoneth": "1"}
            conn.request("POST" if body else "GET", path, body, headers)
            response = conn.getresponse()
            mime = response.headers.get_content_type()
            if response.status != 200:
                return response.status if response.status in (404, 409, 422) else 503, None, None
            if mime not in (("image/jpeg", "image/png", "image/webp") if image else ("application/json",)):
                raise ValueError("Invalid content type")
            limit = 1024 * 1024 if image else 128 * 1024
            data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Response too large")
            return 200, mime, data
        finally:
            conn.close()

    def route(self, path, body):
        if body is not None:
            if not self.busy.acquire(blocking=False):
                return 409, None, None
            try:
                status, _, _ = self.request(self.path, body)
                return status, "application/json", b'{"ok":true}' if status == 200 else None
            finally:
                self.busy.release()
        if path == "/ambient" or path.startswith("/photo/"):
            return self.slides.serve(self, path)
        if path == "/state":
            result = self.request(self.path)
            if result[0] == 200:
                state = json.loads(result[2])
                track = state["track"]
                self.track = str(UUID(track["id"])) if track else None
            return result
        track = self.track
        if track and path == "/cover/" + track:
            return self.request("/api/v1/tracks/" + track + "/touch-cover", image=True)
        return 404, None, None


class Slideshow:
    """Only one prepared display image. Retain its credit together with the pixels."""
    def __init__(self, path):
        self.path = path
        self.lock = Lock()
        self.record = None
        if path:
            try:
                self.record = json.loads(path.read_bytes())
            except (OSError, ValueError):
                pass

    def refresh(self, core):
        path = core.path.removesuffix("/touch") + "/ambient"
        code, _, data = core.request(path)
        if code != 200:
            raise ValueError("No Ambient data")
        state = json.loads(data)
        photo = state["photo"]
        previous = self.record
        if previous and previous["state"] == state:
            return
        encoded = None
        if photo:
            digest = photo["id"]
            if not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError("Bad photo ID")
            if previous and previous["state"]["photo"] == photo:
                encoded = previous["image"]
            else:
                code, mime, image = core.request(path+"/"+digest, image=True)
                if code != 200 or mime != "image/jpeg" or hashlib.sha256(image).hexdigest() != digest:
                    raise ValueError("Photo changed")
                encoded = base64.b64encode(image).decode()
        self.record = dict(state=state, image=encoded)
        if self.path:
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.record))
            temp.replace(self.path)

    def serve(self, core, path):
        if path == "/ambient":
            if self.lock.acquire(False):
                try:
                    self.refresh(core)
                except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                    pass
                finally:
                    self.lock.release()
            if self.record:
                return 200, "application/json", json.dumps(self.record["state"]).encode()
        elif self.record:
            record = self.record
            if record["image"] and path == "/photo/"+record["state"]["photo"]["id"]:
                return 200, "image/jpeg", base64.b64decode(record["image"])
        return 404, None, None
