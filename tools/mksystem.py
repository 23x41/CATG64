#!/usr/bin/env python3
"""Build the system opcode book: MANUALS/CATG64-system-opcodes.pdf

    python3 tools/mksystem.py              build the PDF
    python3 tools/mksystem.py --hw         first run every new or changed hw example on
                                           a real CPU, in a temporary VirtualBox VM of its own
    python3 tools/mksystem.py --only lgdt  a sample: cover, that chapter, its answers

A print-only book (no links) about the 14 CPU and system opcodes.  The text is
in tools/sysbook/*.html, plain HTML plus a few tags this file expands:

    <run id="lgdt-1" expect="..." hw/>    tools/sysbook/examples/lgdt-1.aa: run on the
                                          emulator at build time; the page shows what it
                                          printed.  With hw the page also shows the
                                          recorded output of a real CPU (hw.json).
                                          timer: with timer interrupts.  noemu="why":
                                          the emulator cannot run it.
    <nasm>  <cc>                          assembled by nasm / compiled by gcc
    <term>                                a listing that is only shown
    <bits>                                a bit-field diagram: "hi lo label colour" lines
    <note kind="...">                     a call-out
    <plain>                               "In plain words": the same thing without jargon
    <answer>                              collected into the back of the book

The build stops when an example fails, prints something else, or has changed
since it was recorded on hardware.  Chromium prints the text on a transparent
page; a second document of full-bleed dark pages (grid, helix, header, page
number) is printed to match and laid underneath.
"""
import argparse, functools, hashlib, html, http.server, json, math, os, re, shutil, subprocess, sys, tempfile
import textwrap, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C                                                   # noqa: E402
from mkpdf import Chrome, Quiet, CHROME                              # noqa: E402
from mkcoders import AMINO, CODE, OP, ORDER, SYM, gene_note, hl, x86_bytes   # noqa: E402

SRC = os.path.join(ROOT, "tools", "sysbook")
HWFILE = os.path.join(SRC, "hw.json")
OUT = os.path.join(ROOT, "MANUALS", "CATG64-system-opcodes.pdf")
TITLE = "CATG64: CPU & System Opcodes"
VMNAME = "catg64-sysbook-check"
esc = html.escape

NEON = {"cyan": "#00f0ff", "pink": "#ff2bd6", "violet": "#a07bff", "green": "#39ff8e", "amber": "#ffc94d",
        "red": "#ff5a5a", "blue": "#4d8dff", "dim": "#3a3560"}
# the sections around the chapters: key -> (name in the page header and contents, accent)
PARTS = {"foundations": ("Foundations", "cyan"), "together": ("Putting it together", "pink"), "reference": ("Reference tables", "amber"),
         "glossary": ("Glossary", "green")}
# the 14 chapters, in book order, and the accent each one is printed in
CHAPTERS = {"START": "green", "WAIT": "blue", "CLI": "red", "STI": "green", "INT": "amber", "LIDT": "violet",
            "LGDT": "cyan", "LTR": "blue", "GETREG": "green", "SETREG": "pink", "RDMSR": "cyan", "WRMSR": "amber",
            "CPUID": "violet", "CTXSW": "pink"}

BLURB = {"START": "the instruction that does nothing, and why that is useful", "WAIT": "sleep until something happens",
         "CLI": "close the door to interrupts", "STI": "open it again, one instruction late", "INT": "ring the bell yourself",
         "LIDT": "tell the CPU whom to call", "LGDT": "tell the CPU who may do what", "LTR": "give the CPU a safe place to stand",
         "GETREG": "read the machine's own state", "SETREG": "change it", "RDMSR": "read one of hundreds of numbered registers",
         "WRMSR": "change one", "CPUID": "ask the processor what it is", "CTXSW": "put one program down and pick up another"}

X86 = {"START": "nop", "WAIT": "hlt", "CLI": "cli", "STI": "sti", "INT": "int n", "LIDT": "lidt", "LGDT": "lgdt", "LTR": "ltr",
       "GETREG": "mov r, crN", "SETREG": "mov crN, r", "RDMSR": "rdmsr", "WRMSR": "wrmsr", "CPUID": "cpuid", "CTXSW": "mov rsp, ..."}
RING = {n: "no" for n in CHAPTERS} | {"START": "yes", "INT": "if DPL = 3", "CPUID": "yes", "CTXSW": "yes", "GETREG": "only 16-19", "SETREG": "only 16-18"}

