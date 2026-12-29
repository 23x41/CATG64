#!/usr/bin/env python3
"""The browser's cookies (lib/cookie.aa).

    python3 tests/cookietest.py

One program on the emulator does a list of jobs, each with the page's address,
a request's address and a text; what they must give is written down here (RFC
6265 and what Chromium does).  The last ones go over the network's HTTP code to a real
web server on 127.0.0.1, which says which cookies arrived: lib/net.aa's TCP is a
stand-in whose bytes this test carries, as in imgnettest.py.
"""
import calendar, http.server, io, os, re, shutil, socket, struct, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import CATG64 as C  # noqa: E402
import emu as E  # noqa: E402

bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


SET, SEND, DOCSET, DOCGET, DATE, SITE, SAVE, RELOAD, PAGE, CLEAR, GET, POST, EMPTY, JS = range(14)
THIRD, TYPED, LINK = 0, 1, 2                            # __CK_WHO
jobs = []                                              # (op, who, post, page, url, text), (check)


def job(op, page="", url="", text="", who=TYPED, post=0, want=None, say=""):
    jobs.append(((op, who, post, page, url, text), want, say))


def put(url, line, page="", who=TYPED): job(SET, page, url, line, who)
def sent(want, url, say, page="", who=TYPED, post=0): job(SEND, page, url, "", who, post, "Cookie: " + want + "\r\n" if want else "", say)
def doc(want, page, say): job(DOCGET, page, want=want, say=say)
def fresh(): job(EMPTY)


A, S = "http://www.example.com/", "https://www.example.com/"
put(A, "a=1"); put(A, "b = two words ; Path=/"); put(A, "nothing"); put(A, "=x"); put(A, 'q="1=2"')
sent('a=1; b=two words; q="1=2"', A, "name=value, spaces around them, = in a value; no name: left out")
put(A, "a=3"); sent('a=3; b=two words; q="1=2"', A, "the same name again: the new value, in its old place")
put(A, "a=; Max-Age=0"); sent('b=two words; q="1=2"', A, "Max-Age=0: gone")
put(A, "b=9; Expires=Thu, 01 Jan 1970 00:00:00 GMT"); sent('q="1=2"', A, "a date long past: gone")
put(A, "m=1; Max-Age=100; Expires=Thu, 01 Jan 1970 00:00:00 GMT"); put(A, "n=1; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=100")
sent('q="1=2"; m=1; n=1', A, "Max-Age wins over Expires")

fresh(); put(A, "h=1"); put(A, "d=2; Domain=example.com"); put(A, "e=3; domain=.EXAMPLE.com"); put(A, "x=4; Domain=other.com"); put(A, "y=5; Domain=com"); put(A, "z=6; Domain=ample.com")
sent("h=1; d=2; e=3", A, "Domain: the site's own name, not another's, not .com")
sent("d=2; e=3", "http://example.com/", "... goes to example.com")
sent("d=2; e=3", "http://a.b.example.com:8080/x", "... and all under it, on any port")
sent("", "http://notexample.com/", "... not to notexample.com")
put("http://shop.co.uk/", "k=1; Domain=co.uk"); put("http://me.github.io/", "g=1; Domain=github.io"); put("http://10.0.2.2/", "i=1; Domain=2.2"); put("http://10.0.2.2/", "j=1")
sent("", "http://shop.co.uk/", "Domain=co.uk: refused"); sent("", "http://me.github.io/", "Domain=github.io: refused")
sent("j=1", "http://10.0.2.2/", "numbers: only that very address")

fresh(); put(A + "shop/cart/add?x=/y/", "p=1"); put(A, "q=2; Path=/shop"); put(A, "r=3; Path=/"); put(A, "s=4; Path=bad")
sent("p=1; q=2; r=3; s=4", A + "shop/cart/list", "Path: the longest first; none given: the folder")
sent("q=2; r=3; s=4", A + "shop?a", "... /shop itself"); sent("r=3; s=4", A + "shopping", "... not /shopping")

fresh(); put(S, "s=1; Secure"); put(A, "t=1; Secure"); put(S, "__Secure-a=1"); put(S, "__Host-b=1; Secure; Path=/"); put(S, "__Host-c=1; Secure; Path=/; Domain=example.com"); put(S, "__Host-d=1; Path=/")
sent("s=1; __Host-b=1", S, "Secure, __Secure-, __Host-: over https"); sent("", A, "... nothing over http")
put(A, "s=stolen"); sent("s=1; __Host-b=1", S, "http cannot replace a Secure one")

