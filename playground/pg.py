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
import machine as M
import debug as D

SYM = {d[1]: d[0] for d in C.OPDEF}
EFFECT = {d[1]: d[5] for d in C.OPDEF}
MAX_ROWS = 4000          # listing rows sent to the page
TRACE_ROWS = 10000       # steps recorded for the step-through view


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
        w = f"base:{i}"
        name = C.CODON_TO_OP[bases[i:i + 3]]; i += 3
        if C.HAS_IMM[name]:
            v = C.codon_value(bases[i:i + 3]) if i + 3 <= len(bases) else 0
            i += 3
            items.append(C.op(name, imm=v, where=w))
        else:
            items.append(C.op(name, where=w))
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


STACK_SHOWN = 32         # stack values recorded per step
WRITES_MAX = 50_000      # writes to the program's variables kept for the memory view
MEM_SHOWN = 4096         # bytes of the program's data shown in the memory view
TIMER_STEPS = 10_000      # the PIT: IRQ0 every this many steps (when the program unmasks it and STIs)
NORMAL_END = ("halted", "program returned", "input exhausted")
STORES = {"STORE": 8, "STORE8": 1, "STORE16": 2, "STORE32": 4}
FETCHES = {"FETCH": 8, "FETCH8": 1, "FETCH16": 2, "FETCH32": 4}
BINOPS = {"ADD": "+", "SUB": "-", "MUL": "*", "DIV": "/", "MOD": "%", "AND": "&", "OR": "|",
          "XOR": "^", "SHL": "<<", "SHR": ">>", "SAR": ">>", "EQ": "==", "LT": "<", "GT": ">", "ULT": "<"}


class Paused(C.Stop): pass
DEBUG_HISTORY = 2000      # steps a debug session keeps, the newest


