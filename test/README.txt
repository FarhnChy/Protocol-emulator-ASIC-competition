# Loader and UART RTL simulation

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
`iverilog -Wall -s tt_um_farhnchy_protocol -tnull ../src/project.v ../src/uart_tx.v ../src/program_store.v ../src/sequencer.v`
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

## Verification record

Local Icarus 13 and cocotb 2.0.1 passed all 18 RTL tests. They check
reset, memory protection, command conflicts, timing, conditional branches,
UART frames, SPI edges and received bytes, I2C drive enables and ACK/NACK.
The bus tests model digital inputs. They exclude analog rise times.
Yosys 0.72 generic synthesis and check -assert reported zero problems.
Use the gds workflow on this revision for routed timing, precheck and
gate-level results. An older layout cannot verify a new RTL revision.
