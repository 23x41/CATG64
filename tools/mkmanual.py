#!/usr/bin/env python3
"""Build the CATG64 manual (manual/) into a folder of static pages.

    python3 tools/mkmanual.py                  # -> playground/site/manual/
    python3 tools/mkmanual.py -o DIR
    python3 tools/mkmanual.py --check          # build into a temp folder and check it

The chapters are hand-written HTML fragments in manual/chapters/. Each starts
with a header comment (title, kicker, lede) and may use four shorthands:

    <shot name="os-boot" class="os small">caption</shot>    a screenshot from manual/img/, numbered FIG ch.n
    <term lang="sh|aa|catg|out" lab="label">text</term>     a terminal block (text is escaped)
    <gen name="opcodes"/>                                   a table made from CATG64.py
    href="@machine#interrupts"                              a link to another chapter

The reference tables (opcodes, codon grid, macros, constants, the library, the
kernel API, command-line options) are generated from CATG64.py and lib/, so
they can't drift from the code. Every build checks that links, anchors and
images resolve, that every image is used and has alt text, and that the
command reference covers exactly the commands CATG64.py accepts.
"""
import html, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

MAN = os.path.join(ROOT, "manual")
CHAP = os.path.join(MAN, "chapters")
SITE = "https://23x41.github.io/CATG64/"
REPO = "https://github.com/23x41/CATG64"

esc = html.escape


