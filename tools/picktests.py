#!/usr/bin/env python3
"""Which tests does a change need?  For a pull request, only those of the files it touches.

    python3 tools/picktests.py                 the tests for this branch against origin/main
    python3 tools/picktests.py FILE...         the tests for these files
    python3 tools/picktests.py --all           every one of them (what a push to main runs)
    python3 tools/picktests.py --github ...    the same, as outputs for .github/workflows/tests.yml
    python3 tools/picktests.py --check         does every test in the workflow have its `if:`?

A test is picked when its own file changed, or its program, or a file that program
includes; the kernel's libraries are in LIB.  A library this file has never heard of
picks everything.  The core job (the toolchain, the file system, the editor) always runs.
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOW = os.path.join(ROOT, ".github", "workflows", "tests.yml")
APPS = os.path.join(ROOT, "examples", "apps")
ALWAYS = "core"

# a test's programs, where they are not simply the test's name (battletest: battle.aa)
OWN = {"apptest": "calc date guess hello primes orf gc translate kmers codonuse", "ncbiapptest": "ncbi", "songtest": "dnasong", "scoretest": "scores",
       "rpgtest": "world", "worldpgtest": "world", "worldtest": "world", "g3dtest": "strand", "soundtest": "tune", "musictest": "music scope",
       "gametest": "games/snake games/codon games/hangman games/maze games/mutate games/protein games/reversi games/mandel games/nim games/dice games/bulls games/tictactoe",
       "helixtest": "games/helix"}
# the kernel: what each library is tested by, beyond the core job
WINDOWS = "guitest multiwintest memtest"
LIB = {"asm": "ncbiapptest memtest", "asmtab": "", "badge": "badgetest", "brform": "browsetest jsdomtest", "brimg": "browsetest imgnettest", "browse": "domtest browsetest jsdomtest imgnettest", "conf": "settingstest savertest", "brbox": "boxtest browsetest jsdomtest", "css": "csstest boxtest browsetest jsdomtest",
       "webcache": "webcachetest manytest", "netmany": "manytest", "webserve": "servetest", "duo": "duotest", "brahead": "browsetest jsdomtest", "cookie": "cookietest imgnettest", "crypto": "cryptotest gcmecdsatest", "disk": "apptest runnexttest ahcitest", "dom": "domtest jsdomtest browsetest", "edit": "", "float": "jstest", "fs": "filestest",
       "gatc": "apptest", "gatcfs": "apptest", "gatchex": "apptest", "gatcnet": "apptest", "gatcrt": "apptest", "gfx": "gfxtest", "gui": WINDOWS + " savertest", "saver": "savertest", "shot": "savertest",
       "http": "webgettest webcachetest manytest imgnettest browsetest cookietest", "img": "imgtest jpegtest webptest viewtest", "svg": "webptest browsetest", "webp": "webptest browsetest", "brpic": "browsetest imgnettest", "brmore": "browsetest", "js": "jstest jsdomtest", "jsco": "jstest jsdomtest", "jsjit": "jstest jsdomtest browsetest", "jsdom": "jsdomtest", "jslib": "jstest", "jsnet": "jsdomtest",
       "jsparse": "jstest", "jsrx": "jstest", "jsprelude": "jstest", "jsregex": "jstest", "jsweb": "jsdomtest", "jsmod": "jstest jsdomtest", "mon": "", "music": "musictest desksoundtest",
       "net": "webgettest webcachetest manytest imgnettest servetest duotest", "roots": "x509test tlstest", "sound": "soundtest desksoundtest hdatest", "std": "apptest", "svm": "", "task": "tasktest multiwintest savertest memtest",
       "term": "apptest guitest savertest usbtest", "tips": "tiptest", "tls": "tlstest", "x509": "x509test"}
LIB.update({n: "" for n in ("hv", "hvbios", "hvnet", "hvpc", "hvscreen")})
LIB.update({"hvmem": "memtest", "pci": "hdatest ahcitest usbtest", "hda": "hdatest", "ahci": "ahcitest", "usb": "usbtest", "smp": "smptest"})     # (hvtest is in the core job)
FILES = {"tests/qemu.py": "hdatest ahcitest usbtest memtest smptest", "tests/smpwork.aa": "smptest", "tests/g3dwork.aa": "smptest", "examples/apps/g3d.inc": "smptest", "tests/usbwork.aa": "usbtest", "tests/diskwork.aa": "ahcitest", "examples/kernel.aa": "apptest runnexttest", "CATG64.py": "apptest dnatest", "tests/rig.py": "ncbiapptest lenstest", "tests/wire.py": "servetest duotest"}
EVERY = ("runtime", "tests/emu.py")                            # the machine itself


def jobs():
    """{job: [the tests of its steps]}"""
    out, job = {}, None
    for line in open(FLOW):
        m = re.match(r"  ([a-z0-9_-]+):$", line)
        if m: job = m[1]
        m = re.search(r"run: (?:python3|node) tests/(\w+)\.(?:py|js)", line)
        if m and job: out.setdefault(job, []).append(m[1])
    return out


def with_includes(path, seen):
    if path in seen or not os.path.exists(path): return seen
    seen.add(path)
    for n in re.findall(r'^\s*\.include\s+"([^"]+)"', open(path, encoding="utf-8").read(), re.M): with_includes(os.path.join(os.path.dirname(path), n), seen)
    return seen


def programs(test):
    """the files under examples/apps that this test is about"""
    seen = set(); name = test[:-4] if test.endswith("test") else test
    for n in OWN.get(test, name).split(): with_includes(os.path.join(APPS, n + ".aa"), seen)
    return {os.path.relpath(p, ROOT) for p in seen}


def pick(changed):
    every = {t for j, ts in jobs().items() if j != ALWAYS for t in ts}
    got, uses = set(), {t: programs(t) for t in every}
    for f in changed:
        base = os.path.splitext(os.path.basename(f))[0]
        if f.startswith(EVERY): return every
        if f.startswith("lib/"):
            if base not in LIB: return every
            got |= set(LIB[base].split())
        got |= set(FILES.get(f, "").split())
        got |= {t for t in every if f in uses[t] or f in (f"tests/{t}.py", f"tests/{t}.js")}
        if f.startswith("tests/tasks/"): got |= {"tasktest", "runnexttest"}
        if f.startswith("tests/browse/"): got |= {"browsetest", "jsdomtest"}
    return got & every


def check():
    """the workflow as this file wants it"""
    bad, job, text = [], None, open(FLOW).read().split("\n")
    for i, line in enumerate(text):
        m = re.match(r"  ([a-z0-9_-]+):$", line)
        if m: job = m[1]
        m = re.search(r"run: (?:python3|node) tests/(\w+)\.", line)
        if m and job != ALWAYS and f"if: contains(needs.pick.outputs.tests, ' {m[1]} ')" not in text[i - 1]: bad.append(m[1])
    names = {t for ts in jobs().values() for t in ts}
    return bad + [f"{t}: no such test" for s in [*LIB.values(), *FILES.values(), " ".join(OWN)] for t in s.split() if t not in names]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; flags = set(sys.argv[1:]) - set(args)
    if "--check" in flags:
        bad = check(); print("the workflow and tools/picktests.py agree" if not bad else "not right: " + ", ".join(bad)); sys.exit(bool(bad))
    if "--all" in flags: got = {t for ts in jobs().values() for t in ts}
    else:
        if not args: args = subprocess.run(["git", "diff", "--name-only", "origin/main...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        got = pick([a for a in args if a])
    run = [j for j, ts in jobs().items() if j != ALWAYS and got & set(ts)]
    if "--github" in flags: print(f"tests= {' '.join(sorted(got))} \njobs= {' '.join(run)} ")
    else: print("\n".join(sorted(got)) or "nothing beyond the core job")


if __name__ == "__main__": main()
