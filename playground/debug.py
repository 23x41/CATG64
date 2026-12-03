"""The playground's step debugger: breakpoints, conditions, watches and
watchpoints for a TraceEmu that pauses between opcodes.

The emulator calls Debugger.stop_here() before every opcode (it pauses when
that returns a reason) and Debugger.after() after it, for watchpoints.

Expressions (conditions and watches) are small and safe:
    TOS  NOS  S0 S1 ... (stack, 0 = top)   depth  rdepth  step
    RBX RSP RIP IF CR0 CR2 CR3 CR4 CR8      labels (their address)
    numbers: 42  -7  0x1F  0b101  'A'
    memory: [COUNT]  qword [x]  dword [x]  word [x]  byte [x]
    + - * / % & | ^ << >>  == != < > <= >=  && || !  ~  ( )
Values are signed 64-bit, as the stack holds them.
"""
import re
import CATG64 as C


class DebugError(C.CATGError): pass


# ---------------------------------------------------------------- expressions

TOKEN = re.compile(r"\s*(?:(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)|('(?:\\.|[^'])')|"
                   r"(&&|\|\||<<|>>|==|!=|<=|>=|[-+*/%&|^~!<>()\[\]])|([A-Za-z_.$?@][\w.$?@]*))")
SIZES = {"byte": 1, "word": 2, "dword": 4, "qword": 8}
BINARY = [("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", ">", "<=", ">="), ("<<", ">>"), ("+", "-"), ("*", "/", "%")]
STORES = {"STORE": 8, "STORE8": 1, "STORE16": 2, "STORE32": 4}
REGS = {"RBX", "RSP", "RIP", "IF", "CR0", "CR2", "CR3", "CR4", "CR8"}


def _tokens(text):
    out, i = [], 0
    text = text.strip()
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m or m.end() == i: raise DebugError(f"cannot read {text[i:]!r} in {text!r}")
        num, ch, op, name = m.groups()
        if num: out.append(("n", int(num.replace("_", ""), 0)))
        elif ch:
            body = ch[1:-1]
            out.append(("n", ord(body.encode().decode("unicode_escape")) if body.startswith("\\") else ord(body)))
        elif op: out.append(("o", op))
        else: out.append(("w", name))
        i = m.end()
    return out


def s64(v): return C.s64(v & C.M64)