def slugify(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def strip_tags(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


# ---------------------------------------------------------------- highlighting

def hl_aa(line):
    """one line of CATG64 source -> HTML"""
    out, i = [], 0
    toks = re.finditer(r'(?P<s>&?"(?:[^"\\]|\\.)*"?)|(?P<c>#.*$)|(?P<ch>\'(?:\\.|[^\'])\')|(?P<l>(?<!\S):[A-Za-z_][\w]*)|'
                       r'(?P<d>(?<!\S)\.[a-z]+\b)|(?P<w>[A-Za-z_][\w]*|0x[0-9A-Fa-f]+|-?\d+|\S)', line)
    for m in toks:
        out.append(esc(line[i:m.start()])); i = m.end()
        t, k = m.group(0), m.lastgroup
        if k == "s" or k == "ch": out.append(f'<span class="s">{esc(t)}</span>')
        elif k == "c": out.append(f'<span class="c">{esc(t)}</span>')
        elif k == "l" or k == "d": out.append(f'<span class="l">{esc(t)}</span>')
        elif len(t) == 1 and (t in C.SYM_TO_OP or t in "WY?I+-=/^&`[]()|;.,$Q"): out.append(f'<span class="k">{esc(t)}</span>')
        elif t.upper() in C.OP_BY_NAME or t.upper() in C.MACROS: out.append(f'<span class="k">{esc(t)}</span>')
        else: out.append(esc(t))
    out.append(esc(line[i:]))
    return "".join(out)


def hl_sh(line):
    if line.lstrip().startswith("#"): return f'<span class="c">{esc(line)}</span>'
    m = re.match(r"^(\$ )(.*?)(\s+#.*)?$", line)
    if m:
        return f'<span class="p">$ </span>{esc(m.group(2))}' + (f'<span class="c">{esc(m.group(3))}</span>' if m.group(3) else "")
    m = re.match(r"^(.*?)(\s+#\s.*)$", line)
    if m and not line.startswith(" "): return f'{esc(m.group(1))}<span class="c">{esc(m.group(2))}</span>'
    return esc(line)


def hl_catg(line):
    """a session at a CATG64 OS prompt: prompts typed, the rest output"""
    m = re.match(r"^((?:catg|mon|sak:[^$]*\$|dnakit:[^$]*\$|xxd)>? ?)(.*)$", line)
    if m and (line.startswith("catg>") or line.startswith("mon>") or line.startswith("sak:") or line.startswith("dnakit:") or line.startswith("xxd>")):
        return f'<span class="p">{esc(m.group(1))}</span>{esc(m.group(2))}'
    return f'<span class="o">{esc(line)}</span>'


def term(text, lang, lab):
    text = text.strip("\n")
    lines = text.split("\n")
    # drop the common indentation of the block
    ind = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    lines = [l[ind:] for l in lines]
    f = {"aa": hl_aa, "sh": hl_sh, "catg": hl_catg}.get(lang, lambda l: f'<span class="o">{esc(l)}</span>' if lang == "out" else esc(l))
    body = "\n".join(f(l) for l in lines)
    lab = lab or {"aa": "catg64 source", "sh": "shell", "catg": "catg64 os", "out": "output"}.get(lang, lang or "text")
    return (f'<div class="term"><div class="bar"><i></i><i></i><i></i><span class="lab">{esc(lab)}</span><span class="sp"></span>'
            f'<button class="copy" type="button" aria-label="Copy">COPY</button></div><pre><code>{body}</code></pre></div>')


# ---------------------------------------------------------------- generated tables

def codon_html(c):
    return '<span class="codon">' + "".join(f'<span class="b-{b}">{b}</span>' for b in c) + "</span>"


GROUPS = {"LIT": "stack", "ADD": "arithmetic", "AND": "bits", "EQ": "compare (true = 1)", "JMP": "control",
          "FETCH": "memory", "INB": "port I/O", "START": "CPU and system"}


def gen_opcodes():
    rows = []
    for sym, name, byte, imm, codon, stack in C.OPDEF:
        if name in GROUPS: rows.append(f'<tr class="grp"><td colspan="6">{esc(GROUPS[name])}</td></tr>')
        asm = C.TEMPLATE_ASM[name].replace("\n", "\n")
        hexb = C.TEMPLATES[name].hex(" ")
        aliases = [a for a, t in C.OP_ALIASES.items() if t == name]
        nm = f'<b>{name}</b>' + (f'<br><small>also {", ".join(aliases)}</small>' if aliases else "")
        rows.append(
            f'<tr id="op-{name.lower()}"><td class="m">{codon_html(codon)}</td><td class="m">{f"<code>{esc(sym)}</code>" if sym else ""}</td>'
            f'<td class="m">{nm}</td><td class="m ww">{esc(stack)}{" <small>+ immediate</small>" if imm else ""}</td>'
            f'<td class="n">0x{byte:02X}<br><small>{len(C.TEMPLATES[name])} B</small></td>'
            f'<td><span class="x86">{esc(asm)}</span><span class="hex">{hexb}</span></td></tr>')
    return ('<div class="tbl"><table class="ops"><thead><tr><th>codon</th><th>sym</th><th>opcode</th><th>stack effect</th>'
            '<th>byte</th><th>x86-64 template</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")


def gen_codongrid():
    B = "TCAG"   # the order of the genetic-code table
    h = '<div class="cgrid" role="table" aria-label="The 64 codons"><div></div>' + "".join(f'<div class="hd b-{b}">{b}</div>' for b in B)
    for b1 in B:
        h += f'<div class="rh b-{b1}">{b1}</div>'
        for b2 in B:
            cells = []
            for b3 in B:
                c = b1 + b2 + b3; n = C.CODON_TO_OP[c]; sym = C.OP_BY_NAME[n][0]
                cls = "stop" if c in ("TAA", "TAG", "TGA") else "start" if c == "ATG" else ""
                cells.append(f'<a class="{cls}" href="#op-{n.lower()}">{codon_html(c)} <span class="nm">{n}</span><span class="sy">{esc(sym)}</span></a>')
            h += '<div class="cell">' + "".join(cells) + "</div>"
    return h + "</div>"


def lib_docs():
    """__NAME -> (file, stack/description comment) from lib/*.aa"""
    docs = {}
    for f in sorted(os.listdir(os.path.join(ROOT, "lib"))):
        if not f.endswith(".aa"): continue
        for line in open(os.path.join(ROOT, "lib", f), encoding="utf-8", errors="replace"):
            m = re.match(r"^:(__[A-Z0-9_]+)\s+#\s*(.*)$", line)
            if m and m.group(1) not in docs: docs[m.group(1)] = (f, m.group(2).strip())
    return docs


SYMBOL_MACROS = {"W": "PUTC", "Y": "PUTN", "?": "GETC", "I": "IN", "+": "INC", "-": "DEC", "=": "NE", "/": "GE", "^": "LE",
                 "&": "NIP", "`": "TUCK", "[": "DDUP", "]": "DDROP", "(": "ZERO", ")": "ONE", "|": "MAX", ";": "MIN",
                 ".": "ABS", ",": "DEPTH", "$": "RAND", "Q": "QUIT"}


def gen_macros():
    sym = {v: k for k, v in SYMBOL_MACROS.items()}
    ali = {}
    for a, t in C.MACRO_ALIASES.items(): ali.setdefault(t, []).append(a)
    rows = []
    for name, body in C.MACROS.items():
        if "__" in body: continue
        rows.append(f'<tr><td class="m">{f"<code>{esc(sym[name])}</code>" if name in sym else ""}</td><td class="m"><b>{name}</b>'
                    f'{"<br><small>also " + ", ".join(ali[name]) + "</small>" if name in ali else ""}</td><td class="m">{esc(body)}</td></tr>')
    return ('<div class="tbl"><table><thead><tr><th>sym</th><th>name</th><th>expands to</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def gen_stdlib():
    docs = lib_docs()
    sym = {v: k for k, v in SYMBOL_MACROS.items()}
    ali = {}
    for a, t in C.MACRO_ALIASES.items(): ali.setdefault(t, []).append(a)
    rows = []
    for name, body in C.MACROS.items():
        m = re.match(r"^(__[A-Z0-9_]+) ([CF])$", body)
        if not m and name != "CR": continue
        target = m.group(1) if m else "__PUTC"
        f, d = docs.get(target, ("", ""))
        if name == "CR": d = "(--)  print a newline (K 10 PUTC)"
        if name == "ARGV": d = "(-- addr)  the rest of the command line, for a disk program"
        stack, _, what = d.partition(")")
        stack = (stack + ")") if stack.startswith("(") else ""
        what = what.strip() if stack else d
        rows.append(f'<tr><td class="m">{f"<code>{esc(sym[name])}</code>" if name in sym else ""}</td>'
                    f'<td class="m"><b>{name}</b>{"<br><small>also " + ", ".join(ali[name]) + "</small>" if name in ali else ""}</td>'
                    f'<td class="m">{esc(stack)}</td><td>{esc(what)}</td><td class="m"><small>{esc(target)}<br>lib/{esc(f)}</small></td></tr>')
    return ('<div class="tbl"><table><thead><tr><th>sym</th><th>name</th><th>stack</th><th>what it does</th><th>routine</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def gen_constants():
    rows = "".join(f'<tr><td class="m"><b>{esc(k)}</b></td><td class="n">{v:#x}</td><td class="n">{v:,}</td></tr>'
                   for k, v in C.PREDEFINED.items())
    return ('<div class="tbl"><table><thead><tr><th>constant</th><th>hex</th><th>decimal</th></tr></thead><tbody>' + rows + "</tbody></table></div>")


def gen_api():
    docs = lib_docs()
    rows = []
    for i, n in enumerate(C.API_NAMES):
        f, d = docs.get(n, ("", ""))
        rows.append(f'<tr><td class="n">{i}</td><td class="n">{C.PREDEFINED["API_TABLE"] + 8 * i:#x}</td><td class="m"><b>{n}</b></td>'
                    f'<td class="m ww">{esc(d)}</td><td class="m"><small>{("lib/" + f) if f else ""}</small></td></tr>')
    return ('<div class="tbl"><table><thead><tr><th>slot</th><th>address</th><th>routine</th><th>stack / what</th><th>file</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


# the command-line reference: what each command is for, written here; the
# options come from CATG64.py --help, and the check below keeps the command
# list equal to the parser's.
COMMANDS = [
    ("build", "build SOURCE -o IMAGE [--floppy] [--no-pad]",
     "Compile a program (a <code>.aa</code> source or a packed genome) with the runtime into a bootable disk image. "
     "<code>examples/kernel.aa</code> also gets the built-in programs (shell, dnakit, life, paint, hexeditor, netkit). "
     "The image is a hard disk padded to whole MB; <code>--floppy</code> makes a 1.44 MB floppy instead. "
     "It prints how much of the 16 MB program limit is used.",
     ["python3 CATG64.py build examples/kernel.aa -o os.img", "python3 CATG64.py build examples/hello.aa -o hello.img"]),
    ("vbox", "vbox IMAGE [--disk DISK] [--name NAME] [--headless] [--serial FILE] [--memory MB] [--no-net] [--no-start] [--fresh] [--disk-size MB]",
     "Create (or update) a VirtualBox VM for the image and start it: Other/Unknown 64-bit, 256 MB, an E1000 card on NAT, a PS/2 mouse. "
     "<code>--disk</code> attaches a data disk made by <code>disk</code>, converting it to a <code>.vdi</code> the first time and keeping that "
     ".vdi afterwards, so what the OS saves survives restarts. <code>--fresh</code> starts that disk over from the image; "
     "<code>--disk-size</code> grows it, keeping every file. The VM is called <code>CATG64</code> unless <code>--name</code> says otherwise.",
     ["python3 CATG64.py vbox os.img --disk apps.img", "python3 CATG64.py vbox hw.img --serial hw.log --headless --name CATG64-test"]),
    ("run", "run SOURCE [--disk DISK] [--timer N] [--screen] [--trace] [--max-steps N] [--gene]",
     "Run a program in the built-in x86-64 emulator, with COM1 wired to your terminal. A source, a packed genome or any DNA "
     "(as a gene, sandboxed) runs. <code>--timer N</code> delivers IRQ0 every N steps, <code>--disk</code> gives the emulator an ATA disk "
     "(writes stay in memory), <code>--screen</code> prints the VGA text screen at the end, <code>--trace</code> prints every opcode.",
     ["python3 CATG64.py run examples/hello.aa", "python3 CATG64.py run examples/kernel.aa --timer 5000",
      "python3 CATG64.py run examples/dna/small/human-insulin.fa"]),
    ("disk", "disk [FILES...] -o IMAGE [--src] [--no-dna] [--disk-size MB]",
     "Make a CATG64FS data disk. <code>.aa</code> files are built as disk programs (linked at <code>APP_BASE</code>); folders are copied "
     "with their files; other files go on as they are. <code>--src</code> puts each source next to its program. Every disk gets the 96 "
     "real genes in <code>/dna</code> unless <code>--no-dna</code>. The default size is 256 MB, at most 4096.",
     ["python3 CATG64.py disk examples/apps/*.aa examples/apps/readme.txt examples/orbit.aa -o apps.img",
      "python3 CATG64.py disk --src examples/apps examples/src -o disk.img"]),
    ("pull", "pull IMAGE [PATHS...] -o FOLDER",
     "Copy files back out of a CATG64FS disk: from the VM's <code>.vdi</code> next to the image if there is one, else from the raw image. "
     "Shut the VM down first so its writes are on the disk. The stock genes in <code>/dna</code> are skipped unless changed.",
     ["python3 CATG64.py pull apps.img -o saved", "python3 CATG64.py pull apps.img notes.txt work -o saved"]),
    ("port", "port GATC-FILES... -o FOLDER",
     "Translate programs written for the older GATC/GATC64 machine into CATG64 source (cell memory becomes real memory). "
     "The built-in programs in <code>gatc/</code> were made this way.",
     ["python3 CATG64.py port ../GATC/*.aa -o gatc"]),
    ("compile", "compile SOURCE -o OUT.fa [--app] [--bin]",
     "Write the program as DNA: a packed genome where every opcode is its own codon (<code>ATG</code> + length + codons + <code>TAA</code>). "
     "An image built from the genome is byte-identical to one built from the source. <code>--app</code> links it as a disk program; "
     "<code>--bin</code> writes flat machine code instead.",
     ["python3 CATG64.py compile examples/hello.aa -o hello.fa"]),
    ("disasm", "disasm SOURCE|GENOME [--app]",
     "List the program opcode by opcode: address, codon, opcode, value, with labels.",
     ["python3 CATG64.py disasm examples/hello.aa"]),
    ("translate", "translate DNA",
     "Read DNA as code: a packed genome as its opcodes with addresses, any other DNA codon by codon, as gene mode reads it.",
     ["python3 CATG64.py translate hello.fa", "python3 CATG64.py translate examples/dna/small/human-insulin.fa"]),
    ("opcodes", "opcodes", "Print the opcode table: symbol, name, byte, codon, template size and stack effect.", ["python3 CATG64.py opcodes"]),
    ("selftest", "selftest",
     "Check the tables, a genome round trip, that every template and the runtime match their assembly (with nasm, if installed), "
     "and that the OS assembler's tables match CATG64.py.", ["python3 CATG64.py selftest"]),
    ("help", "help", "The banner and the usage.", ["python3 CATG64.py help"]),
    ("version", "version", "The version.", ["python3 CATG64.py version"]),
]


def cli_choices():
    src = open(os.path.join(ROOT, "CATG64.py"), encoding="utf-8").read()
    m = re.search(r'choices=\[([^\]]+)\]', src)
    return re.findall(r'"([a-z]+)"', m.group(1))


def cli_options():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "CATG64.py"), "--help"], capture_output=True, text=True, cwd=ROOT).stdout
    body = out.split("options:", 1)[1].split("\n\n")[0]
    opts, cur = [], None
    for line in body.splitlines():
        m = re.match(r"^  (-\S.*?)(?:\s{2,}(.*))?$", line)
        if m: cur = [m.group(1), m.group(2) or ""]; opts.append(cur)
        elif cur and line.strip(): cur[1] = (cur[1] + " " + line.strip()).strip()
    return opts


def gen_cli():
    h = ""
    for name, usage, what, ex in COMMANDS:
        h += (f'<h3 id="cmd-{name}">{name}</h3><p><code>python3 CATG64.py {esc(usage)}</code></p><p>{what}</p>'
              + term("\n".join("$ " + e for e in ex), "sh", "example"))
    return h


def gen_options():
    rows = "".join(f'<tr><td class="m"><b>{esc(o)}</b></td><td>{esc(d) or "<small>(see the commands above)</small>"}</td></tr>' for o, d in cli_options())
    return '<div class="tbl"><table><thead><tr><th>option</th><th>what it does</th></tr></thead><tbody>' + rows + "</tbody></table></div>"


def gen_stats():
    n_dna = sum(len([f for f in fs if f.endswith(".fa")]) for _, _, fs in os.walk(C.DNA_DIR))
    tests = len([f for f in os.listdir(os.path.join(ROOT, "tests")) if re.search(r"test\.(py|js|aa)$", f)])
    lines = sum(1 for f in ["CATG64.py", "runtime.asm"] for _ in open(os.path.join(ROOT, f), encoding="utf-8", errors="replace"))
    lib = sum(1 for f in os.listdir(os.path.join(ROOT, "lib")) if f.endswith(".aa") for _ in open(os.path.join(ROOT, "lib", f), encoding="utf-8", errors="replace"))
    cells = [(len(C.OPDEF), "opcodes"), (len(C.CODON_TO_OP), "codons"), (n_dna, "real genes"), (len(C.API_NAMES), "kernel API slots"),
             (f"{lines:,}", "lines: compiler + runtime"), (f"{lib:,}", "lines of CATG64 in lib/"), (tests, "test programs")]
    return '<div class="stats">' + "".join(f"<div><b>{v}</b><span>{esc(k)}</span></div>" for v, k in cells) + "</div>"


GEN = {"opcodes": gen_opcodes, "codongrid": gen_codongrid, "macros": gen_macros, "stdlib": gen_stdlib, "constants": gen_constants,
       "api": gen_api, "cli": gen_cli, "options": gen_options, "stats": gen_stats}


# ---------------------------------------------------------------- pages

def read_chapters():
    chs = []
    for f in sorted(os.listdir(CHAP)):
        if not f.endswith(".html"): continue
        src = open(os.path.join(CHAP, f), encoding="utf-8").read()
        m = re.match(r"\s*<!--(.*?)-->", src, re.S)
        meta = dict(re.findall(r"^\s*(\w+):\s*(.*?)\s*$", m.group(1), re.M)) if m else {}
        num, slug = f[:-5].split("-", 1)
        chs.append({"file": f, "num": int(num), "slug": "index" if slug == "cover" else slug, "body": src[m.end():] if m else src,
                    "title": meta.get("title", slug), "kicker": meta.get("kicker", ""), "lede": meta.get("lede", ""),
                    "short": meta.get("short", meta.get("title", slug)), "wide": meta.get("wide") == "yes"})
    return chs


def expand(body, ch, chs, used_imgs, errors):
    slugs = {c["slug"] for c in chs}

    figs = [0]

    def shot(m):
        figs[0] += 1
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        names = attrs["name"].split(",")
        cap = m.group(2).strip()
        alt = strip_tags(cap)
        if not alt: errors.append(f"{ch['file']}: screenshot {attrs['name']} has no caption (alt text)")
        cls = attrs.get("class", "")
        frames = ""
        for n in names:
            n = n.strip()
            used_imgs.add(n + ".webp")
            if not os.path.exists(os.path.join(MAN, "img", n + ".webp")): errors.append(f"{ch['file']}: no image manual/img/{n}.webp")
            frames += f'<div class="frame"><img src="img/{n}.webp" alt="{esc(alt)}" loading="lazy" decoding="async"></div>'
        fig = f"FIG {ch['num']}.{figs[0]}"
        return f'<figure class="shot {cls}">{frames}<figcaption><b>{esc(fig)}</b> {cap}</figcaption></figure>'

    body = re.sub(r"<shot\s+([^>]*)>(.*?)</shot>", shot, body, flags=re.S)
    body = re.sub(r'<term(?:\s+lang="([^"]*)")?(?:\s+lab="([^"]*)")?>(.*?)</term>',
                  lambda m: term(html.unescape(m.group(3)), m.group(1) or "", m.group(2) or ""), body, flags=re.S)

    def gen(m):
        n = m.group(1)
        if n not in GEN: errors.append(f"{ch['file']}: unknown <gen name={n}>"); return ""
        return GEN[n]()
    body = re.sub(r'<gen name="(\w+)"\s*/>', gen, body)

    def link(m):
        target, frag = m.group(1), m.group(2) or ""
        if target not in slugs: errors.append(f"{ch['file']}: link to unknown chapter @{target}")
        return f'href="{target}.html{frag}"'
    body = re.sub(r'href="@([\w-]+)(#[^"]*)?"', link, body)

    # ids and anchor links on h2/h3; the section list for the sidebar
    seen, toc = set(), []

    def head(m):
        lvl, attrs, inner = m.group(1), m.group(2), m.group(3)
        idm = re.search(r'id="([^"]+)"', attrs)
        hid = idm.group(1) if idm else slugify(inner)
        base, k = hid, 2
        while hid in seen: hid = f"{base}-{k}"; k += 1
        seen.add(hid)
        if lvl == "2": toc.append((hid, strip_tags(inner)))
        attrs = re.sub(r'\s*id="[^"]*"', "", attrs)
        return f'<h{lvl} id="{hid}"{attrs}>{inner}<a class="hl" href="#{hid}" aria-label="Link to this section">#</a></h{lvl}>'
    body = re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", head, body, flags=re.S)
    return body, toc


def page(ch, chs, body, toc):
    i = chs.index(ch)
    prev, nxt = (chs[i - 1] if i > 0 else None), (chs[i + 1] if i + 1 < len(chs) else None)
    nav = ""
    for c in chs:
        cur = c is ch
        n = "◆" if c["slug"] == "index" else f'{c["num"]:02d}'
        nav += f'<li><a class="ch{" cur" if cur else ""}" href="{c["slug"]}.html"{" aria-current=page" if cur else ""}><span class="n">{n}</span>{esc(c["short"])}</a>'
        if cur and toc and c["slug"] != "index":
            nav += '<ul class="toc">' + "".join(f'<li><a href="#{h}">{esc(t)}</a></li>' for h, t in toc) + "</ul>"
        nav += "</li>"
    if ch["slug"] == "index":
        head = ""
    else:
        head = (f'<header class="chead"><div class="kicker">Chapter {ch["num"]:02d} <span>//</span> {esc(ch["kicker"])}</div>'
                f'<h1 class="glitch" data-text="{esc(ch["title"])}">{esc(ch["title"])}</h1>'
                + (f'<p class="lede">{ch["lede"]}</p>' if ch["lede"] else "") + "</header>")
    pn = '<div class="pn">'
    if prev: pn += f'<a href="{prev["slug"]}.html"><small>← previous</small><b>{esc(prev["title"])}</b></a>'
    if nxt: pn += f'<a class="nx" href="{nxt["slug"]}.html"><small>next →</small><b>{esc(nxt["title"])}</b></a>'
    pn += "</div>"
    title = "CATG64 manual" if ch["slug"] == "index" else f'{ch["title"]} · CATG64 manual'
    desc = strip_tags(ch["lede"]) or "The CATG64 manual: a language of 64 codons that compiles to real x86-64 and boots in VirtualBox."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#06070c">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%2306070c'/%3E%3Ctext x='6' y='46' font-family='monospace' font-weight='900' font-size='40' fill='%23ff3d8b'%3EC%3C/text%3E%3Ctext x='30' y='46' font-family='monospace' font-weight='900' font-size='40' fill='%2327e6ff'%3EA%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="assets/manual.css">
<script>try{{var f=localStorage.getItem("catg-man-fx");if(f==="off"||(f===null&&matchMedia("(prefers-reduced-motion: reduce)").matches))document.documentElement.classList.add("nofx")}}catch(e){{}}</script>
</head>
<body>
<header class="top">
  <button id="menuBtn" type="button" aria-label="Chapters">☰</button>
  <a class="brand" href="index.html"><span class="c">C</span><span class="a">A</span><span class="t">T</span><span class="g">G</span>64<small>manual</small></a>
  <span class="sp"></span>
  <div class="search"><input id="q" type="search" placeholder="search…" aria-label="Search the manual" autocomplete="off" data-index="search.json"><kbd>/</kbd><div id="results" role="listbox"></div></div>
  <a class="tl hide-s" href="CATG64-manual.pdf">PDF ↓</a>
  <a class="tl hide-s" href="../">playground ↗</a>
  <a class="tl hide-s" href="{REPO}">source ↗</a>
  <button id="fxBtn" type="button" title="Scanlines and glitch effects">FX: on</button>
</header>
<div class="wrap">
<nav class="side" aria-label="Chapters">
  <h4>// chapters</h4>
  <ol>{nav}</ol>
  <div class="foot">CATG64 {esc(C.__dict__.get("VERSION", ""))}<br><a href="../">open the playground</a><br><a href="{REPO}">github.com/23x41/CATG64</a></div>
</nav>
<main>
<article class="chapter{" wide" if ch["wide"] else ""}">
{head}
{body}
{pn}
<p class="colophon">CATG64 manual · built from <code>manual/</code> by <code>tools/mkmanual.py</code> · tables generated from <code>CATG64.py</code></p>
</article>
</main>
</div>
<div id="lb" role="dialog" aria-modal="true" aria-label="Screenshot"><button type="button">✕ close</button><img alt=""><p></p></div>
<script src="assets/manual.js"></script>
</body>
</html>
"""


def sections(ch, body):
    """search entries: one per h2/h3 section"""
    parts = re.split(r'(<h[23] id="[^"]+"[^>]*>.*?</h[23]>)', body, flags=re.S)
    out, cur_id, cur_h = [], "", ch["title"]
    buf = parts[0]
    def flush():
        t = strip_tags(re.sub(r'<div class="term">.*?<pre>', " ", buf, flags=re.S))
        if t or cur_id:
            out.append({"u": f'{ch["slug"]}.html' + (f"#{cur_id}" if cur_id else ""), "h": cur_h.replace("#", "").strip(),
                        "c": ch["title"] if ch["slug"] != "index" else "Manual", "t": t[:1500]})
    for k in range(1, len(parts), 2):
        flush()
        m = re.match(r'<h[23] id="([^"]+)"[^>]*>(.*?)</h[23]>', parts[k], re.S)
        cur_id, cur_h = m.group(1), strip_tags(m.group(2))
        buf = parts[k + 1]
    flush()
    return out


def check(out, used_imgs, errors):
    files = {}
    for f in os.listdir(out):
        if f.endswith(".html"): files[f] = open(os.path.join(out, f), encoding="utf-8").read()
    ids = {f: set(re.findall(r'\sid="([^"]+)"', s)) for f, s in files.items()}
    for f, s in files.items():
        for dup in {i for i in re.findall(r'\sid="([^"]+)"', s) if re.findall(rf'\sid="{re.escape(i)}"', s).__len__() > 1}:
            errors.append(f"{f}: duplicate id {dup}")
        for attr, url in re.findall(r'\s(href|src)="([^"]*)"', s):
            if re.match(r"^(https?:|mailto:|data:)", url): continue
            if url.startswith("../"): continue      # the playground, next door
            path, _, frag = url.partition("#")
            target = path or f
            if not os.path.exists(os.path.join(out, target)): errors.append(f"{f}: broken {attr} {url}"); continue
            if frag and target.endswith(".html") and frag not in ids.get(target, set()): errors.append(f"{f}: no anchor #{frag} in {target}")
        for img in re.findall(r"<img\b[^>]*>", s):
            if not re.search(r'\salt="[^"]+"', img) and 'id="lb"' not in s[max(0, s.find(img) - 80):s.find(img)]:
                if "lb" not in img and "<img alt=\"\">" not in img: errors.append(f"{f}: image without alt text: {img[:80]}")
    for f in os.listdir(os.path.join(MAN, "img")):
        if f not in used_imgs: errors.append(f"manual/img/{f} is not used by any chapter")
    want, have = set(cli_choices()), {c[0] for c in COMMANDS}
    if want != have: errors.append(f"command reference out of date: CATG64.py has {sorted(want - have)} undocumented, manual has {sorted(have - want)} extra")
    if len(C.OPDEF) != 64 or len(set(C.CODON_TO_OP)) != 64: errors.append("expected 64 opcodes on 64 codons")


def build(out):
    errors, used = [], set()
    chs = read_chapters()
    if os.path.exists(out): shutil.rmtree(out)
    os.makedirs(out)
    shutil.copytree(os.path.join(MAN, "assets"), os.path.join(out, "assets"))
    shutil.copytree(os.path.join(MAN, "img"), os.path.join(out, "img"))
    shutil.copy(os.path.join(MAN, "CATG64-manual.pdf"), out)     # the whole manual as one PDF
    index = []
    for ch in chs:
        body, toc = expand(ch["body"], ch, chs, used, errors)
        open(os.path.join(out, ch["slug"] + ".html"), "w", encoding="utf-8").write(page(ch, chs, body, toc))
        index += sections(ch, body)
    json.dump(index, open(os.path.join(out, "search.json"), "w", encoding="utf-8"), separators=(",", ":"))
    check(out, used, errors)
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(out) for f in fs)
    return chs, index, size, errors


def main():
    args = sys.argv[1:]
    if "--check" in args:
        with tempfile.TemporaryDirectory() as d:
            chs, index, size, errors = build(os.path.join(d, "manual"))
    else:
        out = args[args.index("-o") + 1] if "-o" in args else os.path.join(ROOT, "playground", "site", "manual")
        chs, index, size, errors = build(out)
        print(f"wrote {out}: {len(chs)} pages, {len(index)} sections, {size // 1024} KB")
    for e in errors: print("manual:", e)
    if errors: sys.exit(1)
    if "--check" in args: print(f"manual ok: {len(chs)} pages, {len(index)} sections, links, anchors and images all resolve")


if __name__ == "__main__":
    main()
