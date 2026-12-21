"""Run with the system Python, independent of the Agent virtualenv."""
import argparse
import asyncio
import fcntl
import socket
import struct
import time

from resoneth_player.mpd import MPD
from .lcd import LCD
from .screen import clock, playing, startup
from .source import Playback, Queue, STATE, read_object


def address(interface):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            request = struct.pack("256s", interface.encode()[:15])
            return socket.inet_ntoa(fcntl.ioctl(sock, 0x8915, request)[20:24])  # SIOCGIFADDR
    except OSError:
        return ""


async def run(lcd, interface):
    config = read_object(STATE / "config.json")
    playback = Playback(MPD(config.get("mpd_socket", "/run/mpd/socket"), timeout=1))
    queue = Queue(config)
    for _ in range(3):
        lcd.draw(startup(address(interface)))
        await asyncio.sleep(1)
    identity = None
    while True:
        tick = time.monotonic()
        snapshot = await playback.poll()
        if snapshot is not None:
            status, song = snapshot
            hm = time.strftime("%H:%M")
            if song:
                counter, song = queue.enrich(song, tick)
                key = (song["Id"], song.get("file"), counter, song.get("Title"))
                if identity != key:
                    identity, since = key, tick
                frame = playing(status, song, counter, tick - since, hm)
            else:
                identity = None
                frame = clock(hm)
            lcd.draw(frame)
        interval = .25 if identity or snapshot is None else 1
        await asyncio.sleep(max(.05, interval - (time.monotonic() - tick)))


def main():
    from smbus2 import SMBus
    parser = argparse.ArgumentParser()
    parser.add_argument("--bus", type=int, default=1)
    parser.add_argument("--address", type=lambda x: int(x, 0), default=0x27)
    parser.add_argument("--interface", default="eth0")
    args = parser.parse_args()
    if not 0x08 <= args.address <= 0x77:
        parser.error("LCD address outside usable range")
    with SMBus(args.bus) as bus:
        asyncio.run(run(LCD(bus, args.address), args.interface))


if __name__ == "__main__":
    main()
