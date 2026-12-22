; a guest that tries out its PC and says on the serial port what worked
        bits 16
        org 0x7c00
        jmp 0:start
start:  cli
        xor ax, ax
        mov ds, ax
        mov es, ax
        mov ss, ax
        mov sp, 0x7000
        sti
        mov ax, 0x0203                  ; the rest of this program: 3 sectors
        mov bx, 0x7e00
        mov cx, 2
        mov dx, 0x80
        int 0x13
        jc $
        jmp more
print:  mov dx, 0x3f8
.next:  lodsb
        test al, al
        jz .done
        out dx, al
        jmp .next
.done:  ret
; prints "ok NAME" if ZF, else "BAD NAME"
say:    pushf
        push si
        mov si, good
        pop bx
        popf
        push bx
        je .p
        mov si, bad
.p:     call print
        pop si
        call print
        mov si, newline
        jmp print
good:   db "ok ", 0
bad:    db "BAD ", 0
newline: db 10, 0
        times 510 - ($ - $$) db 0
        dw 0xaa55

more:   mov ax, [marker]                ; read by track, head and sector
        cmp ax, 0x1234
        mov si, n_chs
        call say
        ; by number: write sector 100, clear, read it back
        mov word [0x9000], 0x4321
        mov ah, 0x43
        mov dl, 0x80
        mov si, packet
        int 0x13
        mov word [0x9000], 0
        mov ah, 0x42
        mov dl, 0x80
        mov si, packet
        int 0x13
        cmp word [0x9000], 0x4321
        mov si, n_lba
        call say
        ; behind the end of the disk
        mov dword [packet + 8], 1000000
        mov ah, 0x42
        mov dl, 0x80
        mov si, packet
        int 0x13
        setc al
        cmp al, 1
        mov si, n_end
        call say
        ; the memory map: 3 parts, the last to the end of 64 MB
        xor ebx, ebx
        mov di, 0x9000
        xor bp, bp
.map:   mov eax, 0xe820
        mov edx, 0x534d4150
        mov ecx, 20
        int 0x15
        inc bp
        test ebx, ebx
        jnz .map
        cmp bp, 3
        jne .m
        cmp dword [0x9000], 0x100000
        jne .m
        cmp dword [0x9008], 0x3f00000
.m:     mov si, n_map
        call say
        ; IDE: read sector 100 through the ports
        mov dx, 0x1f2
        mov al, 1
        out dx, al
        inc dx
        mov al, 100
        out dx, al
        inc dx
        mov al, 0
        out dx, al
        inc dx
        out dx, al
        inc dx
        mov al, 0xe0
        out dx, al
        inc dx
        mov al, 0x20
        out dx, al
        in al, dx
        mov di, 0x9000
        mov word [di], 0
        mov dx, 0x1f0
        mov cx, 256
        rep insw
        cmp word [0x9000], 0x4321
        mov si, n_ide
        call say
        ; timer: 100 rings at 1000 a second, measured with the BIOS's own counter off
        mov word [0x20], tick
        mov word [0x22], 0
        mov al, 0x34
        out 0x43, al
        mov ax, 1193
        out 0x40, al
        mov al, ah
        out 0x40, al
.wait:  hlt
        cmp word [ticks], 200
        jb .wait
        cmp ax, ax
        mov si, n_timer
        call say
        ; clock: the BCD year
        mov al, 9
        out 0x70, al
        in al, 0x71
        cmp al, 0x24
        setae al
        cmp al, 1
        mov si, n_clock
        call say
        ; special registers: an unknown one is refused with error 13
        mov word [13 * 4], refused
        mov word [13 * 4 + 2], 0
        mov ecx, 0x12345
        rdmsr
        jmp unrefused
refused:
        add sp, 6
        cmp ax, ax
        jmp said1
unrefused:
        or al, 1
said1:  sti
        mov si, n_msr
        call say
        ; the processor says it has no AMD-V
        mov eax, 0x80000001
        cpuid
        test ecx, 4
        mov si, n_svm
        call say
        ; and refuses it
        mov word [6 * 4], nosvm
        mov word [6 * 4 + 2], 0
        mov eax, 0x8000
        vmsave
        jmp hadsvm
nosvm:  add sp, 6
        cmp ax, ax
        jmp said2
hadsvm: or al, 1
said2:  sti
        mov si, n_svm2
        call say
        ; letters on the screen
        mov ax, 3
        int 0x10
        mov ax, 0x0e00 + 'Q'
        int 0x10
        push es
        mov ax, 0xb800
        mov es, ax
        cmp word [es:0], 0x0751
        pop es
        mov si, n_text
        call say
        mov si, n_ready
        call print
        ; keyboard: say which key goes down
        mov word [9 * 4], key
        mov word [9 * 4 + 2], 0
.keys:  hlt
        jmp .keys
key:    pusha
        in al, 0x60
        test al, 0x80
        jnz .up
        add al, 'A' - 0x1e              ; the key A gives an A
        mov [n_key + 4], al
        mov si, n_key
        call print
.up:    mov al, 0x20
        out 0x20, al
        popa
        iret
tick:   push ax
        inc word [ticks]
        mov al, 0x20
        out 0x20, al
        pop ax
        iret
ticks:  dw 0
packet: dw 16, 1, 0x9000, 0
        dq 100
n_chs:  db "chs", 0
n_lba:  db "lba", 0
n_end:  db "end", 0
n_map:  db "map", 0
n_ide:  db "ide", 0
n_timer: db "timer", 0
n_clock: db "clock", 0
n_msr:  db "msr", 0
n_svm:  db "cpuid", 0
n_svm2: db "vmsave", 0
n_text: db "text", 0
n_ready: db "ready", 10, 0
n_key:  db "key ?", 10, 0
        times 2046 - ($ - $$) db 0
marker: dw 0x1234
