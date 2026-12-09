#!/usr/bin/env python3
"""Checks lib/tls.aa, the TLS 1.3 client, end to end:

    python3 tests/tlstest.py                 # against a server written here
    python3 tests/tlstest.py --live example.com [github.com ...]

The program runs on the emulator with a stand-in for lib/net.aa's TCP:
what it sends lands in a buffer this script reads, and what this script
puts in another buffer arrives as received bytes. On the other side is
a TLS 1.3 server written in pure Python (X25519, ChaCha20-Poly1305,
AES-128-GCM, HKDF, RSA-PSS, ECDSA, from RFC 8446, 7748, 8439, 5869, 8017,
FIPS 197, SP 800-38D and FIPS 186) that serves a test chain in tests/x509/
for test.catg64.example. It can also be told to misbehave. With --live the bytes go to a real server on port 443
instead: the handshake checks a real chain against Mozilla's roots (the
network is needed, and the emulator takes about 5 minutes, so most servers
give up before they answer the request; wget in VirtualBox fetches it).
"""
import base64, hashlib, hmac, io, os, random, socket, struct, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C  # noqa: E402
import mkroots      # noqa: E402

DIR = os.path.join(ROOT, "tests", "x509")
NOW = 20261209010000
bad = 0
rnd = random.Random(8446)


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


def der(name): return open(os.path.join(DIR, name + ".der"), "rb").read()


# ---- the cryptography, in Python -----------------------------------
P = 2 ** 255 - 19
def x25519(k, u):
    k = bytearray(k); k[0] &= 248; k[31] = (k[31] & 127) | 64
    k = int.from_bytes(k, "little"); x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        b = (k >> t) & 1
        if swap ^ b: x2, x3, z2, z3 = x3, x2, z3, z2
        swap = b
        A, B, Cc, D = x2 + z2, x2 - z2, x3 + z3, x3 - z3
        AA, BB, DA, CB = A * A, B * B, D * A, Cc * B
        E = AA - BB
        x3, z3 = (DA + CB) ** 2 % P, x1 * (DA - CB) ** 2 % P
        x2, z2 = AA * BB % P, E * (AA + 121665 * E) % P
    if swap: x2, z2 = x3, z3
    return (x2 * pow(z2, P - 2, P) % P).to_bytes(32, "little")

def rotl(v, n): return ((v << n) | (v >> (32 - n))) & 0xffffffff
def chacha_block(key, nonce, ctr):
    st = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574] + list(struct.unpack("<8I", key)) + \
         [ctr] + list(struct.unpack("<3I", nonce))
    w = st[:]
    def qr(a, b, c, d):
        w[a] = (w[a] + w[b]) & 0xffffffff; w[d] = rotl(w[d] ^ w[a], 16)
        w[c] = (w[c] + w[d]) & 0xffffffff; w[b] = rotl(w[b] ^ w[c], 12)
        w[a] = (w[a] + w[b]) & 0xffffffff; w[d] = rotl(w[d] ^ w[a], 8)
        w[c] = (w[c] + w[d]) & 0xffffffff; w[b] = rotl(w[b] ^ w[c], 7)
    for _ in range(10):
        qr(0, 4, 8, 12); qr(1, 5, 9, 13); qr(2, 6, 10, 14); qr(3, 7, 11, 15)
        qr(0, 5, 10, 15); qr(1, 6, 11, 12); qr(2, 7, 8, 13); qr(3, 4, 9, 14)
    return b"".join(struct.pack("<I", (w[i] + st[i]) & 0xffffffff) for i in range(16))
