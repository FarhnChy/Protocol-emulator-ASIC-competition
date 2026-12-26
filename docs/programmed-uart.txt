# Send a repeating letter with the pin sequencer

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
