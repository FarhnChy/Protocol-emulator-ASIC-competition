<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

### Program storage

The host can load 16 bytes. The chip cannot execute them yet. Supply a
synchronous clock and hold all inputs stable around each rising edge.
After selection or power loss, clock once with `rst_n=0`, then release reset
and reload. Reset clears the 16 valid flags. The 128 data bits need no reset
because unwritten words read as zero. Reset takes priority over all writes.

1. With `uio_in=0`, wait for UART busy to go low. Keep start low.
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
drivers remain off. After a reset edge the dedicated outputs show 0x01
while reset is held.

### Proposed execution format (future work)

Bits 7–6 select SET (00), WAIT (01), JMP (10) or HALT (11). SET drives
the six operand bits for one clock. WAIT holds the outputs for operand + 1
clocks. JMP takes one clock and loads the four-bit program counter with
address 0–15. HALT stops and returns pins to idle. Plan to stop safely on
invalid targets, unwritten instructions and fall-through past address 15.
Execution will require an explicit run command.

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
