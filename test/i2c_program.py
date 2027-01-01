"""Print an I2C address probe or a one-byte write."""

import argparse


def probe_source(address, data=None):
    if not 0x08 <= address <= 0x77:
        raise ValueError("use a non-reserved address from 0x08 to 0x77")
    lines = ["DRIVE 2", "WAIT 1"]  # START
    if data is None:
        lines.extend(f"BIT {bit}" for bit in f"{address:07b}0")
        lines.append("READBIT")
    else:
        if not 0 <= data <= 255:
            raise ValueError("data must be a byte")
        for index, byte in enumerate((address << 1, data)):
            lines.extend([f"NIBBLE {byte >> 4}", f"NIBBLE {byte & 15}", "READBIT"])
            if index == 0:
                lines.append("JHIGH stop")
    # Lower SCL before taking SDA back, then release SCL before SDA.
    lines.extend(["stop: DRIVE 1", "DRIVE 3", "DRIVE 2", "WAIT 1", "DRIVE 0"])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("--data", type=lambda value: int(value, 0))
    args = parser.parse_args()
    try:
        print(probe_source(args.address, args.data))
    except ValueError as error:
        parser.error(str(error))