def compile_expr(text, labels):
    """text -> a function of the emulator giving a signed 64-bit value"""
    toks, pos = _tokens(text), [0]
    if not toks: raise DebugError("empty expression")
    def peek(): return toks[pos[0]] if pos[0] < len(toks) else (None, None)
    def take(): t = peek(); pos[0] += 1; return t
    def expect(o):
        if take() != ("o", o): raise DebugError(f"expected {o} in {text!r}")

    def binary(level):
        if level == len(BINARY): return unary()
        left = binary(level + 1)
        while peek()[0] == "o" and peek()[1] in BINARY[level]:
            op = take()[1]; right = binary(level + 1)
            left = _bin(op, left, right)
        return left

    def unary():
        k, v = peek()
        if k == "o" and v in "-!~+":
            take(); f = unary()
            return {"-": lambda e: s64(-f(e)), "!": lambda e: int(not f(e)), "~": lambda e: s64(~f(e)), "+": f}[v]
        return atom()

    def mem(n):
        expect("["); a = binary(0); expect("]")
        def rd(e):
            addr = a(e) & C.M64
            try: v = e.rd(addr, n)
            except Exception: raise DebugError(f"cannot read {n} bytes at 0x{addr:X}")
            return s64(v) if n == 8 else v
        return rd

    def atom():
        k, v = take()
        if k == "n": return lambda e, v=v: s64(v)
        if k == "o" and v == "(":
            f = binary(0); expect(")"); return f
        if k == "o" and v == "[":
            pos[0] -= 1; return mem(8)
        if k == "w":
            u = v.upper()
            if v.lower() in SIZES and peek() == ("o", "["): return mem(SIZES[v.lower()])
            if u in ("TOS", "NOS") or re.fullmatch(r"S\d+", u):
                j = {"TOS": 0, "NOS": 1}.get(u) if u in ("TOS", "NOS") else int(u[1:])
                def st(e, j=j):
                    if (C.DSTACK_TOP - e.rbx) // 8 <= j: raise DebugError(f"the stack has no {u} (depth {(C.DSTACK_TOP - e.rbx) // 8})")
                    return s64(e.rd(e.rbx + 8 * j, 8))
                return st
            if u == "DEPTH": return lambda e: (C.DSTACK_TOP - e.rbx) // 8
            if u == "RDEPTH": return lambda e: max(0, (C.RSTACK_TOP - e.rsp) // 8 - 1)
            if u in ("STEP", "STEPS"): return lambda e: e.steps
            if u in REGS:
                if u == "RBX": return lambda e: e.rbx
                if u == "RSP": return lambda e: e.rsp
                if u == "RIP": return lambda e: e.pc
                if u == "IF": return lambda e: int(bool(e.iflag))
                n = int(u[2:]); return lambda e, n=n: s64(e.cr.get(n, 0))
            if v in labels: return lambda e, a=labels[v]: a
            raise DebugError(f"unknown name {v!r}: use a label, TOS, S1, depth, [address], RBX, RSP ...")
        raise DebugError(f"unexpected {v!r} in {text!r}")

    f = binary(0)
    if pos[0] != len(toks): raise DebugError(f"unexpected {toks[pos[0]][1]!r} in {text!r}")
    return f


def _bin(op, a, b):
    def div(x, y, mod):
        if y == 0: raise DebugError("division by zero")
        q = abs(x) // abs(y) * (1 if (x < 0) == (y < 0) else -1)
        return x - q * y if mod else q
    fs = {"+": lambda x, y: s64(x + y), "-": lambda x, y: s64(x - y), "*": lambda x, y: s64(x * y),
          "/": lambda x, y: s64(div(x, y, False)), "%": lambda x, y: s64(div(x, y, True)),
          "&": lambda x, y: s64(x & y), "|": lambda x, y: s64(x | y), "^": lambda x, y: s64(x ^ y),
          "<<": lambda x, y: s64(x << (y & 63)), ">>": lambda x, y: s64(x >> (y & 63)),
          "==": lambda x, y: int(x == y), "!=": lambda x, y: int(x != y), "<": lambda x, y: int(x < y),
          ">": lambda x, y: int(x > y), "<=": lambda x, y: int(x <= y), ">=": lambda x, y: int(x >= y)}
    if op == "&&": return lambda e: int(bool(a(e)) and bool(b(e)))
    if op == "||": return lambda e: int(bool(a(e)) or bool(b(e)))
    f = fs[op]
    return lambda e: f(a(e), b(e))


# ---------------------------------------------------------------- breakpoints

def bp_key(b):
    """a breakpoint's identity, for its hit count"""
    t = b.get("type")
    return f"{t}:{b.get('line') or b.get('name') or b.get('op') or b.get('base') or b.get('codon') or b.get('expr') or ''}"


def describe(b):
    t = b["type"]
    return {"line": lambda: f"breakpoint at line {b['line']}", "label": lambda: f"breakpoint at {b['name']}",
            "op": lambda: f"breakpoint on opcode {b['op']}", "codon": lambda: f"breakpoint on codon {b['codon'].upper()}",
            "base": lambda: f"breakpoint at base {int(b['base']):,}",
            "write": lambda: f"{b['expr']} was written", "change": lambda: f"{b['expr']} changed"}[t]()


class Debugger:
    """the breakpoints, the stepping mode and the watchpoints of one session"""
    def __init__(self, emu, labels, lib=False):
        self.emu, self.lib = emu, lib
        self.labels = labels                       # name -> address
        self.hits = {}                             # bp_key -> times hit
        self.skip = -1                             # the step we resume at: do not pause there again
        self.mode, self.rsp0, self.temp = "run", 0, set()
        self.goto = None                           # pause after exactly this many opcodes, and nowhere else
        self.pending = None                        # a pause owed to the next boundary: (reason, bp key)
        self.reason = None
        self.set_spec({})

    # where each line, label, codon starts
    def _line_starts(self):
        e, out, prev = self.emu, {}, None
        for a in sorted(e.user):
            l = e.lines.get(a, 0)
            if l and l != prev: out.setdefault(l, []).append(a)
            prev = l
        return out

    def set_spec(self, spec):
        """spec: {"bps": [{"type": "line", "line": 7, "cond": "TOS == 0", "after": 3, "off": false}, ...],
                  "irq": bool, "stop": bool}"""
        e = self.emu
        self.at, self.ops, self.writes, self.changes, self.errors = {}, {}, [], [], []
        self.on_irq, self.on_stop = bool(spec.get("irq")), bool(spec.get("stop"))
        starts = None
        for b in spec.get("bps", []):
            if b.get("off"): continue
            try:
                cond = compile_expr(b["cond"], self.labels) if b.get("cond") else None
                ent = (bp_key(b), describe(b), cond, max(1, int(b.get("after") or 1)))
                t = b["type"]
                if t == "line":
                    if starts is None: starts = self._line_starts()
                    addrs = starts.get(int(b["line"]))
                    if not addrs: raise DebugError(f"line {b['line']} has no code")
                    for a in addrs: self.at.setdefault(a, []).append(ent)
                elif t == "label":
                    if b["name"] not in self.labels: raise DebugError(f"no label {b['name']}")
                    self.at.setdefault(self.labels[b["name"]], []).append(ent)
                elif t == "op":
                    if b["op"] not in C.OP_TO_CODON: raise DebugError(f"no opcode {b['op']}")
                    self.ops.setdefault(b["op"], []).append(ent)
                elif t == "codon":
                    op = C.CODON_TO_OP.get(b["codon"].upper())
                    if op is None: raise DebugError(f"{b['codon']} is not a codon")
                    self.ops.setdefault(op, []).append(ent)
                elif t == "base":
                    n = int(b["base"]) - 1                 # 1-based, as biologists count
                    addr = next((a for a, s in (e.bases or {}).items() if s <= n < s + 3), None)
                    if addr is None: raise DebugError(f"base {b['base']} is not in a codon that runs")
                    self.at.setdefault(addr, []).append(ent)
                elif t == "write":
                    lo = compile_expr(b["expr"], self.labels)(e) & C.M64
                    n = int(b.get("n") or 8)
                    self.writes.append((lo, lo + n, ent))
                elif t == "change":
                    f = compile_expr(b["expr"], self.labels)
                    try: last = f(e)
                    except DebugError: last = None
                    self.changes.append([f, last, ent])
                else: raise DebugError(f"unknown breakpoint type {t}")
            except (DebugError, C.CATGError, ValueError, KeyError) as err:
                self.errors.append({"key": bp_key(b), "error": str(err)})

    # ---- called by the emulator ----
    def _fire(self, ents):
        for key, what, cond, after in ents:
            if cond is not None:
                try:
                    if not cond(self.emu): continue
                except DebugError: continue
            self.hits[key] = self.hits.get(key, 0) + 1
            if self.hits[key] >= after: return (what, key)
        return None

    def stop_here(self, cur, name):
        """before the opcode at cur runs: pause here?"""
        e = self.emu
        if self.goto is not None:                  # catching up with the x86 machine: nothing else pauses
            self.pending = None
            if e.steps < self.goto: return False
            self.reason, self.goto = ("in step with the x86 CPU", None), None
            return True
        if self.pending is not None:
            self.reason, self.pending = self.pending, None
            return True
        if e.steps == self.skip: return False
        mine = self.lib or cur in e.user
        r = None
        m = self.mode
        if m != "run" and mine:
            if m == "step" or (m == "over" and e.rsp >= self.rsp0) or (m == "out" and e.rsp > self.rsp0):
                r = ({"step": "one step", "over": "stepped over", "out": "stepped out"}[m], None)
        if r is None and cur in self.temp: r = ("run to cursor", None)
        if r is None and cur in self.at: r = self._fire(self.at[cur])
        if r is None and mine and name in self.ops: r = self._fire(self.ops[name])
        if r is None: return False
        self.reason = r
        return True

    def write_target(self, name, peek):
        """before a STORE, MOVE or FILL: which watched range it will write, with the old bytes"""
        if not self.writes: return None
        if name in STORES: a, n = peek(0), STORES[name]
        elif name == "MOVE": a, n = peek(1), peek(0)
        elif name == "FILL": a, n = peek(2), peek(1)
        else: return None
        if a is None or not n or n > 1 << 24: return None
        for lo, hi, ent in self.writes:
            if a < hi and a + n > lo:
                try: old = bytes(self.emu.mem[lo:hi])
                except Exception: old = b""
                return (lo, hi, ent, old)
        return None

    def after(self, wt):
        """after an opcode: watchpoints"""
        e = self.emu
        if wt is not None:
            lo, hi, (key, what, cond, after), old = wt
            self.hits[key] = self.hits.get(key, 0) + 1
            if self.hits[key] >= after and self.pending is None:
                new = bytes(e.mem[lo:hi])
                self.pending = (f"{what}: {_val(old)} → {_val(new)}", key)
        for ch in self.changes:
            f, last, (key, what, cond, after) = ch
            try: v = f(e)
            except DebugError: v = None
            if v != last:
                ch[1] = v
                self.hits[key] = self.hits.get(key, 0) + 1
                if self.hits[key] >= after and self.pending is None:
                    self.pending = (f"{what}: {_show(last)} → {_show(v)}", key)

    def irq(self, vec, name, kind):
        if self.on_irq and self.pending is None and self.goto is None:
            self.pending = (f"interrupt {vec} ({name}, {kind})", "irq")

    def stopped(self, why):
        if self.on_stop and self.pending is None and self.goto is None:
            self.pending = (f"a stop: {why}", "stop")


def _show(v): return "?" if v is None else str(v)


def _val(b):
    if len(b) in (1, 2, 4, 8): return str(int.from_bytes(b, "little", signed=len(b) == 8))
    return b[:16].hex(" ") + (" …" if len(b) > 16 else "")


def watch_values(emu, exprs, labels, name, last):
    """each watch's value now, its name for an address, and whether it changed since `last`"""
    out = []
    for x in exprs:
        r = {"expr": x}
        try:
            v = compile_expr(x, labels)(emu)
            r.update(v=str(v), hex=f"0x{v & C.M64:X}", name=name(v))
            if 32 <= v < 127: r["ch"] = chr(v)
            if x in last and last[x] != r["v"]: r["changed"] = True
            last[x] = r["v"]
        except (DebugError, C.CATGError) as err:
            r["error"] = str(err)
        out.append(r)
    return out