fresh(); put(A, "h=1; HttpOnly"); put(A, "v=2"); doc("v=2", A, "document.cookie: without the HttpOnly ones")
job(DOCSET, A, text="h=evil"); job(DOCSET, A, text="w=3; path=/"); job(DOCSET, A, text="o=1; HttpOnly"); sent("h=1; v=2; w=3", A, "a script sets w, cannot touch h or make an HttpOnly one")
job(JS, A, text="document.cookie='j=5; max-age=99'; var s=document.cookie; document.cookie='j=; max-age=0'; console.log(s+'|'+document.cookie)"); sent("h=1; v=2; w=3", A, "a real script, document.cookie = ... and back")
job(DOCSET, "file:page.html", text="f=1"); doc("", "file:page.html", "a page from the disk has none")

fresh(); T = "https://tracker.net/"
put(T, "t=1; SameSite=None; Secure", page=S, who=THIRD); sent("", T, "a picture from another site leaves nothing", who=TYPED)
put(T, "l=1; Secure"); put(T, "s=1; Secure; SameSite=Strict"); put(T, "n=1; Secure; SameSite=None"); put(T, "m=1; SameSite=None")
sent("l=1; s=1; n=1", T, "typed address: all (SameSite=None without Secure: refused)", page=S)
sent("l=1; n=1", T, "a link from another site: not the Strict one", page=S, who=LINK)
sent("n=1", T, "a form posted from another site: only SameSite=None", page=S, who=LINK, post=1)
sent("l=1; s=1; n=1", T, "a form of its own", page="https://www.tracker.net/f", who=LINK, post=1)
sent("", T, "a picture on another site's page: none", page=S, who=THIRD); sent("l=1; s=1; n=1", T, "on its own page: all", page="https://a.tracker.net/", who=THIRD)

for h, w in (("www.example.com", "example.com"), ("a.b.c.example.co.uk", "example.co.uk"), ("example.co.uk", "example.co.uk"), ("localhost", "localhost"), ("t.co", "t.co"), ("a.b.github.io", "b.github.io"),
             ("192.168.1.10", "192.168.1.10"), ("x.y.de", "y.de"), ("www.gov.uk", "www.gov.uk")):
    job(SITE, text=h, want=w, say=f"site of {h}: {w}")
for d in ("Wed, 21 Oct 2026 07:28:00 GMT", "Wednesday, 21-Oct-26 07:28:09 GMT", "Wed Oct  1 07:28:00 2026", "Tue, 29-Feb-2028 23:59:59 GMT", "Sat, 05 Mar 2033 00:00:00 GMT"):
    t = re.sub(r"^\w+,? ", "", d).replace(" GMT", "").replace("-", " ")
    f = "%b %d %H:%M:%S %Y" if t[0].isalpha() else "%d %b %y %H:%M:%S" if " 26 " in t else "%d %b %Y %H:%M:%S"
    job(DATE, text=d, want=str(calendar.timegm(time.strptime(" ".join(t.split()), f))), say="date " + d)
job(DATE, text="soon", want="0", say="date soon: none")

fresh(); put(A, "s=1"); put(S, "k=v=1; Max-Age=5000; Secure; Path=/a; Domain=example.com"); put(A, "o=2; Max-Age=60; HttpOnly")
job(SAVE); job(RELOAD); sent("k=v=1; o=2", S + "a/", "after switching off and on: those with a date, from /cookies.txt"); doc("k=v=1", S + "a", "... HttpOnly still")
job(PAGE, want=lambda t: "Forget them all" in t and "<td>k<td>1 days" in t and "v=1" not in t, say="about:cookies lists them, without the values")
job(CLEAR); job(RELOAD); sent("", S + "a", "forgotten: from the disk too"); job(PAGE, want=lambda t: "There are none" in t, say="about:cookies: none")
for i in range(140): put(f"http://h{i}.net/", f"c={i}")
sent("", "http://h0.net/", "140 cookies: the first are thrown out"); sent("c=139", "http://h139.net/", "... the last are there"); sent("c=12", "http://h12.net/", "... 128 fit")
put(A, "big=" + "x" * 3401); sent("", A, "3401 characters: too long"); put(A, "big=" + "x" * 3400); sent("big=" + "x" * 3400, A, "3400 fit")


