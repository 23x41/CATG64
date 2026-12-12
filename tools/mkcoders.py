#!/usr/bin/env python3
"""Build the coder's manual: MANUALS/CATG64-coders-manual.pdf

    python3 tools/mkcoders.py

A print-only manual (no links): an introduction to the machine and the
language, one page per opcode (symbol, byte, codon, the amino acid the codon
makes, the stack effect, the x86-64 code it compiles to, what a gene runs in
its place, the codons one mutation away, and a use case), then appendices.

Every fact about an opcode comes from CATG64.py, and every use case in
tools/coders_ops.py is assembled and run on the emulator: its real output is
what the page shows, and the build stops if an example fails or no longer
prints what it should.  The PDF is printed by headless Chromium twice: the
first pass finds the page each section starts on, the second fills in the
contents.
"""
import functools, html, http.server, os, re, subprocess, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C          # noqa: E402
import coders_ops           # noqa: E402
from mkpdf import Chrome, Quiet, CHROME   # noqa: E402

OUT = os.path.join(ROOT, "MANUALS", "CATG64-coders-manual.pdf")
esc = html.escape

# ---------------------------------------------------------------------
# biology
# ---------------------------------------------------------------------
_B = "TCAG"
_AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
CODE = {a + b + c: _AA[16 * i + 4 * j + k] for i, a in enumerate(_B) for j, b in enumerate(_B) for k, c in enumerate(_B)}
AMINO = {   # one letter: three letters, name, class, a fact
 "A": ("Ala", "alanine", "nonpolar", "Small and plain: a methyl side chain. One of the commonest amino acids in proteins."),
 "R": ("Arg", "arginine", "basic (+)", "Positively charged. Proteins that bind DNA use it to grip the negative phosphate backbone."),
 "N": ("Asn", "asparagine", "polar", "An amide side chain; the attachment point for sugars in N-linked glycosylation."),
 "D": ("Asp", "aspartic acid", "acidic (−)", "Negatively charged at body pH (aspartate)."),
 "C": ("Cys", "cysteine", "polar", "A thiol side chain: two cysteines join in a disulfide bridge that locks a fold in place."),
 "Q": ("Gln", "glutamine", "polar", "An amide side chain; the body's main way of carrying nitrogen around."),
 "E": ("Glu", "glutamic acid", "acidic (−)", "Negatively charged (glutamate), and the brain's main excitatory neurotransmitter."),
 "G": ("Gly", "glycine", "nonpolar", "The smallest: no side chain at all, so the backbone can bend where it sits. Every third residue of collagen."),
 "H": ("His", "histidine", "basic (+)", "Its ring gains or loses a proton near body pH, which is why it sits in so many enzyme active sites."),
 "I": ("Ile", "isoleucine", "nonpolar", "Hydrophobic and branched; essential (the body cannot make it)."),
 "L": ("Leu", "leucine", "nonpolar", "Hydrophobic and branched; essential, the most common amino acid in proteins, and it has six codons."),
 "K": ("Lys", "lysine", "basic (+)", "Positively charged and essential. Histone tails are full of it; marks on those lysines switch genes on and off."),
 "M": ("Met", "methionine", "nonpolar", "The start: every protein is begun with methionine, read from ATG. Contains sulfur; essential."),
 "F": ("Phe", "phenylalanine", "nonpolar", "An aromatic ring; essential. People with PKU cannot break it down."),
 "P": ("Pro", "proline", "nonpolar", "Its side chain loops back onto the backbone, so it kinks helices and stiffens chains."),
 "S": ("Ser", "serine", "polar", "A hydroxyl group that kinases phosphorylate to switch proteins on and off."),
 "T": ("Thr", "threonine", "polar", "A hydroxyl group, another phosphorylation site; essential."),
 "W": ("Trp", "tryptophan", "nonpolar", "The largest amino acid, aromatic and essential, and the only one besides methionine with a single codon (TGG)."),
 "Y": ("Tyr", "tyrosine", "polar", "An aromatic ring with a hydroxyl; tyrosine kinases phosphorylate it in cell signalling."),
 "V": ("Val", "valine", "nonpolar", "Hydrophobic and branched; essential. GAG→GTG puts valine in place of glutamate at position 6 of β-globin: sickle-cell disease."),
 "*": ("Stop", "stop codon", "stop", "No amino acid: a release factor ends the protein here."),
}
CATS = [(0x01, 0x09, "stack", "#00b8c8"), (0x0A, 0x10, "arithmetic", "#ff2bd6"), (0x11, 0x17, "bits", "#8a5cff"),
        (0x18, 0x1C, "compare", "#e0a000"), (0x1D, 0x22, "control", "#ff5a36"), (0x23, 0x2C, "memory", "#20b060"),
        (0x2D, 0x32, "port I/O", "#2f7bff"), (0x33, 0x40, "CPU and system", "#6b6b80")]


def cat_of(byte):
    return next((n, c) for lo, hi, n, c in CATS if lo <= byte <= hi)


SYM = {d[1]: d[0] for d in C.OPDEF}
OP = {d[1]: d for d in C.OPDEF}
ORDER = [d[1] for d in sorted(C.OPDEF, key=lambda d: d[2])]


def gene_note(name):
    if name == "LIT":
        return "Runs as itself. The codon after <code>AAA</code> is the value, so a gene's LIT pushes 0 to 63."
    if name == "INT":
        return "Replaced by <b>START</b> (a no-op); the codon after it, its vector, is skipped."
    if name == "PICK":
        return "The index is masked to the items really below it, so it can never read past the stack."
    if name in C.GENE_MEM:
        return ("The address is folded into the 4 KB sandbox: <code>0xFF8 P 0xDFF000 A</code> runs first, then the "
                "access, so a gene can only touch 0xDFF000-0xDFFFFF.")
    if name in C.GENE_SAFE:
        parts = []
        for x in C.GENE_SAFE[name]:
            parts.append(f"LIT {x[1]:#x}" if isinstance(x, tuple) and x[1] > 9 else
                         (f"LIT {x[1]}" if isinstance(x, tuple) else x))
        return (f"Replaced by <b>{' '.join(parts)}</b>, the same stack effect with nothing that could jump, stop, "
                f"wait or touch hardware.")
    return "Runs as itself."


