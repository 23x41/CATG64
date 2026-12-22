; =====================================================================
; svm.asm  --  the AMD-V instructions that CATG64 has no opcodes for
;
;   nasm -f bin lib/svm.asm -o lib/svm.bin      (tests/hvtest.py checks that they match)
;
; lib/hv.aa includes svm.bin and calls it like any CATG64 routine: the
; arguments are on the data stack (RBX), the return address on RSP.
; Each routine starts at a multiple of 128 bytes (svm.aa has the list).  The code works at any
; address.
; =====================================================================
        BITS 64

; ( regs vmcb -- )  run the guest until something stops it.  regs: rbx rcx
; rdx rsi rdi rbp r8..r15; rax and rsp are in the VMCB.  The host's
; interrupts are only held back around the switch, so its timer always
; gets the processor back.
run:
        mov rax, [rbx]
        mov rdi, [rbx+8]
        add rbx, 16
        clgi
        push rbx
        push rdi
        mov rbx, [rdi]
        mov rcx, [rdi+8]
        mov rdx, [rdi+16]
        mov rsi, [rdi+24]
        mov rbp, [rdi+40]
        mov r8,  [rdi+48]
        mov r9,  [rdi+56]
        mov r10, [rdi+64]
        mov r11, [rdi+72]
        mov r12, [rdi+80]
        mov r13, [rdi+88]
        mov r14, [rdi+96]
        mov r15, [rdi+104]
        mov rdi, [rdi+32]
        vmrun
        xchg rdi, [rsp]                 ; the guest's rdi for the address of regs
        mov [rdi], rbx
        mov [rdi+8], rcx
        mov [rdi+16], rdx
        mov [rdi+24], rsi
        mov [rdi+40], rbp
        mov [rdi+48], r8
        mov [rdi+56], r9
        mov [rdi+64], r10
        mov [rdi+72], r11
        mov [rdi+80], r12
        mov [rdi+88], r13
        mov [rdi+96], r14
        mov [rdi+104], r15
        pop qword [rdi+32]
        pop rbx
        cld
        stgi
        ret

        align 128
; ( vectors vmcb -- )  give the processor a guest's other registers: fs gs
; tr ldtr, those of syscall, and the vector registers
load:
        mov rax, [rbx]
        mov rcx, [rbx+8]
        add rbx, 16
        vmload
        fxrstor64 [rcx]
        ret

        align 128
; ( vectors vmcb -- )  keep them
save:
        mov rax, [rbx]
        mov rcx, [rbx+8]
        add rbx, 16
        vmsave
        fxsave64 [rcx]
        ret

        align 128
; ( port addr -- )  a disk sector from a port, 256 words at once
insector:
        mov rdi, [rbx]
        mov rdx, [rbx+8]
        add rbx, 16
        mov ecx, 256
        cld
        rep insw
        ret

        align 128
; ( port addr -- )  and to a port
outsector:
        mov rsi, [rbx]
        mov rdx, [rbx+8]
        add rbx, 16
        mov ecx, 256
        cld
        rep outsw
        ret

        align 128
; ( -- n )  the time-stamp counter, without the cost of RDMSR in a virtual PC
clock:
        rdtsc
        shl rdx, 32
        or rax, rdx
        sub rbx, 8
        mov [rbx], rax
        ret
        align 128, db 0xCC