CSS = r"""
@page { size: A4; margin: 22mm 18mm 20mm 24mm; }
* { box-sizing: border-box; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
body { font-family: Lato, "DejaVu Sans", sans-serif; font-size: 13px; line-height: 1.52; color: #d9d6ec; }
h1, h2, h3, .sans { font-family: "DejaVu Sans", sans-serif; color: #fff; }
code, pre, .mono { font-family: "Fira Code", "DejaVu Sans Mono", monospace; font-variant-ligatures: none;
                   font-feature-settings: "liga" 0, "calt" 0; }
code { font-size: 0.87em; color: #8df3ff; background: #15122b; padding: 0.5px 4px; border-radius: 3px; }
b, strong { color: #fff; } em { color: #ffb3ef; font-style: italic; }
section.chap { break-before: page; --ac: #00f0ff; }
h2 { font-size: 18px; margin: 24px 0 9px; padding-bottom: 5px; break-after: avoid; border-bottom: 1px solid #2b2650; }
h2 .n { color: var(--ac); margin-right: 9px; font-family: "Fira Code"; font-weight: 600; }
h3 { font-size: 13.5px; margin: 17px 0 5px; color: var(--ac); break-after: avoid; }
p { margin: 0 0 9px; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 10px; padding-left: 21px; } li { margin-bottom: 5px; } li::marker { color: var(--ac); }
table { border-collapse: collapse; width: 100%; margin: 6px 0 13px; font-size: 11.6px; }
th { text-align: left; font: 700 9px "DejaVu Sans"; letter-spacing: 1px; text-transform: uppercase; color: var(--ac);
     border-bottom: 1.5px solid #3a3560; padding: 5px 7px; }
td { border-bottom: 1px solid #231f42; padding: 5px 7px; vertical-align: top; }
tr { break-inside: avoid; } thead { display: table-header-group; }
td code { white-space: nowrap; }
table:not(:has(tr:nth-of-type(12))):not(:has(tbody > tr:nth-child(11))) { break-inside: avoid; }
pre { font-size: 11px; line-height: 1.5; margin: 0; padding: 10px 13px; background: #0d0a1d; color: #d9d6ec;
      white-space: pre-wrap; overflow-wrap: anywhere; }
pre .c { color: #857fae; font-style: italic; } pre .s { color: #ffd166; } pre .l { color: #ff7ae5; } pre .d { color: #9cbcff; }
pre .n { color: #7ee8a5; } pre .o { color: #4de3f0; font-weight: 600; } pre .m { color: #c9a7ff; } pre .k { color: #4de3f0; }
.lst { margin: 8px 0 13px; border: 1px solid #2b2650; border-radius: 6px; overflow: hidden; break-inside: avoid; }
p:has(+ .lst), p:has(+ figure) { break-after: avoid; }
.lst .bar { font: 700 8.6px "DejaVu Sans"; letter-spacing: 1.4px; text-transform: uppercase; color: #a9a3cf;
            background: #17132f; padding: 5px 13px; display: flex; justify-content: space-between; }
.lst .bar i { font-style: normal; color: var(--ac); }
.lst .outs { display: flex; border-top: 1px solid #2b2650; }
.lst .outs > div { flex: 1; } .lst .outs > div + div { border-left: 1px solid #2b2650; }
.lst .outs .bar { background: #0f1a1c; color: #39ff8e; } .lst .outs .hw .bar { background: #1d1020; color: #ff7ae5; }
.lst .outs pre { background: #0a0f14; color: #b9ffd8; } .lst .outs .hw pre { background: #120a16; color: #ffd2f6; }
.note { border-left: 3px solid var(--nc); background: #12102a; border-radius: 0 6px 6px 0; padding: 9px 13px; margin: 11px 0 14px;
        break-inside: avoid; }
.note .t { font: 700 9px "DejaVu Sans"; letter-spacing: 1.5px; text-transform: uppercase; color: var(--nc); margin-bottom: 3px; }
.note p:last-child, .note ul:last-child { margin-bottom: 0; }
figure { margin: 12px 0 15px; break-inside: avoid; } figure svg { display: block; width: 100%; height: auto; }
figcaption { font-size: 11px; color: #a49ecb; margin-top: 5px; }
svg text { white-space: pre; font-family: "Fira Code", monospace; font-variant-ligatures: none; }
svg .lab { font-family: "DejaVu Sans"; }
/* cover */
.cover { height: 250mm; position: relative; padding-top: 38mm; overflow: hidden; }
.cover .big { font: 700 74px/1 "DejaVu Sans"; letter-spacing: -2px; color: #ff2bd6; }
.cover .big i { color: #00f0ff; font-style: normal; }
.cover .t2 { font: 700 33px/1.2 "DejaVu Sans"; color: #fff; margin-top: 12px; }
.cover .sub { font-size: 17px; color: #b7b1dc; margin-top: 13px; max-width: 128mm; }
.cover .ops { position: absolute; bottom: 13mm; left: 0; right: 14mm; display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; }
.cover .ops div { border: 1px solid; border-radius: 6px; padding: 8px 4px 6px; text-align: center; background: #0d0a1d;
                  font: 600 9.5px "Fira Code"; color: #fff; }
.cover .ops b { display: block; font-size: 25px; line-height: 1.15; color: inherit; } .cover .ops small { color: #8f89b8; font-size: 8.5px; }
.cover .foot { position: absolute; bottom: 0; font-size: 10.5px; color: #8f89b8; }
/* chapter opener */
.open .kick { font: 700 9.5px "DejaVu Sans"; letter-spacing: 3px; text-transform: uppercase; color: var(--ac); }
.open .row { display: flex; gap: 20px; align-items: center; margin: 12px 0 15px; }
.open .glyph { width: 128px; height: 128px; flex: none; border: 2px solid var(--ac); border-radius: 14px; background: #0d0a1d;
               display: flex; flex-direction: column; align-items: center; justify-content: center; }
.open .glyph b { font: 600 72px/1 "Fira Code"; color: var(--ac); } .open .glyph span { font: 400 11px "Fira Code"; color: #a49ecb; margin-top: 5px; }
.open h1 { font-size: 45px; line-height: 1; margin: 0; letter-spacing: -1px; }
.open .full { font-size: 17px; color: #fff; margin-top: 7px; } .open .eff { font: 400 13px "Fira Code"; color: var(--ac); margin-top: 5px; }
.facts { display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid #2b2650; border-radius: 7px; overflow: hidden; margin-bottom: 15px; }
.facts div { padding: 8px 11px; background: #0d0a1d; } .facts div + div { border-left: 1px solid #2b2650; }
.facts .k { display: block; font: 700 8px "DejaVu Sans"; letter-spacing: 1.2px; text-transform: uppercase; color: #8f89b8; }
.facts .v { font: 600 13.5px "Fira Code"; color: #fff; } .facts small { color: #a49ecb; font-weight: 400; font-size: 10px; }
.open:has(.part) { margin-bottom: 14px; } .open .part { margin-top: 10px; }
.lede { font-size: 16.5px; line-height: 1.5; color: #fff; margin-bottom: 14px; }
/* genetics */
.plain { border: 1px dashed #6f8f3a; border-radius: 9px; background: #10150c; color: #e6f5c8; padding: 8px 13px 9px; margin: 9px 0 13px;
         break-inside: avoid; font-size: 13px; }
.plain > span { display: block; font: 700 8.8px "DejaVu Sans"; letter-spacing: 1.5px; text-transform: uppercase; color: #c3f53c; margin-bottom: 2px; }
.plain code { background: #1b2410; color: #d8ff8a; } .plain em { color: #fff; }
.lst .outs .no p { margin: 0; padding: 10px 13px; font-size: 11.3px; color: #a49ecb; } .lst .outs .no .bar { background: #17132f; color: #8f89b8; }
.part { font: 700 34px/1.15 "DejaVu Sans"; color: #fff; margin: 4px 0 6px; letter-spacing: -.5px; }
.index { columns: 3; column-gap: 22px; font-size: 11px; line-height: 1.5; } .index div { break-inside: avoid; padding-left: 10px; text-indent: -10px; }
.index span { color: var(--ac); font-family: "Fira Code"; font-size: 9.6px; }
dl { margin: 0; } dt { font-weight: 700; color: var(--ac); margin-top: 8px; break-after: avoid; } dd { margin: 0 0 0 0; break-inside: avoid; }
.gene { border: 1px solid #2b2650; border-radius: 8px; padding: 13px 15px; background: #0d0a1d; break-inside: avoid; margin: 8px 0 12px; }
.mut { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin: 8px 0; font: 400 10.5px "Fira Code"; }
.mut div { background: #17132f; border-radius: 4px; padding: 4px 8px; border-left: 2px solid #3a3560; }
.mut .syn { border-color: #39ff8e; background: #0e2420; } .mut .stp { border-color: #ff5a5a; background: #2a1020; } .mut span { color: #a49ecb; }
.small { font-size: 11.3px; color: #a49ecb; }
.q { break-inside: avoid; } .q > li { margin-bottom: 8px; break-inside: avoid; }
.toc { font-size: 12.6px; } .toc td { border: none; padding: 3.6px 6px; } .toc td.pg { text-align: right; font-family: "Fira Code"; width: 40px; color: #fff; }
.toc td.g { width: 30px; font: 600 15px "Fira Code"; text-align: center; padding: 0; } .toc td.nm { width: 92px; font-weight: 700; color: #fff; }
.toc tr.pt td { padding-top: 15px; font: 700 10px "DejaVu Sans"; letter-spacing: 2px; text-transform: uppercase; color: var(--ac); }
a { color: inherit; text-decoration: none; }
#anchors { position: absolute; font-size: 1px; color: transparent; }
"""


