#!/usr/bin/env python3
"""Build the runtime.asm book: MANUALS/CATG64-runtime-asm.pdf

    python3 tools/mkruntimebook.py

A print-only book (no links) that explains runtime.asm, the boot sector and
64-bit runtime, line by line.  The text is in tools/runtimebook/*.html, plain
HTML plus a few tags this file expands:

    <src lines="80-91" title="...">   those lines of runtime.asm, with nasm's addresses
    <walk>                            a table, one "80-82 | explanation" per row; the
                                      instructions are filled in from runtime.asm
    <rec name="frame" [part="src"]>   a program in runtimebook/rec/ and what it printed
                                      on COM1 when it was booted on a real CPU
                                      (VirtualBox); part="src" or "out" shows one half
    <term>                            a listing that is only shown
    <bits>                            a bit-field diagram: "hi lo colour label" lines
    <note kind="...">                 a call-out
    <answer>                          collected into the back of the book

Every line of code must be shown and explained: the build stops if one is
missing.  It also stops if runtime.asm is not the version the text was written
for, because the line numbers would be wrong: go through the text, then update
SOURCE_SHA.  Needs nasm, chromium and pypdf.
"""
import base64, functools, hashlib, html, http.server, math, os, re, subprocess, sys, tempfile, textwrap, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C                                                   # noqa: E402
from mkpdf import Chrome, Quiet, CHROME                              # noqa: E402

SRC = os.path.join(ROOT, "tools", "runtimebook")
ASM = os.path.join(ROOT, "runtime.asm")
OUT = os.path.join(ROOT, "MANUALS", "CATG64-runtime-asm.pdf")
SOURCE_SHA = "2252c809fd5674557f40851cb51edac999de57706a56fc8a13251828e4a9f64c"
FIRST = 50                                                           # the code starts here; above it is the header comment
esc = html.escape

NEON = {"cyan": "#00f0ff", "pink": "#ff2bd6", "violet": "#a07bff", "green": "#39ff8e", "amber": "#ffc94d",
        "red": "#ff5a5a", "blue": "#4d8dff", "dim": "#3a3560"}
