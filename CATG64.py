#!/usr/bin/env python3
"""CATG64 version 1.1.0
64 opcodes, one per codon, compiled to real x86-64 machine code.
Builds bootable disk images for VirtualBox (BIOS boot -> 64-bit long mode).

Genome format: ATG + 6-codon length + codon stream + TAA.  Every opcode is
its own codon, so a compiled genome reads as the program it is.

  python3 CATG64.py build  kernel.aa -o os.img     bootable hard-disk image (--floppy: 1.44 MB floppy)
  python3 CATG64.py vbox   os.img                  run it in VirtualBox
  python3 CATG64.py run    hello.aa                emulate (no VM needed)
  python3 CATG64.py compile hello.aa -o hello.fa   .aa -> genome FASTA
  python3 CATG64.py disk a.aa b.txt -o apps.img    hard disk: programs + files
  python3 CATG64.py vbox os.img --disk apps.img    ... attached as IDE disk
  python3 CATG64.py opcodes                        the opcode / codon table
"""
from __future__ import annotations
import argparse, base64, hashlib, io, os, re, shutil, struct, subprocess, sys, tempfile, zlib
from dataclasses import dataclass, field, replace
from typing import Optional

VERSION = "1.3.0"
BANNER = r"""
   ____    _  _____ ____   __   _  _
  / ___|  / \|_   _/ ___| / /_ | || |
 | |     / _ \ | || |  _ | '_ \| || |_
 | |___ / ___ \| || |_| || (_) |__   _|
  \____/_/   \_\_| \____| \___/   |_|
  64 opcodes. 64 codons. Real x86-64. Boots in VirtualBox.
"""
HERE = os.path.dirname(os.path.abspath(__file__))
LIB_DIR = os.path.join(HERE, "lib")
DNA_DIR = os.path.join(HERE, "examples", "dna")    # 96 real genes from NCBI in small/ medium/ large/: /dna on every disk (tools/fetchdna.py)
OPS_DIR = os.path.join(HERE, "examples", "opcodes")  # the coder's manual's 64 opcode examples: /examples on every disk (tools/mkopexamples.py)
STD_LIB = os.path.join(LIB_DIR, "std.aa")

# ---------------------------------------------------------------------
# Machine layout (must match runtime.asm)
# ---------------------------------------------------------------------
PROGRAM_BASE = 0x1000000                      # the kernel is copied here by the boot loader ...
KERNEL_LIMIT = 0x2000000                      # ... and, with its bundle, must end below this (16 MB)
RUNTIME_SIZE = 0x2200                         # runtime bytes after the boot sector (17 sectors)
IDT_BASE     = 0x100000
HANDLERS     = 0x101000
DSTACK_BASE  = 0x110000
DSTACK_TOP   = 0x180000
RSTACK_BASE  = 0x180000
RSTACK_TOP   = 0x200000
FREE_MEM     = 0x200000
FLOPPY_SIZE  = 1474560
HDD_ROUND    = 1 << 20                        # a hard-disk image is padded to whole MB
# programs loaded from disk (lib/disk.aa)
API_TABLE    = 0x000C00                       # kernel routine addresses, 8 bytes each
APP_DSTACK_BASE = 0x300000
APP_DSTACK_TOP  = 0x380000
APP_RSTACK_TOP  = 0x400000
APP_BASE     = 0x400000                       # a program is linked and loaded here
APP_LIMIT    = 0x0E00000                      # ... and must end below this
GATC_CELLS   = 0x0E00000                      # memory of a converted GATC program (4096+ cells)
BUNDLE_PTR   = 0x000508                       # qword: where the boot loader put the built-in programs (0 = none)
BUNDLE_MAGIC = b"CATG64BN"
VIDEO_INFO   = 0x000510                       # dd width height pitch bpp, dq framebuffer
FS_MAGIC     = b"CATG64FS"
FS_DIR_SECTORS = 8
FS_MAX_FILES = 63
FS_PROGRAM, FS_TEXT = 1, 2
M64 = (1 << 64) - 1

PREDEFINED = {
    "PROGRAM_BASE": PROGRAM_BASE, "IDT_BASE": IDT_BASE, "HANDLERS": HANDLERS,
    "DSTACK_BASE": DSTACK_BASE, "DSTACK_TOP": DSTACK_TOP,
    "RSTACK_BASE": RSTACK_BASE, "RSTACK_TOP": RSTACK_TOP, "FREE_MEM": FREE_MEM,
    "BOOT_DRIVE": 0x500, "E820_COUNT": 0x504, "E820_MAP": 0x600,
    "VGA_TEXT": 0xB8000, "COM1": 0x3F8,
    "API_TABLE": API_TABLE, "APP_BASE": APP_BASE, "APP_LIMIT": APP_LIMIT,
    "GATC_CELLS": GATC_CELLS, "BUNDLE_PTR": BUNDLE_PTR, "VIDEO_INFO": VIDEO_INFO,
    "KERNEL_LIMIT": KERNEL_LIMIT,
    "APP_DSTACK_BASE": APP_DSTACK_BASE, "APP_DSTACK_TOP": APP_DSTACK_TOP, "APP_RSTACK_TOP": APP_RSTACK_TOP,
    "TRUE": 1, "FALSE": 0,
    # GETREG / SETREG selectors
    "REG_CR0": 0, "REG_CR2": 2, "REG_CR3": 3, "REG_CR4": 4, "REG_CR8": 8,
    "REG_RSP": 16, "REG_DSP": 17, "REG_RFLAGS": 18, "REG_RDRAND": 19,
    # interrupt frame offsets (handler gets ( frame vector -- ))
    "FRAME_RAX": 0, "FRAME_RBX": 8, "FRAME_RCX": 16, "FRAME_RDX": 24,
    "FRAME_RSI": 32, "FRAME_RDI": 40, "FRAME_RBP": 48,
    "FRAME_VEC": 120, "FRAME_ERR": 128, "FRAME_RIP": 136, "FRAME_CS": 144,
    "FRAME_RFLAGS": 152, "FRAME_RSP": 160, "FRAME_SS": 168,
}

# ---------------------------------------------------------------------
# The 64 opcodes.  (symbol, name, byte, has_immediate, codon, stack effect)
# Start codon ATG = START.  Stop codons: TAA = HALT, TAG = RET, TGA = WAIT.
# ---------------------------------------------------------------------
OPDEF = [
 # stack
 ("K",  "LIT",     0x01, True,  "AAA", "(-- n)"),
 ("D",  "DUP",     0x02, False, "AGT", "(a -- a a)"),
 ("!",  "DROP",    0x03, False, "CCA", "(a --)"),
 ("Z",  "SWAP",    0x04, False, "CTG", "(a b -- b a)"),
 ("U",  "OVER",    0x05, False, "CTC", "(a b -- a b a)"),
 ("@",  "ROT",     0x06, False, "CGA", "(a b c -- b c a)"),
 ("'",  "PICK",    0x07, False, "AGG", "(n -- x)  0 PICK = DUP"),
 ("{",  "TOR",     0x08, False, "GTA", "(a --) (R: -- a)"),
 ("}",  "RFROM",   0x09, False, "GTG", "(-- a) (R: a --)"),
 # arithmetic
 ("A",  "ADD",     0x0A, False, "AAG", "(a b -- a+b)"),
 ("S",  "SUB",     0x0B, False, "TCT", "(a b -- a-b)"),
 ("M",  "MUL",     0x0C, False, "ATA", "(a b -- a*b)"),
 ("V",  "DIV",     0x0D, False, "AGC", "(a b -- a/b) signed, b=0 -> 0"),
 ("%",  "MOD",     0x0E, False, "CCT", "(a b -- a%b) signed, b=0 -> 0"),
 ("v",   "UDIVMOD", 0x0F, False, "TAT", "(u1 u2 -- rem quot) unsigned"),
 ("~",  "NEG",     0x10, False, "CCC", "(a -- -a)"),
 # bits
 ("P",  "AND",     0x11, False, "TGG", "(a b -- a&b)"),
 ("O",  "OR",      0x12, False, "TGC", "(a b -- a|b)"),
 ("X",  "XOR",     0x13, False, "CTA", "(a b -- a^b)"),
 ("\\", "INV",     0x14, False, "GCT", "(a -- ~a)"),
 ("<",  "SHL",     0x15, False, "CAT", "(a n -- a<<n)"),
 (">",  "SHR",     0x16, False, "CAC", "(a n -- a>>n) logical"),
 ("a",   "SAR",     0x17, False, "ATC", "(a n -- a>>n) arithmetic"),
 # compare (true = 1)
 ("E",  "EQ",      0x18, False, "AAC", "(a b -- a==b)"),
 ("L",  "LT",      0x19, False, "TTC", "(a b -- a<b) signed"),
 ("G",  "GT",      0x1A, False, "TTG", "(a b -- a>b) signed"),
 ("u",   "ULT",     0x1B, False, "ATT", "(a b -- a<b) unsigned"),
 ("N",  "NOT",     0x1C, False, "AAT", "(a -- a==0)"),
 # control
 ("B",  "JMP",     0x1D, False, "TTA", "(addr --)"),
 ("J",  "JZ",      0x1E, False, "TCA", "(flag addr --) jump if flag==0"),
 ("*",  "JNZ",     0x1F, False, "CGC", "(flag addr --) jump if flag!=0"),
 ("C",  "CALL",    0x20, False, "TGT", "(addr --)"),
 ("R",  "RET",     0x21, False, "TAG", "(--) stop codon"),
 ("H",  "HALT",    0x22, False, "TAA", "(--) stop codon: cli; hlt forever"),
 # memory
 ("F",  "FETCH",   0x23, False, "TTT", "(addr -- q) 64-bit"),
 ("T",  "STORE",   0x24, False, "CTT", "(q addr --) 64-bit"),
 ("f",   "FETCH8",  0x25, False, "GAT", "(addr -- b)"),
 ("t",   "STORE8",  0x26, False, "GAC", "(b addr --)"),
 ("h",   "FETCH16", 0x27, False, "GAA", "(addr -- w)"),
 ("j",   "STORE16", 0x28, False, "GAG", "(w addr --)"),
 ("k",   "FETCH32", 0x29, False, "GCC", "(addr -- d)"),
 ("l",   "STORE32", 0x2A, False, "GCA", "(d addr --)"),
 ("m",   "MOVE",    0x2B, False, "GCG", "(src dst n --) memmove"),
 ("z",   "FILL",    0x2C, False, "GTT", "(dst n byte --)"),
 # port I/O
 ("i",   "INB",     0x2D, False, "GGT", "(port -- b)"),
 ("o",   "OUTB",    0x2E, False, "GGC", "(b port --)"),
 ("I",   "INW",     0x2F, False, "GGA", "(port -- w)"),
 ("p",   "OUTW",    0x30, False, "GGG", "(w port --)"),
 ("y",   "INL",     0x31, False, "GTC", "(port -- d)"),
 ("Y",   "OUTL",    0x32, False, "AGA", "(d port --)"),
 # CPU / system
 ("_",  "START",   0x33, False, "ATG", "(--) start codon, no-op"),
 ("w",   "WAIT",    0x34, False, "TGA", "(--) stop codon: hlt until interrupt"),
 ("c",   "CLI",     0x35, False, "ACT", "(--) interrupts off"),
 ("e",   "STI",     0x36, False, "ACC", "(--) interrupts on"),
 ("n",   "INT",     0x37, True,  "ACA", "(--) software interrupt n"),
 ("d",   "LIDT",    0x38, False, "ACG", "(addr --) load IDTR from 10 bytes"),
 ("b",   "LGDT",    0x39, False, "CGG", "(addr --) load GDTR from 10 bytes"),
 ("r",   "LTR",     0x3A, False, "CGT", "(selector --) load task register"),
 ("g",   "GETREG",  0x3B, False, "CAA", "(sel -- val) CR0/2/3/4/8, 16 RSP, 17 DSP, 18 RFLAGS, 19 RDRAND"),
 ("s",   "SETREG",  0x3C, False, "CAG", "(val sel --)"),
 ("q",   "RDMSR",   0x3D, False, "CCG", "(msr -- q)"),
 ("W",   "WRMSR",   0x3E, False, "TCG", "(q msr --)"),
 ("Q",   "CPUID",   0x3F, False, "TCC", "(leaf sub -- eax ebx ecx edx)"),
 ("x",   "CTXSW",   0x40, False, "TAC", "(save load --) swap RSP/RBX contexts"),
]
OP_NAMES     = [d[1] for d in OPDEF]
OP_BY_NAME   = {d[1]: d for d in OPDEF}
SYM_TO_OP    = {d[0]: d[1] for d in OPDEF if d[0]}
NAME_TO_BYTE = {d[1]: d[2] for d in OPDEF}
BYTE_TO_NAME = {d[2]: d[1] for d in OPDEF}
HAS_IMM      = {d[1]: d[3] for d in OPDEF}
OP_TO_CODON  = {d[1]: d[4] for d in OPDEF}
CODON_TO_OP  = {d[4]: d[1] for d in OPDEF}
OP_ALIASES = {"PUSH": "LIT", "NOP": "START", "LOAD": "FETCH", "LOAD8": "FETCH8",
              "LOAD16": "FETCH16", "LOAD32": "FETCH32", "INVERT": "INV",
              "JUMP": "JMP", "HLT": "WAIT"}

BASES = "ACGT"
BITS = {"A": 0, "C": 1, "G": 2, "T": 3}
def codon_value(c): return (BITS[c[0]] << 4) | (BITS[c[1]] << 2) | BITS[c[2]]
def value_codon(v): return BASES[(v >> 4) & 3] + BASES[(v >> 2) & 3] + BASES[v & 3]

# ---------------------------------------------------------------------
# Built-in macros: old GATC64 conveniences, now made from the 64 opcodes
# or from calls into lib/std.aa (pulled in automatically when used).
# ---------------------------------------------------------------------
MACROS = {
    "INC": "K 1 A", "DEC": "K 1 S", "NE": "EQ NOT", "GE": "LT NOT", "LE": "GT NOT",
    "UGT": "SWAP ULT", "UGE": "ULT NOT", "ULE": "SWAP ULT NOT",
    "NIP": "SWAP DROP", "TUCK": "SWAP OVER", "DDUP": "OVER OVER", "DDROP": "DROP DROP",
    "ZERO": "K 0", "ONE": "K 1", "BOOL": "NOT NOT", "RDROP": "RFROM DROP",
    "RFETCH": "RFROM DUP TOR", "NROLL": "ROT ROT", "UNDER": "OVER SWAP",
    "TSWP": "ROT TOR ROT RFROM", "PSTO": "DUP FETCH K 1 A SWAP STORE",
    "MADD": "SWAP OVER FETCH A SWAP STORE", "QUIT": "DROP HALT",
    "CR": "K 10 __PUTC C",
    "PUTC": "__PUTC C", "PUTS": "__PUTS C", "PUTN": "__PUTN C", "PUTU": "__PUTU C",
    "PUTHEX": "__PUTHEX C", "GETC": "__GETC C", "POLLC": "__POLLC C",
    "IN": "__READNUM C", "READNUM": "__READNUM C", "READLINE": "__READLINE C",
    "ATOI": "__ATOI C", "STREQ": "__STREQ C", "STRLEN": "__STRLEN C", "CLS": "__CLS C",
    "MAX": "__MAX C", "MIN": "__MIN C", "ABS": "__ABS C", "SIGN": "__SIGN C",
    "DEPTH": "__DEPTH C", "RAND": "__RAND C", "SCAN": "__SCAN C",
    "SETVEC": "__SETVEC C", "IRQON": "__IRQON C", "IRQOFF": "__IRQOFF C",
    "EOI": "__EOI C", "PITHZ": "__PITHZ C", "SETCOLOR": "__SETCOLOR C",
    # disk (lib/disk.aa)
    "DISKINIT": "__DISK_INIT C", "ATAREAD": "__ATA_READ C", "ATAWRITE": "__ATA_WRITE C",
    "FSFIND": "__FS_FIND C", "FSLOAD": "__FS_LOAD C", "FSSIZE": "__FS_SIZE C", "EXEC": "__EXEC C", "ARGV": "__ARGS F",
    # the clock and the terminal (lib/std.aa, lib/term.aa).  __TICKS and __HZ
    # are variables, so they are read the usual way: __TICKS F
    "EPOCH": "__EPOCH C", "EVENT": "__TERM_EVENT C", "COLS": "__TERM_COLS C", "ROWS": "__TERM_ROWS C",
    "KEYDOWN": "__TERM_KEYDOWN C",
    # pixels on the framebuffer (lib/gfx.aa)
    "GWIDTH": "__GFX_W C", "GHEIGHT": "__GFX_H C", "GBEGIN": "__GFX_BEGIN C", "GEND": "__GFX_END C",
    "PSET": "__GFX_PSET C", "PGET": "__GFX_PGET C", "FILLRECT": "__GFX_RECT C", "DRAWLINE": "__GFX_LINE C",
    "BLIT": "__GFX_BLIT C", "GTEXT": "__GFX_TEXT C", "GMOUSE": "__GFX_MOUSE C",
    "GTARGET": "__GFX_TARGET C", "GTEXTS": "__GFX_TEXTS C",
    # the sound card (lib/sound.aa)
    "SOUND": "__SND_SOUND C", "BEND": "__SND_BEND C", "TONE": "__SND_TONE C", "NOISE": "__SND_NOISE C",
    "SNDPLAY": "__SND_PLAY C", "SNDVOL": "__SND_VOLUME C", "SNDOFF": "__SND_OFF C", "SNDLEFT": "__SND_LEFT C",
    "SNDCARD": "__SND_CARD C", "SNDSTREAM": "__SND_STREAM C", "SNDFEED": "__SND_FEED C", "SNDHEARD": "__SND_HEARD C",
    # songs in the background (lib/music.aa), and saving a file (lib/asm.aa)
    "SONG": "__MUS_PLAY C", "SONGOFF": "__MUS_OFF C", "SONGAT": "__MUS_POS C", "FSSAVE": "__FS_SAVE C",
    "FSLIST": "__FS_DIR C", "FSREAD": "__FS_READ C",
    # the folder we are in (lib/fs.aa) and the settings (lib/conf.aa)
    "CWD": "__FS_HERE C", "CONFLOAD": "__CONF_LOAD C", "CONFSAVE": "__CONF_SAVE C",
    "CONFGET": "__CONF_GET C", "CONFSET": "__CONF_SET C", "CONFENT": "__CONF_ENT C",
    # a file's own icon and jingle (lib/badge.aa)
    "BADGE": "__BADGE_OF C", "BADGEDRAW": "__BADGE_DRAW C", "JINGLE": "__BADGE_SONG C",
    # making, moving, copying and taking away files (lib/fs.aa)
    "FSMKDIR": "__FS_MKDIR C", "FSDEL": "__FS_DELETE C", "FSMOVE": "__FS_RENAME C",
    "FSCOPY": "__FS_COPY C",
    "FSFREE": "__FS_FREE C", "FSTOTAL": "__FS_TOTAL C",
    # pictures into pixels (lib/img.aa).  __IMG_W, __IMG_H and __IMG_KIND are
    # variables, so they are read the usual way: __IMG_W F
    "IMGINFO": "__IMG_INFO C", "IMGDECODE": "__IMG_DECODE C", "IMGNEED": "__IMG_NEED C",
    # the web (lib/http.aa), and which program runs when this one ends (lib/disk.aa).
    # __HG_STATUS is a variable (__HG_STATUS F), __WEB_WHY a text
    "WEBGET": "__WEB_GET C", "RUNNEXT": "__RUN_NEXT C", "RUNBACK": "__RUN_BACK C",
    # the other processor cores (lib/smp.aa)
    "CORES": "__SMP_CORES C", "ONCORES": "__SMP_RUN C", "SHARED": "__SMP_SHARED C",
}

