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
    "JHIGH": (0xE0, 0, 15),
}
HALT = 0xC0
OPS.update({"OD": (0xD0, 0, 3), "HOLDOD": (0xDD, 1, 3), "OUTBIT": (0xD8, 0, 1),
            "SHIFT": (0xDA, 0, 1), "NEXT": (0xF0, 0, 15)})
SINGLE = {"PARK": 0xC3, "HALT": HALT, "WAITLOW": 0xC1, "CHECKRX": 0xC2,
          "ODBIT": 0xD4, "RELEASECLK": 0xD5, "LOWCLK": 0xD6,
          "CHECKSDA": 0xD7, "INBIT": 0xDC}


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
        if op in SINGLE and len(parts) == 1:
            words.append(SINGLE[op])
            continue
        if op not in OPS or len(parts) != 2:
            raise ValueError(f"line {number}: invalid instruction {' '.join(parts)}")
        base, low, high = OPS[op]
        arg = parts[1]
        if op in ("JMP", "JHIGH", "NEXT") and arg in labels:
            value = labels[arg]
        else:
            try:
                value = int(arg, 0)
            except ValueError:
                raise ValueError(f"line {number}: unknown operand {arg!r}") from None
        if not low <= value <= high:
            raise ValueError(f"line {number}: {op} expects {low}..{high}")
        if op in ("JMP", "JHIGH", "NEXT") and value >= len(lines):
            raise ValueError(f"line {number}: target outside program")
        words.append(base + value - low)
    return words


def divider_command(divider):
    if not 1 <= divider <= 8192:
        raise ValueError("divider must be in 1..8192")
    reload = divider - 1
    return 0x40 | ((reload >> 8) << 1), reload & 255


def transactions(source, divider=1, data_byte=0):
    """Start idle. Yield (command, data, expected output) after each edge."""
    if not 0 <= data_byte <= 255:
        raise ValueError("byte must be in 0..255")
    words = assemble(source)
    command, data = divider_command(divider)
    yield command, data, 1
    # STOP preserves valid bits. Replace the whole previous image.
    image = words + [HALT] * (16 - len(words))
    for address, word in enumerate(image):
        yield 0xC0 | (address << 1), word, word
    for address, word in enumerate(image):
        yield 0x80 | (address << 1), 0, word
    yield 2, data_byte, 3  # RUN


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--divider", type=int, default=1, help="clocks per tick (1..8192)")
    parser.add_argument("--byte", type=lambda s: int(s, 0), default=0)
    args = parser.parse_args()
    try:
        rows = list(transactions(args.source.read_text(encoding="utf-8-sig"), args.divider, args.byte))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("uio_in,ui_in,expected_uo_out")
    for row in rows:
        print(",".join(f"0x{byte:02X}" for byte in row))


if __name__ == "__main__":
    main()
