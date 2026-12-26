SET 4   # Deselect
SET 0
loop: OUTBIT 0
      WAIT 1
      SHIFT 1
      NEXT loop
SET 0
SET 4
WAIT 2
PARK
