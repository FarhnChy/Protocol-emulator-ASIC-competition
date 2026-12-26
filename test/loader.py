"""Load assembler CSV on a MicroPython host with a manually stepped clock."""


def load(stream, cycle, release_bus=None):
    """cycle(command, data) returns the settled output byte after one edge."""
    if stream.readline().strip() != "uio_in,ui_in,expected_uo_out":
        raise ValueError("expected assembler CSV")
    rows = [tuple(int(field, 0) for field in line.split(","))
            for line in stream if line.strip()]
    if len(rows) != 34 or any(len(row) != 3 or any(v < 0 or v > 255 for v in row)
                              for row in rows):
        raise ValueError("invalid program image")
    if rows[0][0] & 0xC1 != 0x40 or rows[0][2] != 1 or rows[-1][::2] != (2, 3):
        raise ValueError("invalid divider or RUN")
    for i in range(16):
        word = rows[i + 1][1]
        if rows[i + 1] != (192 + 2*i, word, word) or rows[i + 17] != (128 + 2*i, 0, word):
            raise ValueError("invalid image at address %d" % i)
    if release_bus is None and any(0xD0 <= b <= 0xD7 or 0xDD <= b <= 0xDF
                                   for _, b, _ in rows[1:17]):
        raise ValueError("open-drain program needs release_bus")
    for index, (cmd, data, expected) in enumerate(rows[:-1]):
        if cycle(cmd, data) != expected:
            cycle(0, 0)
            raise OSError("readback failed at row %d" % index)
    cycle(0, 0)
    if release_bus is not None:
        release_bus()
    if cycle(2, rows[-1][1]) != 3:
        cycle(4, 0)
        raise OSError("RUN failed")