class TraceEmu(C.Emulator):
    """the emulator, recording the first TRACE_ROWS steps of the program's own
    code (or of everything, with lib=True): the stacks before and after, the
    memory read or written, jumps, and how much had been printed.  Writes to
    the program's own variables are logged for the whole run."""
    def __init__(self, items, recover=False, lib=False, data=(), labels=None, ring=False, **k):
        super().__init__(items, **k)
        self.dbg = None                        # a Debugger: pauses between opcodes
        self.ring = ring                       # keep the newest DEBUG_HISTORY steps, not the first TRACE_ROWS
        M.lay_boot_structures(self)            # GDT, IDT and page tables, as the boot loader leaves them
        self.mach = M.Recorder()
        self.hw_irq = False
        self.lock, self.lock_n = None, 0       # tests: (pc, rbx, rsp) at each opcode, to compare with x86.js
        self._row = None                       # the trace row of the step running now, for its I/O and interrupts
        self.bases = {a: int(it.where[5:]) for it, a in zip(items, self.addrs)      # DNA: opcode -> its codon's base
                      if it.kind == "op" and it.where.startswith("base:")}
        self.hits = {} if self.bases else None   # DNA: how often each opcode ran
        self.stop_bases = []                   # DNA, safety off: the base of every stop
        self._last_sys = None
        self.code = M.Code(self, items, labels or {})
        self.rec = collections.deque(maxlen=DEBUG_HISTORY) if ring else []
        self.recover, self.crashes, self.first_crash = recover, collections.Counter(), None
        self.end = self.addrs[-2] if len(self.addrs) > 1 else None   # the final HALT
        self.user = {a for it, a in zip(items, self.addrs) if it.kind == "op" and not _is_lib(it.where)}
        self.lines = {a: _line(it.where) for it, a in zip(items, self.addrs) if it.kind == "op"}
        self.lib = lib
        self.data = data                      # [(lo, hi)] the program's own variables
        self.writes = collections.deque(maxlen=WRITES_MAX) if ring else []   # (step, address, bytes[, old bytes]) into them
        self.opn = collections.Counter()      # every opcode executed
        self.opmine = collections.Counter()   # ... in the program's own code
        self.calls = collections.Counter()    # CALL targets
        self.own = 0                          # steps in the program's own code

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

    # the Machine tab's logs
    def port_in(self, port, size):
        v = super().port_in(port, size)
        self.mach.port(self, "in", port, size, v)
        if self._row is not None: self._row.setdefault("io", []).append(("in", port & 0xFFFF, size, v))
        return v
    def port_out(self, port, size, v):
        v &= (1 << (8 * size)) - 1
        self.mach.port(self, "out", port, size, v)
        if self._row is not None: self._row.setdefault("io", []).append(("out", port & 0xFFFF, size, v))
        super().port_out(port, size, v)
    def interrupt(self, vec, ret_addr, err=0):
        ent = self.ops.get(self.cur)
        if self.hw_irq: kind = "hardware"
        elif ent and ent[0] in ("INT", "BRK"): kind = "software"
        else: kind = "exception"
        h = self.rd(C.HANDLERS + vec * 8, 8)
        self.mach.interrupt(self, vec, ret_addr, err, kind, h)
        if self._row is not None: self._row["irq"] = (vec, kind, h)
        if self.dbg is not None: self.dbg.irq(vec, M.vector_name(vec), kind)
        super().interrupt(vec, ret_addr, err)
    def exception(self, vec, err, why):
        self.mach.interrupt(self, vec, self.cur, err, "exception", 0)
        super().exception(vec, err, why)
    def op_LIDT(self, _):
        a = self.pop(); self.idt_limit, self.idt_base = self.rd(a, 2), self.rd(a + 2, 8)
    def op_LGDT(self, _):
        a = self.rd(self.rbx, 8); super().op_LGDT(_); self.gdt_limit = self.rd(a, 2)
    def _stopped(self, why):
        """keep the machine's state at a stop that was not a normal end"""
        if why == "paused" or why.startswith("step limit") or why == "input exhausted": return
        if self.recover and self.cur == self.end: return             # the gene's last codon: its end
        if why in NORMAL_END and not self.recover: return          # safety off: a HALT codon is a stop too
        b = self.bases.get(self.cur) if self.bases else None
        if b is not None and len(self.stop_bases) < 1_000_000: self.stop_bases.append(b)
        if len(self.mach.crashes) < M.CRASH_LOG:
            self.mach.crashes.append({"g": self.steps - 1, "why": why, "kind": self._crash_kind(why), "base": None if b is None else b + 1,
                                      "state": M.state(self, self.code)})

    def run(self, max_steps):
        """safety off keeps going: a codon that stops the machine is logged
        and execution carries on with the next codon"""
        if not self.recover:
            why = super().run(max_steps)
            self._stopped(why)
            return why
        while True:
            why = super().run(max_steps)
            if why == "paused": return why
            self._stopped(why)
            if self.steps >= max_steps or why == "input exhausted" or self.cur == self.end:
                return why
            if self.first_crash is None: self.first_crash = (self.steps, why)
            self.crashes[self._crash_kind(why)] += 1
            ent = self.ops.get(self.cur)
            if ent is None: return why
            self.pc = ent[2]
            if self.dbg is not None: self.dbg.stopped(why)

    def _depth(self): return (C.DSTACK_TOP - self.rbx) // 8

    def _stack(self):
        """(depth, the top STACK_SHOWN values, bottom first)"""
        depth = self._depth()
        if depth <= 0 or depth > 1 << 20: return depth, []
        n = min(depth, STACK_SHOWN)
        return depth, [C.s64(self.rd(self.rbx + 8 * j, 8)) for j in range(n)][::-1]

    def _rstack(self):
        """the return stack, top first (8 entries at most), without the exit address"""
        n = (C.RSTACK_TOP - self.rsp) // 8 - 1
        if n <= 0 or n > 1 << 20: return []
        return [self.rd(self.rsp + 8 * j, 8) for j in range(min(n, 8))]

    def _peek(self, k):
        """the k-th value from the top before an op (0 = top), or None"""
        if self._depth() <= k: return None
        try: return self.rd(self.rbx + 8 * k, 8)
        except Exception: return None

    def _in_data(self, a, n):
        return any(a < hi and a + n > lo for lo, hi in self.data)

    def _loop(self, max_steps):
        ops, rec = self.ops, self.rec
        last = -2
        while True:
            if self.steps >= max_steps: raise C.Stop(f"step limit {max_steps:,} reached")
            if self.timer and self.steps >= self.next_tick:          # the PIT: IRQ0 every `timer` steps
                self.next_tick = self.steps + self.timer
                if self.iflag and not self.ports.get(0x21, 0xFF) & 1:
                    self.hw_irq = True
                    try: self.interrupt(32, self.pc)
                    finally: self.hw_irq = False
            ent = ops.get(self.pc)
            if ent is None:
                if not self.decode(self.pc): raise C.Stop(f"execution reached 0x{self.pc:X}, which is not an instruction")
                ent = ops[self.pc]
            name, imm, nxt, it = ent
            cur = self.cur = self.pc
            dbg = self.dbg
            if dbg is not None and dbg.stop_here(cur, name): raise Paused("paused")
            if self.lock is not None and len(self.lock) < self.lock_n: self.lock.append((cur, self.rbx, self.rsp))
            mine = cur in self.user
            if mine:
                self.own += 1
                if self.hits is not None: self.hits[cur] = self.hits.get(cur, 0) + 1
            g = self.steps
            want = (mine or self.lib) and (self.ring or len(rec) < TRACE_ROWS)
            if want:
                row = {"g": g, "pc": cur, "op": name, "imm": imm}
                if last != g - 1:                                   # the step before was not recorded
                    row["bdepth"], row["before"] = self._stack()
                if name in STORES or name in FETCHES:
                    a = self._peek(0)
                    if a is not None:
                        n = STORES.get(name) or FETCHES[name]
                        row["mem"] = {"rw": "w" if name in STORES else "r", "a": a, "n": n}
                        if name in STORES: row["mem"]["v"] = self._peek(1)
                elif name == "MOVE":
                    n, dst, src = self._peek(0), self._peek(1), self._peek(2)
                    if n is not None and src is not None: row["mem"] = {"rw": "m", "a": dst, "n": n, "src": src}
                elif name == "FILL":
                    b, n, dst = self._peek(0), self._peek(1), self._peek(2)
                    if dst is not None: row["mem"] = {"rw": "f", "a": dst, "n": n, "v": b}
                elif name in ("JZ", "JNZ"):
                    row["flag"] = self._peek(1)
            wtarget = None
            if self.data and (name in STORES or name in ("MOVE", "FILL")):     # the program's variables
                if name in STORES: a, n = self._peek(0), STORES[name]
                elif name == "MOVE": a, n = self._peek(1), self._peek(0)
                else: a, n = self._peek(2), self._peek(1)
                if a is not None and n and n < 1 << 20 and self._in_data(a, n):
                    wtarget = (a, n, bytes(self.mem[a:a + n]) if self.ring else None)
            wt = dbg.write_target(name, self._peek) if dbg is not None else None
            self.steps += 1
            self.pc = nxt
            self._row = row if want else None
            getattr(self, "op_" + name)(imm)
            self._row = None
            self.opn[name] += 1
            if mine: self.opmine[name] += 1
            if name == "CALL": self.calls[self.pc] += 1
            if wtarget and (self.ring or len(self.writes) < WRITES_MAX):
                a, n, old = wtarget
                self.writes.append((g, a, bytes(self.mem[a:a + n])) + ((old,) if old is not None else ()))
            if dbg is not None: dbg.after(wt)
            if want:
                row["depth"], row["after"] = self._stack()
                row["rs"] = self._rstack()
                row["rbx"], row["rsp"], row["rfl"] = self.rbx, self.rsp, self.flags()
                sysregs = (self.cr.get(0, 0), self.cr.get(2, 0), self.cr.get(3, 0), self.cr.get(4, 0),
                           self.cr.get(8, 0), self.msr.get(0xC0000080, 0))
                if sysregs != self._last_sys:              # control registers: only on the steps that change them
                    row["sys"] = sysregs; self._last_sys = sysregs
                row["next"] = self.pc
                row["outn"] = self.out.tell()
                if name in FETCHES and "mem" in row and row["after"]: row["mem"]["v"] = row["after"][-1]
                rec.append(row)
                last = g