# Kernel routines a disk program can use.  The kernel writes their
# addresses to API_TABLE in this order before it starts a program, and a
# program calls slot i as  K API_TABLE+8i F C.  Append only: the order is
# the interface between kernels and programs built at different times.
API_NAMES = [
    "__EXIT", "__ARGS",
    "__PUTC", "__PUTS", "__PUTN", "__PUTU", "__PUTHEX", "__CLS", "__SETCOLOR",
    "__GETC", "__POLLC", "__READLINE", "__READNUM", "__ATOI", "__STREQ", "__STRLEN", "__SCAN",
    "__MAX", "__MIN", "__ABS", "__SIGN", "__DEPTH", "__RAND",
    "__SETVEC", "__IRQON", "__IRQOFF", "__EOI", "__PITHZ",
    "__KBHOOK", "__IDLE",
    "__DISK_INIT", "__ATA_READ", "__ATA_WRITE", "__FS_FIND", "__FS_LOAD",
    # programs converted from GATC (lib/gatc.aa)
    "__GATC_RESET", "__GATC_FETCH", "__GATC_STORE", "__GATC_PUTC", "__GATC_PUTN", "__GATC_GETC", "__GATC_IN",
    # more disk routines
    "__FS_SIZE",
    # the clock, the timer counter and the terminal (lib/std.aa, lib/term.aa)
    "__EPOCH", "__TICKS", "__HZ", "__TERM_EVENT", "__TERM_COLS", "__TERM_ROWS",
    # pixels on the framebuffer (lib/gfx.aa)
    "__GFX_W", "__GFX_H", "__GFX_BEGIN", "__GFX_END", "__GFX_PSET", "__GFX_PGET",
    "__GFX_RECT", "__GFX_LINE", "__GFX_BLIT", "__GFX_TEXT", "__GFX_MOUSE",
    "__GFX_TARGET", "__GFX_TEXTS",
    # the sound card (lib/sound.aa)
    "__SND_CARD", "__SND_SOUND", "__SND_BEND", "__SND_TONE", "__SND_NOISE", "__SND_PLAY",
    "__SND_VOLUME", "__SND_OFF", "__SND_LEFT",
    # which keys are held down (lib/term.aa)
    "__TERM_KEYDOWN",
    # songs in the background (lib/music.aa), and saving a file (lib/asm.aa)
    "__MUS_PLAY", "__MUS_OFF", "__MUS_POS", "__FS_SAVE",
    # what is in a folder (lib/fs.aa)
    "__FS_DIR",
    # a file's own icon and jingle (lib/badge.aa)
    "__BADGE_OF", "__BADGE_DRAW", "__BADGE_SONG",
    # a part of a file (lib/fs.aa); long sounds, and what is heard (lib/sound.aa)
    "__FS_READ", "__SND_STREAM", "__SND_FEED", "__SND_HEARD",
    # the folder we are in (lib/fs.aa), and the settings (lib/conf.aa)
    "__FS_HERE", "__CONF_LOAD", "__CONF_SAVE", "__CONF_GET", "__CONF_SET", "__CONF_ENT",
    # making, moving, copying and taking away files (lib/fs.aa), and pictures (lib/img.aa)
    "__FS_MKDIR", "__FS_DELETE", "__FS_RENAME", "__FS_COPY", "__FS_FREE", "__FS_TOTAL",
    "__IMG_INFO", "__IMG_DECODE", "__IMG_NEED", "__IMG_W", "__IMG_H", "__IMG_KIND",
    # a page or a file off the web (lib/http.aa), and the program after this one (lib/disk.aa)
    "__WEB_GET", "__WEB_WHY", "__HG_STATUS", "__RUN_NEXT", "__RUN_BACK",
    # the other processor cores (lib/smp.aa)
    "__SMP_CORES", "__SMP_RUN", "__SMP_SHARED",
]
API_SLOT = {n: API_TABLE + 8 * i for i, n in enumerate(API_NAMES)}
MACRO_ALIASES = {"EMIT": "PUTC", "PRINT": "PUTN", "2DUP": "DDUP", "2DROP": "DDROP",
                 "2SWAP": "TSWP"}
# one-character symbols are case-sensitive; all 52 letters are opcodes
MACRO_SYMS = {"?": "GETC",
              "+": "INC", "-": "DEC", "=": "NE", "/": "GE", "^": "LE", "|": "MAX",
              ";": "MIN", ".": "ABS", ",": "DEPTH", "$": "RAND", "&": "NIP",
              "`": "TUCK", "[": "DDUP", "]": "DDROP", "(": "ZERO", ")": "ONE"}
ALL_SYMS = set(SYM_TO_OP) | set(MACRO_SYMS)

# ---------------------------------------------------------------------
# x86-64 templates.  RBX = data stack (TOS at [rbx]), RSP = return stack.
# Rules that keep interrupts safe: never write below RBX before moving
# RBX down, never read a slot after moving RBX above it.
# The bytes live in the BLOBS block below; tools/regen.py rebuilds them
# from this text with nasm, and `CATG64.py selftest` checks they match.
# ---------------------------------------------------------------------
_BIN2 = "mov rax,[rbx]\nadd rbx,8\n{op} [rbx],rax"
_CMP = "mov rax,[rbx]\nadd rbx,8\nxor ecx,ecx\ncmp [rbx],rax\n{cc} cl\nmov [rbx],rcx"
_SHIFT = "mov rcx,[rbx]\nadd rbx,8\n{op} qword [rbx],cl"
_LD = "mov rax,[rbx]\n{ld}\nmov [rbx],rax"
_ST = "mov rax,[rbx]\nmov rcx,[rbx+8]\nadd rbx,16\nmov [rax],{reg}"
_IN = "mov rdx,[rbx]\nxor eax,eax\nin {reg},dx\nmov [rbx],rax"
_OUT = "mov rdx,[rbx]\nmov rax,[rbx+8]\nadd rbx,16\nout dx,{reg}"
TEMPLATE_ASM = {
 "LIT":   "mov rax, strict qword 0\nsub rbx,8\nmov [rbx],rax",
 "DUP":   "mov rax,[rbx]\nsub rbx,8\nmov [rbx],rax",
 "DROP":  "add rbx,8",
 "SWAP":  "mov rax,[rbx]\nmov rcx,[rbx+8]\nmov [rbx],rcx\nmov [rbx+8],rax",
 "OVER":  "mov rax,[rbx+8]\nsub rbx,8\nmov [rbx],rax",
 "ROT":   "mov rax,[rbx+16]\nmov rcx,[rbx+8]\nmov rdx,[rbx]\nmov [rbx+16],rcx\nmov [rbx+8],rdx\nmov [rbx],rax",
 "PICK":  "mov rax,[rbx]\nmov rax,[rbx+rax*8+8]\nmov [rbx],rax",
 "TOR":   "mov rax,[rbx]\nadd rbx,8\npush rax",
 "RFROM": "pop rax\nsub rbx,8\nmov [rbx],rax",
 "ADD":   _BIN2.format(op="add"),
 "SUB":   _BIN2.format(op="sub"),
 "MUL":   "mov rax,[rbx]\nadd rbx,8\nimul rax,[rbx]\nmov [rbx],rax",
 "DIV":   ("mov rcx,[rbx]\nadd rbx,8\nmov rax,[rbx]\ntest rcx,rcx\njz .zero\ncmp rcx,-1\nje .neg\n"
           "cqo\nidiv rcx\njmp .store\n.neg:\nneg rax\njmp .store\n.zero:\nxor eax,eax\n.store:\nmov [rbx],rax"),
 "MOD":   ("mov rcx,[rbx]\nadd rbx,8\nmov rax,[rbx]\nxor edx,edx\ntest rcx,rcx\njz .store\ncmp rcx,-1\n"
           "je .store\ncqo\nidiv rcx\n.store:\nmov [rbx],rdx"),
 "UDIVMOD": ("mov rcx,[rbx]\nmov rax,[rbx+8]\nxor edx,edx\ntest rcx,rcx\njnz .div\nxor eax,eax\njmp .store\n"
             ".div:\ndiv rcx\n.store:\nmov [rbx+8],rdx\nmov [rbx],rax"),
 "NEG":   "neg qword [rbx]",
 "AND":   _BIN2.format(op="and"),
 "OR":    _BIN2.format(op="or"),
 "XOR":   _BIN2.format(op="xor"),
 "INV":   "not qword [rbx]",
 "SHL":   _SHIFT.format(op="shl"),
 "SHR":   _SHIFT.format(op="shr"),
 "SAR":   _SHIFT.format(op="sar"),
 "EQ":    _CMP.format(cc="sete"),
 "LT":    _CMP.format(cc="setl"),
 "GT":    _CMP.format(cc="setg"),
 "ULT":   _CMP.format(cc="setb"),
 "NOT":   "xor ecx,ecx\ncmp qword [rbx],0\nsete cl\nmov [rbx],rcx",
 "JMP":   "mov rax,[rbx]\nadd rbx,8\njmp rax",
 "JZ":    "mov rax,[rbx]\nmov rcx,[rbx+8]\nadd rbx,16\ntest rcx,rcx\njnz .skip\njmp rax\n.skip:",
 "JNZ":   "mov rax,[rbx]\nmov rcx,[rbx+8]\nadd rbx,16\ntest rcx,rcx\njz .skip\njmp rax\n.skip:",
 "CALL":  "mov rax,[rbx]\nadd rbx,8\ncall rax",
 "RET":   "ret",
 "HALT":  "cli\n.l:\nhlt\njmp .l",
 "FETCH":   _LD.format(ld="mov rax,[rax]"),
 "STORE":   _ST.format(reg="rcx"),
 "FETCH8":  _LD.format(ld="movzx eax,byte [rax]"),
 "STORE8":  _ST.format(reg="cl"),
 "FETCH16": _LD.format(ld="movzx eax,word [rax]"),
 "STORE16": _ST.format(reg="cx"),
 "FETCH32": _LD.format(ld="mov eax,[rax]"),
 "STORE32": _ST.format(reg="ecx"),
 "MOVE":  ("mov rcx,[rbx]\nmov rdi,[rbx+8]\nmov rsi,[rbx+16]\nadd rbx,24\ncmp rdi,rsi\njbe .fwd\n"
           "lea rax,[rsi+rcx]\ncmp rdi,rax\njae .fwd\nlea rsi,[rsi+rcx-1]\nlea rdi,[rdi+rcx-1]\n"
           "std\nrep movsb\ncld\njmp .done\n.fwd:\ncld\nrep movsb\n.done:"),
 "FILL":  "mov rax,[rbx]\nmov rcx,[rbx+8]\nmov rdi,[rbx+16]\nadd rbx,24\ncld\nrep stosb",
 "INB":   _IN.format(reg="al"),
 "OUTB":  _OUT.format(reg="al"),
 "INW":   _IN.format(reg="ax"),
 "OUTW":  _OUT.format(reg="ax"),
 "INL":   _IN.format(reg="eax"),
 "OUTL":  _OUT.format(reg="eax"),
 "START": "nop",
 "WAIT":  "hlt",
 "CLI":   "cli",
 "STI":   "sti",
 "INT":   "db 0xCD, 0x00",
 "LIDT":  "mov rax,[rbx]\nadd rbx,8\nlidt [rax]",
 "LGDT":  "mov rax,[rbx]\nadd rbx,8\nlgdt [rax]",
 "LTR":   "mov rax,[rbx]\nadd rbx,8\nltr ax",
 "GETREG": ("mov rcx,[rbx]\n"
            "cmp rcx,0\njne .n2\nmov rax,cr0\njmp .st\n"
            ".n2:\ncmp rcx,2\njne .n3\nmov rax,cr2\njmp .st\n"
            ".n3:\ncmp rcx,3\njne .n4\nmov rax,cr3\njmp .st\n"
            ".n4:\ncmp rcx,4\njne .n8\nmov rax,cr4\njmp .st\n"
            ".n8:\ncmp rcx,8\njne .n16\nmov rax,cr8\njmp .st\n"
            ".n16:\ncmp rcx,16\njne .n17\nmov rax,rsp\njmp .st\n"
            ".n17:\ncmp rcx,17\njne .n18\nlea rax,[rbx+8]\njmp .st\n"
            ".n18:\ncmp rcx,18\njne .n19\npushfq\npop rax\njmp .st\n"
            ".n19:\ncmp rcx,19\njne .zero\nmov ecx,16\n.rdl:\nrdrand rax\njc .st\ndec ecx\njnz .rdl\n"
            ".zero:\nxor eax,eax\n.st:\nmov [rbx],rax"),
 "SETREG": ("mov rcx,[rbx]\nmov rax,[rbx+8]\nadd rbx,16\n"
            "cmp rcx,0\njne .n2\nmov cr0,rax\njmp .done\n"
            ".n2:\ncmp rcx,2\njne .n3\nmov cr2,rax\njmp .done\n"
            ".n3:\ncmp rcx,3\njne .n4\nmov cr3,rax\njmp .done\n"
            ".n4:\ncmp rcx,4\njne .n8\nmov cr4,rax\njmp .done\n"
            ".n8:\ncmp rcx,8\njne .n16\nmov cr8,rax\njmp .done\n"
            ".n16:\ncmp rcx,16\njne .n17\nmov rsp,rax\njmp .done\n"
            ".n17:\ncmp rcx,17\njne .n18\nmov rbx,rax\njmp .done\n"
            ".n18:\ncmp rcx,18\njne .done\npush rax\npopfq\n.done:"),
 "RDMSR": "mov rcx,[rbx]\nrdmsr\nshl rdx,32\nor rax,rdx\nmov [rbx],rax",
 "WRMSR": "mov rcx,[rbx]\nmov rax,[rbx+8]\nadd rbx,16\nmov rdx,rax\nshr rdx,32\nwrmsr",
 "CPUID": ("pushfq\ncli\nmov rsi,rbx\nmov rax,[rsi+8]\nmov rcx,[rsi]\ncpuid\nmov rdi,rbx\nmov rbx,rsi\n"
           "popfq\nsub rbx,16\nmov [rbx+24],rax\nmov [rbx+16],rdi\nmov [rbx+8],rcx\nmov [rbx],rdx"),
 "CTXSW": ("mov rsi,[rbx]\nmov rdi,[rbx+8]\nadd rbx,16\nmov [rdi],rsp\nmov [rdi+8],rbx\n"
           "mov rsp,[rsi]\nmov rbx,[rsi+8]"),
}
IMM_OFFSET = {"LIT": 2, "INT": 1}

# >>> BLOBS (generated by tools/regen.py -- do not edit by hand)
TEMPLATE_HEX = {
    "LIT": "48b800000000000000004883eb08488903",
    "DUP": "488b034883eb08488903",
    "DROP": "4883c308",
    "SWAP": "488b03488b4b0848890b48894308",
    "OVER": "488b43084883eb08488903",
    "ROT": "488b4310488b4b08488b1348894b1048895308488903",
    "PICK": "488b03488b44c308488903",
    "TOR": "488b034883c30850",
    "RFROM": "584883eb08488903",
    "ADD": "488b034883c308480103",
    "SUB": "488b034883c308482903",
    "MUL": "488b034883c308480faf03488903",
    "DIV": "488b0b4883c308488b034885c974124883f9ff7407489948f7f9eb0748f7d8eb0231c0488903",
    "MOD": "488b0b4883c308488b0331d24885c9740b4883f9ff7405489948f7f9488913",
    "UDIVMOD": "488b0b488b430831d24885c9750431c0eb0348f7f148895308488903",
    "NEG": "48f71b",
    "AND": "488b034883c308482103",
    "OR": "488b034883c308480903",
    "XOR": "488b034883c308483103",
    "INV": "48f713",
    "SHL": "488b0b4883c30848d323",
    "SHR": "488b0b4883c30848d32b",
    "SAR": "488b0b4883c30848d33b",
    "EQ": "488b034883c30831c94839030f94c148890b",
    "LT": "488b034883c30831c94839030f9cc148890b",
    "GT": "488b034883c30831c94839030f9fc148890b",
    "ULT": "488b034883c30831c94839030f92c148890b",
    "NOT": "31c948833b000f94c148890b",
    "JMP": "488b034883c308ffe0",
    "JZ": "488b03488b4b084883c3104885c97502ffe0",
    "JNZ": "488b03488b4b084883c3104885c97402ffe0",
    "CALL": "488b034883c308ffd0",
    "RET": "c3",
    "HALT": "faf4ebfd",
    "FETCH": "488b03488b00488903",
    "STORE": "488b03488b4b084883c310488908",
    "FETCH8": "488b030fb600488903",
    "STORE8": "488b03488b4b084883c3108808",
    "FETCH16": "488b030fb700488903",
    "STORE16": "488b03488b4b084883c310668908",
    "FETCH32": "488b038b00488903",
    "STORE32": "488b03488b4b084883c3108908",
    "MOVE": "488b0b488b7b08488b73104883c3184839f77619488d040e4839c77310488d740eff488d7c0ffffdf3a4fceb03fcf3a4",
    "FILL": "488b03488b4b08488b7b104883c318fcf3aa",
    "INB": "488b1331c0ec488903",
    "OUTB": "488b13488b43084883c310ee",
    "INW": "488b1331c066ed488903",
    "OUTW": "488b13488b43084883c31066ef",
    "INL": "488b1331c0ed488903",
    "OUTL": "488b13488b43084883c310ef",
    "START": "90",
    "WAIT": "f4",
    "CLI": "fa",
    "STI": "fb",
    "INT": "cd00",
    "LIDT": "488b034883c3080f0118",
    "LGDT": "488b034883c3080f0110",
    "LTR": "488b034883c3080f00d8",
    "GETREG": "488b0b4883f90075050f20c0eb654883f90275050f20d0eb5a4883f90375050f20d8eb4f4883f90475050f20e0eb444883f9087506440f20c0eb384883f91075054889e0eb2d4883f9117506488d4308eb214883f91275049c58eb174883f913750fb910000000480fc7f07206ffc975f631c0488903",
    "SETREG": "488b0b488b43084883c3104883f90075050f22c0eb4b4883f90275050f22d0eb404883f90375050f22d8eb354883f90475050f22e0eb2a4883f9087506440f22c0eb1e4883f91075054889c4eb134883f91175054889c3eb084883f9127502509d",
    "RDMSR": "488b0b0f3248c1e2204809d0488903",
    "WRMSR": "488b0b488b43084883c3104889c248c1ea200f30",
    "CPUID": "9cfa4889de488b4608488b0e0fa24889df4889f39d4883eb104889431848897b1048894b08488913",
    "CTXSW": "488b33488b7b084883c31048892748895f08488b26488b5e08",
}
RUNTIME_B85 = (
    "c-rmQjdxS!0mtztNt32fnotn&Wq4&3!A)!s>noK2wP6z}g_QCl0@4czwk%B)x5o97R*Bs@hPpX79"
    "kJ>h>gYD6EnrElHZo<r38Ls$6uOk4Q(%I;WzX{q<frHC57^o1b54`zlY5hUzc;x_lSIE&;%noiE8"
    "4iXG1|C&lc+hQ)d+Fw^vXfP8nM(gd4ucS8`pXtk=#1KH_JHXT^sOz*>3WeM7+WJsH1MD2%Q*vpQU"
    "B2Xqq4Fv`r6M+U5q=k4xR5y1y%$nw`y=9t<4pd09l}2S?bvL6dD!Ff{0%plI*1nrwP7(Y)TS)^sH"
    "sV{$_SLi=y^=Y(_0gN|4Bj0+E%8BAoyY~{gR5wpz<nuXlqXsFN|6#l8$W@L8IwexsEdGPG(D|e{b"
    "%;3sBE8mPBu-W&khiw=#C)n8G+Sg(-%e``bW3M_AgOj$|!H{iEP)p``gNf(WqaP9v3eh$u_)=Zep"
    "S3<`W2V^ZOdL6REOC0gds=b9=$o_!i>sGtzKVGZv<jcE%BK!wt}qLe=*o2Buy$pd#Q);(uGL%QRj"
    "uP0eT+$6uei#jx0q759DiLd(j0Xcn$%IyUHdi*o9k1(MT-leZzyq3nyR-Bma7cYV?_g1-_{F!L-j"
    "FgLEz$HdP9+YnBKQ2+n-SsiVfE5_xY`%Gn#L6cw~k(X0us^Xffq&z2Ly=7t8@$wmI)?_i8=Tw?=Q"
    "WTlJVN+p6|2{)~thm`^q*yCdC~tG(DPoUJ1N=!<d<;k0OSN907a<YQvjEMqZoYL*gA25XkNLTncK"
    "dP_(?T&u9_VXH15S`(p|{o^AJ(~zfEI81|{SRs#te5xEn_d2vLJ@l657}}+`)(R1IjMDqbXHq!w9"
    "a>cHhhsA|dg$2|c5$k0z>1#unTWMUz5JgNP1_9J@v6;IqmR{_J~ZU^y9~KiQ>X1cLwx<@apL6Zqf"
    "Q>HT4;*db{Xmgz1uL0Z@l{Zt5<(^IA@oUdiC!%)KQ3RGwP%Mt3xO9<>{6$nsylRJRvuov%}Ea_h-"
    "f1MP!FD!iL?6>L%NVM&d1XzmD2MxhMX7xwNU<&?9mmn+_YDw!Ma>?SPR!RhRRm*lPq1Chm28dh^H"
    "~M)h2*iMu&o-L0Fp>#m(@tGf*S_!sJQOSxdT^q1c_>B5QjPpn3VF#XpvPi|yw!d{ek68qS8%;<Ua"
    "v_9n|o)>x0vrY1VC&WglXx!J>k#`ny?Nd0V&(Pa@%zB%8^7MwnE@Pp7^f^5&Cmp&gsy8{UdXpyq@"
    "~ol4%o^dS+au1sjP#hbY+TW(7BP9NGjw9IqkfZUD9CX}oX*Cs1r6DuPIKt1q@(U(5zcwvD08ey-7"
    "UApB-eLD=E%DQ_O21RdB!b9U|S?N_hwsWO`tO}P)@RH0<YB;UX-f^Ua2j-B-a*L*D&OL!+2YaZ84"
    "{|7AR3Kl*}6JpqypN*+9&kxq8!Jbpl*!m9K80M~3IBg2ZKp+W(Az-6+he5f;BAW>b#YlzJv4)$TQ"
    "Rb)0|eQ6v4v?o3~##`(9cyXRF_R{2wJT>eEB+L8)iWyR9;V*jGW)!O(H?=@wUv_<o(waO~3VD#1V"
    "7yGrPRh0|1d#e^yjMOGpYGsRk{=mGY<EoZxf$9p)|G=^eZL)kk-!<OKC6!h8S8Bsk_Zu;i`;<(|i"
    "znBmu2*kMT^~7jeR7?+QY>3>eqFsqKK1xil9gSJ@lERd-6+Ihaaul+PI+3(v(gnk>UnXq>h!cN3#"
    "IPp+Tsa+u7@-ASh3kI-w%p2M5CuY?$pD@Hgz2?w#SOI)ta7Ar_&RPIg{<iSL)GxoetBbSIm`<)7-"
    "yX>#pry(_P!Fbzd$ohs*b(+U5+*&6u0i9J8dHMbta0DY;#JK&)Dobeuo*t1#{nixhf}$=lzNLt4F"
    "c_8g$qv)A)3ZBc%M&QM-Yt9QztXK9=AV|1o+-8rvXwaBjQ=khG&1zg@oc^chUc>=8tSkGv>pK>0Z"
    "qdbt0?@-R5o#@X=uiqd2IqBuO=%)vupB{*Q-v0vhbNL|j(-)$j9*lnaBJ|T2qo2M6{q&{i=k~vae"
    "tHP{x&CG7r#1BVOZ#&4(?iiue;fUD9{TAk&`%FTKYb<o>EY<7N1&g+3jOqV&`*CC{q)u7r$?fnz6"
    "SktKKirMcA=jhg?{>4^wXo!PhW?Ax&Zz3_2{Q>KtFvW`stg{Pv4Aw`WE!lW6)0*qMyDM{q$J$_f6"
    "Z4etI1G>G9~NC!n7$LO*>Q`srfy(;oEG6VXq95B>D_(NEuwetHu6={wL*Pewmog8n{fPeDIjihg="
    "3`sr!tr@iQ>%g|3xM?YPTetHJ_>6z%KXQ7{-jeh!0^wV?DPv3=pdM^62(w>KYdOrH;yU|ZCKtEl9"
    "ep*LAy%7EMBJ|UX(NEuletHS|>80qW??pddiGI2Y{q!>Q+tdC5`e`5f>1y=Te)Q7;^wamDpS~ac^"
    "m6pm51^m^A^Pbbp`WfnKOICr{UG}3AETeHMSo`62Kwn0=%+*Ir|Zy9*Q1|)2>tZK=%-hrpAMs+eg"
    "yq=1N!Nopr8IJ`sqgW(?3H$y$b!dw119%dNum#N6}9|hJN~S^wYmUKmAMe(@&tE{uTP^C(%#;8vX"
    "Qd&`&>we)?(j)4xSOy$1c(v?J)JpFuy}gns&2^wZCwpMD<w^zYD5zkq)F_vokBqMv>d{q#%dr(Z@"
    "t{Ri~Z>(Ea(qdz0<Kcb)h6Z+{tqn}=ne)=!yr(Z!o{VMwD7WC7t=%+WJpWcXmdK3ET*U(S5p`YH2"
    "emaVNOWN(|r(Z`u-GP4k4fNA*qMz<WKOI9q{TBM^E$FBJihlZS^waO4pWcdo`fuo`x1pcjj(&66J"
    "J3(>L_fU?{q(!&r+1^D-h+PnJ@nIi(NDjRe)<FS)BDg*e~5niBlOdMM?d`!^wVAFH>JHF{q)D^r$"
    "0eIeE|LRLG;tz=%@dQemahRx(EIAA@tJ;^wWpYPk)Mj`ZM&?|3W|gIr>G~U!b2pf`0la`srinr~i"
    "$9`b+fF$I(xpkkiEd@1%zGSIP_NlgiWSQ_98kY31wbGs;)eXO%Cc)h`-}%yV{6cbB=n?rH9+?o#&"
    "@cZqj;S?QFiC8s?N6Y`dO8nWM1KWKRBxA?E}gc43q_-?x=Y)S4YpEYCVoV)IHm%C@UXS!#(XS?ro"
    "&vD=73BBR;Z1aRpXud)6GQavgc{$vd(X4f^k$+ku<_RC%ENc6Twh!bHiK~xtPlI>4yH)+j5Lci4Z"
    "HLtY9~L~W{xxy8sxRnq^<Q1v5w)x=wQMDqssGs9PN-$-yOKlOdG2=gO{(pzx_xMBL-unE)K}i-es"
    "T59q`6NVUx+^XESXflsAtC2_tV6&j)}=Fw}-cQ+V`71;q9JX@lcoJk=hLT;T~5%XiTc#68NZN{bW"
    "6y=?TTmB~waU*F0nr`i3)>!!KxojO3QUadixx`i2vh&t}dj?@0ZOr4^NrFDjWfaq=CS(27b+<z?x"
    "_5_vhkbd<cDFjda;U8AlYeO<xzH{9qRH-19VZK8Mdj^5EbdPnc*9lfJ>^p5}2@gI+eEus"
)
RUNTIME_SHA256 = "7ef8c073e271d8c1f862ac730a8e4a536568126d93ab2db6064a4e0fca3a4442"
# <<< BLOBS

