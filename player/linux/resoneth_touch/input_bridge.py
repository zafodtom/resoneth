"""Opt-in single-contact bridge for the Sokar three-byte-ring DSI panel.

Protocol reference: https://github.com/kkobold/fysetc-5inch-dsi-touch
Independent userspace implementation; no kernel driver or backlight changes.
"""
import argparse
import logging
import time
from pathlib import Path


class Decoder:
    def __init__(self):
        self.phase = None

    def point(self, raw):
        if len(raw) != 4:
            return None
        candidates = {}
        for phase in range(3):
            a, b, c = (raw[1 + (phase + i) % 3] for i in range(3))
            x = ((raw[0] & 15) << 8) | a
            y = ((b & 15) << 8) | c
            if x < 800 and y < 480 and b >> 4 < 5:
                candidates[phase] = (799 - x, 479 - y)
        if self.phase not in candidates:
            self.phase = next(iter(candidates)) if len(candidates) == 1 else None
        return candidates.get(self.phase)


def sample(read, decoder):
    status = read(2, 1)
    if len(status) != 1:
        raise OSError("short status")
    count = status[0] & 15
    if count == 0:
        return None
    if count != 1:
        raise ValueError("unsupported contact count")
    point = decoder.point(read(3, 4))
    if point is None:
        raise ValueError("ambiguous point")
    return point


def run(bus_number):
    from smbus2 import SMBus, i2c_msg
    from evdev import UInput, AbsInfo, ecodes as e
    if (Path(f"/sys/bus/i2c/devices/{bus_number}-0038").exists()
            or 'Name="raspberrypi-ts"' in Path('/proc/bus/input/devices').read_text()):
        raise RuntimeError("Kernel owns touch address; disable native touch first")
    axes = [(e.ABS_X, AbsInfo(0, 0, 799, 0, 0, 0)),
            (e.ABS_Y, AbsInfo(0, 0, 479, 0, 0, 0))]
    decoder = Decoder()
    with SMBus(bus_number) as bus, UInput(
        {e.EV_KEY: [e.BTN_TOUCH], e.EV_ABS: axes},
        name="Resoneth Sokar Touch", bustype=e.BUS_I2C,
        input_props=[e.INPUT_PROP_DIRECT],
    ) as ui:
        def read(reg, length):
            w = i2c_msg.write(0x38, [reg])
            r = i2c_msg.read(0x38, length)
            bus.i2c_rdwr(w, r)
            return bytes(r)

        last = None
        failures = 0
        # Require a genuine idle sample before accepting a new contact.
        armed = False
        while True:
            try:
                point = sample(read, decoder)
                failures = 0
                if point is None:
                    armed = True
                elif not armed:
                    point = None
            except (OSError, ValueError):
                failures += 1
                if failures < 3:
                    time.sleep(.02)
                    continue
                point = None
                armed = False
                decoder.phase = None
                if failures == 3:
                    logging.warning("Invalid touch frames; contact released")
            if point != last:
                if point is not None:
                    ui.write(e.EV_ABS, e.ABS_X, point[0])
                    ui.write(e.EV_ABS, e.ABS_Y, point[1])
                    if last is None:
                        ui.write(e.EV_KEY, e.BTN_TOUCH, 1)
                elif last is not None:
                    ui.write(e.EV_KEY, e.BTN_TOUCH, 0)
                ui.syn()
                last = point
            time.sleep(.02)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bus", type=int, default=10)
    run(parser.parse_args().bus)
