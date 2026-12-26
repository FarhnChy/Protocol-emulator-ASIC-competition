SET 6   # Deselect
SET 2
loop: OUTBIT 0
      WAIT 1
      SHIFT 1
      NEXT loop
SET 2
SET 6
WAIT 2
PARK
