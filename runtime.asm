; =====================================================================
; runtime.asm  --  CATG64 boot sector + 64-bit runtime
;
; Assembled with:  nasm -f bin runtime.asm -o runtime.bin
; CATG64.py embeds the assembled bytes (tools/regen.py refreshes them),
; so nasm is only needed if you change this file.
;
; Disk image layout:
;   sector 0            boot sector (loaded by the BIOS at 0x7C00)
;   sectors 1..17       this runtime, loaded at 0x7E00 by the boot sector
;   sectors 18..        the compiled CATG64 program, then the built-in program
;                       bundle: stage 2 copies both to PROGRAM_BASE (0x1000000)
;                       through a low bounce buffer, so the kernel is not
;                       squeezed into conventional memory below 640 KB
;
; Header in the boot sector, patched by CATG64.py:
;   offset 3  word: sectors after the boot sector the boot sector loads (the runtime)
;   offset 5  word: sectors of program + bundle that follow, copied to PROGRAM_BASE
;   offset 7  wanted graphics width, offset 9 height (0 = stay in text mode)
;   offset 11 dword: where the bundle lands (0 = no bundle), left at BUNDLE_PTR
;
; Memory map (identity mapped, 2 MB pages, first 4 GB):
;   0x000500  boot drive (byte)
;   0x000504  E820 entry count (dword)
;   0x000508  BUNDLE_PTR: address of the built-in program bundle (qword, 0 = none)
;   0x000510  video: dd width, height, pitch, bpp, then dq framebuffer (0 = text)
;   0x000600  E820 map, 24 bytes per entry, up to 32 entries
;   0x001000  PML4, 0x2000 PDPT, 0x3000-0x6FFF four page directories
;   0x007C00  boot sector
;   0x007E00  runtime (this file after the boot sector)
;   0x0B8000  VGA text screen
;   0x100000  IDT (256 x 16 bytes)
;   0x101000  HANDLERS: 256 x 8-byte handler addresses (0 = default)
;   0x110000  data stack bottom ... 0x180000 data stack top  (RBX)
;   0x180000  return stack bottom ... 0x200000 return stack top (RSP)
;   0x200000  free memory
;   0x1000000 program code + data (PROGRAM_BASE), then the bundle,
;             up to KERNEL_LIMIT (0x2000000)
;
; The same image boots from a floppy (CATG64.py build --floppy) or a hard
; disk (the default): both are read with INT 13h extensions (LBA) when the
; BIOS has them, else by CHS with the drive's own geometry.
;
; Register use by compiled code:
;   RBX = data stack pointer (top of stack is [RBX], grows down, 8-byte cells)
;   RSP = return stack (CALL/RET, >R R>)
;   RAX RCX RDX RSI RDI = scratch inside an opcode, never live between opcodes
; =====================================================================

PROGRAM_BASE   equ 0x1000000
RUNTIME_SIZE   equ 0x2200                  ; 17 sectors at 0x7E00
IDT_BASE       equ 0x100000
HANDLERS       equ 0x101000
DSTACK_TOP     equ 0x180000
RSTACK_TOP     equ 0x200000
BOOT_DRIVE     equ 0x500
E820_COUNT     equ 0x504
E820_MAP       equ 0x600
E820_MAX       equ 32
VIDEO_INFO     equ 0x510
BUNDLE_PTR     equ 0x508
BOUNCE         equ 0x1000                  ; 24 KB below the page tables' final place
BOUNCE_SECTORS equ 48

        BITS 16
        ORG 0x7C00

; ---------------------------------------------------------------------
; Stage 1: boot sector
; ---------------------------------------------------------------------
boot_start:
        jmp short boot_main
        nop
load_sectors:   dw 0                    ; offset 3, patched by CATG64.py
high_sectors:   dw 0                    ; offset 5
video_w:        dw 0                    ; offset 7
video_h:        dw 0                    ; offset 9
bundle_addr:    dd 0                    ; offset 11

boot_main:
        cli
        xor ax, ax
        mov ds, ax
        mov es, ax
        mov ss, ax
        mov sp, 0x7C00
        jmp 0x0000:boot_flush           ; normalise CS:IP
