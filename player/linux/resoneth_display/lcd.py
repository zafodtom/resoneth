"""HD44780 via PCF8574. Only write the configured LCD address."""
from time import sleep

OFFSETS = (0, 0x40, 0x14, 0x54)


class LCD:
    def __init__(self, bus, address=0x27):
        self.bus = bus
        self.address = address
        self.previous = None
        sleep(.05)
        for value, delay in ((0x30, .005), (0x30, .001), (0x30, .001), (0x20, .001)):
            self.nibble(value)
            sleep(delay)
        for command in (0x28, 0x08, 0x01, 0x06):
            self.send(command)
            sleep(.003)

    def nibble(self, value):
        value |= 8  # backlight
        self.bus.write_byte(self.address, value)
        self.bus.write_byte(self.address, value | 4)
        sleep(.00005)
        self.bus.write_byte(self.address, value)
        sleep(.00005)

    def send(self, value, data=0):
        self.nibble((value & 0xf0) | data)
        self.nibble(((value & 15) << 4) | data)

    def draw(self, frame):
        old = self.previous
        switch = old is None or old.glyphs != frame.glyphs
        if switch:
            self.send(0x08)
            self.send(0x40)
            for glyph in frame.glyphs:
                for bits in glyph:
                    self.send(bits, 1)
        for index, row in enumerate(frame.rows):
            writing = False
            for column, cell in enumerate(row):
                if not switch and old.rows[index][column] == cell:
                    writing = False
                    continue
                if not writing:
                    self.send(0x80 | (OFFSETS[index] + column))
                    writing = True
                self.send(cell, 1)
        if switch:
            self.send(0x0c)
        self.previous = frame
