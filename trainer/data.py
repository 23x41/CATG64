"""Make web/data.js: every question, the reference tables and the labs.

All facts that exist in the project are taken from the project (CATG64.py,
tools/coders_ops.py, tools/genenotes.py, playground/bio.js), every program
runs on CATG64.py's emulator, and every source reference must still be there.
Anything that does not hold stops the build.
"""
import glob, hashlib, html, io, json, os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools"), HERE]
import CATG64 as G
from coders_ops import OPS
from genenotes import NOTES
from content import dsl, lang, ops_, comp, asm, system, os_, bio, newer, puzzles, reader
from content.opshort import SHORT, GROUPS

class Bad(Exception): pass
def need(ok, msg):
    if not ok: raise Bad(msg)

# ---- sources -------------------------------------------------------------
_text = {}
def text_of(path):
    if path not in _text: _text[path] = open(os.path.join(ROOT, path), encoding="utf-8").read()
    return _text[path]

def source(src):
    """'file|text' -> 'file:line'"""
    if not src: return ""
    path, _, pat = src.partition("|")
    s = text_of(path); at = s.find(pat)
    need(at >= 0, f"source not found: {path}: {pat!r}")
    return f"{path}:{s.count(chr(10), 0, at) + 1}"

def snippet(path, first, n):
    lines = text_of(path).split("\n")
    hits = [i for i, l in enumerate(lines) if first in l]
    need(hits, f"snippet not found: {path}: {first!r}")
    return hits[0] + 1, lines[hits[0]:hits[0] + n]

# ---- running programs ----------------------------------------------------
WARN = []
G.warn = WARN.append
class Run:
    """a program on the emulator: its output, final data stack and step trace"""
    def __init__(self, code, trace=False, timer=0, steps=2_000_000):
        prog = G.assemble(code, "<trainer>")
        out = io.BytesIO()
        self.e = e = G.Emulator(prog.items, out=out, inp=io.BytesIO(b""), timer=timer)
        self.trace = []
        if trace:
            for name in G.OP_NAMES:
                orig = getattr(e, "op_" + name)
                def wrap(imm, name=name, orig=orig):
                    orig(imm)
                    self.trace.append((name, imm, self.stack()))
                setattr(e, "op_" + name, wrap)
        self.reason = e.run(steps)
        self.out = out.getvalue().decode("latin-1")
    def stack(self):
        e = self.e
        return [G.s64(e.rd(a, 8)) for a in range(G.DSTACK_TOP - 8, e.rbx - 8, -8)]

def final_stack(code):
    WARN.clear(); r = Run(code + "\nH"); need(not WARN, f"{code!r}: {WARN}")
    need("HALT" in r.reason.upper() or "halt" in r.reason, f"{code!r} ended with {r.reason}")
    return r.stack()

def fmt(stack): return " ".join(map(str, stack)) if stack else "(empty)"

SYM = {d[1]: d[0] for d in G.OPDEF}
def trace_text(code):
    """a step table for the explanation, shortened when a loop makes it long"""
    r = Run(code + "\nH", trace=True)
    rows = [(f"{imm}" if name == "LIT" else SYM[name], name, fmt(st)) for name, imm, st in r.trace if name != "HALT"]
    rows = [(str(G.s64(int(a))) if n == "LIT" else a, n, s) for a, n, s in rows]
    if len(rows) > 18: rows = rows[:12] + [("…", f"{len(rows) - 16} more", "…")] + rows[-4:]
    return rows

# ---- collecting ----------------------------------------------------------
QS, seen = [], {}
TRACKS = [
 ("lang", "AA Language", ".aa source, stack thinking, labels, macros"),
 ("ops", "64 Opcodes", "symbols, codons, stack effects, x86 bytes"),
 ("comp", "Compiler", "CATG64.py from tokens to disk image to DNA"),
 ("asm", "Assembly", "x86-64, templates, runtime.asm"),
 ("sys", "System", "interrupts, paging, tables, context switching"),
 ("os", "CATG64 OS", "disk, programs, windows, network, TLS"),
 ("bio", "Biology", "codons, amino acids, mutations, genes"),
]
TID = [t[0] for t in TRACKS]

