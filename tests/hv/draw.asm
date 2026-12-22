; a guest that fills the screen: 640 x 480, orange, through its BIOS.
; Then it waits for a key, and turns its PC off.
        bits 16
        org 0x7c00
        cli
        xor ax, ax
        mov ds, ax
        mov es, ax
        mov ss, ax
        mov sp, 0x7000
        mov ax, 0x4f01
        mov cx, 0x140
        mov di, 0x9000
        int 0x10
        mov ax, 0x4f02
        mov bx, 0x4140
        int 0x10
        lgdt [table]
        mov eax, cr0
        or al, 1
        mov cr0, eax
        mov bx, 8
        mov es, bx
        and al, 0xfe
        mov cr0, eax
        mov edi, [0x9000 + 40]
        mov ecx, 640 * 480
        mov eax, 0xff8000
        a32 rep stosd
        xor ax, ax
        mov es, ax
.key:   in al, 0x64
        test al, 1
        jz .key
        in al, 0x60
        cmp al, 0x1e
        jne .key
        mov dx, 0x604
        mov ax, 0x2000
        out dx, ax
        hlt
table:  dw 15
        dd segments
segments: dq 0, 0x00cf92000000ffff
        times 510 - ($ - $$) db 0
        dw 0xaa55
