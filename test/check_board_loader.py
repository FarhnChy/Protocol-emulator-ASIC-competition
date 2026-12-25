"""Exercise the actual MicroPython loader with a clocked host-interface model."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from assembler import transactions
from board_loader import load, start
from i2c_program import probe_source


class Board:
    def __init__(self):
        self.commands = []
        self.uio_out = SimpleNamespace(value=0x30)  # external pull-ups
        self.uo_out = SimpleNamespace(value=0)
        self.ui_in = SimpleNamespace(value=0)
        self.uio_in = SimpleNamespace(value=0)
        self.uio_oe_pico = SimpleNamespace(value=0)
        self.corrupt = None
        self.reject_run = False
        self.auto_clock = True

    def clock_project_stop(self):
        self.auto_clock = False

    def reset_project(self, active):
        self.reset = active

    def clock_project_once(self):
        assert not self.auto_clock
        if self.reset:
            self.memory = [0] * 16
            self.uo_out.value = 1
            return
        oe = self.uio_oe_pico.value
        cmd = (self.uio_in.value & oe) | (self.uio_out.value & ~oe)
        self.commands.append(cmd)
        if cmd & 128:
            address = (cmd >> 1) & 15
            if cmd & 64:
                self.memory[address] = self.ui_in.value
            self.uo_out.value = self.memory[address] ^ int(cmd == self.corrupt)
        elif cmd & 64:
            self.uo_out.value = 1
        elif cmd in (2, 6, 14, 0x32):
            self.uo_out.value = 1 if self.reject_run else 3
        else:
            raise AssertionError(cmd)


class LoaderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "program.csv"
        self.board = Board()

    def image(self, source="SET 1", rx=False, stream=False):
        rows = list(transactions(source, 434, rx=rx, stream=stream))
        self.path.write_text("uio_in,ui_in,expected_uo_out\n" +
                             "".join("0x%02X,0x%02X,0x%02X\n" % row for row in rows))
        return rows

    def test_launch_modes(self):
        self.image(Path(__file__).with_name("uart_rx.asm").read_text(), stream=True)
        start(self.board, load(self.board, self.path))
        self.assertEqual(self.board.commands[-1], 14)
        for source, rx in [("SET 1", False), ("SHIFT 0", True), (probe_source(80), False)]:
            board = Board()
            rows = self.image(source, rx)
            launch = load(board, self.path)
            self.assertEqual(board.commands, [row[0] for row in rows[:-1]])
            self.assertEqual(board.memory, [row[1] for row in rows[1:17]])
            start(board, launch)
            self.assertEqual(board.commands[-1], rows[-1][0])
            self.assertEqual(board.uio_in.value, 0)
            self.assertEqual(board.uio_oe_pico.value, 0xCF if launch == 0x32 else 255)

    def test_bad_readback_resets_without_run(self):
        self.image()
        for address in range(16):
            board = Board()
            board.corrupt = 0x80 + 2 * address
            with self.assertRaisesRegex(RuntimeError, "expected"):
                load(board, self.path)
            self.assertTrue(board.reset)
            self.assertEqual(board.uio_oe_pico.value, 0)
            self.assertNotIn(2, board.commands)

    def test_malformed_input_keeps_board_untouched(self):
        self.image()
        csv = self.path.read_text()
        for bad in (csv[:-16], csv.replace("0x80,", "0x82,"), csv.replace("0x02,", "0x32,")):
            self.path.write_text(bad)
            with self.assertRaises(ValueError):
                load(self.board, self.path)
            self.assertTrue(self.board.auto_clock)

    def test_stuck_bus_prevents_launch(self):
        self.image(probe_source(80))
        launch = load(self.board, self.path)
        self.board.uio_out.value = 0x10
        with self.assertRaisesRegex(RuntimeError, "SCL"):
            start(self.board, launch)
        self.assertEqual(len(self.board.commands), 33)

    def test_busy_missing_resets(self):
        self.image()
        launch = load(self.board, self.path)
        self.board.reject_run = True
        with self.assertRaisesRegex(RuntimeError, "busy"):
            start(self.board, launch)
        self.assertTrue(self.board.reset)


if __name__ == "__main__":
    unittest.main()
