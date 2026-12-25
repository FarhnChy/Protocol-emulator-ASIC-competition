# Programmable Protocol Emulator

**Farhan Chowdhury** | Jane Street ASIC competition | Tiny Tapeout IHP CMOS5L

Once a chip is fabricated, how do you teach it a new protocol?

My approach is to put the timing and pin changes in a tiny program. I can
load 16 bytes, run them, then stop and load something completely different.
The same six output pins can send a UART character, generate a square wave,
or control a traffic light that responds to an input.

**Current stage** — The programmable engine works in RTL simulation.
I haven't tested it on fabricated silicon.

[Run an example](#try-it-in-five-instructions) · [See the tests](#how-i-check-it) · [What's next](#what-im-working-on-next)

## What can it do?

| Demo | What to watch | What it shows |
| --- | --- | --- |
| [Square wave](test/pulse.asm) | Output 2 alternates high and low | Precise timing with a loop |
| [UART transmitter](docs/programmed-uart.md) | Output 2 sends the letter **A** repeatedly | A program can produce a serial data frame |
| [SPI transmitter](test/spi.asm) | Output 3 clocks out four bits on output 2 | A single SET controls data, clock and chip select together |
| [Traffic light](test/traffic.asm) | Outputs 2, 3 and 4 represent green, yellow and red | The program can read input 0 and decide when to change state |

I started with a dedicated UART transmitter on output 0. The interesting
part of the second demo is that it sends the same kind of signal on output 2
using ordinary pin instructions. The processor never needs a UART instruction.

## Try it in five instructions

Start with [pulse.asm](test/pulse.asm). Each line fits in one byte.

```asm
loop: SET 1     # Turn output 2 on
      WAIT 3    # Keep it on for three more ticks
      SET 0     # Turn it off
      WAIT 2    # Keep it off for two more ticks
      JMP loop  # Go back to the start
```

Why are the waits different? The jump takes one tick while the output is
still low. Both halves of the wave end up exactly four ticks long.

```text
Tick          1   2   3   4   5   6   7   8  |  1
Instruction  SET WAIT  -   -  SET WAIT  -  JMP | SET
Output 2      1   1   1   1   0   0   0   0  |  1
```

From the repository root, run the assembler with Python 3.11 or newer.
You can do this without a board or a Verilog simulator.

```sh
python test/assembler.py test/pulse.asm --divider 500
```

The first three lines should look like this.

```csv
uio_in,ui_in,expected_uo_out
0x42,0xF3,0x01
0xC0,0x01,0x01
```

Each data row describes one rising clock edge. The first sets the speed.
The next writes `SET 1` to address zero. The remaining rows finish loading
the program, check the memory contents and start execution. The tool prints
the pin values a host should drive. A board driver is still on my roadmap.

At a 50 MHz clock, a divider of 500 gives one tick every 10 microseconds.
Eight ticks make an 80-microsecond period, or **12.5 kHz**. Try changing
the divider to 1,000. The same program now produces **6.25 kHz**.

[Follow the loading and waveform guide](docs/assembler.md)

## Send a UART character

```sh
python test/uart_program.py 0x41 --divider 434
```

`0x41` is ASCII **A**. At 50 MHz, 434 clocks per bit gives about
115,207 baud, close to the standard 115,200 setting. Read the eight
data bits from left to right, least significant bit first.

```text
Idle | Start |      Data       | Stop | Jump
  1  |   0   | 1 0 0 0 0 0 1 0 |   1  |  1
```

Change `0x41` to `0x42` to send **B**. The generated program repeats one
byte until stopped. [See the UART walkthrough](docs/programmed-uart.md).

## Send four bits over SPI

```sh
python test/assembler.py test/spi.asm --divider 5
```

The demo repeats **1011** most significant bit first. Probe outputs 4
(active-low chip select), 3 (SCLK) and 2 (MOSI). While select is low,
sample MOSI on each rising edge of SCLK. The clock idles low (mode 0).
At 50 MHz each tick lasts 100 ns, giving a 5 MHz clock during the burst.
The receiver test checks two frames at each of two divider settings.

Use a logic analyzer for this transmit-only demo. Reset, STOP and RUN
initially drive select low, and loading drives readback on these pins.
Isolate any peripheral until the first deselected tick and before stopping
or reloading. The demo needs a receiver that accepts four-bit frames.

## Inside the chip

| Part | What it does |
| --- | --- |
| [Host interface](src/project.v) | Accepts program bytes, sets the speed and handles RUN and STOP. |
| [Instruction memory](src/program_store.v) | Stores 16 bytes and tracks which addresses have been written since reset. |
| [Sequencer](src/sequencer.v) | Tracks the next instruction, counts down delays and updates six outputs. |
| [Dedicated UART](src/uart_tx.v) | Sends a byte independently of the program memory at four clocks per bit. |

The sequencer has six instructions. **SET** changes the pins, **WAIT** holds
them steady and **JMP** selects the next address. **SAMPLE** saves one input
bit, **JHIGH** jumps if that bit was high and **HALT** stops the program.

One tick can last 1 to 8,192 clocks. STOP still works on the next clock edge
and keeps the program. Reset invalidates memory and restores one clock per
tick. The assembler fills spare addresses with HALT so a shorter replacement
program can't accidentally run the end of an older one.

During loading, the output pins carry memory readback. Keep sensitive devices
disconnected or disabled until loading is complete.

[Pin map and instruction encoding](docs/info.md) · [Tile configuration](info.yaml) · [Timing constraints](src/config.json)

## How I check it

Run these two Python checks to test the assembler, divider settings and
all 256 possible UART byte values.

```sh
python test/check_assembler.py
python test/check_uart_program.py
```

The [Cocotb tests](test/test.py) drive the chip's input pins and check the
outputs after each clock edge. They cover reset, reloading, invalid jumps,
branching and UART bit timing. To inspect the signals yourself, follow the
[simulation setup](test/README.md) and open `test/tb.fst`.

- [RTL simulation](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/test.yaml) checks the Verilog behavior.
- [Physical design](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/gds.yaml) builds the layout, tests the synthesized circuit and runs Tiny Tapeout precheck.

The design targets **6 × 4 tiles** and a **20 ns clock period**. Those are
design targets. Silicon measurements will have to wait for fabrication.

## What I'm working on next

1. **SPI** — Extend the four-bit transmit demo to byte transfers and input capture.
2. **Board loading** — Apply the assembler's output from a microcontroller and verify readback before RUN.
3. **Input and bus support** — Explore UART reception and the ability to release a line for I²C.
4. **Submission checks** — Review timing and area, finalize the pinout and document a repeatable demo.

[Competition scope](COMPETITION_RULES.md) · [Original template](https://github.com/TinyTapeout/ttihp-verilog-template) · [Project setup](docs/baseline.md)

I used AI assistance for RTL development, Python tools, verification and documentation.
