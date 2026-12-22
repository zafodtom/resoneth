"""Opt-in Commons slideshow. Only Core goes to the Internet, outside audio requests."""
import base64
import hashlib
import html
import io
import json
import logging
import random
import re
import threading
import time
from .communication import note, error_name
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from fastapi import BackgroundTasks, HTTPException, Response
from PIL import Image, ImageOps
from pydantic import Field

from .models import Model

THEMES = (
    ("Příroda", ("Moraine Lake", "Kirkjufell", "Yosemite Valley", "Iguazu Falls", "Lake Bled", "Dolomites")),
    ("Vesmír", ("Orion Nebula", "Andromeda Galaxy", "Carina Nebula", "Milky Way", "Mars panorama", "Whirlpool Galaxy")),
    ("Technika", ("Golden Gate Bridge", "Space Shuttle Atlantis", "Airbus A380", "Steam locomotive", "Very Large Telescope", "Saturn V")),
)
LOG = logging.getLogger(__name__)


class Options(Model):
    enabled: bool = Field(False, strict=True)
    idle: int = Field(120, ge=15, le=3600, strict=True)
    minutes: int = Field(60, ge=5, le=1440, strict=True)
    while_playing: bool = Field(False, strict=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, limit):
    target = urlsplit(url)
    if target.scheme != "https" or target.netloc not in {
        "commons.wikimedia.org", "upload.wikimedia.org", "thumb.wikimedia.org"
    }:
        raise ValueError("Untrusted photo host")
    req = Request(url, headers={"User-Agent": "ResonethAmbient/0.5 (https://github.com/zafodtom/resoneth)"})
    start=time.monotonic()
    try:
        with build_opener(NoRedirect()).open(req, timeout=10) as response:
            data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Oversized response")
            note("Commons","Spořič", "OK",start,getattr(response,"status",200))
            return data
    except (OSError,ValueError) as exc:
        note("Commons","Spořič",error_name(exc),start,getattr(exc,"code",None))
        raise


def prepare(data):
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as img:
        if img.width * img.height > 8_000_000 or img.width < 800 or img.height < 480:
            raise ValueError("Unsupported dimensions")
        picture = ImageOps.fit(ImageOps.exif_transpose(img).convert("RGB"), (800, 480))
        output = io.BytesIO()
        picture.save(output, "JPEG", quality=88)
        return output.getvalue()


def select(theme, history):
    category, terms = THEMES[theme]
    term = random.choice(terms)
    query = dict(action="query", format="json", generator="search", gsrnamespace=6,
                 gsrsearch=f'intitle:"{term}" filetype:bitmap filew:>1200', gsrlimit=20,
                 prop="imageinfo", iiprop="url|extmetadata|size|mime",
                 iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist", iiurlwidth=1280)
    result = json.loads(download("https://commons.wikimedia.org/w/api.php?" + urlencode(query), 1024*1024))
    pages = list(result.get("query", {}).get("pages", {}).values())
    random.shuffle(pages)
    for page in pages:
        if not page.get("imageinfo") or page["pageid"] in history:
            continue
        info = page["imageinfo"][0]
        if (info["mime"] not in ("image/jpeg", "image/png", "image/webp")
                or not 1 <= info["width"]/max(1, info["height"]) <= 2.45 or not info.get("thumburl")):
            continue
        meta = info["extmetadata"]
        license = meta.get("LicenseShortName", {}).get("value", "")
        if not re.fullmatch(r"Public domain|CC0|CC BY(?:-SA)? [1-4]\.0|CC BY(?:-SA)? 2\.5", license):
            continue
        author = html.unescape(re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "")))
        author = " ".join(author.split())
        link = meta.get("LicenseUrl", {}).get("value", "")
        if license.startswith("CC BY") and (not author or len(author) > 160 or
                                            not link.startswith("https://creativecommons.org/")):
            continue
        photo = prepare(download(info["thumburl"], 6*1024*1024))
        return dict(category=category, title=page["title"][5:].rsplit(".", 1)[0][:160],
                    author=author[:160], license=license, license_url=link if license.startswith("CC BY") else "",
                    page=page["pageid"], source="https://commons.wikimedia.org/?curid=" + str(page["pageid"]),
                    id=hashlib.sha256(photo).hexdigest(), created=int(time.time())), photo
    raise ValueError("No matching image")


class Album:
    """One bounded atomic photo record per display, with a short selection history."""
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.retry = 0
        self.failed = False
        self.record = {}
        try:
            self.record = json.loads(path.read_bytes())
        except (OSError, ValueError):
            pass

    def update(self):
        try:
            previous = self.record
            history = previous.get("history", [])
            index = previous.get("index", 0)
            meta, photo = select(index, history)
            record = dict(meta=meta, data=base64.b64encode(photo).decode(),
                          history=(history+[meta["page"]])[-60:], index=(index+1)%len(THEMES))
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(record))
            temp.replace(self.path)
            self.record = record
            self.failed = False
        except Exception as exc:
            self.failed = True
            LOG.warning("Ambient unavailable (%s)", type(exc).__name__)
        finally:
            self.retry = time.monotonic()+300
            self.lock.release()


def register(app, store, device):
    albums = {}
    root = Path(store.path).parent

    def get_options(id):
        row = store.one("SELECT value FROM settings WHERE key=?", ("ambient:"+id,))
        return Options.model_validate_json(row["value"]) if row else Options()

    def album(id):
        if id not in albums:
            name = hashlib.sha256(id.encode()).hexdigest()
            albums.setdefault(id, Album(root / ("ambient-"+name+".json")))
        return albums[id]

    @app.get("/api/v1/players/{key}/ambient")
    def ambient(key: str, tasks: BackgroundTasks):
        id = device(key)["id"]
        options = get_options(id)
        if not options.enabled:
            return dict(options=options, photo=None, status="off")
        cache = album(id)
        meta = cache.record.get("meta")
        if ((not meta or time.time()-meta["created"] >= 60*options.minutes)
                and time.monotonic() >= cache.retry and cache.lock.acquire(False)):
            tasks.add_task(cache.update)
        status = "loading" if cache.lock.locked() else ("error" if cache.failed else "ok")
        return dict(options=options, photo=meta, status=status)

    @app.put("/api/v1/players/{key}/ambient")
    def configure(key: str, body: Options):
        id = device(key)["id"]
        store.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      ("ambient:"+id, body.model_dump_json()))
        return body

    @app.get("/api/v1/players/{key}/ambient/{digest}")
    def picture(key: str, digest: str):
        id = device(key)["id"]
        record = album(id).record
        if not get_options(id).enabled or record.get("meta", {}).get("id") != digest:
            raise HTTPException(404)
        return Response(base64.b64decode(record["data"]), media_type="image/jpeg")