# ---------------------------------------------------------------------
# examples
# ---------------------------------------------------------------------
def emulate(tmp, name, code, expect, timer=False):
    src = os.path.join(tmp, f"{name}.aa")
    with open(src, "w") as f: f.write(code + "\n")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "run", "--no-banner",
                        *(["--timer", "997"] if timer else []), src],
                       capture_output=True, text=True, timeout=600)
    out = r.stdout.rstrip()
    if r.returncode or expect not in out:
        raise SystemExit(f"mksystem: example {name} failed (exit {r.returncode}), wanted {expect!r}:\n{r.stdout}{r.stderr}")
    return out


def on_hardware(tmp, name, code, seconds=7):
    """Boot the example in a VM of our own (no network, no window), read COM1, delete the VM."""
    src, img, ser = (os.path.join(tmp, name + e) for e in (".hw.aa", ".img", ".txt"))
    with open(src, "w") as f: f.write(code + "\n")
    tool = [sys.executable, os.path.join(ROOT, "CATG64.py")]
    vbm = lambda *a: subprocess.run(["VBoxManage", *a], capture_output=True, text=True)   # noqa: E731
    subprocess.run([*tool, "build", src, "-o", img, "--floppy"], check=True, capture_output=True)
    try:
        subprocess.run([*tool, "vbox", img, "--name", VMNAME, "--memory", "256", "--no-net", "--headless", "--serial", ser],
                       check=True, capture_output=True)
        time.sleep(seconds)
        state = re.search(r'^VMState="(\w+)"', vbm("showvminfo", VMNAME, "--machinereadable").stdout, re.M).group(1)
        vbm("controlvm", VMNAME, "poweroff"); time.sleep(2)
        out = open(ser, errors="replace").read().replace("\r", "").rstrip()
    finally:
        vbm("controlvm", VMNAME, "poweroff"); time.sleep(0.5)
        vbm("unregistervm", VMNAME, "--delete")
    return out + ("\n[triple fault: the machine is dead]" if state == "gurumeditation" else "")


