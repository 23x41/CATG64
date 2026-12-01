"""GATC -> CATG64 porter  (python3 CATG64.py port GATC/prog.aa -o prog.aa)

A GATC program (GATCnux.py 4.3: 4096 cells, instruction-index jumps,
host bridges in control cells 4096..4153) becomes CATG64 source for a
program that runs under the CATG64 kernel:

  * the GATC front end (gatcfront.py, verbatim from GATCnux.py) reads the
    source, so labels, .var/.buf/.str/.table/.const and the initial-value
    prologue are exactly what the GATC VM would run
  * every GATC label L becomes the CATG64 label G_L; code addresses stay
    symbolic, so jump tables in memory keep working
  * memory cells live at GATC_CELLS (8 bytes each).  A FETCH/STORE of a
    constant cell is inlined; the rest go through GFETCH/GSTORE (lib/gatcrt.aa),
    which hand control cells (>= 4096) and the hex editor's file space
    (>= 65536) to the kernel's bridges (lib/gatc.aa)
  * GATC semantics where CATG64 differs: floor division and Python-style
    modulo (GDIV GMOD), shift counts masked to 31, SHR is arithmetic,
    PUTC/PUTN/GETC/IN go through the kernel's GATC console (redirectable)
  * runs of  LIT c PUTC  become one string
"""
from __future__ import annotations
import os
from collections import defaultdict

import gatcfront as F

SIMPLE = {
    "ADD": "A", "SUB": "S", "MUL": "M", "AND": "P", "OR": "O", "XOR": "X", "INV": "\\",
    "NOT": "N", "NEG": "~", "EQ": "E", "LT": "L", "GT": "G", "NE": "E N", "GE": "L N", "LE": "G N",
    "MAX": "MAX", "MIN": "MIN", "ABS": "ABS", "SIGN": "SIGN", "BOOL": "N N", "ZERO": "K 0", "ONE": "K 1",
    "DUP": "D", "SWAP": "Z", "OVER": "U", "DROP": "!", "NIP": "Z !", "ROT": "@", "NROLL": "@ @",
    "TUCK": "Z U", "UNDER": "U Z", "PICK": "'", "DDUP": "U U", "DDROP": "! !",
    "TSWP": "@ { @ }", "TOR": "{", "RFROM": "}", "RDROP": "} !", "INC": "K 1 A", "DEC": "K 1 S",
    "DEPTH": "DEPTH", "SHL": "K 31 P <", "SHR": "K 31 P SAR",
    "DIV": "GDIV C", "MOD": "GMOD C", "FETCH": "GFETCH C", "STORE": "GSTORE C", "PSTO": "GPSTO C",
    "MADD": "GMADD C", "PUTC": "GPUTC C", "PUTN": "GPUTN C", "CR": "K 10 GPUTC C",
    "GETC": "GGETC C", "IN": "GIN C", "RAND": "RAND",
    "JMP": "B", "JZ": "J", "JNZ": "*", "CALL": "C", "RET": "GRET C", "HALT": "H", "QUIT": "! H", "NOP": "",
}
CELLS = 4096
GATC_CELLS = 0x0E00000


class PortError(Exception): pass


def _cstr(bs):
    out = []
    for b in bs:
        ch = chr(b)
        if ch == '"': out.append('\\"')
        elif ch == "\\": out.append("\\\\")
        elif ch == "\n": out.append("\\n")
        elif ch == "\t": out.append("\\t")
        elif 32 <= b < 127: out.append(ch)
        else: out.append(f"\\x{b:02X}")
    return '"' + "".join(out) + '"'


