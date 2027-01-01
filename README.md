# Programmable Protocol Emulator

**Farhan Chowdhury** · Jane Street ASIC competition · Tiny Tapeout IHP CMOS5L

This chip runs small programs that control digital pins. Load one program
to send a UART character, then load another to exchange an SPI byte.
The same hardware runs both.

The [submission candidate](docs/submission.md) is the **8×4** design at
[`70342a1`](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/tree/70342a1c159c7a9791ffdcdbcca99a566f3a48bf)
on `feature/spi-mode0`. The 6×4 snapshot at `7273a07` predates this design.
Hosted RTL and gate-level simulations each passed 24 tests. No board or
fabricated silicon was tested.

## Try a five-byte program

Each line in [pulse.asm](test/pulse.asm) takes one byte of the 16-byte memory.

```asm
loop: SET 1     # Raise output 2
      WAIT 3    # Hold for three more ticks
      SET 0     # Lower output 2
      WAIT 2    # Hold for two more ticks
      JMP loop  # Repeat
```

The jump takes one tick. That gives four ticks high and four ticks low.

From the project folder, run this with Python 3.11 or newer.

```sh
python test/assembler.py test/pulse.asm --divider 500
```

This prints the commands a host would use to load, verify and run the
program. At 50 MHz, each tick lasts 10 microseconds and the output is
a 12.5 kHz square wave. [Follow the waveform](docs/assembler.md) or
[load the program with MicroPython](docs/board.md).

## What can it do?

| Example | What to look for |
| --- | --- |
| [UART](docs/programmed-uart.md) | Send the letter A or receive consecutive 8N1 bytes into an eight-byte queue |
| [SPI](docs/spi.md) | Send and receive one byte at the same time in mode 0 or 3 |
| [I²C](docs/i2c.md) | Probe an address or write one data byte and check both acknowledgements |
| [Traffic light](test/traffic.asm) | Change the light sequence when an input goes high |

## Send four bits over SPI

```sh
python test/assembler.py test/spi.asm --divider 5
```

The [four-bit program](test/spi.asm) repeats **1011** most significant bit first. Probe outputs 4
(active-low chip select), 3 (SCLK) and 2 (MOSI). While select is low,
sample MOSI on each rising edge of SCLK. The clock idles low (mode 0).
At 50 MHz each tick lasts 100 ns, giving a 5 MHz clock during the burst.
The receiver test checks two frames at each of two divider settings.

Use a logic analyzer for this transmit-only demo. Reset, STOP and RUN
initially drive select low, and loading drives readback on these pins.
Isolate any peripheral until the first deselected tick and before stopping
or reloading. The demo needs a receiver that accepts four-bit frames.

## How it works

1. A Python assembler turns instructions into bytes.
2. A host writes the bytes into memory and checks them before starting.
3. The sequencer reads each instruction and changes pins, waits or samples inputs.
4. The host can read captured bits after execution or drain the UART queue while the program runs.

[Architecture walkthrough](docs/architecture.md) · [Pins and instructions](docs/info.md)

## Build and test

```sh
python verify.py --software
python verify.py
```

The first command checks assembly, UART generation and the board-loader model
with Python alone. The second also runs Icarus and checks Cocotb's XML report.
Follow the [setup guide](test/README.md) first for the full run.
Pushes and pull requests run lint and full verification. The physical flow
runs on relevant pushes or manual dispatch.

The examples share one sequencer. SPI covers modes 0 and 3. I²C assumes
one controller, no clock stretching and both lines high before readback.
The 50 MHz examples use the design constraint.

## Optional hardware demo

For a physical demo, use a compatible board containing this design and a
USB connection. Keep peripherals isolated during loading. [SPI](docs/spi.md)
needs chip-select gating and [I²C](docs/i2c.md) needs pull-ups.
The MicroPython loader has been tested against a board model.

[Competition scope](COMPETITION_RULES.md) · [Submission summary](docs/submission.md) · [Build results](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions)

I used AI to help write Verilog, build the Python assembler and loader,
design simulation tests and document the results.