def _frame(code, r):
    """one return-stack entry for the step view: the call it returns to, or a value"""
    c = code.call_site(r)
    if c is None: return {"v": M.hx(r), "fn": code.fn(r)}
    loc = code.loc(c) or {}
    return {"fn": code.fn(c), "line": loc.get("line", 0), "file": loc.get("file", "")}


def _names(labels, addrs, items):
    """address -> label, and a function naming any address (LABEL or LABEL+8)"""
    by_addr = {}
    for k, v in labels.items():
        if v < len(addrs): by_addr.setdefault(addrs[v], k)
    starts = sorted(by_addr)
    lo, hi = C.PROGRAM_BASE, addrs[-1] if addrs else C.PROGRAM_BASE
    import bisect
    def where(pc):
        j = bisect.bisect_right(starts, pc) - 1
        return by_addr[starts[j]] if j >= 0 else ""
    def name(v):
        if v is None: return "?"
        u = v & C.M64
        if lo <= u < hi:
            j = bisect.bisect_right(starts, u) - 1
            if j >= 0:
                off = u - starts[j]
                return by_addr[starts[j]] + (f"+{off}" if off else "")
            return f"0x{u:X}"
        return str(C.s64(v))
    return by_addr, where, name


def _num(v, name):
    s = name(v)
    if s == str(C.s64(v)) and 32 <= v < 127 and v not in (34, 92): s += f" '{chr(v)}'"
    return s


def _js(v):
    """a number JavaScript holds exactly, or its text"""
    return v if v is None or -(1 << 53) < v < (1 << 53) else str(v)


def explain(s, before, name):
    """one line: what this step did"""
    op, imm, after = s["op"], s["imm"], s["after"]
    b = lambda k: name(before[-1 - k]) if len(before) > k else "?"
    a0 = name(after[-1]) if after else "?"
    if op == "LIT":
        n = name(imm)
        if n != str(C.s64(imm)) and not n.startswith("0x"): return f"pushed the address of {n}"
        return f"pushed {_num(imm & C.M64, name)}"
    if op in BINOPS:
        sym = BINOPS[op]
        if op in ("EQ", "LT", "GT", "ULT"):
            return f"compared {b(1)} {sym} {b(0)}{' (unsigned)' if op == 'ULT' else ''}: {'true' if after and after[-1] else 'false'}, pushed {a0}"
        return f"took {b(1)} and {b(0)}, pushed {b(1)} {sym} {b(0)} = {a0}"
    if op in ("NEG", "INV", "NOT"):
        return {"NEG": f"negated {b(0)}: {a0}", "INV": f"flipped every bit of {b(0)}: {a0}",
                "NOT": f"{b(0)} {'is' if after and after[-1] else 'is not'} zero, pushed {a0}"}[op]
    if op == "UDIVMOD": return f"divided {b(1)} by {b(0)} (unsigned): remainder {name(after[-2]) if len(after) > 1 else '?'}, quotient {a0}"
    if op == "DUP": return f"copied the top value {b(0)}"
    if op == "DROP": return f"threw away {b(0)}"
    if op == "SWAP": return f"swapped {b(1)} and {b(0)}"
    if op == "OVER": return f"copied the second value {b(1)} to the top"
    if op == "ROT": return f"rotated the top three: {b(2)} moved to the top"
    if op == "PICK": return f"copied the value {b(0)} places down: {a0}"
    if op == "TOR": return f"moved {b(0)} to the return stack"
    if op == "RFROM": return f"took {a0} back from the return stack"
    if op in ("JZ", "JNZ"):
        f = s.get("flag"); t = b(0)
        jumped = s["next"] == (before[-1] & C.M64 if before else None)
        fl = name(f) if f is not None else "?"
        return (f"the flag {fl} is {'zero' if f == 0 else 'not zero'}: "
                + (f"jumped to {t}" if jumped else "went on to the next opcode"))
    if op == "JMP": return f"jumped to {name(s['next'])}"
    if op == "CALL": return f"called {name(s['next'])} (the return address went on the return stack)"
    if op == "RET": return f"returned to {name(s['next'])}" if s.get("next") else "returned"
    m = s.get("mem")
    if op in FETCHES and m: return f"read {m['n']} byte{'s' if m['n'] > 1 else ''} at {name(m['a'])}: {_num(m.get('v', 0) & C.M64, name)}"
    if op in STORES and m: return f"wrote {_num((m.get('v') or 0) & ((1 << (8 * m['n'])) - 1), name)} to {name(m['a'])} ({m['n']} byte{'s' if m['n'] > 1 else ''})"
    if op == "MOVE" and m: return f"copied {m['n']} bytes from {name(m['src'])} to {name(m['a'])}"
    if op == "FILL" and m: return f"filled {m['n']} bytes at {name(m['a'])} with {m['v'] & 255}"
    if op == "START": return "start codon: does nothing"
    if op == "HALT": return "stopped the machine"
    if op == "WAIT": return "waited for an interrupt (hlt)"
    if op in ("OUTB", "OUTW", "OUTL"): return f"sent {b(1)} to I/O port {b(0)}"
    if op in ("INB", "INW", "INL"): return f"read I/O port {b(0)}: {a0}"
    return f"{op} {EFFECT.get(op, '')}".strip()