TEMPLATES = {k: bytes.fromhex(v) for k, v in TEMPLATE_HEX.items()}
OP_SIZE = {k: len(v) for k, v in TEMPLATES.items()}

def runtime_bytes():
    if not RUNTIME_B85: raise CATGError("runtime blob missing: run tools/regen.py")
    raw = zlib.decompress(base64.b85decode(RUNTIME_B85))
    if hashlib.sha256(raw).hexdigest() != RUNTIME_SHA256: raise CATGError("runtime blob corrupt")
    return raw

# ---------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------
class CATGError(Exception): pass
_seen = set()
def warn(msg):
    key = msg[:60]
    if key in _seen: return
    _seen.add(key); print("warning: " + msg, file=sys.stderr)

# ---------------------------------------------------------------------
# tokenizer
# ---------------------------------------------------------------------
@dataclass
class Token:
    kind: str           # NUM STR SADDR LABEL DIR WORD SYM
    value: object
    file: str
    line: int
    col: int
    def where(self): return f"{self.file}:{self.line}:{self.col}"

ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'", "e": "\x1b", "b": "\b"}
WORD_START = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")
WORD_CHARS = WORD_START | set("0123456789")

def tokenize(src, filename="<input>"):
    toks, i, n, line, lstart = [], 0, len(src), 1, 0
    def err(msg): raise CATGError(f"{filename}:{line}:{i-lstart+1}: {msg}")
    def read_escape(j):
        c = src[j]
        if c == "x":
            h = src[j+1:j+3]
            try: return chr(int(h, 16)), j + 3
            except ValueError: err("bad \\x escape")
        if c in ESCAPES: return ESCAPES[c], j + 1
        err(f"unknown escape \\{c}")
    while i < n:
        ch = src[i]; col = i - lstart + 1
        if ch == "\n": line += 1; i += 1; lstart = i; continue
        if ch in " \t\r\f": i += 1; continue
        if ch == "#":
            while i < n and src[i] != "\n": i += 1
            continue
        if ch == '"' or (ch == "&" and i + 1 < n and src[i+1] == '"'):
            kind = "SADDR" if ch == "&" else "STR"
            i += 2 if ch == "&" else 1
            buf = []
            while True:
                if i >= n or src[i] == "\n": err("unterminated string")
                c = src[i]
                if c == '"': i += 1; break
                if c == "\\":
                    if i + 1 >= n: err("unterminated string")
                    e, i = read_escape(i + 1); buf.append(e); continue
                buf.append(c); i += 1
            toks.append(Token(kind, "".join(buf), filename, line, col)); continue
        if ch == "'" :
            # 'c' or '\n' is a character literal; a lone ' is PICK
            if i + 2 < n and src[i+1] != "\\" and src[i+2] == "'" and src[i+1] != "\n":
                toks.append(Token("NUM", ord(src[i+1]), filename, line, col)); i += 3; continue
            if i + 1 < n and src[i+1] == "\\":
                e, j = read_escape(i + 2)
                if j < n and src[j] == "'":
                    toks.append(Token("NUM", ord(e), filename, line, col)); i = j + 1; continue
            toks.append(Token("SYM", "'", filename, line, col)); i += 1; continue
        if ch == ":" and i + 1 < n and src[i+1] in WORD_CHARS:
            j = i + 1
            while j < n and src[j] in WORD_CHARS: j += 1
            toks.append(Token("LABEL", src[i+1:j].upper(), filename, line, col)); i = j; continue
        if ch == "." and i + 1 < n and src[i+1].isalpha():
            j = i + 1
            while j < n and src[j] in WORD_CHARS: j += 1
            toks.append(Token("DIR", src[i+1:j].lower(), filename, line, col)); i = j; continue
        if ch.isdigit() or (ch == "-" and i + 1 < n and src[i+1].isdigit()):
            j = i + 1
            while j < n and (src[j] in WORD_CHARS): j += 1
            text = src[i:j]
            try:
                neg = text.startswith("-"); body = text[1:] if neg else text
                lb = body.lower()
                if lb.startswith("0x"): v = int(body[2:], 16)
                elif lb.startswith("0b"): v = int(body[2:], 2)
                else: v = int(body, 10)
            except ValueError: err(f"bad number {text!r}")
            toks.append(Token("NUM", -v if neg else v, filename, line, col)); i = j; continue
        if ch in WORD_START:
            j = i
            while j < n and src[j] in WORD_CHARS: j += 1
            word = src[i:j]
            if len(word) == 1 and word in ALL_SYMS:        # case-sensitive: d is LIDT, D is DUP
                toks.append(Token("SYM", word, filename, line, col))
            elif len(word) == 1 and word == "_":
                toks.append(Token("SYM", "_", filename, line, col))
            else:
                toks.append(Token("WORD", word.upper(), filename, line, col))
            i = j; continue
        if ch in ALL_SYMS:
            toks.append(Token("SYM", ch, filename, line, col)); i += 1; continue
        err(f"unexpected character {ch!r}")
    return toks

# ---------------------------------------------------------------------
# program items
# ---------------------------------------------------------------------
@dataclass
class Item:
    kind: str                       # op data zero align addr
    name: str = ""                  # opcode name (kind == op)
    imm: Optional[int] = None       # immediate value (LIT / INT)
    ref: Optional[str] = None       # unresolved name (op immediate or addr)
    target: Optional[int] = None    # resolved item index (relocation)
    data: bytes = b""
    n: int = 0
    where: str = ""

def op(name, imm=None, ref=None, where="", target=None):
    return Item("op", name=name, imm=imm, ref=ref, where=where, target=target)

class Program:
    def __init__(self):
        self.items: list[Item] = []
        self.labels: dict[str, int] = {}
        self.consts: dict[str, int] = dict(PREDEFINED)
        self.macros: dict[str, list] = {}
        self.strings: dict[str, str] = {}
        self.included: set = set()
        self.builtins: list = []            # (name, path) from .builtin
        self.video = (0, 0)                 # from .video

RESERVED = set(OP_NAMES) | set(OP_ALIASES) | set(MACROS) | set(MACRO_ALIASES)

class Stream:
    """Token source with include / macro expansion stacks."""
    def __init__(self): self.stack = []
    def push(self, toks, tag=None): self.stack.append([toks, 0, tag])
    def tags(self): return [s[2] for s in self.stack if s[2]]
    def next(self):
        while self.stack:
            toks, i, _ = self.stack[-1]
            if i < len(toks):
                self.stack[-1][1] += 1; return toks[i]
            self.stack.pop()
        return None
    def peek(self):
        for s in reversed(self.stack):
            if s[1] < len(s[0]): return s[0][s[1]]
        return None

_macro_cache = {}
def macro_tokens(name):
    if name not in _macro_cache:
        _macro_cache[name] = tokenize(MACROS[name], f"<macro {name}>")
    return _macro_cache[name]

def int_range(v, bits, tok):
    lo, hi = -(1 << (bits - 1)), (1 << bits) - 1
    if not lo <= v <= hi: raise CATGError(f"{tok.where()}: {v} does not fit in {bits} bits")
    return v & ((1 << bits) - 1)

