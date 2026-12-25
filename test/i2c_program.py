"""Print a single I2C write-address probe for a seven-bit device address."""

import argparse


def probe_source(address):
    if not 0x08 <= address <= 0x77:
        raise ValueError("use a non-reserved address from 0x08 to 0x77")
    lines = ["DRIVE 2", "WAIT 1"]  # START
    lines.extend(f"BIT {bit}" for bit in f"{address:07b}0")
    lines.append("READBIT")
    # Lower SCL before taking SDA back, then release SCL before SDA.
    lines.extend(["DRIVE 1", "DRIVE 3", "DRIVE 2", "WAIT 1", "DRIVE 0"])
    return "\n".join(lines)  # Fall through word 15 to stop.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", type=lambda value: int(value, 0))
    args = parser.parse_args()
    try:
        print(probe_source(args.address))
    except ValueError as error:
        parser.error(str(error))
