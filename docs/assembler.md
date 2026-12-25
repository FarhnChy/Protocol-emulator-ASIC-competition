# From a text file to a pin waveform

Run these commands from the repository root with Python 3.11 or newer.

```sh
python test/assembler.py test/pulse.asm
python test/assembler.py test/traffic.asm
python test/check_assembler.py
```

The first example drives a repeating square wave on output 2. The second
reproduces the existing traffic light program, including the request on input 0.
Each command to the assembler prints CSV for a synchronous host. It does
not connect to a board. Edit a copy of either example to change the program.

## Loading

1. After selection, clock once with rst_n low and both input buses zero.
   Release reset. For a live replacement, clock STOP (uio_in = 0x04)
   instead. Drive uio_in = 0 and wait for uo_out[1] to clear so any fixed
   UART frame can finish.
2. Drive each CSV row's uio_in and ui_in before a rising edge. Keep them
   stable while reading uo_out after the edge settles. The first 16 rows
   after the divider command write all words, including HALT padding.
   The next 16 read them back.
   On mismatch, abort before RUN, reset and reload. Readback shares the
   waveform pins, so keep downstream devices disabled during loading.
3. The final row pulses RUN for one edge. Open-drain programs use a
   [different pin handoff](i2c.md) before RUN. For other programs return uio_in to zero before
   the next rising edge and drive any SAMPLE inputs on ui_in. Keep clocking.
   STOP clears the outputs and retains the program. Reset or power loss
   requires a fresh load.

## What to expect on a logic analyzer

Each column shows settled values after a rising edge for pulse.asm with
the default divider of 1. Try `python test/assembler.py test/pulse.asm --divider 10`
to hold each column after RUN for ten clocks. The first CSV row sets the
divider and checks the idle bus value. There is no divider readback.

```text
edge       RUN  1  2  3  4  5  6  7  8  9
operation    - SET W3  .  . SET W2  . JMP SET
uo_out[2]    0  1  1  1  1  0  0  0  0  1
uo_out[1]    1  1  1  1  1  1  1  1  1  1
uo_out[0]    1  1  1  1  1  1  1  1  1  1
```

WAIT counts its own edge. Dots show countdown cycles. JMP takes one low
cycle, so the second WAIT is shorter. At the testbench's 20 ns period,
the high and low phases each last 80 ns. The frequency is clk / 8.

## Assembly syntax

One instruction per line. Use # for comments and case-sensitive labels
such as `loop:`. Addresses start at zero. Integers can be decimal, hex
(0x) or binary (0b). Each instruction occupies one of 16 bytes.

| Source | Byte | Effect |
|---|---|---|
| SET n | n | Set uo_out[7:2] to n (0..63) |
| WAIT n | 0x40 + n - 1 | Wait another 1..64 ticks |
| PULSE n | 0xD0 + n | Drive n (0..15) on outputs 6..3 and pulse output 2 low then high, one tick each |
| JMP target | 0x80 + address | Jump to a label or instruction address |
| SAMPLE n | 0xC8 + n | Capture synchronous ui_in[n] (0..7) |
| SHIFT n | 0xF0 + n | Shift ui_in[n] (0..7) into the receive byte |
| DRIVE n | 0xC4 + n | Pull SCL low with bit 0 and SDA low with bit 1. Zero releases both |
| BIT n | 0xC1 + n | Clock one bit (0 or 1) over four ticks |
| NIBBLE n | 0xA0 + n | Send four bits (0..15) most significant first over 16 ticks |
| READBIT | 0xC3 | Release SDA and capture one bit for readback and JHIGH over four ticks |
| XFER n | 0xF8 + n | Pulse like PULSE n (0..7) and shift in ui_in[0] on the rising phase |
| JHIGH target | 0xE0 + address | Jump if the saved sample is high |
| HALT | 0xC0 | Stop and clear pins |

Branches must target an instruction in the source. Short programs fall
through into HALT padding. Falling past word 15 triggers the RTL's invalid
fetch stop. See the [datasheet](info.md) for the complete bus mapping.
