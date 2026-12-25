"""Assemble a pin program and emit one host transaction per rising edge."""

import argparse
from pathlib import Path
import re

# Base opcode, minimum and maximum source operand.
OPS = {
    "SET": (0x00, 0, 63),
    "WAIT": (0x40, 1, 64),
    "JMP": (0x80, 0, 15),
    "SAMPLE": (0xC8, 0, 7),
    "PULSE": (0xD0, 0, 15),
    "JHIGH": (0xE0, 0, 15),
    "SHIFT": (0xF0, 0, 7),
    "XFER": (0xF8, 0, 7),
    "DRIVE": (0xC4, 0, 3),
    "BIT": (0xC1, 0, 1),
    "NIBBLE": (0xA0, 0, 15),
}
HALT = 0xC0


def assemble(source):
    labels = {}
    lines = []
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if ":" in line:
            name, line = line.split(":", 1)
            if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name) or name in labels:
                raise ValueError(f"line {number}: invalid or duplicate label {name!r}")
            labels[name] = len(lines)
        if line.strip():
            if len(lines) == 16:
                raise ValueError(f"line {number}: program exceeds 16 words")
            lines.append((number, line.split()))
    if not lines:
        raise ValueError("empty program")

    words = []
    for number, parts in lines:
        op = parts[0].upper()
        if op in ("HALT", "READBIT") and len(parts) == 1:
            words.append(HALT if op == "HALT" else 0xC3)
            continue
        if op not in OPS or len(parts) != 2:
            raise ValueError(f"line {number}: invalid instruction {' '.join(parts)}")
        base, low, high = OPS[op]
        arg = parts[1]
        if op in ("JMP", "JHIGH") and arg in labels:
            value = labels[arg]
        else:
            try:
                value = int(arg, 0)
            except ValueError:
                raise ValueError(f"line {number}: unknown operand {arg!r}") from None
        if not low <= value <= high:
            raise ValueError(f"line {number}: {op} expects {low}..{high}")
        if op in ("JMP", "JHIGH") and value >= len(lines):
            raise ValueError(f"line {number}: target outside program")
        words.append(base + value - low)
    return words


def divider_command(divider):
    if not 1 <= divider <= 8192:
        raise ValueError("divider must be in 1..8192")
    reload = divider - 1
    return 0x40 | ((reload >> 8) << 1), reload & 255


def transactions(source, divider=1, *, rx=False, stream=False):
    """Start idle. Yield (command, data, expected output) after each edge."""
    words = assemble(source)
    bus = any(0xC1 <= word <= 0xC7 or 0xA0 <= word <= 0xAF for word in words)
    if stream and (rx or words != [0xF0]*8 + [0xC8, HALT]):
        raise ValueError("use --stream with uart_rx.asm alone")
    if (rx or stream) and (bus or divider < 4):
        raise ValueError("RX launch requires at least four clocks per bit and no bus instructions")
    command, data = divider_command(divider)
    yield command, data, 1
    # STOP preserves valid bits. Replace the whole previous image.
    image = words + [HALT] * (16 - len(words))
    for address, word in enumerate(image):
        yield 0xC0 | (address << 1), word, word
    for address, word in enumerate(image):
        yield 0x80 | (address << 1), 0, word
    # Open-drain programs need both shared pins released before launch.
    yield (0x0E if stream else 0x06 if rx else 0x32 if bus else 2), 0, 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--rx", action="store_true", help="arm on an idle-to-low transition on input 0")
    parser.add_argument("--stream", action="store_true", help="repeat UART reception into the FIFO")
    parser.add_argument("--divider", type=int, default=1, help="clocks per tick (1..8192)")
    args = parser.parse_args()
    try:
        rows = list(transactions(args.source.read_text(encoding="utf-8-sig"), args.divider,
                                 rx=args.rx, stream=args.stream))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("uio_in,ui_in,expected_uo_out")
    for row in rows:
        print(",".join(f"0x{byte:02X}" for byte in row))


if __name__ == "__main__":
    main()