boot_flush:
        sti
        cld
        mov [BOOT_DRIVE], dl
        mov ax, [load_sectors]
        mov [remaining], ax

        ; --- LBA extensions available? ---
        mov ah, 0x41
        mov bx, 0x55AA
        mov dl, [BOOT_DRIVE]
        int 0x13
        jc chs_mode
        cmp bx, 0xAA55
        jne chs_mode
        test cl, 1
        jz chs_mode

lba_loop:
        mov ax, [remaining]
        test ax, ax
        jz loaded
        cmp ax, 64
        jbe .count_ok
        mov ax, 64
.count_ok:
        mov [dap_count], ax
        mov byte [tries], 3
.retry:
        mov si, dap
        mov ah, 0x42
        mov dl, [BOOT_DRIVE]
        int 0x13
        jnc .ok
        xor ax, ax
        mov dl, [BOOT_DRIVE]
        int 0x13
        dec byte [tries]
        jnz .retry
        jmp disk_error
.ok:
        mov ax, [dap_count]
        sub [remaining], ax
        add [dap_lba], ax
        adc word [dap_lba+2], 0
        shl ax, 5                       ; sectors * 512 / 16 = paragraphs
        add [dap_seg], ax
        jmp lba_loop

chs_mode:
        mov ah, 0x08
        mov dl, [BOOT_DRIVE]
        xor di, di
        mov es, di
        int 0x13
        jc .default
        and cx, 0x3F
        jz .default
        mov [spt], cx
        movzx dx, dh
        inc dx
        mov [heads], dx
        jmp .geo_ok
.default:
        mov word [spt], 18
        mov word [heads], 2
.geo_ok:
        xor ax, ax
        mov es, ax
chs_loop:
        cmp word [remaining], 0
        je loaded
        mov byte [tries], 3
.retry:
        mov ax, [chs_lba]
        xor dx, dx
        div word [spt]                  ; ax = lba / spt, dx = lba % spt
        inc dl
        mov cl, dl                      ; sector number (1-based)
        xor dx, dx
        div word [heads]                ; ax = cylinder, dx = head
        mov dh, dl
        mov ch, al
        shl ah, 6
        or cl, ah                       ; cylinder bits 8-9
        mov dl, [BOOT_DRIVE]
        mov bx, [chs_seg]
        mov es, bx
        xor bx, bx
        mov ax, 0x0201
        int 0x13
        jnc .ok
        xor ax, ax
        mov dl, [BOOT_DRIVE]
        int 0x13
        dec byte [tries]
        jnz .retry
        jmp disk_error
.ok:
        inc word [chs_lba]
        add word [chs_seg], 0x20
        dec word [remaining]
        jmp chs_loop

loaded:
        xor ax, ax
        mov es, ax
        jmp 0x0000:stage2

disk_error:
        mov si, msg_disk
bios_print_halt:
        lodsb
        test al, al
        jz .halt
        mov ah, 0x0E
        mov bx, 0x0007
        int 0x10
        jmp bios_print_halt
.halt:
        cli
        hlt
        jmp .halt

msg_disk:       db "CATG64: disk read error", 0
remaining:      dw 0
tries:          db 0
spt:            dw 18
heads:          dw 2
chs_lba:        dw 1
chs_seg:        dw 0x07E0
        align 4
dap:            db 0x10, 0
dap_count:      dw 0
dap_off:        dw 0
dap_seg:        dw 0x07E0
dap_lba:        dd 1, 0

        times 510-($-$$) db 0
        dw 0xAA55

; ---------------------------------------------------------------------
; Stage 2 (real mode, 0x7E00): memory map, A20, page tables, long mode
; ---------------------------------------------------------------------
stage2:
        ; --- need a 64-bit CPU ---
        mov eax, 0x80000000
        cpuid
        cmp eax, 0x80000001
        jb no_long_mode
        mov eax, 0x80000001
        cpuid
        test edx, 1 << 29
        jz no_long_mode

        ; --- E820 memory map ---
        xor ax, ax
        mov es, ax
        xor ebx, ebx
        mov di, E820_MAP
        xor bp, bp
.e820:
        mov eax, 0xE820
        mov edx, 0x534D4150
        mov ecx, 24
        mov dword [es:di+20], 1
        int 0x15
        jc .e820_done
        cmp eax, 0x534D4150
        jne .e820_done
        mov eax, [es:di+8]
        or eax, [es:di+12]
        jz .e820_skip                   ; ignore zero-length entries
        inc bp
        add di, 24
