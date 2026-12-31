#!/usr/bin/env python3
"""The machine code in lib/smp.aa: how another core gets from its first instruction to our code.

    python3 tools/smpcode.py            print it as .byte lines (needs nasm)
    python3 tools/smpcode.py --check    is lib/smp.aa current?
"""
import os, struct, subprocess, sys, tempfile

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib", "smp.aa")
# copied to 0x70000, where a core wakes up in 16-bit mode (cs = 0x7000).  The words from 0x70F00
# on are filled in by __SMP_START: count, most, records, loop, cr0, cr4, efer, first cr3
START = r"""
bits 16
org 0x70000
    cli
    cld
    mov ax, cs
    mov ds, ax
    o32 lgdt [gdtr - 0x70000]
    mov eax, [0xF28]            ; cr4
    mov cr4, eax
    mov eax, [0xF38]            ; page tables, for now everybody's
    mov cr3, eax
    mov ecx, 0xC0000080
    mov eax, [0xF30]            ; EFER, without LMA: the processor sets that
    xor edx, edx
    wrmsr
    mov eax, [0xF20]            ; cr0: protection and paging at once
    mov cr0, eax
    jmp dword 0x08:wide
bits 64
wide:
    mov ax, 0x10
    mov ds, ax
    mov es, ax
    mov ss, ax
    mov eax, 1
    lock xadd [abs 0x70F00], rax    ; which one am I?
    cmp rax, [abs 0x70F08]
    jae .stop
    shl rax, 7
    add rax, [abs 0x70F10]
    mov r15, rax                    ; my record, for good
    jmp [abs 0x70F18]
.stop:
    hlt
    jmp .stop
align 8
gdt: dq 0, 0x00AF9A000000FFFF, 0x00CF92000000FFFF
gdtr: dw 23
    dd gdt
"""
# runs where it lies.  The record: +0 state (1 ready, 2 it crashed)  +8 cr3  +16 asked  +24 done
# +32 routine (record --)  +40 where it crashed  +48 its GDTR  +56 IDTR  +72 its number
# in the interrupt controller (<< 24)
LOOP = r"""
bits 64
loop0:
    mov rax, [r15+8]
    mov cr3, rax
    mov rsp, 0xFFFFF0               ; stacks in its own memory
    mov rbx, 0xF80000
    mov rax, [r15+48]
    lgdt [rax]
    mov rax, [r15+56]
    lidt [rax]
    mov eax, 0xFEE000F0             ; its interrupt controller on, spurious ones to 255
    mov ecx, [rax]
    or ecx, 0x1FF
    mov [rax], ecx
    mov eax, 0xFEE00020
    mov ecx, [rax]
    mov [r15+72], rcx               ; whom to call
    mov qword [r15], 1
.wait:
    cli
    mov r14, [r15+16]
    cmp r14, [r15+24]
    jne .go
    sti
    hlt                             ; until it is called
    jmp .wait
.go:
    sub rbx, 8
    mov [rbx], r15
    mov rax, [r15+32]
    call rax
    mov rsp, 0xFFFFF0
    mov rbx, 0xF80000
    mov r14, [r15+16]
    mov [r15+24], r14
    jmp .wait
align 16
called:                             ; +CALLED: the interrupt that wakes it
    push rax
    mov eax, 0xFEE000B0
    mov dword [rax], 0
    pop rax
    iretq
align 16
crash:                              ; +CRASH: any exception.  This core stays here
    mov rax, [rsp]
    mov [r15+40], rax
    mov qword [r15], 2
.l: cli
    hlt
    jmp .l
align 16
take:                               ; +TAKE: (address -- n)  the number there, and one more is left
    mov rcx, [rbx]
    mov eax, 1
    lock xadd [rcx], rax
    mov [rbx], rax
    ret
    dd called, crash, take          ; (for this script: cut off again)
"""


def build(src):
    with tempfile.TemporaryDirectory() as d:
        a, o = os.path.join(d, "a.asm"), os.path.join(d, "a.bin")
        open(a, "w").write(src); subprocess.run(["nasm", "-w-number-overflow", "-f", "bin", "-o", o, a], check=True)
        return open(o, "rb").read()


def lines(b): return "\n".join(".byte " + " ".join("0x%02X" % x for x in b[i:i + 16]) for i in range(0, len(b), 16))


def text():
    start, loop = build(START), build(LOOP); called, crash, take = struct.unpack("<III", loop[-12:]); loop = loop[:-12]
    return (f".const SMP_STARTN {len(start)}\n.const SMP_CALLED {called}\n.const SMP_CRASH  {crash}\n.const SMP_TAKE  {take}\n"
            f":SMP_CODE\n{lines(start)}\n.align 16\n:SMP_LOOP\n{lines(loop)}\n")


if __name__ == "__main__":
    t = text()
    if "--check" in sys.argv: sys.exit(0 if t in open(LIB).read() else "lib/smp.aa does not have this machine code")
    print(t, end="")
