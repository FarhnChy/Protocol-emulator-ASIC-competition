# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0
import cocotb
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
