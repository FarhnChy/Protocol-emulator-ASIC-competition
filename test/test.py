# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

import cocotb
from assembler import transactions
from spi_program import spi_source
from i2c_program import probe_source
from uart_program import uart_program
from traffic_light import PROGRAM
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge


CYCLES_PER_BIT = 4  # Expected divider in the Tiny Tapeout wrapper.


async def step(dut, *, data=0, start=0, reset=0):
    """Drive on the falling edge and sample after rising-edge updates settle."""
    await FallingEdge(dut.clk)
    dut.ui_in.value = data
    dut.uio_in.value = start
    dut.rst_n.value = 1 - reset
    await RisingEdge(dut.clk)
    await ReadOnly()
    outputs = int(dut.uo_out.value)
    assert outputs >> 2 == 0
    assert int(dut.uio_out.value) == 0
    assert int(dut.uio_oe.value) == 0
    return outputs & 1, (outputs >> 1) & 1


async def initialize(dut):
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    assert await step(dut, reset=1) == (1, 0)
    assert await step(dut) == (1, 0)


async def check_frame(dut, byte, *, inject_busy_request=False, hold_start=False):
    expected = [0] + [(byte >> bit) & 1 for bit in range(8)] + [1]
    sampled_bits = []
    for bit, expected_tx in enumerate(expected):
        for cycle in range(CYCLES_PER_BIT):
            first_cycle = bit == 0 and cycle == 0
            busy_request = inject_busy_request and bit == 3 and cycle == 1
            tx, busy = await step(
                dut,
                data=byte if first_cycle else byte ^ 0xFF,
                start=int(first_cycle or busy_request or hold_start),
            )
            assert (tx, busy) == (expected_tx, 1), (
                f"byte {byte:#04x}, frame bit {bit}, cycle {cycle}"
            )
            if cycle == CYCLES_PER_BIT // 2:
                sampled_bits.append(tx)

    decoded = sum(value << bit for bit, value in enumerate(sampled_bits[1:9]))
    assert decoded == byte
    # Even with start high, the stop-ending edge only returns to idle.
    assert await step(dut, start=int(hold_start)) == (1, 0)


@cocotb.test()
async def test_uart_frames(dut):
    await initialize(dut)
    await check_frame(dut, 0x55, inject_busy_request=True)
    # A busy-time request must not be queued.
    for _ in range(CYCLES_PER_BIT + 1):
        assert await step(dut) == (1, 0)

    for byte in (0x00, 0xFF, 0x96):
        await check_frame(dut, byte)


@cocotb.test()
async def test_held_start_repeats(dut):
    await initialize(dut)
    await check_frame(dut, 0x55, hold_start=True)
    # Keep start high across the idle boundary and supply a new byte.
    await check_frame(dut, 0x96)
    assert await step(dut) == (1, 0)


@cocotb.test()
async def test_reset_aborts_frame(dut):
    await initialize(dut)
    assert await step(dut, data=0x00, start=1) == (0, 1)
    for _ in range(CYCLES_PER_BIT):
        assert await step(dut) == (0, 1)
    assert await step(dut, reset=1, start=1) == (1, 0)
    assert await step(dut) == (1, 0)
    await check_frame(dut, 0x96)


async def host_cycle(dut, address, *, write=None, start=False, reset=False, mode=True):
    """Drive one synchronous request. None selects a read, including after writing zero."""
    await FallingEdge(dut.clk)
    dut.ui_in.value = 0 if write is None else write
    dut.uio_in.value = (
        (int(mode) << 7) | (int(write is not None) << 6) | (address << 1) | int(start)
    )
    dut.rst_n.value = int(not reset)
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.uio_oe.value) == 0
    assert int(dut.uio_out.value) == 0
    return int(dut.uo_out.value)