def sha(code): return hashlib.sha256(code.encode()).hexdigest()[:16]


def check_nasm(tmp, code):
    p = os.path.join(tmp, "x.asm")
    with open(p, "w") as f: f.write(("" if re.search(r"^\s*bits ", code, re.M | re.I) else "bits 64\n") + code + "\n")
    r = subprocess.run(["nasm", "-f", "elf64", "-o", p + ".o", p], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"mksystem: nasm refused:\n{code}\n{r.stderr}")


def check_c(tmp, code):
    p = os.path.join(tmp, "x.c")
    with open(p, "w") as f: f.write(code + "\n")
    r = subprocess.run(["gcc", "-c", "-O2", "-Wall", "-Werror", "-ffreestanding", "-mno-red-zone", "-Wno-unused-function",
                        "-o", p + ".o", p], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"mksystem: gcc refused:\n{code}\n{r.stderr}")


def paint(code, comment, words):
    tok = re.compile(rf'({comment})|("(?:\\.|[^"\\])*")|(\b(?:0x[0-9A-Fa-f]+|\d+)\b)|(\b(?:{words})\b)|([A-Za-z_.%][\w.]*:(?!:))', re.M)
    out, last = [], 0
    for m in tok.finditer(code):
        out.append(esc(code[last:m.start()])); last = m.end()
        out.append(f'<span class="{"csnkl"[m.lastindex - 1]}">{esc(m.group(0))}</span>')
    return "".join(out) + esc(code[last:])


ASMW = ("mov|add|sub|lgdt|lidt|sgdt|sidt|ltr|str|push|pop|lea|retfq|retf|ret|iretq|int|cli|sti|hlt|jmp|call|cpuid|rdmsr|wrmsr|"
        "xor|and|or|shl|shr|pushfq|popfq|rdrand|jc|jnc|jz|jnz|cmp|test|nop|dq|dd|dw|db|align|section|bits|equ|global|swapgs|syscall|sysretq")
CW = ("struct|static|inline|void|const|unsigned|int|long|char|if|else|for|while|return|sizeof|typedef|asm|volatile|"
      "uint8_t|uint16_t|uint32_t|uint64_t|include|define|__attribute__|packed|aligned")


# ---------------------------------------------------------------------
# drawings
# ---------------------------------------------------------------------
def bits_svg(spec, width, offsets=False, per=32):
    """Rows of 32 (or fewer) bits; each field line is: hi lo colour label.
    offsets: number from the left instead, for a structure drawn byte by byte."""
    num = (lambda b: width - 1 - b) if offsets else (lambda b: b)
    fields = []
    for ln in spec.strip().splitlines():
        hi, lo, col, *lab = ln.split(None, 3)
        fields.append((int(hi), int(lo), NEON[col], lab[0] if lab else ""))
    per = min(width, per); rows = math.ceil(width / per); W = 720; cw = W / per
    H = rows * 58
    s = [f'<svg viewBox="0 0 {W} {H}">']
    for hi, lo, col, lab in fields:
        for r in range(rows):
            top, bot = width - 1 - r * per, width - (r + 1) * per
            a, b = min(hi, top), max(lo, bot)
            if a < b: continue
            x, w, y = (top - a) * cw, (a - b + 1) * cw, r * 58 + 16
            s.append(f'<rect x="{x + 1:.1f}" y="{y}" width="{w - 2:.1f}" height="31" rx="3" fill="{col}" fill-opacity=".14" stroke="{col}"/>')
            fs = min(12, (w - 5) / (0.62 * max(len(lab), 1)))
            s.append(f'<text x="{x + w / 2:.1f}" y="{y + 20}" font-size="{fs:.1f}" fill="#fff" text-anchor="middle">{esc(lab)}</text>')
            s.append(f'<text x="{x + 3:.1f}" y="{y - 4}" font-size="8.5" fill="#8f89b8">{num(a)}</text>')
            if a != b: s.append(f'<text x="{x + w - 3:.1f}" y="{y - 4}" font-size="8.5" fill="#8f89b8" text-anchor="end">{num(b)}</text>')
    return "".join(s) + "</svg>"


