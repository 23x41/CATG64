#!/usr/bin/env python3
"""Build the whole manual as one PDF: MANUALS/CATG64-manual.pdf

    python3 tools/mkpdf.py
    python3 tools/mkpdf.py --check      # is the committed PDF up to date with manual/?

tools/mkmanual.py copies MANUALS/CATG64-manual.pdf into the site but does not make
it, so after editing a chapter the PDF drifts until this is run.  --check says so
without building, which is what CI uses.

How it works: build the manual into a temporary folder, add a print stylesheet to
every page (the screen layout is a two-column grid with a fixed top bar and a
sidebar, none of which belong on paper), print each chapter with headless Chromium,
then stitch the per-chapter PDFs together with one outline entry each so the
reader's sidebar lists the chapters.

Printing goes through the DevTools protocol rather than `chromium --print-to-pdf`,
because the running footer ("CATG64 MANUAL // DNA 3") needs printToPDF's
footerTemplate, which the command line cannot set.  The footer paints its own dark
background, since Chromium draws header and footer in the paper margin, outside
anything the page itself covers.

Two traps, both of which print a blank sheet and say nothing about it: Chromium
will not load a `file://` page here, so the pages are served over a local HTTP
server; and that server has to be threaded, because a page asks for its stylesheet,
script and a dozen screenshots at once.
"""
import functools, hashlib, http.server, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mkmanual  # noqa: E402

PDF = os.path.join(ROOT, "MANUALS", "CATG64-manual.pdf")
STAMP = os.path.join(ROOT, "manual", "CATG64-manual.pdf.sources")
CHROME = next((p for p in ("/usr/bin/chromium", "/usr/bin/chromium-browser",
                           "/usr/bin/google-chrome", "/snap/bin/chromium")
               if os.path.exists(p)), None)

