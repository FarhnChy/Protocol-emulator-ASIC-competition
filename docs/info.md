<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

### Program storage

The host can load 16 bytes. Supply a
synchronous clock and hold all inputs stable around each rising edge.
After selection or power loss, clock once with `rst_n=0`, then release reset
and reload. Reset clears the 16 valid flags. The 128 data bits need no reset
because unwritten words read as zero. Reset takes priority over all writes.

1. With `uio_in=0`, wait for busy to go low. Stop any loop first.
2. Set `uio_in[7]=1` for programming. Bits 5 through 1 select address 0–15.
   Addresses 16–31 read zero and ignore writes.
3. Place a byte on `ui_in` and assert `uio_in[6]` for one rising edge.
   Holding write high writes on every eligible edge.
4. Clear bit 6. The selected byte appears combinationally on `uo_out`.
   Sample after settling. For example, to store 0xA6 at address 3, drive
   `ui_in=0xA6` and `uio_in=0xC6`, clock once, then read with `uio_in=0x86`.
5. Return `uio_in` to zero. No instructions run automatically.

Programming masks UART start. An active frame owns the pins through the
stop interval. A write on the edge clearing busy is ignored, even though
readback becomes visible after that edge. Readback shares TX and busy pins,
so isolate any external UART receiver during programming. All bidirectional
drivers remain off during loading. After a reset edge the dedicated outputs show 0x01
while reset is held.

### Pin sequencer

While idle, pulse `uio_in=0x02` for one clock, then return to zero. Busy
(`uo_out[1]`) rises at launch. The next rising edge executes word 0.
Holding RUN cannot restart a halted program. Pulse `uio_in=0x04` to stop,
even during a wait. Stop preserves memory. Reset also invalidates memory.
While running, UART TX stays high, and UART starts and host writes are
ignored. Release requests before returning to idle. Readback can drive
all six pattern pins during programming, so isolate sensitive loads.

### Alternate launch commands

- `0x0E` selects continuous UART RX. Use the eight SHIFT 0 instructions
  followed by SAMPLE 0 from the [UART example](programmed-uart.md).
  Timing matches 0x06. SAMPLE 0 validates the stop bit and rearms the
  receiver instead of advancing to HALT. During streaming or idle, 0x18
  reads FIFO status (bit 7 overflow, bit 6 framing error, low nibble count),
  0x1A peeks the oldest byte and 0x1C pops once per assertion. STOP keeps
  queued data. Reset or a new launch clears all entries and flags.

- `0x06` arms [UART reception](programmed-uart.md). Hold input 0 high
  for at least four clocks after launch before sending a start bit.
  The engine waits for high then low on synchronized input 0 and checks
  again after half a bit (rounded up). If still low, word zero executes
  one bit later. Use D of at least four. SHIFT inserts at bit 7 and shifts
  right in this mode. SAMPLE and SHIFT on input 0 use the synchronizer.
- `0x32` enables [open-drain operation](i2c.md). UIO 4 and 5 are SCL
  and SDA. Isolate the target during programming, then release both host
  pins to external pull-ups before RUN. Leave the host drivers off.
  Only these two chip drivers can turn on and only to drive low. STOP,
  reset or halt releases both lines. STOP ignores bits 5 and 4.
  Check both lines are high before I2C readback. Use 0x34 for STOP
  and 0x38, 0x3A or 0x3C for reads with the bus released. If SDA is low
  and SCL high, 0x18 and 0x1A select UART status and head, and 0x1C
  requests a FIFO pop. Abort readback if either line stays low.
  Regular RUN and UART reception keep all drivers off.

### Programmable tick period

While both engines are idle, drive `uio_in=01hhhhh0` (binary) for one
rising edge. The five h bits followed by the eight bits of `ui_in` encode
D minus one. D ranges from 1 to 8192 clocks per tick. For example,
`uio_in=0x42` and `ui_in=0xB1` select 434 clocks. Writes during execution
or fixed UART transmission are ignored. STOP and HALT preserve D. Reset
restores D=1. Neither loading nor the fixed UART uses this divider.

Word zero executes one clock after RUN. Subsequent ticks occur every D
rising edges, including WAIT countdowns, SAMPLE, branches and HALT.
STOP and reset still act on the next rising edge. The examples below
assume D=1. Multiply their sequencer durations by D for other settings.

### Instruction encoding

Bits 7–6 select an operation. Bits 5–0 hold its operand.

| Bits | Operation | Effect |
| --- | --- | --- |
| 00 | SET | Copy operand to `uo_out[7:2]` in one clock. Hold until changed or stopped. |
| 01 | WAIT | Keep the pins unchanged for operand + 1 ticks (1–64). |
| 10 | JMP or NIBBLE | Jump to address 0–15 or send four bits in open-drain mode. |
| 11 | Extended | Decode the full byte as described below. |

Extended instructions take one tick except PULSE and XFER (two ticks)
and BIT and READBIT (four ticks).

- With open-drain launch only, `0xA0–0xAF` NIBBLE clocks out bits 3 to 0
  over 16 ticks. Other launch modes still treat these as invalid jumps.
