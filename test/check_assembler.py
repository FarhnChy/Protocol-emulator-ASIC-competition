import unittest
from io import StringIO
from loader import load
from pathlib import Path

from assembler import assemble, divider_command, transactions
from traffic_light import PROGRAM


class AssemblerTests(unittest.TestCase):
    def test_examples(self):
        for name, expected in [("traffic", PROGRAM), ("pulse", [1, 66, 0, 65, 128])]:
            source = Path(__file__).with_name(name + ".asm").read_text()
            self.assertEqual(assemble(source), expected)

    def test_boundaries(self):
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

    def test_loader(self):
        source = Path(__file__).with_name("probe.asm").read_text()
        rows = list(transactions(source, 84, 160))
        csv = "uio_in,ui_in,expected_uo_out\n" + "".join(
            "%d,%d,%d\n" % row for row in rows)
        calls = []

        def cycle(cmd, data):
            calls.append((cmd, data))
            return dict((c, out) for c, _, out in rows).get(cmd, 1)

        with self.assertRaises(ValueError):
            load(StringIO(csv), cycle)
        self.assertFalse(calls)
        load(StringIO(csv), cycle, lambda: calls.append("released"))
        self.assertEqual(calls[-3:], [(0, 0), "released", (2, 160)])
        calls.clear()
        with self.assertRaises(OSError):
            load(StringIO(csv), lambda c, d: 0 if c == 128 else cycle(c, d), lambda: None)
        self.assertNotIn((2, 160), calls)

    def test_errors_before_first_write(self):
        for source in ["", "# comment", "SET -1", "SET 64", "WAIT 0", "WAIT 65",
                       "JMP 1", "JMP 16", "JHIGH missing", "SAMPLE 8", "HALT 1",
                       "SET", "BAD", "a: HALT\na: HALT", "HALT\n"*17]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                next(transactions(source))


if __name__ == "__main__":
    unittest.main()
