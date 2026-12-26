SET 4   # Deselect
SET 0
loop: OUTBIT 1
      WAIT 1
      SHIFT 0
      NEXT loop
SET 0
SET 4
WAIT 2
PARK
