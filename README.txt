PROGRAMMABLE PROTOCOL EMULATOR
Farhan Chowdhury | Verilog and Python | Tiny Tapeout IHP CMOS5L

The chip runs a 16-byte program that decides when to change pins and
when to read them. Reloading those bytes changes the protocol. One
program runs at a time. The target is 6 x 4 tiles at 50 MHz.

See docs/walkthrough.txt for a plain-language explanation.

START HERE

Run this with Python 3.11 or newer from the repository root.

    python test/assembler.py test/pulse.asm --divider 500

Open test/pulse.asm alongside the output. The first CSV row sets the
speed. The next 16 write the program, then 16 check it. The last starts
execution. The CSV is a list of pin values for a host to apply.

SET 1 turns output 2 on. WAIT 3 keeps it on for three more ticks.
SET 0 turns it off. WAIT 2 and the jump keep it off for three more ticks.
At 50 MHz, 500 clocks take 10 microseconds. Eight ticks make one
80-microsecond pulse cycle, or 12.5 kHz. Double the divider to halve
the frequency without changing a single program byte.

PROTOCOL EXAMPLES

    python test/uart_program.py 0x41 --divider 434
    python test/assembler.py test/receive.asm --divider 54 --byte 1
    python test/assembler.py test/spi0.asm --divider 5 --byte 0x96
    python test/assembler.py test/probe.asm --divider 84 --byte 0xA0

UART sends a repeating A on output 2 at about 115200 baud. The separate
receive program listens on input 0 and captures one 8N1 byte. Keep RX
high before the start bit. It checks the start near its center, samples
every eight ticks and reports a high stop bit as status 1. A low stop
bit means a framing error. Rearm with RUN for another byte.

SPI exchanges one byte MSB first. Use spi0 through spi3 for modes 0-3.
Connect output 2 to MOSI, 3 to SCLK, 4 to active-low select and input 0
to MISO. Clock rate is 50 MHz / (4 x divider), or 2.5 MHz here. The
program parks select high. Isolate the target during reset, RUN and host
access because those operations can assert select. Enable it after the
first SET. Use a stepped clock for setup.

I2C probes seven-bit address 0x50 with the write bit clear (0xA0).
Read status 0 for ACK or 1 for NACK. Six ticks per data bit give about
99.2 kHz at divider 84 or 396.8 kHz at 21. These are calculated rates.
Use the wiring and isolation instructions in docs/info.txt. This probe
does not send a payload or support clock stretching.

After busy falls, command 0x06 reads the received byte and 0x08 reads
status. See docs/assembler.txt for loading and test/README.txt for tests.
The UART TX generator has its own two-column format in docs/programmed-uart.txt.

VERIFICATION

    python test/check_assembler.py
    python test/check_uart_program.py

18 RTL simulations passed locally. Generic synthesis passed. Check the
GitHub gds workflow for layout, precheck and gate-level results before
submission. 50 MHz is a design target. No silicon or board measurements
have been made. AI assisted with RTL, tests, Python tools and documentation.
