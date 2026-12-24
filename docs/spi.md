# Send one byte over SPI

This transmit-only mode-0 example repeats one byte, most significant bit
first. SCLK idles low. A receiver samples MOSI on each rising edge while
CS_n is low. There is no MISO capture or peripheral-specific command layer.

From the repository root, generate the assembly and then the host transactions.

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

## How eight bits fit in 12 bytes

1. SET 4 drives chip select high and clock low.
2. Eight PULSE instructions each set MOSI and assert chip select with
   SCLK low, then raise SCLK one tick later. Between bits, the falling
   edge starts the next bit's setup interval.
3. SET 0 lowers SCLK for a final tick with chip select still asserted.
4. SET 4 releases chip select. JMP repeats from the first SET.

At 50 MHz and divider 25, one tick lasts 500 ns. SCLK runs at 1 MHz
during the burst. A complete repeat takes 20 ticks or 10 microseconds.
Check the connected device's timing requirements before use.