def helix(h, seed, col):
    """A double helix down the outside margin, one codon colour per rung."""
    cols = ["#00f0ff", "#ff2bd6", "#39ff8e", "#ffc94d"]
    s, a, b, n = [], [], [], 150
    for i in range(n + 1):
        y, t = i * h / n, i * 0.21 + seed
        a.append(f"{30 + 13 * math.sin(t):.1f},{y:.1f}"); b.append(f"{30 - 13 * math.sin(t):.1f},{y:.1f}")
        if i % 3 == 0 and abs(math.sin(t)) > 0.25:
            c1, c2 = cols[(i * 7 + int(seed * 10)) % 4], cols[((i * 7 + int(seed * 10)) % 4) ^ 1]
            x1, x2 = 30 + 13 * math.sin(t), 30 - 13 * math.sin(t)
            s.append(f'<path d="M{x1:.1f} {y:.1f}H30" stroke="{c1}" stroke-opacity=".5"/><path d="M30 {y:.1f}H{x2:.1f}" stroke="{c2}" stroke-opacity=".5"/>')
    return (f'<g fill="none" stroke-width="1.6">{"".join(s)}<polyline points="{" ".join(a)}" stroke="{col}" stroke-opacity=".75"/>'
            f'<polyline points="{" ".join(b)}" stroke="#a07bff" stroke-opacity=".55"/></g>')


def underlay(info):
    """One full-bleed page per page of the book: (header text, accent colour, cover?)."""
    out = []
    for i, (head, col, cover) in enumerate(info):
        W, H = 794, 1123
        p = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#07060f"/>',
             '<path d="' + "".join(f"M{x} 0V{H}" for x in range(0, W, 38)) + "".join(f"M0 {y}H{W}" for y in range(0, H, 38))
             + '" stroke="#100d22" stroke-width="1"/>']
        p.append(f'<g transform="translate({690 if cover else 12} 0){" scale(1.5 1)" if cover else ""}" opacity="{0.95 if cover else 0.6}">{helix(H, i * 1.3, col)}</g>')
        if not cover:
            p.append(f'<path d="M91 60H726" stroke="{col}" stroke-opacity=".55"/><g font-family="DejaVu Sans" font-size="8.5" letter-spacing="1.6" fill="#8f89b8">'
                     f'<text x="91" y="50">CATG64 · CPU &amp; SYSTEM OPCODES</text><text x="726" y="50" text-anchor="end" fill="{col}">{esc(head.upper())}</text></g>'
                     f'<text x="726" y="1082" font-family="Fira Code" font-size="11" fill="{col}" text-anchor="end">{i + 1}</text>')
        out.append("".join(p) + "</svg>")
    return ('<!doctype html><meta charset="utf-8"><style>@page{size:A4;margin:0}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}'
            'body{margin:0}svg{display:block;width:210mm;height:296.9mm;break-after:page}svg:last-child{break-after:auto}</style>' + "".join(out))


