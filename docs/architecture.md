# How a program becomes a waveform

The chip stores a sequence of pin changes, delays and decisions. Changing
those bytes changes the waveform. The host can replace the program after
fabrication as long as the new behavior fits the instruction set and memory.

```text
Python assembler → host → 16 × 8 instruction store → sequencer → six pins
                          ↑ address                  ↑   ↑
                          └──── program counter ─────┘   │
System clock → countdown inside sequencer → tick enable ─┘

Inputs → SAMPLE → saved bit → JHIGH decision
       → SHIFT or XFER → receive byte and count → idle host readback

Host → separate fixed UART transmitter → TX
```

The top-level [wrapper](../src/project.v) arbitrates access. The host
addresses memory during loading. The program counter addresses it during
execution. The dedicated UART and the sequencer take turns. During reads
the host sees data on the same outputs normally used for TX, busy and pins.

## Trace one exchange

Generate the program with `python test/spi_program.py 0xA6 --capture`.
Mode 0 sends 10100110. Suppose the other device returns 01010011.
RUN sets busy. The following clock executes word zero. With divider one,
each row below describes the state after a rising system clock edge.

| Tick | Action | CS_n | SCLK | MOSI | Received |
| --- | --- | --- | --- | --- | --- |
| 1 | SET 4 | 1 | 0 | 0 | empty |
| 2 | XFER 1 drives the first bit | 0 | 0 | 1 | empty |
| 3 | Sample 0 | 0 | 1 | 1 | 0 |
| 4 | XFER 0 drives the next bit | 0 | 0 | 0 | 0 |
| 5 | Sample 1 | 0 | 1 | 0 | 01 |
| 6–17 | Six more transfers | 0 | alternating | remaining bits | 01010011 |
| 18 | SET 0 | 0 | 0 | 0 | 0x53 |
| 19 | SET 4 | 1 | 0 | 0 | 0x53 |
| 20 | HALT clears pins and busy | 0 | 0 | 0 | 0x53 |

The last row explains why a physical peripheral needs [chip-select
gating](spi.md). After HALT, the host reads count eight with command
0x0A and data 0x53 with 0x08. Read both before the next RUN.

## Design decisions

**Why spend an opcode on XFER?** Eight bits need 16 clock phases.
Encoding each phase as SET would fill all 16 words before chip select or
sampling. XFER combines two phases and one sample in one byte. Mode 0
uses 12 words. Mode 3 uses 13. The price is a fixed sample input and edge.

**Why does the counter have five bits for 16 words?** A four-bit address
would wrap from 15 to zero. The extra bit lets the engine detect an
unintended fall-through. A valid flag per word also prevents execution
of unwritten memory. Reset clears the flags without resetting 128 data bits.

**What sets the speed?** The clock always clocks the registers. A countdown
enables a sequencer step every D clocks. At 50 MHz and D = 25, a tick
takes 500 ns. A two-tick pulse gives 1 MHz SCLK. STOP bypasses the
countdown. The 50 MHz figure is a design target.

**What proves the receiver works?** In [test_spi_exchange](../test/test.py),
the testbench supplies the opposite bit outside the sampling edge and
checks the outgoing pins every cycle. A shifted sampling point changes
the result. The capture lifetime test checks saturation, partial capture,
STOP and reset. This leaves real board delays and asynchronous inputs
to validate separately.

**How does continuous reception work?** In [UART stream mode](programmed-uart.md),
the program assembles one byte at a time in the shift register. A valid
stop bit transfers that byte to an [eight-entry FIFO](../src/rx_fifo.v).
The host reads older bytes while the sequencer receives the next frame.
Other modes still expose a single capture register after execution.
The [I²C probe](i2c.md) uses two open-drain outputs and captures an ACK.
It cannot wait for a target that holds the clock low.
