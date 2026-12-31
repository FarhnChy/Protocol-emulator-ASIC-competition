# Programmable Protocol Emulator

**Farhan Chowdhury** · Jane Street ASIC competition · Tiny Tapeout IHP CMOS5L

This chip runs small programs that control digital pins. Load one program
to send a UART character, then load another to exchange an SPI byte.
The same hardware runs both.

[![RTL tests](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/test.yaml/badge.svg?branch=feature%2Fspi-mode0)](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/test.yaml?query=branch%3Afeature%2Fspi-mode0)
[![Tiny Tapeout build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/gds.yaml/badge.svg?branch=feature%2Fspi-mode0)](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/gds.yaml?query=branch%3Afeature%2Fspi-mode0)

**No board is needed** to run the tests or enter the [competition](https://blog.janestreet.com/protocol-emulator-asic-competition/).
The current design targets 8×4 tiles. It has been tested in simulation only.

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

## How it works

1. A Python assembler turns instructions into bytes.
2. A host writes the bytes into memory and checks them before starting.
3. The sequencer reads each instruction and changes pins, waits or samples inputs.
4. The host can read captured bits after execution or drain the UART queue while the program runs.

[Architecture walkthrough](docs/architecture.md) · [Pins and instructions](docs/info.md)

## Build and test

```sh
python test/check_assembler.py
python test/check_uart_program.py
python test/check_board_loader.py
```

These check program generation and the loader against a simulated board.
Each push runs the RTL tests and starts the official Tiny Tapeout flow.
The [verification guide](test/README.md) explains how to reproduce the
tests and find the GDS layout, precheck and gate-level results.

## Optional hardware demo

For a physical demo, use a compatible board containing this design and a
USB connection. Keep peripherals isolated during loading. [SPI](docs/spi.md)
needs chip-select gating and [I²C](docs/i2c.md) needs pull-ups.
The MicroPython loader has been tested against a board model.

[Competition scope](COMPETITION_RULES.md) · [Submission summary](docs/submission.md) · [Build results](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions)

I used AI to help write Verilog, build the Python assembler and loader,
design simulation tests and document the results.
