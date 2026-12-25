# Mode 0, MSB first. SET bits 2:0 = CS_n, SCLK, MOSI.
loop: SET 4   # deselect
      SET 1   # select and present bit 3
      SET 3   # sample 1
      SET 0
      SET 2   # sample 0
      SET 1
      SET 3   # sample 1
      SET 1
      SET 3   # sample 1
      SET 1   # final falling edge
      SET 4   # deselect before repeating
      JMP loop
