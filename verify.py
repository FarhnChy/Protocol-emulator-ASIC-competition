"""Run the software checks and, by default, the RTL simulation."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


TEST = Path(__file__).resolve().parent / "test"


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=TEST, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--software", action="store_true", help="only run Python checks")
    args = parser.parse_args()
    if not __debug__:
        sys.exit("Disable Python optimization so test assertions run.")
    for script in ("check_assembler.py", "check_uart_program.py", "check_board_loader.py"):
        run(sys.executable, script)
    if args.software:
        return

    missing = [tool for tool in ("make", "iverilog", "vvp", "cocotb-config")
               if not shutil.which(tool)]
    if missing:
        sys.exit("Missing RTL tools: " + ", ".join(missing))
    report = TEST / "results.xml"
    report.unlink(missing_ok=True)
    run("make", "clean")
    run("make", "SIM=icarus", "GATES=no")
    run(sys.executable, "-m", "cocotb_tools.check_results", report.name)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
