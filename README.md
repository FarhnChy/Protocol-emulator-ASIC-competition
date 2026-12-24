# Protocol-emulator-ASIC-competition
Programmable ASIC protocol emulator for the Jane Street Tiny Tapeout competition.

**Start here** with the [assembler and waveform walkthrough](docs/assembler.md).

The chip executes 16-byte programs to control six pins and has a separate
fixed 8N1 UART transmitter. Try the [square-wave example](docs/info.md#pin-sequencer).
UART receive, SPI, and I2C are future work.

The [traffic light example](docs/info.md#traffic-light-example) shows how
a loaded program can read a signal and decide what to do next. Green stays
on until a request is detected, then yellow and red follow before green returns.

- [Competition rules and agreed scope](COMPETITION_RULES.md)
- [Baseline setup, provenance, checks, and workflow instructions](docs/baseline.md)
- [Project datasheet](docs/info.md)
- [Loader and UART verification](test/README.md)

The template was merged from the official
[TinyTapeout/ttihp-verilog-template](https://github.com/TinyTapeout/ttihp-verilog-template).
The official GitHub Actions flow builds GDS with LibreLane, runs precheck,
and runs gate-level tests. See the baseline guide before launching it.

Repository layout:

- `src/`: Tiny Tapeout wrapper, reusable UART transmitter, and physical-flow configuration.
- `test/`: matching Cocotb test, Verilog harness, and simulation Makefile.
- `info.yaml`: project metadata, source list, pin descriptions, and 6x4 tile size.
- `.github/workflows/`: official RTL test, GDS, documentation, and FPGA workflows.
- `docs/`: datasheet and baseline instructions.
- `.devcontainer/` and `.vscode/`: optional upstream development setup.

AI assistance was used to inspect and merge the template, document the baseline,
and develop the UART RTL, Cocotb tests, and milestone documentation.