# ---------------------------------------------------------------------
# pages
# ---------------------------------------------------------------------
class Book:
    def __init__(self, tmp, hw):
        self.tmp, self.record = tmp, hw
        self.hw = json.load(open(HWFILE)) if os.path.exists(HWFILE) else {}
        self.answers, self.used = [], set()

    def attrs(self, s): return {k: (v if eq else True) for k, eq, v in re.findall(r'(\w+)(=)?(?:"([^"]*)")?', s)}

    def listing(self, left, right, body, tail=""):
        return (f'<div class="lst"><div class="bar"><span>{left}</span><i>{right}</i></div><pre>{body}</pre>{tail}</div>')

    def run(self, a):
        name = a["id"]
        code = open(os.path.join(SRC, "examples", name + ".aa"), encoding="utf-8").read().strip("\n")
        self.used.add(name)
        wide = max(map(len, code.split("\n")))
        if wide > 88: raise SystemExit(f"mksystem: {name} has a line of {wide} characters; 88 fit")
        cols = []
        if "noemu" in a:
            cols.append(f'<div class="no"><div class="bar"><span>Emulator</span></div><p>{a["noemu"]}</p></div>')
        else:
            out = emulate(self.tmp, name, code, html.unescape(a.get("expect", "")), "timer" in a)
            cols.append(f'<div><div class="bar"><span>Emulator prints</span></div><pre>{esc(out.strip(chr(10)))}</pre></div>')
        if a.get("hw"):
            rec = self.hw.get(name)
            if self.record and (not rec or rec["src"] != sha(code)):
                print(f"  {name}: booting it on a real CPU ...", flush=True)
                rec = self.hw[name] = {"src": sha(code), "out": on_hardware(self.tmp, name, code)}
                with open(HWFILE, "w") as f: json.dump(self.hw, f, indent=1, sort_keys=True); f.write("\n")
            if not rec or rec["src"] != sha(code):
                raise SystemExit(f"mksystem: {name} changed since it ran on hardware; build once with --hw")
            if html.unescape(a.get("hwexpect", a.get("expect", ""))) not in rec["out"]:
                raise SystemExit(f"mksystem: {name} on hardware printed:\n{rec['out']}")
            cols.append(f'<div class="hw"><div class="bar"><span>Real CPU prints</span></div><pre>{esc(rec["out"].strip(chr(10)))}</pre></div>')
        return self.listing("CATG64", esc(a.get("title", "")), hl(code), f'<div class="outs">{"".join(cols)}</div>')

    def expand(self, text, chap):
        def sub(tag, fn):
            nonlocal text
            text = re.sub(rf"<{tag}((?:\s[^>]*)?)>\n?(.*?)</{tag}>", lambda m: fn(self.attrs(m[1]), m[2]), text, flags=re.S)
        raw = lambda s: textwrap.dedent(s).strip("\n")               # noqa: E731
        text = re.sub(r'<run((?:\s+\w+(?:="[^"]*")?)*)\s*/>', lambda m: self.run(self.attrs(m[1])), text)
        sub("plain", lambda a, b: f'<div class="plain"><span>In plain words</span>{b.strip()}</div>')

        def nasm(a, b):
            check_nasm(self.tmp, raw(b)); return self.listing("NASM", esc(a.get("title", "")), paint(raw(b), ";.*$", ASMW))

        def cc(a, b):
            check_c(self.tmp, raw(b)); return self.listing("C", esc(a.get("title", "")), paint(raw(b), r"//.*$|/\*.*?\*/", CW))
        sub("nasm", nasm); sub("cc", cc)
        sub("term", lambda a, b: self.listing(esc(a.get("lang", "terminal")), esc(a.get("title", "")), esc(raw(b))))
        sub("bits", lambda a, b: f'<figure>{bits_svg(b, int(a.get("width", 64)), "offsets" in a, int(a.get("per", 32)))}'
                                 + (f'<figcaption>{a["cap"]}</figcaption>' if "cap" in a else "") + "</figure>")
        kinds = {"key": ("cyan", "Key idea"), "warn": ("red", "Watch out"), "hw": ("pink", "Emulator and real CPU"),
                 "bio": ("green", "In genetics terms"), "hist": ("amber", "A little history"), "tip": ("green", "Tip"), "sec": ("red", "Security")}
        sub("note", lambda a, b: f'<div class="note" style="--nc:{NEON[kinds[a["kind"]][0]]}"><div class="t">{a.get("title", kinds[a["kind"]][1])}</div>{b}</div>')

        def answer(a, b): self.answers.append((chap, b)); return ""
        sub("answer", answer)
        n = 0

        def number(m):
            nonlocal n; n += 1
            return f'<h2 id="{chap.lower()}-{n}"><span class="n">{n}</span>{m[1]}</h2>'
        return re.sub(r"<h2>(.*?)</h2>", number, text)

    def opener(self, name, no, full, lede):
        sym, _, byte, imm, codon, eff = OP[name]
        aa = CODE[codon]; a3, aname = AMINO[aa][:2]
        stack = re.match(r"\([^)]*\)", eff).group(0)
        fact = lambda k, v: f'<div><span class="k">{k}</span><span class="v">{v}</span></div>'    # noqa: E731
        return (f'<div class="open"><div class="kick">Chapter {no} · opcode 0x{byte:02X}</div><div class="row">'
                f'<div class="glyph"><b>{esc(sym)}</b><span>0x{byte:02X}</span></div>'
                f'<div><h1 id="op-{name}">{name}</h1><div class="full">{full}</div><div class="eff">{esc(stack)}</div></div></div></div>'
                f'<div class="facts">{fact("You type", f"{esc(sym)} <small>or {name}</small>")}{fact("Codon", f"{codon} <small>{codon.replace("T", "U")}</small>")}'
                f'{fact("Amino acid", f"{a3} <small>{aname}</small>")}{fact("Machine code", f"{len(C.TEMPLATES[name])} <small>byte{'s' * (len(C.TEMPLATES[name]) > 1)}</small>")}</div>'
                f'<p class="lede">{lede}</p>')

    def genetics(self, name, text):
        codon = OP[name][4]; aa = CODE[codon]; a3, aname, acls, afact = AMINO[aa]
        muts = []
        for i in range(3):
            for b in "ACGT":
                if b == codon[i]: continue
                c2 = codon[:i] + b + codon[i + 1:]; o2 = C.CODON_TO_OP[c2]
                cls = "syn" if CODE[c2] == aa else "stp" if CODE[c2] == "*" else ""
                muts.append(f'<div class="{cls}">{c2} <b>{o2}</b> <span>{AMINO[CODE[c2]][0]}</span></div>')
        return (f'<div class="gene"><h3 style="margin-top:0">{codon} → {aname} ({a3}, {aa if aa != "*" else "stop"})</h3>'
                f'<p>{acls[0].upper() + acls[1:]}. {afact}</p>{text}<h3>One base away</h3><div class="mut">{"".join(muts)}</div>'
                f'<p class="small">Green: same amino acid, a silent mutation in a cell. Red: a stop codon. The opcode changes every time.</p>'
                f'<h3>When arbitrary DNA is run as a gene</h3><p style="margin:0">{gene_note(name)}</p></div>')

    def emitted(self, name):
        asm = C.TEMPLATE_ASM[name].replace("strict qword 0", "imm64").replace("db 0xCD, 0x00", "int imm8")
        return self.listing("What the compiler emits", f"{len(C.TEMPLATES[name])} byte{'s' * (len(C.TEMPLATES[name]) > 1)}",
                            paint(asm, ";.*$", ASMW) + f'\n\n<span class="c">{x86_bytes(name)}</span>')

    def chapter(self, name):
        path = os.path.join(SRC, f"{name.lower()}.html")
        meta, text = open(path, encoding="utf-8").read().split("\n---\n", 1)
        meta = dict(ln.split(": ", 1) for ln in meta.strip().splitlines())
        text = re.sub(r"<genetics>(.*?)</genetics>", lambda m: self.genetics(name, m[1]), text, flags=re.S)
        text = text.replace("<emitted/>", self.emitted(name))
        no = list(CHAPTERS).index(name) + 1
        return (f'<section class="chap" style="--ac:{NEON[CHAPTERS[name]]}">{self.opener(name, no, meta["full"], meta["lede"])}'
                f'{self.expand(text, name)}</section>')

    def optable(self):
        rows = "".join(f'<tr><td><code>{esc(SYM[n])}</code></td><td><b>{n}</b></td><td><code>{OP[n][4]}</code></td><td>{AMINO[CODE[OP[n][4]]][0]}</td>'
                       f'<td><code>{esc(re.match(r"[(][^)]*[)]", OP[n][5]).group(0))}</code></td><td><code>{X86[n]}</code></td><td>{len(C.TEMPLATES[n])}</td><td>{RING[n]}</td></tr>'
                       for n in CHAPTERS)
        return (f'<table><thead><tr><th>Type</th><th>Name</th><th>Codon</th><th>Amino</th><th>Stack</th><th>x86-64</th><th>Bytes</th><th>Ring 3?</th></tr></thead>{rows}</table>')

    def part(self, key):
        """A section that is not an opcode: _key.html, its h2 headings numbered like a chapter's."""
        meta, text = open(os.path.join(SRC, f"_{key}.html"), encoding="utf-8").read().split("\n---\n", 1)
        meta = dict(ln.split(": ", 1) for ln in meta.strip().splitlines())
        text = text.replace("<optable/>", self.optable())
        return (f'<section class="chap" style="--ac:{NEON[PARTS[key][1]]}"><div class="open"><div class="kick">{meta["kick"]}</div>'
                f'<h1 class="part" id="part-{key}">{meta["title"]}</h1></div><p class="lede">{meta["lede"]}</p>{self.expand(text, key)}</section>')