def x86_bytes(name):
    t = C.TEMPLATES[name]
    return " ".join(f"{b:02X}" for b in t)


# ---------------------------------------------------------------------
# running the examples
# ---------------------------------------------------------------------
def run_examples(tmp):
    outs = {}
    for name in ORDER:
        d = coders_ops.OPS[name]
        src = os.path.join(tmp, f"{name}.aa")
        open(src, "w").write(d["code"] + "\n")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "run", "--no-banner", *d.get("run", []), src],
                           capture_output=True, text=True, timeout=600)
        out = r.stdout.rstrip("\n")
        if r.returncode or d["expect"] not in out:
            raise SystemExit(f"mkcoders: the {name} example failed (exit {r.returncode}):\n{r.stdout}{r.stderr}")
        outs[name] = out
    return outs


# ---------------------------------------------------------------------
# code highlighting (source, not HTML)
# ---------------------------------------------------------------------
TOK = re.compile(r'(#.*$)|(&?"(?:\\.|[^"\\])*")|(\'(?:\\.|[^\'\\])\')|(:[A-Za-z_][\w]*)|(\.[a-z]+)|'
                 r'(-?0x[0-9A-Fa-f]+|-?0b[01]+|-?\d+)|([A-Za-z_][\w]*)|(\S)', re.M)


def hl(code):
    out, last = [], 0
    for m in TOK.finditer(code):
        out.append(esc(code[last:m.start()])); last = m.end()
        t = m.group(0)
        if m.group(1): cls = "c"
        elif m.group(2) or m.group(3): cls = "s"
        elif m.group(4): cls = "l"
        elif m.group(5): cls = "d"
        elif m.group(6): cls = "n"
        elif m.group(7):
            cls = "o" if (len(t) == 1 and t in C.SYM_TO_OP) else ("m" if len(t) == 1 and t in C.MACRO_SYMS else "w")
        else: cls = "o" if t in C.SYM_TO_OP else ("m" if t in C.MACRO_SYMS else "")
        out.append(f'<span class="{cls}">{esc(t)}</span>' if cls else esc(t))
    out.append(esc(code[last:]))
    return "".join(out)


# ---------------------------------------------------------------------
# pages
# ---------------------------------------------------------------------
CSS = r"""
@page { size: A4; margin: 0; }
* { box-sizing: border-box; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; background: #fff; }
body { font-family: "DejaVu Serif", serif; font-size: 10.8px; line-height: 1.5; color: #1b1a26; }
h1, h2, h3, h4, .sans { font-family: "DejaVu Sans", sans-serif; }
code, pre, .mono, .facts .v, .mut, .hex, td.m { font-family: "Fira Code", "DejaVu Sans Mono", monospace; font-variant-ligatures: none; font-feature-settings: "liga" 0, "calt" 0; }
code { font-size: 0.92em; background: #f1eff7; padding: 0 3px; border-radius: 2px; }
.page { width: 210mm; height: 297mm; padding: 15mm 16mm 16mm; position: relative; overflow: hidden; break-before: page; break-after: page; }
.flow { padding: 15mm 16mm 6mm; break-before: page; }
.flow h1 { break-before: page; }
.flow h1:first-child { break-before: auto; }
h1 { font-size: 23px; margin: 0 0 4px; letter-spacing: 0.2px; color: #12101c; }
h1 .num { color: #ff2bd6; margin-right: 10px; }
.kick { font-family: "DejaVu Sans"; font-size: 9px; letter-spacing: 2.5px; text-transform: uppercase; color: #8a5cff; margin: 0 0 14px; }
h2 { font-size: 14px; margin: 18px 0 6px; color: #12101c; border-bottom: 1.5px solid #ece8f6; padding-bottom: 3px; }
h3 { font-size: 11.5px; margin: 12px 0 4px; }
p { margin: 0 0 7px; text-align: justify; hyphens: auto; }
ul { margin: 0 0 8px; padding-left: 18px; } li { margin-bottom: 3px; }
pre { font-size: 9.6px; line-height: 1.45; margin: 0 0 8px; padding: 7px 9px; background: #14121e; color: #e9e6f5;
      border-radius: 4px; white-space: pre-wrap; word-break: break-word; }
pre.out { background: #f4f2fa; color: #1b1a26; border-left: 3px solid #20b060; }
pre .c { color: #7d7896; } pre .s { color: #ffd166; } pre .l { color: #ff7ae5; } pre .d { color: #9cdcfe; }
pre .n { color: #7ee8a5; } pre .o { color: #4de3f0; font-weight: 600; } pre .m { color: #c9a7ff; } pre .w { color: #e9e6f5; }
table { border-collapse: collapse; width: 100%; margin: 4px 0 10px; font-size: 9.4px; }
th { font-family: "DejaVu Sans"; text-align: left; font-size: 8.4px; letter-spacing: 0.6px; text-transform: uppercase;
     color: #5d5873; border-bottom: 1.5px solid #d9d4e8; padding: 3px 5px; }
td { border-bottom: 1px solid #eeebf5; padding: 2.5px 5px; vertical-align: top; }
tr { break-inside: avoid; }
td.m, th.m { font-family: "Fira Code", monospace; }
.box { border: 1px solid #e3def0; border-radius: 5px; padding: 8px 10px; margin: 0 0 9px; background: #fbfaff; break-inside: avoid; }
.note { color: #5d5873; font-size: 9.4px; }
/* title */
.title { background: #0a0814; color: #f0f6ff; display: flex; flex-direction: column; justify-content: space-between; }
.title .big { font-family: "DejaVu Sans"; font-size: 64px; font-weight: 700; line-height: 1; letter-spacing: -1px; margin-top: 50mm; }
.title .big b { color: #ff2bd6; } .title .big i { color: #00f0ff; font-style: normal; }
.title .sub { font-family: "DejaVu Sans"; font-size: 17px; color: #a9b8d0; margin-top: 10px; }
.title .dna { font-family: "Fira Code"; font-size: 9px; color: #3a2a5a; word-break: break-all; line-height: 1.3; }
.title .foot { font-family: "DejaVu Sans"; font-size: 10px; color: #a9b8d0; }
/* contents */
.toc td { border: none; padding: 2px 4px; font-size: 10.5px; } .toc td.pg { text-align: right; font-family: "Fira Code"; width: 40px; }
.toc tr.ch td { font-family: "DejaVu Sans"; font-weight: 700; padding-top: 8px; }
.toc .dots { border-bottom: 1px dotted #c9c3dc; }
/* opcode page */
.op .band { display: flex; gap: 14px; margin-bottom: 10px; }
.op .glyph { width: 112px; height: 112px; flex: none; border-radius: 8px; color: #fff; display: flex; flex-direction: column;
             align-items: center; justify-content: center; font-family: "Fira Code"; }
.op .glyph .s { font-size: 64px; line-height: 1; font-weight: 600; }
.op .glyph .b { font-size: 10px; opacity: 0.9; margin-top: 4px; letter-spacing: 1px; }
.op .head { flex: 1; }
.op .head .cat { font-family: "DejaVu Sans"; font-size: 8.5px; letter-spacing: 2.5px; text-transform: uppercase; font-weight: 700; }
.op .head h1 { font-size: 26px; margin: 1px 0 2px; } .op .head .eff { font-family: "Fira Code"; font-size: 12px; color: #3a3550; }
.facts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; margin-top: 7px; border: 1px solid #e3def0; border-radius: 5px; overflow: hidden; }
.facts div { padding: 4px 7px; border-right: 1px solid #eeebf5; }
.facts div:last-child { border-right: none; }
.facts .k { font-family: "DejaVu Sans"; font-size: 7.4px; letter-spacing: 1.2px; text-transform: uppercase; color: #8a849e; }
.facts .v { font-family: "Fira Code"; font-size: 12px; font-weight: 600; }
.facts .v small { font-weight: 400; font-size: 9px; color: #5d5873; }
.cols { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 14px; }
.lbl { font-family: "DejaVu Sans"; font-size: 8.2px; letter-spacing: 1.8px; text-transform: uppercase; color: #8a5cff; font-weight: 700; margin: 0 0 4px; }
.aa { border-left: 4px solid; padding: 6px 9px; background: #fbfaff; border-radius: 0 5px 5px 0; margin-bottom: 9px; }
.aa .nm { font-family: "DejaVu Sans"; font-weight: 700; font-size: 12px; }
.mut { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3px; font-family: "Fira Code"; font-size: 8.4px; }
.mut div { background: #f4f2fa; border-radius: 3px; padding: 2px 4px; }
.mut .syn { background: #e6f8ee; }
.mut .stp { background: #ffe8e8; }
.asm { font-size: 8.4px; line-height: 1.35; }
.asm.two { columns: 2; column-gap: 14px; }
.hex { font-family: "Fira Code"; font-size: 8px; color: #5d5873; word-break: break-all; margin: -4px 0 9px; }
.tips li { font-size: 9.6px; }
.pfoot { position: absolute; bottom: 9mm; left: 16mm; right: 16mm; display: flex; justify-content: space-between;
         font-family: "DejaVu Sans"; font-size: 7.5px; letter-spacing: 1.5px; color: #9a94ae; text-transform: uppercase; }
/* grids */
.grid4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.cell { border: 1px solid #e3def0; border-radius: 4px; padding: 4px 5px; font-size: 8.6px; line-height: 1.35; }
.cell b { font-family: "Fira Code"; }
.card td { font-size: 10px; } .card td.m { font-size: 13px; font-weight: 600; text-align: center; width: 28px; }
"""


