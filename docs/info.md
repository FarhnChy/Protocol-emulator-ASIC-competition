<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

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

The next programmable step is a tiny instruction sequencer that executes
loaded output and delay instructions to recreate the same UART waveform.

## External hardware

None for simulation. A hardware demonstration needs a compatible Tiny Tapeout
demo board and a way to drive and observe the digital pins.