def cover(sample):
    ops = "".join(f'<div style="border-color:{NEON[c]}"><b style="color:{NEON[c]}">{esc(SYM[n])}</b>{n}<br><small>{OP[n][4]}</small></div>'
                  for n, c in CHAPTERS.items())
    return (f'<section class="cover"><div class="big">CATG<i>64</i></div><div class="t2">CPU &amp; System<br>Opcodes</div>'
            f'<div class="sub">Fourteen instructions that run the machine itself: what they do, why they exist, how real systems use them, '
            f'and how they go wrong.</div><div class="ops">{ops}</div>'
            f'<div class="foot">Version {C.VERSION}{" · sample chapter" if sample else ""} · every CATG64 program in this book was run to print the output shown</div></section>')


def contents(names, pages):
    """The contents table; pages is empty on the first pass, with the same number of rows."""
    pg = lambda k: f'<td class="pg">{pages[k] + 1 if k in pages else ""}</td>'          # noqa: E731
    row = lambda k, t: f'<tr><td class="g"></td><td colspan="2"><b>{t}</b></td>{pg(k)}</tr>'   # noqa: E731
    rows = ['<tr class="pt"><td colspan="4">Part 1 · Before we start</td></tr>', row("part-foundations", "Foundations"),
            '<tr class="pt"><td colspan="4">Part 2 · The fourteen opcodes</td></tr>']
    for n in names:
        c = NEON[CHAPTERS[n]]
        rows.append(f'<tr><td class="g" style="color:{c}">{esc(SYM[n])}</td><td class="nm">{n}</td><td>{BLURB[n]}</td>{pg("op-" + n)}</tr>')
    rows += ['<tr class="pt"><td colspan="4">Part 3 · Putting it together</td></tr>', row("part-together", "A heartbeat, two programs at once, and a trip to ring 3"),
             '<tr class="pt"><td colspan="4">At the back</td></tr>', row("answers", "Answers to the exercises"), row("part-reference", "Reference tables"),
             row("part-glossary", "Glossary"), row("index", "Index")]
    return f'<section class="chap"><h1 class="part" id="contents">Contents</h1><table class="toc">{"".join(rows)}</table></section>'


def index(texts, first, last):
    """Where each term of index.txt is used most: the pages with the most mentions, at most six."""
    out = []
    for ln in open(os.path.join(SRC, "index.txt"), encoding="utf-8"):
        if not ln.strip() or ln.startswith("#"): continue
        name, _, pats = ln.strip().partition("=")
        rx = re.compile("|".join(rf"(?<![\w-]){p.strip()}(?![\w-])" for p in (pats or re.escape(name)).split("|")), 0 if pats or name.isupper() else re.I)
        hits = sorted(((len(rx.findall(t)), -i) for i, t in enumerate(texts) if first <= i < last), reverse=True)
        best = sorted(-i + 1 for n, i in hits[:6] if n and n * 4 >= hits[0][0])
        if texts and not best: raise SystemExit(f"mksystem: the index term {name.strip()!r} is not in the book")
        out.append(f'<div>{esc(name.strip())} <span>{", ".join(map(str, best))}</span></div>')
    return f'<section class="chap" style="--ac:{NEON["cyan"]}"><h1 class="part" id="index">Index</h1><div class="index">{"".join(out)}</div></section>'