def port(text, filename):
    """-> CATG64 source text"""
    try:
        program, labels = F.assemble_tokens(F.tokenize_aa(text, filename))
    except F.GATCError as e:
        raise PortError(str(e))
    syms = labels.pop("\0syms", {})
    at = defaultdict(list)
    for name, idx in labels.items(): at[idx].append(name)
    src_lines = text.splitlines()
    n = len(program)

    BRANCH = ("JMP", "JZ", "JNZ", "CALL")

    def code_index(ins):
        """GATC instruction number a LIT pushes when it names a code label, else None"""
        if ins.imm_label is None: return None
        base, off = F._split_ident(ins.imm_label)
        return labels[base] + off if base in labels else None

    def value_of(ins):
        """-> the number a LIT pushes (code labels push their GATC instruction number)"""
        if ins.imm_label is None: return int(ins.imm or 0)
        base, off = F._split_ident(ins.imm_label)
        if base in labels: return labels[base] + off
        if base in syms: return syms[base] + off
        raise PortError(f"line {ins.line}: unknown label :{ins.imm_label}")

    def direct(i):
        """LIT of a code label straight into a branch: a native jump, no table"""
        ins = program[i]
        if ins.name != "LIT" or i + 1 >= n or program[i + 1].name not in BRANCH or (i + 1) in at: return None
        base, off = F._split_ident(ins.imm_label or "")
        if ins.imm_label is None or base not in labels or off: return None
        return "G_" + base

    # computed branches: code addresses used as numbers (jump tables, label
    # arithmetic) go through a table GATC instruction number -> native address.
    # It covers each region that starts at a code address used as a value
    # and runs to the next label.
    starts = set()
    for i, ins in enumerate(program):
        if ins.name != "LIT" or direct(i): continue
        k = code_index(ins)
        if k is not None and 0 <= k < n: starts.add(k)
        elif ins.imm_label is None and i + 1 < n and program[i + 1].name in BRANCH and 0 <= (ins.imm or 0) < n:
            starts.add(int(ins.imm))                 # a plain number used as a jump target
    label_idx = sorted(at)
    regions = []
    for st in sorted(starts):
        nxt = next((x for x in label_idx if x > st), n)
        if regions and st <= regions[-1][1]: regions[-1][1] = max(regions[-1][1], nxt)
        else: regions.append([st, nxt])
    stops = set(at)                                  # merging must not swallow a jump target
    for a, b in regions: stops.update(range(a, b))

    out_lines, cur, cur_line = [], [], None
    def flush():
        if not cur: return
        code = " ".join(c for c in cur if c)
        comment = ""
        if cur_line and 0 < cur_line <= len(src_lines):
            comment = src_lines[cur_line - 1].strip()
            if len(comment) > 70: comment = comment[:67] + "..."
        out_lines.append(f"  {code:<60} # {cur_line}: {comment}" if comment else f"  {code}")
        cur.clear()

    i = 0
    while i < n:
        ins = program[i]
        if i in stops:
            flush()
            for name in at.get(i, []): out_lines.append(f":G_{name}")
            if any(a <= i < b for a, b in regions): out_lines.append(f":GI_{i}")
        if ins.line != cur_line:
            flush(); cur_line = ins.line
        op = ins.name
        if op == "LIT":
            d = direct(i)
            if d:
                br = {"JMP": "B", "JZ": "J", "JNZ": "*", "CALL": "C"}[program[i + 1].name]
                if (i + 1) in stops:                 # inside a jump-table region: keep its label
                    cur.append(f"K {d}"); flush(); out_lines.append(f":GI_{i + 1}"); cur.append(br)
                else: cur.append(f"K {d} {br}")
                i += 2; continue
            v = value_of(ins)
            nxt = program[i + 1] if i + 1 < n and (i + 1) not in stops else None
            # a run of LIT c PUTC -> one string
            if ins.imm_label is None and 0 < v < 256 and nxt is not None and nxt.name == "PUTC":
                run, j = [], i
                while (j + 1 < n and program[j].name == "LIT" and program[j].imm_label is None
                       and 0 < (program[j].imm or 0) < 256 and program[j + 1].name == "PUTC"
                       and (j == i or j not in stops) and (j + 1) not in stops):
                    run.append(program[j].imm); j += 2
                if len(run) >= 2:
                    cur.append(f"&{_cstr(run)} GPUTS C"); i = j; continue
            # constant cell address -> inline access
            if 0 <= v < CELLS and nxt is not None and nxt.name in ("FETCH", "STORE", "PSTO", "MADD"):
                a = GATC_CELLS + 8 * v
                cur.append({"FETCH": f"K 0x{a:X} F", "STORE": f"K 0x{a:X} T",
                            "PSTO": f"K 0x{a:X} D F K 1 A Z T",
                            "MADD": f"K 0x{a:X} D F @ A Z T"}[nxt.name])
                i += 2; continue
            if not -(1 << 63) <= v < (1 << 64): raise PortError(f"line {ins.line}: {v} does not fit in 64 bits")
            cur.append(f"K {v}")
            i += 1; continue
        if op in BRANCH:                             # target computed at run time
            cur.append("GXLATE C " + SIMPLE[op]); i += 1; continue
        if op not in SIMPLE: raise PortError(f"line {ins.line}: no CATG64 translation for {op}")
        cur.append(SIMPLE[op]); i += 1
    flush()
    for name in at.get(n, []): out_lines.append(f":G_{name}")
    # the table for computed branches: start end table, ..., -1
    table = [".align 8", ":G__SEGS"]
    for k, (a, b) in enumerate(regions): table.append(f".quad {a} {b} G__T{k}")
    table.append(".quad -1")
    for k, (a, b) in enumerate(regions):
        table.append(f":G__T{k}")
        idx = list(range(a, b))
        for c in range(0, len(idx), 8): table.append(".quad " + " ".join(f"GI_{x}" for x in idx[c:c + 8]))

    base = os.path.basename(filename)
    head = [
        "# " + "=" * 69,
        f"# {base} -- converted from GATC by `CATG64.py port` (do not edit; re-run port)",
        "#",
        "# Each line is one line of the GATC source, which follows as a comment.",
        "# Cells live at GATC_CELLS; lib/gatcrt.aa supplies GFETCH GSTORE GDIV GMOD ...,",
        "# the kernel (lib/gatc.aa) the console and the --fs/--tty/--net/--file bridges.",
        "# " + "=" * 69,
        "  K 16 GETREG GRSP0 T               # return stack with no GATC calls on it",
        "  __GATC_RESET C                    # fresh cells, console, files",
    ]
    tail = [
        "  H                                 # end of the GATC program",
    ] + table + [
        '.include "gatcrt.aa"',
    ]
    return "\n".join(head + out_lines + tail) + "\n"
