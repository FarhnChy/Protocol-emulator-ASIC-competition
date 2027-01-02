# SpiceFlow — Reprogrammable Protocol Emulator ASIC

This summary covers [competition candidate 70342a1](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/tree/70342a1c159c7a9791ffdcdbcca99a566f3a48bf).

## Chip and distinctive approach

A 16-byte program turns six outputs and sampled inputs into a protocol engine. A host loads bytes, reads them back and starts execution. The sequencer times pin changes, branches on samples and captures replies without host intervention on each edge. Compact instructions handle repeated clock pulses and open-drain signaling. Reloading the same memory changes the protocol. A separate fixed UART transmitter provides a simple reference waveform.

## Protocols and how to try a new one

Simulation demonstrates programmed UART transmission and reception, SPI byte exchange in modes 0 and 3, and I²C address probes and single-byte writes. The host assembles and loads instructions. The chip generates edges and samples inputs. Edit [test/pulse.asm](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/pulse.asm) and run `python test/assembler.py test/pulse.asm --divider 500`. Apply the CSV commands using [docs/assembler.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/assembler.md) to load, verify and run a new waveform without changing RTL.

## Capabilities and evidence

In [test/test.py](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/test.py), test_spi_exchange changes MISO outside the intended sampling edge to expose off-by-one capture errors in modes 0 and 3 at several dividers. test_uart_stream checks consecutive frames, queue overflow, framing errors and a simultaneous pop and arrival. test_wait_and_halt checks one- and 64-tick waits and holds RUN through HALT to catch unwanted restarts. These simulations do not measure pad delays, oscillator drift or physical peripheral interoperability.

## Verification

The [verification guide](../test/README.md) describes the current checkout.
The pinned candidate predates `verify.py`. To reproduce that revision, follow
[its test instructions](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/test/README.md).
The board loader was checked on a model. No physical board or silicon was tested.

One sequencer runs one program at a time. SPI covers modes 0 and 3 only.
I²C requires pull-ups, isolation during loading, one controller and no clock
stretching. Check both lines high before RUN and again before reading.
With SDA low and SCL high, UART status and head take priority over capture
and count. Abort readback on a stuck bus. See [bus handoff](i2c.md).

## AI use and independent checks

AI assisted with Verilog, Python tooling, tests and documentation. Independent
checks compare expected pin traces, exercise reset and invalid fetches and
test all 256 transmit encodings. The original bounded check record names
`794992d1c08fd028825fad79b68280ecc6a9b95e`. Only documentation changed
through the candidate and the feature tip below.

During the January 1 review, YoWASP Yosys 0.72 passed the 284 generated
SAT checks on the unchanged feature-tip RTL and test generator. Eight
additional seven-step checks used reset, writes of SHIFT 0 and HALT,
RUN (0x32), execution with input bit 0 high and a final read. Capture and
count returned one for 0x08/0x0A, 0x28/0x2A and 0x38/0x3A, but zero for
0x18/0x1A (empty UART queue). These checks cover selected sequences only.

## Design documentation

[docs/architecture.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/architecture.md)

[docs/info.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/info.md)

[docs/assembler.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/assembler.md)

[docs/board.md](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/docs/board.md)

## Hosted build

GitHub Actions job logs inspected January 1, 2027. Each row had 24 RTL
and 24 gate-level tests pass with zero failures or skips. Both builds passed
GDS generation and hosted ttihp27a precheck. Final setup and hold checkers
reported no violations. OpenROAD detailed placement reported a core area
of 1,208,172.67 µm² and 3.7% utilization on each build. This percentage
describes placement, not the fraction of tiles reserved.

| Revision | RTL | GDS, precheck and gate-level |
| --- | --- | --- |
| Candidate `70342a1c159c7a9791ffdcdbcca99a566f3a48bf` | [test](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281368) | [build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52705281337) |
| Documentation update `dbb0f7fa23dc4aa066d0cdca003e616994ba6b34` | [test](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52870438999) | [build](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/actions/runs/52870438998) |

These runs predate the local verification and CI cleanup.

The design uses 8×4 tiles on IHP CMOS5L. The clock constraint is 20 ns (50 MHz). The example clock is a design target. The project metadata leaves clock_hz at 0. Build configuration and workflow follow.

[src/config.json](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/src/config.json)

[.github/workflows/gds.yaml](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/.github/workflows/gds.yaml)

## License

Apache License 2.0 for design and documentation under the repository license.

[LICENSE](https://github.com/FarhnChy/Protocol-emulator-ASIC-competition/blob/70342a1c159c7a9791ffdcdbcca99a566f3a48bf/LICENSE)

## Before submitting

Use the [official form](https://docs.google.com/forms/d/e/1FAIpQLSedL7exSkltl9oOoXaoSXMcSUmv0WwTRk4mNAC9xCSn_HaEyQ/viewform)
by January 18, 2027 at 11:59 pm AoE. Use the candidate SHA with its own
passing build link. Supply team, contact, affiliation and shipping details.
Review the five technical responses (100 words each), license, shuttle
availability, publicity choices and [Tiny Tapeout terms](https://tinytapeout.com/terms/).
Save the confirmation. Video and a physical demo are optional.
