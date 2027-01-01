"""Print SPI assembly for repeated transmission or one exchange, MSB first."""

import argparse


def spi_source(byte, mode=0, capture=False):
    if not 0 <= byte <= 255:
        raise ValueError("expected a byte from 0 to 255")
    # SET bit 2 is CS_n. PULSE shifts its operand left by one for MOSI.
    if mode not in (0, 3):
        raise ValueError("expected SPI mode 0 or 3")
    # Mode 3 selects with SCLK high before the first falling edge.
    lines = ["frame: SET 4"] if mode == 0 else ["frame: SET 5", "SET 1"]
    op = "XFER" if capture else "PULSE"
    lines.extend(f"{op} {bit}" for bit in f"{byte:08b}")
    if mode == 0:
        lines.extend(["SET 0", "SET 4"])
    else:
        # Hold the last bit and high clock for an extra tick before release.
        lines.extend([f"SET {1 | ((byte & 1) << 1)}", "SET 5"])
    lines.append("HALT" if capture else "JMP frame")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("byte", type=lambda s: int(s, 0))
    parser.add_argument("--mode", type=int, choices=(0, 3), default=0)
    parser.add_argument("--capture", action="store_true", help="exchange one byte and halt")
    args = parser.parse_args()
    try:
        print(spi_source(args.byte, args.mode, args.capture))
    except ValueError as error:
        parser.error(str(error))
