# Verification and build results

The Python checks cover the assembler, protocol generators and a model of
the board interface. Cocotb drives the Verilog through its pins. It checks
reset and invalid fetches, divider timing, UART frames, SPI clock edges and
I²C acknowledgements. The streaming test sends consecutive frames, fills
the queue, pops as a frame arrives and checks framing and overflow flags.

## Run the checks

From the repository root with Python 3.11, run `python verify.py --software`
for just the standard-library checks. Keep assertions enabled.

For the full suite use Linux or WSL with a Linux distribution. Install GNU Make,
Icarus Verilog (including vvp) and Python with venv support. On Debian 12 use
`sudo apt-get install make iverilog python3 python3-venv` after updating apt.

```sh
python3 -m venv /tmp/protocol-uart-venv
. /tmp/protocol-uart-venv/bin/activate
python -m pip install -r test/requirements.txt
python verify.py
```

The requirements pin direct packages only. Use the activated environment
so Python and cocotb-config agree. The runner checks software first,
removes stale XML, runs a clean Icarus build in `test/` and invokes
`python -m cocotb_tools.check_results results.xml` there. Missing tools,
failed commands and failed reports give a nonzero exit. See
[contributing](../CONTRIBUTING.md) for the separate CI lint command.

## Read the waveform

In `test_square_wave`, find RUN (uio_in = 2). Starting one edge later,
uo_out[2] should repeat 11110000 three times. Busy stays high until STOP.

In `test_program_store`, watch mode (uio_in bit 7), write (bit 6),
address (bits 5–1), ui_in and uo_out. After a write edge the output
should match the byte, even after write is deasserted and ui_in changes.
In `test_uart_owns_busy_cycles`, the first visible readback should be
0xA6 when the frame ends despite write attempts throughout the frame.
The harness TX and busy aliases only represent UART while it owns the pins.

From `test/`, open the generated file with `gtkwave tb.fst` or
`surfer tb.fst`. Add `clk`, `rst_n`, `ui_in`, `uio_in[0]`,
`uo_out[0]` (TX), and `uo_out[1]` (busy). If shown, the harness aliases
`start_request`, `uart_tx_pin`, and `busy` identify the same pins.

In the first `0x55` frame, TX goes from high idle to a low start bit as busy
rises. Each bit spans four simulated clock periods (80 ns). Then TX sends
`1 0 1 0 1 0 1 0`, from bit 0 through bit 7, followed by a high stop bit.
Busy stays high for the entire 40-clock frame (800 ns) and falls at the end of
the stop bit. TX stays high into idle. The input byte changes during the frame
while the transmitted bits follow the byte captured at acceptance.

### Why holding RUN starts the program only once

In `test_wait_and_halt`, follow the first iteration with the divider at its
reset value of one clock per tick. The program is `SET 63`, `WAIT 1`, `HALT`.
`launch()` uses `host_cycle()` to write and check each byte. Then
`execute_cycle()` drives RUN (`uio_in = 0x02`) on a falling edge and samples
the outputs after the next rising edge. Keep RUN high for the whole trace.

| Rising edge | Action | Expected `uo_out` after the edge |
| --- | --- | --- |
| 1 | Accept RUN | `0x03` (busy, TX idle high) |
| 2 | SET 63 raises all six pins | `0xFF` |
| 3 | WAIT 1 holds those pins for one more tick | `0xFF` |
| 4 | HALT clears the pins and busy | `0x01` |
| 5–6 | Remain idle despite RUN still being high | `0x01` |

In `src/project.v`, the register `previous_run` remembers whether the
previous rising edge saw a run command. The nonblocking assignment
`previous_run <= rst_n && run_command` lets the sequencer see the old
value on edge 1. It accepts the launch, then `previous_run` becomes 1.
After HALT, that 1 still blocks a second launch. Drive a non-RUN command
for a rising edge before requesting another run. See `test_divider_control`
for a STOP followed by a fresh RUN without rewriting the program.

## Evidence and additional checks

[Submission evidence](../docs/submission.md) lists the exact commits and
hosted jobs. Pushes affecting src, info.yaml, test inputs or the GDS workflow
trigger physical checks. Use manual dispatch for a specific branch if needed.

For bounded checks, run from the root in Bash with Yosys on PATH.

```bash
set -o pipefail
python test/check_loader.py | yosys -Q -s -
```

These checks exercise selected sequences, not all programs.

## Gate-level simulation

After hardening, place the matching gate-level netlist in
`test/gate_level_netlist.v` and set up the PDK models under `$PDK_ROOT/ihp-sg13cmos5l/libs.ref`
(see [Makefile](Makefile)). Then run `make -B GATES=yes` and the
same results checker from `test/`.
