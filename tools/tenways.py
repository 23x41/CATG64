#!/usr/bin/env python3
"""The pictures of the README's "One gene, ten ways": human insulin in ten programs.

    python3 tools/tenways.py              all of them, into images/tenways/ (about a quarter of an hour)
    python3 tools/tenways.py plant song   only these

One booted machine, forked for each program, so these are the OS's own pixels.
Needs Pillow; the song needs ffmpeg too.
"""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import rig  # noqa: E402
OUT = os.environ.get("TENWAYS_OUT") or os.path.join(ROOT, "images", "tenways")
GENE, MATE = "human-insulin", "cat-agouti"
APP = lambda n: os.path.join(rig.APPS, n + ".aa")
SIZE, SIZES = (640, 480), {"program": (800, 600), "protein": (1024, 768), "animal": (1024, 768)}      # (these have long lines)


def drawn(p, n): p.wait(lambda: p.var("FRAMES") >= n, 6_000_000_000, 20_000)


def molecule(p): drawn(p, 3)
def protein(p):
    """in the middle of its 60th codon"""
    drawn(p, 1); p.set("AUTO", 0); p.frames(1)
    for n, v in dict(STEP=60, PART=20000, SUNG=0, PHASE=1, REL=0, STALE=1).items(): p.set(n, v)
    p.frames(2)
def fold(p): drawn(p, 1); p.set("GROWN", 65536); p.frames(2)
def picture(p): p.wait(lambda: p.var("SHOWN"), 6_000_000_000, 20_000); p.key("4", 0); p.em.go(60_000_000)
def program(p):
    """the shell, with the file and what running it says"""
    p.ended()
def song(p):
    """the picture when it is half over, and all of the sound, as the OS's own driver mixes it"""
    a = p.em.ac97; p.em.go(1000 * p.em.timer); p.shot(); p.ended(); a.advance()
    pcm = bytes(a.pcm); first = next(i for i in range(0, len(pcm), 4) if any(pcm[i:i + 4])); a.pcm[:first] = b""
    with tempfile.TemporaryDirectory() as d:
        a.wav(os.path.join(d, "song.wav"))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(d, "song.wav"), "-ac", "1", "-b:a", "96k", os.path.join(OUT, "song.mp3")], check=True)
    return f"{len(a.pcm) / 4 / a.RATE:.1f} s of sound, {a.gaps} gaps"
def poem(p): p.em.go(60_000_000)
def plant(p):
    """grown up"""
    drawn(p, 1); p.key("++"); p.set("PLANTS", 1000 << 16, 5); p.frames(2)
def animal(p): drawn(p, 1); p.key("-"); drawn(p, 4)
def track(p):
    """past the title (which takes a key after 60 ticks), at the 47th pair"""
    drawn(p, 1); p.set("MODET", -1000); p.key(" ", 0); p.wait(lambda: p.var("MODE") == 0)
    p.set("POS", 47 << 16); p.set("ANG", 47 * 24 % 1024 << 8); p.frames(2)


WAYS = {"program": (None, ""), "molecule": ("strand", ""), "protein": ("ribosome", ""), "fold": ("fold", " 60 200"), "picture": ("lens", ""), "song": ("dnasong", ""),
        "poem": ("oracle", ""), "plant": ("garden", ""), "animal": ("creatures", f" {MATE}.fa"), "track": ("racer", "")}


def one(name):
    from PIL import Image
    app, more = WAYS[name]; em = rig.READY; made = []
    rig.Run(em, APP("strand"), "clear").ended()                # the shell's own pictures begin at the top
    if name == "song": em.seg, em.room, em.timer, em.ac97.tick = None, 500_000, 500_000, 500_000      # time to mix every sample
    if app: p = rig.Run(em, APP(app), f"{app} {GENE}.fa{more}")
    else: p = rig.Run(em, APP("strand"), f"cat {GENE}.fa"); p.ended(); p = rig.Run(em, APP("strand"), f"{GENE}.fa")

    def shot():
        b = os.path.join(OUT, name + ".png"); p.png(b); made.append(b)
        Image.open(b).save(b[:-4] + ".webp", quality=88, method=6); os.remove(b)
    p.shot = shot
    try: note = globals()[name](p) or "ok"
    except SystemExit as e: note = f"stopped: {e}"
    if not made: shot()
    return name, note


def main():
    import multiprocessing
    names = sys.argv[1:] or list(WAYS); os.makedirs(OUT, exist_ok=True)
    dna = {f"{n}.fa": open(os.path.join(ROOT, "examples/dna/small", n + ".fa"), "rb").read() for n in (GENE, MATE)}
    for size in sorted({SIZES.get(n, SIZE) for n in names}):                # a boot for each size of screen
        now = [n for n in names if SIZES.get(n, SIZE) == size]
        rig.READY = rig.ready(sorted({APP(WAYS[n][0] or "strand") for n in now}), dna, video=size, card="song" in now); print("booted", *size, flush=True)
        with multiprocessing.get_context("fork").Pool(min(max(2, os.cpu_count() // 4), len(now)), maxtasksperchild=1) as pool:
            for r in pool.imap_unordered(one, now): print(*r, flush=True)


if __name__ == "__main__": main()