# What the manual looks like on paper.  Backgrounds have to be asked for twice
# (print-color-adjust) or Chromium drops them and the dark theme prints as grey
# text on white.
class Chrome:
    """Headless Chromium over the DevTools protocol, just enough to print."""

    def __init__(self, profile):
        self.proc = subprocess.Popen(
            [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
             "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = os.path.join(profile, "DevToolsActivePort")
        for _ in range(300):                       # it writes the port once it is listening
            if os.path.exists(port_file):
                first = open(port_file).read().split("\n")[0].strip()
                if first.isdigit(): self.port = int(first); break
            time.sleep(0.1)
        else:
            self.proc.kill(); raise SystemExit("mkpdf: chromium did not start")
        from websockets.sync.client import connect
        ws_url = json.load(urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}/json/version", timeout=20))["webSocketDebuggerUrl"]
        self.ws = connect(ws_url, max_size=256 * 1024 * 1024, open_timeout=30)
        self.n = 0
        tgt = self.send("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.sid = self.send("Target.attachToTarget", {"targetId": tgt, "flatten": True})["sessionId"]
        self.send("Page.enable")

    def send(self, method, params=None, sid=None):
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if sid or getattr(self, "sid", None): msg["sessionId"] = sid or self.sid
        if method.startswith("Target."): msg.pop("sessionId", None)
        self.ws.send(json.dumps(msg))
        while True:
            d = json.loads(self.ws.recv(timeout=300))
            if d.get("id") == self.n:
                if "error" in d: raise SystemExit(f"mkpdf: {method} failed: {d['error']}")
                return d.get("result", {})

    def load(self, url):
        self.send("Page.navigate", {"url": url})
        deadline = time.time() + 120
        while time.time() < deadline:              # wait for the load event
            d = json.loads(self.ws.recv(timeout=120))
            if d.get("method") == "Page.loadEventFired": break
        time.sleep(1.0)                            # let fonts and images settle

    def pdf(self, footer):
        import base64
        r = self.send("Page.printToPDF", {
            "printBackground": True, "preferCSSPageSize": False,
            "paperWidth": 8.27, "paperHeight": 11.69,          # A4
            "marginTop": 0, "marginLeft": 0, "marginRight": 0, "marginBottom": 0.42,
            "displayHeaderFooter": True, "headerTemplate": "<div></div>",
            "footerTemplate": footer, "transferMode": "ReturnAsBase64"})
        return base64.b64decode(r["data"])

    def close(self):
        try: self.ws.close()
        except Exception: pass
        self.proc.kill(); self.proc.wait(timeout=30)


class Quiet(http.server.SimpleHTTPRequestHandler):
    """The build's own web server: Chromium needs http, not file://, and it opens
    several connections at once for a page's images, so this has to be threaded."""
    def log_message(self, *a): pass


PRINT_CSS = """
html, body { background: #06070c !important; }
* { print-color-adjust: exact !important; -webkit-print-color-adjust: exact !important; }
body { padding: 0 !important; }
body::after, body::before { display: none !important; }   /* scanlines and glitch */
.top, .side, .pn, #lb, #results { display: none !important; }
.wrap { display: block !important; }
main { padding: 14mm 15mm !important; min-width: 0 !important; }
.chapter, .chapter.wide { max-width: none !important; }
/* long lines must wrap: a printed page cannot be scrolled sideways */
pre, pre code, .term pre, .term pre code { white-space: pre-wrap !important; word-break: break-word !important; overflow: visible !important; }
.tbl, .tbl table { overflow: visible !important; width: 100% !important; }
table { font-size: 11px !important; }
td, th { word-break: break-word !important; }
img { max-width: 100% !important; height: auto !important; }
/* keep a table row and a heading with what belongs to them.  Not .shot: a tall
   screenshot plus its caption will not fit beside anything, and forcing the pair
   onto one sheet leaves the page before it empty.  manual.css already avoids
   breaking inside figure, .term and table. */
tr { break-inside: avoid; page-break-inside: avoid; }
/* manual.css avoids breaking inside a figure, which is right on paper until the
   figure is a full-width screenshot with a caption: then it cannot share a sheet
   with anything and leaves the page before it blank.  Let those flow. */
figure, .shot { break-inside: auto !important; page-break-inside: auto !important; }
figure img, .shot img { break-inside: avoid; page-break-inside: avoid; }
h1, h2, h3, h4 { break-after: avoid; page-break-after: avoid; }
h2 { break-before: auto; }
a { text-decoration: none !important; }

/* manual.css has its own @media print block that turns everything light for paper:
   it redefines --ink and friends to near-black and sets body to #fff.  This PDF
   keeps the dark theme the site uses, so put the variables back first -- without
   this every rule below that says var(--ink) resolves to #111 and prints invisibly
   on the dark page. */
@media print {
  :root { --ink: #d9e1ee !important; --ink2: #aab4c8 !important; --mute: #7a849c !important;
          --line: #1f2640 !important; --line2: #2b3560 !important; }
  body { background: #06070c !important; color: #d9e1ee !important; font-size: 10.5pt !important; }
  .chead, .hero { border: 1px solid var(--line2) !important; }
  h1.glitch, .hero h1, .hero h1 *,
  article h2, article h3, article h4, th, .chead .kicker, .chead .lede,
  article b, article strong, .stats b, .card b, figcaption, figcaption b, td,
  dl.gloss dt { color: var(--ink) !important; }
  .hero h1, h1.glitch { color: #fff !important; }
  article h2 { color: var(--T) !important; }
  article h3, article h4 { color: var(--C) !important; }
  .b-A { color: var(--A) !important; } .b-C { color: var(--C) !important; }
  .b-G { color: var(--G) !important; } .b-T { color: var(--T) !important; }
  code { color: var(--A) !important; background: rgba(61, 255, 158, .07) !important;
         border-color: rgba(61, 255, 158, .14) !important; }
  /* Terminals, after the rule above and in this order on purpose.  manual.css's
     print block paints `.term pre *` #111, which is black on black here, and the
     `code` rule above would otherwise give every line inside a terminal the green
     pill that inline code gets. */
  .term { background: #05060a !important; border-color: var(--line2) !important; }
  .term pre, .term pre * { color: #cfe9dd !important; }
  .term code, .term pre code { background: none !important; border: 0 !important;
                               padding: 0 !important; color: inherit !important; }
  .term pre .c { color: #6b7894 !important; } .term pre .p { color: var(--A) !important; }
  .term pre .s { color: var(--G) !important; } .term pre .k { color: var(--C) !important; }
  .term .bar, .term .bar * { color: var(--ink2) !important; }
  a, a code { color: var(--C) !important; }
  article a[href^="http"]::after { content: "" !important; }   /* no inline URLs */
  ol.steps > li::before { background: var(--T) !important; color: #06070c !important; }
  .call, .tbl, .card, .stats div, figure.shot .frame { background: none !important; }
  .chapter + .chapter { break-before: page; }
}
"""

FOOTER = """
<style>
  #f { -webkit-print-color-adjust: exact; print-color-adjust: exact;
       width: 100%; height: 100%; margin: 0; background: #06070c;
       font: 7px "DejaVu Sans Mono", monospace; color: #6b7894;
       letter-spacing: .12em; text-transform: uppercase;
       display: flex; align-items: center; padding: 0 15mm; box-sizing: border-box; }
  #f .sp { flex: 1; }
</style>
<div id="f"><span>CATG64 manual // TITLE</span><span class="sp"></span><span class="pageNumber"></span></div>
"""


def sources_hash():
    """A fingerprint of everything the PDF is made of."""
    h = hashlib.sha256()
    man = os.path.join(ROOT, "manual")
    files = []
    for dp, dn, fn in os.walk(man):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in sorted(fn):
            if f.endswith(".pdf") or f.endswith(".pdf.sources"): continue
            files.append(os.path.join(dp, f))
    files.append(os.path.join(ROOT, "tools", "mkmanual.py"))
    files.append(os.path.join(ROOT, "tools", "mkpdf.py"))
    files.append(os.path.join(ROOT, "CATG64.py"))        # the generated tables come from it
    for p in sorted(files):
        h.update(os.path.relpath(p, ROOT).encode())
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()


def for_print(html):
    """Force the no-effects theme, add the print stylesheet, and load every image.

    The screenshots are `loading="lazy"`, which is right for the website and wrong
    here: nothing scrolls in a headless print, so every image below the fold stays
    unloaded and its figure collapses to a caption.  That is a quiet failure -- the
    PDF builds, it is just missing 40-odd screenshots -- so build() counts them.
    """
    html = html.replace('<html lang="en">', '<html lang="en" class="nofx">', 1)
    html = html.replace(' loading="lazy"', "").replace(' decoding="async"', "")
    return html.replace('<link rel="stylesheet" href="assets/manual.css">',
                        '<link rel="stylesheet" href="assets/manual.css">\n'
                        '<link rel="stylesheet" href="assets/print.css">', 1)


def build(verbose=True):
    if not CHROME:
        raise SystemExit("mkpdf: no chromium found (tried /usr/bin/chromium, chromium-browser, google-chrome)")
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        raise SystemExit("mkpdf: needs pypdf (pip install pypdf)")

    with tempfile.TemporaryDirectory() as d:
        site = os.path.join(d, "manual")
        chs, index, size, errors = mkmanual.build(site)
        for e in errors: print("manual:", e)
        if errors: raise SystemExit("mkpdf: the manual does not build")

        open(os.path.join(site, "assets", "print.css"), "w", encoding="utf-8").write(PRINT_CSS)
        for ch in chs:
            p = os.path.join(site, ch["slug"] + ".html")
            with open(p, encoding="utf-8") as fh: html = fh.read()   # read first: opening
            with open(p, "w", encoding="utf-8") as fh:                # "w" truncates
                fh.write(for_print(html))

        handler = functools.partial(Quiet, directory=site)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            port = srv.server_address[1]
            parts, br = [], Chrome(os.path.join(d, "chrome"))
            try:
                for i, ch in enumerate(chs, 1):
                    br.load(f"http://127.0.0.1:{port}/{ch['slug']}.html")
                    out = os.path.join(d, f"{i:02d}-{ch['slug']}.pdf")
                    title = ch["title"].replace("&", "&amp;").replace("<", "&lt;")
                    with open(out, "wb") as fh: fh.write(br.pdf(FOOTER.replace("TITLE", title)))
                    n = len(PdfReader(out).pages)
                    if n < 2 and ch["slug"] != "index":
                        raise SystemExit(f"mkpdf: {ch['slug']} printed as {n} page -- it did not render")
                    parts.append((ch, out))
                    if verbose: print(f"  {i:2}/{len(chs)}  {ch['slug']:<14} {n:3} pages")
            finally:
                br.close()
            srv.shutdown()

        w = PdfWriter()
        for ch, out in parts:
            first = len(w.pages)
            for page in PdfReader(out).pages: w.add_page(page)
            w.add_outline_item(ch["title"], first)
        w.add_metadata({"/Title": "CATG64 manual", "/Subject": "64 codons, 64 opcodes, real x86-64",
                        "/Creator": "tools/mkpdf.py"})
        with open(PDF, "wb") as fh: w.write(fh)

    shots = len([f for f in os.listdir(os.path.join(ROOT, "manual", "img")) if f.endswith(".webp")])
    drawn = sum(len(list(p.images)) for p in PdfReader(PDF).pages)
    if drawn < shots * 0.8:
        raise SystemExit(f"mkpdf: only {drawn} images in the PDF but manual/img has {shots} "
                         f"-- the screenshots did not load")

    open(STAMP, "w").write(sources_hash() + "\n")
    pages = len(PdfReader(PDF).pages)
    print(f"wrote {os.path.relpath(PDF, ROOT)}: {pages} pages, "
          f"{os.path.getsize(PDF) // 1024 // 1024} MB, {len(parts)} chapters in the outline")
    return pages


def check():
    if not os.path.exists(PDF):
        print("mkpdf: MANUALS/CATG64-manual.pdf is missing; run python3 tools/mkpdf.py"); return 1
    want = sources_hash()
    have = open(STAMP).read().strip() if os.path.exists(STAMP) else ""
    if have == want:
        print("manual PDF is up to date with manual/"); return 0
    print("mkpdf: the manual has changed since the PDF was built.\n"
          "       run: python3 tools/mkpdf.py   (and commit MANUALS/CATG64-manual.pdf)")
    return 1


if __name__ == "__main__":
    sys.exit(check() if "--check" in sys.argv[1:] else (build() and 0))