def pfoot(left, right=""):
    return f'<div class="pfoot"><span>CATG64 · the coder\'s manual</span><span>{esc(left)}</span><span>{esc(right)}</span></div>'


def facts(items):
    return '<div class="facts">' + "".join(f'<div><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in items) + "</div>"


def op_page(name, out):
    sym, _, byte, imm, codon, eff = OP[name]
    d = coders_ops.OPS[name]
    cat, col = cat_of(byte)
    aa = CODE[codon]
    a3, aname, acls, afact = AMINO[aa]
    syn = [c for c in sorted(CODE) if CODE[c] == aa and c != codon]
    syn_txt = (", ".join(f"{c} {SYM[C.CODON_TO_OP[c]] or ''} {C.CODON_TO_OP[c]}" for c in syn)) if syn else "none: the only codon"
    muts = []
    for i in range(3):
        for b in "ACGT":
            if b == codon[i]: continue
            c2 = codon[:i] + b + codon[i + 1:]
            o2 = C.CODON_TO_OP[c2]
            cls = "syn" if CODE[c2] == aa else ("stp" if CODE[c2] == "*" else "")
            muts.append(f'<div class="{cls}">{c2} <b>{esc(SYM[o2])}</b> {o2} <span style="color:#8a849e">{AMINO[CODE[c2]][0]}</span></div>')
    rna = codon.replace("T", "U")
    asm = C.TEMPLATE_ASM[name].replace("strict qword 0", "imm64").replace("db 0xCD, 0x00", "int imm8")
    h = [f'<section class="page op" id="op-{name}">',
         f'<div class="band"><div class="glyph" style="background:{col}"><div class="s">{esc(sym)}</div>'
         f'<div class="b">0x{byte:02X}</div></div><div class="head">'
         f'<div class="cat" style="color:{col}">opcode 0x{byte:02X} · {cat}</div><h1>{name}</h1>'
         f'<div class="eff">{esc(eff)}{"  + immediate" if imm else ""}</div>',
         facts([("symbol", f"{esc(sym)}"), ("codon (DNA / mRNA)", f"{codon} <small>{rna}</small>"),
                ("amino acid", f"{a3} <small>{aa if aa != '*' else '—'}</small>"),
                ("x86-64", f"{len(C.TEMPLATES[name])} <small>bytes</small>")]),
         "</div></div>",
         '<div class="lbl">What it does</div>', "".join(f"<p>{p}</p>" for p in d["what"]),
         '<div class="cols"><div>',
         f'<div class="lbl">Use case · {esc(d["use_title"])}</div><p>{d["use_text"]}</p>',
         f'<pre>{hl(d["code"])}</pre>',
         f'<div class="lbl">Output</div><pre class="out">{esc(out)}</pre>',
         '<div class="lbl">Tips</div><ul class="tips">' + "".join(f"<li>{t}</li>" for t in d["tips"]) + "</ul>",
         '</div><div>',
         f'<div class="aa" style="border-color:{col}"><div class="nm">{codon} → {aname} ({a3}, {aa if aa != "*" else "stop"})</div>'
         f'<div class="note">{acls}. {afact}</div>'
         f'<div class="note" style="margin-top:3px">Same amino acid: {esc(syn_txt)}</div></div>',
         '<div class="lbl">One base away</div>', '<div class="mut">' + "".join(muts) + '</div>',
         '<div class="note" style="margin:3px 0 9px">Green: the same amino acid (a silent mutation). Red: a stop codon.</div>',
         '<div class="lbl">Compiles to</div>', f'<pre class="asm{" two" if asm.count(chr(10)) > 14 else ""}">{esc(asm)}</pre>',
         f'<div class="hex">{x86_bytes(name)}</div>',
         '<div class="lbl">In a gene</div>', f'<p class="note">{gene_note(name)}</p>',
         '</div></div>', pfoot(f"{name}", f"{codon} · {a3}"), "</section>"]
    return "\n".join(h)


# ---------------------------------------------------------------------
# front matter and appendices
# ---------------------------------------------------------------------
def title_page():
    dna = "".join(C.OP_TO_CODON[n] for n in ORDER) * 9
    return f"""<section class="page title">
<div><div class="big"><b>CATG</b><i>64</i></div>
<div class="big" style="font-size:38px;margin-top:6px">The Coder's Manual</div>
<div class="sub">64 codons · 64 opcodes · real x86-64<br>one page for every opcode, with its codon, its amino acid and a program that uses it</div></div>
<div class="dna">{dna}</div>
<div class="foot">Version {C.VERSION} · generated from CATG64.py by tools/mkcoders.py · every example on these pages was assembled and run to print the output shown</div>
</section>"""


def toc(pages):
    rows = []
    for kind, label, key in TOC:
        pg = pages.get(key, "")
        cls = ' class="ch"' if kind == "ch" else ""
        rows.append(f'<tr{cls}><td>{label}</td><td class="pg">{pg}</td></tr>')
    half = (len(rows) + 1) // 2
    return (f'<section class="page"><h1>Contents</h1><div class="kick">find your way</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px">'
            f'<table class="toc">{"".join(rows[:half])}</table><table class="toc">{"".join(rows[half:])}</table></div>'
            f'{pfoot("contents")}</section>')


def chapters():
    ex_hello = '"Hello, world" CR H'
    return f"""
<h1 id="ch-intro"><span class="num">1</span>Introduction</h1><div class="kick">what this book is</div>
<p>CATG64 is a programming language and a machine in one. It has exactly 64 instructions, and each one is named after
one of the 64 codons of the genetic code: three DNA bases, read the way a ribosome reads them. <code>AAA</code> pushes a number,
<code>AGT</code> duplicates it, <code>AAG</code> adds. A CATG64 program can be written as text, compiled to real x86-64
machine code that boots in VirtualBox, and written out as DNA, base by base. Read the other way, any stretch of real
DNA is a CATG64 program, and the machine can run it.</p>
<p>This book is for writing code. It does not repeat the user manual's tour of the operating system and the playground;
it goes through the instruction set one opcode at a time. Each of the 64 opcodes gets a page of its own with:</p>
<ul>
<li>its <b>symbol</b> (one character, case-sensitive), its <b>name</b>, its <b>byte</b> and its <b>stack effect</b>;</li>
<li>its <b>codon</b> in DNA and in mRNA, and the <b>amino acid</b> that codon makes in a living cell, with the other codons for the same amino acid;</li>
<li>the nine codons <b>one mutation away</b>, which is what a single-letter typo in a genome turns the opcode into;</li>
<li>the exact <b>x86-64 instructions</b> it compiles to, and their bytes;</li>
<li>what happens to it when a <b>gene</b> is run as code (the sandbox rules);</li>
<li>a <b>use case</b>: a complete program that does something with the opcode, and the output it printed when this book was built.</li>
</ul>
<p>The examples are real. The build of this PDF assembles every one of them, runs it on the CATG64 emulator, and puts what
it printed on the page. If an example stops working, the book does not build.</p>
<h2>A first program</h2>
<pre>{hl(ex_hello)}</pre>
<p>A string in quotes prints itself, <code>CR</code> prints a newline, and <code>H</code> (HALT, codon <code>TAA</code>, a stop codon) ends the program.
Save it as <code>hello.aa</code> and run it with <code>python3 CATG64.py run hello.aa</code>.</p>
<h2>How the book is laid out</h2>
<p>Chapters 2 to 7 are the background you need to read the opcode pages: the machine, the source language, the tools,
how code becomes DNA, and the opcode families. Then come the 64 opcode pages in byte order, from <code>K</code> LIT
(0x01) to <code>x</code> CTXSW (0x40). The appendices collect everything in tables: all opcodes on two pages, the codon
grid, the amino acids, the macros, the library, the memory map, the gene rules and a one-page reference card.</p>

<h1 id="ch-read"><span class="num">2</span>Reading an opcode page</h1><div class="kick">a guide to the 64 pages</div>
<p>Every opcode page has the same parts in the same places.</p>
<table><tr><th>part</th><th>what it tells you</th></tr>
<tr><td>the coloured square</td><td>the symbol you type, and the opcode byte. The colour is the opcode's family (chapter 7).</td></tr>
<tr><td>name and stack effect</td><td><code>( a b -- a+b )</code>: what the opcode takes from the top of the data stack (left of <code>--</code>, top last) and what it leaves. <i>+ immediate</i> means a value follows the opcode in the code.</td></tr>
<tr><td>the fact strip</td><td>symbol; codon in DNA and mRNA (U for T); the amino acid in three letters and one; the size of its x86-64 code.</td></tr>
<tr><td>What it does</td><td>the meaning, the edge cases, and when you reach for it.</td></tr>
<tr><td>Use case</td><td>a complete program, highlighted: opcode symbols in cyan, macros in violet, labels in pink, numbers in green, strings in yellow, comments in grey.</td></tr>
<tr><td>Output</td><td>what the program printed on the emulator when the book was built.</td></tr>
<tr><td>Tips</td><td>idioms, pitfalls, related opcodes.</td></tr>
<tr><td>the amino acid box</td><td>what the same codon makes in a cell, a fact about that amino acid, and the other codons (and so the other opcodes) that make it too.</td></tr>
<tr><td>One base away</td><td>the nine codons a single point mutation can turn this one into, and their opcodes. Green means the protein would not change (a silent mutation); red means a stop codon.</td></tr>
<tr><td>Compiles to</td><td>the x86-64 template the compiler copies for this opcode, and its bytes. <code>imm64</code> and <code>imm8</code> are where the immediate is patched in.</td></tr>
<tr><td>In a gene</td><td>what runs in its place when arbitrary DNA is executed as code.</td></tr></table>
<h2>Stack notation</h2>
<p><code>( a b -- c )</code> means: before, <i>b</i> is on top and <i>a</i> under it; after, both are gone and <i>c</i> is on top.
<code>(R: -- a)</code> is the return stack. Comments in the examples track the stack the same way: <code># ( sum i )</code>.</p>

<h1 id="ch-machine"><span class="num">3</span>The machine</h1><div class="kick">two stacks, flat memory, real x86-64</div>
<p>CATG64 is a stack machine compiled to native code. Each opcode becomes a short, fixed sequence of x86-64 instructions
(its <i>template</i>), and a program is those templates laid end to end. There is no interpreter: the CPU runs the templates directly.</p>
<h2>The data stack</h2>
<p>Values live on the <b>data stack</b>: 64-bit numbers, which are also addresses, characters and flags. The x86 register
<b>RBX</b> points at its top item, and the stack grows down in memory, from DSTACK_TOP (0x180000). Most opcodes take their
inputs from the top of this stack and push their result back.</p>
<h2>The return stack</h2>
<p>The <b>return stack</b> is the CPU's own stack, <b>RSP</b>, growing down from RSTACK_TOP (0x200000). CALL pushes a return
address there and RET pops it. TOR and RFROM (<code>{{</code> and <code>}}</code>) move values between the two stacks.</p>
<h2>Registers that are not state</h2>
<p>Inside a template, RAX, RCX, RDX, RSI and RDI are scratch: they are free at every opcode boundary. The only machine state
that lasts between opcodes is RIP, RBX, RSP, the flags' interrupt bit, the control registers, the MSRs and the descriptor tables.
That is what makes the templates freely composable.</p>
<h2>Numbers and truth</h2>
<p>All arithmetic is 64-bit two's complement and wraps on overflow. Comparisons push exactly 1 for true and 0 for false.
Signed and unsigned numbers share the same opcodes except where it matters: LT, GT, DIV, MOD and SAR are signed; ULT, UDIVMOD and SHR are unsigned.</p>
<h2>Memory</h2>
<p>Memory is flat and identity-mapped: an address is a byte number. A program built with <code>build</code> runs at
PROGRAM_BASE (0x1000000) in kernel mode; a disk program run from the OS shell is linked at APP_BASE (0x400000). Labels name
addresses in your program, and <code>.quad</code>, <code>.zero</code> and friends reserve space next to the code.
Appendix F has the full memory map.</p>
<h2>The runtime</h2>
<p>A small runtime sets up long mode, paging, the IDT and the stacks, then calls your program as a routine. A library written in CATG64 itself
(<code>lib/std.aa</code> and others) provides printing, input, strings and so on, reached through macros like PUTN and CR.</p>

<h1 id="ch-source"><span class="num">4</span>Writing source</h1><div class="kick">the .aa language</div>
<p>A source file is a sequence of tokens separated by spaces and newlines. Each token is one of these:</p>
<table><tr><th>token</th><th>meaning</th></tr>
<tr><td class="m">D  d  !  {{</td><td>a <b>symbol</b>: one character, an opcode (all 52 letters and 12 punctuation marks) or a macro. Symbols are <b>case-sensitive</b>: <code>D</code> is DUP, <code>d</code> is LIDT.</td></tr>
<tr><td class="m">DUP  PUTN</td><td>an opcode or macro by <b>name</b>. Names are case-insensitive: <code>putn</code> is PUTN.</td></tr>
<tr><td class="m">42  0x2A  0b101  -7</td><td>a <b>number</b>: pushes it (the same as <code>K 42</code>).</td></tr>
<tr><td class="m">'A'  '\\n'</td><td>a <b>character</b>: pushes its code.</td></tr>
<tr><td class="m">"text"</td><td>prints the text. <code>&amp;"text"</code> pushes the address of a zero-terminated copy instead.</td></tr>
<tr><td class="m">:NAME</td><td>defines a <b>label</b> here. Labels need at least two characters.</td></tr>
<tr><td class="m">NAME</td><td>pushes the label's address (or a constant's value). <code>NAME C</code> calls it, <code>NAME B</code> jumps to it.</td></tr>
<tr><td class="m">.quad .byte .word .dword</td><td>data: numbers (or label addresses) of 8, 1, 2 or 4 bytes.</td></tr>
<tr><td class="m">.string .ascii .zero .align</td><td>a zero-terminated string, raw text, N zero bytes, alignment.</td></tr>
<tr><td class="m">.const N v  .include  .macro</td><td>a constant; another file; a macro of your own (<code>.macro NAME</code> … <code>.endm</code>).</td></tr>
<tr><td class="m"># comment</td><td>to the end of the line.</td></tr></table>
<h2>Control flow</h2>
<p>There are no structured statements: loops and conditions are jumps to labels. Three patterns cover almost everything:</p>
<pre>{hl('''flag TARGET *          # if flag is true, go to TARGET     (JNZ)
flag TARGET J          # if flag is false, go to TARGET    (JZ)
TARGET B               # always go to TARGET               (JMP)
ROUTINE C              # call ROUTINE; it ends with R      (CALL / RET)''')}</pre>
<h2>A program's shape</h2>
<p>Execution starts at the first token, so the main code comes first and routines and data after it:</p>
<pre>{hl('''# print the squares of 1 to 5
1
:NEXT D SQUARE C PUTN " "      # ( i )
1 A D 6 L NEXT *
! CR H
:SQUARE D M R                  # ( n -- n*n )''')}</pre>
<h2>Macros and symbols that are not opcodes</h2>
<p>Seventeen punctuation marks are short macros: <code>+</code> INC, <code>-</code> DEC, <code>=</code> NE, <code>/</code> GE,
<code>^</code> LE, <code>|</code> MAX, <code>;</code> MIN, <code>.</code> ABS, <code>,</code> DEPTH, <code>$</code> RAND,
<code>&amp;</code> NIP, <code>`</code> TUCK, <code>[</code> DDUP, <code>]</code> DDROP, <code>(</code> ZERO, <code>)</code> ONE,
<code>?</code> GETC. Named macros (PUTN, CR, STRLEN, …) are listed in appendix D; most are a call to a library routine.</p>
<h2>Names you cannot use</h2>
<p>Every single character is taken, so labels and constants need two or more characters, and must not be an opcode
or macro name (<code>SIGN</code>, <code>ONE</code> and <code>DEPTH</code> are macros, for example).</p>

<h1 id="ch-tools"><span class="num">5</span>The tools</h1><div class="kick">CATG64.py</div>
<p>One Python file is the whole toolchain: assembler, compiler, emulator, disk builder and DNA translator.</p>
<table><tr><th>command</th><th>what it does</th></tr>
<tr><td class="m">run X.aa</td><td>compile and run on the emulator; <code>--timer N</code> delivers IRQ0 every N steps, <code>--disk</code> attaches a disk, <code>--png</code> gives it a framebuffer.</td></tr>
<tr><td class="m">build X.aa -o os.img</td><td>a bootable disk image of the program.</td></tr>
<tr><td class="m">vbox os.img</td><td>create or refresh a VirtualBox VM and start it.</td></tr>
<tr><td class="m">disk A.aa B.aa -o d.img</td><td>a CATG64FS data disk with programs and files for the OS.</td></tr>
<tr><td class="m">compile X.aa -o x.fa</td><td>the program as DNA: a FASTA file of codons.</td></tr>
<tr><td class="m">disasm X.aa</td><td>each opcode with its address and codon.</td></tr>
<tr><td class="m">translate X.fa</td><td>DNA back to source.</td></tr>
<tr><td class="m">run gene.fa --gene</td><td>run any DNA as a sandboxed gene.</td></tr>
<tr><td class="m">opcodes</td><td>the opcode table.</td></tr>
<tr><td class="m">selftest</td><td>checks every template against nasm.</td></tr></table>
<h2>A session</h2>
<pre>{esc('''$ python3 CATG64.py disasm hi.aa
01000000  AAA  LIT      __STR0
01000011  AAA  LIT      __PUTS
01000022  TGT  CALL
0100002B  AAA  LIT      10
0100003C  AAA  LIT      __PUTC
0100004D  TGT  CALL
01000056  TAA  HALT''')}</pre>
<p>This is <code>"Hi" CR H</code>: the string is a LIT of its address and a CALL of PUTS, CR is LIT 10 and a call of PUTC,
and H is HALT, codon TAA. Every line is one codon of the program's DNA.</p>
<h2>Inside the OS</h2>
<p>The CATG64 OS has the same assembler built in (<code>lib/asm.aa</code>): typing <code>prog.aa</code> at the shell assembles and runs it,
<code>asm prog.aa name</code> saves the program, and <code>edit</code> opens the editor (also on the desktop). Its output is byte for byte the host's.</p>

<h1 id="ch-dna"><span class="num">6</span>Code as DNA</h1><div class="kick">codons, genomes and genes</div>
<p>Each opcode byte corresponds to one codon, so a compiled program is a sequence of codons. An immediate (the number after LIT, or INT's vector)
is written in the codons that follow: six bits per codon, so a 64-bit LIT value takes up to eleven of them.</p>
<h2>The genome format</h2>
<p><code>compile</code> writes a program as a <b>genome</b>: <code>ATG</code>, then six codons giving the length, then the body, then
<code>TAA</code>. Like a real gene, it begins with the start codon and ends with a stop codon. Long runs of zero bytes are packed so the
DNA has none of the long poly-A runs that DNA synthesisers refuse.</p>
<h2>Genes as code</h2>
<p>Any DNA can be run as code: <code>run --gene</code> on the host, or typing a <code>.fa</code> file's name in the OS. Reading starts after
the first ATG, each codon is one opcode, and LIT's value is the next codon. To make arbitrary DNA safe, the gene compiler
replaces every opcode that could jump, stop, wait or touch hardware with a harmless one with the same stack effect, folds memory addresses
into a 4 KB sandbox, and pushes zeros where a codon would pop an empty stack. Genes have no jumps, so every codon runs exactly once, in order.
Each opcode page says what its opcode turns into (appendix G lists them all).</p>
<h2>What the cell would make</h2>
<p>The same codons also mean amino acids. <code>ATG</code> is START here and methionine in a cell; the three stop codons
<code>TAA</code>, <code>TAG</code> and <code>TGA</code> are HALT, RET and WAIT. Leucine, serine and arginine have six codons each, so six
opcodes share each of them; tryptophan and methionine have one. A protein and a program can be read from the same strand.</p>

<h1 id="ch-fam"><span class="num">7</span>The opcode families</h1><div class="kick">eight groups, eight colours</div>
{families()}
"""


def families():
    out = []
    for lo, hi, n, col in CATS:
        ops = [o for o in ORDER if lo <= OP[o][2] <= hi]
        out.append(f'<h3 style="color:{col}">{n}</h3><table>' +
                   "".join(f'<tr><td class="m" style="width:22px;color:{col};font-weight:700">{esc(SYM[o])}</td>'
                           f'<td class="m" style="width:70px">{o}</td><td class="m" style="width:44px">{OP[o][4]}</td>'
                           f'<td class="m" style="width:170px">{esc(OP[o][5])}</td><td>{coders_ops.OPS[o]["use_title"]}</td></tr>'
                           for o in ops) + "</table>")
    return "".join(out)


def appendices():
    a = ['<h1 id="ap-table"><span class="num">A</span>All 64 opcodes</h1><div class="kick">in byte order</div><table>'
         '<tr><th>sym</th><th>name</th><th>byte</th><th>codon</th><th>amino acid</th><th>stack</th><th>x86</th><th>family</th></tr>']
    for o in ORDER:
        s, _, b, imm, cod, eff = OP[o]
        a.append(f'<tr><td class="m"><b>{esc(s)}</b></td><td class="m">{o}</td><td class="m">{b:02X}</td><td class="m">{cod}</td>'
                 f'<td>{AMINO[CODE[cod]][0]}</td><td class="m">{esc(eff)}{" +imm" if imm else ""}</td>'
                 f'<td class="m">{len(C.TEMPLATES[o])}</td><td>{cat_of(b)[0]}</td></tr>')
    a.append("</table>")
    # codon grid
    a.append('<h1 id="ap-grid"><span class="num">B</span>The codon grid</h1><div class="kick">first base by row, second by column, third inside</div>')
    for b1 in "ACGT":
        a.append(f'<h3>first base {b1}</h3><div class="grid4">')
        for b2 in "ACGT":
            cells = []
            for b3 in "ACGT":
                c = b1 + b2 + b3; o = C.CODON_TO_OP[c]
                col = cat_of(OP[o][2])[1]
                cells.append(f'<div><b style="color:{col}">{c} {esc(SYM[o])}</b> {o} · {AMINO[CODE[c]][0]}</div>')
            a.append(f'<div class="cell">{"".join(cells)}</div>')
        a.append("</div>")
    # amino acids
    a.append('<h1 id="ap-amino"><span class="num">C</span>Amino acids and their opcodes</h1><div class="kick">the genetic code, read as an instruction set</div><table>'
             '<tr><th>amino acid</th><th>class</th><th>codons → opcodes</th></tr>')
    for aa, (a3, nm, cls, _) in sorted(AMINO.items(), key=lambda kv: kv[1][1]):
        cods = [c for c in sorted(CODE) if CODE[c] == aa]
        a.append(f'<tr><td><b>{a3}</b> {nm}</td><td>{cls}</td><td class="m">' +
                 ", ".join(f"{c} {esc(SYM[C.CODON_TO_OP[c]])} {C.CODON_TO_OP[c]}" for c in cods) + "</td></tr>")
    a.append("</table>")
    # macros
    sym = {v: k for k, v in C.MACRO_SYMS.items()}
    ali = {}
    for k, v in C.MACRO_ALIASES.items(): ali.setdefault(v, []).append(k)
    a.append('<h1 id="ap-macros"><span class="num">D</span>Macros</h1><div class="kick">names that expand to opcodes</div>'
             '<p>A macro is replaced by its text when the program is assembled. Most named macros are one library call: '
             '<code>PUTN</code> is <code>__PUTN C</code>.</p><table><tr><th>sym</th><th>name</th><th>expands to</th></tr>')
    for k, v in C.MACROS.items():
        extra = f' <span class="note">(also {", ".join(ali[k])})</span>' if k in ali else ""
        a.append(f'<tr><td class="m">{esc(sym.get(k, ""))}</td><td class="m"><b>{k}</b>{extra}</td><td class="m">{esc(v)}</td></tr>')
    a.append("</table>")
    # library
    docs = {}
    for f in sorted(os.listdir(os.path.join(ROOT, "lib"))):
        if not f.endswith(".aa"): continue
        for line in open(os.path.join(ROOT, "lib", f), encoding="utf-8", errors="replace"):
            m = re.match(r"^:(__[A-Z0-9_]+)\s+#\s*(.*)$", line)
            if m and m.group(1) not in docs: docs[m.group(1)] = (f, m.group(2).strip())
    a.append('<h1 id="ap-lib"><span class="num">E</span>The library</h1><div class="kick">routines every program can call</div>'
             '<p>These routines are in the kernel\'s API table, so disk programs reach them too. Call one with <code>__NAME C</code>, '
             'or through its macro.</p><table><tr><th>routine</th><th>file</th><th>stack and meaning</th></tr>')
    for n in C.API_NAMES:
        f, doc = docs.get(n, ("", ""))
        a.append(f'<tr><td class="m">{n}</td><td class="m">{f}</td><td>{esc(doc)}</td></tr>')
    a.append("</table>")
    # memory map
    a.append('<h1 id="ap-mem"><span class="num">F</span>Memory map and constants</h1><div class="kick">predefined names</div>'
             '<p>These names are predefined in every program: write the name and its value is pushed.</p>'
             '<table><tr><th>name</th><th>value</th></tr>')
    for k, v in C.PREDEFINED.items():
        a.append(f'<tr><td class="m">{k}</td><td class="m">{v:#x}</td></tr>')
    a.append("</table>")
    # gene rules
    a.append('<h1 id="ap-gene"><span class="num">G</span>Genes: what runs instead</h1><div class="kick">the sandbox, opcode by opcode</div>'
             '<table><tr><th>opcode</th><th>codon</th><th>in a gene</th></tr>')
    for o in ORDER:
        a.append(f'<tr><td class="m">{esc(SYM[o])} {o}</td><td class="m">{OP[o][4]}</td><td>{gene_note(o)}</td></tr>')
    a.append("</table>")
    return "\n".join(a)


def card():
    rows = []
    groups = [ORDER[i::4] for i in range(4)]
    for i in range(16):
        cells = []
        for g in groups:
            o = g[i]
            eff = re.match(r"\([^)]*\)", OP[o][5]).group(0)
            cells.append(f'<td class="m">{esc(SYM[o])}</td><td class="m" style="font-size:9px"><b>{o}</b> <span class="note">{OP[o][4]}</span><br><span class="note">{esc(eff)}</span></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<section class="page" id="ap-card"><h1><span class="num">H</span>Reference card</h1><div class="kick">all 64 symbols</div>'
            f'<table class="card">{"".join(rows)}</table>'
            f'<p class="note">Macros: + INC · - DEC · = NE · / GE · ^ LE · | MAX · ; MIN · . ABS · , DEPTH · $ RAND · &amp; NIP · ` TUCK · '
            f'[ DDUP · ] DDROP · ( ZERO · ) ONE · ? GETC. Names are case-insensitive; single characters are not.</p>'
            f'{pfoot("reference card")}</section>')


TOC = [("ch", "1 Introduction", "ch-intro"), ("ch", "2 Reading an opcode page", "ch-read"), ("ch", "3 The machine", "ch-machine"),
       ("ch", "4 Writing source", "ch-source"), ("ch", "5 The tools", "ch-tools"), ("ch", "6 Code as DNA", "ch-dna"),
       ("ch", "7 The opcode families", "ch-fam"), ("ch", "8 The 64 opcodes", "op-LIT")]
TOC += [("op", f'&nbsp;&nbsp;<code>{esc(SYM[o])}</code> {o} <span class="note">{OP[o][4]}</span>', f"op-{o}") for o in ORDER]
TOC += [("ch", "A All 64 opcodes", "ap-table"), ("ch", "B The codon grid", "ap-grid"), ("ch", "C Amino acids and their opcodes", "ap-amino"),
        ("ch", "D Macros", "ap-macros"), ("ch", "E The library", "ap-lib"), ("ch", "F Memory map and constants", "ap-mem"),
        ("ch", "G Genes: what runs instead", "ap-gene"), ("ch", "H Reference card", "ap-card")]

# what to search for on a printed page to know a section starts there
MARK = {
    'ch-intro': '1Introductionwhat this book is',
    'ch-read': '2Reading an opcode pagea guide to the 64 pages',
    'ch-machine': '3The machinetwo stacks, flat memory, real x86-64',
    'ch-source': '4Writing sourcethe .aa language',
    'ch-tools': '5The toolsCATG64.py',
    'ch-dna': '6Code as DNAcodons, genomes and genes',
    'ch-fam': '7The opcode familieseight groups, eight colours',
    'ap-table': 'AAll 64 opcodesin byte order',
    'ap-grid': 'BThe codon gridfirst base by row, second by column, third inside',
    'ap-amino': 'CAmino acids and their opcodesthe genetic code, read as an instruction set',
    'ap-macros': 'DMacrosnames that expand to opcodes',
    'ap-lib': 'EThe libraryroutines every program can call',
    'ap-mem': 'FMemory map and constantspredefined names',
    'ap-gene': 'GGenes: what runs insteadthe sandbox, opcode by opcode',
    'ap-card': 'HReference cardall 64 symbols',
}


def document(outs, pages):
    body = [title_page(), toc(pages), f'<section class="flow">{chapters()}</section>']
    body += [op_page(o, outs[o]) for o in ORDER]
    body += [f'<section class="flow">{appendices()}</section>', card()]
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>CATG64 Coder\'s Manual</title>'
            f'<style>{CSS}</style></head><body>{"".join(body)}</body></html>')


