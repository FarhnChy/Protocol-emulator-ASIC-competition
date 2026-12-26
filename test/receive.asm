start: WAITLOW
       WAIT 3
       CHECKRX
       JHIGH start
       WAIT 6
data:  INBIT
       WAIT 6
       NEXT data
       CHECKRX
       HALT
