"""pg.py -- the playground's bridge to CATG64.py.

The browser page (playground/index.html) runs this file in Pyodide next to
an unchanged copy of CATG64.py and lib/.  It also runs under plain Python:

    python3 playground/pg.py examples/hello.aa
"""
import collections, io, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (HERE, os.path.dirname(HERE)):
    if os.path.exists(os.path.join(d, "CATG64.py")) and d not in sys.path: sys.path.insert(0, d)
import CATG64 as C

SYM = {d[1]: d[0] for d in C.OPDEF}
EFFECT = {d[1]: d[5] for d in C.OPDEF}
MAX_ROWS = 4000          # listing rows sent to the page
TRACE_ROWS = 3000        # steps recorded for the trace view


IUPAC_AMBIG = set("RYKMSWBDHVN")      # nucleotide ambiguity codes: skipped, not run


def extract_dna(text):
    """Pull a nucleotide sequence out of whatever was pasted: FASTA (one or
    many records), a GenBank or EMBL flat file (the ORIGIN / SQ section),
    or bare sequence with spaces and line numbers.  RNA's U is read as T.
    -> (bases, info) or CATGError when it is not nucleotides."""
    import re
    lines = text.replace("\r", "").split("\n")
    fmt, keep, records = "bare sequence", [], 0
    if any(re.match(r"ORIGIN\b", l) for l in lines):            # GenBank
        fmt, inside = "GenBank", False
        for l in lines:
            if re.match(r"ORIGIN\b", l): inside = True; records += 1; continue
            if l.startswith("//"): inside = False; continue
            if inside: keep.append(l)
    elif any(re.match(r"SQ   ", l) for l in lines) and any(l.startswith("ID   ") for l in lines):   # EMBL
        fmt, inside = "EMBL", False
        for l in lines:
            if l.startswith("SQ   "): inside = True; records += 1; continue
            if l.startswith("//"): inside = False; continue
            if inside: keep.append(l)
    else:
        for l in lines:
            if l.startswith(">"): records += 1; fmt = "FASTA"; continue
            if l.startswith(";"): continue
            keep.append(l)
    letters = [c for c in "".join(keep).upper() if c.isalpha()]
    bases = "".join("T" if c == "U" else c for c in letters if c in "ACGTU")
    ambig = sum(1 for c in letters if c in IUPAC_AMBIG)
    other = sorted({c for c in letters if c not in "ACGTU" and c not in IUPAC_AMBIG})
    if not letters:
        raise C.CATGError("no sequence found: paste DNA or RNA, as FASTA, GenBank or bare letters")
    if other and (len(letters) - len(bases) - ambig) > 0.02 * len(letters):
        raise C.CATGError(f"this doesn't look like DNA: it has letters that aren't bases ({''.join(other[:8])}). "
                          "A protein sequence? Paste the nucleotide record (DNA or RNA) instead")
    if len(bases) < 3: raise C.CATGError("the sequence is shorter than one codon")
    return bases, {"format": fmt, "records": max(records, 1), "bases": len(bases), "skipped": ambig,
                   "rna": "U" in letters}


def dna_summary(src):
    """for the page: what extract_dna would read (or why it can't)"""
    return extract_dna(src)[1]


def _raw_items(src):
    """safety off: DNA -> items with every codon as its real opcode (jumps,
    halts, port I/O, everything).  Reading starts after the first ATG and
    LIT/INT take the next codon as their value, as in gene mode.  Only for
    the emulator, which stops the machine when the DNA does something wild."""
    bases, _ = extract_dna(src)
    start = bases.find("ATG")
    i = 0 if start < 0 else start + 3
    items = []
    while i + 3 <= len(bases):
        name = C.CODON_TO_OP[bases[i:i + 3]]; i += 3
        if C.HAS_IMM[name]:
            v = C.codon_value(bases[i:i + 3]) if i + 3 <= len(bases) else 0
            i += 3
            items.append(C.op(name, imm=v, where="dna"))
        else:
            items.append(C.op(name, where="dna"))
    items.append(C.op("HALT", where="<end of the DNA>"))
    return items, bases


def _load(src, mode):
    """-> (items, labels, kind, dna_text)"""
    if mode == "dna-raw":
        items, bases = _raw_items(src)
        return items, {}, "raw", bases
    if mode == "dna":
        bases, _ = extract_dna(src)
        clean = ">pasted\n" + bases + "\n"
        if C.packed_body(bases) is not None:
            return C.dna_to_items(clean), {}, "genome", bases
        prog, codons = C.gene_program(clean)
        return prog.items, prog.labels, "gene", bases
    prog = C.assemble(src, "playground.aa")
    return prog.items, prog.labels, "source", None


