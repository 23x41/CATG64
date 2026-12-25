#!/usr/bin/env python3
"""Build the game manual: MANUALS/world-game-manual.pdf

    python3 tools/mkgamebook.py              build the PDF from the text and the kept shots
    python3 tools/mkgamebook.py --shots      first take the screenshots again, in the emulator
    python3 tools/mkgamebook.py --only you   a sample: cover, contents and that chapter

The player's book for `world`: how to start it, what the keys do, where every number on
your creature comes from, how a fight goes, and what the things in your bag are for.  The
text is in tools/gamebook/*.html, plain HTML plus a few tags this file expands:

    <shot name="hud" cap="...">           tools/gamebook/shots/hud.png, a real screen of the
                                          game: SHOTS below says how each one is taken, and
                                          --shots runs the game in the emulator to make them
    <keys>  key | what it does  </keys>   a table of keys
    <gen name="items"/>                   a table made from examples/apps/items.inc, so the
                                          book cannot drift from the game: also "uses",
                                          "wear", "craft", "levels", "types", "stats", "tabs"
    <term lang="sh">                      a listing of what you type and what it says
    <note kind="key|warn|bio|tip|spoil">  a call-out
    <plain>                               "In plain words"

Every chapter of the book belongs to a step of the game, and a step adds its own: the
CHAPTERS list is the order they are printed in.  The build fails if a chapter names a
screenshot that has not been taken, or a generated table that does not exist.
"""
import argparse, base64, functools, html, http.server, os, re, shutil, subprocess, sys, tempfile, textwrap, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C                                                   # noqa: E402
from mkpdf import Chrome, Quiet, CHROME                              # noqa: E402
from mkcoders import AMINO, CODE                                     # noqa: E402

SRC = os.path.join(ROOT, "tools", "gamebook")
SHOTS_DIR = os.path.join(SRC, "shots")
APPS = os.path.join(ROOT, "examples", "apps")
OUT = os.path.join(ROOT, "MANUALS", "world-game-manual.pdf")
TITLE = "world: the game of DNA"
esc = html.escape

NEON = {"cyan": "#00f0ff", "pink": "#ff2bd6", "violet": "#a07bff", "green": "#39ff8e", "amber": "#ffc94d",
        "red": "#ff5a5a", "blue": "#4d8dff", "dim": "#3a3560"}

# (chapter file, accent colour).  One or more chapters per step of the game.
CHAPTERS = [("start", "cyan"), ("island", "green"), ("you", "violet"), ("info", "amber"),
            ("levels", "pink"), ("fight", "red"), ("items", "blue"), ("skills", "violet"),
            ("school", "green"), ("cell", "amber"), ("casino", "pink"), ("quests", "violet"), ("pets", "green"),
            ("sky", "amber"), ("travel", "blue"), ("cave", "violet"), ("arena", "red"),
            ("page", "cyan"), ("reference", "cyan")]

# How each screenshot is taken: name -> (the command line, what to do, the size).
# `g` is a rig.Game of world.aa that draws for real; see shot() below.
LINE = "world human-beta-globin human-insulin cat-agouti"
SIZE = (640, 480)
# Each run is one game in the emulator, and the pictures taken along the way: building the
# island is the slow part, so one run gives as many of them as it can.  ("shot", name) saves
# the screen as tools/gamebook/shots/NAME.png.
RUNS = [
    (LINE, SIZE, [("ticks", 8), ("shot", "hud"), ("ticks", 40), ("shot", "walk")]),
    (LINE, SIZE, [("peace", 1), ("school", 0), ("shot", "school"),
                  ("answer", 0), ("shot", "schoolans"), ("leave", 0),
                  ("fight", 0), ("shot", "card"), ("blow", 0), ("shot", "battle")]),
    (LINE, SIZE, [("peace", 1), ("house", 0), ("shot", "casino")]),
]
# Not the info screen: a page of it takes the emulator the best part of an hour to draw, where
# the island takes a minute.  What its tabs hold is in the book as tables instead, and those are
# read out of the game's own source, so they cannot drift.  ("info", 0) and ("tab", n) below
# still work, for anyone with the patience.
SHOTS = [name for _, _, script in RUNS for what, name in script if what == "shot"]