CHAPTERS = [("picture", "cyan"), ("background", "green"), ("maps", "violet"), ("stage1", "amber"), ("stage2", "pink"),
            ("longmode", "cyan"), ("entry64", "green"), ("interrupts", "violet"), ("crash", "red"), ("connect", "blue"),
            ("explain", "amber"), ("reference", "cyan")]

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
p:has(+ .lst), p:has(+ figure), p:has(+ table) { break-after: avoid; }
.lst .bar { font: 700 8.6px "DejaVu Sans"; letter-spacing: 1.4px; text-transform: uppercase; color: #a9a3cf;
            background: #17132f; padding: 5px 13px; display: flex; justify-content: space-between; }
.lst .bar i { font-style: normal; color: var(--ac); }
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
.open:has(.part) { margin-bottom: 14px; } .open .part { margin-top: 10px; }
.lede { font-size: 16.5px; line-height: 1.5; color: #fff; margin-bottom: 14px; }
.plain { border: 1px dashed #6f8f3a; border-radius: 9px; background: #10150c; color: #e6f5c8; padding: 8px 13px 9px; margin: 9px 0 13px;
         break-inside: avoid; font-size: 13px; }
.plain > span { display: block; font: 700 8.8px "DejaVu Sans"; letter-spacing: 1.5px; text-transform: uppercase; color: #c3f53c; margin-bottom: 2px; }
.plain code { background: #1b2410; color: #d8ff8a; } .plain em { color: #fff; }
.part { font: 700 34px/1.15 "DejaVu Sans"; color: #fff; margin: 4px 0 6px; letter-spacing: -.5px; }
.index { columns: 3; column-gap: 22px; font-size: 11px; line-height: 1.5; } .index div { break-inside: avoid; padding-left: 10px; text-indent: -10px; }
.index span { color: var(--ac); font-family: "Fira Code"; font-size: 9.6px; }
dl { margin: 0; } dt { font-weight: 700; color: var(--ac); margin-top: 8px; break-after: avoid; } dd { margin: 0 0 0 0; break-inside: avoid; }
.small { font-size: 11.3px; color: #a49ecb; }
.q { break-inside: avoid; } .q > li { margin-bottom: 8px; break-inside: avoid; }
.toc { font-size: 12.6px; } .toc td { border: none; padding: 3.6px 6px; } .toc td.pg { text-align: right; font-family: "Fira Code"; width: 40px; color: #fff; }
.toc td.g { width: 30px; font: 600 15px "Fira Code"; text-align: center; padding: 0; } .toc td.nm { width: 92px; font-weight: 700; color: #fff; }
.toc tr.pt td { padding-top: 15px; font: 700 10px "DejaVu Sans"; letter-spacing: 2px; text-transform: uppercase; color: var(--ac); }
a { color: inherit; text-decoration: none; }
#anchors { position: absolute; font-size: 1px; color: transparent; }
.walk td { padding: 4px 7px; } .walk td:first-child { color: #8f89b8; font: 400 10px "Fira Code"; white-space: nowrap; width: 46px; padding-top: 6px; }
.walk td.i { width: 224px; } .walk td.i code { display: block; background: none; padding: 0; font-size: 10.3px; line-height: 1.55; white-space: pre-wrap; color: #d9d6ec; }
.walk .l { color: #ff7ae5; } .walk .n { color: #7ee8a5; } .walk .k { color: #4de3f0; } .walk .s { color: #ffd166; }
pre.asm { font-size: 9.7px; line-height: 1.52; } pre.asm .ln { color: #5d5790; } pre.asm .ad { color: #b48a3c; }
.lst .out { background: #0a0f14; color: #b9ffd8; font-size: 10px; border-top: 1px solid #2b2650; } pre.rec { font-size: 9.8px; line-height: 1.42; }
.lst.long { break-inside: auto; } .lst.long pre { orphans: 8; widows: 6; }
td.ln { white-space: nowrap; } .lst .bar { break-after: avoid; }
.shot { width: 100%; display: block; border: 1px solid #2b2650; border-radius: 6px; image-rendering: pixelated; }
.say { font-size: 14px; line-height: 1.6; } .num td:not(:first-child) { font-family: "Fira Code"; font-size: 10.8px; }
"""

ASMW = ("mov|movzx|movsd|add|adc|sub|lgdt|lidt|push|pop|ret|iretq|int|in|out|cli|sti|cld|hlt|jmp|call|cpuid|rdmsr|wrmsr|"
        "xor|and|or|shl|shr|jc|jnc|jz|jnz|je|jne|jb|jbe|jae|loop|cmp|test|nop|dq|dd|dw|db|align|equ|BITS|ORG|DEFAULT|ABS|times|"
        "inc|dec|div|mul|rep|stosw|stosq|lodsb|a32|short|near|word|dword|byte")


def paint(code, comment, words):
    tok = re.compile(rf'({comment})|("(?:\\.|[^"\\])*")|(\b(?:0x[0-9A-Fa-f]+|\d+)\b)|(\b(?:{words})\b)|([A-Za-z_.%][\w.]*:(?!:))', re.M)
    out, last = [], 0
    for m in tok.finditer(code):
        out.append(esc(code[last:m.start()])); last = m.end()
        out.append(f'<span class="{"csnkl"[m.lastindex - 1]}">{esc(m.group(0))}</span>')
    return "".join(out) + esc(code[last:])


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


def underlay(info, name="RUNTIME.ASM"):
    """One full-bleed dark page per page of the book: (header text, accent colour, cover?)."""
    out = []
    for i, (head, col, cover) in enumerate(info):
        W, H = 794, 1123
        p = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#07060f"/>',
             '<path d="' + "".join(f"M{x} 0V{H}" for x in range(0, W, 38)) + "".join(f"M0 {y}H{W}" for y in range(0, H, 38))
             + '" stroke="#100d22" stroke-width="1"/>']
        p.append(f'<g transform="translate({690 if cover else 12} 0){" scale(1.5 1)" if cover else ""}" opacity="{0.95 if cover else 0.6}">{helix(H, i * 1.3, col)}</g>')
        if not cover:
            p.append(f'<path d="M91 60H726" stroke="{col}" stroke-opacity=".55"/><g font-family="DejaVu Sans" font-size="8.5" letter-spacing="1.6" fill="#8f89b8">'
                     f'<text x="91" y="50">CATG64 · {name}</text><text x="726" y="50" text-anchor="end" fill="{col}">{esc(head.upper())}</text></g>'
                     f'<text x="726" y="1082" font-family="Fira Code" font-size="11" fill="{col}" text-anchor="end">{i + 1}</text>')
        out.append("".join(p) + "</svg>")
    return ('<!doctype html><meta charset="utf-8"><style>@page{size:A4;margin:0}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}'
            'body{margin:0}svg{display:block;width:210mm;height:296.9mm;break-after:page}svg:last-child{break-after:auto}</style>' + "".join(out))


# ---------------------------------------------------------------------
# runtime.asm
# ---------------------------------------------------------------------
class Asm:
    """the source, and the address nasm gives each line"""
    def __init__(self, tmp):
        raw = open(ASM, "rb").read()
        if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
            raise SystemExit("mkruntimebook: runtime.asm has changed since the text was written. Go through "
                             "tools/runtimebook/, fix line numbers and facts, then update SOURCE_SHA.")
        self.lines = [""] + raw.decode().splitlines()
        lst, out = os.path.join(tmp, "rt.lst"), os.path.join(tmp, "rt.bin")
        subprocess.run(["nasm", "-f", "bin", "-o", out, "-l", lst, ASM], check=True)
        if open(out, "rb").read() != C.runtime_bytes(): raise SystemExit("mkruntimebook: CATG64.py has an older runtime: tools/regen.py")
        self.addr = {}
        for ln in open(lst, errors="replace"):
            m = re.match(r"\s*(\d+) ([0-9A-F]{8}) ", ln)
            if m: self.addr.setdefault(int(m[1]), 0x7C00 + int(m[2], 16))
        self.addr[704] = self.addr[703]                              # the stubs' label, then its macro lines (nasm lists
        for n in range(705, 718): self.addr.pop(n, None)             # every copy): no single address
        nxt = None
        for n in range(len(self.lines) - 1, 0, -1):                  # a bare label has the address of what follows it
            if n in self.addr: nxt = self.addr[n]
            elif nxt and re.match(r"[.\w]+:\s*(;.*)?$", self.lines[n]): self.addr[n] = nxt
        self.addr[704] = C_STUBS
        self.need = {n for n in range(FIRST, len(self.lines)) if self.code(n)}
        self.shown, self.told = set(), set()

    def code(self, n): return re.sub(r"\s*;.*$", "", self.lines[n]).strip()

    def check(self):
        for what, have in (("shown", self.shown), ("explained", self.told)):
            miss = sorted(self.need - have)
            if miss: raise SystemExit(f"mkruntimebook: lines of runtime.asm not {what}: {miss}")
        bad = sorted(self.told - self.need)
        if bad: raise SystemExit(f"mkruntimebook: explained, but not code: {bad}")


C_STUBS = 0x7C00 + 0x770


def span(s):
    a, _, b = s.partition("-")
    return range(int(a), int(b or a) + 1)


class Book:
    def __init__(self, asm): self.asm, self.answers = asm, []

    def attrs(self, s): return {k: (v if eq else True) for k, eq, v in re.findall(r'(\w+)(=)?(?:"([^"]*)")?', s)}

    def listing(self, left, right, body, cls=""):
        return f'<div class="lst {cls}"><div class="bar"><span>{left}</span><i>{right}</i></div>{body}</div>'

    def src(self, a):
        A, rows = self.asm, []
        ns = list(span(a["lines"]))
        while ns and not A.lines[ns[-1]].strip(): ns.pop()
        for n in ns:
            A.shown.add(n)
            ad = f"{A.addr[n]:04X}" if n in A.addr and A.code(n) else "    "
            rows.append(f'<span class="ln">{n:3}</span>  <span class="ad">{ad}</span>  {paint(A.lines[n], ";.*$", ASMW)}')
        return self.listing("runtime.asm", esc(a.get("title", "")), f'<pre class="asm">{chr(10).join(rows)}</pre>', "long" if len(ns) > 20 else "")

    def walk(self, body):
        rows = []
        for m in re.finditer(r"^(\d+(?:-\d+)?) \| (.*?)(?=^\d+(?:-\d+)? \| |\Z)", body.strip() + "\n", re.S | re.M):
            ns = [n for n in span(m[1]) if n in self.asm.need]
            if not ns: raise SystemExit(f"mkruntimebook: no code on line {m[1]}")
            self.asm.told.update(ns)
            ins = "\n".join(paint(re.sub(r"(?<!,)\s+", " ", self.asm.code(n)), ";.*$", ASMW) for n in ns)
            rows.append(f'<tr><td>{m[1].replace("-", "–")}</td><td class="i"><code>{ins}</code></td><td>{m[2].strip()}</td></tr>')
        return ('<table class="walk"><thead><tr><th>Line</th><th>Instruction</th><th>What it does and why</th></tr></thead>'
                + "".join(rows) + "</table>")

    def rec(self, a):
        path = os.path.join(SRC, "rec", a["name"])
        code, out = (open(path + e, encoding="utf-8").read().replace("\r", "").strip() for e in (".aa", ".txt"))
        if "grep" in a:
            pick = re.compile(html.unescape(a["grep"])); out = "\n".join(ln for ln in out.splitlines() if pick.search(ln))
        part = a.get("part", "")
        body = ("" if part == "out" else f"<pre class=\"rec\">{paint(code, '#.*$', 'INT|CLI|STI|WAIT')}</pre>") + \
               ("" if part == "src" else f'<pre class="out">{esc(out)}</pre>')
        return self.listing("COM1, real CPU" if part == "out" else "CATG64", esc(a.get("title", "")), body)

    def expand(self, text, chap):
        raw = lambda s: textwrap.dedent(s).strip("\n")               # noqa: E731
        text = re.sub(r"<src ([^>]*)/>", lambda m: self.src(self.attrs(m[1])), text)
        text = re.sub(r"<walk>(.*?)</walk>", lambda m: self.walk(m[1]), text, flags=re.S)
        text = re.sub(r"<rec ([^>]*)/>", lambda m: self.rec(self.attrs(m[1])), text)

        def sub(tag, fn):
            nonlocal text
            text = re.sub(rf"<{tag}((?:\s[^>]*)?)>\n?(.*?)</{tag}>", lambda m: fn(self.attrs(m[1]), m[2]), text, flags=re.S)
        sub("term", lambda a, b: self.listing(esc(a.get("lang", "terminal")), esc(a.get("title", "")), f"<pre>{esc(html.unescape(raw(b)))}</pre>"))
        sub("bits", lambda a, b: f'<figure>{bits_svg(b, int(a.get("width", 64)), "offsets" in a, int(a.get("per", 32)))}'
                                 + (f'<figcaption>{a["cap"]}</figcaption>' if "cap" in a else "") + "</figure>")
        kinds = {"key": ("cyan", "Key idea"), "warn": ("red", "Watch out"), "hw": ("pink", "Seen on a real CPU"),
                 "bio": ("green", "In genetics terms"), "hist": ("amber", "Why it is like this"), "quirk": ("amber", "A quirk")}
        sub("note", lambda a, b: f'<div class="note" style="--nc:{NEON[kinds[a["kind"]][0]]}"><div class="t">{a.get("title", kinds[a["kind"]][1])}</div>{b}</div>')

        def answer(a, b): self.answers.append((chap, b)); return ""
        sub("answer", answer)
        n = 0

        def number(m):
            nonlocal n; n += 1
            return f'<h2 id="{chap}-{n}"><span class="n">{n}</span>{m[1]}</h2>'
        return re.sub(r"<h2>(.*?)</h2>", number, text)

    def chapter(self, no, name, col):
        meta, text = open(os.path.join(SRC, f"{name}.html"), encoding="utf-8").read().split("\n---\n", 1)
        meta = dict(ln.split(": ", 1) for ln in meta.strip().splitlines())
        text = text.replace("@LABELS@", label_rows(self.asm, LABELS)).replace("@DATA@", label_rows(self.asm, DATA))
        return meta, (f'<section class="chap" style="--ac:{NEON[col]}"><div class="open"><div class="kick">{meta["kick"]}</div><div class="row">'
                      f'<div class="glyph"><b>{no}</b><span>{meta["tag"]}</span></div><div><h1 id="ch-{name}" style="font-size:36px;line-height:1.08">{meta["title"]}</h1></div></div></div>'
                      f'<p class="lede">{meta["lede"]}</p>{self.expand(text, name)}</section>')


# what each label is for (the reference chapter): the line and the address come from the assembler
LABELS = {"boot_start": "first byte; jumps over the header", "boot_main": "segments and stack", "boot_flush": "CS is 0 now; save the drive, check for LBA",
          "lba_loop": "load the runtime by sector number", "chs_mode": "get the drive's geometry", "chs_loop": "load the runtime by cylinder, head, sector",
          "loaded": "jump to stage 2", "disk_error": "choose the message", "bios_print_halt": "print SI, then stop",
          "stage2": "CPU check, E820, A20, page tables, the switch", "no_long_mode": "message for a 32-bit CPU",
          "load_high": "program and bundle to 16 MB", "bn_read": "sectors into the bounce buffer", "bn_fail": "message: cannot read the kernel",
          "copy_high": "bounce buffer to high memory, unreal mode", "set_video": "find and set a graphics mode",
          "long_entry": "first 64-bit code: stacks, IDT, PICs, call", "halt_forever": "the end of everything", "isr_stubs": "256 entry points, 16 bytes each",
          "isr_common": "save registers, call the handler", "isr_return": "restore registers, iretq", "isr_default": "no handler: EOI, ignore, or report",
          "exc_puts": "print a text", "exc_hex": "print a hex number", "exc_putc": "one letter to screen and COM1", "exc_ser": "one letter to COM1"}
DATA = {"load_sectors": "runtime sectors, 17", "high_sectors": "program and bundle sectors", "video_w": "wanted width", "video_h": "wanted height",
        "bundle_addr": "where the bundle lands", "msg_disk": "disk read error", "remaining": "stage 1: sectors left", "tries": "stage 1: attempts left",
        "spt": "sectors per track", "heads": "number of heads", "chs_lba": "next sector, CHS loop", "chs_seg": "next segment, CHS loop",
        "dap": "stage 1's disk address packet", "dap_count": "its sector count", "dap_off": "its buffer offset", "dap_seg": "its buffer segment", "dap_lba": "its first sector",
        "bn_left": "stage 2: sectors left", "bn_count": "sectors in this trip", "bn_spt": "sectors per track", "bn_heads": "number of heads",
        "bn_ext": "1 if LBA works", "bn_tries": "attempts left", "vb_mode": "graphics mode being examined", "bn_lba": "next sector", "bn_dest": "next destination",
        "bdap": "stage 2's disk address packet", "bdap_count": "its sector count", "bdap_lba": "its first sector", "msg_bundle": "cannot read the kernel", "msg_nolm": "no 64-bit long mode",
        "gdt": "5 segment descriptors", "gdt_end": "marks the end, for the size", "gdt_ptr": "size and address, for lgdt", "idt_null": "an empty table, for lidt",
        "idt_ptr": "size and address, for lidt", "msg_exc": "CATG64 EXCEPTION", "msg_err": "ERR", "msg_rip": "RIP", "msg_cr2": "CR2", "msg_dsp": "DSP",
        "hexdigits": "0 to F", "runtime_end": "end of the content"}


def label_rows(asm, want):
    have = {m[1]: n for n in range(FIRST, len(asm.lines)) if (m := re.match(r"([a-z]\w*):", asm.lines[n]))}
    if set(have) != set(LABELS) | set(DATA): raise SystemExit(f"mkruntimebook: label tables differ: {set(have) ^ (set(LABELS) | set(DATA))}")
    return "".join(f'<tr><td><code>{k}</code></td><td>{have[k]}</td><td>{asm.addr[have[k]]:04X}</td><td style="font-family:inherit;font-size:inherit">{v}</td></tr>' for k, v in want.items())


def cover():
    steps = [("0x7C00", "Stage 1", "16-bit, 512 bytes", "amber"), ("0x7E00", "Stage 2", "16-bit, BIOS calls", "pink"),
             ("0x82A4", "Long mode", "64-bit, IDT, PIC", "green"), ("0x9370", "Interrupts", "for as long as it runs", "violet")]
    ops = "".join(f'<div style="border-color:{NEON[c]}"><b style="color:{NEON[c]};font-size:19px">{a}</b>{n}<br><small>{t}</small></div>' for a, n, t, c in steps)
    return (f'<section class="cover"><div class="big">runtime<i>.asm</i></div><div class="t2">The code that runs<br>before your code</div>'
            f'<div class="sub">CATG64\'s boot sector and 64-bit runtime, explained from zero: what it is for, how it fits together, '
            f'and what every line does.</div><div class="ops" style="grid-template-columns:repeat(4,1fr)">{ops}</div>'
            f'<div class="foot">CATG64 version {C.VERSION} · every line of code in the file is shown and explained · values marked as recorded were read from a real CPU</div></section>')


def document(book, pages):
    chaps = [(n, c, *book.chapter(i + 1, n, c)) for i, (n, c) in enumerate(CHAPTERS)]
    book.asm.check()
    rows = []
    for i, (n, c, meta, text) in enumerate(chaps):
        rows.append(f'<tr><td style="color:{NEON[c]};font-family:Fira Code">{i + 1}</td><td><b>{meta["title"]}</b><br><span class="small">{meta["toc"]}</span></td>'
                    f'<td class="pg">{pages.get("ch-" + n, 0)}</td></tr>')
    rows.append(f'<tr><td></td><td><b>Answers</b></td><td class="pg">{pages.get("answers", 0)}</td></tr>')
    ans = "".join(f'<h3>{m["title"]}</h3>{"".join(b for k, b in book.answers if k == n)}' for n, _, m, _ in chaps if any(k == n for k, _ in book.answers))
    body = (cover() + f'<section class="chap"><h2 id="contents">Contents</h2><table class="toc">{"".join(rows)}</table>'
            + open(os.path.join(SRC, "howto.html"), encoding="utf-8").read() + "</section>" + "".join(t for *_, t in chaps)
            + f'<section class="chap" style="--ac:{NEON["violet"]}"><h2 id="answers">Answers</h2>{ans}</section>')
    ids = re.findall(r'<h[12] id="([^"]+)"', body)
    nav = "".join(f'<a href="#{i}">.</a>' for i in ids)              # makes Chromium write a destination for each heading
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{CSS}</style><body><div id="anchors">{nav}</div>{body}</body></html>',
            ids, [(n, c, m["title"]) for n, c, m, _ in chaps])


def to_pdf(br, port, site, text, path):
    with open(os.path.join(site, "m.html"), "w", encoding="utf-8") as f: f.write(text)
    br.load(f"http://127.0.0.1:{port}/m.html")
    r = br.send("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True, "transferMode": "ReturnAsBase64"})
    with open(path, "wb") as f: f.write(base64.b64decode(r["data"]))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    if not CHROME: raise SystemExit("mkruntimebook: needs chromium")
    from pypdf import PdfReader, PdfWriter
    with tempfile.TemporaryDirectory() as d:
        asm = Asm(d)
        site = os.path.join(d, "site"); os.makedirs(site)
        with open(os.path.join(SRC, "rec", "crash.png"), "rb") as f, open(os.path.join(site, "crash.png"), "wb") as g: g.write(f.read())
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site)) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            br = Chrome(os.path.join(d, "chrome"))
            try:
                top, under = os.path.join(d, "top.pdf"), os.path.join(d, "under.pdf")
                pages = {}
                for _ in range(2):                                    # the first pass finds the page numbers for the contents
                    text, ids, chaps = document(Book(asm), pages)
                    to_pdf(br, srv.server_address[1], site, text, top)
                    rd = PdfReader(top)
                    dests = {k.lstrip("/"): rd.get_destination_page_number(v) for k, v in rd.named_destinations.items()}
                    lost = [i for i in ids if i not in dests]
                    if lost: raise SystemExit(f"mkruntimebook: no page found for {lost}")
                    was, pages = pages, {k: v + 1 for k, v in dests.items()}
                if was != pages: raise SystemExit("mkruntimebook: the contents page moved the chapters")
                info = []
                for p in range(len(rd.pages)):
                    cur = next(((i, n, c, t) for i, (n, c, t) in reversed(list(enumerate(chaps))) if dests["ch-" + n] <= p), None)
                    if dests["answers"] <= p: info.append(("Answers", NEON["violet"], False))
                    elif cur: info.append((f"{cur[0] + 1} · {re.sub('<[^>]+>', ' ', cur[3])}", NEON[cur[2]], False))
                    else: info.append(("Contents", NEON["cyan"], p == 0))
                to_pdf(br, srv.server_address[1], site, underlay(info), under)
            finally:
                br.close(); srv.shutdown()
        ur = PdfReader(under)
        if len(ur.pages) != len(rd.pages): raise SystemExit(f"mkruntimebook: {len(rd.pages)} pages of text, {len(ur.pages)} of background")
        w = PdfWriter()
        for bg, pg in zip(ur.pages, rd.pages):
            bg.merge_page(pg)
            if "/Annots" in bg: del bg["/Annots"]                     # no links in this book
            w.add_page(bg)
        for i, (n, _, t) in enumerate(chaps): w.add_outline_item(f"{i + 1}. {t}", dests["ch-" + n])
        w.add_outline_item("Answers", dests["answers"])
        w.compress_identical_objects()
        for p in w.pages: p.compress_content_streams()
        w.add_metadata({"/Title": "runtime.asm: the code that runs before your code", "/Subject": "CATG64's boot sector and 64-bit runtime, line by line",
                        "/Creator": "tools/mkruntimebook.py"})
        with open(out, "wb") as fh: w.write(fh)
    print(f"wrote {out}: {len(rd.pages)} pages, {os.path.getsize(out) // 1024} KB")


if __name__ == "__main__":
    main()