.e820_skip:
        test ebx, ebx
        jz .e820_done
        cmp bp, E820_MAX
        jb .e820
.e820_done:
        mov [E820_COUNT], bp
        mov word [E820_COUNT+2], 0

        ; --- A20 ---
        mov ax, 0x2401
        int 0x15
        in al, 0x92
        test al, 2
        jnz .a20_done
        or al, 2
        and al, 0xFE
        out 0x92, al
.a20_done:
        mov eax, [bundle_addr]
        mov [BUNDLE_PTR], eax
        mov dword [BUNDLE_PTR+4], 0
        call load_high
        call set_video

        ; --- no interrupts until the IDT exists ---
        cli
        mov al, 0xFF
        out 0xA1, al
        out 0x21, al

        ; --- page tables: identity map 4 GB with 2 MB pages ---
        xor ax, ax
        mov es, ax
        mov di, 0x1000
        mov cx, 0x3000                  ; 0x6000 bytes
        rep stosw
        mov dword [0x1000], 0x2003      ; PML4[0] -> PDPT
        mov dword [0x2000], 0x3003      ; PDPT[0..3] -> PD0..PD3
        mov dword [0x2008], 0x4003
        mov dword [0x2010], 0x5003
        mov dword [0x2018], 0x6003
        mov di, 0x3000
        mov eax, 0x83                   ; present, writable, 2 MB page
        mov cx, 2048
.pd:
        mov [di], eax
        add eax, 0x200000
        add di, 8
        loop .pd

        ; --- enter long mode directly from real mode ---
        lidt [idt_null]
        lgdt [gdt_ptr]
        mov eax, 0x1000
        mov cr3, eax
        mov eax, cr4
        or eax, 0x20                    ; PAE
        mov cr4, eax
        mov ecx, 0xC0000080             ; EFER
        rdmsr
        or eax, 0x100                   ; LME
        wrmsr
        mov eax, cr0
        or eax, 0x80000001              ; PG | PE
        mov cr0, eax
        jmp 0x08:long_entry

no_long_mode:
        sti
        mov si, msg_nolm
        jmp bios_print_halt

;  --- program + bundle: BIOS reads into BOUNCE, unreal-mode copy above 1 MB ---
load_high:
        mov ax, [high_sectors]
        test ax, ax
        jz .done
        mov [bn_left], ax
        movzx eax, word [load_sectors]
        inc eax
        mov [bn_lba], eax               ; first sector after the runtime
        mov dword [bn_dest], PROGRAM_BASE
        mov byte [bn_ext], 0
        mov ah, 0x41                    ; LBA extensions?
        mov bx, 0x55AA
        mov dl, [BOOT_DRIVE]
        int 0x13
        jc .geometry
        cmp bx, 0xAA55
        jne .geometry
        test cl, 1
        jz .geometry
        mov byte [bn_ext], 1
.geometry:
        mov word [bn_spt], 18
        mov word [bn_heads], 2
        mov ah, 0x08
        mov dl, [BOOT_DRIVE]
        xor di, di
        mov es, di
        int 0x13
        jc .loop
        and cx, 0x3F
        jz .loop
        mov [bn_spt], cx
        movzx dx, dh
        inc dx
        mov [bn_heads], dx
.loop:
        xor ax, ax
        mov es, ax
        mov ax, [bn_left]
        test ax, ax
        jz .done
        cmp ax, BOUNCE_SECTORS
        jbe .n_ok
        mov ax, BOUNCE_SECTORS
.n_ok:
        mov [bn_count], ax
        call bn_read
        movzx ecx, word [bn_count]
        shl ecx, 9
        call copy_high
        mov ax, [bn_count]
        sub [bn_left], ax
        movzx eax, ax
        add [bn_lba], eax
        jmp .loop
.done:
        xor ax, ax
        mov es, ax
        ret

bn_read:                                ; bn_count sectors from bn_lba -> BOUNCE
        cmp byte [bn_ext], 0
        je .chs
        mov ax, [bn_count]
        mov [bdap_count], ax
        mov eax, [bn_lba]
        mov [bdap_lba], eax
        mov byte [bn_tries], 3
