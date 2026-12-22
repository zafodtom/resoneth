import unittest
from resoneth_touch.input_bridge import Decoder, sample


class TouchInputTests(unittest.TestCase):
    def test_ring_rotations(self):
        for ring in ([0xc3, 1, 0x91], [1, 0x91, 0xc3], [0x91, 0xc3, 1]):
            self.assertEqual(Decoder().point(bytes([1, *ring])), (348, 78))

    def test_invalid(self):
        self.assertIsNone(Decoder().point(bytes([15, 255, 255, 255])))
        self.assertIsNone(Decoder().point(b""))
        self.assertIsNone(Decoder().point(bytes([0, 0, 0, 0])))

    def test_idle_only_reads_status(self):
        calls = []
        def read(reg, length):
            calls.append((reg, length))
            return b"\x80"
        self.assertIsNone(sample(read, Decoder()))
        self.assertEqual(calls, [(2, 1)])

    def test_contact(self):
        calls = []
        def read(reg, length):
            calls.append((reg, length))
            return bytes([0x81]) if reg == 2 else bytes([1, 0xc3, 1, 0x91])
        self.assertEqual(sample(read, Decoder()), (348, 78))
        self.assertEqual(calls, [(2, 1), (3, 4)])

    def test_multitouch_rejected(self):
        with self.assertRaises(ValueError):
            sample(lambda *_: b"\x82", Decoder())

    def test_established_phase(self):
        decoder = Decoder()
        self.assertEqual(decoder.point(bytes([1, 0xc3, 1, 0x91])), (348, 78))
        self.assertEqual(decoder.point(bytes([1, 0xc3, 1, 0x21])), (348, 190))

    def test_short_status(self):
        with self.assertRaises(OSError):
            sample(lambda *_: b"", Decoder())