@cocotb.test()
async def test_program_store(dut):
    await initialize(dut)
    expected = [0xA0 + address for address in range(16)]
    for address, byte in enumerate(expected):
        assert await host_cycle(dut, address) == 0
        assert await host_cycle(dut, address, write=byte, start=True) == byte

    # The upper half must never alias the lower half.
    for address in range(16, 32):
        assert await host_cycle(dut, address, write=0xFF) == 0
        assert await host_cycle(dut, address) == 0
    assert await host_cycle(dut, 0, write=0xFF, mode=False) == 1
    for address, byte in enumerate(expected):
        assert await host_cycle(dut, address) == byte

    # A single word can be replaced without disturbing its neighbors.
    for byte in range(256):
        await host_cycle(dut, 7, write=byte)
        assert await host_cycle(dut, 7) == byte
    expected[7] = 0xFF
    for address, byte in enumerate(expected):
        assert await host_cycle(dut, address) == byte
    for _ in range(40):
        assert await step(dut) == (1, 0)

    # Reset beats simultaneous write and start. Old contents remain hidden.
    assert await host_cycle(dut, 15, write=0x55, reset=True, start=True) == 1
    for address in range(16):
        assert await host_cycle(dut, address) == 0
    assert await host_cycle(dut, 15, write=0x96) == 0x96
    assert await host_cycle(dut, 15) == 0x96
    await check_frame(dut, 0x55)


@cocotb.test()
async def test_uart_owns_busy_cycles(dut):
    await initialize(dut)
    assert await host_cycle(dut, 3, write=0xA6) == 0xA6
    assert await step(dut, data=0x55, start=1) == (0, 1)
    # 0x55 with start and stop alternates each bit interval.
    for cycle in range(1, 10 * CYCLES_PER_BIT):
        tx = (cycle // CYCLES_PER_BIT) & 1
        assert await host_cycle(dut, 3, write=0xFF, start=True) == (2 | tx)
    # Busy was high going into this edge, so the write is still ignored.
    assert await host_cycle(dut, 3, write=0xFF) == 0xA6
    assert await host_cycle(dut, 3) == 0xA6
    assert await step(dut) == (1, 0)


async def execute_cycle(dut, command=0, reset=False, data=0, oe=0):
    """Sample the entire output bus after one clock."""
    await FallingEdge(dut.clk)
    dut.uio_in.value = command
    dut.ui_in.value = data
    dut.rst_n.value = int(not reset)
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.uio_oe.value) == oe
    assert int(dut.uio_out.value) == 0
    return int(dut.uo_out.value)


@cocotb.test()
async def test_assembled_reload(dut):
    await initialize(dut)
    pulse = Path(__file__).with_name("pulse.asm").read_text()
    for source, trace in [(pulse, [7]*4 + [3]*4 + [7]), ("SET 2", [11, 1])]:
        for command, data, expected in transactions(source):
            assert await execute_cycle(dut, command, data=data) == expected
        for expected in trace:
            assert await execute_cycle(dut) == expected
        assert await execute_cycle(dut, 4) == 1
    assert await execute_cycle(dut, reset=True) == 1
    for address in range(16):
        assert await host_cycle(dut, address) == 0
    await launch(dut, [])
    assert await execute_cycle(dut) == 1


@cocotb.test()
async def test_spi_mode_zero(dut):
    await initialize(dut)
    source = Path(__file__).with_name("spi.asm").read_text()
    for divider in (1, 5):
        for command, data, expected in transactions(source, divider):
            assert await execute_cycle(dut, command, data=data) == expected
        for _ in range(2):
            received = []
            previous_clock = 0
            previous_data = 0
            for cycle in range(12 * divider):
                bus = await execute_cycle(dut)
                assert bus & 0xE3 == 3
                cs_n, sclk, mosi = ((bus >> pin) & 1 for pin in (4, 3, 2))
                tick = cycle // divider
                assert cs_n == (tick == 0 or tick >= 10)
                assert sclk == (tick in (2, 4, 6, 8))
                if sclk:
                    assert mosi == previous_data
                    if not previous_clock:
                        received.append(mosi)
                previous_clock, previous_data = sclk, mosi
            assert received == [1, 0, 1, 1]
        assert await execute_cycle(dut, 4) == 1


async def launch(dut, program):
    for address, byte in enumerate(program):
        assert await host_cycle(dut, address, write=byte) == byte
    assert await execute_cycle(dut, 0x02) == 3  # TX idle, busy, pins low