.lba_retry:
        mov si, bdap
        mov ah, 0x42
        mov dl, [BOOT_DRIVE]
        int 0x13
        jnc .ret
        xor ax, ax
        mov dl, [BOOT_DRIVE]
        int 0x13
        dec byte [bn_tries]
        jnz .lba_retry
        jmp bn_fail
.chs:
        xor bp, bp                      ; sector index in this chunk
.chs_sector:
        cmp bp, [bn_count]
        jae .ret
        mov byte [bn_tries], 3
.chs_retry:
        mov eax, [bn_lba]
        movzx edx, bp
        add eax, edx
        xor edx, edx
        movzx ecx, word [bn_spt]
        div ecx                         ; eax = lba / spt, edx = lba % spt
        inc dl
        mov cl, dl
        xor edx, edx
        movzx esi, word [bn_heads]
        div esi                         ; eax = cylinder, edx = head
        mov dh, dl
        mov ch, al
        shl ah, 6
        or cl, ah
        mov dl, [BOOT_DRIVE]
        mov bx, bp
        shl bx, 5                       ; 512 bytes = 0x20 paragraphs
        add bx, BOUNCE >> 4
        mov es, bx
        xor bx, bx
        mov ax, 0x0201
        int 0x13
        jnc .chs_ok
        xor ax, ax
        mov dl, [BOOT_DRIVE]
        int 0x13
        dec byte [bn_tries]
        jnz .chs_retry
        jmp bn_fail
.chs_ok:
        inc bp
        jmp .chs_sector
.ret:
        xor ax, ax
        mov es, ax
        ret

bn_fail:
        mov si, msg_bundle
        jmp bios_print_halt

copy_high:                              ; ecx bytes BOUNCE -> [bn_dest] (unreal mode)
        push ecx
        cli
        lgdt [gdt_ptr]
        mov eax, cr0
        or al, 1
        mov cr0, eax
        jmp short .pm
.pm:
        mov bx, 0x10
        mov ds, bx
        mov es, bx
        and al, 0xFE
        mov cr0, eax
        jmp short .rm
.rm:
        xor bx, bx
        mov ds, bx
        mov es, bx
        sti
        pop ecx
        shr ecx, 2
        mov esi, BOUNCE
        mov edi, [bn_dest]
        a32 rep movsd
        mov [bn_dest], edi
        ret

;  --- graphics: find a VBE mode width x height x 32 bpp with a linear framebuffer ---
set_video:
        xor eax, eax
        mov [VIDEO_INFO], eax
        mov [VIDEO_INFO+16], eax
        mov [VIDEO_INFO+20], eax
        cmp word [video_w], 0
        je .done
        xor ax, ax
        mov es, ax
        mov di, BOUNCE
        mov dword [di], 'VBE2'
        mov ax, 0x4F00
        int 0x10
        cmp ax, 0x004F
        jne .done
.scan:
        mov si, [BOUNCE + 14]           ; mode list (far pointer)
        mov ax, [BOUNCE + 16]
        mov fs, ax
.mode:
        mov cx, [fs:si]
        add si, 2
        cmp cx, 0xFFFF
        je .fallback
        mov [vb_mode], cx
        push si
        push fs                         ; the BIOS may not keep fs, and the list is at fs:si
        xor ax, ax
        mov es, ax
        mov di, BOUNCE + 0x200
        mov ax, 0x4F01
        int 0x10
        pop fs
        pop si
        cmp ax, 0x004F
        jne .mode
        mov al, [BOUNCE + 0x200]        ; attributes: supported + linear framebuffer
        and al, 0x81
        cmp al, 0x81
        jne .mode
        mov ax, [BOUNCE + 0x200 + 18]
        cmp ax, [video_w]
        jne .mode
        mov ax, [BOUNCE + 0x200 + 20]
        cmp ax, [video_h]
        jne .mode
        cmp byte [BOUNCE + 0x200 + 25], 32
        jne .mode
        cmp byte [BOUNCE + 0x200 + 27], 6   ; direct colour
        jne .mode
        mov bx, [vb_mode]
        or bx, 0x4000                   ; use the linear framebuffer
        mov ax, 0x4F02
        int 0x10
        cmp ax, 0x004F
        jne .done
        movzx eax, word [video_w]
        mov [VIDEO_INFO], eax
        movzx eax, word [video_h]
        mov [VIDEO_INFO+4], eax
        movzx eax, word [BOUNCE + 0x200 + 16]   ; bytes per scan line
        mov [VIDEO_INFO+8], eax
        mov dword [VIDEO_INFO+12], 32
        mov eax, [BOUNCE + 0x200 + 40]  ; framebuffer address
        mov [VIDEO_INFO+16], eax
        jmp .done