def _data_ranges(items, addrs, labels):
    """the program's own variables: [(lo, hi)] and [{name, a, size}]"""
    ranges, cur = [], None
    for i, it in enumerate(items):
        if it.kind == "op" or _is_lib(it.where) or not it.where.startswith("playground.aa"): continue
        lo, hi = addrs[i], addrs[i + 1]
        if hi <= lo: continue
        if cur and cur[1] == lo: cur[1] = hi
        else: cur = [lo, hi]; ranges.append(cur)
    ranges = [tuple(r) for r in ranges]
    inside = lambda a: any(lo <= a < hi for lo, hi in ranges)
    marks = sorted({addrs[v]: k for k, v in labels.items() if v < len(addrs) and inside(addrs[v])}.items())
    vars_ = []
    for j, (a, k) in enumerate(marks):
        end = next(hi for lo, hi in ranges if lo <= a < hi)
        if j + 1 < len(marks) and marks[j + 1][0] < end: end = marks[j + 1][0]
        vars_.append({"name": k, "a": a, "size": end - a})
    return ranges, vars_


def _prepare(src, mode="aa", stdin="", max_steps=3_000_000, lib=False, ring=False):
    """a program loaded into a TraceEmu, ready to run"""
    items, labels, kind, dna_text = _load(src, mode)
    out = io.BytesIO()
    if kind == "raw": max_steps = min(max_steps, 2_000_000)   # wild code can loop: stop sooner
    inp = io.BytesIO(stdin.encode("latin-1", "replace"))
    code, addrs = C.codegen(items)
    ranges, vars_ = _data_ranges(items, addrs, labels)
    initial = {(lo, hi): bytes(code[lo - C.PROGRAM_BASE:hi - C.PROGRAM_BASE]) for lo, hi in ranges}
    emu = TraceEmu(items, out=out, inp=inp, recover=kind == "raw", lib=lib, data=ranges, labels=labels,
                   timer=TIMER_STEPS, ring=ring)
    return {"emu": emu, "items": items, "labels": labels, "kind": kind, "dna_text": dna_text, "out": out, "code": code,
            "ranges": ranges, "vars": vars_, "initial": initial, "max_steps": max_steps, "lib": lib, "ms": 0}


def _run(ctx):
    import time
    t0 = time.time()
    why = ctx["emu"].run(ctx["max_steps"])
    ctx["ms"] += int((time.time() - t0) * 1000)
    return why


def run_program(src, mode="aa", stdin="", max_steps=3_000_000, lib=False):
    ctx = _prepare(src, mode, stdin, max_steps, lib)
    return _result(ctx, _run(ctx))


