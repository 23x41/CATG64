; a guest that reaches for the memory of its host
        bits 16
        org 0x7c00
        cli
        lgdt [table]
        mov eax, cr0
        or al, 1
        mov cr0, eax
        mov ax, 8
        mov ds, ax
        mov dword [dword 0x18010000], 1337
        mov dx, 0x3f8
        mov al, '!'
        out dx, al
        hlt
table:  dw 15
        dd segments
segments: dq 0, 0x00cf92000000ffff
        times 510 - ($ - $$) db 0
        dw 0xaa55
