# SpiceFlow — Reprogrammable Protocol Emulator ASIC

**Team members** · Farhan Chowdhury and Kenny Kwan

[Jane Street ASIC Competition](https://blog.janestreet.com/protocol-emulator-asic-competition/) · Tiny Tapeout · IHP CMOS5L · 8×4 tiles

Load a new program to change which protocol the chip speaks, even after
fabrication. A host writes up to 16 bytes of instructions, checks them and
starts the program. The chip then controls output pins and samples inputs
on its own.

## What can it do?

One program runs at a time. These examples have been tested in simulation.

| Protocol | Example |
| --- | --- |
| [UART](docs/programmed-uart.md) | Send a character or receive consecutive bytes into an eight-byte queue. |
| [SPI](docs/spi.md) | Exchange one byte in mode 0 or 3, or [send four bits](test/spi.asm) in mode 0. |
| [I²C](docs/i2c.md) | Check whether a device responds or write one byte. Requires pull-ups and a device that doesn't stretch the clock. |

## Try it without a board

This [five-byte program](test/pulse.asm) makes a square wave on output 2.
SET and JMP each take one tick. WAIT lasts as many ticks as you specify.

```asm
loop: SET 1     # Raise output 2
      WAIT 3    # Keep it high for three more ticks
      SET 0     # Lower output 2
      WAIT 2    # Keep it low for two more ticks
      JMP loop  # Spend one tick jumping back
```

The output stays high for four ticks and low for four ticks. From the
repository root, use Python 3.11 to print the commands for loading and
running the program.

```sh
python test/assembler.py test/pulse.asm --divider 500
```

[Read the assembler output](docs/assembler.md) · [Load a program with MicroPython](docs/board.md)

## Run the tests

Run `python verify.py --software` to check the assembler, UART generator and
board-loader model. For hardware simulation, follow the [setup guide](test/README.md)
and run `python verify.py`.

## Competition submission

The [pinned candidate](docs/submission.md) (`70342a1`) passed
[24 RTL tests](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281368)
and [24 gate-level tests, GDS generation and Tiny Tapeout precheck](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281337).
The design has not been tested on a physical board or fabricated silicon.

[Architecture](docs/architecture.md) · [Pins and instruction set](docs/info.md) · [RTL](src/) · [Tests](test/) · [License](LICENSE)

AI assisted with Verilog, Python tools, simulation tests and documentation.
