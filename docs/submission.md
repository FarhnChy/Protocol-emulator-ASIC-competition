# Programmable Protocol Emulator

This summary covers [competition candidate 70342a1](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/tree/70342a1c159c7a9791ffdcdbcca99a566f3a48bf).

## Chip and distinctive approach

A 16-byte program turns six outputs and sampled inputs into a protocol engine. A host loads bytes, reads them back and starts execution. The sequencer times pin changes, branches on samples and captures replies without host intervention on each edge. Compact instructions handle repeated clock pulses and open-drain signaling. Reloading the same memory changes the protocol. A separate fixed UART transmitter provides a simple reference waveform.

## Protocols and how to try a new one

Simulation demonstrates programmed UART transmission and reception, SPI byte exchange in modes 0 and 3, and I²C address probes and single-byte writes. The host assembles and loads instructions. The chip generates edges and samples inputs. Edit [test/pulse.asm](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/pulse.asm) and run `python test/assembler.py test/pulse.asm --divider 500`. Apply the CSV commands using [docs/assembler.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/assembler.md) to load, verify and run a new waveform without changing RTL.

## Capabilities and evidence

In [test/test.py](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/test.py), test_spi_exchange changes MISO outside the intended sampling edge to expose off-by-one capture errors in modes 0 and 3 at several dividers. test_uart_stream checks consecutive frames, queue overflow, framing errors and a simultaneous pop and arrival. test_wait_and_halt checks one- and 64-tick waits and holds RUN through HALT to catch unwanted restarts. These simulations do not measure pad delays, oscillator drift or physical peripheral interoperability.

## Verification

I ran the same pin-level Cocotb suite on RTL and the gate-level netlist. All 24 tests passed at each stage. Python checks covered assembly, UART generation and a board model. The official flow passed GDS generation, setup and hold checks and precheck. For reproduction, see [test/README.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/README.md) and https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281368. No fabricated hardware was tested.

## AI use and independent checks

AI assisted with Verilog, Python tooling, tests and documentation. I checked timing against expected pin traces, exercised reset and invalid fetches, and tested every transmit byte encoding. Separately, Yosys passed 284 bounded SAT checks on selected sequences at 794992d. Only documentation changed between that revision and the candidate SHA. The checks cover specific scenarios and do not prove correctness for every possible program.

## Design documentation

[docs/architecture.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/architecture.md)

[docs/info.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/info.md)

[docs/assembler.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/assembler.md)

[docs/board.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/board.md)

## Hosted build

The standard Tiny Tapeout ttihp27a workflow passed GDS generation, hosted precheck and gate-level tests for the specified commit.

https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281337

The design uses 8×4 tiles on IHP CMOS5L. The clock constraint is 20 ns (50 MHz). The example clock is a design target. The project metadata leaves clock_hz at 0. Build configuration and workflow follow.

[src/config.json](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/src/config.json)

[.github/workflows/gds.yaml](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/.github/workflows/gds.yaml)

## License

Apache License 2.0 for design and documentation under the repository license.

[LICENSE](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/LICENSE)
