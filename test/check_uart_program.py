"""Check the generated instruction bytes independently of the hardware."""

from uart_program import uart_program


for value in range(256):
    words = uart_program(value)
    assert len(words) <= 16
    assert words[:2] == [1, 0]
    assert words[2:10] == list(map(int, f"{value:08b}"[::-1]))
    assert words[10:] == [1, 0x80]

for invalid in (-1, 256):
    try:
        uart_program(invalid)
    except ValueError:
        continue
    raise AssertionError(f"accepted invalid byte {invalid}")

print("256 byte encodings and both out-of-range inputs passed")