def chacha20(key, nonce, ctr, data):
    out = bytearray()
    for i in range(0, len(data), 64):
        out += bytes(a ^ b for a, b in zip(data[i:i + 64], chacha_block(key, nonce, ctr + i // 64)))
    return bytes(out)
def poly1305(key, msg):
    r = int.from_bytes(key[:16], "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s, p, a = int.from_bytes(key[16:], "little"), (1 << 130) - 5, 0
    for i in range(0, len(msg), 16):
        a = (a + int.from_bytes(msg[i:i + 16] + b"\x01", "little")) * r % p
    return ((a + s) & ((1 << 128) - 1)).to_bytes(16, "little")
def pad16(b): return bytes(-len(b) % 16)
def seal(key, nonce, aad, pt):
    ct = chacha20(key, nonce, 1, pt)
    mac = aad + pad16(aad) + ct + pad16(ct) + struct.pack("<QQ", len(aad), len(ct))
    return ct + poly1305(chacha_block(key, nonce, 0)[:32], mac)
def opn(key, nonce, aad, ct):
    ct, tag = ct[:-16], ct[-16:]
    mac = aad + pad16(aad) + ct + pad16(ct) + struct.pack("<QQ", len(aad), len(ct))
    if not hmac.compare_digest(poly1305(chacha_block(key, nonce, 0)[:32], mac), tag): return None
    return chacha20(key, nonce, 1, ct)

# AES-128 and GCM, written out from FIPS 197 and SP 800-38D
def _xt(b): return ((b << 1) ^ (0x1B if b & 0x80 else 0)) & 0xff
def _mul(a, b):
    r = 0
    while b:
        if b & 1: r ^= a
        a, b = _xt(a), b >> 1
    return r
SBOX = []
for _x in range(256):
    _inv = next((y for y in range(1, 256) if _mul(_x, y) == 1), 0)
    _s = _inv
    for _i in range(1, 5): _s ^= ((_inv << _i) | (_inv >> (8 - _i))) & 0xff
    SBOX.append(_s ^ 0x63)
def aes_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]; rc = 1
    for i in range(4, 44):
        t = w[i - 1][:]
        if i % 4 == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]; t[0] ^= rc; rc = _xt(rc)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    return [sum(w[4 * r:4 * r + 4], []) for r in range(11)]
def aes_block(rk, blk):
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, 11):
        s = [SBOX[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]          # ShiftRows
        if r < 10:
            m = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                m += [_xt(a[0]) ^ _xt(a[1]) ^ a[1] ^ a[2] ^ a[3], a[0] ^ _xt(a[1]) ^ _xt(a[2]) ^ a[2] ^ a[3],
                      a[0] ^ a[1] ^ _xt(a[2]) ^ _xt(a[3]) ^ a[3], _xt(a[0]) ^ a[0] ^ a[1] ^ a[2] ^ _xt(a[3])]
            s = m
        s = [a ^ b for a, b in zip(s, rk[r])]
    return bytes(s)
def _gmul(x, y):
    z, R = 0, 0xE1 << 120
    for i in range(127, -1, -1):
        if (y >> i) & 1: z ^= x
        x = (x >> 1) ^ (R if x & 1 else 0)
    return z
def _ghash(h, aad, ct):
    x = 0
    for d in (aad, ct, struct.pack(">QQ", len(aad) * 8, len(ct) * 8)):
        for i in range(0, len(d), 16):
            x = _gmul(x ^ int.from_bytes(d[i:i + 16].ljust(16, b"\0"), "big"), h)
    return x
def _gctr(rk, nonce, data):
    return bytes(b ^ aes_block(rk, nonce + struct.pack(">I", 2 + i // 16))[i % 16] for i, b in enumerate(data))
def gcm_seal(key, nonce, aad, pt):
    rk = aes_key(key); h = int.from_bytes(aes_block(rk, bytes(16)), "big")
    ct = _gctr(rk, nonce, pt)
    tag = _ghash(h, aad, ct) ^ int.from_bytes(aes_block(rk, nonce + b"\0\0\0\1"), "big")
    return ct + tag.to_bytes(16, "big")
def gcm_open(key, nonce, aad, ct):
    ct, tag = ct[:-16], ct[-16:]
    rk = aes_key(key); h = int.from_bytes(aes_block(rk, bytes(16)), "big")
    want = _ghash(h, aad, ct) ^ int.from_bytes(aes_block(rk, nonce + b"\0\0\0\1"), "big")
    if want.to_bytes(16, "big") != tag: return None
    return _gctr(rk, nonce, ct)

# ECDSA on P-256 with SHA-256 (FIPS 186-4), signing only
EC_P = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
EC_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
EC_G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
        0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
def _ec_add(a, b):
    if a is None: return b
    if b is None: return a
    if a[0] == b[0] and (a[1] + b[1]) % EC_P == 0: return None
    if a == b: l = 3 * (a[0] * a[0] - 1) * pow(2 * a[1], -1, EC_P)
    else: l = (b[1] - a[1]) * pow(b[0] - a[0], -1, EC_P)
    x = (l * l - a[0] - b[0]) % EC_P
    return x, (l * (a[0] - x) - a[1]) % EC_P
def _ec_mul(k, pt):
    r = None
    for bit in bin(k)[2:]:
        r = _ec_add(r, r)
        if bit == "1": r = _ec_add(r, pt)
    return r
def _der_int(v):
    b = v.to_bytes((v.bit_length() + 8) // 8, "big")
    return b"\x02" + bytes([len(b)]) + b
def ec_private(path):
    """d from a SEC 1 "EC PRIVATE KEY" PEM"""
    d = base64.b64decode("".join(l for l in open(path).read().splitlines() if "-----" not in l))
    _, a, b = mkroots.tlv(d, 0)
    octet = mkroots.children(d, a, b)[1]
    return int.from_bytes(d[octet[2]:octet[3]], "big")
def ecdsa_sign(d, msg):
    e = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = rnd.randrange(1, EC_N)
        r = _ec_mul(k, EC_G)[0] % EC_N
        s = pow(k, -1, EC_N) * (e + r * d) % EC_N
        if r and s:
            body = _der_int(r) + _der_int(s)
            return b"\x30" + bytes([len(body)]) + body

def H(b): return hashlib.sha256(b).digest()
HRR_RANDOM = bytes.fromhex("cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c")
def hkdf_extract(salt, ikm): return hmac.new(salt, ikm, hashlib.sha256).digest()
def hkdf_expand(prk, info, n):
    out, t, i = b"", b"", 1
    while len(out) < n:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest(); out += t; i += 1
    return out[:n]
def expand_label(secret, label, ctx, n):
    lab = b"tls13 " + label
    return hkdf_expand(secret, struct.pack(">H", n) + bytes([len(lab)]) + lab + bytes([len(ctx)]) + ctx, n)
def derive(secret, label, msgs): return expand_label(secret, label, H(msgs), 32)

def rsa_private(path):
    """n, d from a PKCS#8 PEM"""
    d = base64.b64decode("".join(l for l in open(path).read().splitlines() if "-----" not in l))
    _, a, b = mkroots.tlv(d, 0)
    octet = mkroots.children(d, a, b)[2]
    k = d[octet[2]:octet[3]]
    _, a, b = mkroots.tlv(k, 0)
    ints = [int.from_bytes(k[x[2]:x[3]], "big") for x in mkroots.children(k, a, b)]
    return ints[1], ints[3]
def pss_sign(key, msg):
    n, d = key
    mhash = H(msg); embits = n.bit_length() - 1; emlen = (embits + 7) // 8
    salt = bytes(rnd.getrandbits(8) for _ in range(32))
    hh = H(bytes(8) + mhash + salt)
    db = bytes(emlen - 32 - 34) + b"\1" + salt
    mask = b"".join(H(hh + struct.pack(">I", c)) for c in range((len(db) + 31) // 32))[:len(db)]
    mdb = bytearray(a ^ b for a, b in zip(db, mask))
    mdb[0] &= 0xff >> (8 * emlen - embits)
    k = (n.bit_length() + 7) // 8
    return pow(int.from_bytes(bytes(mdb) + hh + b"\xbc", "big"), d, n).to_bytes(k, "big")


# ---- a TLS 1.3 server ----------------------------------------------
def hs(t, body): return bytes([t]) + len(body).to_bytes(3, "big") + body
def ext(t, body): return struct.pack(">HH", t, len(body)) + body

class Server:
    """answers one connection; `fault` makes it misbehave on purpose"""
    def __init__(self, fault=None, chain=("test-leaf", "test-inter"), body=b"hello from the test server\n",
                 suite=0x1303, ec=False, group=0x1d, cookie=b""):
        self.fault, self.chain, self.body, self.suite, self.ec = fault, chain, body, suite, ec
        # group 0x17: P-256 only, asked for with a HelloRetryRequest (with `cookie`, if any)
        self.group, self.cookie, self.hrr_sent, self.ch2_version = group, cookie, False, None
        if ec:
            self.chain = ("test-ecleaf2",)
            self.key = ec_private(os.path.join(DIR, "test-ecleaf2.key"))
        else:
            self.key = rsa_private(os.path.join(DIR, "test-leaf.key"))
        self.inbuf, self.state, self.tr = b"", "hello", b""
        self.got = b""            # what the client sent us as application data
        self.client_finished_ok = None

    def nonce(self, iv, seq): return bytes(a ^ b for a, b in zip(iv, bytes(4) + seq.to_bytes(8, "big")))
    def keys(self, secret):
        n = 16 if self.suite == 0x1301 else 32
        return expand_label(secret, b"key", b"", n), expand_label(secret, b"iv", b"", 12)
    def seal(self, *a): return (gcm_seal if self.suite == 0x1301 else seal)(*a)
    def opn(self, *a): return (gcm_open if self.suite == 0x1301 else opn)(*a)

    def rec(self, ctype, data, pad=0):
        inner = data + bytes([ctype]) + bytes(pad)
        hdr = b"\x17\x03\x03" + struct.pack(">H", len(inner) + 16)
        out = hdr + self.seal(self.wk, self.nonce(self.wiv, self.wseq), hdr, inner)
        self.wseq += 1
        return out

    def feed(self, data):
        """bytes from the client -> bytes back"""
        self.inbuf += data
        out = b""
        while len(self.inbuf) >= 5:
            n = struct.unpack(">H", self.inbuf[3:5])[0]
            if len(self.inbuf) < 5 + n: break
            r, self.inbuf = self.inbuf[:5 + n], self.inbuf[5 + n:]
            out += self.record(r)
        return out

    def record(self, r):
        t, body = r[0], r[5:]
        if t == 20: return b""
        if self.state == "hello":
            assert t == 22 and body[0] == 1, "expected a ClientHello"
            if self.hrr_sent: self.ch2_version = r[1:3]
            return self.hello(body)
        if t == 21: self.state = "closed"; return b""
        pt = self.opn(self.rk, self.nonce(self.riv, self.rseq), r[:5], body)
        self.rseq += 1
        assert pt is not None, "a record from the client did not open"
        pt = pt.rstrip(b"\0"); ctype, pt = pt[-1], pt[:-1]
        if self.state == "finished":
            assert ctype == 22 and pt[0] == 20
            want = hmac.new(expand_label(self.chs, b"finished", b"", 32), H(self.tr), hashlib.sha256).digest()
            self.client_finished_ok = pt[4:] == want
            self.rk, self.riv = self.keys(self.cap); self.rseq = 0
            self.state = "app"
            return b""
        if ctype == 21:
            self.state = "closed"; return b""
        assert ctype == 23
        self.got += pt
        if b"\r\n\r\n" not in self.got: return b""
        resp = b"HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n" % len(self.body) + self.body
        ticket = hs(4, struct.pack(">II", 7200, 1) + b"\x01\x08" + struct.pack(">H", 4) + b"tick" + b"\x00\x00")
        out = self.rec(22, ticket)                        # NewSessionTicket, to be ignored
        out += self.rec(23, resp[:20], pad=7) + self.rec(23, resp[20:])
        out += self.rec(21, b"\x01\x00")
        return out

    def hello(self, ch):
        self.tr = self.tr + ch if self.hrr_sent else ch
        p = 4 + 2
        crandom = ch[p:p + 32]; p += 32
        sid = ch[p + 1:p + 1 + ch[p]]; p += 1 + ch[p]
        n = struct.unpack(">H", ch[p:p + 2])[0]; suites = ch[p + 2:p + 2 + n]; p += 2 + n
        p += 1 + ch[p]
        e = struct.unpack(">H", ch[p:p + 2])[0]; p += 2; end = p + e
        exts = {}
        while p < end:
            t, l = struct.unpack(">HH", ch[p:p + 4]); exts[t] = ch[p + 4:p + 4 + l]; p += 4 + l
        self.sni = exts[0][5:].decode()
        assert self.suite.to_bytes(2, "big") in [suites[i:i + 2] for i in range(0, len(suites), 2)]
        self.sigalgs = exts[13]
        self.groups = exts[10]
        ks = exts[0x33]
        if self.fault == "alert":
            self.state = "closed"; return b"\x15\x03\x03\x00\x02\x02\x28"     # handshake_failure
        if self.group == 0x17 and not self.hrr_sent:
            # RFC 8446 4.1.4: a HelloRetryRequest; the transcript restarts with message_hash
            assert ks[2:4] == b"\x00\x1d" and b"\x00\x17" in [self.groups[i:i + 2] for i in range(2, len(self.groups), 2)]
            self.hrr_sent = True
            hexts = ext(0x2b, b"\x03\x04") + ext(0x33, b"\x00\x17")
            if self.cookie: hexts += ext(0x2c, struct.pack(">H", len(self.cookie)) + self.cookie)
            hrr = hs(2, b"\x03\x03" + HRR_RANDOM + bytes([len(sid)]) + sid + self.suite.to_bytes(2, "big") +
                     b"\x00" + struct.pack(">H", len(hexts)) + hexts)
            self.tr = hs(254, H(ch)) + hrr
            return b"\x16\x03\x03" + struct.pack(">H", len(hrr)) + hrr + b"\x14\x03\x03\x00\x01\x01"
        if self.hrr_sent:
            assert exts.get(0x2c, b"") == (struct.pack(">H", len(self.cookie)) + self.cookie if self.cookie else b""), \
                "the second ClientHello must echo the cookie"
            assert ks[2:4] == b"\x00\x17" and ks[4:6] == b"\x00\x41" and ks[6] == 4, "a P-256 key share"
            cpt = (int.from_bytes(ks[7:39], "big"), int.from_bytes(ks[39:71], "big"))
            d = rnd.randrange(1, EC_N); sx, sy = _ec_mul(d, EC_G)
            spub = b"\x04" + sx.to_bytes(32, "big") + sy.to_bytes(32, "big")
            sexts = ext(0x2b, b"\x03\x04") + ext(0x33, b"\x00\x17\x00\x41" + spub)
            shared_fn = lambda: _ec_mul(d, cpt)[0].to_bytes(32, "big")
        else:
            assert ks[2:4] == b"\x00\x1d" and ks[4:6] == b"\x00\x20"
            cpub = ks[6:38]
            priv = bytes(rnd.getrandbits(8) for _ in range(32))
            spub = x25519(priv, (9).to_bytes(32, "little"))
            sexts = ext(0x2b, b"\x03\x04") + ext(0x33, b"\x00\x1d\x00\x20" + spub)
            shared_fn = lambda: x25519(priv, cpub)
        if self.fault == "tls12": sexts = b""
        sh = hs(2, b"\x03\x03" + bytes(rnd.getrandbits(8) for _ in range(32)) + bytes([len(sid)]) + sid +
                self.suite.to_bytes(2, "big") + b"\x00" + struct.pack(">H", len(sexts)) + sexts)
        self.tr += sh
        out = b"\x16\x03\x03" + struct.pack(">H", len(sh)) + sh + b"\x14\x03\x03\x00\x01\x01"
        if self.fault == "tls12": self.state = "closed"; return out
        shared = shared_fn()
        es = hkdf_extract(bytes(32), bytes(32))
        hss = hkdf_extract(derive(es, b"derived", b""), shared)
        self.chs, shs = derive(hss, b"c hs traffic", self.tr), derive(hss, b"s hs traffic", self.tr)
        ms = hkdf_extract(derive(hss, b"derived", b""), bytes(32))
        self.wk, self.wiv = self.keys(shs); self.wseq = 0
        self.rk, self.riv = self.keys(self.chs); self.rseq = 0
        ee = hs(8, b"\x00\x00")
        certs = b"".join(len(der(c)).to_bytes(3, "big") + der(c) + b"\x00\x00" for c in self.chain)
        cert = hs(11, b"\x00" + len(certs).to_bytes(3, "big") + certs)
        self.tr += ee + cert
        content = b"\x20" * 64 + b"TLS 1.3, server CertificateVerify\x00" + H(self.tr)
        sig = ecdsa_sign(self.key, content) if self.ec else pss_sign(self.key, content)
        if self.fault == "badcv": sig = sig[:-1] + bytes([sig[-1] ^ 1])
        cv = hs(15, (b"\x04\x03" if self.ec else b"\x08\x04") + struct.pack(">H", len(sig)) + sig)
        self.tr += cv
        vd = hmac.new(expand_label(shs, b"finished", b"", 32), H(self.tr), hashlib.sha256).digest()
        if self.fault == "badfin": vd = bytes([vd[0] ^ 1]) + vd[1:]
        fin = hs(20, vd)
        self.tr += fin
        self.cap, sap = derive(ms, b"c ap traffic", self.tr), derive(ms, b"s ap traffic", self.tr)
        # the flight split unevenly over records, Certificate across two of them;
        # never an empty record (RFC 8446 5.1): the ECDSA flight is under 1000 bytes
        flight = ee + cert + cv + fin
        cut = min(1000, len(flight) - 20)
        out += self.rec(22, flight[:300]) + self.rec(22, flight[300:cut], pad=3) + self.rec(22, flight[cut:])
        self.wk, self.wiv = self.keys(sap); self.wseq = 0
        self.state = "finished"
        return out


# ---- the program on the emulator -----------------------------------
STUB = """
.const __TQ_RXMAX 0x100000
:__TQ_RXN  .quad 0
:__TQ_FIN  .quad 0
:__TQ_RST  .quad 0
:__TXN     .quad 0
:__RXINN   .quad 0
:__POLLS   .quad 0
:__N_CANCEL  K 0 R
:__TCP_SEND                    # (buf n -- ok)  into __TXB for the test to take
  D { __TXB __TXN F A Z m } __TXN F A __TXN T K 1 R
:__NET_POLL                    # what the test put in __RXIN arrives
  __POLLS F K 1 A __POLLS T
  __RXINN F N __NP_T *
  __RXIN __RXINN F __TL_IN C ! K 0 __RXINN T
:__NP_T
  __TLS_RECV B
"""
BUFS = ":__TQ_RX .zero 1048576\n:__TXB .zero 65536\n:__RXIN .zero 262144\n"


def session(server_or_sock, host, request, own_roots=True, live=False, root="test-root"):
    """run a handshake and one request; returns (ok, why, alert, received plaintext, server)"""
    troots = b""
    if own_roots:
        f = mkroots.parse(der(root))
        troots = (bytes([f["type"]]) + len(f["subject"]).to_bytes(2, "big") + f["subject"] +
                  len(f["n"]).to_bytes(2, "big") + f["n"] + bytes([len(f["e"])]) + f["e"] + b"\0")
    src = "MAIN B\n" + STUB + BUFS
    src += ":HOSTN .byte " + " ".join(str(x) for x in host.encode()) + " 0\n"
    src += ":REQ .byte " + " ".join(str(x) for x in request) + "\n"
    src += ":TROOTS .byte " + (" ".join(str(x) for x in troots) or "0") + "\n"
    src += ":OKF .quad 0\n:MAIN\n"
    src += ("" if live else f"K {NOW} __TL_NOW T\n") + ("TROOTS __X5_RTS T\n" if own_roots else "")
    src += f"""HOSTN __TLS_START C D OKF T N DONE *
REQ K {len(request)} __NET_SEND C !
:WAITL
  __NET_POLL C
  __TQ_FIN F N WAITL *
  __TLS_CLOSE C
:DONE
H
"""
    prog = C.assemble(src, "<tlstest>")
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
    at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
    q = lambda n: struct.unpack("<q", em.mem[at[n]:at[n] + 8])[0]
    def put(n, v): em.mem[at[n]:at[n] + 8] = struct.pack("<q", v)
    sent, steps, last, pending = 0, 0, time.time(), b""
    while True:
        steps += 5_000_000
        why = em.run(steps)
        txn = q("__TXN")
        if txn > sent:
            data = bytes(em.mem[at["__TXB"] + sent:at["__TXB"] + txn]); sent = txn
            if live:
                if isinstance(server_or_sock, tuple):
                    server_or_sock = socket.create_connection(server_or_sock, timeout=20)
                server_or_sock.sendall(data); back = b""
            else: back = server_or_sock.feed(data)
        else: back = b""
        if live and not isinstance(server_or_sock, tuple):
            server_or_sock.settimeout(0.05)
            try:
                while True:
                    chunk = server_or_sock.recv(65536)
                    if not chunk: put("__TQ_FIN", 1); break
                    back += chunk
            except (socket.timeout, BlockingIOError): pass
        # hand bytes over only once the stub has taken the last ones: the run
        # can stop inside __NET_POLL between reading __RXINN and zeroing it,
        # and bytes added then would be lost
        pending += back
        if pending and q("__RXINN") == 0:
            em.mem[at["__RXIN"]:at["__RXIN"] + len(pending)] = pending
            put("__RXINN", len(pending)); pending = b""
        if why == "halted": break
        if not why.startswith("step limit"): raise SystemExit(f"the program stopped: {why}")
        if steps > 60_000_000_000: raise SystemExit("no end in sight")
    okf = q("OKF")
    wa = q("__TL_WHY")
    why_s = bytes(em.mem[wa:em.mem.index(0, wa)]).decode("latin-1") if wa else ""
    rx = bytes(em.mem[at["__TQ_RX"]:at["__TQ_RX"] + q("__TQ_RXN")])
    return okf, why_s, q("__TL_ALERTN"), rx, server_or_sock


if "--live" in sys.argv:
    for host in sys.argv[sys.argv.index("--live") + 1:]:
        print(f"live: https://{host}/")
        s = (host, 443)       # connected once the ClientHello is ready
        t0 = time.time()
        req = f"GET / HTTP/1.0\r\nHost: {host}\r\nUser-Agent: CATG64-tlstest\r\n\r\n".encode()
        okf, why, alert, rx, _ = session(s, host, req, own_roots=False, live=True)
        ok(okf == 1, f"{host}: handshake {'done' if okf == 1 else 'failed: ' + why} "
                     f"({time.time() - t0:.0f} s on the emulator)")
        line = rx.split(b"\r\n", 1)[0].decode("latin-1")
        # most servers give up on a handshake that takes minutes, so the answer is a bonus
        print(f"  info  {host}: " + (f"the answer starts {line!r}, {len(rx)} bytes" if rx else
              "no answer: the server gave up on so slow a handshake (wget in VirtualBox gets it)"))
    print(f"failures: {bad}")
    sys.exit(1 if bad else 0)

REQ = b"GET / HTTP/1.0\r\nHost: test.catg64.example\r\n\r\n"
print("a TLS 1.3 server in Python, the test chain, X25519 + ChaCha20-Poly1305 + RSA-PSS")
srv = Server()
okf, why, alert, rx, srv = session(srv, "test.catg64.example", REQ)
ok(okf == 1, "the handshake completes" + ("" if okf == 1 else f": {why}"))
ok(srv.sni == "test.catg64.example", "the ClientHello names the host (SNI)")
ok(srv.client_finished_ok is True, "the server accepts our Finished")
ok(srv.got == REQ, "the server got the request, decrypted")
ok(rx.endswith(b"hello from the test server\n") and rx.startswith(b"HTTP/1.0 200 OK"),
   "the answer arrives decrypted (two records, one padded; a ticket before it)")
ok(srv.state == "closed", "we answer close_notify with close_notify")

print("AES-128-GCM records, and an ECDSA server (a P-256 key under a P-384 root, SHA-384)")
srv = Server(suite=0x1301, ec=True)
okf, why, alert, rx, srv = session(srv, "test.catg64.example", REQ, root="test-ecroot")
ok(okf == 1, "the handshake completes" + ("" if okf == 1 else f": {why}"))
ok(b"\x04\x03" in [srv.sigalgs[i:i + 2] for i in range(2, len(srv.sigalgs), 2)],
   "the ClientHello offers ecdsa_secp256r1_sha256")
ok(srv.client_finished_ok is True and srv.got == REQ, "our Finished and the request open under AES-GCM")
ok(rx.endswith(b"hello from the test server\n"), "the answer arrives decrypted")

print("a server that wants P-256: HelloRetryRequest with a cookie, then ECDH on P-256 (as ncbi.nlm.nih.gov)")
srv = Server(suite=0x1301, group=0x17, cookie=b"a cookie to send back" * 3)
okf, why, alert, rx, srv = session(srv, "test.catg64.example", REQ)
ok(okf == 1, "the handshake completes" + ("" if okf == 1 else f": {why}"))
ok(srv.hrr_sent and b"\x00\x17" in [srv.groups[i:i + 2] for i in range(2, len(srv.groups), 2)],
   "the ClientHello offers secp256r1; the server asked again")
ok(srv.ch2_version == b"\x03\x03", "the second ClientHello's record says 0x0303")
ok(srv.client_finished_ok is True and srv.got == REQ, "our Finished matches the restarted transcript; the request opens")
ok(rx.endswith(b"hello from the test server\n"), "the answer arrives decrypted")

print("refusals (each should fail, and say why)")
for fault, host, roots, want in [
        ("alert", "test.catg64.example", True, "refused"),
        ("tls12", "test.catg64.example", True, "TLS 1.3"),
        (None, "www.catg64.example", True, "another host name"),
        (None, "test.catg64.example", False, "not from a CA we trust"),
        ("badcv", "test.catg64.example", True, "could not prove"),
        ("badfin", "test.catg64.example", True, "Finished does not match")]:
    okf, why, alert, rx, srv = session(Server(fault), host, REQ, own_roots=roots)
    ok(okf == 0 and want in why, f"{fault or host if roots else 'Mozilla roots only'}: {why!r}" +
       (f" (alert {alert})" if alert else ""))

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