@cocotb.test()
async def test_i2c_probe(dut):
    await initialize(dut)
    for address, nack, divider in [(0x50, 0, 1), (0x2B, 1, 3), (0x50, 0, 125)]:
        for command, data, expected in transactions(probe_source(address), divider):
            assert await execute_cycle(dut, command, data=data) == expected
        # Expected enables, SDA above SCL. Released lines have pull-ups.
        trace = [2, 2]
        for bit in f"{address:07b}01":  # write bit, then release for ACK
            low = 2 if bit == "0" else 0
            trace.extend([trace[-1] | 1, low | 1, low, low])
        trace.extend([1, 3, 2, 2, 0])
        previous = 0
        for tick, mask in enumerate(trace):
            for cycle in range(divider):
                target = 2 if not nack and 36 <= tick <= 38 else 0
                levels = (3 & ~(previous | target)) << 4
                assert await execute_cycle(dut, levels, oe=mask << 4) == 3
                previous = mask
        assert await execute_cycle(dut, 0x30) == 1
        assert await execute_cycle(dut, 0x3A) == 1
        assert await execute_cycle(dut, 0x38) == nack


@cocotb.test()
async def test_i2c_write(dut):
    await initialize(dut)
    for data, acks, divider in [(0x59, [0, 0], 1), (0, [1], 3), (255, [0, 1], 2)]:
        source = probe_source(0x53, data)
        for command, value, expected in transactions(source, divider):
            assert await execute_cycle(dut, command, data=value) == expected
        # Build expected SDA/SCL enables independently of instruction boundaries.
        trace = [2, 2]
        target_low = set()
        for index, nack in enumerate(acks):
            byte = 0xA6 if index == 0 else data
            for bit in f"{byte:08b}":
                low = 2 if bit == "0" else 0
                trace.extend([trace[-1] | 1, low | 1, low, low])
            ack_tick = len(trace)
            trace.extend([trace[-1] | 1, 1, 0, 0])
            if index == 0:
                trace.append(0)  # JHIGH keeps SCL high
            if not nack:
                target_low.update(range(ack_tick + 2, len(trace) + 1))
        trace.extend([1, 3, 2, 2, 0])
        previous = 0
        for tick, mask in enumerate(trace):
            for _ in range(divider):
                target = 2 if tick in target_low else 0
                levels = (3 & ~(previous | target)) << 4
                assert await execute_cycle(dut, levels, oe=mask << 4) == 3
                previous = mask
        assert await execute_cycle(dut, 0x30) == 1
        assert await execute_cycle(dut, 0x3A) == len(acks)
        assert await execute_cycle(dut, 0x38) == acks[-1]
        assert await execute_cycle(dut, 0x3C) == acks[-1]


@cocotb.test()
async def test_open_drain_abort(dut):
    await initialize(dut)
    for reset in (False, True):
        await launch(dut, [0xC7, 0xC3, 0xC0])
        assert await execute_cycle(dut) == 3  # ordinary RUN keeps drivers off
        assert await execute_cycle(dut, 4) == 1
        assert await execute_cycle(dut, 0x32) == 3
        assert await execute_cycle(dut, 0x30, oe=0x30) == 3
        assert await execute_cycle(dut, 0, oe=0x30) == 3
        assert await execute_cycle(dut, 0, oe=0x10) == 3
        assert await execute_cycle(dut, 0x20 if reset else 0x24, reset=reset) == 1
        assert await execute_cycle(dut, 0x3A) == 0


@cocotb.test()
async def test_spi_exchange(dut):
    await initialize(dut)
    for mode, divider, tx, rx in [(0, 1, 0xA6, 0x53), (3, 3, 0x55, 0x96),
                                  (0, 2, 0xFF, 0), (3, 1, 0, 255)]:
        source = spi_source(tx, mode, capture=True)
        for command, data, expected in transactions(source, divider):
            assert await execute_cycle(dut, command, data=data) == expected
        first = 1 if mode == 0 else 2
        for cycle in range((first + 18) * divider):
            tick, phase = divmod(cycle, divider)
            offset = tick - first
            if 0 <= offset < 16:
                bit = 7 - offset // 2
                # Change input outside sample edges to expose early/late capture.
                sample = offset % 2 == 1 and phase == 0
                miso = ((rx >> bit) & 1) ^ int(not sample)
                expected = 3 | (((tx >> bit) & 1) << 3) | ((offset & 1) << 2)
            else:
                miso = 0
                idle = tick == 0 or offset == 17
                pins = (4 if idle else 0) | int(mode == 3)
                if mode == 3 and offset == 16:
                    pins |= (tx & 1) << 1
                expected = 3 | (pins << 2)
            assert await execute_cycle(dut, data=miso) == expected
        assert await execute_cycle(dut) == 1
        assert await execute_cycle(dut, 0x0A) == 8
        assert await execute_cycle(dut, 0x08) == rx


