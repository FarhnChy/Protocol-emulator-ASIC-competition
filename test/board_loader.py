"""MicroPython loader for the selected Tiny Tapeout project. See docs/board.md."""


def read_image(path):
    # Validate the complete assembler output before touching any GPIO.
    with open(path) as stream:
        if stream.readline().strip() != "uio_in,ui_in,expected_uo_out":
            raise ValueError("expected assembler CSV")
        rows = []
        for line in stream:
            row = tuple(int(field, 16) for field in line.strip().split(","))
            if len(row) != 3 or len(rows) >= 34 or any(b < 0 or b > 255 for b in row):
                raise ValueError("invalid transaction")
            rows.append(row)
    if len(rows) != 34:
        raise ValueError("expected 34 transactions")
    command, data, expected = rows[0]
    if command & 0xC1 != 0x40 or expected != 1:
        raise ValueError("invalid divider")
    bus = False
    for address in range(16):
        word = rows[1 + address][1]
        if (rows[1 + address] != (0xC0 + 2 * address, word, word) or
                rows[17 + address] != (0x80 + 2 * address, 0, word)):
            raise ValueError("invalid image at address %d" % address)
        if 0xC1 <= word <= 0xC7 or 0xA0 <= word <= 0xAF:
            bus = True
    launch = rows[-1]
    if launch not in ((2, 0, 3), (6, 0, 3), (14, 0, 3), (0x32, 0, 3)) or bus != (launch[0] == 0x32):
        raise ValueError("invalid launch command")
    if launch[0] == 14 and [r[1] for r in rows[1:17]] != [240]*8 + [200] + [192]*7:
        raise ValueError("invalid UART stream program")
    if launch[0] in (6, 14) and command == 0x40 and data < 3:
        raise ValueError("UART RX needs at least four clocks per bit")
    return rows


def reset(tt):
    tt.clock_project_stop()
    tt.reset_project(True)
    tt.uio_oe_pico.value = 0
    tt.clock_project_once()
    tt.uio_in.value = 0
    tt.ui_in.value = 0


def load(tt, path):
    """With peripherals isolated, reset, write and verify. Return the pending RUN."""
    rows = read_image(path)
    reset(tt)
    try:
        tt.uio_oe_pico.value = 0xFF
        tt.reset_project(False)
        for index, (command, data, expected) in enumerate(rows[:-1]):
            tt.ui_in.value = data
            tt.uio_in.value = command
            tt.clock_project_once()
            actual = int(tt.uo_out.value)
            if actual != expected:
                raise RuntimeError("row %d command 0x%02X expected 0x%02X got 0x%02X"
                                   % (index + 1, command, expected, actual))
        tt.uio_in.value = 0
        launch = rows[-1][0]
        if launch == 0x32:
            tt.uio_oe_pico.value = 0xCF
        return launch
    except BaseException:
        reset(tt)
        raise


def start(tt, launch):
    """Pulse RUN and leave the clock stopped just before the first instruction."""
    if launch not in (2, 6, 14, 0x32):
        raise ValueError("use the command returned by load")
    if launch == 0x32:
        if int(tt.uio_oe_pico.value) & 0x30 or int(tt.uio_out.value) & 0x30 != 0x30:
            raise RuntimeError("release SCL and SDA and check pull-ups")
    try:
        tt.uio_in.value = launch & 0xCF
        tt.clock_project_once()
        tt.uio_in.value = 0
        if int(tt.uo_out.value) != 3:
            raise RuntimeError("RUN did not assert busy")
    except BaseException:
        reset(tt)
        raise
