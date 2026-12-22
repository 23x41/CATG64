; the first guest: one instruction (and a register to look at afterwards)
        bits 16
        org 0x7c00
        mov bx, 64
        hlt