def _result(ctx, why):
    """everything the page shows about a run, at its end or at a pause"""
    emu, items, labels, kind, out, code = ctx["emu"], ctx["items"], ctx["labels"], ctx["kind"], ctx["out"], ctx["code"]
    ranges, initial, lib, ms = ctx["ranges"], ctx["initial"], ctx["lib"], ctx["ms"]
    vars_ = [dict(v) for v in ctx["vars"]]
    by_addr, where, name = _names(labels, emu.addrs, items)

    trace, prev = [], None
    rows = list(emu.rec)
    if emu.ring and rows and "before" not in rows[0]: rows = rows[1:]     # the oldest kept step: its stack before is gone
    for s in rows:
        before = s.get("before", prev["after"] if prev else [])
        bdepth = s.get("bdepth", prev["depth"] if prev else 0)
        t = {"g": s["g"], "pc": s["pc"], "op": s["op"], "imm": _js(s["imm"]), "codon": C.OP_TO_CODON[s["op"]],
             "depth": s["depth"], "after": [_js(x) for x in s["after"]], "bdepth": bdepth,
             "before": [_js(x) for x in before], "top": [_js(x) for x in s["after"][-6:]],
             "in": where(s["pc"]), "now": where(s.get("next")) if s.get("next") is not None else None, "line": emu.lines.get(s["pc"], 0),
             "lib": s["pc"] not in emu.user, "outn": s["outn"],
             "rs": [where(r) or name(r) for r in s["rs"]],
             "what": explain(s, before, name),
             "nx": _js(s["next"])}
        # RBX and RSP: the page works them out from depth and rd (0x180000 - 8 depth, 0x200000 - 8 (rd + 1))
        if C.RSTACK_BASE <= s["rsp"] <= C.RSTACK_TOP and s["rbx"] == C.DSTACK_TOP - 8 * s["depth"]:
            t["rd"] = (C.RSTACK_TOP - s["rsp"]) // 8 - 1
        else: t["rbx"], t["rsp"] = M.hx(s["rbx"]), M.hx(s["rsp"])      # a task's own stacks (CTXSW)
        if prev is None or s["rfl"] != prev["rfl"]: t["rfl"] = M.hx(s["rfl"])
        if s["pc"] in emu.bases: t["base"] = emu.bases[s["pc"]] + 1          # 1-based, as biologists count
        if prev is None or s["rs"] != prev["rs"]:             # the call stack, on the steps that change it
            t["bt"] = [_frame(emu.code, r) for r in s["rs"]]
        if "sys" in s: t["sys"] = dict(zip(("cr0", "cr2", "cr3", "cr4", "cr8", "efer"), map(M.hx, s["sys"])))
        if "io" in s:
            t["io"] = [{"d": d, "port": M.hx(p), "name": M.port_name(p), "size": z, "v": M.hx(v)} for d, p, z, v in s["io"][:8]]
        if "irq" in s:
            vec, ik, h = s["irq"]
            t["irq"] = {"vec": vec, "name": M.vector_name(vec), "kind": ik, "handler": emu.code.fn(h) if h else None}
        if "mem" in s:
            m = {k: (_js(v) if isinstance(v, int) else v) for k, v in s["mem"].items()}
            m["name"] = name(s["mem"]["a"]); t["mem"] = m
        trace.append(t)
        prev = s

    depth = (C.DSTACK_TOP - emu.rbx) // 8
    text = out.getvalue().decode("latin-1")
    if kind == "raw" and why != "paused":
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

    fdepth, fstack = emu._stack() if 0 < depth <= 1 << 20 else (depth, [])
    mem = []                                       # the program's data now, for the memory view
    shown = 0
    for lo, hi in ranges:
        if shown >= MEM_SHOWN: break
        hi2 = min(hi, lo + MEM_SHOWN - shown); shown += hi2 - lo
        mem.append({"a": lo, "now": emu.mem[lo:hi2].hex(), "was": initial[(lo, hi)][:hi2 - lo].hex()})
    for v in vars_:                                # first 64 bytes of each variable, before and after the run
        lo, hi = next(r for r in ranges if r[0] <= v["a"] < r[1])
        n = min(v["size"], 64)
        v["was"] = initial[(lo, hi)][v["a"] - lo:v["a"] - lo + n].hex()
        v["now"] = emu.mem[v["a"]:v["a"] + n].hex()
    rtop = emu._rstack()
    items_end = C.PROGRAM_BASE + len(code)
    _LAST.update(emu=emu, end=items_end)
    report = {
        "why": why, "steps": emu.steps, "own": emu.own, "ms": ms, "kind": kind,
        "depth": depth, "stack": [name(x) for x in fstack],
        "rdepth": max(0, (C.RSTACK_TOP - emu.rsp) // 8 - 1), "rstack": [where(r) or name(r) for r in rtop],
        "ops": emu.opn.most_common(12), "nops": len(emu.opn), "ops_own": emu.opmine.most_common(12),
        "calls": [(where(a) or name(a), c, a in emu.user) for a, c in
                  sorted(emu.calls.items(), key=lambda x: (x[0] not in emu.user, -x[1]))[:16]],
        "vars": vars_, "mem": mem, "writes_total": len(emu.writes),
        "outbytes": len(text),
        "machine": M.machine(emu, emu.code, emu.mach, items_end),
        "dna": gene_map(emu, items, ctx["dna_text"]) if emu.bases else None,
    }
    writes = [{"g": w[0], "a": w[1], "hex": w[2].hex(), **({"old": w[3].hex()} if len(w) > 3 else {})} for w in emu.writes]
    return {"out": text, "why": why, "steps": emu.steps,
            "ok": why in ("halted", "program returned", "input exhausted"), "ms": ms,
            "trace": trace, "depth": depth, "report": report, "writes": writes, "lib": lib}


# ---- the step debugger: a run that pauses between opcodes ----
_DBG = {}


def _label_addrs(ctx):
    emu = ctx["emu"]
    return {k: emu.addrs[v] for k, v in ctx["labels"].items() if v < len(emu.addrs)}


def debug_start(src, mode="aa", stdin="", spec=None, lib=False, how="run", max_steps=3_000_000):
    """start a debug session: run to the first breakpoint (how="run") or
    pause before the program's first opcode (how="step")"""
    ctx = _prepare(src, mode, stdin, max_steps, lib, ring=True)
    ctx["args"] = (src, mode, stdin, max_steps, lib)
    emu = ctx["emu"]
    ctx["labs"] = _label_addrs(ctx)
    emu.dbg = D.Debugger(emu, ctx["labs"], lib)
    emu.dbg.set_spec(spec or {})
    if how == "step": emu.dbg.mode = "step"
    _DBG.clear(); _DBG.update(ctx=ctx, last={}, spec=spec or {})
    return _debug_go(ctx)


def debug_goto(k, spec=None):
    """pause after exactly k opcodes (before the next one, library or not): to
    keep up with the x86 machine.  Going back starts the run again: it is
    deterministic, so it gets to the same place."""
    ctx = _session()
    k = int(k)
    if spec is not None: _DBG["spec"] = spec
    if k < ctx["emu"].steps or ctx.get("done"):
        hits = ctx["emu"].dbg.hits
        ctx = _prepare(*ctx["args"], ring=True) | {"args": ctx["args"], "labs": ctx["labs"]}
        emu = ctx["emu"]
        emu.dbg = D.Debugger(emu, ctx["labs"], ctx["lib"])
        emu.dbg.set_spec(_DBG["spec"]); emu.dbg.hits = hits
        _DBG["ctx"] = ctx
    emu = ctx["emu"]
    emu.dbg.set_spec(_DBG["spec"])
    emu.dbg.skip, emu.dbg.temp, emu.dbg.mode, emu.dbg.goto = -1, set(), "run", k
    return _debug_go(ctx)


def _session():
    ctx = _DBG.get("ctx")
    if ctx is None: raise C.CATGError("no debug session: press Debug first")
    return ctx


def debug_cmd(cmd, spec=None, line=0):
    """continue, step, over, out or cursor (run to `line`) from a pause"""
    ctx = _session()
    if ctx.get("done"): raise C.CATGError("the program has ended: press Debug to run it again")
    emu = ctx["emu"]; dbg = emu.dbg
    if spec is not None: dbg.set_spec(spec); _DBG["spec"] = spec
    dbg.skip, dbg.temp, dbg.mode, dbg.rsp0 = emu.steps, set(), "run", emu.rsp
    if cmd in ("step", "over", "out"): dbg.mode = cmd
    elif cmd == "cursor":
        addrs = dbg._line_starts().get(int(line))
        if not addrs: raise C.CATGError(f"line {line} has no code to stop at")
        dbg.temp = set(addrs)
    elif cmd != "continue": raise C.CATGError(f"unknown debugger command {cmd}")
    return _debug_go(ctx)


def debug_watch(spec):
    """new breakpoints or watches while paused: the watches' values now, errors in the breakpoints"""
    ctx = _session()
    emu = ctx["emu"]
    emu.dbg.set_spec(spec); _DBG["spec"] = spec
    _, _, name = _names(ctx["labels"], emu.addrs, ctx["items"])
    return {"watches": D.watch_values(emu, spec.get("watches", []), ctx["labs"], name, dict(_DBG["last"])),
            "errors": emu.dbg.errors}


def _debug_go(ctx):
    why = _run(ctx)
    emu = ctx["emu"]
    if why != "paused": ctx["done"] = True
    res = _result(ctx, why)
    _, where, name = _names(ctx["labels"], emu.addrs, ctx["items"])
    dbg, spec = emu.dbg, _DBG["spec"]
    st = {"paused": why == "paused", "g": emu.steps, "hits": dbg.hits, "errors": dbg.errors,
          "rbx": M.hx(emu.rbx), "rsp": M.hx(emu.rsp),
          "watches": D.watch_values(emu, spec.get("watches", []), ctx["labs"], name, _DBG["last"])}
    if why == "paused":
        pc = emu.pc
        op, imm = emu.ops[pc][0], emu.ops[pc][1]
        st.update(reason=dbg.reason[0], key=dbg.reason[1], pc=pc, op=op, imm=_js(imm), codon=C.OP_TO_CODON[op],
                  line=emu.lines.get(pc, 0), fn=where(pc) or "(top level)", lib=pc not in emu.user,
                  bt=[_frame(emu.code, r) for r in emu._rstack()], rd=res["report"]["rdepth"],
                  base=emu.bases[pc] + 1 if pc in emu.bases else None)
    else:
        st["reason"] = why
    res["debug"] = st
    return res


GENE_BINS = 600            # columns of the gene's heat strip
BUSIEST = 12


def gene_map(emu, items, bases):
    """where in the DNA the machine went: runs and stops per codon, in bins
    along the sequence, the busiest codons, and the reach"""
    first = {}                                   # codon's base -> its first opcode's address
    for it, a in zip(items, emu.addrs):
        if it.kind == "op" and it.where.startswith("base:"):
            first.setdefault(int(it.where[5:]), (a, it.name))
    starts = sorted(first)
    if not starts: return None
    lo, n = starts[0], len(starts)
    runs = [emu.hits.get(first[b][0], 0) for b in starts]
    nb = min(GENE_BINS, n)
    bins = [[0, 0, 0, 0] for _ in range(nb)]     # [runs, codons that ran, codons, stops]
    for k, (b, r) in enumerate(zip(starts, runs)):
        x = bins[k * nb // n]
        x[0] += r; x[1] += r > 0; x[2] += 1
    idx = {b: k for k, b in enumerate(starts)}
    for b in emu.stop_bases:
        if b in idx: bins[idx[b] * nb // n][3] += 1
    edges = [starts[j * n // nb] for j in range(nb)] + [starts[-1] + 3]
    import heapq
    top = heapq.nlargest(BUSIEST, range(n), key=runs.__getitem__)
    busiest = [{"base": starts[k] + 1, "codon": bases[starts[k]:starts[k] + 3], "op": first[starts[k]][1], "runs": runs[k]}
               for k in top if runs[k]]
    reached = sum(1 for r in runs if r)
    return {"start": lo + 1, "codons": n, "length": len(bases), "reached": reached, "runs": sum(runs),
            "max": max(runs), "bins": bins, "edges": [e + 1 for e in edges], "busiest": busiest,
            "stops": len(emu.stop_bases), "frame": lo % 3 + 1}


_LAST = {}                 # the last run's machine, for page_walk and peek


def _addr(v):
    """an address typed in the page: 0x1F00, 1F00h, 4096 or a label of the last run"""
    if isinstance(v, int): return v
    t = str(v).strip().replace("_", "")
    emu = _LAST.get("emu")
    if emu is not None:
        for a, k in emu.code.by_addr.items():
            if k == t: return a
    try:
        if t.lower().startswith("0x"): return int(t, 16)
        if t.lower().endswith("h"): return int(t[:-1], 16)
        return int(t, 10)
    except ValueError:
        try: return int(t, 16)
        except ValueError: raise C.CATGError(f"not an address or a label: {t}")


def page_walk(addr):
    if "emu" not in _LAST: raise C.CATGError("run a program first")
    return M.walk(_LAST["emu"], _addr(addr))


def peek(addr, n=256):
    if "emu" not in _LAST: raise C.CATGError("run a program first")
    e = _LAST["emu"]
    return M.peek(e, e.code, _LAST["end"], _addr(addr), n)


def _b64(b):
    import base64
    return base64.b64encode(bytes(b)).decode()


def x86_image(src, mode="aa", stdin="", max_steps=3_000_000):
    """what playground/x86.js needs to run the program as real x86-64 code:
    memory below 0xA000 as the 16-bit boot code leaves it (boot info, e820,
    page tables, the runtime with its GDT), the program's machine code, where
    each opcode starts (and whether it is the program's own, which opcode,
    which base of the DNA), and the runtime's 64-bit entry and halt loop"""
    items, labels, kind, _ = _load(src, mode)
    if kind == "raw": max_steps = min(max_steps, 2_000_000)
    return x86_image_items(items, kind, stdin, max_steps, labels)


def x86_image_items(items, kind="source", stdin="", max_steps=3_000_000, labels=None):
    import array, struct
    code, addrs = C.codegen(items)
    L = M.runtime_layout()
    rt = L["rt"]
    low = bytearray(0xA000)
    low[0x500] = 0x80
    e820 = [(0, 0x9FC00, 1), (0x9FC00, 0x400, 2), (0xF0000, 0x10000, 2), (0x100000, C.EMU_MEM - 0x100000, 1)]
    struct.pack_into("<I", low, 0x504, len(e820))
    for k, (b, l, ty) in enumerate(e820): struct.pack_into("<QQII", low, 0x600 + 24 * k, b, l, ty, 1)
    struct.pack_into("<Q", low, 0x1000, 0x2003)
    for k in range(4): struct.pack_into("<Q", low, 0x2000 + 8 * k, 0x3003 + 0x1000 * k)
    for k in range(2048): struct.pack_into("<Q", low, 0x3000 + 8 * k, 0x83 + 0x200000 * k)
    low[M.RT_BASE:M.RT_BASE + len(rt)] = rt
    entry = rt.find(bytes.fromhex("66b810008ed8"))                 # long_entry: mov ax, 0x10; mov ds, ax
    halt = rt.find(bytes.fromhex("ffd0faf4ebfc"), entry)           # call rax; halt_forever: cli; hlt; jmp
    if entry < 0 or halt < 0: raise C.CATGError("runtime layout not recognised")
    byte = {d[1]: d[2] for d in C.OPDEF}
    ops, user, kinds, bases = array.array("i"), bytearray(), bytearray(), array.array("i")
    for it, a in zip(items, addrs):
        if it.kind != "op": continue
        ops.append(a); user.append(0 if _is_lib(it.where) else 1); kinds.append(byte[it.name])
        bases.append(int(it.where[5:]) + 1 if it.where.startswith("base:") else -1)
    syms = {}
    for k, v in (labels or {}).items():
        if v < len(addrs) and not k.startswith("__S"): syms.setdefault(addrs[v], k)
    for k, off in M.RUNTIME_SYMS.items(): syms[M.RT_BASE + off] = k
    return {"code": _b64(code), "base": C.PROGRAM_BASE, "low": _b64(low), "syms": sorted(syms.items()), "entry": M.RT_BASE + entry,
            "haltAt": M.RT_BASE + halt + 2, "gdt": L["gdt"], "gdtLimit": L["gdt_limit"],
            "ops": _b64(ops.tobytes()), "user": _b64(user), "kinds": _b64(kinds),
            "bases": _b64(bases.tobytes()) if kind in ("gene", "raw") else None,
            "input": _b64(stdin.encode("latin-1", "replace")), "timer": TIMER_STEPS,
            "recover": kind == "raw", "maxOps": max_steps, "kind": kind,
            "names": {d[2]: d[1] for d in C.OPDEF}}


# ---------------------------------------------------------------------
# the screen: a program with a framebuffer, run a slice at a time
# ---------------------------------------------------------------------
# The page gives the machine a framebuffer, as the boot loader does after
# `.video W H`, runs it in slices so the browser stays awake, and paints
# every frame on a canvas.  Keys go in the way the tests send them: as the
# bytes COM1 carries, escape sequences and all.  The pointer is moved the
# way tests/guitest.py moves it, by setting the mouse driver's own position.
SCREEN_MAX = (1920, 1200)         # no bigger, whatever is asked for
SCREEN_DEF = (640, 480)           # when the program does not say


ANSI = __import__("re").compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][0-9A-B]|\x1b[=>]")


class Keys:
    """COM1 for the page: what has been typed, handed over as the machine asks"""
    def __init__(self, text=b""): self.buf = bytes(text)
    def waiting(self, emu): return bool(self.buf)
    def read(self, n=1):
        b, self.buf = self.buf[:n], self.buf[n:]
        return b


_screen = None


def _screen_load(src, mode):
    """(items, labels, (w, h) it asks for)"""
    if mode in ("aa", "source"):
        if "__TERM_INIT" not in src:      # the machine has a framebuffer here, so the console
            src = "  __TERM_INIT C\n" + src   # takes it, as it does when the OS boots
        prog = C.assemble(src, "playground.aa")
        return prog.items, prog.labels, prog.video
    items, labels, _kind, _dna = _load(src, mode)
    return items, labels, (0, 0)


def _need_screen():
    if _screen is None: raise C.CATGError("no program is on the screen: start one first")
    return _screen


def screen_start(src, mode="aa", w=0, h=0, stdin=""):
    """a program with a framebuffer, ready to be run a slice at a time"""
    global _screen
    items, labels, video = _screen_load(src, mode)
    if not w or not h: w, h = video if video[0] and video[1] else SCREEN_DEF
    w = max(64, min(int(w), SCREEN_MAX[0]))
    h = max(64, min(int(h), SCREEN_MAX[1]))
    out, keys = io.BytesIO(), Keys(stdin.encode("latin-1", "replace"))
    emu = C.Emulator(items, out=out, inp=keys, timer=TIMER_STEPS, video=(w, h))
    _screen = {"emu": emu, "keys": keys, "out": out, "w": w, "h": h, "why": None,
               "labels": {n: emu.addrs[i] for n, i in labels.items()},
               "said": 0, "ms": 0, "slices": 0, "asked": video}
    return screen_state()


def screen_state():
    """what the page shows beside the picture"""
    s = _need_screen()
    text = s["out"].getvalue()[s["said"]:]
    s["said"] += len(text)
    out = {"w": s["w"], "h": s["h"], "steps": s["emu"].steps, "ms": s["ms"], "slices": s["slices"],
           "running": s["why"] is None, "why": s["why"], "out": text.decode("latin-1"),
           "keys": len(s["keys"].buf)}
    if s.get("stage") is not None:
        out["stage"] = s["stage"]
        out["stages"] = WORLD_STAGES
        out["frames"] = _world_var(s, "FRAMES")
    return out


def screen_step(steps=4_000_000):
    """run one slice; the page then asks for the frame.  -> screen_state()"""
    import time
    s = _need_screen()
    if s["why"] is None:
        t0 = time.time()
        try:
            why = s["emu"].run(s["emu"].steps + max(1, int(steps)))
        except C.CATGError as e:
            why = str(e)
        except C.Stop as e:
            why = str(e) or type(e).__name__
        s["ms"] = int((time.time() - t0) * 1000)
        s["slices"] += 1
        if not why.startswith("step limit"): s["why"] = why
        if s.get("stage") is not None: _world_stage(s)
    return screen_state()


def screen_frame():
    """the framebuffer as RGBA bytes, ready for a canvas.  Not JSON: the page
    is given the bytes themselves, which is a megabyte a frame at 640x480"""
    if _screen is None: return b""
    w, h, px = _screen["emu"].framebuffer()
    out = bytearray(px)
    out[0::4] = px[2::4]               # 0x00RRGGBB, little end first, is B G R 0
    out[2::4] = px[0::4]
    out[3::4] = b"\xFF" * (w * h)
    return bytes(out)


def screen_key(text):
    """keys from the page, as the bytes COM1 carries: "W", "\r", "\x1b[A" for up"""
    s = _need_screen()
    s["keys"].buf += text.encode("latin-1", "replace") if isinstance(text, str) else bytes(text)
    return screen_state()


def screen_mouse(x, y, down=None):
    """the pointer where the page has it, and a button pressed or let go, set
    in the mouse driver's own variables (there is no PS/2 mouse to emulate)"""
    s = _need_screen(); emu, lab = s["emu"], s["labels"]
    def put(n, v):
        if n in lab: emu.wr(lab[n], 8, v & C.M64)
    put("__T_MX", max(0, min(int(x), s["w"] - 1)))
    put("__T_MY", max(0, min(int(y), s["h"] - 1)))
    if down is not None: put("__T_MOLD", 1 if down else 0)
    return screen_state()


# ---------------------------------------------------------------------
# the whole OS on the screen, with world on its disk
# ---------------------------------------------------------------------
# The same machine the tests boot: the kernel from examples/kernel.aa, a
# CATG64FS disk holding the world program and the genomes the page was given,
# and the command typed at the shell.  Then it is an ordinary screen session:
# the page runs it a slice at a time and paints every frame.
#
# Be honest about what this costs.  Measured on this machine, in CPython and
# in Chromium alike (Pyodide is CPython), the emulator runs about 450,000
# machine steps a second, and world asks for:
#   booting the OS                 13.5 million steps
#   building the island            42.6 million steps
#   one frame at 640x480, full     26.8 million steps  (a minute a frame)
#   one frame of a 48x36 picture    about 1.5 million  (three seconds)
# So the page offers a small picture by default and says what it is doing.
def _repo(*parts):
    """a file of the repository, wherever this is run from: beside pg.py (in the
    page, where the files are fetched into /catg) or a folder up (the repository)"""
    for base in (HERE, os.path.dirname(HERE)):
        p = os.path.join(base, *parts)
        if os.path.exists(p): return p
    return os.path.join(HERE, *parts)


def KERNEL(): return _repo("examples", "kernel.aa")
def WORLD(): return _repo("examples", "apps", "world.aa")
WORLD_STAGES = ["booting the OS", "building the island", "playing"]
WORLD_PICTURE = {"small": (48, 36), "middling": (96, 72), "full": (0, 0)}
_world_at = {}


def world_labels():
    """where world.aa's own variables sit once the OS has loaded it"""
    global _world_at
    if not _world_at:
        path = WORLD()
        prog = C.assemble(open(path, encoding="utf-8").read(), path, app=True)
        _code, addrs = C.codegen(prog.items, C.APP_BASE)
        _world_at = {n: addrs[i] for n, i in prog.labels.items()}
    return _world_at


def _world_var(s, name, i=0):
    at = s.get("at") or {}
    if name not in at: return 0
    return C.s64(s["emu"].rd(at[name] + 8 * i, 8))


def _world_set(s, name, v):
    at = s.get("at") or {}
    if name in at: s["emu"].wr(at[name], 8, v & C.M64)


def _world_stage(s):
    """the boot, moved on by whatever the machine has got to"""
    if s["stage"] == 0:
        if "catg> " in ANSI.sub("", s["out"].getvalue().decode("latin-1")):   # the prompt is
                                                                             # coloured: ANSI and all
            s["keys"].buf += s["line"].encode() + b"\n"
            s["stage"] = 1
    elif s["stage"] == 1 and _world_var(s, "MODE") == 1:
        w, h = WORLD_PICTURE.get(s.get("picture", "small"), (48, 36))
        if w:                                  # a smaller picture, or the frames take a minute
            _world_set(s, "G3_MW", w); _world_set(s, "G3_MH", h)
        s["stage"] = 2


def world_start(dna, line, w=640, h=480, picture="small"):
    """the OS booted with world and these genomes ({name: FASTA text}) on its
    disk, and `line` typed at its shell.  The page drives it with screen_step"""
    global _screen
    if not isinstance(dna, dict) or not dna:
        raise C.CATGError("world: name the genomes to put on the disk")
    w = max(320, min(int(w), SCREEN_MAX[0]))
    h = max(240, min(int(h), SCREEN_MAX[1]))
    fs = C.FS2(C.make_disk([WORLD()], dna=False)[0])
    folder = fs.add(fs.add(fs.root, "dna", C.FS_DIR), "small", C.FS_DIR)
    for name, text in dna.items():
        name = os.path.basename(str(name))
        if not name.endswith(C.DNA_EXT): name += ".fa"
        fs.add(folder, name, C.FS_FILE, str(text).encode("latin-1", "replace"))
    text = open(KERNEL(), encoding="utf-8").read()
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith(".builtin"))
    kernel = C.assemble(text, KERNEL())         # without the GATC programs built into the image:
                                              # 800 KB of source the page would have to fetch and
                                              # compile for programs this game never calls
    out, keys = io.BytesIO(), Keys()
    emu = C.Emulator(kernel.items, out=out, inp=keys, timer=5000, disk=fs.to_bytes(),
                     bundle=C.build_bundle(kernel.builtins), video=(w, h))
    _screen = {"emu": emu, "keys": keys, "out": out, "w": w, "h": h, "why": None,
               "labels": {n: emu.addrs[i] for n, i in kernel.labels.items()},
               "said": 0, "ms": 0, "slices": 0, "asked": (w, h),
               "stage": 0, "line": str(line), "picture": picture, "at": world_labels()}
    return screen_state()


def screen_stop():
    """let the program and its megabytes go"""
    global _screen
    was = _screen is not None
    _screen = None
    return {"stopped": was}


def opcode_table():
    return [{"codon": d[4], "op": d[1], "sym": d[0], "effect": d[5], "imm": d[3],
             "hex": C.TEMPLATES[d[1]].hex(" "), "size": C.OP_SIZE[d[1]]} for d in C.OPDEF]


def api(fn, *args):
    """called from JavaScript: always returns JSON, errors included"""
    args = [a.to_py() if hasattr(a, "to_py") else a for a in args]     # JavaScript objects and arrays: Python dicts and lists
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