def document(names, book, sample):
    """The sections as HTML; None stands for the contents and the index, which need page numbers."""
    body = [cover(sample)]
    if not sample: body += [None, book.part("foundations")]
    body += [book.chapter(n) for n in names]
    if not sample: body.append(book.part("together"))
    ans = "".join(f'<h3>{PARTS[n][0] if n in PARTS else n}</h3><ol class="q">{"".join(b for c, b in book.answers if c == n)}</ol>'
                  for n in ["foundations", *names, "together"] if any(c == n for c, _ in book.answers))
    body.append(f'<section class="chap" style="--ac:{NEON["violet"]}"><h1 class="part" id="answers">Answers to the exercises</h1>{ans}</section>')
    if not sample: body += [book.part("reference"), book.part("glossary"), None]
    return body


def assemble(body, names, pages, texts):
    if body[1] is None:
        body = [*body[:1], contents(names, pages), *body[2:-1], index(texts, pages.get("part-foundations", 0), pages.get("answers", 0))]
    ids = re.findall(r'<h[12][^>]* id="([^"]+)"', "".join(body))
    nav = "".join(f'<a href="#{i}">.</a>' for i in ids)             # makes Chromium write a destination for each heading
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{CSS}</style><body><div id="anchors">{nav}</div>{"".join(body)}</body></html>', ids


def to_pdf(br, port, site, text, path):
    import base64
    with open(os.path.join(site, "m.html"), "w", encoding="utf-8") as f: f.write(text)
    br.load(f"http://127.0.0.1:{port}/m.html")
    r = br.send("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True, "transferMode": "ReturnAsBase64"})
    with open(path, "wb") as f: f.write(base64.b64decode(r["data"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only"); ap.add_argument("--hw", action="store_true"); ap.add_argument("-o", "--output", default=OUT)
    args = ap.parse_args()
    if not CHROME: raise SystemExit("mksystem: needs chromium")
    from pypdf import PdfReader, PdfWriter
    names = [args.only.upper()] if args.only else list(CHAPTERS)
    with tempfile.TemporaryDirectory() as d:
        print("running the examples ...")
        book = Book(d, args.hw)
        body = document(names, book, bool(args.only))
        if not args.only:
            idle = {f[:-3] for f in os.listdir(os.path.join(SRC, "examples"))} - book.used
            if idle: raise SystemExit(f"mksystem: examples no page uses: {sorted(idle)}")
        site = os.path.join(d, "site"); os.makedirs(site)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site)) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            br = Chrome(os.path.join(d, "chrome"))
            try:
                top, under = os.path.join(d, "top.pdf"), os.path.join(d, "under.pdf")
                dests, texts = {}, []
                for rnd in range(1 if args.only else 2):              # the second pass knows the page numbers
                    text, ids = assemble(body, names, dests, texts)
                    to_pdf(br, srv.server_address[1], site, text, top)
                    rd, old = PdfReader(top), dests
                    dests = {k.lstrip("/"): rd.get_destination_page_number(v) for k, v in rd.named_destinations.items()}
                    texts = [re.sub(r"\s+", " ", p.extract_text() or "") for p in rd.pages] if not args.only else []
                lost = [i for i in ids if i not in dests]
                if lost: raise SystemExit(f"mksystem: no page found for {lost}")
                if old and old != dests: raise SystemExit("mksystem: the page numbers moved between the passes")
                starts = sorted([(dests[f"op-{n}"], f"{n} · {OP[n][4]}", CHAPTERS[n]) for n in names]
                                + [(dests[f"part-{k}"], *v) for k, v in PARTS.items() if f"part-{k}" in dests]
                                + [(dests[k], t, c) for k, t, c in (("contents", "Contents", "cyan"), ("answers", "Answers", "violet"), ("index", "Index", "cyan")) if k in dests])
                info = [("", NEON["cyan"], True)]
                for p in range(1, len(rd.pages)):
                    _, head, col = [x for x in starts if x[0] <= p][-1]
                    info.append((head, NEON[col], False))
                to_pdf(br, srv.server_address[1], site, underlay(info), under)
            finally:
                br.close(); srv.shutdown()
        ur = PdfReader(under)
        if len(ur.pages) != len(rd.pages): raise SystemExit(f"mksystem: {len(rd.pages)} pages of text, {len(ur.pages)} of background")
        w = PdfWriter()
        for bg, pg in zip(ur.pages, rd.pages):
            bg.merge_page(pg)
            if "/Annots" in bg: del bg["/Annots"]                     # no links in this book
            w.add_page(bg)
        for p, t, _ in starts: w.add_outline_item(t.split(" · ")[0], p)
        w.compress_identical_objects()
        for p in w.pages: p.compress_content_streams()
        w.add_metadata({"/Title": TITLE, "/Subject": "The 14 CPU and system opcodes, explained", "/Creator": "tools/mksystem.py"})
        with open(args.output, "wb") as fh: w.write(fh)
    print(f"wrote {args.output}: {len(rd.pages)} pages, {os.path.getsize(args.output) // 1024} KB")


if __name__ == "__main__":
    main()
