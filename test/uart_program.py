"""Print the host writes for a repeating 8N1 byte on uo_out[2]."""

import argparse


def uart_program(byte):
    if not 0 <= byte <= 255:
        raise ValueError("expected a byte from 0 to 255")
    # SET uses the low six bits directly. Each instruction lasts one clock.
    data = [(byte >> bit) & 1 for bit in range(8)]
    return [1, 0, *data, 1, 0x80]  # idle, start, data, stop, JMP 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("byte", type=lambda value: int(value, 0), help="e.g. 0x41 or 65")
    args = parser.parse_args()
    try:
        program = uart_program(args.byte)
    except ValueError as error:
        parser.error(str(error))
    print("uio_in ui_in")
    for address, word in enumerate(program):
        print(f"0x{0xC0 + 2 * address:02X}   0x{word:02X}")
    print("0x02   0x00  RUN")
    print("0x00   0x00  hold until STOP (0x04)")