FOOTER = ('<div style="width:100%;font-family:DejaVu Sans;font-size:7.5px;color:#9a94ae;text-align:right;'
          'padding:0 16mm 0 0;letter-spacing:1px"><span class="pageNumber"></span></div>')


def print_pdf(br, port, path):
    import base64
    br.load(f"http://127.0.0.1:{port}/m.html")
    r = br.send("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True,
                                     "marginTop": 0, "marginBottom": 0, "marginLeft": 0, "marginRight": 0,
                                     "displayHeaderFooter": True, "headerTemplate": "<div></div>",
                                     "footerTemplate": FOOTER, "transferMode": "ReturnAsBase64"})
    open(path, "wb").write(base64.b64decode(r["data"]))


def find_pages(path):
    from pypdf import PdfReader
    texts = [re.sub(r"\s+", " ", p.extract_text() or "") for p in PdfReader(path).pages]
    flat = [t.replace(" ", "").lower() for t in texts]
    pages = {}
    for key, mark in MARK.items():
        m = mark.replace(" ", "").lower()
        pages[key] = next((i + 1 for i, t in enumerate(flat) if m in t and i > 1), "")
    for o in ORDER:
        tag = f"opcode0x{OP[o][2]:02x}"
        pages[f"op-{o}"] = next((i + 1 for i, t in enumerate(flat) if tag in t.replace("·", "")), "")
    return pages, len(texts)


