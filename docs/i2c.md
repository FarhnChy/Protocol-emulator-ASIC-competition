# Probe an I²C address or write one byte

The default probe sends a START, seven address bits, a zero write bit, one
acknowledgement clock and a STOP. It sends no payload. Use one controller
and a target that does not stretch the clock. Arbitration, repeated START
and multi-byte transfers are outside this demo.

## Generate a probe

From the repository root, print the assembly for address 0x50.

```sh
python test/i2c_program.py 0x50
```

Save the output as UTF-8 or ASCII in probe.asm. In Windows PowerShell use
`python test/i2c_program.py 0x50 | Set-Content probe.asm -Encoding ascii`.
Then run `python test/assembler.py probe.asm --divider 125`.
The first eight bus clocks send 0xA0. The ninth lets the target respond.

## Write one data byte

Run `python test/i2c_program.py 0x50 --data 0xA6` to generate a write.
Use the same assembly and loading steps. Only use a payload appropriate
for the connected device. The example sends no separate register address.

Each NIBBLE sends four bits, most significant first. Two instructions
send the address and write bit. READBIT captures the acknowledgement and
JHIGH jumps to STOP if SDA was high. Otherwise the program sends the
payload, reads its acknowledgement and generates STOP. The branch adds
one high tick after the first acknowledgement. The 14-word program ends
in the assembler's HALT padding.

| Sample count (0x3A) | Result (0x38) | Meaning |
| --- | --- | --- |
| 1 | 1 | Address NACK. No payload sent |
| 2 | 0 | Both bytes acknowledged |
| 2 | 1 | Address accepted, payload NACK |

## Pin sharing

UIO 4 is SCL and UIO 5 is SDA. Both need external pull-ups. The chip
only drives low or releases the line. The host uses these same pins as
address bits during loading. Isolate the target during loading and divider
writes. Keep the other host control bits at zero during the handoff.

1. Apply the [loading rows](assembler.md) up to the final RUN row.
2. Change host pins 4 and 5 to inputs, connect the isolated bus and check
   that both lines are high. Leave both host pins high impedance throughout
   execution and readback. A high bit in the final CSV row means a released
   line here. Never actively drive a bus line high.
3. Pulse bit 1 for one clock (the chip sees 0x32), then clear it. Verify
   busy rises. If either line is stuck, abort before issuing RUN.
4. Wait for busy to clear. Check both lines again before reading. Abort readback
   if either stays low. With SDA low and SCL high, 0x38 and 0x3A become
   UART status and head commands (0x18 and 0x1A). Even an empty queue
   can look like an ACK. With both lines high, for a probe read 0x3A for count one
   and 0x38 for the result. Zero means ACK and one means NACK. Disconnect
   the target before returning the pins to host output mode.

## Timing

Each BIT holds the previous data while lowering SCL, sets SDA on the
second tick and releases SCL for two ticks. READBIT releases SDA and
samples it halfway through the high interval. At 50 MHz and divider 125,
each tick lasts 2.5 microseconds. Four ticks give a nominal 100 kHz clock.
The probe uses all 16 words. The final DRIVE 0 generates STOP and the
next fetch at address 16 ends execution. Host STOP or reset releases both
lines immediately on the next clock and can truncate a transaction.

The simulation models ideal pull-ups. Check rise times and target timing
on hardware before relying on the nominal rate.
