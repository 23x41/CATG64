; a guest that turns interrupts off and never rests
        bits 16
        org 0x7c00
        cli
        xor ax, ax
        mov ds, ax
        mov word [0x600], 0
        mov si, hello
        mov dx, 0x3f8
.next:  lodsb
        test al, al
        jz .on
        out dx, al
        jmp .next
.on:    inc dword [0x600]
        jmp .on
hello:  db "busy", 10, 0
        times 510 - ($ - $$) db 0
        dw 0xaa55
