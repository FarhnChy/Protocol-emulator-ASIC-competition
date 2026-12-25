import unittest
from pathlib import Path

from assembler import assemble, divider_command, transactions
from traffic_light import PROGRAM
from spi_program import spi_source
from i2c_program import probe_source


class AssemblerTests(unittest.TestCase):
    def test_i2c_write(self):
        for value in range(256):
            words = assemble(probe_source(0x50, value))
            self.assertEqual(words[2:9], [0xAA, 0xA0, 0xC3, 0xE9,
                                          0xA0 | (value >> 4), 0xA0 | (value & 15), 0xC3])
            self.assertEqual(len(words), 14)
        self.assertEqual(list(transactions("NIBBLE 15"))[-1], (0x32, 0, 3))
        for bad in ("NIBBLE -1", "NIBBLE 16"):
            with self.assertRaises(ValueError):
                assemble(bad)

    def test_rx_launch(self):
        source = Path(__file__).with_name("uart_rx.asm").read_text()
        self.assertEqual(assemble(source), [240]*8 + [200, 192])
        self.assertEqual(list(transactions(source, 434, rx=True))[-1], (6, 0, 3))
        self.assertEqual(list(transactions(source, 434, stream=True))[-1], (14, 0, 3))
        for program, divider in [(source, 3), ("HALT", 434)]:
            with self.assertRaises(ValueError):
                next(transactions(program, divider, stream=True))
        for program, divider in [(source, 3), ("BIT 1", 434)]:
            with self.assertRaises(ValueError):
                next(transactions(program, divider, rx=True))

    def test_probe(self):
        for address in range(8, 120):
            source = probe_source(address)
            bits = [0xC1 + ((address >> i) & 1) for i in range(6, -1, -1)]
            self.assertEqual(assemble(source), [198, 64] + bits + [193, 195, 197, 199, 198, 64, 196])
            self.assertEqual(list(transactions(source))[-1], (0x32, 0, 3))
        for address in (7, 120, 128):
            with self.assertRaises(ValueError):
                probe_source(address)
        for bad in ("BIT 2", "DRIVE 4", "READBIT 1"):
            with self.assertRaises(ValueError):
                assemble(bad)

    def test_spi(self):
        for value in range(256):
            words = assemble(spi_source(value))
            self.assertEqual(words, [4] + [0xD0 | ((value >> i) & 1)
                                          for i in range(7, -1, -1)] + [0, 4, 128])
            mode3 = assemble(spi_source(value, mode=3))
            self.assertEqual(mode3, [5, 1] + words[1:9] + [1 + 2*(value & 1), 5, 128])
            for mode, tx in [(0, words), (3, mode3)]:
                exchange = assemble(spi_source(value, mode, capture=True))
                self.assertEqual(exchange, [b + 40 if b in (208, 209) else b
                                            for b in tx[:-1]] + [192])
        for mode in (1, 2, 4):
            with self.assertRaises(ValueError):
                spi_source(0, mode)
        for value in (-1, 256):
            with self.assertRaises(ValueError):
                spi_source(value)
        self.assertEqual(assemble("PULSE 15"), [0xDF])
        for bad in ("PULSE -1", "PULSE 16"):
            with self.assertRaises(ValueError):
                assemble(bad)

    def test_examples(self):
        for name, expected in [("traffic", PROGRAM), ("pulse", [1, 66, 0, 65, 128])]:
            source = Path(__file__).with_name(name + ".asm").read_text()
            self.assertEqual(assemble(source), expected)

    def test_boundaries(self):
        self.assertEqual(assemble("SHIFT 0\nSHIFT 7\nXFER 0\nXFER 7"), [240, 247, 248, 255])
        for bad in ("SHIFT -1", "SHIFT 8", "XFER -1", "XFER 8"):
            with self.assertRaises(ValueError):
                assemble(bad)
        self.assertEqual(assemble("set 0x3f\nWAIT 64\nSAMPLE 7\nHALT"),
                         [63, 127, 207, 192])
        self.assertEqual(assemble("JMP last\n" + "HALT\n"*14 + "last: JHIGH 15"),
                         [143] + [192]*14 + [239])

    def test_image(self):
        image = [0] + [192]*15
        self.assertEqual(list(transactions("SET 0")),
                         [(64, 0, 1)] + [(192 + 2*i, b, b) for i, b in enumerate(image)] +
                         [(128 + 2*i, 0, b) for i, b in enumerate(image)] +
                         [(2, 0, 3)])

    def test_dividers(self):
        for n in range(1, 8193):
            cmd, data = divider_command(n)
            self.assertEqual(cmd & 0xC1, 0x40)
            self.assertEqual(((cmd & 62) << 7) + data + 1, n)
        for n in (0, 8193):
            with self.assertRaises(ValueError):
                next(transactions("HALT", n))

    def test_errors_before_first_write(self):
        for source in ["", "# comment", "SET -1", "SET 64", "WAIT 0", "WAIT 65",
                       "JMP 1", "JMP 16", "JHIGH missing", "SAMPLE 8", "HALT 1",
                       "SET", "BAD", "a: HALT\na: HALT", "HALT\n"*17]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                next(transactions(source))


if __name__ == "__main__":
    unittest.main()
