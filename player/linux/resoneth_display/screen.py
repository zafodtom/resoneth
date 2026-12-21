"""Pure 20-column layout. Raw bytes 0..7 are reserved for CGRAM."""
import math
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import unquote

# Full, upper, lower, both edges, two corners, diagonal and dot.
BIG = (
    (31,) * 8, (31, 31) + (0,) * 6, (0,) * 6 + (31, 31),
    (31, 31, 0, 0, 0, 0, 31, 31),
    (7, 15, 31, 31, 31, 31, 31, 31),
    (31, 31, 31, 31, 31, 31, 30, 28),
    (24, 28, 30, 15, 7, 3, 3, 3), (0, 0, 14, 17, 17, 14, 0, 0),
)
LETTERS = {
    "0": ("410", "025"), "1": (" 0 ", "202"), "2": ("130", "022"),
    "3": ("130", "225"), "4": ("020", "  0"), "5": ("031", "225"),
    "6": ("431", "025"), "7": ("110", "  0"), "8": ("430", "025"),
    "9": ("430", "225"), ":": ("7", "7"),
    "O": ("410", "025"), "S": ("431", "225"), "I": ("101", "202"),
    "R": ("030", "0 6"),
}
# Separate clock font: consistent horizontal strokes and a leading flag on 1.
# Keep the splash font unchanged.
CLOCK_GLYPHS = BIG[:4] + ((1, 3, 7, 15, 31, 0, 0, 0),) + BIG[5:]
CLOCK_DIGITS = {
    "0": ("010", "020"), "1": ("40 ", "202"),
    "2": ("130", "032"), "3": ("130", "230"),
    "4": ("020", "  0"), "5": ("031", "230"),
    "6": ("031", "030"), "7": ("110", "  0"),
    "8": ("030", "030"), "9": ("030", "230"),
    ":": ("7", "7"),
}

BAR = tuple(((31 << (5 - n)) & 31,) * 8 for n in range(1, 6))


@dataclass(frozen=True)
class Frame:
    glyphs: tuple
    rows: tuple

    def __post_init__(self):
        if len(self.rows) != 4 or any(len(row) != 20 for row in self.rows):
            raise ValueError("Invalid LCD geometry")


def big(label, gap="", letters=LETTERS):
    def line(i):
        cells = gap.join(letters[c][i] for c in label)
        return bytes(32 if c == " " else int(c) for c in cells).center(20)
    return line(0), line(1)


def startup(ip=""):
    return Frame(BIG, (*big("OSIRIS"), b"Loading...".center(20), ip.encode("ascii")[:20].center(20)))


def clock(hm):
    return Frame(CLOCK_GLYPHS, (b" " * 20, *big(hm, " ", CLOCK_DIGITS), b" " * 20))


def clean(value):
    table = str.maketrans({"ß": "ss", "ø": "o", "Ł": "L", "ł": "l", "Æ": "AE",
                           "–": "-", "—": "-", "’": "'", "…": "...", "\\": "/"})
    s = unicodedata.normalize("NFKD", value.translate(table))
    return " ".join("".join(c if " " <= c <= "~" else " " if c.isspace() else "?"
                            for c in s if not unicodedata.combining(c)).split())


def scroll(text, width, age):
    if len(text) <= width:
        return text.ljust(width)
    end = len(text) - width
    step = int(max(0, age) * 4) % (end + 16)
    start = min(end, max(0, step - 7))
    return text[start:start + width]


def rate(audio):
    raw = audio.split(":")[0].lower()
    if raw.startswith("dsd") and raw[3:].isdigit():
        return raw.upper()[:7]
    if raw.isdigit() and len(raw) <= 7:
        return f"{int(raw) / 1000:g}k"[:7]
    return "--"


def progress(elapsed, duration, width):
    try:
        seconds = float(duration)
        fraction = float(elapsed) / seconds if seconds > 0 else 0
    except (ValueError, TypeError):
        fraction = 0
    pixels = int(min(1, max(0, fraction)) * width * 5) if math.isfinite(fraction) else 0
    full, part = divmod(pixels, 5)
    return (b"\x04" * full + (bytes([part - 1]) if part else b"")).ljust(width, b"-")


def playing(status, song, counter, age, hm):
    artist = clean(song.get("Artist") or song.get("AlbumArtist") or "")
    album = clean(song.get("Album", ""))
    title = clean(song.get("Title", "")) or clean(PurePosixPath(
        unquote(song.get("file", "").removeprefix("file://"))).stem)
    suffix = " " + counter if counter else ""
    first = scroll(artist, 20 - len(suffix), age) + suffix
    left = rate(status.get("audio", "")) + " "
    bar = progress(status.get("elapsed"), status.get("duration"), 14 - len(left))
    return Frame(BAR, (first.encode(), scroll(album, 20, age).encode(),
                       scroll(title, 20, age).encode(), left.encode() + bar + b" " + hm.encode()))