# ---- the server ----------------------------------------------------
class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0))); self.do_GET()

    def do_GET(self):
        body = ("cookies: " + self.headers.get("Cookie", "none")).encode()
        self.send_response(302 if self.path == "/login" else 200)
        if self.path == "/login": self.send_header("Location", "/home"); self.send_header("Set-Cookie", "Session=AbC123; HttpOnly; Path=/")
        if self.path == "/two": self.send_header("Set-Cookie", "one=1"); self.send_header("set-cookie", "Two=2; Expires=Wed, 21 Oct 2099 07:28:00 GMT")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
H = f"http://site.test:{PORT}/"
fresh()
def net(want, path, say, op=GET, **k): job(op, k.pop("page", ""), H + path, want="cookies: " + want, say="over the network: " + say, **k)
net("none", "", "the first time"); net("Session=AbC123", "login", "a login's cookie goes along where it leads"); net("Session=AbC123", "two", "and the next time")
net("Session=AbC123; one=1; Two=2", "", "two in one answer"); net("Session=AbC123; one=1; Two=2", "", "a form's POST", op=POST, page=H, who=LINK)
net("none", "", "a picture on another's page", page="http://else.test/", who=THIRD)

# ---- the program ---------------------------------------------------
STUB = """
:__TXB     .zero 65536
:__TXN     .quad 0
:__RXIN    .zero 262144
:__RXINN   .quad 0
:__CONNS   .quad 0
:__N_CANCEL  K 0 R
:__NET_US    K 0 R
:__N_PIP     ! R
:__N_RESOLVE  ! K 0x0100007F K 1 R
:__TCP_CONNECT
  ! ! !
  K 0 __TQ_FIN T K 0 __TQ_RST T K 0 __TQ_RXN T K 0 __RXINN T K 0 __TXN T K 4 __TQ_ST T
  __CONNS F K 1 A __CONNS T K 1 R
:__TCP_SEND
  D { __TXB __TXN F A Z MOVE } __TXN F A __TXN T K 1 R
:__TCP_CLOSE
  K 0 __TQ_ST T R
:__NET_POLL
  __RXINN F N __NP_R *
  __RXIN __TQ_RX __TQ_RXN F A __RXINN F MOVE
  __TQ_RXN F __RXINN F A __TQ_RXN T K 0 __RXINN T
:__NP_R
  R
"""
JOBS, OUT, OSZ = 0x7000000, 0x8000000, 32768
NAMES = "SET SEND DOCSET DOCGET DATE SITE SAVE RELOAD PAGE CLEAR GET POST EMPTY JS".split()
src = "MAIN B\n" + STUB + ":IX .quad 0\n:JP .quad 0\n:DEEP .quad 0\n:OPS .quad " + " ".join("OP_" + n for n in NAMES) + f"""
:JOUT IX F K {OSZ} M K {OUT} A R
:MAIN
  IX F K {len(jobs)} E DONE *
  IX F K 8192 M K {JOBS} A JP T
  K 0 JOUT C STORE8
  JP F K 24 A __BR_URL __FX_SCPY C  JP F K 1048 A __HG_URL __FX_SCPY C
  JP F K 8 A F __CK_WHO T  JP F K 16 A F __HG_POST T
  K 1 __HG_COOK T
  K 777 JP F F K 3 < OPS A F C K 777 E NEXT *
  IX F K 1 A DEEP T H
:NEXT
  IX F K 1 A IX T MAIN B
:DONE
  H
:JTEXT JP F K 2072 A R
:OP_SET
  JTEXT C CK_LINE __FX_SCPY C __HG_URL __CK_OF C __CK_ALLOWED C N OPS_R * K 1 __CK_BYHTTP T __CK_SET B
:OPS_R R
:OP_SEND
  JOUT C __HG_Q T __CK_SEND C K 0 __HG_Q F STORE8 R
:OP_DOCSET JTEXT C __CK_DOCSET B
:OP_DOCGET JOUT C K 16000 __CK_DOCGET B
:OP_DATE JTEXT C __CK_DATE C JOUT C __NK_ITOA B
:OP_SITE JTEXT C __CK_SITE C JOUT C __FX_SCPY B
:OP_SAVE __CK_SAVE B
:OP_RELOAD K 0 __CK_LOADED T K 0 __CK_N T R
:OP_PAGE JOUT C __CK_PAGE B
:OP_CLEAR __CK_CLEAR B
:OP_EMPTY K 0 __CK_N T K 1 __CK_LOADED T R
:OP_JS
  K 0 __BR_PLAIN T __BR_PARSE C __JSD_PAGE C K 1 __JSD_LOADING T
  JTEXT C __JS_SRCCOPY C __JSD_IN C __JS_RUNSRC __JS_PROTECT C N OPJ_1 * __JS_UNCAUGHT C
:OPJ_1
  __JSD_OUT C R
:OP_GET
  JP F K 1048 A JOUT C K 4000 __HTTP_GET C OPG_E B
:OP_POST
  JP F K 1048 A &"a=b" K 3 JOUT C K 4000 __HTTP_POST C
:OPG_E
  K 0 __MAX C JOUT C A K 0 Z STORE8 R
"""
STUBBED = re.findall(r"^:(__[A-Z0-9_]+)", STUB, re.M)
TMP = tempfile.mkdtemp(prefix="cookie-")
KEEP, LIBS = C.LIB_DIR, shutil.copytree(C.LIB_DIR, os.path.join(TMP, "lib"))
text = open(os.path.join(LIBS, "net.aa"), encoding="utf-8").read()
for n in STUBBED: text = re.sub(r"(^|\s):" + n + r"\b", r"\1:__REAL" + n, text)
open(os.path.join(LIBS, "net.aa"), "w", encoding="utf-8").write(text)
C.LIB_DIR = LIBS
C.EMU_MEM = 256 << 20
try: prog = C.assemble(src, "<cookietest>")
finally: shutil.rmtree(TMP); C.LIB_DIR = KEEP
em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO(), disk=E.disk_of("tests/browse/notes.txt"))
_, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
q = lambda n: struct.unpack_from("<q", em.mem, at[n])[0]
def poke(n, v): struct.pack_into("<q", em.mem, at[n], v)