.fallback:                              ; that size isn't offered: try 1024 x 768 once
        cmp word [video_w], 1024
        jne .smaller
        cmp word [video_h], 768
        je .done
.smaller:
        mov word [video_w], 1024
        mov word [video_h], 768
        jmp .scan
.done:
        xor ax, ax
        mov es, ax
        mov fs, ax
        ret

bn_left:        dw 0
bn_count:       dw 0
bn_spt:         dw 18
bn_heads:       dw 2
bn_ext:         db 0
bn_tries:       db 0
vb_mode:        dw 0
        align 4
bn_lba:         dd 0
bn_dest:        dd 0
bdap:           db 0x10, 0
bdap_count:     dw 0
                dw BOUNCE, 0
bdap_lba:       dd 0, 0
msg_bundle:     db "CATG64: cannot read the kernel", 0

msg_nolm:       db "CATG64: this CPU/VM has no 64-bit long mode. "
                db "In VirtualBox use type Other/Unknown (64-bit).", 0

        align 8
gdt:
        dq 0                            ; 0x00 null
        dq 0x00AF9A000000FFFF           ; 0x08 kernel code, 64-bit
        dq 0x00CF92000000FFFF           ; 0x10 kernel data
        dq 0x00CFF2000000FFFF           ; 0x18 user data  (DPL 3)
        dq 0x00AFFA000000FFFF           ; 0x20 user code, 64-bit (DPL 3)
gdt_end:
gdt_ptr:
        dw gdt_end - gdt - 1
        dd gdt
idt_null:
        dw 0
        dd 0

; ---------------------------------------------------------------------
; 64-bit runtime
; ---------------------------------------------------------------------
        BITS 64
        DEFAULT ABS
long_entry:
        mov ax, 0x10
        mov ds, ax
        mov es, ax
        mov ss, ax
        xor eax, eax
        mov fs, ax
        mov gs, ax
        mov rsp, RSTACK_TOP
        mov rbx, DSTACK_TOP
        cld

        ; handler table = all zero (default handlers)
        mov rdi, HANDLERS
        mov ecx, 256
        xor eax, eax
        rep stosq

        ; IDT: vector v -> isr_stubs + 16*v, interrupt gate, ring 0
        mov rdi, IDT_BASE
        mov rsi, isr_stubs
        xor ecx, ecx
.idt:
        mov rax, rsi
        mov [rdi], ax
        mov word [rdi+2], 0x08
        mov word [rdi+4], 0x8E00
        shr rax, 16
        mov [rdi+6], ax
        shr rax, 16
        mov [rdi+8], eax
        mov dword [rdi+12], 0
        add rsi, 16
        add rdi, 16
        inc ecx
        cmp ecx, 256
        jb .idt
        lidt [idt_ptr]

        ; remap the PICs to vectors 0x20-0x2F, all IRQs masked
        mov al, 0x11
        out 0x20, al
        out 0x80, al
        out 0xA0, al
        out 0x80, al
        mov al, 0x20
        out 0x21, al
        out 0x80, al
        mov al, 0x28
        out 0xA1, al
        out 0x80, al
        mov al, 4
        out 0x21, al
        out 0x80, al
        mov al, 2
        out 0xA1, al
        out 0x80, al
        mov al, 1
        out 0x21, al
        out 0x80, al
        out 0xA1, al
        out 0x80, al
        mov al, 0xFF
        out 0x21, al
        out 0xA1, al

        ; run the program; if it returns, stop
        mov rax, PROGRAM_BASE
        call rax
halt_forever:
        cli
        hlt
        jmp halt_forever

        align 8
idt_ptr:
        dw 256*16 - 1
        dq IDT_BASE

