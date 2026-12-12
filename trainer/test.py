"""python3 trainer/test.py: the phone's emulator (web/emu.js) against CATG64.py's."""
import json, os, random, subprocess, sys
import data
from content import puzzles
HERE = os.path.dirname(os.path.abspath(__file__))
NODE = """
const fs = require('fs'), w = {}; new Function('window', fs.readFileSync(process.argv[1] + '/web/data.js', 'utf8'))(w);
const E = require(process.argv[1] + '/web/emu.js'); E.init(w.DATA);
const progs = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(progs.map(p => { try { const m = new E.Machine(p).run(200000); return { out: m.out, ds: m.ds.map(v => E.s64(v).toString()), done: m.done, failed: !!m.failed, labels: Object.keys(m.p.labels).filter(l => !l.startsWith('__')).map(l => [l, m.p.at[m.p.labels[l]].toString()]) }; } catch (e) { return { err: e.message }; } })));
"""
def rand_program(r):
    """straight-line code with a known depth, so it never underflows"""
    d, out = 0, []
    for _ in range(r.randint(8, 40)):
        n = r.choice(["LIT"] * 4 + [k for k in data.G.GENE_EFFECT if k not in ("LIT", "START", "PICK") and not k.startswith(("FETCH", "STORE"))])
        need, delta = data.G.GENE_EFFECT[n]
        if d < need or d + delta > 12: n, (need, delta) = "LIT", (0, 1)
        out.append(str(r.choice([0, 1, -1, 2, 7, 63, 64, 1 << 63, -(1 << 63), r.getrandbits(64), -r.getrandbits(20), r.randint(-50, 50)])) if n == "LIT" else data.SYM[n])
        d += delta
    return " ".join(out) + " H"

def main():
    r = random.Random(1)
    need_machine = []
    progs = [c + "\nH" for c, _ in puzzles.STACK] + [c for c, _ in puzzles.PRINTS] + [b[2] for b in puzzles.BUGS] + [rand_program(r) for _ in range(1500)]
    ops = [(n, o["code"]) for n, o in data.OPS.items()]
    everything = progs + [c for _, c in ops]
    js = subprocess.run(["node", "-e", NODE, HERE], input=json.dumps(everything), capture_output=True, text=True)
    if js.returncode: sys.exit(js.stderr)
    bad = ran = 0
    for i, (src, j) in enumerate(zip(everything, json.loads(js.stdout))):
        is_op = i >= len(progs)
        if is_op and ("err" in j or j["failed"]):
            why = j.get("err") or j["done"]
            if "needs the real machine" in why or "on the phone" in why or "unknown name __" in why: need_machine.append(ops[i - len(progs)][0]); continue
        p = data.Run(src)
        want = (p.out, [str(v) for v in p.stack()])
        got = (j.get("out"), j.get("ds"))
        labels = {k: v for k, v in data.G.assemble(src, "<t>").labels.items()}
        at = p.e.addrs
        lab = all(int(v) == at[labels[k]] for k, v in j.get("labels", []))
        ran += 1
        if want != got or not lab: bad += 1; print("DIFFERENT", repr(src[:200]), "\n  CATG64.py", want, p.reason, "\n  emu.js   ", got, j.get("done"), j.get("err"), "labels ok" if lab else "LABELS")
    print(f"{ran} programs ran the same on both" if not bad else f"{bad} of {ran} differ")
    print("need the real machine:", " ".join(need_machine))
    return bool(bad)
if __name__ == "__main__": sys.exit(main())