@cocotb.test()
async def test_capture_lifetime(dut):
    await initialize(dut)
    await launch(dut, [0xF7] + list(range(0xF0, 0xF8)) + [0xC0])
    assert await execute_cycle(dut, data=128) == 3
    for i in range(8):
        assert await execute_cycle(dut, 8, data=(1 << i) if i % 2 else 0) == 3
    assert await execute_cycle(dut) == 1
    assert await execute_cycle(dut, 10) == 8
    assert await execute_cycle(dut, 8) == 0x55
    await launch(dut, [0xF7, 0xF8])
    assert await execute_cycle(dut, data=128) == 3
    assert await execute_cycle(dut) == 3
    assert await execute_cycle(dut, 4, data=1) == 1
    assert await execute_cycle(dut, 10) == 1
    assert await execute_cycle(dut, 8) == 1
    assert await execute_cycle(dut, reset=True) == 1
    assert await execute_cycle(dut, 10) == 0
    assert await execute_cycle(dut, 8) == 0


@cocotb.test()
async def test_spi_mode0(dut):
    await initialize(dut)
    for byte, divider in [(0xA6, 3), (0, 1), (255, 2), (0x55, 1)]:
        for command, data, expected in transactions(spi_source(byte), divider):
            assert await execute_cycle(dut, command, data=data) == expected
        for _ in range(2):
            received = 0
            for tick in range(20):
                for _clock in range(divider):
                    bus = await execute_cycle(dut)
                    assert bus & 0xE3 == 3
                    sclk, mosi, cs_n = (bus >> 2) & 1, (bus >> 3) & 1, (bus >> 4) & 1
                    assert cs_n == (tick == 0 or tick >= 18)
                    assert sclk == (2 <= tick <= 16 and tick % 2 == 0)
                    if 1 <= tick <= 16:
                        assert mosi == (byte >> (7 - (tick-1)//2)) & 1
                    if sclk and _clock == 0:
                        received = (received << 1) | mosi
            assert received == byte
        assert await execute_cycle(dut, 4) == 1


@cocotb.test()
async def test_spi_mode3(dut):
    await initialize(dut)
    for byte, divider in [(0xA6, 3), (0, 1), (255, 2), (0x55, 1)]:
        for command, data, expected in transactions(spi_source(byte, mode=3), divider):
            assert await execute_cycle(dut, command, data=data) == expected
        for _ in range(2):
            samples = []
            previous_clock = 1
            previous_data = 0
            for cycle in range(21 * divider):
                bus = await execute_cycle(dut)
                tick = cycle // divider
                clock, data, cs = (bus >> 2) & 1, (bus >> 3) & 1, (bus >> 4) & 1
                assert bus & 0xE3 == 3
                assert cs == (tick == 0 or tick >= 19)
                assert clock == (tick < 2 or tick >= 18 or tick % 2 == 1)
                if not cs and clock:
                    assert data == previous_data
                    if not previous_clock:
                        samples.append(data)
                previous_clock, previous_data = clock, data
            assert samples == [int(bit) for bit in f"{byte:08b}"]
        assert await execute_cycle(dut, 4) == 1


@cocotb.test()
async def test_pulse_abort(dut):
    await initialize(dut)
    for reset in (False, True):
        await launch(dut, [0xDF, 0xC0])
        assert await execute_cycle(dut) == 123
        if reset:
            assert await execute_cycle(dut) == 127
        assert await execute_cycle(dut, 0 if reset else 4, reset=reset) == 1
        await launch(dut, [1, 0xC0])
        assert await execute_cycle(dut) == 7
        assert await execute_cycle(dut) == 1


@cocotb.test()
async def test_traffic_light(dut):
    await initialize(dut)
    await launch(dut, PROGRAM)
    for tick, expected in enumerate([7]*6 + [11]*2 + [19]*4 + [7]):
        assert await execute_cycle(dut, data=int(tick == 4)) == expected
    assert await execute_cycle(dut, 4) == 1


@cocotb.test()
async def test_sample_and_branch(dut):
    await initialize(dut)
    for bit in range(8):
        for high in (False, True):
            await launch(dut, [0xC8 + bit, 0xE3, 1, 2])
            value = 1 << bit
            if not high:
                value ^= 255
            assert await execute_cycle(dut, data=value) == 3
            assert await execute_cycle(dut, data=value ^ 255) == 3
            assert await execute_cycle(dut) == (11 if high else 7)
            assert await execute_cycle(dut, 4) == 1
    # STOP must discard the previous high sample.
    await launch(dut, [0xE2, 1, 0xC0])
    assert await execute_cycle(dut) == 3
    assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut) == 1


@cocotb.test()
async def test_square_wave(dut):
    await initialize(dut)
    await launch(dut, [1, 0x42, 0, 0x41, 0x80])
    for cycle in range(24):
        # Try to overwrite word zero and start UART during the first period.
        command = {1: 0xC0, 2: 1}.get(cycle, 0)
        expected = 7 if cycle % 8 < 4 else 3
        assert await execute_cycle(dut, command) == expected, cycle
    assert await execute_cycle(dut, 4) == 1
    assert await host_cycle(dut, 0) == 1
    await check_frame(dut, 0x96)


@cocotb.test()
async def test_wait_and_halt(dut):
    await initialize(dut)
    for delay in (1, 64):
        await launch(dut, [63, 0x40 + delay - 1, 0xC0])
        for _ in range(1 + delay):
            assert await execute_cycle(dut, 2) == 255
        for _ in range(3):  # Holding RUN must not restart after HALT.
            assert await execute_cycle(dut, 2) == 1
    await launch(dut, [1, 0x7F])
    assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut, reset=True) == 1
    assert await host_cycle(dut, 0) == 0


