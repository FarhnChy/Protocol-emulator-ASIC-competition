"""Print mode-0 SPI assembly for one repeating byte, MSB first."""

import argparse


def spi_source(byte):
    if not 0 <= byte <= 255:
        raise ValueError("expected a byte from 0 to 255")
    # SET bit 2 is CS_n. PULSE shifts its operand left by one for MOSI.
    lines = ["frame: SET 4"]
    lines.extend(f"PULSE {bit}" for bit in f"{byte:08b}")
    lines.extend(["SET 0", "SET 4", "JMP frame"])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("byte", type=lambda s: int(s, 0))
    args = parser.parse_args()
    try:
        print(spi_source(args.byte))
    except ValueError as error:
        parser.error(str(error))
