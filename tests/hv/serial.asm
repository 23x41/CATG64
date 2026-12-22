; a guest that prints to its serial port
        bits 16
        org 0x7c00
        mov si, hello
        mov dx, 0x3f8
next:   lodsb
        test al, al
        jz done
        out dx, al
        jmp next
done:   hlt
hello:  db "guest: I have a PC of my own", 10, 0