for i, ((op, who, post, page, url, line), _, _) in enumerate(jobs):
    p = JOBS + 8192 * i
    struct.pack_into("<3q", em.mem, p, op, who, post)
    for o, t in ((24, page), (1048, url), (2072, line)): em.mem[p + o:p + o + len(t) + 1] = t.encode() + b"\0"

BR_SRC = int(re.search(r"^\.const BR_SRC\s+(\w+)", open(os.path.join(ROOT, "lib", "browse.aa"), encoding="utf-8").read(), re.M)[1], 0)
page = b"<html><body><p>x</p><script>var a=1</script></body></html>\0"
em.mem[BR_SRC:BR_SRC + len(page)] = page

# ---- run it, carrying the bytes ------------------------------------
sock, conns, done, pending, eof, steps = None, 0, 0, b"", False, 0
while True:
    steps += 1_000_000
    why = em.run(steps)
    if q("__CONNS") != conns:
        if sock: sock.close()
        conns, done, pending, eof = q("__CONNS"), 0, b"", False
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=10); sock.settimeout(0.05)
    if sock:
        n = q("__TXN")
        if n > done: sock.sendall(bytes(em.mem[at["__TXB"] + done:at["__TXB"] + n])); done = n
        try:
            while not eof:
                got = sock.recv(65536); eof = not got; pending += got
        except socket.timeout: pass
        if pending and q("__RXINN") == 0:
            em.mem[at["__RXIN"]:at["__RXIN"] + len(pending)] = pending; poke("__RXINN", len(pending)); pending = b""
        elif eof and q("__RXINN") == 0: poke("__TQ_FIN", 1)
    if not why.startswith("step limit"): break
    if steps > 1_500_000_000: why = "no end in sight"; break
srv.shutdown()
ok(why == "halted" and q("IX") == len(jobs) and not q("DEEP"), f"all {len(jobs)} jobs done ({why}, {q('IX')}, {steps // 1000000} million steps" +
   (f"; job {q('DEEP') - 1} left something on the stack: {jobs[q('DEEP') - 1][0]}" if q("DEEP") else "") + ")")
console = em.out.getvalue().decode("latin-1")
line = console.split("\n")[0]
ok(line == "v=2; w=3; j=5|v=2; w=3", f"document.cookie in a script: {line!r}")
for i, (_, want, say) in enumerate(jobs[:q("IX")]):
    if want is None: continue
    p = OUT + OSZ * i; got = bytes(em.mem[p:em.mem.index(b"\0", p)]).decode("latin-1")
    good = want(got) if callable(want) else got == want
    ok(good, say + ("" if good else f"\n          got  {got[:300]!r}\n          want {want if callable(want) else want[:300]!r}"))
print("failures:", bad)
sys.exit(1 if bad else 0)
