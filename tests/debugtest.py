#!/usr/bin/env python3
"""The playground's step debugger (playground/debug.py via pg.debug_start /
debug_cmd): every kind of breakpoint, conditions and hit counts, step,
step over, step out, run to cursor, watches, watchpoints, pauses on
interrupts and on safety-off stops, a pause deep in a long run, the history
kept before a pause, and a debugged run ending just as a plain run does.

    python3 tests/debugtest.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
os.chdir(ROOT)
import pg, CATG64 as C  # noqa: E402

fails = 0
def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""))
    if not ok: fails += 1

def api(fn, *a):
    r = json.loads(pg.api(fn, *a))
    assert r["ok"], r
    return r["v"]
def start(src, spec, mode="aa", how="run", stdin=""): return api("debug_start", src, mode, stdin, spec, False, how)
def cmd(c, spec=None, line=0): return api("debug_cmd", c, spec, line)
def d(r): return r["debug"]
def w(r, k=0): return d(r)["watches"][k].get("v")

FACT = open("playground/examples/5-factorial.aa").read()          # FACT is lines 8-12
COUNTDOWN = open("playground/examples/2-countdown.aa").read()
PRIMES = open("playground/examples/4-primes.aa").read()

# --- a line breakpoint, then continue: the same line, the next call ---
r = start(FACT, {"bps": [{"type": "line", "line": 9}], "watches": ["TOS", "depth"]})
check("line 9: paused before it, inside FACT", d(r)["paused"] and d(r)["line"] == 9 and d(r)["fn"] == "FACT"
      and d(r)["reason"] == "breakpoint at line 9", d(r))
check("watches have values", w(r) == "1" and w(r, 1) == "2", d(r)["watches"])
check("the call stack names the caller's line", d(r)["bt"] and d(r)["bt"][0]["line"] == 4, d(r)["bt"])
g0 = d(r)["g"]
r = cmd("continue")
check("continue: the next time through line 9, TOS is 2 and marked changed",
      d(r)["line"] == 9 and w(r) == "2" and d(r)["watches"][0].get("changed") and d(r)["g"] > g0, d(r))
check("hit count 2", d(r)["hits"].get("line:9") == 2, d(r)["hits"])

# --- step: one opcode of the program's own code ---
g1 = d(r)["g"]
r = cmd("step")
check("step: one opcode on", d(r)["reason"] == "one step" and d(r)["g"] == g1 + 1, d(r))

# --- step over a CALL: lands after it, in the same routine ---
r = start(FACT, {"bps": [{"type": "line", "line": 10}]})
while d(r)["op"] != "CALL": r = cmd("step")
depth_rs, g2 = d(r)["rd"], d(r)["g"]
r = cmd("over")
check("step over a CALL: back on line 10, same return depth, many opcodes later",
      d(r)["line"] == 10 and d(r)["rd"] == depth_rs and d(r)["g"] > g2 + 5 and d(r)["reason"] == "stepped over", d(r))
# --- step out: back in the caller ---
r = start(FACT, {"bps": [{"type": "label", "name": "BASE"}]})
check("label breakpoint: BASE", d(r)["fn"] == "BASE" and d(r)["line"] == 12, d(r))
rd = d(r)["rd"]
r = cmd("out")
check("step out of BASE (jumped to inside FACT): back in FACT's caller, line 4", d(r)["reason"] == "stepped out" and d(r)["rd"] == rd - 1 and d(r)["line"] == 4, d(r))

# --- run to cursor ---
r = start(FACT, {}, how="step")
check("Step to start: paused before the program's first opcode", d(r)["paused"] and d(r)["line"] == 2 and d(r)["reason"] == "one step", d(r))
r = cmd("cursor", None, 12)
check("run to cursor (line 12)", d(r)["line"] == 12 and d(r)["reason"] == "run to cursor", d(r))
try: cmd("cursor", None, 7); check("run to a line without code is refused", False)
except AssertionError as e: check("run to a line without code is refused", "has no code" in str(e), e)

# --- conditions and hit counts ---
r = start(FACT, {"bps": [{"type": "label", "name": "FACT", "cond": "TOS == 5"}], "watches": ["TOS"]})
check("condition TOS == 5", w(r) == "5", d(r))
r = start(FACT, {"bps": [{"type": "line", "line": 12, "after": 3}], "watches": ["step"]})
check("from hit 3: paused at the third time line 12 runs", d(r)["hits"]["line:12"] == 3 and d(r)["line"] == 12, d(r))
r = start(COUNTDOWN, {"bps": [{"type": "line", "line": 5, "cond": "[COUNT] == 2"}], "watches": ["[COUNT]", "qword [COUNT] * 10", "byte [COUNT]"]})
check("memory in conditions and watches", w(r) == "2" and w(r, 1) == "20" and w(r, 2) == "2", d(r)["watches"])

# --- opcode and codon breakpoints ---
r = start(COUNTDOWN, {"bps": [{"type": "op", "op": "MUL"}]})
check("opcode MUL: paused before it, in SQUARE", d(r)["op"] == "MUL" and d(r)["fn"] == "SQUARE", d(r))
r = start(COUNTDOWN, {"bps": [{"type": "codon", "codon": C.OP_TO_CODON["MUL"]}]})
check("its codon does the same", d(r)["op"] == "MUL" and d(r)["reason"].startswith("breakpoint on codon"), d(r))

# --- watchpoints: a write, a change ---
r = start(COUNTDOWN, {"bps": [{"type": "write", "expr": "COUNT", "n": 8}]})
check("write to COUNT: paused after the STORE, old → new", "COUNT was written: 0 → 5" in d(r)["reason"], d(r)["reason"])
r = cmd("continue")
check("... the next write: 5 → 4", "5 → 4" in d(r)["reason"], d(r)["reason"])
r = start(PRIMES, {"bps": [{"type": "change", "expr": "[COUNT]", "after": 40}], "watches": ["[COUNT]"]})
check("[COUNT] changes, from the 40th change: 40 primes counted", w(r) == "40" and "39 → 40" in d(r)["reason"], d(r))

# --- deep in a long run: the history is the newest steps ---
check(f"a pause {d(r)['g']:,} opcodes in, past the {pg.TRACE_ROWS:,} steps Run records", d(r)["g"] > pg.TRACE_ROWS, d(r)["g"])
check(f"the steps kept before it: the newest {pg.DEBUG_HISTORY:,} or so, ending just before the pause",
      pg.DEBUG_HISTORY - 1 <= len(r["trace"]) <= pg.DEBUG_HISTORY and r["trace"][-1]["g"] < d(r)["g"]
      and all(a["g"] < b["g"] for a, b in zip(r["trace"], r["trace"][1:])), (len(r["trace"]), r["trace"][-1]["g"], d(r)["g"]))

# --- the end of a debugged run is the end of a plain run ---
for name, src in [("factorial", FACT), ("primes", PRIMES)]:
    plain = api("run_program", src, "aa", "", 3_000_000, False)
    r = start(src, {"bps": [{"type": "label", "name": "OUTER" if name == "primes" else "FACT"}]})
    n = 0
    while d(r)["paused"] and n < 500: r = cmd("continue"); n += 1
    check(f"{name}: after {n} pauses the same output, steps and end as Run",
          r["out"] == plain["out"] and r["steps"] == plain["steps"] and r["why"] == plain["why"] and not d(r)["paused"],
          (r["why"], plain["why"], r["steps"], plain["steps"]))
try: cmd("continue"); check("after the end, commands are refused", False)
except AssertionError as e: check("after the end, commands are refused", "ended" in str(e))

# --- interrupts and hardware: pause on every interrupt ---
HW = open("tests/hwtest.aa").read()
r = start(HW, {"irq": True})
check("pause on interrupts: in the handler of INT 0x80", d(r)["paused"] and "interrupt 128" in d(r)["reason"], d(r)["reason"])
seen = {d(r)["reason"].split()[1]}
for _ in range(40):
    r = cmd("continue")
    if not d(r)["paused"]: break
    seen.add(d(r)["reason"].split()[1])
check("... and the timer (32) and a page fault (14)", {"32", "14"} <= seen, seen)

# --- DNA: base breakpoints, and safety off's stops ---
gene = open("examples/dna/small/chicken-lysozyme.fa").read()
plain = api("run_program", gene, "dna", "", 3_000_000, False)
b = plain["trace"][30]["base"]
r = start(gene, {"bps": [{"type": "base", "base": b + 1}], "watches": ["depth"]}, mode="dna")   # inside the codon
check(f"base {b + 1}: paused at the codon holding it", d(r)["paused"] and d(r)["base"] == b and d(r)["codon"] == plain["trace"][30]["codon"], d(r))
r = start(gene, {"bps": [{"type": "base", "base": 1}]}, mode="dna")
check("a base outside the reading: the error is reported, the run goes on", d(r)["errors"] and not d(r)["paused"], d(r))
r = start(gene, {"stop": True}, mode="dna-raw")
check("safety off, pause at every stop", d(r)["paused"] and d(r)["reason"].startswith("a stop:"), d(r)["reason"])
r2 = cmd("continue")
check("... and the next one", d(r2)["paused"] and d(r2)["g"] > d(r)["g"], d(r2)["reason"])

# --- expressions: errors are kept per breakpoint, watches report theirs ---
r = start(FACT, {"bps": [{"type": "label", "name": "FACT", "cond": "TOS =="}, {"type": "label", "name": "NOPE"}, {"type": "line", "line": 9}],
                 "watches": ["S9", "1/0", "'A' + 1", "-7 / 2", "-7 % 2", "1 << 63 >> 63", "!0 && 3 > 2 || 0", "FACT"]})
errs = {e["key"]: e["error"] for e in d(r)["errors"]}
check("a bad condition and an unknown label are reported", "label:FACT" in errs and "label:NOPE" in errs and d(r)["line"] == 9, errs)
vals = [x.get("v") or x.get("error") for x in d(r)["watches"]]
check("watch arithmetic: errors, chars, truncating division, shifts, logic, labels",
      "no S9" in vals[0] and "division by zero" in vals[1] and vals[2:7] == ["66", "-3", "-1", "-1", "1"] and int(vals[7]) > C.PROGRAM_BASE, vals)
v = api("debug_watch", {"bps": [], "watches": ["depth * 100"]})
check("watches added while paused get values at once", v["watches"][0]["v"] == "200", v)

print("failures:", fails)
sys.exit(1 if fails else 0)
