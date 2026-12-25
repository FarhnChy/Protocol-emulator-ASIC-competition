# Programmable Protocol Emulator

**Farhan Chowdhury** · Jane Street ASIC competition · Tiny Tapeout IHP CMOS5L

This chip runs small programs that control digital pins. Load one program
to send a UART character, then load another to exchange an SPI byte.
The same hardware runs both.

**Status** — Tested in simulation. No fabricated silicon or board measurements yet.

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
| [UART](docs/programmed-uart.md) | Send the letter A or receive one 8N1 byte and check the stop bit |
| [SPI](docs/spi.md) | Send and receive one byte at the same time in mode 0 or 3 |
| [I²C](docs/i2c.md) | Probe an address or write one data byte and check both acknowledgements |
| [Traffic light](test/traffic.asm) | Change the light sequence when an input goes high |

## How it works

1. A Python assembler turns instructions into bytes.
2. A host writes the bytes into memory and checks them before starting.
3. The sequencer reads each instruction and changes pins, waits or samples inputs.
4. After the program stops, the host can read the last eight captured bits.

[Architecture walkthrough](docs/architecture.md) · [Pins and instructions](docs/info.md)

## Run the checks

```sh
python test/check_assembler.py
python test/check_uart_program.py
python test/check_board_loader.py
```

These check program generation and the loader against a simulated board.
[Run the RTL tests](test/README.md) to
see how the Verilog behaves clock by clock.

## Before connecting a board

Loading and readback share pins with peripherals. Keep devices isolated
during loading, gate SPI chip select and follow the I²C wiring guide.
The loader still needs testing on physical hardware. The receive examples
handle one exchange at a time.

[Competition scope](COMPETITION_RULES.md) · [Build results](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions)

I used AI assistance for RTL, Python tools, tests and documentation.
