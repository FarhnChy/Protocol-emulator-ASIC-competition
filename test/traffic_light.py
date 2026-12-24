"""Synchronous request on input 0. Green, yellow and red on outputs 2–4."""

PROGRAM = [
    1,      # 0 green
    0xC8,   # 1 sample request
    0xE4,   # 2 if high go to yellow
    0x81,   # 3 otherwise poll again
    2,      # 4 yellow
    0x40,   # 5 wait one clock
    4,      # 6 red
    0x41,   # 7 wait two clocks
    0x80,   # 8 return to green
]