@cocotb.test()
async def test_safe_fetch(dut):
    await initialize(dut)
    await launch(dut, [1])  # Unwritten address 1
    assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut) == 1
    for target in (16, 63):
        await launch(dut, [1, 0x80 | target])
        assert await execute_cycle(dut) == 7
        assert await execute_cycle(dut) == 1
    assert await host_cycle(dut, 15, write=2) == 2
    await launch(dut, [0x8F])
    assert await execute_cycle(dut) == 3
    assert await execute_cycle(dut) == 11
    assert await execute_cycle(dut) == 1


@cocotb.test()
async def test_uart_stream(dut):
    await initialize(dut)
    source = Path(__file__).with_name("uart_rx.asm").read_text()

    async def arm(divider):
        for cmd, value, expected in transactions(source, divider, stream=True):
            assert await execute_cycle(dut, cmd, data=value) == expected
        for _ in range(5):
            assert await execute_cycle(dut, data=1) == 3

    async def frame(value, divider=4, stop=1):
        for level in [0] + [(value >> i) & 1 for i in range(8)] + [stop]:
            for _ in range(divider):
                assert await execute_cycle(dut, data=level) == 3

    async def read(cmd):
        return await execute_cycle(dut, cmd, data=1)

    await arm(4)
    values = [0, 255, 0x55, 0xAA, 1, 2, 3, 4, 5]
    for value in values:
        await frame(value)
    # At D=4 the ninth stop sample reaches the synchronizer output on
    # this edge. Pop the oldest byte while accepting the ninth.
    assert await read(0x1C) == 3
    assert await read(0x1C) == 3
    assert await read(0x18) == 8
    await frame(99)
    assert await read(0x18) == 0x88  # full, newest discarded
    await frame(42, stop=0)
    assert await read(0x18) == 0xC8
    for value in values[1:]:
        assert await read(0x1A) == value
        assert await read(0x1A) == value
        assert await read(0x1C) == 3
    assert await read(0x18) == 0xC0
    assert await read(0x1C) == 3
    assert await read(0x1A) == 0
    await frame(0x53)
    assert await read(0x18) == 0xC1
    assert await read(4) == 1
    assert await read(0x1A) == 0x53
    await arm(9)
    assert await read(0x18) == 0
    await frame(0x41, 9)
    await frame(0x42, 9)
    assert await read(0x18) == 2
    assert await read(0x1A) == 0x41
    assert await execute_cycle(dut, reset=True) == 1
    assert await read(0x18) == 0
    assert await read(0x1A) == 0