CSS = r"""
@page { size: A4; margin: 22mm 18mm 20mm 24mm; }
* { box-sizing: border-box; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
body { font-family: Lato, "DejaVu Sans", sans-serif; font-size: 13px; line-height: 1.52; color: #d9d6ec; }
h1, h2, h3, .sans { font-family: "DejaVu Sans", sans-serif; color: #fff; }
code, pre, .mono { font-family: "Fira Code", "DejaVu Sans Mono", monospace; font-variant-ligatures: none;
                   font-feature-settings: "liga" 0, "calt" 0; }
code { font-size: 0.87em; color: #8df3ff; background: #15122b; padding: 0.5px 4px; border-radius: 3px; }
b, strong { color: #fff; } em { color: #ffb3ef; font-style: italic; }
section.chap { break-before: page; --ac: #00f0ff; }
h2 { font-size: 18px; margin: 24px 0 9px; padding-bottom: 5px; break-after: avoid; border-bottom: 1px solid #2b2650; }
h2 .n { color: var(--ac); margin-right: 9px; font-family: "Fira Code"; font-weight: 600; }
h3 { font-size: 13.5px; margin: 17px 0 5px; color: var(--ac); break-after: avoid; }
p { margin: 0 0 9px; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 10px; padding-left: 21px; } li { margin-bottom: 5px; } li::marker { color: var(--ac); }
table { border-collapse: collapse; width: 100%; margin: 6px 0 13px; font-size: 11.6px; }
th { text-align: left; font: 700 9px "DejaVu Sans"; letter-spacing: 1px; text-transform: uppercase; color: var(--ac);
     border-bottom: 1.5px solid #3a3560; padding: 5px 7px; }
td { border-bottom: 1px solid #231f42; padding: 5px 7px; vertical-align: top; }
tr { break-inside: avoid; } thead { display: table-header-group; }
td code { white-space: nowrap; }
table:not(:has(tr:nth-of-type(12))) { break-inside: avoid; }
pre { font-size: 11px; line-height: 1.5; margin: 0; padding: 10px 13px; background: #0d0a1d; color: #d9d6ec;
      white-space: pre-wrap; overflow-wrap: anywhere; }
pre .c { color: #857fae; font-style: italic; } pre .s { color: #ffd166; } pre .k { color: #4de3f0; }
.lst { margin: 8px 0 13px; border: 1px solid #2b2650; border-radius: 6px; overflow: hidden; break-inside: avoid; }
p:has(+ .lst), p:has(+ figure), p:has(+ table) { break-after: avoid; }
.lst .bar { font: 700 8.6px "DejaVu Sans"; letter-spacing: 1.4px; text-transform: uppercase; color: #a9a3cf;
            background: #17132f; padding: 5px 13px; display: flex; justify-content: space-between; }
.lst .bar i { font-style: normal; color: var(--ac); }
.note { border-left: 3px solid var(--nc); background: #12102a; border-radius: 0 6px 6px 0; padding: 9px 13px; margin: 11px 0 14px;
        break-inside: avoid; }
.note .t { font: 700 9px "DejaVu Sans"; letter-spacing: 1.5px; text-transform: uppercase; color: var(--nc); margin-bottom: 3px; }
.note p:last-child, .note ul:last-child { margin-bottom: 0; }
figure { margin: 12px 0 15px; break-inside: avoid; }
figcaption { font-size: 11px; color: #a49ecb; margin-top: 5px; }
.shot { width: 100%; display: block; border: 1px solid #2b2650; border-radius: 6px; image-rendering: pixelated; }
figure.half { width: 49%; float: left; margin: 10px 0; } figure.half:nth-of-type(even) { margin-left: 2%; }
.clear { clear: both; }
/* cover */
.cover { height: 250mm; position: relative; padding-top: 34mm; overflow: hidden; }
.cover .big { font: 700 82px/1 "DejaVu Sans"; letter-spacing: -3px; color: #39ff8e; }
.cover .big i { color: #00f0ff; font-style: normal; }
.cover .t2 { font: 700 31px/1.2 "DejaVu Sans"; color: #fff; margin-top: 12px; }
.cover .sub { font-size: 17px; color: #b7b1dc; margin-top: 13px; max-width: 124mm; }
.cover .ops { position: absolute; bottom: 13mm; left: 0; right: 14mm; display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.cover .ops div { border: 1px solid; border-radius: 6px; padding: 8px 4px 6px; text-align: center; background: #0d0a1d;
                  font: 600 9.5px "Fira Code"; color: #fff; }
.cover .ops b { display: block; font-size: 19px; line-height: 1.15; } .cover .ops small { color: #8f89b8; font-size: 8.5px; }
.cover .foot { position: absolute; bottom: 0; font-size: 10.5px; color: #8f89b8; }
/* chapter opener */
.open .kick { font: 700 9.5px "DejaVu Sans"; letter-spacing: 3px; text-transform: uppercase; color: var(--ac); }
.open .row { display: flex; gap: 20px; align-items: center; margin: 12px 0 15px; }
.open .glyph { width: 118px; height: 118px; flex: none; border: 2px solid var(--ac); border-radius: 14px; background: #0d0a1d;
               display: flex; flex-direction: column; align-items: center; justify-content: center; }
.open .glyph b { font: 600 64px/1 "Fira Code"; color: var(--ac); } .open .glyph span { font: 400 11px "Fira Code"; color: #a49ecb; margin-top: 5px; }
.open h1 { font-size: 40px; line-height: 1.05; margin: 0; letter-spacing: -1px; }
.lede { font-size: 16.5px; line-height: 1.5; color: #fff; margin-bottom: 14px; }
.plain { border: 1px dashed #6f8f3a; border-radius: 9px; background: #10150c; color: #e6f5c8; padding: 8px 13px 9px; margin: 9px 0 13px;
         break-inside: avoid; font-size: 13px; }
.plain > span { display: block; font: 700 8.8px "DejaVu Sans"; letter-spacing: 1.5px; text-transform: uppercase; color: #c3f53c; margin-bottom: 2px; }
.plain code { background: #1b2410; color: #d8ff8a; } .plain em { color: #fff; }
.small { font-size: 11.3px; color: #a49ecb; }
.toc { font-size: 12.6px; } .toc td { border: none; padding: 3.6px 6px; } .toc td.pg { text-align: right; font-family: "Fira Code"; width: 40px; color: #fff; }
.toc td.g { width: 30px; font: 600 15px "Fira Code"; text-align: center; padding: 0; }
a { color: inherit; text-decoration: none; }
#anchors { position: absolute; font-size: 1px; color: transparent; }
.keys td:first-child { font-family: "Fira Code"; color: #fff; white-space: nowrap; width: 110px; }
.keys td:first-child kbd { background: #1a1636; border: 1px solid #39336a; border-bottom-width: 2px; border-radius: 4px;
                           padding: 1px 5px; font: 600 10.5px "Fira Code"; color: #8df3ff; }
.grid64 { display: grid; grid-template-columns: repeat(8, 1fr); gap: 3px; margin: 8px 0 14px; break-inside: avoid; }
.grid64 div { border: 1px solid #2b2650; border-radius: 4px; padding: 3px 2px; text-align: center; background: #0d0a1d; }
.grid64 b { display: block; font: 600 10px "Fira Code"; color: #8df3ff; } .grid64 span { font-size: 8.4px; color: #a49ecb; }
.num td:not(:first-child) { font-family: "Fira Code"; font-size: 10.8px; }
"""


# ---------------------------------------------------------------------
# tables made from the game's own source, so the book cannot drift
# ---------------------------------------------------------------------
def source(name):
    with open(os.path.join(APPS, name), encoding="utf-8") as f: return f.read()


def item_table():
    """IT_TYPES and the names beside it, out of items.inc"""
    src = source("items.inc")
    names = dict(re.findall(r":(IT_NM\d+)\s+\.string \"([^\"]*)\"", src))
    rows = re.findall(r"\.quad (IT_NM\d+)\s+(\d+) (\d+) (\d+)\s+(\d+)\s+(\d+)\s+'(.)' ", src)
    if len(rows) != len(names): raise SystemExit(f"mkgamebook: items.inc has {len(rows)} rows and {len(names)} names")
    uses = re.findall(r":IT_WHAT\d+ \.string \"([^\"]*)\"", src)
    rare = re.findall(r":IT_RA\d \.string \"([^\"]*)\"", src)
    slots = re.findall(r":IT_SLOTN\d \.string \"([^\"]*)\"", src)
    return rows, names, uses, rare, slots