def main():
    if not CHROME: raise SystemExit("mkcoders: needs chromium")
    from pypdf import PdfReader, PdfWriter
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        print("running the 64 examples ...")
        outs = run_examples(d)
        site = os.path.join(d, "site"); os.makedirs(site)
        handler = functools.partial(Quiet, directory=site)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            br = Chrome(os.path.join(d, "chrome"))
            try:
                pages = {}
                for rnd in (1, 2):
                    open(os.path.join(site, "m.html"), "w", encoding="utf-8").write(document(outs, pages))
                    raw = os.path.join(d, f"pass{rnd}.pdf")
                    print_pdf(br, srv.server_address[1], raw)
                    pages, n = find_pages(raw)
                    print(f"pass {rnd}: {n} pages")
            finally:
                br.close()
            srv.shutdown()
        if os.environ.get("KEEP"):
            import shutil; shutil.copy(raw, os.environ["KEEP"])
        missing = [k for k, v in pages.items() if not v]
        if missing: raise SystemExit(f"mkcoders: could not find the page of {missing}")
        nums = [pages[f"op-{o}"] for o in ORDER]
        if nums != list(range(nums[0], nums[0] + 64)):
            raise SystemExit(f"mkcoders: an opcode does not fit on one page: {nums}")
        w = PdfWriter()
        for p in PdfReader(raw).pages:
            if "/Annots" in p: del p["/Annots"]                 # no links in this book
            w.add_page(p)
        w.add_metadata({"/Title": "CATG64: The Coder's Manual", "/Subject": "64 codons, 64 opcodes, real x86-64",
                        "/Creator": "tools/mkcoders.py"})
        with open(OUT, "wb") as fh: w.write(fh)
    print(f"wrote {os.path.relpath(OUT, ROOT)}: {n} pages, opcodes on pages {nums[0]}-{nums[-1]}, "
          f"{os.path.getsize(OUT) // 1024} KB")


if __name__ == "__main__":
    main()