def _is_lib(where):
    return where.startswith("lib/") or where.startswith("<std") or "/lib/" in where


def _line(where):
    """source line of an item from the editor (0 = elsewhere)"""
    if not where.startswith("playground.aa:"): return 0
    try: return int(where.split(":")[1])
    except (IndexError, ValueError): return 0


def _label_index(labels, n_items):
    names = {}
    for k, v in labels.items(): names.setdefault(v, []).append(k)
    return names


def compile_program(src, mode="aa"):
    items, labels, kind, bases = _load(src, mode)
    code, addrs = C.codegen(items)
    base = C.PROGRAM_BASE
    names = _label_index(labels, len(items))
    rows, counts, mine = [], {}, {}
    user_ops = 0
    for i, (it, a) in enumerate(zip(items, addrs)):
        for lab in names.get(i, []):
            if len(rows) < MAX_ROWS: rows.append({"label": lab})
        if it.kind != "op":
            if len(rows) < MAX_ROWS:
                size = addrs[i + 1] - a
                rows.append({"a": a, "data": it.kind, "size": size,
                             "hex": code[a - base:a - base + min(size, 12)].hex(" ")})
            continue
        counts[it.name] = counts.get(it.name, 0) + 1
        lib = _is_lib(it.where)
        if not lib:
            user_ops += 1
            mine[it.name] = mine.get(it.name, 0) + 1
        if len(rows) < MAX_ROWS:
            arg = ""
            if C.HAS_IMM[it.name]:
                if it.target is not None:
                    arg = (names.get(it.target) or [f"L{it.target}"])[0]
                else:
                    arg = str(it.imm)
            rows.append({"a": a, "codon": C.OP_TO_CODON[it.name], "op": it.name, "sym": SYM[it.name],
                         "arg": arg, "hex": code[a - base:addrs[i + 1] - base].hex(" "),
                         "lib": lib, "line": _line(it.where)})
    genome = bases if kind in ("gene", "raw") else C.items_to_dna(items)
    genome = "".join(c for c in genome if c in "ACGT")
    info = extract_dna(src)[1] if mode in ("dna", "dna-raw") else None
    return {"kind": kind, "dna": info, "bytes": len(code), "ops": sum(counts.values()), "user_ops": user_ops,
            "counts": counts, "mine": mine, "rows": rows, "truncated": len(rows) >= MAX_ROWS,
            "genome": genome[:20000], "genome_len": len(genome), "base": base}


class TraceEmu(C.Emulator):
    """the emulator, recording the first TRACE_ROWS steps of the program's
    own code (not lib/) with the data stack after each one"""
    def __init__(self, items, recover=False, **k):
        super().__init__(items, **k)
        self.rec = []
        self.recover, self.crashes, self.first_crash = recover, collections.Counter(), None
        self.end = self.addrs[-2] if len(self.addrs) > 1 else None   # the final HALT
        self.user = {a for it, a in zip(items, self.addrs) if it.kind == "op" and not _is_lib(it.where)}
        self.lines = {a: _line(it.where) for it, a in zip(items, self.addrs) if it.kind == "op"}

    def _crash_kind(self, why):
        ent = self.ops.get(self.cur)
        if ent and ent[0] == "INT" and why.startswith("CATG64 EXCEPTION"):
            return "INT (ACA): software interrupt nothing handles"
        if why.startswith("CATG64 EXCEPTION 0E"): return "page fault: memory outside the machine's RAM"
        if why.startswith("CATG64 EXCEPTION 0D"): return "general protection fault"
        if why.startswith("halted"): return "HALT (TAA)"
        if why.startswith(("jump to", "execution reached")): return "jump, call or return to a bad address"
        if why.startswith("program returned"): return "return past the start of the program"
        if why.startswith("CATG64 EXCEPTION"): return "CPU exception " + why.split()[2].rstrip(":")
        if why.startswith("WAIT"): return "WAIT (TGA) with nothing to wake it"
        if why.startswith("reboot"): return "reboot request"
        return why

    def run(self, max_steps):
        """safety off keeps going: a codon that stops the machine is logged
        and execution carries on with the next codon"""
        if not self.recover: return super().run(max_steps)
        while True:
            why = super().run(max_steps)
            if self.steps >= max_steps or why == "input exhausted" or self.cur == self.end:
                return why
            if self.first_crash is None: self.first_crash = (self.steps, why)
            self.crashes[self._crash_kind(why)] += 1
            ent = self.ops.get(self.cur)
            if ent is None: return why
            self.pc = ent[2]

    def _stack(self):
        depth = (C.DSTACK_TOP - self.rbx) // 8
        if depth <= 0: return depth, []
        n = min(depth, 6)
        return depth, [C.s64(self.rd(self.rbx + 8 * j, 8)) for j in range(n)][::-1]

    def _loop(self, max_steps):
        ops = self.ops
        while True:
            if self.steps >= max_steps: raise C.Stop(f"step limit {max_steps:,} reached")
            ent = ops.get(self.pc)
            if ent is None:
                if not self.decode(self.pc): raise C.Stop(f"execution reached 0x{self.pc:X}, which is not an instruction")
                ent = ops[self.pc]
            name, imm, nxt, it = ent
            self.cur = self.pc
            self.steps += 1
            self.pc = nxt
            getattr(self, "op_" + name)(imm)
            if self.cur in self.user and len(self.rec) < TRACE_ROWS:
                depth, top = self._stack()
                self.rec.append([self.cur, name, imm, depth, top])


