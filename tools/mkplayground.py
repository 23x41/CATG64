#!/usr/bin/env python3
"""Build the browser playground into playground/site/.

    python3 tools/mkplayground.py
    cd playground/site && python3 -m http.server 8000     # then open localhost:8000

The site is static: index.html runs the real CATG64.py (copied here, unchanged)
in Pyodide.  Serve it from any web server; file:// does not work because the
page fetches its files.
"""
import json, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

PG = os.path.join(ROOT, "playground")
OUT = os.path.join(PG, "site")
DNA_TITLES = {"ebola-np": "Ebola NP gene (real DNA)",
              "campylobacter-genome": "Campylobacter genome (1.6 M bases, slow)"}
INLINE_MAX = 100_000     # bigger examples are separate files, fetched only when picked


def main():
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "lib"))
    shutil.copy(os.path.join(PG, "index.html"), OUT)
    shutil.copy(os.path.join(PG, "pg.py"), OUT)
    shutil.copy(os.path.join(PG, "machine.py"), OUT)
    shutil.copy(os.path.join(PG, "debug.py"), OUT)
    shutil.copy(os.path.join(PG, "x86.js"), OUT)
    shutil.copy(os.path.join(PG, "bio.js"), OUT)
    shutil.copy(os.path.join(PG, "crispr.js"), OUT)
    shutil.copy(os.path.join(PG, "art.js"), OUT)
    shutil.copy(os.path.join(PG, "ncbi.js"), OUT)
    shutil.copy(os.path.join(ROOT, "CATG64.py"), OUT)
    libs = sorted(f for f in os.listdir(C.LIB_DIR) if f.endswith((".aa", ".bin", ".js")))   # .js:
                                                           # lib/js.aa has .incbin of the three
    for f in libs: shutil.copy(os.path.join(C.LIB_DIR, f), os.path.join(OUT, "lib", f))

    examples = []
    exdir = os.path.join(PG, "examples")
    for f in sorted(os.listdir(exdir)):
        if not f.endswith(".aa"): continue
        src = open(os.path.join(exdir, f), encoding="utf-8").read()
        title = src.splitlines()[0].lstrip("# ").split(":")[0]
        examples.append({"id": f[2:-3], "title": title, "mode": "aa", "src": src,
                         "input": "genome\nCATG64\n\n" if "input" in f else ""})
    hello = next(e for e in examples if e["id"] == "hello")
    items = C.assemble(hello["src"], "playground.aa").items
    dna = C.items_to_dna(items)
    examples.append({"id": "hello-genome", "title": "Hello, as DNA", "mode": "dna",
                     "src": ">hello.aa compiled to a CATG64 genome (python3 CATG64.py compile)\n" + dna + "\n",
                     "input": ""})
    for f in sorted(os.listdir(exdir)):           # real DNA: runs in gene mode
        if not f.endswith(".fa"): continue
        src = open(os.path.join(exdir, f), encoding="ascii").read()
        eid = f[2:-3]
        title = DNA_TITLES.get(eid) or src.splitlines()[0].lstrip(">")[:40]
        if len(src) <= INLINE_MAX:
            examples.append({"id": eid, "title": title, "mode": "dna", "src": src, "input": ""})
        else:
            os.makedirs(os.path.join(OUT, "examples"), exist_ok=True)
            shutil.copy(os.path.join(exdir, f), os.path.join(OUT, "examples", f))
            examples.append({"id": eid, "title": title, "mode": "dna", "url": f"examples/{f}",
                             "bytes": len(src), "input": ""})

    shutil.copy(os.path.join(ROOT, "images", "tenways", "song.mp3"), os.path.join(OUT, "insulin-song.mp3"))   # the README links to it
    import fetchdna, genenotes                     # real genes (examples/dna, tools/fetchdna.py), under a heading
    for tier, name, title, acc, *_ in fetchdna.GENES:
        path = os.path.join(C.DNA_DIR, tier, name + ".fa")
        if not os.path.exists(path): continue
        src = open(path, encoding="ascii").read()
        e = {"id": f"{tier}/{name}", "title": f"{title}, {fetchdna.bases(src):,} bases", "mode": "dna",
             "input": "", "group": f"Real genes from NCBI: {tier}, {fetchdna.TIERS[tier]}",
             "note": genenotes.NOTES.get(name, ""), "code": genenotes.CODE.get(name, 1), "acc": acc}
        if tier == "small": e["src"] = src            # the small ones come with the page,
        else:                                         # the rest only when picked
            os.makedirs(os.path.join(OUT, "dna", tier), exist_ok=True)
            shutil.copy(path, os.path.join(OUT, "dna", tier, name + ".fa"))
            e.update(url=f"dna/{tier}/{name}.fa", bytes=len(src))
        examples.append(e)

    examples.append({"id": "paste", "title": "Your own DNA: paste a sequence", "mode": "dna", "src": "", "input": ""})

    # the game: world.aa, everything it includes and the kernel it runs on.  Fetched only
    # when somebody asks to play it (half a megabyte of source), and compiled in the page.
    world = ["examples/kernel.aa", "examples/apps/world.aa"]
    world += [f"examples/apps/{f}" for f in sorted(os.listdir(os.path.join(ROOT, "examples", "apps")))
              if f.endswith(".inc")]
    for rel in world:
        dest = os.path.join(OUT, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy(os.path.join(ROOT, rel), dest)
    genomes = [{"id": e["id"], "title": e["title"], "name": e["id"].split("/")[-1], "src": e["src"]}
               for e in examples if e.get("group") and e["id"].startswith("small/") and e.get("src")]

    manifest = {"files": ["CATG64.py", "pg.py", "machine.py", "debug.py"] + [f"lib/{f}" for f in libs],
                "world": world, "genomes": genomes, "examples": examples}
    json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w"), indent=0)
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(OUT) for f in fs)
    print(f"wrote {OUT}: {len(manifest['files'])} files, {len(examples)} examples, {size // 1024} KB")

    import mkmanual                                # the manual, next to the playground: site/manual/
    chs, index, msize, errors = mkmanual.build(os.path.join(OUT, "manual"))
    for e in errors: print("manual:", e)
    if errors: sys.exit(1)
    print(f"wrote {OUT}/manual: {len(chs)} pages, {msize // 1024} KB")


if __name__ == "__main__":
    main()
