# Load a program from MicroPython

[board_loader.py](../test/board_loader.py) uses the Tiny Tapeout ETR
MicroPython interface. It has been tested against a board model. The
physical walkthrough requires a board containing this design or a compatible
emulator. The current project has no silicon measurements.

## Start with the square wave

1. On your computer, run this in the repository root. In Windows PowerShell
   use `python test/assembler.py test/pulse.asm --divider 500 | Set-Content pulse.csv -Encoding ascii`.

   ```sh
   python test/assembler.py test/pulse.asm --divider 500 > pulse.csv
   ```

2. Copy `pulse.csv` and `test/board_loader.py` to the board. Follow the
   [ETR setup guide](https://tinytapeout.com/guides/get-started-demoboard-etr/)
   to open the MicroPython console and select the project. Verify the
   selected design is `tt_um_farhnchy_protocol_emulator`. Leave input
   switches off and disconnect external drivers and peripherals.

3. In the board console, use the existing `tt` object.

   ```python
   from ttboard.mode import RPMode
   from board_loader import load, start, reset

   tt.mode = RPMode.ASIC_RP_CONTROL
   launch = load(tt, "pulse.csv")
   start(tt, launch)
   tt.clock_project_once()
   print(int(tt.uo_out.value))  # 7 after SET 1
   tt.clock_project_PWM(1_000_000)
   ```

4. Observe output 2. A 1 MHz clock divided by 500 gives 2,000 ticks per
   second. An eight-tick loop produces **250 Hz**. The README's 12.5 kHz
   example assumes a 50 MHz clock. When finished, call `reset(tt)` to
   stop the clock, assert reset and release the bidirectional pins.

## What the loader checks

`load` checks the CSV structure before touching the board. It resets the
project, sets the divider, writes 16 bytes and reads each one back.
Any output mismatch raises an error with the command and expected and
observed values. The loader leaves reset asserted after a failed transfer.
The divider itself has no readback register. Verify its effect on a waveform.

`start` sends the final launch command, clears the request and checks busy.
It leaves the clock stopped before the first instruction so you can single-step
or start a continuous clock. Use only the value returned by the successful
load of the current image. Reload after reset or a project change.

## When pins change ownership

- **I²C** — Keep the target isolated until `load` returns. The loader
  releases UIO 4 and 5 for a bus program. Connect the [pulled-up bus](i2c.md)
  before `start`, which checks that both lines are high. Isolate again
  before reloading. Use the actual board clock when choosing the divider.
- **UART RX and SPI MISO** — The RP drives the dedicated inputs in this
  walkthrough. Use host-generated test data or arrange a separate input
  handoff before connecting an external transmitter. The loader does not
  switch the dedicated inputs to high impedance. Follow the [SPI chip-select
  precautions](spi.md) even after a successful load.

Run `python test/check_board_loader.py` on a computer to exercise the
three launch modes, corrupted readback, malformed CSV, stuck bus and failed RUN.
