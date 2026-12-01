#!/usr/bin/env python3
"""Differential test of the GATC porter: GATC VM vs converted program.

    python3 tests/gatcdiff.py GATC_VM.py PROG.aa [input-file|-] [--steps N] [--show]

Runs PROG.aa in the GATC VM (e.g. ~/HOLYgatc64/GATC/GATCnux.py) and its
CATG64 conversion in the CATG64 emulator with the same standard input,
and compares the output bytes.  The CATG64 side runs with READLINE echo
off (the GATC VM never echoes: a terminal does that).
"""
import io, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C      # noqa: E402
import gatcport         # noqa: E402

def run_gatc(vm, prog, data, steps, extra=(), cwd=None):
    env = dict(os.environ, TZ="UTC")
    r = subprocess.run([sys.executable, vm, "run", prog, "--no-banner", "--max-steps", str(steps), *extra],
                       input=data, capture_output=True, timeout=600,
                       cwd=cwd or os.path.dirname(os.path.abspath(prog)), env=env)
    return r.stdout, r.stderr.decode("utf-8", "replace")

def host_tree(root):
    """(path, kind, contents) for everything under root, like FS2.tree"""
    out = []
    for dp, dns, fns in os.walk(root):
        for d in dns:
            full = os.path.join(dp, d)
            if os.path.islink(full): out.append((os.path.relpath(full, root), "link", os.readlink(full).encode()))
            else: out.append((os.path.relpath(full, root) + "/", "dir", b""))
        for f in fns:
            full = os.path.join(dp, f)
            if os.path.islink(full): out.append((os.path.relpath(full, root), "link", os.readlink(full).encode()))
            else: out.append((os.path.relpath(full, root), "file", open(full, "rb").read()))
    return sorted(out)

def image_tree(img):
    fs = C.FS2(img)
    out = []
    for path, t, kind, size in fs.tree():
        if t == C.FS_DIR: out.append((path, "dir", b""))
        else: out.append((path, "link" if t == C.FS_LINK else "file", fs.read("/" + path)))
    return sorted(out)

def run_catg(prog, data, steps, timer=0, disk=None, args=""):
    src = gatcport.port(open(prog, encoding="utf-8", errors="replace").read(), prog)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "ported.aa")
        setargs = f'&"{args}" __ARGS T\n' if args else ""
        open(path, "w").write("K 1 __NOECHO T K 1 __GXF_NOTTY T\n" + setargs + src)
        p = C.assemble(open(path).read(), path)
    out = io.BytesIO()
    emu = C.Emulator(p.items, out=out, inp=io.BytesIO(data), timer=timer, disk=disk)
    why = emu.run(steps)
    run_catg.disk = bytes(emu.ata.d) if emu.ata else None
    return out.getvalue(), why

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    steps = 200_000_000
    if "--steps" in sys.argv: steps = int(sys.argv[sys.argv.index("--steps") + 1]); args.remove(str(steps))
    vm, prog = os.path.abspath(args[0]), os.path.abspath(args[1])
    data = b""
    if len(args) > 2: data = sys.stdin.buffer.read() if args[2] == "-" else open(args[2], "rb").read()
    fsdir = sys.argv[sys.argv.index("--fs") + 1] if "--fs" in sys.argv else None
    if fsdir:
        args.remove(fsdir)
        import shutil
        with tempfile.TemporaryDirectory() as d:
            box = os.path.join(d, "box"); shutil.copytree(fsdir, box, symlinks=True)
            img, _ = C.make_disk([os.path.join(fsdir, n) for n in sorted(os.listdir(fsdir))])
            hexf = sys.argv[sys.argv.index("--hexfile") + 1] if "--hexfile" in sys.argv else ""
            if hexf: args.remove(hexf)
            extra = ("--file", hexf) if hexf else ("--fs", "--fs-root", box)
            a, err = run_gatc(vm, prog, data, steps, extra, cwd=box)
            want = host_tree(box)
        b, why = run_catg(prog, data, steps, disk=img, args=hexf)
        got = image_tree(run_catg.disk)
        if want != got:
            print("FILES DIFFER:")
            ws, gs = dict((x[0], x) for x in want), dict((x[0], x) for x in got)
            for k in sorted(set(ws) | set(gs)):
                if ws.get(k) != gs.get(k): print("  GATC:", ws.get(k, "-")[:3] if k in ws else "-", "\n  CATG:", gs.get(k, "-")[:3] if k in gs else "-")
        else: print(f"files: {len(want)} entries identical")
    else:
        a, err = run_gatc(vm, prog, data, steps)
        b, why = run_catg(prog, data, steps)
    same = a == b
    note = ""
    if not same and why == "input exhausted" and a.startswith(b):
        same, note = True, " up to the end of the input (the GATC VM then keeps reading EOF)"
    print(f"{os.path.basename(prog)}: GATC {len(a)} bytes, CATG64 {len(b)} bytes ({why}) -> "
          f"{'SAME' + note if same else 'DIFFERENT'}")
    if not same:
        k = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
        print(f"  first difference at byte {k}")
        print("  GATC:  ", a[max(0, k - 80):k + 120])
        print("  CATG64:", b[max(0, k - 80):k + 120])
        if err.strip(): print("  GATC stderr:", err.strip()[:300])
    if "--show" in sys.argv: sys.stdout.write(b.decode("utf-8", "replace"))
    return 0 if same else 1

if __name__ == "__main__":
    sys.exit(main())