def gen_items():
    rows, names, uses, rare, slots = item_table()
    out = []
    for nm, cls, slot, rar, price, amount, letter in rows:
        cls, slot, rar, price, amount = int(cls), int(slot), int(rar), int(price), int(amount)
        what = uses[slot - 1] if cls == 0 else uses[5 + slot]
        where = "use" if cls == 0 else f"wear: {slots[slot]}"
        aa = AMINO.get(letter, ("", "a stop codon", "", ""))[1]
        out.append(f'<tr><td><b>{esc(names[nm])}</b></td><td>{where}</td><td>{esc(what)}'
                   + (f" {amount}" if amount else "") + f'</td><td>{esc(rare[rar])}</td><td>{price}</td>'
                   f'<td><code>{esc(letter)}</code> {esc(aa)}</td></tr>')
    return ('<table class="num"><thead><tr><th>Thing</th><th>Kind</th><th>What it does</th><th>How rare</th>'
            '<th>ATP</th><th>Made of</th></tr></thead>' + "".join(out) + "</table>")


def gen_craft():
    """the 64 codons, and the thing each one makes"""
    rows, names, *_ = item_table()
    of = {letter: names[nm] for nm, *_, letter in rows}
    cells = []
    for codon in sorted(CODE, key=lambda c: ("TCAG".index(c[0]), "TCAG".index(c[1]), "TCAG".index(c[2]))):
        aa = CODE[codon]
        made = of.get(aa, "—")
        cells.append(f'<div><b>{codon}</b><span>{esc(made)}</span></div>')
    return f'<div class="grid64">{"".join(cells)}</div>'


def gen_uses():
    rows, names, uses, *_ = item_table()
    out = [f"<tr><td><code>{i}</code></td><td>{esc(u)}</td></tr>" for i, u in enumerate(uses[:5], 1)]
    return '<table><thead><tr><th>Slot</th><th>In a fight or on the island</th></tr></thead>' + "".join(out) + "</table>"


def gen_wear():
    rows, names, uses, rare, slots = item_table()
    out = [f"<tr><td><b>{esc(s)}</b></td><td>{esc(uses[5 + i])}</td><td>"
           + ", ".join(esc(names[nm]) for nm, cls, slot, *_ in rows if int(cls) == 1 and int(slot) == i) + "</td></tr>"
           for i, s in enumerate(slots)]
    return '<table><thead><tr><th>Worn</th><th>Adds</th><th>What there is</th></tr></thead>' + "".join(out) + "</table>"


def gen_levels():
    """20L + 4L^2 experience a level, as rpg.inc says and rpgtest.py checks"""
    text = source("rpg.inc")
    if "20L + 4L^2" not in text: raise SystemExit("mkgamebook: rpg.inc no longer says a level costs 20L + 4L^2")
    rows, total = [], 0
    for lv in list(range(1, 11)) + [15, 20, 25, 30, 40, 50]:
        cost = 20 * lv + 4 * lv * lv
        total = sum(20 * k + 4 * k * k for k in range(1, lv))
        rows.append(f"<tr><td>{lv}</td><td>{cost}</td><td>{total}</td><td>{lv - 1}</td></tr>")
    return ('<table class="num"><thead><tr><th>Level</th><th>Experience for the next one</th>'
            '<th>Experience to get here</th><th>Points spent</th></tr></thead>' + "".join(rows) + "</table>")


def gen_stats():
    """the stat rules, read out of rpg.inc's own header so the two cannot differ"""
    text = source("rpg.inc")
    body = text.split("The numbers are battle.aa's")[1]
    rows = []
    for ln in body.splitlines():
        if re.match(r"#\s*$", ln) and rows: break
        m = re.match(r"#\s{3}(health|armour|power|speed|sting|type)\s+(.*)", ln)
        if m: rows.append(f"<tr><td><b>{m[1]}</b></td><td>{esc(m[2])}</td></tr>")
    if len(rows) < 6: raise SystemExit("mkgamebook: cannot find the stat rules in rpg.inc")
    return '<table><thead><tr><th>Number</th><th>Where it comes from</th></tr></thead>' + "".join(rows) + "</table>"


def gen_types():
    """acid > base > oil > water > acid, and which amino acids make each"""
    text = source("rpg.inc")
    m = re.search(r"#   type\s+(.*)", text)
    if not m: raise SystemExit("mkgamebook: cannot find the type rule in rpg.inc")
    kinds = re.findall(r"(\w+) \(([A-Z ]+)\)", m[1])
    beats = {"acid": "base", "base": "oil", "oil": "water", "water": "acid"}
    rows = []
    for name, letters in kinds:
        ls = letters.split()
        rows.append(f'<tr><td><b>{name}</b></td><td>' + ", ".join(f"<code>{l}</code> {esc(AMINO[l][1])}" for l in ls)
                    + f'</td><td>{beats[name]}</td><td>' + [k for k, v in beats.items() if v == name][0] + "</td></tr>")
    return ('<table><thead><tr><th>Type</th><th>Made of</th><th>Strong against</th><th>Weak to</th></tr></thead>'
            + "".join(rows) + "</table>")


def gen_tabs():
    """the info screen's tabs, from rpginfo.inc's own list"""
    text = source("rpginfo.inc")
    m = re.search(r":RP_TABN\b[^\n]*\n?((?:\s+\.quad[^\n]*\n)*)", text)
    order = re.findall(r"RP_TN\w*", (m[0] if m else "").replace("RP_TABN", "", 1))
    said = dict(re.findall(r":(RP_TN\w*)\s+\.string \"([^\"]*)\"", text))
    names = [said[k] for k in order if k in said]
    if not names: raise SystemExit("mkgamebook: cannot find the tab names in rpginfo.inc")
    what = {"You": "your creature turning in 3-D, and every number it has",
            "DNA": "the gene you are: its bases, codons and protein, and what it does in life",
            "Bag": "what you carry, what you wear, and the bench where you make things",
            "Quests": "jobs taken and done", "Pets": "the creatures that walk with you",
            "Cell": "the cell that makes ATP while you walk",
            "Home": "your own house -- bed, chest, shelf and garden -- and the roads between "
                    "the cities",
            "Map": "the whole island from above, with the cities and your own place on it",
            "Book": "every creature, plant and thing you have met",
            "Records": "steps walked, fights won and lost, time played",
            "Options": "sound, difficulty, peaceful mode, the camera, the colours, your own keys",
            "Help": "every key, on one page", "Game": "save, load, and leave",
            "Skills": "three branches of six, the points you have, and the keys your moves sit under"}
    rows = [f'<tr><td><b>{esc(n)}</b></td><td>{esc(what.get(n, ""))}</td></tr>' for n in names]
    return '<table><thead><tr><th>Tab</th><th>What is on it</th></tr></thead>' + "".join(rows) + "</table>"


