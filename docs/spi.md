# Send one byte over SPI

By default the program repeats one transmitted byte, most significant bit
first. In both modes a receiver samples MOSI on each rising edge while
CS_n is low. Add `--capture` to exchange a single byte and halt.

From the repository root, generate the assembly and then the host transactions.
Mode 0 is the default. Add `--mode 3` to the first command for mode 3.

```sh
python test/spi_program.py 0xA6 > frame.asm
python test/assembler.py frame.asm --divider 25
```

In Windows PowerShell 5.1 use
`python test/spi_program.py 0xA6 | Set-Content frame.asm -Encoding ascii`
for the first command. Follow the [loading guide](assembler.md) for the CSV.

| Output | Signal | What to check |
| --- | --- | --- |
| 2 | SCLK | Eight rising edges per selected frame |
| 3 | MOSI | 1 0 1 0 0 1 1 0 for 0xA6 |
| 4 | CS_n | Low for the transfer, high between frames |

**Keep the peripheral isolated during loading, reset, launch and STOP.**
Readback drives all outputs and cleared pins assert active-low CS_n.
For a board demo, qualify chip select externally so it stays high until
the idle SET has executed, and disable it before stopping or reloading.
Use a logic analyzer or simulation first.

## Exchange a byte

Run `python test/spi_program.py 0xA6 --capture` for mode 0 or add
`--mode 3`. Assemble and load as above. Switch input 0 from host data
to MISO before execution. The host and peripheral must never drive that
line together. Each XFER sets MOSI, then samples MISO on the internal
edge that raises SCLK. Allow for the peripheral's response time and
board delay before that edge. These timings have only been simulated.

After the eighth bit the program releases CS_n for one tick and halts.
HALT clears all pins, so external gating must keep CS_n inactive from
HALT through readback. With the command bus at zero, wait for busy to
clear. Select 0x0A and check for eight samples, then select 0x08 to
read the byte. Return to zero before another RUN. In the mode 0 test,
MISO supplies 01010011 while MOSI sends 10100110. Readback gives 0x53.

## Mode 0 uses 12 bytes

1. SET 4 drives chip select high and clock low.
2. Eight PULSE instructions each set MOSI and assert chip select with
   SCLK low, then raise SCLK one tick later. Between bits, the falling
   edge starts the next bit's setup interval.
3. SET 0 lowers SCLK for a final tick with chip select still asserted.
4. SET 4 releases chip select. JMP repeats from the first SET.

At 50 MHz and divider 25, one tick lasts 500 ns. SCLK runs at 1 MHz
during the burst. A complete repeat takes 20 ticks or 10 microseconds.
Check the connected device's timing requirements before use.

## Mode 3 uses 13 bytes

Run `python test/spi_program.py 0xA6 --mode 3` and compare the first two
instructions with mode 0. SET 5 drives CS_n and SCLK high. SET 1 selects
the device while keeping SCLK high. The first PULSE now starts with a
falling edge, so the receiver samples on the second edge of each bit.
The same eight PULSE instructions work in both modes.

After the eighth rising edge, SET 1 or SET 3 holds SCLK high and preserves
the final data bit for one extra tick. SET 5 releases CS_n and JMP repeats
the frame. At 50 MHz with divider 25, the burst still runs at 1 MHz and
the 21-tick repeat takes 10.5 microseconds.
