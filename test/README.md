# Verification and build results

The Python checks cover the assembler, protocol generators and a model of
the board interface. Cocotb drives the Verilog through its pins. It checks
reset and invalid fetches, divider timing, UART frames, SPI clock edges and
I²C acknowledgements. The streaming test sends consecutive frames, fills
the queue, pops as a frame arrives and checks framing and overflow flags.

Each push starts the [RTL simulation](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/test.yaml)
and the [official Tiny Tapeout build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/workflows/gds.yaml).
Choose the run for the commit being reviewed. Open **gds** to inspect the
layout artifacts, **precheck** for shuttle checks and **gl_test** for the
same pin-level tests against the gate-level netlist.

The earlier 6×4 design at `f1c8beb` passed [23 RTL tests](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51753425427)
and [GDS, precheck and gate-level simulation](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51753425385).
The 8×4 revision at `8cae091` passed [24 RTL tests](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763191551),
including the UART FIFO. Check its [physical build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763191576)
separately before submission.

## Run the simulation

From the repository root in Linux, WSL, or the project dev container, use
Python 3.11 (as in CI), GNU Make, and Icarus Verilog (`iverilog` and `vvp`).
If you already have an activated project environment, use it and skip creating
another virtual environment.

```sh
python3 -m venv /tmp/protocol-uart-venv
source /tmp/protocol-uart-venv/bin/activate
python -m pip install -r test/requirements.txt
cd test
make -B
python -m cocotb_tools.check_results results.xml
```

The results checker verifies the Cocotb report. Read its exit status as well
as the simulation log. You can optionally compile the design on its own with
`iverilog -Wall -s tt_um_farhnchy_protocol_emulator -tnull ../src/project.v ../src/uart_tx.v ../src/program_store.v ../src/sequencer.v ../src/rx_fifo.v`
from `test/`.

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

## Verification record

Checked GitHub Actions on 2026-12-29. Both revisions passed RTL simulation,
GDS generation, Tiny Tapeout precheck and gate-level simulation. Both
skipped the viewer. These job results do not establish a maximum clock rate.

| Revision | RTL | Physical design and gate-level simulation |
| --- | --- | --- |
| `feature/spi-mode0` at `794992d` (local checkout) | [Passed](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426888) | [Passed](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426880) |
| `feature/serial-protocols` at `9a16258` | [Passed](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51999647226) | [Passed](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51999647154) |

At `794992d`, the [RTL log](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426888/job/160023707525)
and [gate-level log](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426880/job/160045070533)
each report 24 passed, 0 failed and 0 skipped. The RTL XML checker passed.
Coverage includes storage and reload, execution, reset, UART timing and
streaming, SPI modes 0 and 3, and I2C probes and writes.

The [8×4 CMOS5L build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426880/job/160023707230)
used a 20 ns clock constraint (50 MHz) in `src/config.json`. The final
setup and hold checkers reported no violations. The separate
[Tiny Tapeout precheck](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/51763426880/job/160045070570)
passed. These are physical-design checks. Silicon performance is unmeasured.

Local Python checks passed nine assembler tests, all 256 UART encodings,
two invalid inputs and five board-loader tests.

### Bounded RTL verification

For the loader, run `python test/check_loader.py | yosys -Q -s -` from
the repo root. At `794992d`, YoWASP Yosys 0.72 completed all 284 checks
successfully on 2026-12-30 (exit code 0). These SAT checks cover selected
sequences on the RTL, independently of the Cocotb suite. They do not
cover arbitrary programs, physical timing or gate-level behavior.

## Earlier checks

- GitHub Actions on the original adder commit `a68b701` passed
  [RTL simulation](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/41255309178)
  and the GDS, precheck, and gate-level jobs in the
  [physical workflow](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/41255309267).
  The viewer and the separate docs workflow failed.
- The Windows machine had no WSL distribution or GNU Make. Installing
  `test/requirements.txt` succeeded with portable CPython 3.11 in a temporary
  virtual environment. The Cocotb Icarus runner was tried on both versions,
  but Windows Application Control blocked Icarus's `vvp.tgt` before either
  simulation ran. Both result checks exited 1 because there was no XML report.
  The waveform walkthrough above describes the expected trace.
- `python -m py_compile test/test.py`, the Icarus compile-only check, and
  `git diff --check` exited successfully. The Yosys structural check could
  not run in this Windows environment.
- UART commit `b8f222f` passed all three tests in
  [RTL](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/44675587440)
  and [gate-level simulation](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/44675587415).
  GDS and precheck passed. Viewer deployment failed. These results predate
  the loader and its two new tests.

## Gate-level simulation

After hardening, place the matching gate-level netlist in
`test/gate_level_netlist.v` and set up the PDK models as described in the
[baseline guide](../docs/baseline.md). Then run `make -B GATES=yes` and the
same results checker from `test/`.