- `0xC1` and `0xC2` send BIT 0 and BIT 1. Lower SCL, set SDA, release
  SCL and hold for one more tick. `0xC3` READBIT releases SDA for the target
  and shifts the observed SDA level into bit 0 on the fourth tick. It
  also updates the branch condition and last-sample readback.
- `0xC4–0xC7` DRIVE uses the low two bits as pull-down enables for
  SCL (bit 0) and SDA (bit 1). Zero releases both.

- `0xD0` through `0xDF` (previously HALT aliases) put the low nibble
  on `uo_out[6:3]`. Output 7
  goes low. Output 2 goes low for one tick, then high for one tick.
  It returns low when the next instruction executes unless that
  instruction explicitly drives it high. STOP and reset abort either phase.

- `0xC8–0xCF` SAMPLE stores one bit from `ui_in[0]` through `ui_in[7]`
  respectively, on the execution edge. Supply synchronous inputs.
- `0xE0–0xEF` jumps to the low four bits of the instruction if the stored
  bit is high. Otherwise execution continues at the next address. The bit
  persists until the next SAMPLE, READBIT, STOP, reset or halt.
- `0xF0–0xF7` SHIFT appends the selected synchronous input (0–7) to the
  receive byte. The oldest bit shifts out of bit 7. SHIFT leaves JHIGH unchanged.
- `0xF8–0xFF` XFER acts like PULSE with an operand of 0–7 and appends
  `ui_in[0]` on the internal clock edge that raises output 2. The input must
  already be stable before that edge. Aborting before it captures no bit.
- `0xC0` HALT clears the pattern pins and busy. Older programs using the newly assigned
  bytes as HALT need updating.

Invalid jumps, fetching an unwritten word and falling through address 15
stop safely. A fifth counter bit distinguishes address 16 from zero.

### Reading captured data

Reset and each accepted RUN clear the byte and count. STOP and HALT
preserve them. With both engines idle, select `uio_in=0x0A` for the count
(saturates at eight) or `0x08` for the last eight bits. The newest bit is
in bit 0 except for UART-mode SHIFT, where it is in bit 7. Command `0x0C`
reads the last SAMPLE or READBIT result, preserved across STOP and HALT and cleared
on reset or the next RUN.
Read the full settled output bus, then return the command to zero.
These reads replace all output signals, including busy. A zero byte with
count eight is valid. Only continuous UART RX queues frames.

### Square wave example

For a square wave, write these five bytes in order, one rising edge per row.

| Address | uio_in | ui_in | Action |
| --- | --- | --- | --- |
| 0 | 0xC0 | 0x01 | SET pin 0 high |
| 1 | 0xC2 | 0x42 | WAIT 3 |
| 2 | 0xC4 | 0x00 | SET all low |
| 3 | 0xC6 | 0x41 | WAIT 2 |
| 4 | 0xC8 | 0x80 | JMP 0 |

Launch and observe `uo_out[2]`. High lasts 1 + 3 clocks. Low lasts
1 + 2 + 1 clocks because JMP also takes a clock. Frequency is clock / 8.

### Traffic light example

Load `01 C8 E4 81 02 40 04 41 80` in hex starting at address zero and
pulse RUN. Set input 0 low after loading. Outputs 2, 3 and 4 represent
green, yellow and red. Green stays on while the program polls input 0
every three clocks. Raise input 0 until yellow appears, then release it.
Yellow lasts two clocks and red lasts four, including the jump back.
A held request repeats the sequence. Requests between samples can be missed.

This is a simulation example. A physical button would need synchronization
and debouncing. The [program](../test/traffic_light.py) uses clock ticks,
not seconds.

### UART mode (program bit low)

The transmitter sends one low start bit, eight data bits (LSB first), and
one high stop bit, with no parity. TX stays high between frames.

| Signal | Function |
| --- | --- |
| `ui_in[7:0]` | Byte to send |
| `uio_in[0]` | Start request |
| `uo_out[0]` | UART TX |
| `uo_out[1]` | Busy |
| `uo_out[7:2]`, `uio_out[7:0]` | Driven low |
| `uio_oe[7:0]` | Driven low, so all bidirectional pins are inputs |

Drive start and data synchronously to `clk`. A rising edge with start high
while idle captures the byte and starts the frame. The transmitter ignores
requests while busy and clears busy at the end of the stop interval. A
request held high is accepted on the next rising edge after busy clears.
A rising edge with `rst_n` low aborts the frame, drives TX high, and clears busy.

`CYCLES_PER_BIT` is an integer elaboration parameter of at least 1. Baud is
clock frequency in Hz divided by this parameter. The wrapper uses 4 for a
short simulation. Choosing a physical clock and baud divider requires a
separate timing check. Asynchronous host signals will need synchronization
and a handshake that keeps the entire byte stable during capture.

## How to test

The Cocotb suite checks the byte and the TX and busy levels every cycle of
each frame. It also exercises requests during busy, repeated transfers, and
reset recovery. See the [test guide](../test/README.md) for commands and results.

For the loader, compare readback against the bytes written, including after
invalid accesses, interrupted writes, and reset.

## External hardware

None for simulation. A hardware demonstration needs a compatible Tiny Tapeout
demo board and a way to drive and observe the digital pins.
