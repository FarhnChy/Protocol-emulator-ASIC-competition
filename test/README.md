# UART RTL simulation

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
`iverilog -Wall -s tt_um_example -tnull ../src/project.v ../src/uart_tx.v`
from `test/`.

## Read the waveform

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

## Verification record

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
- UART GDS, precheck, gate-level simulation, and physical timing are pending.

## Gate-level simulation

After hardening, place the matching gate-level netlist in
`test/gate_level_netlist.v` and set up the PDK models as described in the
[baseline guide](../docs/baseline.md). Then run `make -B GATES=yes` and the
same results checker from `test/`.
