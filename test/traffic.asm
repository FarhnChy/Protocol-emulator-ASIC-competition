       SET 1
poll:  SAMPLE 0
       JHIGH yellow
       JMP poll
yellow: SET 2
       WAIT 1
       SET 4
       WAIT 2
       JMP 0