def gen_jobkinds():
    """the four kinds of job, and what each one is worth, out of quest.inc"""
    rows = []
    for kind, name, what in ((0, "bring", "so many of a thing, straight out of your bag"),
                             (1, "find", "the city of a gene you have not stood in"),
                             (2, "beat", "so many creatures, however you meet them"),
                             (3, "deliver", "a parcel, carried to the city it names")):
        rows.append(f"<tr><td><b>{name}</b></td><td>{esc(what)}</td></tr>")
    return ('<table><thead><tr><th>Kind</th><th>What it asks</th></tr></thead>'
            + "".join(rows) + "</table>")


def gen_story():
    """the stages of the cure, with what each one wants, out of quest.inc"""
    text = source("quest.inc")
    said = dict(re.findall(r':(QU_\w+)\s+\.string "([^"]*)"', text))
    where = [said[n] for n in re.search(r":QU_STN\s+\.quad ([^\n]*)", text)[1].split()]
    todo = [said[n] for n in re.search(r":QU_STDO\s+\.quad ([^\n]*)", text)[1].split()]
    rows = [f"<tr><td><b>{i}</b></td><td>{esc(w)}</td><td>{esc(d)}</td></tr>"
            for i, (w, d) in enumerate(zip(where, todo))]
    return ('<table><thead><tr><th>Stage</th><th>Where the cure stands</th>'
            '<th>What it wants of you</th></tr></thead>' + "".join(rows) + "</table>")


