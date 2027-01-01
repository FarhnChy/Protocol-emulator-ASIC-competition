"""Generate bounded Yosys checks. From the repo root run
python test/check_loader.py | yosys -Q -s -
"""


from pathlib import Path
from assembler import assemble, transactions
from spi_program import spi_source
from uart_program import uart_program
from traffic_light import PROGRAM


def check(depth, stimulus, expected):
    # Step 1 applies reset. Each step observes the state BEFORE its clock edge.
    print(
        f"sat -verify -seq {depth} -set rst_n 1 -set-at 1 rst_n 0 {stimulus} "
        f"-prove-skip {depth - 1} -prove uio_oe 0 -prove uio_out 0 "
        f"-prove uo_out {expected}"
    )


def main():
    print("read_verilog src/project.v src/uart_tx.v src/program_store.v src/sequencer.v src/rx_fifo.v")
    print("prep -top tt_um_farhnchy_protocol_emulator -flatten")
    print("memory_map; opt; check -assert")
    # Divide by three. SET 1, WAIT 2, SET 2, HALT. Ignore a live rate change.
    divided = "-set uio_in 0 -set ui_in 0 -set-at 2 uio_in 64 -set-at 2 ui_in 2"
    for i, word in enumerate([1, 65, 2, 192]):
        divided += f" -set-at {3+i} uio_in {192+2*i} -set-at {3+i} ui_in {word}"
    divided += " -set-at 7 uio_in 2 -set-at 9 uio_in 64"
    for i, bus in enumerate([3] + [7]*9 + [11]*3 + [1]):
        check(8+i, divided, bus)
    check(11, divided + " -set-at 10 uio_in 4", 1)
    check(11, divided + " -set-at 10 rst_n 0", 1)
    # Run a loop, STOP, then replace it without reset. Check each host edge.
    stimulus = "-set uio_in 0 -set ui_in 0"
    edge = 2
    pulse = Path(__file__).with_name("pulse.asm").read_text()
    for source, trace in [(pulse, [7]*4 + [3]*4 + [7]), ("SET 2", [11, 1])]:
        for command, data, expected in transactions(source):
            stimulus += f" -set-at {edge} uio_in {command} -set-at {edge} ui_in {data}"
            edge += 1
            # Readback is combinational, keep the address selected for observation.
            check(edge, stimulus + f" -set-at {edge} uio_in {command}", expected)
        for expected in trace:
            edge += 1
            check(edge, stimulus, expected)
        stimulus += f" -set-at {edge} uio_in 4"
        edge += 1
        check(edge, stimulus, 1)

    for address in range(16):
        read = 0x80 | (address << 1)
        byte = 0xA0 + address
        # Assert start alongside a write, then attempt an out-of-range overwrite.
        stimulus = (
            f"-set-at 2 uio_in {read | 0x41} -set-at 2 ui_in {byte} "
            f"-set-at 3 uio_in {read | 0x61} -set-at 3 ui_in 0"
        )
        check(4, stimulus + f" -set-at 4 uio_in {read}", byte)
        check(4, stimulus + f" -set-at 4 uio_in {read | 0x20}", 0)
        check(4, stimulus + f" -set-at 3 rst_n 0 -set-at 4 uio_in {read}", 0)

    check(2, "-set-at 2 uio_in 0", 1)
    # Store 0xA6 at address 3, launch 0x55, then drive conflicting writes.
    uart = (
        f"-set uio_in {0xC7} -set ui_in 255 -set-at 2 ui_in {0xA6} "
        f"-set-at 3 uio_in 1 -set-at 3 ui_in {0x55}"
    )
    for cycle in range(40):
        tx = (cycle // 4) % 2
        check(4 + cycle, uart, 2 | tx)
    check(44, uart, 0xA6)
    check(45, uart + " -set-at 44 uio_in 0 -set-at 45 uio_in 0", 1)

    # Four high clocks, four low clocks (including JMP), then repeat.
    for program, trace in [
        # Mode 0, A6 MSB first. Check the return to idle and next frame.
        (assemble(spi_source(0xA6)), [19, 11,15, 3,7, 11,15, 3,7, 3,7,
                                     11,15, 11,15, 3,7, 3,19,19,19,11,15]),
        ([0xDF], [123, 127, 1]),  # invalid fetch must wait for the rising phase
        ([0xD1, 0x40, 0xC0], [11, 15, 11, 1]),
        (PROGRAM, [7]*6 + [11]*2 + [19]*4 + [7]),
        ([1, 0x42, 0, 0x41, 0x80], [7]*4 + [3]*4 + [7, 7]),
        ([63, 0xC0], [255, 1, 1]),
        ([1, 0x90], [7, 1]),
        ([1], [7, 1]),
        # 'A' in 8N1, least significant bit first. Check the next start too.
        (uart_program(0x41), [7, 3, 7, 3, 3, 3, 3, 3, 7, 3, 7, 7, 7, 3]),
        (uart_program(0xA6), [7, 3, 3, 7, 7, 3, 3, 7, 3, 7, 7, 7]),
    ]:
        stimulus = "-set uio_in 0"
        for i, byte in enumerate(program):
            stimulus += f" -set-at {i+2} uio_in {0xC0 + 2*i} -set-at {i+2} ui_in {byte}"
        launch = len(program) + 2
        stimulus += f" -set-at {launch} uio_in 2"
        if program is PROGRAM:
            # Low on first poll, high only at the second SAMPLE edge.
            stimulus += f" -set ui_in 0 -set-at {launch+5} ui_in 1"
        for offset, output in enumerate([3] + trace):
            check(launch + 1 + offset, stimulus, output)


if __name__ == "__main__":
    main()