def add(kind, track, question, answers, plain="", tech="", ex="", src="", code="", **more):
    qid = track + "-" + hashlib.sha1((kind + question + code).encode()).hexdigest()[:8]
    need(qid not in seen, f"two questions are the same: {question!r} {code!r}")
    seen[qid] = 1
    d = dict(id=qid, k=kind, t=track, q=question, a=answers)
    for key, v in dict(p=plain, x=tech, e=ex, s=source(src), c=code, **more).items():
        if v: d[key] = v
    QS.append(d)

def generate():
    rnd = random.Random(64)
    for it in dsl.ITEMS:
        add(it["kind"], it["track"], it["q"], it["a"], it["plain"], it["tech"], it["ex"], it["src"], it["code"])

    # -- the opcodes --
    names = G.OP_NAMES
    group = {}
    for g, first, n in GROUPS:
        i = names.index(first)
        for x in names[i:i + n]: group[x] = g
    need(len(group) == 64 and len(SHORT) == 64, "groups do not cover the 64 opcodes")
    show = lambda n: f"`{SYM[n]}` {n}"
    effect = {d[1]: d[5] for d in G.OPDEF}
    eff1 = {n: re.sub(r"\s{2,}.*", "", e) for n, e in effect.items()}
    def others(n, key=lambda x: x):
        """three more opcodes, same group first, whose answers differ"""
        got, used = [], {key(n)}
        pool = [x for x in names if group[x] == group[n] and x != n]; rnd.shuffle(pool)
        rest = [x for x in names if group[x] != group[n]]; rnd.shuffle(rest)
        for x in pool + rest:
            if key(x) not in used: used.add(key(x)); got.append(x)
            if len(got) == 3: return got
    for n in names:
        C = G.OP_TO_CODON[n]
        add("mc", "ops", f"What does `{SYM[n]}` ({n}) do?" if SYM[n] != "`" else n, [SHORT[n]] + [SHORT[x] for x in others(n)], op=n)
        add("mc", "ops", f"Which opcode is the codon `{C}`?", [show(n)] + [show(x) for x in others(n)], op=n)
        add("mc", "ops", f"What is the stack effect of {n}?", [f"`{eff1[n]}`"] + [f"`{eff1[x]}`" for x in others(n, lambda x: eff1[x])], op=n)
        add("mc", "asm", "Which opcode compiles to this x86-64 code?", [show(n)] + [show(x) for x in others(n)], op=n,
            code=G.TEMPLATE_ASM[n] if n != "INT" else "int 0    ; the 0 is the immediate")

    # -- stack puzzles: wrong answers are what similar, mistaken programs give --
    for k, (code, idea) in enumerate(puzzles.STACK):
        right = final_stack(code)
        wrong = []
        toks = code.split()
        def consider(st):
            s = fmt(st)
            if s != fmt(right) and s not in wrong and len(s) < 60 and st: wrong.append(s)
        tries = []
        ops1 = [i for i, t in enumerate(toks) if t in G.SYM_TO_OP and t not in "JB*CRHK_"]
        for i in ops1:
            for alt in ("Z " + toks[i], toks[i] + " Z", "", {"A": "S", "S": "A", "M": "A", "V": "%", "%": "V", "@": "Z", "U": "D", "D": "U", "<": ">", ">": "<",
                        "a": ">", "L": "G", "G": "L", "u": "L", "P": "O", "O": "X", "X": "O", "N": "\\", "\\": "~", "~": "\\", "E": "X", "v": "V"}.get(toks[i], "D")):
                tries.append(" ".join(toks[:i] + [alt] + toks[i + 1:]))
        if len(right) > 1: consider(right[::-1])
        for tcode in tries:
            if len(wrong) >= 3: break
            try:
                r = Run(tcode + "\nH", steps=5000)
                depth = len(r.stack()) if r.e.rbx <= G.DSTACK_TOP else 99
                if "halt" in r.reason.lower() and depth <= 6: consider(r.stack())
            except Exception: pass
        for d in (1, -1, 2, -2, 10):
            if len(wrong) >= 3: break
            consider(right[:-1] + [right[-1] + d])
        add("mc" if k % 3 else "type", "lang", "What is on the stack at the end? (the top is on the right)", ([fmt(right)] + wrong[:3]) if k % 3 else [fmt(right)],
            idea, code=code, tr=trace_text(code), run=1, num=1)
    for code, idea in puzzles.PRINTS:
        WARN.clear(); r = Run(code); need("halt" in r.reason.lower() and not WARN, f"{code!r}: {r.reason} {WARN}")
        need(r.out.strip(), f"{code!r} prints nothing")
        add("type", "lang", "What does this program print?", [r.out.strip()], idea, code=code, run=1)
    for goal, bad, good, expect, right, wrongs, plain, tech in puzzles.BUGS:
        try: r = Run(bad, steps=20000); broken = r.out.strip() != expect or "halt" not in r.reason.lower()
        except G.CATGError: broken = True
        need(broken, f"the bug is not a bug: {bad!r}")
        g = Run(good); need(g.out.strip() == expect and "halt" in g.reason.lower(), f"the fix does not work: {good!r} -> {g.out!r} {g.reason}")
        add("mc", "lang", f"Find the bug. {goal}", [right] + wrongs, plain, tech, f"```\n{good}\n```\nprints {expect}.", code=bad, run=1, bug=1)

    # -- genomes --
    plainops = [n for n in names if n not in ("LIT", "INT", "START")]
    for _ in range(14):
        pick = rnd.sample(plainops, 3)
        body = G.items_to_codons([G.op(n) for n in pick]); cod = " ".join(G.value_codon(v) for v in body)
        need(cod == " ".join(G.OP_TO_CODON[n] for n in pick), "codon mismatch")
        bads = [pick[::-1], [others(pick[0])[0]] + pick[1:], pick[:2] + [others(pick[2])[0]]]
        add("mc", "comp", f"Which program has the genome body `{cod}`?", ["`" + " ".join(SYM[n] for n in p) + "`" for p in [pick] + bads],
            "Cut it into threes and look each codon up.", "One opcode, one codon: " + ", ".join(f"{G.OP_TO_CODON[n]} = {n}" for n in pick) + ".", src="CATG64.py|def items_to_codons")
    for v in (0, 1, -1, 5, 16, -42, 100):
        cod = " ".join(G.value_codon(x) for x in G.items_to_codons([G.op("LIT", imm=v)]))
        z = G._zz(v); need(G._unzz(z) == v, "zigzag")
        parts, u = [], z << 1
        while True:
            g = u & 31; u >>= 5; parts.append(f"{g}" + (" + 32 (more)" if u else ""))
            if not u: break
        alts = []
        for w in (v + 1, v - 1, v * 2 + 3, -v - 2, v + 9):
            c2 = " ".join(G.value_codon(x) for x in G.items_to_codons([G.op("LIT", imm=w)]))
            if c2 != cod and c2 not in alts: alts.append(c2)
        add("mc", "comp", f"How is `K {v}` written as codons?", [f"`{c}`" for c in [cod] + alts[:3]],
            "AAA is LIT. Then comes the number, packed five bits per codon.",
            f"zigzag({v}) = {z}; shifted left one for \"it's a number\": {z << 1}. Groups of 5 bits, low first: {', '.join(parts)}. As base-4 letters: {cod[4:]}.", src="CATG64.py|def _varint(u, out)")

    # -- biology --
    js = subprocess.run(["node", "-e", """
      const B = require(process.argv[1]); const order = 'TCAG'; const out = { table: {}, aa: {}, classes: B.CLASSES };
      for (const a of order) for (const b of order) for (const c of order) out.table[a + b + c] = B.CODES[1].table[B.codonIndex(a + b + c)];
      for (const k of 'ARNDCQEGHILKMFPSTWYV*') out.aa[k] = B.aaInfo(k);
      console.log(JSON.stringify(out));""", os.path.join(ROOT, "playground/bio.js")], capture_output=True, text=True)
    need(js.returncode == 0, js.stderr)
    b = json.loads(js.stdout); table, aa, classes = b["table"], b["aa"], b["classes"]
    need(len(table) == 64 and table["ATG"] == "M" and table["GTG"] == "V" and [c for c in table if table[c] == "*"] == ["TAA", "TAG", "TGA"], "codon table")
    letters = [a for a in aa if a != "*"]
    nm = lambda a: "Stop" if a == "*" else f"{aa[a]['name']} ({a})"
    for c in sorted(table):
        a = table[c]
        pool = [x for x in letters if x != a]; rnd.shuffle(pool)
        near = [x for x in dict.fromkeys(table[c[:p] + y + c[p + 1:]] for p in range(3) for y in "ACGT") if x != a]
        w = list(dict.fromkeys(near[:2] + pool))[:3]
        add("mc", "bio", f"Which amino acid does the codon `{c}` code for?", [nm(a)] + [nm(x) for x in w], cod=c)
    for a in letters:
        others_ = rnd.sample([x for x in letters if x != a and aa[x]["name"][0] == aa[a]["name"][0]] or letters, 0)
        pool = [x for x in letters if x != a]; rnd.shuffle(pool); pool.sort(key=lambda x: aa[x]["name"][0] != aa[a]["name"][0])
        add("mc", "bio", f"What is the one-letter code of {aa[a]['name'].lower()}?", [a] + pool[:3], cod=next(c for c in table if table[c] == a))
        cl = aa[a]["cls"]; opts = [k for k in classes if k not in (cl, "stop")]; rnd.shuffle(opts)
        add("mc", "bio", f"What kind of side chain does {aa[a]['name'].lower()} ({a}) have?", [classes[k]["label"] for k in [cl] + opts[:3]],
            f"{classes[cl]['label']}: {classes[cl]['what']}.", aa[a]["fact"], src="playground/bio.js|const CLASSES", cod=next(c for c in table if table[c] == a))
    kinds = {"Silent": "Same amino acid, so the protein doesn't change.", "Missense": "A different amino acid takes its place.",
             "Nonsense": "The codon is now a stop, so the protein is cut short.", "Stop lost": "The stop is gone, and the ribosome reads on."}
    pool = []
    for c in table:
        for p in range(3):
            for y in "ACGT":
                if y == c[p] or c == "ATG": continue
                d = c[:p] + y + c[p + 1:]; x, z = table[c], table[d]
                pool.append((c, d, "Silent" if x == z else "Nonsense" if z == "*" else "Stop lost" if x == "*" else "Missense"))
    rnd.shuffle(pool); count = {}
    pool.insert(0, ("GAG", "GTG", "Missense"))
    done = set()
    for c, d, kind in pool:
        if count.get(kind, 0) >= (4 if kind == "Stop lost" else 8) or (c, d) in done: continue
        done.add((c, d)); count[kind] = count.get(kind, 0) + 1
        x, z = table[c], table[d]
        add("mc", "bio", f"What kind of mutation is `{c}` → `{d}`?", [kind] + [k for k in kinds if k != kind], kinds[kind],
            f"{c} is {nm(x)}, {d} is {nm(z)}. As opcodes: {G.CODON_TO_OP[c]} becomes {G.CODON_TO_OP[d]}, so as a program it always changes.", cod=c)

    genes = []
    for folder in ("small", "medium", "large"):
        for f in sorted(glob.glob(os.path.join(ROOT, "examples/dna", folder, "*.fa"))):
            key = os.path.splitext(os.path.basename(f))[0]
            lines = open(f).read().split("\n"); seq = "".join(l for l in lines if not l.startswith(">"))
            acc, _, title = lines[0][1:].partition(" ")
            genes.append(dict(id=key, dir=folder, acc=acc, title=title, n=len(seq), gc=round(100 * sum(ch in "GC" for ch in seq) / len(seq)), note=NOTES.get(key, "")))
    need(len(genes) == 192, f"{len(genes)} genes")
    first = lambda s: re.match(r".*?[.!?](?=\s+[A-Z(]|$)", s, re.S).group(0) if re.match(r".*?[.!?](?=\s+[A-Z(]|$)", s, re.S) else s
    ok = []
    for g in genes:
        if not g["note"]: continue
        s = first(g["note"]); words = [w for w in re.split(r"[-\d]+", g["id"]) if len(w) > 3]
        if 35 <= len(s) <= 170 and not any(w[:5].lower() in s.lower() for w in words): ok.append((g, s))
    for g, s in ok:
        w = rnd.sample([x for x in ok if x[0] is not g], 3)
        add("mc", "bio", f"`{g['id']}` is in /dna/{g['dir']}. What is it?", [s] + [x[1] for x in w], g["note"],
            f"{g['acc']}: {g['title']}. {g['n']:,} bases, {g['gc']}% GC.", src="tools/genenotes.py|\"" + g["id"] + '"')

    # -- reference --
    opinfo = []
    for s, n, byte, imm, codon, eff in G.OPDEF:
        o = OPS[n]
        hexa = G.TEMPLATE_HEX[n]
        tips = [t.replace("Each LIT is 11 bytes of x86 code", "Each LIT is 17 bytes of x86 code") for t in o["tips"]]
        opinfo.append(dict(n=n, s=s, b=byte, c=codon, e=eff, g=group[n], d=SHORT[n], w=o["what"], tips=tips, ut=o["use_title"], ux=o["use_text"], code=o["code"],
                           out=op_output(n, o), asm=G.TEMPLATE_ASM[n].split("\n"), hex=hexa, size=len(hexa) // 2, aa=table[codon], gene=gene_note(n)))
    need(G.OP_SIZE["LIT"] == 17, "LIT is no longer 17 bytes")

    glossary = dict(reader.GLOSSARY)
    from html.parser import HTMLParser
    for m in re.finditer(r"<(?:dt|b|td)[^>]*>(.*?)</(?:dt|b|td)>\s*<(?:dd|td)[^>]*>(.*?)</(?:dd|td)>", text_of("tools/sysbook/_glossary.html"), re.S):
        k, v = (html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", x))).strip() for x in m.groups())
        glossary.setdefault(k, v)
    need(len(glossary) > 60, f"glossary has only {len(glossary)} entries")

    code = []
    for title, track, path, start, n, intro, notes in reader.CODE:
        at, lines = snippet(path, start, n)
        got = {}
        for key, note in notes.items():
            hit = [i for i, l in enumerate(lines) if key in l]
            need(len(hit) == 1, f"reader {title!r}: {key!r} is in {len(hit)} lines of\n" + "\n".join(lines))
            got[hit[0]] = note
        code.append(dict(title=title, t=track, f=path, at=at, lines=lines, intro=intro, notes=got))
    boot = []
    for title, where, plain, tech, sn in reader.BOOT:
        d = dict(title=title, where=where, p=plain, x=tech)
        if sn: d["at"], d["code"] = snippet(*sn); d["f"] = sn[0]
        boot.append(d)
    mem = []
    for a, z, name, plain, const in reader.MEMORY:
        if const: need(G.PREDEFINED[const] == int(a, 16), f"{const} is not {a}")
        mem.append([a, z, name, plain, const])
    macros = [dict(n=k, x=v, s=next((s for s, m in G.MACRO_SYMS.items() if m == k), "")) for k, v in G.MACROS.items()]
    return dict(tracks=TRACKS, q=QS, ops=opinfo, groups=[g[0] for g in GROUPS], table=table, aa=aa, classes=classes, genes=genes, glossary=glossary, macros=macros, consts=G.PREDEFINED,
                code=code, boot=boot, mem=mem, version=G.VERSION)

def gene_note(n):
    if n in ("LIT",): return "Takes the next codon as its value (0 to 63)."
    if n == "INT": return "Becomes START, and the next codon is skipped."
    if n in G.GENE_SAFE: return "Becomes " + " ".join(x if isinstance(x, str) else f"LIT {x[1]}" for x in G.GENE_SAFE[n]) + "."
    if n in G.GENE_MEM: return "Runs, with its address folded into the 4 KB sandbox."
    if n == "PICK": return "Runs, with its index masked to the items that are there."
    return "Runs as it is."

def op_output(n, o):
    """what the coder's manual example prints on the emulator"""
    opts = o.get("run", "")
    opts = opts if isinstance(opts, (list, tuple)) else str(opts).split()
    timer = int(opts[opts.index("--timer") + 1]) if "--timer" in opts else 0
    r = Run(o["code"], timer=timer, steps=3_000_000)
    if o.get("expect"): need(o["expect"] in r.out, f"{n}: the example printed {r.out!r}, expected {o['expect']!r}")
    s = r.out.rstrip()
    return s if len(s) < 600 else s[:600] + " …"

if __name__ == "__main__":
    try: d = generate()
    except Bad as e: sys.exit(f"trainer: {e}")
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(HERE, "web", "data.js"), "w", encoding="utf-8") as f:
        f.write("// made by trainer/data.py from the project's own source; do not edit\nwindow.DATA = " + s + ";\n")
    n = {t: sum(q["t"] == t for q in QS) for t in TID}
    print(f"{len(QS)} questions {n}; {len(s) // 1024} KB")