def run_program(src, mode="aa", stdin="", max_steps=3_000_000):
    items, labels, kind, _ = _load(src, mode)
    out = io.BytesIO()
    if kind == "raw": max_steps = min(max_steps, 2_000_000)   # wild code can loop: stop sooner
    inp = io.BytesIO(stdin.encode("latin-1", "replace"))
    emu = TraceEmu(items, out=out, inp=inp, recover=kind == "raw")
    why = emu.run(max_steps)
    addrs = emu.addrs
    by_addr = {}
    for k, v in labels.items():
        if v < len(addrs): by_addr.setdefault(addrs[v], k)
    starts = sorted(by_addr)
    import bisect
    def where(pc):
        j = bisect.bisect_right(starts, pc) - 1
        return by_addr[starts[j]] if j >= 0 else ""
    trace = [{"pc": pc, "op": op, "imm": imm, "codon": C.OP_TO_CODON[op], "depth": d, "top": top,
              "in": where(pc), "line": emu.lines.get(pc, 0)} for pc, op, imm, d, top in emu.rec]
    depth = (C.DSTACK_TOP - emu.rbx) // 8
    text = out.getvalue().decode("latin-1")
    if kind == "raw":
        codons = sum(1 for it in items if it.kind == "op") - 1
        n = sum(emu.crashes.values())
        ran = emu.steps - (1 if emu.cur == emu.end else 0)
        text += (f"\n[safety off: {ran:,} codons executed for real (the DNA has {codons:,} opcodes). "
                 f"The machine would have stopped {n:,} times; each time it logged the crash and went on "
                 f"with the next codon.]\n")
        if emu.first_crash:
            text += f"  first stop, at codon {emu.first_crash[0]:,}: {emu.first_crash[1]}\n"
        for k, c in emu.crashes.most_common():
            text += f"  {c:>9,}  {k}\n"
        text += f"  ended: {why}\n"
    return {"out": text, "why": why, "steps": emu.steps,
            "ok": why in ("halted", "program returned", "input exhausted"),
            "trace": trace, "depth": depth}


def opcode_table():
    return [{"codon": d[4], "op": d[1], "sym": d[0], "effect": d[5], "imm": d[3],
             "hex": C.TEMPLATES[d[1]].hex(" "), "size": C.OP_SIZE[d[1]]} for d in C.OPDEF]


def api(fn, *args):
    """called from JavaScript: always returns JSON, errors included"""
    try:
        return json.dumps({"ok": True, "v": globals()[fn](*args)})
    except C.CATGError as e:
        return json.dumps({"ok": False, "error": str(e)})
    except Exception as e:      # a bug: show it rather than hang the page
        return json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    src = open(sys.argv[1]).read() if len(sys.argv) > 1 else '"hi" CR H'
    mode = "dna" if sys.argv[1:] and sys.argv[1].lower().endswith(C.DNA_EXT) else "aa"
    c = json.loads(api("compile_program", src, mode))
    r = json.loads(api("run_program", src, mode, sys.argv[2] if len(sys.argv) > 2 else ""))
    if not c["ok"]: print("error:", c["error"]); sys.exit(1)
    v = c["v"]
    print(f"{v['kind']}: {v['bytes']} bytes, {v['ops']} ops ({v['user_ops']} yours), genome {v['genome_len']} bases")
    print(r["v"]["out"] if r["ok"] else r["error"])
    if r["ok"]: print(f"[{r['v']['why']}, {r['v']['steps']} steps, {len(r['v']['trace'])} traced]")
