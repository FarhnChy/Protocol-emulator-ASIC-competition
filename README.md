# Programmable protocol emulator ASIC

A 16-byte program controls six digital outputs on a Tiny Tapeout IHP CMOS5L
design for the Jane Street competition. Load a new program to switch from a
square wave to a repeating UART byte or a traffic light that reacts to an input.

[Assembler guide](docs/assembler.md) · [Pinout and instructions](docs/info.md) · [Verification](test/README.md) · [Competition scope](COMPETITION_RULES.md)

## See a waveform in five instructions

Run this from the repository root with Python 3.11 or newer.

```sh
python test/assembler.py test/pulse.asm --divider 500
```

The command translates [pulse.asm](test/pulse.asm) into a CSV of host pin
values and expected readbacks. Each row takes one rising clock edge. The
tool prints the transactions for a host to apply. It does not drive a board.

```asm
loop: SET 1
      WAIT 3
      SET 0
      WAIT 2
      JMP loop
```

After RUN, the first SET executes on the next rising edge. Here is what
a logic analyzer should show on output 2. Each column is one sequencer tick.

```text
Tick          1   2   3   4   5   6   7   8 | 1   2
Instruction  SET WAIT  -   -  SET WAIT  -  JMP|SET WAIT
uo_out[2]     1   1   1   1   0   0   0   0 | 1   1
```

The jump takes the fourth low tick. At a 50 MHz input clock and 500
clocks per tick, each tick lasts 10 microseconds. The resulting square
wave has a period of 80 microseconds and a frequency of **12.5 kHz**.

## Try another program

| Example | Command | Expected behavior |
| --- | --- | --- |
| [Programmed UART](docs/programmed-uart.md) | `python test/uart_program.py 0x41 --divider 434` | Repeating ASCII A on output 2, 8N1 at about 115,207 baud with a 50 MHz clock |
| [Traffic light](test/traffic.asm) | `python test/assembler.py test/traffic.asm` | Sample input 0 and branch from green to yellow and red on outputs 2 through 4 |

For simulation, follow the [Cocotb setup](test/README.md) and inspect
`test/tb.fst`. The traffic light runs at digital simulation speeds.
Slow the input clock for a visible LED demo.

## How the hardware works

```text
Host writes --> 16 x 8 program store --> instruction decoder --> six output pins
                       ^                       |
                       |                       |
                  program counter <---- jump or sampled input
                                               ^
Clock --> programmable counter --> tick -------+
```

- [Wrapper](src/project.v) selects the host interface or running engine.
  During programming the output bus carries readback. Isolate sensitive loads.
- [Program store](src/program_store.v) tracks which addresses have been written.
  Reset invalidates all words. The assembler pads short programs with HALT
  so a reload cannot fall through into old instructions.
- [Sequencer](src/sequencer.v) executes SET, WAIT, JMP, SAMPLE, JHIGH and HALT.
  Each tick takes 1 to 8,192 clock cycles. STOP acts on the next rising edge
  and preserves memory and speed. Reset restores one clock per tick.
- [Fixed UART TX](src/uart_tx.v) uses output 0 and four clocks per bit.
  The programmable UART example uses the sequencer on output 2 instead.
  Output 1 reports busy while either engine runs.

## Verification and scope

Run the host checks without a simulator.

```sh
python test/check_assembler.py
python test/check_uart_program.py
```

[RTL tests](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/test.yaml) exercise the design in Icarus
Verilog. The [physical workflow](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/gds.yaml) builds the
layout, runs gate-level tests and checks the design against Tiny Tapeout rules.
The [project configuration](info.yaml) requests 6 x 4 tiles. The 20 ns
[clock target](src/config.json) is a design constraint. Physical hardware
has not been validated.

UART reception, SPI, I2C and a board-connected loader remain future work.

Based on the [official Tiny Tapeout template](https://github.com/TinyTapeout/ttihp-verilog-template).
See [baseline notes](docs/baseline.md) for provenance. AI assistance contributed
to the RTL, host tools, tests and documentation.