; ---------------------------------------------------------------------
; Interrupt entry.  Frame on the return stack after isr_common's pushes:
;   +0 RAX  +8 RBX  +16 RCX  +24 RDX  +32 RSI  +40 RDI  +48 RBP
;   +56 R8 ... +112 R15  +120 vector  +128 error code
;   +136 RIP  +144 CS  +152 RFLAGS  +160 RSP  +168 SS
; A CATG64 handler is called with ( frame vector -- ) on the data stack
; and returns with RET.  Everything is restored from the frame, so a
; handler may edit the frame, or switch tasks with CTXSW.
; ---------------------------------------------------------------------
        align 16
isr_stubs:
%assign v 0
%rep 256
  %if v == 8 || (v >= 10 && v <= 14) || v == 17 || v == 21 || v == 29 || v == 30
        nop                             ; CPU already pushed an error code
        nop
  %else
        push 0                          ; dummy error code (6A 00)
  %endif
        db 0x68                         ; push imm32 (sign-extended to 64)
        dd v
        jmp near isr_common
        align 16, db 0xCC
%assign v v+1
%endrep

isr_common:
        push r15
        push r14
        push r13
        push r12
        push r11
        push r10
        push r9
        push r8
        push rbp
        push rdi
        push rsi
        push rdx
        push rcx
        push rbx
        push rax
        cld
        mov rax, [rsp+120]
        mov rcx, [rax*8 + HANDLERS]
        test rcx, rcx
        jz isr_default
        sub rbx, 16
        mov [rbx+8], rsp                ; frame
        mov [rbx], rax                  ; vector (top of stack)
        call rcx
isr_return:
        pop rax
        pop rbx
        pop rcx
        pop rdx
        pop rsi
        pop rdi
        pop rbp
        pop r8
        pop r9
        pop r10
        pop r11
        pop r12
        pop r13
        pop r14
        pop r15
        add rsp, 16
        iretq

isr_default:
        cmp rax, 32
        jb .exception
        cmp rax, 48
        jae isr_return
        cmp rax, 40
        jb .master
        mov al, 0x20
        out 0xA0, al
.master:
        mov al, 0x20
        out 0x20, al
        jmp isr_return

.exception:                             ; print and stop
        mov rbp, rsp
        mov rdi, 0xB8000
        mov esi, msg_exc
        call exc_puts
        mov rdx, [rbp+120]
        mov r9d, 2
        call exc_hex
        mov esi, msg_err
        call exc_puts
        mov rdx, [rbp+128]
        mov r9d, 16
        call exc_hex
        mov esi, msg_rip
        call exc_puts
        mov rdx, [rbp+136]
        mov r9d, 16
        call exc_hex
        mov esi, msg_cr2
        call exc_puts
        mov rdx, cr2
        mov r9d, 16
        call exc_hex
        mov esi, msg_dsp
        call exc_puts
        mov rdx, [rbp+8]
        mov r9d, 16
        call exc_hex
        mov al, 13
        call exc_ser
        mov al, 10
        call exc_ser
        jmp halt_forever

exc_puts:                               ; rsi = string, rdi = VGA cursor
        lodsb
        test al, al
        jz .done
        call exc_putc
        jmp exc_puts
.done:
        ret

exc_hex:                                ; rdx = value, r9 = digits
        dec r9
        mov rcx, r9
        shl rcx, 2
        mov rax, rdx
        shr rax, cl
        and eax, 15
        mov al, [rax + hexdigits]
        call exc_putc
        test r9, r9
        jnz exc_hex
        ret

exc_putc:                               ; al = char -> VGA (white on red) + COM1
        mov ah, 0x4F
        mov [rdi], ax
        add rdi, 2
exc_ser:                                ; al -> COM1 (gives up if it never empties)
        push rax
        push rcx
        push rdx
        mov ecx, 100000
        mov dx, 0x3FD
.wait:
        in al, dx
        test al, 0x20
        jnz .go
        dec ecx
        jnz .wait
.go:
        mov rax, [rsp+16]
        mov dx, 0x3F8
        out dx, al
        pop rdx
        pop rcx
        pop rax
        ret

msg_exc:        db "CATG64 EXCEPTION ", 0
msg_err:        db " ERR ", 0
msg_rip:        db " RIP ", 0
msg_cr2:        db " CR2 ", 0
msg_dsp:        db " DSP ", 0
hexdigits:      db "0123456789ABCDEF"

runtime_end:
        times (512 + RUNTIME_SIZE) - ($ - $$) db 0