@cocotb.test()
async def test_uart_receive(dut):
    await initialize(dut)
    source = Path(__file__).with_name("uart_rx.asm").read_text()
    for byte, divider, stop_bit in [(0xA6, 4, 1), (0, 9, 1), (255, 8, 0), (0x53, 434, 1)]:
        for command, data, expected in transactions(source, divider, rx=True):
            assert await execute_cycle(dut, command, data=data) == expected
        # Idle, single-clock glitch and enough idle to reject a false start.
        for level in [1]*5 + [0] + [1]*(divider + 3):
            assert await execute_cycle(dut, data=level) == 3
        for bit in [0] + [(byte >> i) & 1 for i in range(8)] + [stop_bit]:
            for _ in range(divider):
                assert await execute_cycle(dut, data=bit) == 3
        for _ in range(divider + 4):
            if await execute_cycle(dut, data=1) == 1:
                break
        else:
            raise AssertionError("receiver did not halt")
        assert await execute_cycle(dut, 10) == 8
        assert await execute_cycle(dut, 8) == byte
        assert await execute_cycle(dut, 12) == stop_bit
    # Re-arm while low. No idle edge means no data, and STOP must still work.
    assert await execute_cycle(dut, 6) == 3
    for _ in range(8):
        assert await execute_cycle(dut) == 3
    assert await execute_cycle(dut, 4) == 1
    assert await execute_cycle(dut, 10) == 0
    assert await execute_cycle(dut, 12) == 0


@cocotb.test()
async def test_programmed_uart(dut):
    await initialize(dut)
    for byte in (0x41, 0xA6, 0x00, 0xFF, 0x55):
        await launch(dut, uart_program(byte))
        for _ in range(2):
            samples = []
            for _ in range(12):
                bus = await execute_cycle(dut)
                assert bus in (3, 7)  # Busy, fixed TX idle, only pin 2 toggles.
                samples.append(bus >> 2)
            assert samples[:2] == [1, 0]
            assert samples[10:] == [1, 1]
            received = int("".join(map(str, reversed(samples[2:10]))), 2)
            assert received == byte
        assert await execute_cycle(dut, 4) == 1


@cocotb.test()
async def test_divided_uart(dut):
    await initialize(dut)
    # 434 clocks per bit at 50 MHz, including the idle and JMP slots.
    assert await execute_cycle(dut, 0x42, data=0xB1) == 1
    await launch(dut, uart_program(0x41))
    for bit in [1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 1, 1]:
        for clock in range(434):
            command = 0x40 if clock == 1 else 0  # ignored while running
            assert await execute_cycle(dut, command) == 3 + 4 * bit
    assert await execute_cycle(dut, 4) == 1


@cocotb.test()
async def test_divider_control(dut):
    await initialize(dut)
    assert await execute_cycle(dut, 0x40, data=2) == 1
    await launch(dut, [1, 0x41, 2, 0xC0])
    for expected in [7]*9 + [11]*3 + [1]:
        assert await execute_cycle(dut) == expected
    assert await execute_cycle(dut, 0x7E, data=255) == 1
    await launch(dut, [1, 2, 0xC0])
    for _ in range(8192):
        assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut) == 11
    assert await execute_cycle(dut, 4) == 1
    assert await execute_cycle(dut, 2) == 3
    assert await execute_cycle(dut) == 7
    assert await execute_cycle(dut) == 7  # STOP preserved divider
    assert await execute_cycle(dut, reset=True) == 1
    await launch(dut, [1, 2, 0xC0])
    for expected in [7, 11, 1]:
        assert await execute_cycle(dut) == expected
