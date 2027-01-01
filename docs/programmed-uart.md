# UART with the pin sequencer

## Receive one byte

Run `python test/assembler.py test/uart_rx.asm --divider 434 --rx` for
approximately 115200 baud at a 50 MHz chip clock. Follow the [loading
guide](assembler.md). Hand input 0 over from the host to the UART source
after loading. Avoid two drivers on the same input. Keep the source idle
high while arming, then send one 8N1 frame.

The final command 0x06 arms the receiver. Return the command pins to zero.
Busy stays high while waiting. Two registers synchronize input 0. After
observing idle high and then low, the engine checks that the start bit
is still low half a bit later. A short glitch sends it back to waiting.
The first SHIFT executes one bit later, near the middle of data bit zero.
Eight SHIFT instructions receive the byte least significant bit first.
SAMPLE records the stop bit and HALT ends the program.

After busy clears, check count 0x0A equals eight and stop sample 0x0C
equals one before using data 0x08. A zero stop sample indicates a framing
error. Re-arm with 0x06 for another byte. Use host STOP if the line never
starts a frame. This receiver samples once per bit and needs idle time for
readback and rearming between frames.

## Receive consecutive bytes

```sh
python test/assembler.py test/uart_rx.asm --divider 434 --stream
```

The same program now launches with 0x0E. At SAMPLE 0 the engine checks
the stop bit and immediately waits for the next start. Good frames enter
an eight-byte first-in, first-out queue. A low stop bit drops that frame.
The receiver stays busy until STOP. Command reads temporarily replace the
normal outputs, including busy.

| Command | Host action |
| --- | --- |
| 0x18 | Read the number of bytes from bits 3–0. Bit 7 means overflow and bit 6 means framing error. |
| 0x1A | Read the oldest byte without removing it. Check the count first since zero is valid data. |
| 0x1C | Remove one byte on the first rising clock edge. Release the command before removing another. |
| 0x04 | Stop reception and keep the queue available for reading. |

Read status, peek when the count is positive, then pulse pop and repeat.
For example, after receiving A and B, status is 2. Peek gives 0x41.
After a pop, peek gives 0x42. If full, the queue drops the newest byte
unless the host removes one on the same edge. Reset or a new RUN clears
the queue and both error flags. At 115200 baud, eight 8N1 frames take
about 694 microseconds. A slow host can still lose data.

## Send a repeating letter

Run `python test/uart_program.py 0x41` from the repository root to print
the pin values for ASCII A. This prints instructions for a host to drive.
It does not connect to a board. No new chip build is needed to change the letter.

1. Isolate the receiver during programming. Reset on a rising edge, then
   release reset. Apply each printed row for one rising edge, including RUN.
2. Hold both input buses at zero. Observe **uo_out[2]**. The fixed UART
   on uo_out[0] stays high. Enable the receiver during a high idle interval.
3. The default is one clock per bit. For a 50 MHz clock use
   `python test/uart_program.py 0x41 --divider 434` for about 115207 baud
   or `--divider 5208` for about 9601 baud. The first row sets the
   sequencer period. Configure the
   receiver for 8 data bits, no parity and one stop bit. Use a compatible
   logic-level receiver and common ground.
4. To reload, isolate the receiver, pulse uio_in = 0x04 for one clock,
   then repeat with another byte. STOP drives the pattern pins low.

Expected pattern for A, starting one clock after RUN

```
idle | start | data, low bit first | stop | jump
  1  |   0   | 1 0 0 0 0 0 1 0     |   1  |   1
```

Eleven SET instructions drive the pin. The twelfth instruction jumps back
to the beginning and holds the previous high level. The same byte repeats
every 12 ticks until STOP. Each tick lasts the requested number of clocks.
This example has no message buffer.

Run `python test/check_uart_program.py` for all 256 byte encodings.
The programmed UART Cocotb test
decodes two frames each for five bytes and checks that the fixed TX is idle.