class Assembler:
    def __init__(self, prog: Program): self.p = prog; self.s = Stream()

    def where(self, t): return t.where()

    def include(self, path, tok=None):
        real = os.path.realpath(path)
        if real in self.p.included: return
        if not os.path.exists(path):
            raise CATGError(f"{tok.where() if tok else path}: cannot find include {path}")
        self.p.included.add(real)
        self.s.push(tokenize(open(path, encoding="utf-8").read(), os.path.relpath(path)), tag=("file", real))

    def line_args(self, t):
        args = []
        while True:
            nx = self.s.peek()
            if nx is None or nx.file != t.file or nx.line != t.line or nx.kind in ("DIR", "LABEL"): return args
            args.append(self.s.next())

    def value_of(self, t, allow_ref=False):
        if t.kind == "NUM": return t.value
        if t.kind == "WORD":
            if t.value in self.p.consts: return self.p.consts[t.value]
            if allow_ref: return None
            raise CATGError(f"{t.where()}: {t.value} is not a constant")
        raise CATGError(f"{t.where()}: expected a number, got {t.value!r}")

    def define(self, name, t):
        if name in RESERVED or len(name) == 1 and name in ALL_SYMS:
            raise CATGError(f"{t.where()}: {name} is an opcode or macro name")
        if name in self.p.labels or name in self.p.consts or name in self.p.macros:
            raise CATGError(f"{t.where()}: {name} is already defined")

    def string_label(self, text):
        if text not in self.p.strings: self.p.strings[text] = f"__STR{len(self.p.strings)}"
        return self.p.strings[text]

    def run(self):
        p, s = self.p, self.s
        while True:
            t = s.next()
            if t is None: return
            w = t.where()
            if t.kind == "LABEL":
                self.define(t.value, t); p.labels[t.value] = len(p.items); continue
            if t.kind == "NUM":
                p.items.append(op("LIT", imm=t.value, where=w)); continue
            if t.kind == "STR":
                p.items += [op("LIT", ref=self.string_label(t.value), where=w),
                            op("LIT", ref="__PUTS", where=w), op("CALL", where=w)]; continue
            if t.kind == "SADDR":
                p.items.append(op("LIT", ref=self.string_label(t.value), where=w)); continue
            if t.kind == "DIR":
                self.directive(t); continue
            # WORD or SYM
            v = t.value
            name = None
            if t.kind == "SYM":
                if v in SYM_TO_OP: name = SYM_TO_OP[v]
                else: self.expand(MACRO_SYMS[v], t); continue
            else:
                if v in OP_BY_NAME: name = v
                elif v in OP_ALIASES: name = OP_ALIASES[v]
                elif v in MACROS or v in MACRO_ALIASES: self.expand(MACRO_ALIASES.get(v, v), t); continue
                elif v in p.macros:
                    if len(s.stack) > 200: raise CATGError(f"{w}: macro {v} nests too deeply")
                    s.push(p.macros[v], tag=("macro", v)); continue
                else:
                    if v in p.consts: p.items.append(op("LIT", imm=p.consts[v], where=w))
                    else: p.items.append(op("LIT", ref=v, where=w))
                    continue
            if HAS_IMM[name]:
                a = s.next()
                if a is None: raise CATGError(f"{w}: {name} needs an operand")
                if a.kind == "NUM": p.items.append(op(name, imm=a.value, where=w))
                elif a.kind == "WORD" and a.value not in RESERVED:
                    if a.value in p.consts: p.items.append(op(name, imm=p.consts[a.value], where=w))
                    elif name == "LIT": p.items.append(op(name, ref=a.value, where=w))
                    else: raise CATGError(f"{a.where()}: INT needs a number or constant")
                elif a.kind == "SADDR" and name == "LIT":
                    p.items.append(op("LIT", ref=self.string_label(a.value), where=w))
                else: raise CATGError(f"{a.where()}: {name} needs a number or name, got {a.value!r}")
                if name == "INT":
                    iv = p.items[-1].imm
                    if not 0 <= iv <= 255: raise CATGError(f"{w}: INT vector must be 0..255")
            else:
                p.items.append(op(name, where=w))

    def expand(self, macro, t):
        if len(self.s.stack) > 200: raise CATGError(f"{t.where()}: macros nest too deeply")
        toks = [Token(x.kind, x.value, t.file, t.line, t.col) for x in macro_tokens(macro)]
        self.s.push(toks, tag=("macro", macro))

    def directive(self, t):
        p, d, w = self.p, t.value, t.where()
        if d == "include":
            args = self.line_args(t)
            if len(args) != 1 or args[0].kind != "STR": raise CATGError(f"{w}: .include \"file\"")
            name = args[0].value
            base = os.path.dirname(os.path.abspath(t.file)) if not t.file.startswith("<") else os.getcwd()
            for cand in (os.path.join(base, name), os.path.join(LIB_DIR, name)):
                if os.path.exists(cand): self.include(cand, t); return
            raise CATGError(f"{w}: cannot find include {name}")
        if d == "const":
            args = self.line_args(t)
            if len(args) == 2 and args[0].kind == "SYM":
                raise CATGError(f"{w}: {args[0].value} is an opcode symbol; constant names need 2+ characters")
            if len(args) != 2 or args[0].kind != "WORD": raise CATGError(f"{w}: .const NAME value")
            self.define(args[0].value, args[0])
            p.consts[args[0].value] = self.value_of(args[1]); return
        if d in ("byte", "word", "dword"):
            bits = {"byte": 8, "word": 16, "dword": 32}[d]
            out = bytearray()
            for a in self.line_args(t):
                if a.kind == "STR":
                    if bits != 8: raise CATGError(f"{a.where()}: strings only in .byte")
                    out += latin1(a.value, a)
                else: out += int_range(self.value_of(a), bits, a).to_bytes(bits // 8, "little")
            if not out: raise CATGError(f"{w}: .{d} needs values")
            p.items.append(Item("data", data=bytes(out), where=w)); return
        if d == "quad":
            args = self.line_args(t)
            if not args: raise CATGError(f"{w}: .quad needs values")
            for a in args:
                v = self.value_of(a, allow_ref=True)
                if v is None: p.items.append(Item("addr", ref=a.value, where=a.where()))
                else: p.items.append(Item("data", data=int_range(v, 64, a).to_bytes(8, "little"), where=w))
            return
        if d in ("string", "ascii"):
            args = self.line_args(t)
            if len(args) != 1 or args[0].kind != "STR": raise CATGError(f"{w}: .{d} \"text\"")
            p.items.append(Item("data", data=latin1(args[0].value, args[0]) + (b"\0" if d == "string" else b""), where=w))
            return
        if d in ("zero", "align"):
            args = self.line_args(t)
            if len(args) != 1: raise CATGError(f"{w}: .{d} n")
            v = self.value_of(args[0])
            if v < 0 or (d == "align" and v == 0): raise CATGError(f"{w}: bad .{d} {v}")
            p.items.append(Item(d, n=v, where=w)); return
        if d == "macro":
            args = self.line_args(t)
            if len(args) != 1 or args[0].kind != "WORD":
                raise CATGError(f"{w}: write .macro NAME alone on its line, the body on the next lines, then .endm")
            name = args[0].value; self.define(name, args[0])
            body = []
            while True:
                x = self.s.next()
                if x is None: raise CATGError(f"{w}: .macro {name} has no .endm")
                if x.kind == "DIR" and x.value == "endm": break
                if x.kind == "LABEL": raise CATGError(f"{x.where()}: labels are not allowed inside macros")
                if x.kind == "DIR" and x.value == "macro": raise CATGError(f"{x.where()}: nested .macro")
                body.append(x)
            p.macros[name] = body; return
        if d == "endm": raise CATGError(f"{w}: .endm without .macro")
        if d in ("builtin", "incbin"):
            args = self.line_args(t)
            if not args or args[0].kind != "STR" or len(args) > 2 or (len(args) == 2 and args[1].kind not in ("STR", "WORD")):
                raise CATGError(f'{w}: .{d} "file"' + (" [name]" if d == "builtin" else ""))
            base = os.path.dirname(os.path.abspath(t.file)) if not t.file.startswith("<") else os.getcwd()
            path = os.path.normpath(os.path.join(base, args[0].value))
            if not os.path.exists(path) and os.path.exists(os.path.join(LIB_DIR, args[0].value)):
                path = os.path.join(LIB_DIR, args[0].value)
            if not os.path.exists(path): raise CATGError(f"{w}: cannot find {args[0].value}")
            if d == "incbin":
                if len(args) != 1: raise CATGError(f'{w}: .incbin "file"')
                p.items.append(Item("data", data=open(path, "rb").read(), where=w)); return
            name = args[1].value if len(args) == 2 else os.path.splitext(os.path.basename(path))[0]
            p.builtins.append((name, path, w)); return
        if d == "video":
            args = self.line_args(t)
            if len(args) != 2: raise CATGError(f"{w}: .video WIDTH HEIGHT")
            p.video = (self.value_of(args[0]), self.value_of(args[1])); return
        raise CATGError(f"{w}: unknown directive .{d}")

def latin1(text, tok):
    try: return text.encode("latin-1")
    except UnicodeEncodeError: raise CATGError(f"{tok.where()}: only characters 0-255 allowed in strings")

def resolve(prog: Program):
    missing = {}
    for it in prog.items:
        if it.ref is None: continue
        if it.ref in prog.consts:
            if it.kind == "addr":
                it.kind, it.data, it.ref = "data", (prog.consts[it.ref] & M64).to_bytes(8, "little"), None
            else: it.imm, it.ref = prog.consts[it.ref], None
        elif it.ref in prog.labels:
            it.target, it.ref = prog.labels[it.ref], None
        else: missing.setdefault(it.ref, it.where)
    return missing

LIB_FILES = ["std.aa", "disk.aa", "fs.aa", "gatc.aa", "gatcfs.aa", "gatchex.aa", "term.aa", "gfx.aa", "sound.aa", "music.aa", "badge.aa", "task.aa", "edit.aa",
             "asm.aa", "asmtab.aa", "mon.aa", "crypto.aa", "x509.aa", "roots.aa", "tls.aa", "net.aa", "gatcnet.aa", "http.aa", "webcache.aa", "netmany.aa", "cookie.aa", "webserve.aa", "duo.aa", "dom.aa", "float.aa", "js.aa", "jsparse.aa", "jslib.aa", "jsnet.aa", "jsco.aa", "jsjit.aa", "jsrx.aa", "jsdom.aa", "img.aa", "svg.aa", "webp.aa", "css.aa", "browse.aa", "brbox.aa", "brform.aa", "brimg.aa", "brpic.aa", "brahead.aa", "brmore.aa", "conf.aa", "gui.aa", "saver.aa", "shot.aa", "tips.aa", "hv.aa", "pci.aa", "hda.aa", "ahci.aa", "usb.aa", "smp.aa"]   # auto-included, in this order
_lib_label_cache = {}

def lib_labels(fname):
    """the __NAMES a library file defines"""
    path = os.path.join(LIB_DIR, fname)
    if path not in _lib_label_cache:
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        _lib_label_cache[path] = set(re.findall(r"(?:^|\s):(__[A-Za-z0-9_]+)", text))
    return _lib_label_cache[path]

def appify(prog: Program):
    """program mode: kernel routines are called through API_TABLE and HALT
    ends the program.  Labels move with the items they point at."""
    new, remap = [], []
    for it in prog.items:
        remap.append(len(new))
        w = it.where
        if it.kind == "op" and it.name == "HALT":
            new += [op("LIT", imm=API_SLOT["__EXIT"], where=w), op("FETCH", where=w), op("CALL", where=w)]
        elif it.ref in API_SLOT and it.ref not in prog.labels and it.ref not in prog.consts:
            if it.kind != "op":
                raise CATGError(f"{w}: a disk program can't store the address of the kernel's {it.ref} (.quad); "
                                f"call it instead")
            new += [op("LIT", imm=API_SLOT[it.ref], where=w), op("FETCH", where=w)]
        else: new.append(it)
    remap.append(len(new))
    for it in new:
        if it.target is not None: it.target = remap[it.target]
    prog.labels = {k: remap[v] for k, v in prog.labels.items()}
    prog.items = new

def assemble(text, filename="<input>", prefix_items=None, app=False):
    """Assemble .aa source.  Files in lib/ are added when something needs
    them.  app=True: a program for the disk (see appify, lib/disk.aa)."""
    def attempt(libs):
        prog = Program(); a = Assembler(prog)
        if prefix_items: prog.items.extend(prefix_items)
        if filename != "<input>" and os.path.exists(filename): prog.included.add(os.path.realpath(filename))
        a.s.push(tokenize(text, filename)); a.run()
        if app:
            prog.items.append(op("HALT", where="<program end>"))     # falling off the end exits
            appify(prog)
        paths = [os.path.join(LIB_DIR, l) for l in libs]
        if any(os.path.realpath(q) not in prog.included for q in paths):
            prog.items.append(op("HALT", where="<std guard>"))
        for q in paths:
            if not os.path.exists(q): raise CATGError(f"library not found: {q}")
            a.include(q); a.run()
        if "disk.aa" in libs:                                         # the table __APP_RUN publishes
            if "__API_TAB" in prog.labels: raise CATGError("__API_TAB is reserved")
            prog.items.append(Item("align", n=8, where="<api>"))
            prog.labels["__API_TAB"] = len(prog.items)
            for n in API_NAMES:
                if n in prog.labels: prog.items.append(Item("addr", ref=n, where="<api>"))
                else: prog.items.append(Item("data", data=bytes(8), where="<api>"))
            prog.labels["__API_END"] = len(prog.items)
        for s_text, label in list(prog.strings.items()):
            prog.labels[label] = len(prog.items)
            prog.items.append(Item("data", data=latin1(s_text, Token("STR", "", "<string>", 0, 0)) + b"\0", where="<string>"))
        return prog, resolve(prog)
    libs = []
    prog, missing = attempt(libs)
    while missing and not app:
        add = [l for l in LIB_FILES if l not in libs and lib_labels(l) & set(missing)]
        if not add: break
        libs = [l for l in LIB_FILES if l in libs or l in add]
        prog, missing = attempt(libs)
    if missing:
        k, w = next(iter(missing.items()))
        more = f" (and {len(missing)-1} more)" if len(missing) > 1 else ""
        if app and k.startswith("__"):
            raise CATGError(f"{w}: {k} is not one of the kernel routines a disk program can use{more}")
        raise CATGError(f"{w}: unknown name {k}{more}")
    if not prog.items: prog.items.append(op("HALT"))
    return prog

# ---------------------------------------------------------------------
# layout + native code
# ---------------------------------------------------------------------
def layout(items, base=PROGRAM_BASE):
    addrs, a = [], base
    for it in items:
        addrs.append(a)
        if it.kind == "op": a += OP_SIZE[it.name]
        elif it.kind == "data": a += len(it.data)
        elif it.kind == "zero": a += it.n
        elif it.kind == "align": a += (-a) % it.n
        elif it.kind == "addr": a += 8
        else: raise CATGError(f"bad item kind {it.kind}")
    addrs.append(a)
    return addrs

def item_value(it, addrs):
    if it.target is not None: return addrs[it.target]
    return it.imm or 0

def codegen(items, base=PROGRAM_BASE):
    if not TEMPLATES: raise CATGError("templates missing: run tools/regen.py")
    addrs = layout(items, base)
    out = bytearray()
    for it, a in zip(items, addrs):
        assert len(out) == a - base
        if it.kind == "op":
            code = bytearray(TEMPLATES[it.name])
            if it.name == "LIT":
                code[2:10] = (item_value(it, addrs) & M64).to_bytes(8, "little")
            elif it.name == "INT":
                code[1] = item_value(it, addrs) & 0xFF
            out += code
        elif it.kind == "data": out += it.data
        elif it.kind == "zero": out += bytes(it.n)
        elif it.kind == "align": out += bytes((-a) % it.n)
        elif it.kind == "addr": out += addrs[it.target].to_bytes(8, "little")
    return bytes(out), addrs

def build_bundle(builtins):
    """built-in programs (app mode), loaded right after the kernel; the
    boot loader leaves their address at BUNDLE_PTR.
    64-byte header "CATG64BN", u32 count, u32 total bytes; then 64-byte
    entries: name[32], u32 offset from the header, u32 size, u32 type 1"""
    if not builtins: return b""
    if len(builtins) > 63: raise CATGError("at most 63 built-in programs")
    entries, blob, seen = [], bytearray(), set()
    off = 64 + 64 * len(builtins)
    for name, path, w in builtins:
        if not 0 < len(name) <= 31 or any(not 32 < ord(c) < 127 for c in name):
            raise CATGError(f"{w}: built-in name {name!r}: 1-31 printable characters, no spaces")
        if name in seen: raise CATGError(f"{w}: two built-in programs are called {name!r}")
        seen.add(name)
        prog = assemble(open(path, encoding="utf-8").read(), path, app=True)
        code, _ = codegen(prog.items, APP_BASE)
        if APP_BASE + len(code) > APP_LIMIT: raise CATGError(f"{path}: {len(code)} bytes is too big for a program")
        pad = (-(off + len(blob))) % 16
        blob += bytes(pad)
        entries.append((name, off + len(blob), len(code)))
        blob += code
    head = bytearray(64 + 64 * len(entries))
    head[0:8] = BUNDLE_MAGIC
    struct.pack_into("<II", head, 8, len(entries), len(head) + len(blob))
    for i, (name, o, n) in enumerate(entries):
        e = 64 + 64 * i
        head[e:e + len(name)] = name.encode()
        struct.pack_into("<III", head, e + 32, o, n, FS_PROGRAM)
    return bytes(head + blob)

def bundle_address(code_len):
    """where the boot loader puts the bundle: the sector after the kernel"""
    return PROGRAM_BASE + code_len + (-code_len) % 512

def build_image(items, floppy=False, pad=True, bundle=b"", video=(0, 0)):
    """boot sector + runtime + kernel + built-in programs.  By default a
    hard-disk image padded to whole MB; floppy=True pads it to 1.44 MB."""
    rt = bytearray(runtime_bytes())
    if len(rt) != 512 + RUNTIME_SIZE or rt[510:512] != b"\x55\xAA": raise CATGError("runtime blob has wrong shape")
    code, addrs = codegen(items)
    code += bytes((-len(code)) % 512)
    bundle = bytes(bundle) + bytes((-len(bundle)) % 512)
    if PROGRAM_BASE + len(code) + len(bundle) > KERNEL_LIMIT:
        raise CATGError(f"kernel {len(code)} bytes + built-in programs {len(bundle)} bytes do not fit in the "
                        f"{KERNEL_LIMIT - PROGRAM_BASE} bytes from 0x{PROGRAM_BASE:X} to 0x{KERNEL_LIMIT:X}. "
                        f"Put big buffers in high memory (.const) instead of .zero")
    high = (len(code) + len(bundle)) // 512
    if high > 0xFFFF: raise CATGError(f"{high} sectors of kernel + built-in programs: the boot loader reads at most 65535")
    rt[3:5] = (RUNTIME_SIZE // 512).to_bytes(2, "little")
    rt[5:7] = high.to_bytes(2, "little")
    rt[7:9] = (video[0] & 0xFFFF).to_bytes(2, "little")
    rt[9:11] = (video[1] & 0xFFFF).to_bytes(2, "little")
    rt[11:15] = (bundle_address(len(code)) if bundle else 0).to_bytes(4, "little")
    img = bytes(rt) + code + bundle
    if floppy:
        if len(img) > FLOPPY_SIZE:
            raise CATGError(f"image is {len(img)} bytes: kernel {len(code)} + built-in programs {len(bundle)} "
                            f"do not fit on a 1.44 MB floppy (leave out --floppy for a hard-disk image)")
        if pad: img += bytes(FLOPPY_SIZE - len(img))
    elif pad:
        img += bytes((-len(img)) % HDD_ROUND)
    return img, addrs

# ---------------------------------------------------------------------
# genome: every item as codons
#   op            -> its codon; LIT/INT immediates follow as a varint
#   ATG + varint k  escapes: 0 START, 1 DATA, 2 ZERO, 3 ALIGN, 4 ADDR
#   varint = 5 data bits per codon, low group first, 0x20 = more follows
#   immediate = (zigzag(value) << 1) | 0, or (target item << 1) | 1
# file: ATG + 6 codons body length + body + TAA
# ---------------------------------------------------------------------
def _varint(u, out):
    while True:
        g = u & 31; u >>= 5
        if u: out.append(g | 32)
        else: out.append(g); return

def _zz(v):
    v = v & M64
    if v >> 63: v -= 1 << 64
    return (v << 1) if v >= 0 else ((-v) << 1) - 1

def _unzz(u): return (u >> 1) if not u & 1 else -((u + 1) >> 1)

def items_to_codons(items):
    out = []
    for it in items:
        if it.kind == "op":
            if it.name == "START": out.append(codon_value("ATG")); _varint(0, out); continue
            out.append(codon_value(OP_TO_CODON[it.name]))
            if HAS_IMM[it.name]:
                _varint((it.target << 1) | 1 if it.target is not None else _zz(it.imm or 0) << 1, out)
        elif it.kind == "data":
            out.append(codon_value("ATG")); _varint(1, out); _varint(len(it.data), out)
            d = it.data + bytes((-len(it.data)) % 3)
            for i in range(0, len(d), 3):
                x = (d[i] << 16) | (d[i+1] << 8) | d[i+2]
                out += [(x >> 18) & 63, (x >> 12) & 63, (x >> 6) & 63, x & 63]
        elif it.kind in ("zero", "align"):
            out.append(codon_value("ATG")); _varint(2 if it.kind == "zero" else 3, out); _varint(it.n, out)
        elif it.kind == "addr":
            out.append(codon_value("ATG")); _varint(4, out); _varint(it.target, out)
    return out

def codons_to_items(vals):
    items, i, n = [], 0, len(vals)
    def varint():
        nonlocal i
        u, shift = 0, 0
        while True:
            if i >= n: raise CATGError("genome truncated inside a number")
            g = vals[i]; i += 1
            u |= (g & 31) << shift; shift += 5
            if not g & 32: return u
            if shift > 80: raise CATGError("genome number too long")
    while i < n:
        c = value_codon(vals[i]); i += 1
        name = CODON_TO_OP[c]
        if name == "START":
            k = varint()
            if k == 0: items.append(op("START"))
            elif k == 1:
                ln = varint(); groups = (ln + 2) // 3
                if i + groups * 4 > n: raise CATGError("genome truncated inside data")
                buf = bytearray()
                for _ in range(groups):
                    x = (vals[i] << 18) | (vals[i+1] << 12) | (vals[i+2] << 6) | vals[i+3]; i += 4
                    buf += bytes(((x >> 16) & 255, (x >> 8) & 255, x & 255))
                items.append(Item("data", data=bytes(buf[:ln])))
            elif k == 2: items.append(Item("zero", n=varint()))
            elif k == 3:
                a = varint()
                if a == 0: raise CATGError("genome has .align 0")
                items.append(Item("align", n=a))
            elif k == 4: items.append(Item("addr", target=varint()))
            else: raise CATGError(f"unknown genome escape {k}")
        elif HAS_IMM[name]:
            u = varint()
            if u & 1: items.append(op(name, target=u >> 1))
            else: items.append(op(name, imm=_unzz(u >> 1)))
        else: items.append(op(name))
    for it in items:
        if it.target is not None and not 0 <= it.target <= len(items):
            raise CATGError(f"genome refers to item {it.target}, which does not exist")
    return items

# Runs of zero bytes are the worst thing a CATG64 genome does to a DNA synthesizer.
# A zero byte packs to a codon of value 0, which is AAA, so eight zero bytes -- one
# `.quad` of a small number -- is twelve AAA codons in a row, 36 identical bases.
# Vendors refuse runs past about ten, and the usual escape is shut: the opcode map is
# one codon per opcode with no synonyms, so nothing can be silently recoded.
#
# The genome format already has a better spelling for them.  A `zero` item (kind 2) is
# three codons however long it is, and codegen writes `bytes(n)` for it -- byte for byte
# what the same zeros inside a data item produce, at the same address.  So a data item
# can be cut at its zero runs and the runs emitted as `zero` items: the machine code does
# not change at all, only how the genome spells it.
#
# Four is where it starts paying: a split costs a `zero` item plus a fresh data header
# and up to two bytes of padding, about six codons, and saves four codons for every three
# zero bytes.  Below four the overhead wins.
PACK_MIN_ZEROS = 4

def pack_items(items, minrun=PACK_MIN_ZEROS):
    """Spell runs of zero bytes as `zero` items.  Same machine code, fewer poly-A runs."""
    out, remap = [], []
    for it in items:
        remap.append(len(out))                      # where this item moved to
        if it.kind != "data" or len(it.data) < minrun:
            out.append(it); continue
        d, i, parts = it.data, 0, []
        for m in re.finditer(b"\x00{%d,}" % minrun, d):
            if m.start() > i: parts.append(Item("data", data=d[i:m.start()], where=it.where))
            parts.append(Item("zero", n=m.end() - m.start(), where=it.where))
            i = m.end()
        if i < len(d): parts.append(Item("data", data=d[i:], where=it.where))
        out += parts or [it]
    remap.append(len(out))                          # layout() addresses one past the end
    # a target is an item index, so every resolved label has to follow its item
    return [replace(it, target=remap[it.target]) if it.target is not None else it for it in out]

def items_to_dna(items, pack=True):
    if pack: items = pack_items(items)
    body = items_to_codons(items)
    if len(body) >= 1 << 36: raise CATGError("program too large for a genome")
    head = [(len(body) >> s) & 63 for s in (30, 24, 18, 12, 6, 0)]
    return "ATG" + "".join(value_codon(v) for v in head + body) + "TAA"

def strip_to_bases(text):
    kept = [ln for ln in text.splitlines() if not ln.startswith(">") and not ln.startswith(";")]
    return "".join(ch for ch in "\n".join(kept).upper().replace("U", "T") if ch in "ACGT")

def packed_body(bases):
    """codon values of a packed genome's body, or None if it isn't one."""
    if len(bases) < 24 or len(bases) % 3 or not bases.startswith("ATG") or not bases.endswith("TAA"): return None
    vals = [codon_value(bases[i:i+3]) for i in range(3, len(bases) - 3, 3)]
    ln = 0
    for v in vals[:6]: ln = (ln << 6) | v
    if ln != len(vals) - 6: return None
    return vals[6:]

def dna_to_items(text):
    body = packed_body(strip_to_bases(text))
    if body is None: raise CATGError("not a CATG64 genome (ATG + length + codons + TAA)")
    return codons_to_items(body)

# gene mode: any DNA runs.  Codon -> opcode, LIT/INT take the next codon
# as the value.  Anything that could hang, jump wild, or touch hardware is
# swapped for a harmless equivalent with the same stack effect, and memory
# addresses are folded into a 4 KB sandbox.
GENE_SANDBOX = 0xDFF000           # 4 KB below APP_LIMIT: clear of the gene's own code at APP_BASE
GENE_MAX_DEPTH = 50000            # deeper pushes drop the top first (the stacks are 57344+ cells)
GENE_SAFE = {
    "JMP": ["DROP"], "CALL": ["DROP"], "JZ": ["DROP", "DROP"], "JNZ": ["DROP", "DROP"],
    "RET": ["START"], "HALT": ["START"], "WAIT": ["START"], "CLI": ["START"], "STI": ["START"],
    "LIDT": ["DROP"], "LGDT": ["DROP"], "LTR": ["DROP"], "SETREG": ["DROP", "DROP"],
    "WRMSR": ["DROP", "DROP"], "CTXSW": ["DROP", "DROP"], "GETREG": ["DROP", ("LIT", 0)],
    "RDMSR": ["DROP", ("LIT", 0)], "CPUID": ["DROP", "DROP"] + [("LIT", 0)] * 4,
    "OUTB": ["DROP", "DROP"], "OUTW": ["DROP", "DROP"], "OUTL": ["DROP", "DROP"],
    "INB": ["DROP", ("LIT", 0xFF)], "INW": ["DROP", ("LIT", 0xFFFF)], "INL": ["DROP", ("LIT", 0xFFFFFFFF)],
    "MOVE": ["DROP", "DROP", "DROP"], "FILL": ["DROP", "DROP", "DROP"],
    "TOR": ["DROP"], "RFROM": [("LIT", 0)],
}
GENE_MEM = {"FETCH", "STORE", "FETCH8", "STORE8", "FETCH16", "STORE16", "FETCH32", "STORE32"}
# (items needed, net change) of the opcodes a gene can run
GENE_EFFECT = {"LIT": (0, 1), "DUP": (1, 1), "DROP": (1, -1), "SWAP": (2, 0), "OVER": (2, 1), "ROT": (3, 0),
               "PICK": (1, 0), "UDIVMOD": (2, 0), "NEG": (1, 0), "INV": (1, 0), "NOT": (1, 0), "START": (0, 0),
               **{n: (2, -1) for n in ("ADD", "SUB", "MUL", "DIV", "MOD", "AND", "OR", "XOR", "SHL", "SHR",
                                       "SAR", "EQ", "LT", "GT", "ULT")},
               **{n: (1, 0) for n in ("FETCH", "FETCH8", "FETCH16", "FETCH32")},
               **{n: (2, -2) for n in ("STORE", "STORE8", "STORE16", "STORE32")}}

def _gene_unit(ops):
    """(needed, net change) of a short run of gene opcodes"""
    d = need = 0
    for name, _ in ops:
        n, delta = GENE_EFFECT[name]
        if d < n: need += n - d; d = n
        d += delta
    return need, d - need

def gene_items(text):
    """Any DNA -> items.  Reading starts after the first ATG.  The stack
    depth is known at every codon (genes have no jumps), so a codon that
    would pop an empty stack gets zeros pushed first, and past
    GENE_MAX_DEPTH the top is dropped before a push.  The kernel's gene
    runner (lib/asm.aa) does exactly the same."""
    bases = strip_to_bases(text)
    if not bases: raise CATGError("no DNA bases found")
    start = bases.find("ATG")
    if start < 0: warn("no start codon; reading from the first base"); start = 0
    else: start += 3
    items, i, codons, d = [], start, 0, 0
    while i + 3 <= len(bases):
        c = bases[i:i+3]; i += 3; codons += 1
        n0, w = len(items), f"base:{i - 3}"          # where: the codon's first base (0-based), for the playground
        name = CODON_TO_OP[c]
        if HAS_IMM[name]:
            v = codon_value(bases[i:i+3]) if i + 3 <= len(bases) else 0
            i += 3
            unit = [("START", None)] if name == "INT" else [("LIT", v)]
        elif name in GENE_SAFE:
            unit = [(x[0], x[1]) if isinstance(x, tuple) else (x, None) for x in GENE_SAFE[name]]
        elif name in GENE_MEM:
            unit = [("LIT", 0xFF8), ("AND", None), ("LIT", GENE_SANDBOX), ("ADD", None), (name, None)]
        elif name == "PICK":                         # index masked to the items below it
            if d == 0: items.append(op("LIT", imm=0)); d = 1
            avail = min(d - 1, 64)
            unit = [("DROP", None), ("LIT", 0)] if avail == 0 else \
                   [("LIT", (1 << (avail.bit_length() - 1)) - 1), ("AND", None), ("PICK", None)]
        else: unit = [(name, None)]
        need, delta = _gene_unit(unit)
        if d < need: items += [op("LIT", imm=0)] * (need - d); d = need
        if delta > 0 and d + delta > GENE_MAX_DEPTH: items.append(op("DROP")); d -= 1
        for nm, v in unit: items.append(op(nm, imm=v, where=w) if nm == "LIT" else op(nm, where=w))
        for it in items[n0:]: it.where = w
        d += delta
    return items, codons

def gene_program(text):
    items, codons = gene_items(text)
    tail = f'"\\n[gene done: {codons} codons, stack depth " DEPTH PUTN "]\\n" HALT\n'
    return assemble(tail, "<gene>", prefix_items=items), codons

# ---------------------------------------------------------------------
# loading sources
# ---------------------------------------------------------------------
DNA_EXT = (".fa", ".fasta", ".fna", ".dna", ".gatc", ".catg")

def load_program(path, gene=False, app=False):
    """-> (items, labels, kind) where kind is 'source', 'genome' or 'gene'.
    For source, load_program.meta is the Program (built-ins, video mode)."""
    load_program.meta = None
    text = open(path, encoding="utf-8", errors="replace").read()
    if app:
        if gene or path.lower().endswith(DNA_EXT): raise CATGError("disk programs are built from .aa source")
        prog = assemble(text, path, app=True)
        load_program.meta = prog
        return prog.items, prog.labels, "program"
    is_dna = path.lower().endswith(DNA_EXT)
    if not is_dna and not gene:
        letters = [c for c in text.upper() if c.isalpha()]
        if letters and all(c in "ACGTU" for c in letters) and len(letters) > 20: is_dna = True
    if gene or is_dna:
        if not gene and packed_body(strip_to_bases(text)) is not None:
            return dna_to_items(text), {}, "genome"
        if not gene: warn("not a packed CATG64 genome; running it as a gene (sandboxed)")
        prog, _ = gene_program(text)
        return prog.items, prog.labels, "gene"
    prog = assemble(text, path)
    load_program.meta = prog
    return prog.items, prog.labels, "source"

# ---------------------------------------------------------------------
# disk images: CATG64FS version 2 (lib/fs.aa), writable, with folders
#   sector 0      superblock: "CATG64FS" u32 version 2, u32 disk sectors,
#                 u32 sectors per cluster (8), u32 FAT start, u32 FAT sectors,
#                 u32 first data sector, u32 clusters, u32 root cluster
#   FAT           u32 per cluster: 0 free, 1 end of chain, else the next
#                 cluster; clusters 0 and 1 are reserved, root = 2
#   data          cluster c = 8 sectors at data start + (c - 2) * 8
#   directory     a cluster chain of 64-byte entries: name[40] (0 = free
#                 slot), u8 type (1 file 2 directory 3 symlink), u8 kind
#                 (1 = CATG64 program), u16 mode, u32 first cluster (0 =
#                 empty), u64 size, u64 mtime (seconds since 1970)
# ---------------------------------------------------------------------
FS_CLUSTER = 4096
FS_FILE, FS_DIR, FS_LINK = 1, 2, 3
FS_NAME_MAX = 39
DISK_DEFAULT_MB = 256                         # `disk` makes disks this size unless --disk-size says otherwise
DISK_MAX_MB = 4096                            # lib/fs.aa keeps the whole FAT in 4 MB of RAM: 1M clusters of 4 KB

class FS2:
    """build or read a CATG64FS v2 image in memory"""
    def __init__(self, img=None, size_mb=4):
        if img is None:
            if not 1 <= size_mb <= DISK_MAX_MB:
                raise CATGError(f"disk: {size_mb} MB; a CATG64FS disk is 1 to {DISK_MAX_MB} MB "
                                f"(the kernel keeps the disk's whole FAT in 4 MB of memory)")
            nsec = (size_mb << 20) // 512
            clusters = (nsec - 1) // 8                         # upper bound, then shrink for the FAT
            while True:
                fat_sec = -(-(clusters * 4) // 512)
                data = -(-(1 + fat_sec) // 8) * 8
                if data + (clusters - 2) * 8 <= nsec: break
                clusters -= 1
            self.img = bytearray(nsec * 512)
            self.img[0:8] = FS_MAGIC
            struct.pack_into("<IIIIIIII", self.img, 8, 2, nsec, 8, 1, fat_sec, data, clusters, 2)
            self.fat = [0] * clusters; self.fat[0] = self.fat[1] = self.fat[2] = 1
        else:
            self.img = img if isinstance(img, bytearray) else bytearray(img)
            if self.img[0:8] != FS_MAGIC: raise CATGError("not a CATG64FS disk")
            ver, nsec, spc, fs, fsec, data, clusters, root = struct.unpack_from("<IIIIIIII", self.img, 8)
            if ver != 2: raise CATGError(f"CATG64FS version {ver}: this CATG64 reads version 2")
            self.fat = list(struct.unpack_from(f"<{clusters}I", self.img, fs * 512))
        _, self.nsec, _, self.fat_start, self.fat_sec, self.data, self.clusters, self.root = \
            struct.unpack_from("<IIIIIIII", self.img, 8)

    def off(self, c): return (self.data + (c - 2) * 8) * 512
    def chain(self, c):
        out = []
        while c >= 2 and len(out) <= self.clusters:
            out.append(c); c = self.fat[c]
        return out
    def alloc(self):
        for c in range(3, self.clusters):
            if self.fat[c] == 0:
                self.fat[c] = 1; self.img[self.off(c):self.off(c) + FS_CLUSTER] = bytes(FS_CLUSTER); return c
        raise CATGError("disk: full")
    def write_data(self, data):
        """-> first cluster of a new chain holding data (0 if empty)"""
        first = prev = 0
        for k in range(0, len(data), FS_CLUSTER):
            c = self.alloc()
            if prev: self.fat[prev] = c
            else: first = c
            part = data[k:k + FS_CLUSTER]; self.img[self.off(c):self.off(c) + len(part)] = part; prev = c
        return first
    def entries(self, dcl):
        """-> [(byte offset, name, type, kind, mode, first, size, mtime)] of a directory"""
        out = []
        for c in self.chain(dcl):
            for k in range(0, FS_CLUSTER, 64):
                o = self.off(c) + k
                if self.img[o]:
                    name = bytes(self.img[o:o + 40]).split(b"\0")[0].decode("latin-1")
                    t, kind, mode, first, size, mtime = struct.unpack_from("<BBHIQQ", self.img, o + 40)
                    out.append((o, name, t, kind, mode, first, size, mtime))
        return out
    def add(self, dcl, name, t, data=b"", kind=0, mode=0o644, mtime=0):
        raw = name.encode("latin-1", "replace")
        if not 0 < len(raw) <= FS_NAME_MAX or b"/" in raw or name in (".", ".."):
            raise CATGError(f"disk: bad name {name!r} (1-{FS_NAME_MAX} characters, no /)")
        if any(e[1] == name for e in self.entries(dcl)): raise CATGError(f"disk: {name!r} twice in one folder")
        first = self.write_data(data) if t != FS_DIR else self.alloc()
        slot = None
        for c in self.chain(dcl):
            for k in range(0, FS_CLUSTER, 64):
                if not self.img[self.off(c) + k]: slot = self.off(c) + k; break
            if slot is not None: break
        if slot is None:
            c = self.alloc(); self.fat[self.chain(dcl)[-1]] = c; slot = self.off(c)
        self.img[slot:slot + 64] = bytes(64)
        self.img[slot:slot + len(raw)] = raw
        struct.pack_into("<BBHIQQ", self.img, slot + 40, t, kind, mode,
                         first, FS_CLUSTER if t == FS_DIR else len(data), int(mtime))
        return first
    def lookup(self, path):
        """-> entry tuple, or ('/', dir) for the root"""
        cl, e = self.root, None
        for part in [x for x in path.split("/") if x]:
            e = next((x for x in self.entries(cl) if x[1] == part), None)
            if e is None: return None
            cl = e[5]
        return e if e else (0, "/", FS_DIR, 0, 0o755, self.root, FS_CLUSTER, 0)
    def read(self, path):
        e = self.lookup(path)
        if e is None or e[2] == FS_DIR: raise CATGError(f"no file {path}")
        return self.file_data(e)
    def file_data(self, e):
        """-> the bytes of a file or symlink entry"""
        return b"".join(bytes(self.img[self.off(c):self.off(c) + FS_CLUSTER]) for c in self.chain(e[5]))[:e[6]]
    def size_mb(self): return self.nsec * 512 >> 20
    def used_clusters(self): return sum(1 for v in self.fat[2:] if v)
    def copy_into(self, other, src=None, dst=None):
        """copy every file, folder and symlink (with its kind, mode and time) into
        the FS2 other: used to move a disk's contents onto a bigger disk"""
        src = self.root if src is None else src
        dst = other.root if dst is None else dst
        for e in self.entries(src):
            _, name, t, kind, mode, first, size, mtime = e
            if t == FS_DIR:
                self.copy_into(other, first, other.add(dst, name, FS_DIR, mode=mode, mtime=mtime))
            else:
                other.add(dst, name, t, self.file_data(e), kind=kind, mode=mode, mtime=mtime)
    def tree(self, cl=None, prefix=""):
        cl = self.root if cl is None else cl
        for o, name, t, kind, mode, first, size, mtime in sorted(self.entries(cl), key=lambda e: e[1]):
            yield prefix + name + ("/" if t == FS_DIR else ""), t, kind, size
            if t == FS_DIR: yield from self.tree(first, prefix + name + "/")
    def pack(self):
        """-> the image (the FS2's own bytearray, with the FAT written into it)"""
        struct.pack_into(f"<{self.clusters}I", self.img, self.fat_start * 512, *self.fat)
        return self.img
    def to_bytes(self): return bytes(self.pack())

def resize_disk(img, size_mb):
    """a CATG64FS disk (image bytes or FS2) -> a new size_mb image holding the
    same files, folders and symlinks"""
    old = img if isinstance(img, FS2) else FS2(img)
    new = FS2(size_mb=size_mb)
    if old.used_clusters() > new.clusters - 3:
        raise CATGError(f"disk: its files take {-(-old.used_clusters() * FS_CLUSTER >> 20)} MB, "
                        f"they don't fit on {size_mb} MB")
    old.copy_into(new)
    return new.pack()

def write_image(path, data):
    """write a disk image as a sparse file: runs of zeros are skipped, so a big,
    mostly empty disk takes only the room its files use"""
    step = 1 << 20
    zero, mv = bytes(step), memoryview(data)
    with open(path, "wb") as f:
        for k in range(0, len(mv), step):
            part = mv[k:k + step]
            if bytes(part) == zero[:len(part)]: f.seek(len(part), 1)
            else: f.write(part)
        f.truncate(len(mv))

VDI_SIGNATURE = 0xBEDA107F

def read_disk_image(path):
    """-> the bytes of a disk: a raw image (from `disk`) or a VirtualBox .vdi
    (dynamic or fixed; blocks never written read as zeros)."""
    with open(path, "rb") as f:
        head = f.read(512)
        if len(head) < 0x190 or struct.unpack_from("<I", head, 0x40)[0] != VDI_SIGNATURE:
            f.seek(0); return f.read()
        ver, = struct.unpack_from("<I", head, 0x44)
        if ver >> 16 != 1: raise CATGError(f"{path}: VDI version {ver >> 16}.{ver & 0xFFFF} is not supported")
        kind, = struct.unpack_from("<I", head, 0x4C)
        if kind not in (1, 2): raise CATGError(f"{path}: a differencing (snapshot) VDI; delete the VM's snapshots first")
        map_off, data_off = struct.unpack_from("<II", head, 0x154)
        size, = struct.unpack_from("<Q", head, 0x170)
        bsize, extra, nblocks = struct.unpack_from("<III", head, 0x178)
        f.seek(map_off); bmap = struct.unpack(f"<{nblocks}I", f.read(4 * nblocks))
        out = bytearray(size)
        for i, b in enumerate(bmap):
            if b >= 0xFFFFFFFE: continue                 # not allocated / zero block
            f.seek(data_off + b * (bsize + extra) + extra)
            chunk = f.read(min(bsize, size - i * bsize))
            out[i * bsize:i * bsize + len(chunk)] = chunk
        return out

def disk_image_mb(path):
    """-> the size in MB of a raw image or a .vdi (from its header)"""
    with open(path, "rb") as f: head = f.read(0x178)
    if len(head) == 0x178 and struct.unpack_from("<I", head, 0x40)[0] == VDI_SIGNATURE:
        return struct.unpack_from("<Q", head, 0x170)[0] >> 20
    return os.path.getsize(path) >> 20

def cmd_pull(args):
    """copy files out of a CATG64FS disk (the VM's .vdi, or a raw image) to a folder"""
    src = args.source
    if not os.path.exists(src): raise CATGError(f"no such disk image {src}")
    if not src.lower().endswith((".vdi", ".vmdk", ".vhd")) and os.path.exists(src + ".vdi"):
        src += ".vdi"; print(f"reading the VM's disk {src}")
    if src.lower().endswith((".vmdk", ".vhd")): raise CATGError(f"{src}: pull reads raw images and .vdi files")
    fs = FS2(read_disk_image(src))
    out = args.output or "pulled"
    want = ["/" + w.strip("/") for w in args.more]
    def chosen(path):                                   # path is like "dna/small/x.fa"
        return not want or any(("/" + path).rstrip("/") == w or ("/" + path).startswith(w + "/") or w == "/" for w in want)
    wrote = skipped = links = 0
    for path, t, kind, size in fs.tree():
        if t == FS_DIR or not chosen(path): continue
        if t == FS_LINK: links += 1; continue
        data = fs.read(path)
        if not want and path.startswith(("dna/", "examples/")):   # what every disk comes with: only if changed
            ref = os.path.join(DNA_DIR if path.startswith("dna/") else OPS_DIR, *path.split("/")[1:])
            if os.path.isfile(ref) and open(ref, "rb").read() == data: skipped += 1; continue
        dst = os.path.join(out, *path.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(data)
        e = fs.lookup(path)
        if e and e[7]: os.utime(dst, (e[7], e[7]))
        print(f"  {path:<40}{'program' if kind else 'file':<9}{len(data):>9} bytes")
        wrote += 1
    print(f"pulled {wrote} file{'' if wrote == 1 else 's'} into {out}/"
          + (f"; {skipped} unchanged files in /dna and /examples (what every disk comes with) left out" if skipped else "")
          + (f"; {links} symbolic link{'' if links == 1 else 's'} skipped" if links else ""))
    if want and not wrote: raise CATGError(f"nothing on the disk matches {' '.join(args.more)}")
    return 0

def disk_file(path):
    """-> (name, kind, payload) for one file going on the disk: .aa becomes a program"""
    base = os.path.basename(path)
    if path.lower().endswith(".aa"):
        prog = assemble(open(path, encoding="utf-8").read(), path, app=True)
        code, _ = codegen(prog.items, APP_BASE)
        if APP_BASE + len(code) + 512 > APP_LIMIT:
            raise CATGError(f"{path}: program is {len(code)} bytes, the limit is {APP_LIMIT - APP_BASE - 512}")
        return os.path.splitext(base)[0], 1, code
    return base, 0, open(path, "rb").read()

def make_disk(paths, size_mb=0, keep_src=False, dna=False, default_mb=8, examples=False):
    """files and folders -> (image bytes, [(path, kind, size)]).  Folders are copied
    with everything in them; .aa files become programs (named without .aa), and
    with keep_src the source goes on the disk too (the OS can run and build it).
    dna=True adds examples/dna as /dna (unless a /dna is given); examples=True
    adds examples/opcodes as /examples, the source files as they are.  The disk is
    size_mb big, or else default_mb (more if the files need it)."""
    paths = [p for p in paths if p]
    if dna and os.path.isdir(DNA_DIR) and all(os.path.basename(p.rstrip("/")) != "dna" for p in paths):
        paths = paths + [DNA_DIR]
    if not paths: raise CATGError("disk: name the files and folders to put on it")
    items = []
    def collect(path, dest):
        if os.path.isdir(path):
            items.append((dest, None, None, os.stat(path)))
            for n in sorted(os.listdir(path)): collect(os.path.join(path, n), dest + "/" + n)
        elif os.path.isfile(path):
            name, kind, data = disk_file(path)
            items.append((os.path.dirname(dest).rstrip("/") + "/" + name, kind, data, os.stat(path)))
            if keep_src and kind:
                src = open(path, "rb").read()
                items.append((dest, 0, src, os.stat(path)))
                for inc in re.findall(rb'^\s*\.include\s+"([^"/]+)"', src, re.M):   # a file it includes from
                    q = os.path.join(os.path.dirname(path), inc.decode("latin-1"))   # its own folder goes too
                    to = os.path.dirname(dest).rstrip("/") + "/" + os.path.basename(q)
                    if os.path.isfile(q) and to not in [i[0] for i in items]:
                        items.append((to, 0, open(q, "rb").read(), os.stat(q)))
        else: raise CATGError(f"disk: no such file or folder {path}")
    for p in paths: collect(p.rstrip("/") or p, "/" + os.path.basename(p.rstrip("/")))
    if examples and os.path.isdir(OPS_DIR) and "/examples" not in [i[0] for i in items]:
        items.append(("/examples", None, None, os.stat(OPS_DIR)))     # source, to read, edit and build
        for n in sorted(os.listdir(OPS_DIR)):
            q = os.path.join(OPS_DIR, n)
            if os.path.isfile(q): items.append(("/examples/" + n, 0, open(q, "rb").read(), os.stat(q)))
    need = sum(len(d) + FS_CLUSTER for _, _, d, _ in items if d is not None) + FS_CLUSTER * (len(items) + 16)
    if size_mb and not 1 <= size_mb <= DISK_MAX_MB:
        raise CATGError(f"disk: --disk-size {size_mb}; a CATG64FS disk is 1 to {DISK_MAX_MB} MB "
                        f"(the kernel keeps the disk's whole FAT in 4 MB of memory)")
    mb = size_mb or max(default_mb, -(-need * 5 // 4 // (1 << 20)))
    if size_mb and need > size_mb << 20: raise CATGError(f"disk: needs about {need >> 20} MB, more than --disk-size {size_mb}")
    if mb > DISK_MAX_MB: raise CATGError(f"disk: needs about {need >> 20} MB, more than the {DISK_MAX_MB} MB a CATG64FS disk holds")
    fs = FS2(size_mb=mb)
    dirs = {"": fs.root}
    listing = []
    for path, kind, data, st in items:
        parent, name = path.rsplit("/", 1)
        mode = st.st_mode & 0o7777
        if data is None:
            dirs[path] = fs.add(dirs[parent], name, FS_DIR, mode=mode, mtime=st.st_mtime)
            listing.append((path + "/", None, 0))
        else:
            fs.add(dirs[parent], name, FS_FILE, data, kind=kind, mode=(mode | 0o111) if kind else mode, mtime=st.st_mtime)
            listing.append((path, kind, len(data)))
    return fs.pack(), listing

# ---------------------------------------------------------------------
# emulator: same memory map and semantics as the native code
# ---------------------------------------------------------------------
EXIT_SENTINEL = 0xFFFFFFFFFFFF0000
ISR_SENTINEL  = 0xFFFFFFFFFFFF1000
EMU_MEM = 128 * 1024 * 1024
EMU_FB = 0x6000000                            # the emulator's framebuffer (run --png, tests)
ERRCODE_VECTORS = {8, 10, 11, 12, 13, 14, 17, 21, 29, 30}

class Stop(Exception): pass
class _PageFault(Exception):
    """delivered to the vector-14 handler; the frame RIP is the start of the
    faulting opcode (native code points inside it - same if the handler
    redirects RIP, which is the useful case)."""

def s64(v):
    v &= M64
    return v - (1 << 64) if v >> 63 else v

class EmuATA:
    """An ATA disk as primary master (ports 0x1F0-0x1F7, 0x3F6): PIO, LBA28,
    READ SECTORS 0x20, WRITE SECTORS 0x30, IDENTIFY 0xEC, FLUSH 0xE7.
    Writes change the bytearray only, not the image file."""
    def __init__(self, data):
        self.d = bytearray(data) + bytes((-len(data)) % 512)
        self.nsec = len(self.d) // 512
        self.regs = {2: 1, 3: 0, 4: 0, 5: 0}
        self.dev, self.err, self.status = 0xA0, 0, 0x50
        self.buf, self.pos, self.mode, self.lba, self.left = bytearray(), 0, None, 0, 0
        self.reads = self.writes = 0

    def master(self): return not self.dev & 0x10
    def fail(self, e): self.err, self.status, self.mode = e, 0x51, None
    def idle(self): self.status, self.mode = 0x50, None

    def identify(self):
        w = [0] * 256
        def put(text, first, n):
            text = text.ljust(2 * n)[:2 * n]
            for i in range(n): w[first + i] = ord(text[2 * i]) << 8 | ord(text[2 * i + 1])
        w[0] = 0x0040
        put("CATG64-EMU-0001", 10, 10); put("1.0", 23, 4); put("CATG64 EMULATED DISK", 27, 20)
        w[49] = 0x0200                                   # LBA
        n = min(self.nsec, 0x0FFFFFFF); w[60], w[61] = n & 0xFFFF, n >> 16
        return bytearray(struct.pack("<256H", *w))

    def next_sector(self):
        self.buf, self.pos = bytearray(self.d[self.lba * 512:(self.lba + 1) * 512]), 0
        self.lba += 1; self.left -= 1; self.reads += 1
        self.status, self.mode = 0x58, "in"

    def command(self, c):
        lba = self.regs[3] | self.regs[4] << 8 | self.regs[5] << 16 | (self.dev & 0x0F) << 24
        n = self.regs[2] or 256
        self.err = 0
        if c in (0x20, 0x21, 0x30, 0x31):
            if not self.dev & 0x40 or lba + n > self.nsec: self.fail(0x10); return   # CHS / past the end: IDNF
            self.lba, self.left = lba, n
            if c < 0x30: self.next_sector()
            else: self.buf, self.status, self.mode = bytearray(), 0x58, "out"
        elif c == 0xEC:
            self.buf, self.pos, self.left, self.status, self.mode = self.identify(), 0, 0, 0x58, "in"
        elif c in (0xE7, 0xEA): self.idle()
        else: self.fail(0x04)                                                    # ABRT

    def port_in(self, port, size):
        if not self.master(): return 0                                           # no slave drive
        if port in (0x1F7, 0x3F6): return self.status
        if port == 0x1F1: return self.err
        if port == 0x1F6: return self.dev
        if port != 0x1F0: return self.regs.get(port - 0x1F0, 0)
        if self.mode != "in": return 0
        k = 4 if size == 4 else 2
        v = int.from_bytes(self.buf[self.pos:self.pos + k], "little"); self.pos += k
        if self.pos >= len(self.buf):
            if self.left > 0: self.next_sector()
            else: self.idle()
        return v & ((1 << (8 * size)) - 1)

    def port_out(self, port, size, v):
        if port == 0x1F6: self.dev = v & 0xFF; return
        if port == 0x3F6:
            if v & 4: self.idle()                                                # software reset
            return
        if not self.master(): return
        if port == 0x1F7: self.command(v & 0xFF)
        elif 0x1F2 <= port <= 0x1F5: self.regs[port - 0x1F0] = v & 0xFF
        elif port == 0x1F0 and self.mode == "out":
            self.buf += (v & ((1 << (8 * size)) - 1)).to_bytes(4 if size == 4 else 2, "little")
            if len(self.buf) >= 512:
                self.d[self.lba * 512:(self.lba + 1) * 512] = self.buf[:512]
                self.buf = self.buf[512:]; self.lba += 1; self.left -= 1; self.writes += 1
                if self.left <= 0: self.idle()

class EmuAC97:
    """An AC'97 sound card (Intel 82801AA, PCI 00:05.0), its playback channel
    only.  It plays 480 stereo frames every `tick` emulator steps (one 100 Hz
    timer period), keeps them in .pcm and counts in .gaps the times it ran out
    of buffers.  Reading memory lags until the next port access, which is also
    when a driver learns how far the card has come."""
    BDF, MIX, BM = 5 << 3, 0xD100, 0xD200
    RATE, FRAMES = 48000, 480

    def __init__(self, emu, tick):
        self.emu, self.tick = emu, tick
        self.pcm = bytearray()
        self.conf = {0: 0x24158086, 4: 0x02800000, 8: 0x04010001, 0x10: self.MIX | 1, 0x14: self.BM | 1}
        self.mix = {0x02: 0x8000, 0x04: 0x8000, 0x18: 0x8808}     # muted, as after a reset
        self.glob, self.gaps = 0, 0
        self.reset()
    def reset(self):
        self.bdbar = self.civ = self.lvi = self.cr = self.pos = 0
        self.halted, self.t = True, None
    def conf_in(self, addr):
        reg = addr & 0xFC
        return self.conf.get(reg, 0) if addr >> 8 == 0x800000 | self.BDF else None
    def conf_out(self, addr, v):
        if addr >> 8 == 0x800000 | self.BDF and addr & 0xFC == 4: self.conf[4] = v & 0x7 | 0x02800000
    def advance(self):
        """play what the time since the last call is worth"""
        if not self.cr & 1 or self.t is None: return
        due = (self.emu.steps - self.t) * self.FRAMES // self.tick
        self.t += due * self.tick // self.FRAMES
        while due > 0 and not self.halted:
            addr, ctl = struct.unpack_from("<II", self.emu.mem, self.bdbar + 8 * self.civ)
            frames = (ctl & 0xFFFF) // 2
            n = min(due, frames - self.pos)
            at = addr + 4 * self.pos
            audible = self.conf[4] & 4 and not (self.mix[0x02] | self.mix[0x18]) & 0x8000
            self.pcm += self.emu.mem[at:at + 4 * n] if audible else bytes(4 * n)
            self.pos += n; due -= n
            if self.pos >= frames:
                self.pos = 0
                if self.civ == self.lvi: self.halted = True; self.gaps += 1
                else: self.civ = (self.civ + 1) % 32
    def mine(self, port): return self.MIX <= port < self.MIX + 0x40 or self.BM <= port < self.BM + 0x40
    def port_in(self, port, size):
        self.advance()
        if port < self.BM: return self.mix.get(port - self.MIX, 0)
        v = {0x10: self.bdbar, 0x14: self.civ, 0x15: self.lvi, 0x16: int(self.halted) | int(self.civ == self.lvi) << 1,
             0x1B: self.cr, 0x2C: self.glob, 0x30: 0x100 if self.glob & 2 else 0}.get(port - self.BM, 0)
        return v & ((1 << (8 * size)) - 1)
    def port_out(self, port, size, v):
        self.advance()
        if port < self.BM:
            self.mix[port - self.MIX] = v
            return
        r = port - self.BM
        if r == 0x10: self.bdbar = v & ~7
        elif r == 0x15:
            self.lvi = v & 31
            if self.halted and self.cr & 1 and self.civ != self.lvi:     # it goes on with the next buffer
                self.civ, self.halted, self.t = (self.civ + 1) % 32, False, self.emu.steps
        elif r == 0x1B:
            if v & 2: self.reset(); return
            if v & 1 and not self.cr & 1: self.halted, self.t = False, self.emu.steps
            self.cr = v & 0x1D
        elif r == 0x2C: self.glob = v
    def wav(self, path):
        """what was played, as a WAV file"""
        import wave
        self.advance()
        with wave.open(path, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(self.RATE); w.writeframes(bytes(self.pcm))

def _decode_table():
    """templates longest first (HALT = CLI + more bytes); immediates are wildcards"""
    rows = []
    for name in sorted(TEMPLATES, key=lambda k: -len(TEMPLATES[k])):
        t = TEMPLATES[name]
        lo = IMM_OFFSET.get(name)
        hi = None if lo is None else lo + (8 if name == "LIT" else 1)
        rows.append((name, t, lo, hi))
    return rows

class Emulator:
    def __init__(self, items, out=None, inp=None, timer=0, raw_cr=False, trace=False, base=PROGRAM_BASE, disk=None,
                 bundle=b"", video=None, sound=False):
        self.out = out or sys.stdout.buffer
        self.inp = inp or sys.stdin.buffer
        self.mem = bytearray(EMU_MEM)
        code, self.addrs = codegen(items, base)
        self.mem[base:base + len(code)] = code
        self.ops = {}
        self.dyn = {}                      # page -> addresses of ops decoded from memory at run time
        self.decode_rows = None
        self.ata = EmuATA(disk) if disk is not None else None
        self.ac97 = EmuAC97(self, timer or 5000) if sound else None
        if bundle:                         # as the boot loader does: right after the kernel
            at = bundle_address(len(code))
            self.mem[at:at + len(bundle)] = bundle
            struct.pack_into("<Q", self.mem, BUNDLE_PTR, at)
        for it, a in zip(items, self.addrs):
            if it.kind == "op":
                imm = item_value(it, self.addrs) if HAS_IMM[it.name] else None
                self.ops[a] = (it.name, imm, a + OP_SIZE[it.name], it)
        self.rbx, self.rsp = DSTACK_TOP, RSTACK_TOP
        self.push_r(EXIT_SENTINEL)
        self.pc = base
        self.iflag = False
        self.cr = {0: 0x80000011, 2: 0, 3: 0x1000, 4: 0x20, 8: 0}
        self.msr = {0xC0000080: 0x500}          # EFER: LME | LMA
        self.ports = {0x21: 0xFF, 0xA1: 0xFF}
        self.lcr = 0
        self.scratch = 0
        self.pci_addr = 0
        self.crtc_idx, self.crtc = 0, {}
        self.cmos_idx = 0
        self.gdt_base = None
        self.timer, self.next_tick = timer, timer
        self.steps = 0
        self.cur = base
        self.raw_cr, self.trace = raw_cr, trace
        self.eof = False
        self.exit_reason = ""
        self.warned_stack, self.underflows, self.underflow_at = False, 0, 0
        self.underflow_log = []
        # boot info like the real loader leaves it
        self.mem[0x500] = 0x80
        e820 = [(0, 0x9FC00, 1), (0x9FC00, 0x400, 2), (0xF0000, 0x10000, 2), (0x100000, EMU_MEM - 0x100000, 1)]
        struct.pack_into("<I", self.mem, 0x504, len(e820))
        for k, (b, l, ty) in enumerate(e820): struct.pack_into("<QQII", self.mem, 0x600 + 24 * k, b, l, ty, 1)
        # video=(w, h): a 32-bit framebuffer, as the boot loader leaves one after
        # `.video W H` (lib/term.aa then draws text in pixels, lib/gfx.aa draws)
        self.video = video
        if video:
            w, h = video
            struct.pack_into("<IIIIQ", self.mem, VIDEO_INFO, w, h, w * 4, 32, EMU_FB)

    def framebuffer(self):
        """(w, h, the pixels as 0x00RRGGBB dwords, row after row) or None"""
        if not self.video: return None
        w, h = self.video
        return w, h, self.mem[EMU_FB:EMU_FB + w * h * 4]

    def png(self, path):
        """write the framebuffer to a PNG file"""
        w, h, px = self.framebuffer()
        rows = b"".join(b"\0" + bytes(px[i + k] for i in range(y * w * 4, (y + 1) * w * 4, 4) for k in (2, 1, 0))
                        for y in range(h))
        def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))

    # memory
    def chk(self, a, n):
        if a < 0 or a + n > EMU_MEM:
            if self.rd(HANDLERS + 14 * 8, 8):
                raise _PageFault(a)
            self.exception(14, 0, f"page fault: address 0x{a & M64:X} is outside emulated RAM")
    def rd(self, a, n):
        a &= M64; self.chk(a, n); return int.from_bytes(self.mem[a:a+n], "little")
    def wr(self, a, n, v):
        a &= M64; self.chk(a, n); self.mem[a:a+n] = (v & ((1 << (8*n)) - 1)).to_bytes(n, "little")
        if self.dyn: self.touch(a, n)
    # code loaded at run time (programs from disk): decode the template bytes
    def decode(self, a):
        if not 0 <= a < EMU_MEM - 32: return False
        if self.decode_rows is None: self.decode_rows = _decode_table()
        m = self.mem
        if m[a] == 0xCC:                                  # INT3 (the debugger's breakpoints)
            self.ops[a] = ("BRK", None, a + 1, None)
            self.dyn.setdefault(a >> 12, set()).add(a)
            return True
        for name, t, lo, hi in self.decode_rows:
            n = len(t)
            if lo is None:
                if m[a:a+n] != t: continue
                imm = None
            else:
                if m[a:a+lo] != t[:lo] or m[a+hi:a+n] != t[hi:]: continue
                imm = int.from_bytes(m[a+lo:a+hi], "little")
            self.ops[a] = (name, imm, a + n, None)
            for pg in range(a >> 12, ((a + n - 1) >> 12) + 1): self.dyn.setdefault(pg, set()).add(a)
            return True
        return False
    def touch(self, a, n):
        """memory written: forget decoded ops on those pages"""
        for pg in range(a >> 12, ((a + max(n, 1) - 1) >> 12) + 1):
            for x in self.dyn.pop(pg, ()): self.ops.pop(x, None)
    # stacks
    def push(self, v):
        self.rbx = (self.rbx - 8) & M64
        if IDT_BASE <= self.rbx < DSTACK_BASE and not self.warned_stack:
            self.warned_stack = True; warn("data stack overflow (below DSTACK_BASE)")
        self.wr(self.rbx, 8, v)
    def pop(self):
        if DSTACK_TOP <= self.rbx < RSTACK_TOP or APP_DSTACK_TOP <= self.rbx < APP_RSTACK_TOP: self.underflow()
        v = self.rd(self.rbx, 8); self.rbx = (self.rbx + 8) & M64; return v
    def underflow(self):
        """taken off an empty data stack: a routine is out of step with what its comment says"""
        self.underflows += 1
        if not self.warned_stack:
            self.warned_stack, self.underflow_at = True, self.cur
            warn(f"data stack underflow at 0x{self.cur:X}")
        if len(self.underflow_log) < 24:
            self.underflow_log.append((self.cur, self.ops.get(self.cur, ("?",))[0]))
    def push_r(self, v):
        self.rsp = (self.rsp - 8) & M64; self.wr(self.rsp, 8, v)
    def pop_r(self):
        v = self.rd(self.rsp, 8); self.rsp = (self.rsp + 8) & M64; return v
    def flags(self): return 0x2 | (0x200 if self.iflag else 0)

    # devices
    def emit(self, b):
        if b == 13 and not self.raw_cr: return
        self.out.write(bytes([b])); self.out.flush()
    def port_in(self, port, size):
        port &= 0xFFFF
        if self.ata and (0x1F0 <= port <= 0x1F7 or port == 0x3F6): return self.ata.port_in(port, size)
        if port == 0x3FD:
            # COM1 line status.  Plain input (a file, a BytesIO) is always
            # ready and the run ends when it is used up.  An input object
            # with a waiting(emu) method says when its next byte is due
            # instead, and until then this reports an idle line, so a
            # program that waits for a key in its own time -- a game, the
            # editor -- can be driven on the emulator's clock.
            wait = getattr(self.inp, "waiting", None)
            if wait is not None and not wait(self): return 0x60
            if self.eof: raise Stop("input exhausted")
            return 0x61
        if port == 0x3F8 and not self.lcr & 0x80:
            b = self.inp.read(1)
            if not b: self.eof = True; return 0
            return b[0]
        if port == 0x3FF: return self.scratch
        if port == 0x3FB: return self.lcr
        if port == 0x64: return 0
        if port == 0xCFC:      # PCI config data: only 00:00.0 (Intel 440FX, as in VirtualBox) and the sound card
            v = 0x12378086 if self.pci_addr == 0x80000000 else 0xFFFFFFFF
            if self.ac97 and (c := self.ac97.conf_in(self.pci_addr)) is not None: v = c
            return v & ((1 << (8 * size)) - 1)
        if port == 0x3D5: return self.crtc.get(self.crtc_idx, 0)
        if port == 0x71: return self.cmos(self.cmos_idx)
        if self.ac97 and self.ac97.mine(port): return self.ac97.port_in(port, size)
        if port in self.ports: return self.ports[port]
        return (1 << (8 * size)) - 1
    def port_out(self, port, size, v):
        port &= 0xFFFF; v &= (1 << (8 * size)) - 1
        if self.ata and (0x1F0 <= port <= 0x1F7 or port == 0x3F6): self.ata.port_out(port, size, v); return
        if port == 0x3F8 and not self.lcr & 0x80: self.emit(v & 0xFF)
        elif port == 0x3FB: self.lcr = v & 0xFF
        elif port == 0x3FF: self.scratch = v & 0xFF
        elif port in (0x21, 0xA1): self.ports[port] = v & 0xFF
        elif port == 0xCF8 and size == 4: self.pci_addr = v
        elif port == 0xCFC and self.ac97: self.ac97.conf_out(self.pci_addr, v)
        elif self.ac97 and self.ac97.mine(port): self.ac97.port_out(port, size, v)
        elif port == 0x3D4:
            self.crtc_idx = v & 0xFF
            if size >= 2: self.crtc[self.crtc_idx] = (v >> 8) & 0xFF
        elif port == 0x3D5: self.crtc[self.crtc_idx] = v & 0xFF
        elif port == 0x70: self.cmos_idx = v & 0x7F
        elif port == 0x64 and v == 0xFE: raise Stop("reboot requested")

    def cmos(self, reg):
        """real-time clock: host time, UTC, BCD, 24-hour (register B = 2)"""
        import time as _t
        t = _t.gmtime()
        bcd = lambda v: (v // 10) << 4 | v % 10
        return {0: bcd(t.tm_sec), 2: bcd(t.tm_min), 4: bcd(t.tm_hour), 7: bcd(t.tm_mday), 8: bcd(t.tm_mon),
                9: bcd(t.tm_year % 100), 0x0A: 0x26, 0x0B: 0x02, 0x32: bcd(t.tm_year // 100)}.get(reg, 0)

    # interrupts
    def exception(self, vec, err, why):
        # the emulator reports CPU exceptions instead of delivering them
        raise Stop(f"CATG64 EXCEPTION {vec:02X}: {why}")
    def interrupt(self, vec, ret_addr, err=0):
        h = self.rd(HANDLERS + vec * 8, 8)
        if not h:
            if vec < 32: raise Stop(f"CATG64 EXCEPTION {vec:02X} at 0x{ret_addr:X} (no handler)")
            self.pc = ret_addr; return
        old_rsp = self.rsp
        self.rsp &= ~15
        for v in (0x10, old_rsp, self.flags(), 0x08, ret_addr, err, vec): self.push_r(v)
        regs = [0] * 15; regs[1] = self.rbx
        for v in reversed(regs): self.push_r(v)
        frame = self.rsp
        self.iflag = False
        self.push(frame); self.push(vec)
        self.push_r(ISR_SENTINEL)
        self.pc = h
    def iret(self):
        f = self.rsp
        self.rbx = self.rd(f + 8, 8)
        rip = self.rd(f + 136, 8)
        self.iflag = bool(self.rd(f + 152, 8) & 0x200)
        self.rsp = self.rd(f + 160, 8)
        self.pc = rip

    def jump(self, a):
        a &= M64
        if a == EXIT_SENTINEL: raise Stop("program returned")
        if a == ISR_SENTINEL: self.iret(); return
        if a not in self.ops and not self.decode(a): raise Stop(f"jump to 0x{a:X}, which is not an instruction")
        self.pc = a

    def run(self, max_steps):
        try:
            while True:
                try:
                    self._loop(max_steps)
                except _PageFault as pf:
                    self.cr[2] = pf.args[0] & M64
                    self.interrupt(14, self.cur, 0)
        except Stop as e:
            self.exit_reason = str(e)
        return self.exit_reason

    def _loop(self, max_steps):
        ops = self.ops
        while True:
            if self.steps >= max_steps: raise Stop(f"step limit {max_steps} reached")
            if self.timer and self.steps >= self.next_tick:
                self.next_tick = self.steps + self.timer
                if self.iflag and not self.ports.get(0x21, 0xFF) & 1:
                    self.interrupt(32, self.pc)
            ent = ops.get(self.pc)
            if ent is None:
                if not self.decode(self.pc): raise Stop(f"execution reached 0x{self.pc:X}, which is not an instruction")
                ent = ops[self.pc]
            name, imm, nxt, it = ent
            self.cur = self.pc
            self.steps += 1
            if self.trace: print(f"  {self.pc:08X} {name:<8} {'' if imm is None else imm:<12} rbx={self.rbx:X}", file=sys.stderr)
            self.pc = nxt
            getattr(self, "op_" + name)(imm)

    def op_BRK(self, _): self.interrupt(3, self.pc)

    # --- the 64 opcodes ---
    def op_LIT(self, imm): self.push(imm)
    def op_DUP(self, _): v = self.rd(self.rbx, 8); self.push(v)
    def op_DROP(self, _):
        if DSTACK_TOP <= self.rbx < RSTACK_TOP or APP_DSTACK_TOP <= self.rbx < APP_RSTACK_TOP: self.underflow()
        self.rbx = (self.rbx + 8) & M64
    def op_SWAP(self, _):
        a, b = self.rd(self.rbx, 8), self.rd(self.rbx + 8, 8)
        self.wr(self.rbx, 8, b); self.wr(self.rbx + 8, 8, a)
    def op_OVER(self, _): self.push(self.rd(self.rbx + 8, 8))
    def op_ROT(self, _):
        a, b, c = self.rd(self.rbx + 16, 8), self.rd(self.rbx + 8, 8), self.rd(self.rbx, 8)
        self.wr(self.rbx + 16, 8, b); self.wr(self.rbx + 8, 8, c); self.wr(self.rbx, 8, a)
    def op_PICK(self, _):
        n = self.rd(self.rbx, 8)
        self.wr(self.rbx, 8, self.rd(self.rbx + ((n * 8 + 8) & M64), 8))
    def op_TOR(self, _): self.push_r(self.pop())
    def op_RFROM(self, _): self.push(self.pop_r())
    def _bin(self, f):
        b = self.pop(); a = self.rd(self.rbx, 8); self.wr(self.rbx, 8, f(a, b) & M64)
    def op_ADD(self, _): self._bin(lambda a, b: a + b)
    def op_SUB(self, _): self._bin(lambda a, b: a - b)
    def op_MUL(self, _): self._bin(lambda a, b: a * b)
    def op_DIV(self, _):
        def f(a, b):
            a, b = s64(a), s64(b)
            if b == 0: return 0
            if b == -1: return -a
            q = abs(a) // abs(b)
            return q if (a < 0) == (b < 0) else -q
        self._bin(f)
    def op_MOD(self, _):
        def f(a, b):
            a, b = s64(a), s64(b)
            if b == 0 or b == -1: return 0
            r = abs(a) % abs(b)
            return -r if a < 0 else r
        self._bin(f)
    def op_UDIVMOD(self, _):
        b = self.rd(self.rbx, 8); a = self.rd(self.rbx + 8, 8)
        q, r = (a // b, a % b) if b else (0, 0)
        self.wr(self.rbx + 8, 8, r); self.wr(self.rbx, 8, q)
    def op_NEG(self, _): self.wr(self.rbx, 8, -self.rd(self.rbx, 8))
    def op_AND(self, _): self._bin(lambda a, b: a & b)
    def op_OR(self, _): self._bin(lambda a, b: a | b)
    def op_XOR(self, _): self._bin(lambda a, b: a ^ b)
    def op_INV(self, _): self.wr(self.rbx, 8, ~self.rd(self.rbx, 8))
    def op_SHL(self, _): self._bin(lambda a, b: a << (b & 63))
    def op_SHR(self, _): self._bin(lambda a, b: a >> (b & 63))
    def op_SAR(self, _): self._bin(lambda a, b: s64(a) >> (b & 63))
    def op_EQ(self, _): self._bin(lambda a, b: int(a == b))
    def op_LT(self, _): self._bin(lambda a, b: int(s64(a) < s64(b)))
    def op_GT(self, _): self._bin(lambda a, b: int(s64(a) > s64(b)))
    def op_ULT(self, _): self._bin(lambda a, b: int(a < b))
    def op_NOT(self, _): self.wr(self.rbx, 8, int(self.rd(self.rbx, 8) == 0))
    def op_JMP(self, _): self.jump(self.pop())
    def op_JZ(self, _):
        a = self.pop(); f = self.pop()
        if f == 0: self.jump(a)
    def op_JNZ(self, _):
        a = self.pop(); f = self.pop()
        if f != 0: self.jump(a)
    def op_CALL(self, _):
        a = self.pop(); self.push_r(self.pc); self.jump(a)
    def op_RET(self, _): self.jump(self.pop_r())
    def op_HALT(self, _): raise Stop("halted")
    def _ld(self, n): a = self.rd(self.rbx, 8); self.wr(self.rbx, 8, self.rd(a, n))
    def _st(self, n): a = self.pop(); v = self.pop(); self.wr(a, n, v)
    def op_FETCH(self, _): self._ld(8)
    def op_STORE(self, _): self._st(8)
    def op_FETCH8(self, _): self._ld(1)
    def op_STORE8(self, _): self._st(1)
    def op_FETCH16(self, _): self._ld(2)
    def op_STORE16(self, _): self._st(2)
    def op_FETCH32(self, _): self._ld(4)
    def op_STORE32(self, _): self._st(4)
    def op_MOVE(self, _):
        n = self.pop(); dst = self.pop(); src = self.pop()
        if n:
            self.chk(src, n); self.chk(dst, n)
            self.mem[dst:dst+n] = self.mem[src:src+n]      # memmove, like the native template
            if self.dyn: self.touch(dst, n)
    def op_FILL(self, _):
        b = self.pop(); n = self.pop(); dst = self.pop()
        if n:
            self.chk(dst, n); self.mem[dst:dst+n] = bytes([b & 0xFF]) * n
            if self.dyn: self.touch(dst, n)
    def _in(self, size): p = self.rd(self.rbx, 8); self.wr(self.rbx, 8, self.port_in(p, size))
    def _out(self, size): p = self.pop(); v = self.pop(); self.port_out(p, size, v)
    def op_INB(self, _): self._in(1)
    def op_OUTB(self, _): self._out(1)
    def op_INW(self, _): self._in(2)
    def op_OUTW(self, _): self._out(2)
    def op_INL(self, _): self._in(4)
    def op_OUTL(self, _): self._out(4)
    def op_START(self, _): pass
    def op_WAIT(self, _):
        if self.timer and self.iflag and not self.ports.get(0x21, 0xFF) & 1:
            self.steps = max(self.steps, self.next_tick); return
        raise Stop("WAIT with no interrupt that can wake it (use --timer N and enable IRQ0)")
    def op_CLI(self, _): self.iflag = False
    def op_STI(self, _): self.iflag = True
    def op_INT(self, imm): self.interrupt(imm & 0xFF, self.pc)
    def op_LIDT(self, _): self.pop()
    def op_LGDT(self, _): self.gdt_base = self.rd(self.pop() + 2, 8)
    def op_LTR(self, _):
        sel = self.pop() & 0xFFF8
        if self.gdt_base is not None:              # the CPU marks the TSS busy
            a = self.gdt_base + sel + 5; self.wr(a, 1, self.rd(a, 1) | 2)
    def op_GETREG(self, _):
        sel = self.rd(self.rbx, 8)
        if sel in self.cr: v = self.cr[sel]
        elif sel == 16: v = self.rsp
        elif sel == 17: v = self.rbx + 8
        elif sel == 18: v = self.flags()
        else: v = 0                                # 19 (RDRAND) reads 0 here: no
                                                   # hardware source in the emulator,
                                                   # so lib/crypto.aa uses its pool
        self.wr(self.rbx, 8, v)
    def op_SETREG(self, _):
        sel = self.pop(); v = self.pop()
        if sel == 3: self.cr[3] = v; self.remap()
        elif sel in self.cr: self.cr[sel] = v
        elif sel == 16: self.rsp = v
        elif sel == 17: self.rbx = v
        elif sel == 18: self.iflag = bool(v & 0x200)
    def remap(self):
        """CR3 was loaded: lib/task.aa may have pointed the 2 MB pages of 0x200000-0xFFFFFF, or
        lib/netmany.aa the one of 0x2600000 (page directory at 0x3000), somewhere else.  This memory is flat, so the page's
        bytes move instead: back to where they really live, and the new ones in."""
        res = self.__dict__.setdefault("_pages", {i: i << 21 for i in (*range(1, 8), 19)})
        keep = self.__dict__.setdefault("_kept", {})       # identity pages while away
        for i in res:
            v = i << 21
            if v >= len(self.mem): continue
            e = struct.unpack_from("<Q", self.mem, 0x3000 + i * 8)[0]
            if not e & 1: continue
            p = e & 0xFFFFFFE00000
            old = res[i]
            if p == old or p + 0x200000 > len(self.mem): continue
            if old == v: keep[v] = bytes(self.mem[v:v + 0x200000])
            else: self.mem[old:old + 0x200000] = self.mem[v:v + 0x200000]
            self.mem[v:v + 0x200000] = keep.pop(v) if p == v else self.mem[p:p + 0x200000]
            res[i] = p
            if self.dyn: self.touch(v, 0x200000)
    def op_RDMSR(self, _):
        m = self.rd(self.rbx, 8) & 0xFFFFFFFF
        v = self.steps * 7 + 1000 if m == 0x10 else self.msr.get(m, 0)
        self.wr(self.rbx, 8, v)
    def op_WRMSR(self, _):
        m = self.pop() & 0xFFFFFFFF; self.msr[m] = self.pop()
    def op_CPUID(self, _):
        sub = self.pop(); leaf = self.pop() & 0xFFFFFFFF
        if leaf == 0: r = (1,) + struct.unpack("<III", b"CATG" + b"uCPU" + b"64Em")
        else: r = (0, 0, 0, 0)
        eax, ebx, ecx, edx = r
        for v in (eax, ebx, ecx, edx): self.push(v)
    def op_CTXSW(self, _):
        load = self.pop(); save = self.pop()
        self.wr(save, 8, self.rsp); self.wr(save + 8, 8, self.rbx)
        self.rsp = self.rd(load, 8); self.rbx = self.rd(load + 8, 8)

    def screen(self):
        rows = []
        for r in range(25):
            line = bytes(self.mem[0xB8000 + r * 160 + c * 2] for c in range(80))
            rows.append(line.decode("cp437").replace("\0", " ").rstrip())
        while rows and not rows[-1]: rows.pop()
        return "\n".join(rows)

# ---------------------------------------------------------------------
# listing / translation
# ---------------------------------------------------------------------
def disasm(items, labels=None, base=PROGRAM_BASE):
    addrs = layout(items, base)
    names = {}
    for k, v in (labels or {}).items(): names.setdefault(v, []).append(k)
    def tname(t): return (names.get(t) or [f"L{t}"])[0]
    lines = []
    for i, (it, a) in enumerate(zip(items, addrs)):
        for lab in names.get(i, []): lines.append(f"{'':10}:{lab}")
        if it.kind == "op":
            arg = ""
            if HAS_IMM[it.name]: arg = tname(it.target) if it.target is not None else str(it.imm)
            lines.append(f"{a:08X}  {OP_TO_CODON[it.name]}  {it.name:<8} {arg}")
        elif it.kind == "data":
            preview = it.data[:24]
            txt = "".join(chr(b) if 32 <= b < 127 else "." for b in preview)
            lines.append(f"{a:08X}  ...  .data    {len(it.data)} bytes  {preview.hex(' ')}{' ...' if len(it.data) > 24 else ''}  |{txt}|")
        elif it.kind == "zero": lines.append(f"{a:08X}  ...  .zero    {it.n}")
        elif it.kind == "align": lines.append(f"{a:08X}  ...  .align   {it.n}")
        elif it.kind == "addr": lines.append(f"{a:08X}  ...  .quad    {tname(it.target)}")
    for lab in names.get(len(items), []): lines.append(f"{'':10}:{lab}")
    lines.append(f"{addrs[-1]:08X}  (end, {addrs[-1] - base} bytes)")
    return "\n".join(lines)

def translate(text):
    """Show what a piece of DNA means, codon by codon."""
    bases = strip_to_bases(text)
    body = packed_body(bases)
    if body is not None:
        items = codons_to_items(body)
        return f"packed CATG64 genome: {len(body)} codons, {len(items)} items\n" + disasm(items)
    out, i = [], bases.find("ATG")
    if i < 0: i = 0; out.append("(no ATG; reading from base 1)")
    else: out.append("ATG START"); i += 3
    while i + 3 <= len(bases):
        c = bases[i:i+3]; i += 3; name = CODON_TO_OP[c]
        if HAS_IMM[name] and i + 3 <= len(bases):
            v = bases[i:i+3]; i += 3; out.append(f"{c} {v} {name} {codon_value(v)}")
        else: out.append(f"{c} {name}")
    return "\n".join(out)

def cmd_opcodes():
    print(f"CATG64 {VERSION} - {len(OPDEF)} opcodes, {len(CODON_TO_OP)} codons, x86-64 native\n")
    print(f"{'Sym':<4} {'Name':<8} {'Byte':<5} {'Codon':<6} {'x86':>4}  Stack")
    print("-" * 78)
    for sym, name, byte, imm, codon, stack in OPDEF:
        size = OP_SIZE.get(name, 0)
        print(f"{sym:<4} {name:<8} 0x{byte:02X}  {codon:<6} {size:>3}B  {stack}{'  +imm' if imm else ''}")
    print("\nStart codon ATG = START.  Stop codons: TAA = HALT, TAG = RET, TGA = WAIT.")
    print("Macros (built from the opcodes / lib/std.aa):")
    syms = {v: k for k, v in MACRO_SYMS.items()}
    names = sorted(MACROS)
    for k in names:
        s = syms.get(k, "")
        print(f"  {s:<2} {k:<9} = {MACROS[k]}")

# ---------------------------------------------------------------------
# self test: templates and runtime match their assembly source
# ---------------------------------------------------------------------
def nasm_bytes(asm_text, nasm="nasm"):
    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "t.asm"), os.path.join(d, "t.bin")
        open(src, "w").write(asm_text)
        r = subprocess.run([nasm, "-f", "bin", "-o", out, src], capture_output=True, text=True)
        if r.returncode: raise CATGError("nasm failed:\n" + r.stderr)
        return open(out, "rb").read()

def template_source(name):
    return "BITS 64\nDEFAULT ABS\n_t:\n" + TEMPLATE_ASM[name] + "\n"

def cmd_selftest():
    ok = True
    def check(cond, msg):
        nonlocal ok
        print(("  ok    " if cond else "  FAIL  ") + msg)
        ok = ok and cond
    print("opcode table")
    check(len(OPDEF) == 64, "64 opcodes")
    check(len(set(OP_TO_CODON.values())) == 64 and len(CODON_TO_OP) == 64, "64 distinct codons, one per opcode")
    check(sorted(NAME_TO_BYTE.values()) == list(range(1, 65)), "bytes 0x01..0x40")
    check(OP_TO_CODON["START"] == "ATG" and OP_TO_CODON["HALT"] == "TAA" and OP_TO_CODON["RET"] == "TAG"
          and OP_TO_CODON["WAIT"] == "TGA", "ATG start, TAA/TAG/TGA stops")
    check(set(TEMPLATE_ASM) == set(OP_NAMES) == set(TEMPLATES), "a template for every opcode")
    check(TEMPLATES.get("LIT", b"")[:2] == b"\x48\xB8" and TEMPLATES.get("INT", b"")[:1] == b"\xCD",
          "immediate slots where codegen patches them")
    try:
        rt = runtime_bytes()
        check(len(rt) == 512 + RUNTIME_SIZE and rt[510:512] == b"\x55\xAA", "runtime blob shape")
    except CATGError as e: check(False, str(e))
    print("genome round trip")
    sample = assemble(':A1 K 1 K -5 K 0x7FFFFFFFFFFFFFFF K -9223372036854775808 A1 C INT 0x80 START R\n'
                      ':D1 .byte 1 2 3 4 .quad D1 .zero 9 .align 16 .string "hi"\n', "<selftest>")
    back = dna_to_items(items_to_dna(sample.items))
    check(codegen(back)[0] == codegen(sample.items)[0], "items -> DNA -> items gives identical machine code")
    print("disk programs")
    defined = set().union(*(lib_labels(l) for l in LIB_FILES))
    check(set(API_NAMES) <= defined and 8 * len(API_NAMES) <= 0x400,
          f"all {len(API_NAMES)} kernel routines exist in lib/ and fit the table")
    try:
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "t.aa")
            open(src, "w").write('"from disk " ARGV PUTS K 42 PUTN K 0x123456789000 F\n')
            img, _ = make_disk([src])
            kern = assemble('&"t" FSFIND BOOL PUTN &"xy" __ARGS T &"t" EXEC PUTN __APP_VEC F PUTN DEPTH PUTN H\n',
                            "<selftest>")
            out = io.BytesIO()
            emu = Emulator(kern.items, out=out, inp=io.BytesIO(), disk=img)
            why = emu.run(5_000_000)
            got = out.getvalue().decode("latin-1")
            check(why == "halted" and got.endswith("1from disk xy42-5140"),
                  f"load + run a program from an emulated ATA disk ({why}: {got[-30:]!r})")
    except CATGError as e: check(False, f"disk program: {e}")
    print("in-OS toolchain")
    r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "mkasmtab.py"), "--check"])
    check(r.returncode == 0, "lib/asmtab.aa matches this CATG64.py (else: python3 tools/mkasmtab.py)")
    nasm = shutil.which("nasm")
    if not nasm:
        print("nasm not found: skipping byte-for-byte template check")
        return 0 if ok else 1
    print("templates vs nasm")
    bad = [n for n in OP_NAMES if nasm_bytes(template_source(n), nasm) != TEMPLATES.get(n)]
    check(not bad, "all 64 templates match nasm" + (f" (differ: {', '.join(bad)})" if bad else ""))
    rasm = os.path.join(HERE, "runtime.asm")
    if os.path.exists(rasm):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "rt.bin")
            r = subprocess.run([nasm, "-f", "bin", "-o", out, rasm], capture_output=True, text=True)
            check(r.returncode == 0 and open(out, "rb").read() == runtime_bytes(), "runtime.asm matches embedded runtime")
    return 0 if ok else 1

# ---------------------------------------------------------------------
# VirtualBox helper
# ---------------------------------------------------------------------
def boot_kind(img):
    """'floppy' or 'hdd' for an image from `build`"""
    size = os.path.getsize(img)
    if size == FLOPPY_SIZE: return "floppy"
    if size % 512 or size < 512:
        raise CATGError(f"{img}: {size} bytes is not a whole number of sectors: not an image from `build`")
    with open(img, "rb") as f: head = f.read(512)
    if head[510:512] != b"\x55\xAA": raise CATGError(f"{img}: no boot signature: not an image from `build`")
    return "hdd"

def vbox(args):
    vbm = shutil.which("VBoxManage")
    if not vbm: raise CATGError("VBoxManage not found; install VirtualBox")
    img = os.path.abspath(args.source)
    if not os.path.exists(img): raise CATGError(f"no such image {img}")
    if args.disk_size and not args.disk: raise CATGError("vbox: --disk-size grows the --disk disk; give --disk too")
    if args.disk_size and not 1 <= args.disk_size <= DISK_MAX_MB:
        raise CATGError(f"vbox: --disk-size {args.disk_size}; a CATG64FS disk is 1 to {DISK_MAX_MB} MB")
    if args.disk_size and os.path.exists(args.disk):     # refuse to shrink before the VM is touched
        d = os.path.abspath(args.disk)
        if not args.fresh and not d.lower().endswith((".vdi", ".vmdk", ".vhd")) and os.path.exists(d + ".vdi"): d += ".vdi"
        have = disk_image_mb(d)
        if args.disk_size < have:
            raise CATGError(f"{d} is {have} MB; --disk-size {args.disk_size} would shrink it (disks only grow)")
    kind = boot_kind(img)
    name = args.name
    def vb(*a, check=True):
        r = subprocess.run([vbm, *a], capture_output=True, text=True)
        if check and r.returncode: raise CATGError(f"VBoxManage {' '.join(a)} failed:\n{r.stderr.strip()}")
        return r
    cpus = args.cpus or max(1, min(4, (os.cpu_count() or 2) // 2))       # (lib/smp.aa uses up to eight)
    exists = vb("showvminfo", name, "--machinereadable", check=False)
    if exists.returncode:
        print(f"creating VirtualBox VM {name!r}")
        vb("createvm", "--name", name, "--ostype", "Other_64", "--register")
        vb("modifyvm", name, "--memory", str(args.memory), "--ioapic", "on", "--x86-long-mode", "on",
           "--nic1", "none", "--cpus", str(cpus))
    else:
        if 'VMState="running"' in exists.stdout or 'VMState="paused"' in exists.stdout:
            print(f"powering off running VM {name!r}")
            vb("controlvm", name, "poweroff", check=False)
            import time
            for _ in range(50):
                st = vb("showvminfo", name, "--machinereadable", check=False).stdout
                if 'VMState="poweroff"' in st or 'VMState="aborted"' in st: break
                time.sleep(0.2)
            time.sleep(1.0)
        # an older VM may have less RAM than the kernel now uses (gui's desktop sits
        # at 113 MB): raise it to --memory, never lower it
        m = re.search(r'^memory=(\d+)$', exists.stdout, re.M)
        if m and int(m.group(1)) < args.memory:
            print(f"raising {name!r} memory from {m.group(1)} MB to {args.memory} MB")
            vb("modifyvm", name, "--memory", str(args.memory))
        # and one processor, from before programs could use more.  --cpus N is taken as it is
        m = re.search(r'^cpus=(\d+)$', exists.stdout, re.M)
        if m and int(m.group(1)) != cpus and (args.cpus or m.group(1) == "1"):
            print(f"giving {name!r} {cpus} processors instead of {m.group(1)}" if cpus > 1 else f"giving {name!r} 1 processor")
            vb("modifyvm", name, "--cpus", str(cpus), "--ioapic", "on")
    # network card (lib/net.aa drives an Intel 82540EM on NAT), PS/2 mouse, video memory
    nic = ([] if args.keep_net else ["--nic1", "none"] if args.no_net else
           ["--nic1", "nat", "--nictype1", "82540EM", "--cableconnected1", "on"])
    vb("modifyvm", name, *nic, "--mouse", "ps2", "--vram", "32", check=False)
    # sound card (lib/sound.aa drives an AC'97).  VirtualBox before 7 has no --audio-enabled
    if args.no_sound:
        if vb("modifyvm", name, "--audio-enabled", "off", check=False).returncode:
            vb("modifyvm", name, "--audio", "none", check=False)
    else:
        # on Linux "default" can settle on an ALSA that has no device, and play nothing:
        # ask for PulseAudio (PipeWire answers to it too) when its socket is there
        pulse = sys.platform.startswith("linux") and os.path.exists(
            os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "pulse", "native"))
        if not (pulse and vb("modifyvm", name, "--audio-driver", "pulse", "--audio-enabled", "on", check=False).returncode == 0) \
           and vb("modifyvm", name, "--audio-driver", "default", "--audio-enabled", "on", check=False).returncode:
            vb("modifyvm", name, "--audio", "pulse" if sys.platform.startswith("linux") else
               "coreaudio" if sys.platform == "darwin" else "dsound", check=False)
        if vb("modifyvm", name, "--audio-controller", "ac97", check=False).returncode:
            vb("modifyvm", name, "--audiocontroller", "ac97", check=False)
        if vb("modifyvm", name, "--audio-out", "on", check=False).returncode:
            vb("modifyvm", name, "--audioout", "on", check=False)
    # the kernel's `.video W H`: offer exactly that mode in the VM's VESA BIOS, which
    # lists only a few sizes of its own (the boot loader falls back to 1024 x 768)
    with open(img, "rb") as f: head = f.read(16)
    vw, vh = int.from_bytes(head[7:9], "little"), int.from_bytes(head[9:11], "little")
    if vw:
        vb("setextradata", name, "CustomVideoMode1", f"{vw}x{vh}x32", check=False)
    if args.serial:
        vb("modifyvm", name, "--uart1", "0x3F8", "4", "--uart-mode1", "file", os.path.abspath(args.serial))
    vb("modifyvm", name, "--boot1", "floppy" if kind == "floppy" else "disk",
       "--boot2", "none", "--boot3", "none", "--boot4", "none")
    info = vb("showvminfo", name, "--machinereadable").stdout
    def has_ctl(c): return re.search(rf'^storagecontrollername\d+="{c}"$', info, re.M)
    # take the old media out first: a VM that booted from a floppy before can boot
    # from a hard disk now and the other way round
    if has_ctl("Floppy"):
        vb("storageattach", name, "--storagectl", "Floppy", "--port", "0", "--device", "0",
           "--type", "fdd", "--medium", "emptydrive", check=False)
    if has_ctl("IDE"):
        for dev in ("0", "1"):
            vb("storageattach", name, "--storagectl", "IDE", "--port", "0", "--device", dev, "--medium", "none", check=False)
    elif kind == "hdd" or args.disk:
        vb("storagectl", name, "--name", "IDE", "--add", "ide", "--controller", "PIIX4")
    if kind == "floppy":
        if not has_ctl("Floppy"): vb("storagectl", name, "--name", "Floppy", "--add", "floppy")
        vb("storageattach", name, "--storagectl", "Floppy", "--port", "0", "--device", "0",
           "--type", "fdd", "--medium", img)
        boot = img
        if args.disk: vbox_disk(vb, name, args.disk, fresh=args.fresh, device=0, size_mb=args.disk_size)
    else:
        boot = vbox_boot_disk(vb, img)
        vb("storageattach", name, "--storagectl", "IDE", "--port", "0", "--device", "0", "--type", "hdd", "--medium", boot)
        print(f"boot disk {boot} attached as IDE primary master")
        if args.disk: vbox_disk(vb, name, args.disk, fresh=args.fresh, device=1, size_mb=args.disk_size)
    if args.no_start:
        print(f"VM {name!r} ready with {img}"); return 0
    vb("startvm", name, "--type", "headless" if args.headless else "gui")
    print(f"started VM {name!r} ({'headless' if args.headless else 'window'}) from {img}")
    if args.serial: print(f"serial port (COM1) -> {os.path.abspath(args.serial)}")
    return 0

def vbox_boot_disk(vb, img):
    """the hard-disk image from `build` as IMG.vdi, made again on every run:
    the boot disk holds only the kernel, so a rebuilt kernel is picked up and
    nothing the OS saves is lost (files go on the --disk disk)"""
    hdd = img + ".vdi"
    if os.path.exists(hdd):
        r = vb("closemedium", "disk", hdd, check=False)
        if r.returncode and "attached" in r.stderr.lower():
            raise CATGError(f"{hdd} is attached to another VM (give each VM its own copy of the image):\n{r.stderr.strip()}")
        os.remove(hdd)
    vb("convertfromraw", img, hdd, "--format", "VDI")
    return hdd

def vbox_disk(vb, name, path, fresh=False, device=0, size_mb=0):
    """attach a disk image to IDE primary master (device 0, when the VM boots
    from a floppy) or primary slave (device 1, behind the boot disk).  A raw
    image (from `disk`) is converted to NAME.vdi next to it, once: after that
    the VM keeps using that .vdi, so what the OS saves survives restarts (`pull`
    copies files out of it).  fresh=True rebuilds the .vdi from the image,
    dropping those files.  size_mb grows the disk to that size, keeping them."""
    src = os.path.abspath(path)
    if not os.path.exists(src): raise CATGError(f"no such disk image {src}")
    if src.lower().endswith((".vdi", ".vmdk", ".vhd")): hdd = src
    else:
        if os.path.getsize(src) % 512: raise CATGError(f"{src}: size is not a multiple of 512")
        hdd = src + ".vdi"
        if os.path.exists(hdd) and not fresh:
            print(f"keeping the VM's disk {hdd}: files the OS saved on it are still there")
            if os.path.getmtime(src) > os.path.getmtime(hdd):
                print(f"  note: {os.path.basename(src)} is newer than the VM's disk, but the VM keeps its own disk.\n"
                      f"  To start over from {os.path.basename(src)}, add --fresh (that drops what the OS saved;\n"
                      f"  copy those files out first:  python3 {os.path.relpath(__file__)} pull {path} -o saved)")
        else:
            if os.path.exists(hdd):
                r = vb("closemedium", "disk", hdd, check=False)
                if r.returncode and "attached" in r.stderr.lower():
                    raise CATGError(f"{hdd} is attached to another VM:\n{r.stderr.strip()}")
                os.remove(hdd)
                print(f"--fresh: rebuilding the VM's disk from {os.path.basename(src)} (what the OS saved on it is gone)")
            if size_mb and size_mb != os.path.getsize(src) >> 20:
                fs = FS2(read_disk_image(src))
                if size_mb < fs.size_mb():
                    raise CATGError(f"{os.path.basename(src)} is {fs.size_mb()} MB; --disk-size {size_mb} would shrink it")
                tmp = hdd + ".raw"
                write_image(tmp, resize_disk(fs, size_mb))
                try: vb("convertfromraw", tmp, hdd, "--format", "VDI")
                finally: os.remove(tmp)
                print(f"the VM's disk is {size_mb} MB ({os.path.basename(src)} is {fs.size_mb()} MB)")
            else:
                vb("convertfromraw", src, hdd, "--format", "VDI")
            size_mb = 0
    if size_mb: vbox_grow(vb, hdd, size_mb)
    vb("storageattach", name, "--storagectl", "IDE", "--port", "0", "--device", str(device), "--type", "hdd", "--medium", hdd)
    print(f"disk {hdd} attached as IDE primary {'slave' if device else 'master'}")

def vbox_grow(vb, hdd, size_mb):
    """grow the VM's CATG64FS disk (a .vdi, not attached) to size_mb, keeping
    every file, folder and symlink on it.  The new disk is made next to it and
    checked; then the old one is kept as HDD.bak."""
    if not hdd.lower().endswith(".vdi"): raise CATGError(f"{hdd}: --disk-size grows .vdi disks and raw images")
    old = FS2(read_disk_image(hdd))
    have = old.size_mb()
    if size_mb == have: print(f"the VM's disk is already {have} MB"); return
    if size_mb < have: raise CATGError(f"{hdd} is {have} MB; --disk-size {size_mb} would shrink it (disks only grow)")
    files = list(old.tree())
    tmp, new, bak = hdd + ".raw", hdd[:-4] + ".new.vdi", hdd + ".bak"
    for f in (tmp, new):
        if os.path.exists(f): os.remove(f)
    write_image(tmp, resize_disk(old, size_mb))
    try: vb("convertfromraw", tmp, new, "--format", "VDI")
    finally: os.remove(tmp)
    vb("closemedium", "disk", new, check=False)
    got = FS2(read_disk_image(new))
    if list(got.tree()) != files or any(got.read(p) != old.read(p) for p, t, _, _ in files if t != FS_DIR):
        os.remove(new); raise CATGError(f"growing {hdd}: the new disk does not match; the VM's disk is unchanged")
    r = vb("closemedium", "disk", hdd, check=False)
    if r.returncode and "attached" in r.stderr.lower():
        os.remove(new); raise CATGError(f"{hdd} is attached to another VM:\n{r.stderr.strip()}")
    if os.path.exists(bak): os.remove(bak)
    os.replace(hdd, bak); os.replace(new, hdd)
    print(f"grew the VM's disk from {have} MB to {size_mb} MB, keeping its {len(files)} files and folders\n"
          f"  (the old disk is {os.path.basename(bak)}; delete it once you're happy)")

def cmd_port(args):
    """GATC source -> CATG64 source (gatcport.py)"""
    sys.path.insert(0, HERE)
    import gatcport
    srcs = [args.source] + args.more
    many = len(srcs) > 1 or (args.output and os.path.isdir(args.output))
    if many and not (args.output and os.path.isdir(args.output)):
        raise CATGError("port: with several files, -o must be an existing directory")
    for src in srcs:
        try: out = gatcport.port(open(src, encoding="utf-8", errors="replace").read(), src)
        except gatcport.PortError as e: raise CATGError(f"{src}: {e}")
        dst = os.path.join(args.output, os.path.basename(src)) if many else args.output
        if dst and os.path.abspath(dst) == os.path.abspath(src): raise CATGError(f"port would overwrite {src}")
        if dst:
            open(dst, "w").write(out)
            print(f"{src} -> {dst}")
        else: sys.stdout.write(out)
    return 0

# ---------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser(prog="CATG64.py", description="CATG64: codon opcodes -> x86-64 -> VirtualBox")
    p.add_argument("command", nargs="?", default="help",
                   choices=["build", "vbox", "run", "disk", "pull", "port", "compile", "disasm", "translate", "opcodes", "selftest",
                            "help", "version"])
    p.add_argument("source", nargs="?")
    p.add_argument("more", nargs="*", help=argparse.SUPPRESS)
    p.add_argument("-o", "--output")
    p.add_argument("--gene", action="store_true", help="read any DNA as a gene (sandboxed)")
    p.add_argument("--max-steps", type=int, default=50_000_000)
    p.add_argument("--timer", type=int, default=0, help="run: deliver IRQ0 every N steps")
    p.add_argument("--screen", action="store_true", help="run: print the VGA text screen at the end")
    p.add_argument("--trace", action="store_true")
    p.add_argument("--raw-cr", action="store_true", help="run: keep carriage returns in output")
    p.add_argument("--bin", action="store_true", help="compile: write flat machine code instead of a genome")
    p.add_argument("--no-pack", action="store_true",
                   help="compile: spell runs of zero bytes out in full, instead of as `zero` items "
                        "(bigger, and with the long poly-A runs a DNA synthesizer refuses)")
    p.add_argument("--app", action="store_true", help="compile/disasm: as a disk program (linked at APP_BASE)")
    p.add_argument("--png", help="run: give the machine a framebuffer (its .video size, else 1024x768) "
                                 "and write the screen to this PNG file at the end")
    p.add_argument("--wav", help="run: give the machine a sound card and write what it played to this WAV file "
                                 "(mixing takes many steps: use --timer 200000 or more)")
    p.add_argument("--disk", help="run/vbox: attach this disk image (from `disk`) as an ATA hard disk")
    p.add_argument("--src", action="store_true", help="disk: put each .aa source on the disk too, next to its program")
    p.add_argument("--no-dna", action="store_true", help="disk: no /dna folder of real genes")
    p.add_argument("--no-examples", action="store_true",
                   help="disk: no /examples folder (the coder's manual's 64 opcode examples)")
    p.add_argument("--disk-size", type=int, default=0,
                   help=f"disk: image size in MB (default {DISK_DEFAULT_MB}, at most {DISK_MAX_MB}); "
                        "vbox: grow the VM's --disk disk to this size, keeping its files")
    p.add_argument("--floppy", action="store_true", help="build: a 1.44 MB floppy image instead of a hard disk")
    p.add_argument("--no-pad", action="store_true", help="build: don't pad the image (to whole MB, or to 1.44 MB with --floppy)")
    p.add_argument("--name", default="CATG64", help="vbox: VM name")
    p.add_argument("--memory", type=int, default=4096, help="vbox: RAM in MB (an older VM with less is raised to it)")
    p.add_argument("--cpus", type=int, choices=range(1, 33), metavar="N", help="vbox: processors (half of this computer's, 4 at most; an older VM with one gets as many)")
    p.add_argument("--no-net", action="store_true", help="vbox: no network card")
    p.add_argument("--no-sound", action="store_true", help="vbox: no sound card")
    p.add_argument("--keep-net", action="store_true",
                   help="vbox: leave the VM's network card as it is (a NAT Network such as catgnet)")
    p.add_argument("--serial", help="vbox: write COM1 output to this file")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--no-start", action="store_true")
    p.add_argument("--fresh", action="store_true",
                   help="vbox: rebuild the VM's disk from the --disk image (drops what the OS saved on it)")
    p.add_argument("--no-banner", action="store_true")
    args = p.parse_intermixed_args(argv)
    try:
        if args.command == "help" or (args.command not in ("opcodes", "selftest", "version") and not args.source
                                       and not (args.command == "disk" and not (args.no_dna and args.no_examples))):
            print(BANNER); p.print_help()
            print("\nexamples:\n  python3 CATG64.py build examples/kernel.aa -o os.img\n"
                  "  python3 CATG64.py vbox os.img\n  python3 CATG64.py run examples/hello.aa\n"
                  "  python3 CATG64.py disk examples/apps/*.aa examples/apps/readme.txt -o apps.img\n"
                  "  python3 CATG64.py vbox os.img --disk apps.img\n"
                  "  python3 CATG64.py pull apps.img -o saved      # copy what the OS saved out of the VM's disk\n"
                  "  python3 CATG64.py compile examples/hello.aa -o hello.fa\n  python3 CATG64.py run hello.fa")
            return 0 if args.command == "help" else 2
        if args.command == "version": print(f"CATG64 {VERSION} - 64 opcodes - 64 codons - x86-64"); return 0
        if args.command == "opcodes": cmd_opcodes(); return 0
        if args.command == "selftest": return cmd_selftest()
        if args.command == "port": return cmd_port(args)
        if args.command == "pull": return cmd_pull(args)
        if args.more and args.command != "disk":
            raise CATGError(f"{args.command} takes one file (extra: {' '.join(args.more)})")
        if args.command == "vbox": return vbox(args)
        if args.command == "disk":
            img, entries = make_disk([args.source] + args.more, args.disk_size, keep_src=args.src,
                                     dna=not args.no_dna, default_mb=DISK_DEFAULT_MB,
                                     examples=not args.no_examples)
            outp = args.output or "disk.img"
            write_image(outp, img)
            used = FS2(img).used_clusters() * FS_CLUSTER
            print(f"wrote {outp}: {len(img) >> 20} MB CATG64FS disk (writable), {len(entries)} files and folders, "
                  f"{max(1, used >> 20)} MB used")
            inside = [e for e in entries if e[0].startswith("/dna/") and e[0] != "/dna/"]
            if inside:                                      # one line for the folder, not one per gene
                entries = [e for e in entries if not e[0].startswith("/dna/")]
                genes = sum(1 for e in inside if e[0].endswith(".fa"))
                print(f"  /dna/  {genes} real genes from NCBI in small/ medium/ large/ (dna/README.txt; --no-dna leaves them out)")
            inside = [e for e in entries if e[0].startswith("/examples/")]
            if inside:
                entries = [e for e in entries if not e[0].startswith("/examples")]
                n = sum(1 for e in inside if e[0].endswith(".aa"))
                print(f"  /examples/  {n} opcode examples from the coder's manual (examples/README.txt; --no-examples leaves them out)")
            for name, kind, size in entries:
                what = "folder" if kind is None else "program" if kind else "file"
                print(f"  {name:<40}{what:<9}{'' if kind is None else f'{size:>9} bytes'}")
            print(f"  run it:  python3 {os.path.relpath(__file__)} vbox os.img --disk {outp}")
            return 0
        if args.command == "translate":
            sys.stdout.write(translate(open(args.source, encoding="utf-8", errors="replace").read()) + "\n"); return 0
        if args.app and args.command not in ("compile", "disasm"):
            raise CATGError("--app is for compile and disasm; `disk` builds programs for the disk")
        items, labels, kind = load_program(args.source, gene=args.gene, app=args.app)
        base = APP_BASE if args.app else PROGRAM_BASE
        if args.command == "disasm":
            sys.stdout.write(disasm(items, labels, base) + "\n"); return 0
        if args.command == "compile":
            if args.bin:
                code, _ = codegen(items, base)
                if args.output: open(args.output, "wb").write(code)
                else: sys.stdout.buffer.write(code)
            else:
                dna = items_to_dna(items, pack=not args.no_pack)
                lines = [f">CATG64 genome from {os.path.basename(args.source)} ({len(dna)//3} codons)"]
                lines += [dna[i:i+60] for i in range(0, len(dna), 60)]
                payload = "\n".join(lines) + "\n"
                if args.output: open(args.output, "w").write(payload)
                else: sys.stdout.write(payload)
            return 0
        meta = load_program.meta
        builtins = meta.builtins if meta else []
        bundle = build_bundle(builtins)
        if args.command == "build":
            img, addrs = build_image(items, floppy=args.floppy, pad=not args.no_pad, bundle=bundle,
                                     video=meta.video if meta else (0, 0))
            outp = args.output or os.path.splitext(args.source)[0] + ".img"
            open(outp, "wb").write(img)
            used = int.from_bytes(img[5:7], "little") * 512      # kernel + built-ins, whole sectors
            kind = "1.44 MB floppy" if args.floppy else f"{len(img) >> 20} MB hard disk"
            print(f"wrote {outp}: program {addrs[-1] - PROGRAM_BASE} bytes at 0x{PROGRAM_BASE:X}, "
                  f"image {len(img)} bytes ({kind})\n"
                  f"  kernel + built-in programs use {used * 100 // (KERNEL_LIMIT - PROGRAM_BASE)}% of the "
                  f"{(KERNEL_LIMIT - PROGRAM_BASE) >> 20} MB kernel area")
            if builtins: print(f"  {len(builtins)} built-in programs, {len(bundle)} bytes at 0x{bundle_address(addrs[-1] - PROGRAM_BASE):X}")
            print(f"  run it:  python3 {os.path.relpath(__file__)} vbox {outp}")
            return 0
        if args.command == "run":
            if not args.no_banner: print(BANNER, file=sys.stderr)
            disk = read_disk_image(args.disk) if args.disk else None
            video = ((meta.video if meta and meta.video[0] else (1024, 768)) if args.png else None)
            emu = Emulator(items, timer=args.timer, raw_cr=args.raw_cr, trace=args.trace, disk=disk, bundle=bundle,
                           video=video, sound=bool(args.wav))
            why = emu.run(args.max_steps)
            if args.wav: emu.ac97.wav(args.wav); print(f"\n[sound written to {args.wav}]", file=sys.stderr)
            if args.png: emu.png(args.png); print(f"\n[screen written to {args.png}]", file=sys.stderr)
            sys.stdout.flush()
            if args.screen: print("\n----- VGA screen -----\n" + emu.screen() + "\n----------------------")
            if why not in ("halted", "program returned"): print(f"\n[{why}]", file=sys.stderr)
            return 0 if why in ("halted", "program returned", "input exhausted") else 1
    except CATGError as e:
        print("error: " + str(e), file=sys.stderr); return 1
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:                  # e.g. output piped into `head`
        try: sys.stdout = None
        finally: os._exit(0)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr); sys.exit(130)