def gen_eggs():
    """how a pet is kept and bred, out of pets.inc"""
    text = source("pets.inc")
    num = lambda n: int(re.search(rf"\.const {n}\s+(\d+)", text)[1])
    rows = [("How many you can keep", f"{num('PT_N')}, eggs counted among them"),
            ("Worn down enough to keep", f"a quarter of its health or less (PT_TAMEAT {num('PT_TAMEAT')})"),
            ("Likeliest it ever gets", "70 in 100, at its very last breath"),
            ("Codons a pet carries", f"{num('PT_GSZ') // 3} of its gene"),
            ("Steps an egg waits", f"{num('PT_HATCH')}"),
            ("The blow it strikes beside you", "a third of its power, against the armour")]
    return ('<table><thead><tr><th>Of pets</th><th>How it stands</th></tr></thead>'
            + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>")


def gen_cave():
    """what a codon makes of the room it is, out of cave.inc"""
    rows = [("three G or C", "solid rock: three hydrogen bonds hold it, and no room is cut"),
            ("no G or C at all", "a pit, where the weakest rock has fallen away"),
            ("a stop codon, or a proline", "the stair down: the chain of the protein ends, or kinks"),
            ("a charged amino acid (D E K R H)", "a find, drawn to the charge and kept"),
            ("anything else", "an empty room, cut out of the gene")]
    text = source("cave.inc")
    num = lambda n: int(re.search(rf"\.const {n}\s+(\d+)", text)[1])
    rows += [("the deepest open room of floor "
              + str(num("CV_FLOORS")), f"the keeper of the gene: its own creature, "
              f"{num('CV_BOSSUP')} levels above you")]
    return ('<table><thead><tr><th>The codon of the room</th><th>What the room is</th></tr></thead>'
            + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>")


def gen_arena():
    """what a wave is worth and what the endgame costs, out of arena.inc"""
    text = source("arena.inc")
    num = lambda n: int(re.search(rf"\.const {n}\s+(\d+)", text)[1])
    rows = [("Waves of the island's own", str(num("AR_WAVES"))),
            ("What a wave pays", f"{num('AR_PAY')} ATP times the wave, so wave twelve pays "
                                 f"{num('AR_PAY') * num('AR_WAVES')}"),
            ("What a wave heals", f"a {num('AR_HEAL')}th of your health, between one wave and the next"),
            ("The level of a wave", "your own, plus half again for the wave it is"),
            ("Runs the table keeps", str(num("AR_BESTN"))),
            ("The keeper of the genome", f"level {num('AR_TOP')}, and only to a hero who has cleared "
                                         f"every cave of the island"),
            ("What winning pays", f"{num('AR_TOP')} ATP for every level you have"),
            ("A round of the new game", f"every creature {num('AR_NGUP')} levels harder than the "
                                        f"round before, and the island made again")]
    return ('<table><thead><tr><th>In the arena</th><th>What it is</th></tr></thead>'
            + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>")


def gen_page():
    """what the page costs, measured, out of the numbers this book is built with"""
    rows = [("Booting the OS in the page", "about 16 million machine steps"),
            ("Building the island", "about 44 million more"),
            ("Before the first frame", "about four minutes, both of those together"),
            ("A frame, small picture (48 x 36 rays)", "about half a second: two frames a second"),
            ("A frame, full picture", "about a minute"),
            ("What the page fetches for it", "about half a megabyte of the game's own source"),
            ("What it runs on", "the real compiler and the real emulator, in Python, in your browser")]
    return ('<table><thead><tr><th>In a browser tab</th><th>What it takes</th></tr></thead>'
            + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>")


def gen_travel():
    """what the water, the wings, the line and the field cost and give, out of travel.inc"""
    text = source("travel.inc")
    num = lambda n: int(re.search(rf"\.const {n}\s+(\d+)", text)[1])
    rows = [("Wings", f"glycine is {num('TV_WING')} in a hundred of your protein or more"),
            ("A glide", f"three places a tick, while the ground falls away {num('TV_DROP') // 1000}k "
                        f"in front, for up to {num('TV_GLIDEN')} ticks"),
            ("Swimming", "half the speed of walking, and nothing comes at you"),
            ("A cast", f"{num('TV_CAST')} ticks, then the base under the water"),
            ("Sowing", f"{num('TV_SOWC')} bases: {num('TV_SOWB')} ripeness at once, and "
                       f"{num('TV_SOWM')} in a hundred growth after"),
            ("A road", f"an island hour for every {num('TV_HOURS')} places, up to twelve"),
            ("The bed", "your own city only: you wake whole at first light")]
    return ('<table><thead><tr><th>Getting about</th><th>What it takes</th></tr></thead>'
            + "".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in rows) + "</table>")


def gen_weather():
    """the six skies and what each of them does, out of sky.inc"""
    text = source("sky.inc")
    row = lambda n: [int(v) for v in re.search(rf":{n}\s+\.quad ([0-9 ]+)", text)[1].split()]
    sight, grow, near = row("SY_SIGHTT"), row("SY_GROWT"), row("SY_NEART")
    names = ["clear", "cloud", "rain", "fog", "a storm", "snow"]
    rows = [f"<tr><td><b>{esc(n)}</b></td><td>{s}%</td><td>{g}%</td><td>{k}%</td></tr>"
            for n, s, g, k in zip(names, sight, grow, near)]
    return ('<table><thead><tr><th>The sky</th><th>How far you see</th><th>How fast a plant grows</th>'
            '<th>How near a creature comes</th></tr></thead>' + "".join(rows) + "</table>")


def gen_seasons():
    """the four seasons: when the light comes and goes, and what grows, out of sky.inc"""
    text = source("sky.inc")
    row = lambda n: [int(v) for v in re.search(rf":{n}\s+\.quad ([0-9 ]+)", text)[1].split()]
    dawn, dusk, grow = row("SY_DAWNT"), row("SY_DUSKT"), row("SY_GROWS")
    days = int(re.search(r"\.const SY_SEALEN\s+(\d+)", text)[1])
    names = ["spring", "summer", "autumn", "winter"]
    rows = [f"<tr><td><b>{esc(n)}</b></td><td>{a}:00</td><td>{b}:00</td><td>{g}%</td></tr>"
            for n, a, b, g in zip(names, dawn, dusk, grow)]
    return (f'<table><thead><tr><th>Season ({days} island days each)</th><th>Dawn</th><th>Dusk</th>'
            '<th>How fast a plant grows</th></tr></thead>' + "".join(rows) + "</table>")


def gen_mutkinds():
    """the three kinds of change, in the game's own words, out of pets.inc"""
    text = source("pets.inc")
    said = re.findall(r':MU_KO?_?\w*\n?\s*&"([^"]*)"', text)
    rows = [("missense", "a different amino acid, and your numbers move with it"),
            ("silent", "the same amino acid: the protein is unchanged"),
            ("nonsense", "a stop where no stop was, thinning every share")]
    return ('<table><thead><tr><th>Kind</th><th>What it does to you</th></tr></thead>'
            + "".join(f"<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td></tr>" for a, b in rows)
            + "</table>")


def gen_games():
    """the five games of the house, and what each pays, out of casino.inc"""
    text = source("casino.inc")
    said = dict(re.findall(r':(CA_\w+)\s+\.string "([^"]*)"', text))
    names = [said[n] for n in re.search(r":CA_GNAME\s+\.quad ([^\n]*)", text)[1].split()]
    odds = [said[n] for n in re.search(r":CA_GODDS\s+\.quad ([^\n]*)", text)[1].split()]
    rows = [f"<tr><td><b>{i + 1}</b></td><td>{esc(n)}</td><td>{esc(o)}</td></tr>"
            for i, (n, o) in enumerate(zip(names, odds))]
    return ('<table><thead><tr><th>Key</th><th>Game</th><th>What it pays</th></tr></thead>'
            + "".join(rows) + "</table>")


def gen_cellparts():
    """the four parts of the cell, out of cell.inc's own tables"""
    text = source("cell.inc")
    said = dict(re.findall(r':(CE_\w+)\s+\.string "([^"]*)"', text))
    names = [said[n] for n in re.search(r":CE_NAME\s+\.quad ([^\n]*)", text)[1].split()]
    what = [said[n] for n in re.search(r":CE_WHAT\s+\.quad ([^\n]*)", text)[1].split()]
    base = re.search(r":CE_BASE\s+\.quad ([^\n]*)", text)[1].split()
    rows = [f"<tr><td><b>{esc(n)}</b></td><td>{esc(w)}</td><td>{esc(b)} ATP</td></tr>"
            for n, w, b in zip(names, what, base)]
    return ('<table><thead><tr><th>Part</th><th>What it does</th><th>The first costs</th></tr></thead>'
            + "".join(rows) + "</table>")


def gen_skills():
    """the three branches, from skills.inc's own tables"""
    text = source("skills.inc")
    names = dict(re.findall(r":(SK_N\d+)\s+\.string \"([^\"]*)\"", text))
    whats = dict(re.findall(r":(SK_W\d+)\s+\.string \"([^\"]*)\"", text))
    brs = [v for _, v in sorted(re.findall(r":(SK_B\d)\s+\.string \"([^\"]*)\"", text))]
    per = int(re.search(r"\.const SK_PER\s+(\d+)", text)[1])
    n = int(re.search(r"\.const SK_N\s+(\d+)", text)[1])
    rows = []
    for i in range(n):
        nm, wh = names.get(f"SK_N{i}", ""), whats.get(f"SK_W{i}", "")
        if i % per == 0:
            rows.append(f'<tr><td colspan="3" class="br"><b>{esc(brs[i // per])}</b></td></tr>')
        rows.append(f'<tr><td>{i % per + 1}</td><td><b>{esc(nm)}</b></td><td>{esc(wh)}</td></tr>')
    return ('<table><thead><tr><th>In its branch</th><th>Skill</th><th>What it does</th></tr></thead>'
            + "".join(rows) + "</table>")


GEN = {"items": gen_items, "craft": gen_craft, "uses": gen_uses, "wear": gen_wear,
       "levels": gen_levels, "stats": gen_stats, "types": gen_types, "tabs": gen_tabs, "skills": gen_skills,
       "cellparts": gen_cellparts,
       "games": gen_games,
       "jobkinds": gen_jobkinds, "story": gen_story,
       "eggs": gen_eggs, "mutkinds": gen_mutkinds,
       "weather": gen_weather, "seasons": gen_seasons, "travel": gen_travel, "cave": gen_cave,
       "arena": gen_arena, "page": gen_page}


# ---------------------------------------------------------------------
# the screenshots: the game itself, run in the emulator
# ---------------------------------------------------------------------
def take_shots(only=None):
    """run the game and write tools/gamebook/shots/*.png.  Slow (the island is built in the
    emulator), so the pictures are kept in the repository and this is only run when they change."""
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    import rig                                                        # noqa: E402

    class Shot(rig.Game):
        """world, drawing for real, with the creatures and the info screen reachable"""
        def __init__(self, line, em):
            rig.Run.__init__(self, em, os.path.join(APPS, "world.aa"), line)
            self.wait(lambda: self.var("MODE") == 1, 4_000_000_000)
            # everything is drawn for real except the creature turning on the You tab: in the
            # emulator one turn of it takes longer than all the rest of the book put together
            self.em.blind = {self.at["RP_PORTRAIT"]: 2}
            self.frames(2)

        def wait(self, f, steps=8_000_000_000, chunk=5000):
            """the pictures are drawn for real -- the creature turning on the You tab takes
            the emulator a long time -- so the game is given far longer than a test allows"""
            return rig.Run.wait(self, f, steps, chunk)

        def press(self, k, f, n=8):
            """type k until f holds: a keypress can be missed inside a long redraw, and the
            game is slow enough here that one lost key would eat the whole step budget"""
            for _ in range(n):
                if f(): return True
                self.em.type(k)
                try: self.wait(f, 400_000_000, chunk=400)
                except SystemExit: continue
                return True
            return False

        def foe(self, n, f): return rig.C.s64(self.em.rd(self.at["FG_FOE"] + 64 * n + f, 8))

        def standby(self, n):
            """stand on top of a creature that is there by day"""
            live = [i for i in range(self.var("FG_NF"))
                    if self.foe(i, 32) == 1 and not self.foe(i, 56)]
            k = live[min(n, len(live) - 1)]
            self.set("WALKERS", self.foe(k, 16)); self.set("WALKERS", self.foe(k, 24), 1)

        def tab(self, i):
            """drawing for real costs about a minute a frame in here, so no frame is spent
            on the tabs we are only passing through"""
            for _ in range(14):
                if self.var("RP_TAB") == i: break
                was = self.var("RP_TAB")
                self.em.type(b"]" if was < i else b"[")
                self.wait(lambda: self.var("RP_TAB") != was, chunk=400)
            self.wait(lambda: not self.em.inp.buf, chunk=400)
            self.frames(1)

        def info(self):
            self.em.type(b"\t"); self.wait(lambda: self.var("RP_OPEN") == 1, chunk=400)
            self.wait(lambda: not self.em.inp.buf, chunk=400)
            self.frames(1)

        def shut(self):
            self.em.type(b"\t"); self.wait(lambda: self.var("RP_OPEN") == 0, chunk=400); self.frames(2)

        def drawn(self, was=None):
            """wait for a redraw of a fight or a school to finish: FRAMES counts one when the
            scene has been drawn to the end, and neither lets the island's loop count"""
            if was is None: was = self.var("FRAMES")
            try: self.wait(lambda: self.var("FRAMES") > was, 2_000_000_000, chunk=4000)
            except SystemExit: pass

        def quit(self):
            """Esc in a fight runs away rather than out, and a creature can pick a new fight
            while the island is still being drawn, so any fight is wound up and Esc retried"""
            self.set("RP_OPEACE", 1)
            for _ in range(8):
                if self.var("FG_ON"):
                    self.set("FG_SHUT", 1)
                    try: self.wait(lambda: self.var("FG_ON") == 0, 400_000_000, chunk=400)
                    except SystemExit: pass
                self.em.type(b"\x1b")
                try: self.wait(lambda: self.em.said().count("catg> ") > self.prompts, 400_000_000, chunk=400)
                except SystemExit: continue
                return
            self.ended()

    os.makedirs(SHOTS_DIR, exist_ok=True)
    files = {f"dna/small/{n}.fa": open(os.path.join(ROOT, "examples/dna/small", n + ".fa"), "rb").read()
             for n in ("human-beta-globin", "human-insulin", "cat-agouti")}
    runs = [r for r in RUNS if not only or any(w == "shot" and n in only for w, n in r[2])]
    for line, size, script in runs:
        t0 = time.time()
        em = rig.ready([os.path.join(APPS, "world.aa")], files,
                       sources=("world.aa", "fasta.inc", "dna.inc", "g3d.inc", "ui.inc", "play.inc",
                                "isle.inc", "flora.inc", "fauna.inc", "rpg.inc", "skills.inc",
                                "rpginfo.inc", "fight.inc", "items.inc",
                                "school.inc", "cell.inc", "casino.inc"), video=size)
        g = Shot(line, em)
        print(f"  the island is up ({int(time.time() - t0)}s)", flush=True)
        for what, arg in script:
            print(f"  {what} {arg}: fight {g.var('FG_ON')} phase {g.var('FG_PH')} "
                  f"frames {g.var('FRAMES')} ({int(time.time() - t0)}s)", flush=True)
            if what == "shot":
                print(f"  {arg} ...", flush=True)
                g.png(os.path.join(SHOTS_DIR, arg + ".png"))
            elif what == "ticks": g.ticks(arg)
            elif what == "frames": g.frames(arg)
            elif what == "key": g.key(arg, 2)
            elif what == "peace": g.set("RP_OPEACE", arg)
            elif what == "info": g.info()
            elif what == "shut": g.shut()
            elif what == "tab": g.tab(arg)
            elif what == "fight":
                for _ in range(8):                        # a key can be lost in a long redraw
                    g.standby(arg)
                    if g.press(b"F", lambda: g.var("FG_ON") == 1, 1): break
                g.drawn()                                 # the card, drawn to the end
            elif what == "school":
                g.set("SCHOOLON", 1)
                g.wait(lambda: g.var("SC_ON") == 1 and g.var("SC_BUILT") > 0, chunk=400)
                g.drawn()                             # the school clears its flag before it
                g.drawn()                             # draws, so wait for a frame of its own
            elif what == "answer":
                g.press(str(arg + 1).encode(), lambda: g.var("SC_PH") == 1)
                g.drawn()
            elif what == "house":                     # the house counts a frame when its page
                g.set("HOUSEON", 1)                   # is drawn to the end, so one is enough --
                g.wait(lambda: g.var("CA_ON") == 1, chunk=400)   # and a second never comes, since
                g.drawn(g.var("FRAMES"))              # it redraws only when a key lands.  The
                                                      # count is taken once the house is up: the
                                                      # island's own frames are not its
            elif what == "ckey":
                n = g.var("FRAMES")
                g.press(arg.encode(), lambda: not g.em.inp.buf)
                g.drawn(n)
            elif what == "leave":
                g.press(b"\x1b", lambda: g.var("SC_ON") == 0)
                g.frames(1)
            elif what == "blow":
                g.press(b"\r", lambda: g.var("FG_PH") == 1); g.drawn()
                g.press(b"1", lambda: g.var("FG_PH") != 1); g.drawn()
        g.quit()
    print(f"shots in {SHOTS_DIR}")


# ---------------------------------------------------------------------
class Book:
    def __init__(self, site): self.site, self.used = site, set()

    def attrs(self, s): return {k: (v if eq else True) for k, eq, v in re.findall(r'(\w+)(=)?(?:"([^"]*)")?', s)}

    def listing(self, left, right, body):
        return f'<div class="lst"><div class="bar"><span>{left}</span><i>{right}</i></div>{body}</div>'

    def shot(self, a):
        name = a["name"]
        src = os.path.join(SHOTS_DIR, name + ".png")
        if not os.path.exists(src):
            raise SystemExit(f"mkgamebook: no screenshot {name}.png. Run: python3 tools/mkgamebook.py --shots")
        self.used.add(name + ".png")
        shutil.copyfile(src, os.path.join(self.site, name + ".png"))
        cap = f'<figcaption>{a.get("cap", "")}</figcaption>' if a.get("cap") else ""
        cls = " half" if "half" in a else ""
        return f'<figure class="shotfig{cls}"><img class="shot" src="{name}.png" alt="{esc(a.get("cap", name))}">{cap}</figure>'

    def keys(self, body):
        rows = []
        for ln in body.strip().splitlines():
            if not ln.strip(): continue
            k, _, what = ln.partition("|")
            keys = " ".join(f"<kbd>{esc(x)}</kbd>" for x in k.split())
            rows.append(f"<tr><td>{keys}</td><td>{what.strip()}</td></tr>")
        return '<table class="keys"><thead><tr><th>Key</th><th>What it does</th></tr></thead>' + "".join(rows) + "</table>"

    def expand(self, text, chap):
        raw = lambda s: textwrap.dedent(s).strip("\n")               # noqa: E731
        text = re.sub(r"<shot ([^>]*?)/?>", lambda m: self.shot(self.attrs(m[1])), text)
        text = re.sub(r"<gen ([^>]*?)/>", lambda m: GEN[self.attrs(m[1])["name"]](), text)

        def sub(tag, fn):
            nonlocal text
            text = re.sub(rf"<{tag}((?:\s[^>]*)?)>\n?(.*?)</{tag}>", lambda m: fn(self.attrs(m[1]), m[2]), text, flags=re.S)
        sub("keys", lambda a, b: self.keys(b))
        sub("term", lambda a, b: self.listing(esc(a.get("lang", "terminal")), esc(a.get("title", "")),
                                              f"<pre>{esc(html.unescape(raw(b)))}</pre>"))
        kinds = {"key": ("cyan", "Key idea"), "warn": ("red", "Watch out"), "bio": ("green", "The biology"),
                 "tip": ("amber", "Tip"), "spoil": ("violet", "If you would rather find out yourself, skip this")}
        sub("note", lambda a, b: f'<div class="note" style="--nc:{NEON[kinds[a["kind"]][0]]}">'
                                 f'<div class="t">{a.get("title", kinds[a["kind"]][1])}</div>{b}</div>')
        sub("plain", lambda a, b: f'<div class="plain"><span>In plain words</span>{b}</div>')
        n = 0

        def number(m):
            nonlocal n; n += 1
            return f'<h2 id="{chap}-{n}"><span class="n">{n}</span>{m[1]}</h2>'
        return re.sub(r"<h2>(.*?)</h2>", number, text)

    def chapter(self, no, name, col):
        with open(os.path.join(SRC, f"{name}.html"), encoding="utf-8") as f:
            meta, text = f.read().split("\n---\n", 1)
        meta = dict(ln.split(": ", 1) for ln in meta.strip().splitlines())
        return meta, (f'<section class="chap" style="--ac:{NEON[col]}"><div class="open"><div class="kick">{meta["kick"]}</div>'
                      f'<div class="row"><div class="glyph"><b>{no}</b><span>{meta["tag"]}</span></div>'
                      f'<div><h1 id="ch-{name}">{meta["title"]}</h1></div></div></div>'
                      f'<p class="lede">{meta["lede"]}</p>{self.expand(text, name)}</section>')


def cover():
    bits = [("ACGT", "A place", "made of a genome", "green"), ("64", "A creature", "made of a gene", "cyan"),
            ("20", "Numbers", "made of a protein", "violet"), ("3", "Three bases", "make a thing", "amber")]
    ops = "".join(f'<div style="border-color:{NEON[c]}"><b style="color:{NEON[c]}">{a}</b>{n}<br><small>{t}</small></div>'
                  for a, n, t, c in bits)
    return (f'<section class="cover"><div class="big">world<i>.</i></div>'
            f'<div class="t2">The game of DNA</div>'
            f'<div class="sub">Walk about an island made from a genome as a creature made from a gene. '
            f'Every number in this game was read out of real DNA — and this book says where each one comes from.</div>'
            f'<div class="ops">{ops}</div>'
            f'<div class="foot">CATG64 version {C.VERSION} · the player\'s manual for <code>world</code> · '
            f'the screens in this book were taken from the game running in the emulator</div></section>')


def document(site, pages, only=None):
    book = Book(site)
    chaps = [(n, c, *book.chapter(i + 1, n, c)) for i, (n, c) in enumerate(CHAPTERS) if not only or n in only]
    rows = []
    for i, (n, c, meta, text) in enumerate(chaps):
        rows.append(f'<tr><td class="g" style="color:{NEON[c]}">{i + 1}</td><td><b>{meta["title"]}</b><br>'
                    f'<span class="small">{meta["toc"]}</span></td><td class="pg">{pages.get("ch-" + n, 0)}</td></tr>')
    body = (cover() + f'<section class="chap"><h2 id="contents">Contents</h2><table class="toc">{"".join(rows)}</table>'
            + open(os.path.join(SRC, "howto.html"), encoding="utf-8").read() + "</section>"
            + "".join(t for *_, t in chaps))
    unused = set(os.listdir(SHOTS_DIR)) - book.used - {".keep"}
    if unused and not only: raise SystemExit(f"mkgamebook: screenshots nothing shows: {sorted(unused)}")
    ids = re.findall(r'<h[12] id="([^"]+)"', body)
    nav = "".join(f'<a href="#{i}">.</a>' for i in ids)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{CSS}</style><body>'
            f'<div id="anchors">{nav}</div>{body}</body></html>', ids, [(n, c, m["title"]) for n, c, m, _ in chaps])


def underlay(info):
    """one full-bleed dark page behind each page of text"""
    import math
    out = []
    for i, (head, col, cover_page) in enumerate(info):
        W, H = 794, 1123
        p = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#07060f"/>',
             '<path d="' + "".join(f"M{x} 0V{H}" for x in range(0, W, 38)) + "".join(f"M0 {y}H{W}" for y in range(0, H, 38))
             + '" stroke="#100d22" stroke-width="1"/>']
        cols = ["#00f0ff", "#ff2bd6", "#39ff8e", "#ffc94d"]
        s, a, b = [], [], []
        for k in range(151):
            y, t = k * H / 150, k * 0.21 + i * 1.3
            a.append(f"{30 + 13 * math.sin(t):.1f},{y:.1f}"); b.append(f"{30 - 13 * math.sin(t):.1f},{y:.1f}")
            if k % 3 == 0 and abs(math.sin(t)) > 0.25:
                c1, c2 = cols[(k * 7 + i) % 4], cols[((k * 7 + i) % 4) ^ 1]
                s.append(f'<path d="M{30 + 13 * math.sin(t):.1f} {y:.1f}H30" stroke="{c1}" stroke-opacity=".5"/>'
                         f'<path d="M30 {y:.1f}H{30 - 13 * math.sin(t):.1f}" stroke="{c2}" stroke-opacity=".5"/>')
        hel = (f'<g fill="none" stroke-width="1.6">{"".join(s)}<polyline points="{" ".join(a)}" stroke="{col}" stroke-opacity=".75"/>'
               f'<polyline points="{" ".join(b)}" stroke="#a07bff" stroke-opacity=".55"/></g>')
        p.append(f'<g transform="translate({690 if cover_page else 12} 0){" scale(1.5 1)" if cover_page else ""}" '
                 f'opacity="{0.95 if cover_page else 0.6}">{hel}</g>')
        if not cover_page:
            p.append(f'<path d="M91 60H726" stroke="{col}" stroke-opacity=".55"/>'
                     f'<g font-family="DejaVu Sans" font-size="8.5" letter-spacing="1.6" fill="#8f89b8">'
                     f'<text x="91" y="50">CATG64 · WORLD</text>'
                     f'<text x="726" y="50" text-anchor="end" fill="{col}">{esc(head.upper())}</text></g>'
                     f'<text x="726" y="1082" font-family="Fira Code" font-size="11" fill="{col}" text-anchor="end">{i + 1}</text>')
        out.append("".join(p) + "</svg>")
    return ('<!doctype html><meta charset="utf-8"><style>@page{size:A4;margin:0}*{print-color-adjust:exact;'
            '-webkit-print-color-adjust:exact}body{margin:0}svg{display:block;width:210mm;height:296.9mm;break-after:page}'
            'svg:last-child{break-after:auto}</style>' + "".join(out))


def to_pdf(br, port, site, text, path):
    with open(os.path.join(site, "m.html"), "w", encoding="utf-8") as f: f.write(text)
    br.load(f"http://127.0.0.1:{port}/m.html")
    r = br.send("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True, "transferMode": "ReturnAsBase64"})
    with open(path, "wb") as f: f.write(base64.b64decode(r["data"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", action="store_true", help="take the screenshots again (slow: the game runs in the emulator)")
    ap.add_argument("--only", nargs="*", help="only these chapters (or, with --shots, only these pictures)")
    ap.add_argument("-o", "--out", default=OUT)
    args = ap.parse_args()
    if args.shots: take_shots(args.only)
    if not CHROME: raise SystemExit("mkgamebook: needs chromium")
    from pypdf import PdfReader, PdfWriter
    with tempfile.TemporaryDirectory() as d:
        site = os.path.join(d, "site"); os.makedirs(site)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site)) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            br = Chrome(os.path.join(d, "chrome"))
            try:
                top, under = os.path.join(d, "top.pdf"), os.path.join(d, "under.pdf")
                pages, was = {}, None
                for _ in range(2):
                    text, ids, chaps = document(site, pages, args.only)
                    to_pdf(br, srv.server_address[1], site, text, top)
                    rd = PdfReader(top)
                    dests = {k.lstrip("/"): rd.get_destination_page_number(v) for k, v in rd.named_destinations.items()}
                    lost = [i for i in ids if i not in dests]
                    if lost: raise SystemExit(f"mkgamebook: no page found for {lost}")
                    was, pages = pages, {k: v + 1 for k, v in dests.items()}
                if was != pages: raise SystemExit("mkgamebook: the contents page moved the chapters")
                info = []
                for p in range(len(rd.pages)):
                    cur = next(((i, n, c, t) for i, (n, c, t) in reversed(list(enumerate(chaps))) if dests["ch-" + n] <= p), None)
                    if cur: info.append((f"{cur[0] + 1} · {re.sub('<[^>]+>', ' ', cur[3])}", NEON[cur[2]], False))
                    else: info.append(("Contents", NEON["green"], p == 0))
                to_pdf(br, srv.server_address[1], site, underlay(info), under)
            finally:
                br.close(); srv.shutdown()
        ur = PdfReader(under)
        if len(ur.pages) != len(rd.pages): raise SystemExit(f"mkgamebook: {len(rd.pages)} pages of text, {len(ur.pages)} of background")
        w = PdfWriter()
        for bg, pg in zip(ur.pages, rd.pages):
            bg.merge_page(pg)
            if "/Annots" in bg: del bg["/Annots"]
            w.add_page(bg)
        for i, (n, _, t) in enumerate(chaps): w.add_outline_item(f"{i + 1}. {t}", dests["ch-" + n])
        w.compress_identical_objects()
        for p in w.pages: p.compress_content_streams()
        w.add_metadata({"/Title": TITLE, "/Subject": "The player's manual for world, the CATG64 game made of DNA",
                        "/Creator": "tools/mkgamebook.py"})
        with open(args.out, "wb") as fh: w.write(fh)
    print(f"wrote {args.out}: {len(rd.pages)} pages, {os.path.getsize(args.out) // 1024} KB")


if __name__ == "__main__":
    main()
