#!/usr/bin/env python3
"""Checks AES-128-GCM, ECDSA and P-256 ECDH in lib/crypto.aa:

    python3 tests/gcmecdsatest.py

AES-128 against the example in FIPS 197 (appendix C.1); GCM against test
cases 1 to 4 of the GCM specification (McGrew and Viega, the ones SP
800-38D's validation lists start from) and a long message checked
against the AES and GHASH written out here; ECDSA on P-256 and P-384
against signatures made here with Python's integers (FIPS 186-4), with
good ones, a wrong hash, and malformed ones that must be refused before
any arithmetic; P-256 key exchange (what TLS calls secp256r1) against
the same Python arithmetic, with peer points that must be refused.  Every check is a program run on the emulator; one
P-256 signature takes about a minute there and one P-384 about three.
"""
import hashlib, io, os, random, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import CATG64 as C  # noqa: E402

LIB = open(os.path.join(ROOT, "lib", "crypto.aa"), encoding="utf-8").read()
bad = 0


def ok(cond, what):
    global bad
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond: bad += 1


def run(body, bufs=(), blobs=(), steps=4_000_000_000):
    """assemble `body` against lib/crypto.aa, run it, read the buffers back"""
    src = "MAIN B\n"
    for n, sz in bufs: src += f":{n} .zero {sz}\n"
    for n, b in blobs:
        src += f":{n} .byte " + (" ".join(str(x) for x in b) if b else "0") + "\n"
    src += ":MAIN\n" + body + "\nH\n"
    prog = C.assemble(src + "\n" + LIB, "<gcmecdsatest>")
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    why = em.run(steps)
    if why != "halted": raise SystemExit(f"the program stopped: {why}")
    _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
    at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
    return lambda n, sz: bytes(em.mem[at[n]:at[n] + sz])


rnd = random.Random(186)
h = bytes.fromhex


# ---- AES-128 and GCM -----------------------------------------------
print("AES-128 (FIPS 197) and GCM")
get = run("KK __AES_KEY C PT OUT __AES_ENC C", [("OUT", 16)],
          [("KK", bytes(range(16))), ("PT", h("00112233445566778899aabbccddeeff"))])
ok(get("OUT", 16) == h("69c4e0d86a7b0430d8cdb78070b4c55a"), "FIPS 197 C.1")


def xt(b): return ((b << 1) ^ (0x1B if b & 0x80 else 0)) & 0xff
def gmul8(a, b):
    r = 0
    while b:
        if b & 1: r ^= a
        a, b = xt(a), b >> 1
    return r
SBOX = []
for x in range(256):
    inv = next((y for y in range(1, 256) if gmul8(x, y) == 1), 0)
    s = inv
    for i in range(1, 5): s ^= ((inv << i) | (inv >> (8 - i))) & 0xff
    SBOX.append(s ^ 0x63)
def aes_block(key, blk):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]; rc = 1
    for i in range(4, 44):
        t = w[i - 1][:]
        if i % 4 == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]; t[0] ^= rc; rc = xt(rc)
        w.append([a ^ b for a, b in zip(w[i - 4], t)])
    rk = [sum(w[4 * r:4 * r + 4], []) for r in range(11)]
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, 11):
        s = [SBOX[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]
        if r < 10:
            m = []
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                m += [xt(a[0]) ^ xt(a[1]) ^ a[1] ^ a[2] ^ a[3], a[0] ^ xt(a[1]) ^ xt(a[2]) ^ a[2] ^ a[3],
                      a[0] ^ a[1] ^ xt(a[2]) ^ xt(a[3]) ^ a[3], xt(a[0]) ^ a[0] ^ a[1] ^ a[2] ^ xt(a[3])]
            s = m
        s = [a ^ b for a, b in zip(s, rk[r])]
    return bytes(s)
def gcm_seal(key, iv, aad, pt):
    def gm(x, y):
        z = 0
        for i in range(127, -1, -1):
            if (y >> i) & 1: z ^= x
            x = (x >> 1) ^ ((0xE1 << 120) if x & 1 else 0)
        return z
    hh = int.from_bytes(aes_block(key, bytes(16)), "big")
    ct = bytes(b ^ aes_block(key, iv + struct.pack(">I", 2 + i // 16))[i % 16] for i, b in enumerate(pt))
    x = 0
    for d in (aad, ct, struct.pack(">QQ", len(aad) * 8, len(ct) * 8)):
        for i in range(0, len(d), 16): x = gm(x ^ int.from_bytes(d[i:i + 16].ljust(16, b"\0"), "big"), hh)
    return ct + (x ^ int.from_bytes(aes_block(key, iv + b"\0\0\0\1"), "big")).to_bytes(16, "big")

K3, IV3 = h("feffe9928665731c6d6a8f9467308308"), h("cafebabefacedbaddecaf888")
P3 = h("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
       "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255")
C3 = h("42831ec2217774244b7221b784d0d49ce3aa212f2c02a4e035c17e2329aca12e"
       "21d514b25466931c7d8f6a5aac84aa051ba30b396a0aac973d58e091473f5985")
big = bytes(rnd.getrandbits(8) for _ in range(1000))
KB, IVB, AB = bytes(rnd.getrandbits(8) for _ in range(16)), bytes(rnd.getrandbits(8) for _ in range(12)), b"x" * 29
cases = [  # (what, key, iv, aad, plaintext, ciphertext + tag)
    ("test case 1: nothing at all", bytes(16), bytes(12), b"", b"", h("58e2fccefa7e3061367f1d57a4e7455a")),
    ("test case 2: one zero block", bytes(16), bytes(12), b"", bytes(16),
     h("0388dace60b6a392f328c2b971b2fe78ab6e47d42cec13bdf53a67b21257bddf")),
    ("test case 3: four blocks", K3, IV3, b"", P3, C3 + h("4d5c2af327cd64a62cf35abd2ba6fab4")),
    ("test case 4: 60 bytes, 20 bytes of aad", K3, IV3, h("feedfacedeadbeeffeedfacedeadbeefabaddad2"), P3[:60],
     C3[:60] + h("5bc94fbc3221a5db94fae95ae7121a47")),
    ("1000 bytes, 29 of aad, against the reference here", KB, IVB, AB, big, gcm_seal(KB, IVB, AB, big)),
]
ok(all(gcm_seal(k, iv, a, p) == want for _, k, iv, a, p, want in cases), "the reference here agrees with the spec")
body, bufs, blobs = "", [], []
for i, (what, k, iv, a, p, want) in enumerate(cases):
    n, ct, tag = len(p), want[:-16], want[-16:]
    body += (f"K{i} N{i} A{i} K {len(a)} P{i} K {n} T{i} __GCM_SEAL C\n"
             f"K{i} N{i} A{i} K {len(a)} C{i} K {n} U{i} __GCM_OPEN C O{i} T\n"
             f"K{i} N{i} A{i} K {len(a)} D{i} K {n} V{i} __GCM_OPEN C X{i} T\n")
    bufs += [(f"T{i}", 16), (f"O{i}", 8), (f"X{i}", 8)]
    blobs += [(f"K{i}", k), (f"N{i}", iv), (f"A{i}", a), (f"P{i}", p), (f"C{i}", ct), (f"U{i}", tag),
              (f"D{i}", ct), (f"V{i}", tag[:15] + bytes([tag[15] ^ 0x80]))]
get = run(body, bufs, blobs)
q = lambda n: struct.unpack("<q", get(n, 8))[0]
for i, (what, k, iv, a, p, want) in enumerate(cases):
    n = len(p)
    ok(get(f"P{i}", n) + get(f"T{i}", 16) == want, what)
    ok(q(f"O{i}") == 1 and get(f"C{i}", n) == p, "   opened again, tag accepted")
    ok(q(f"X{i}") == 0 and get(f"D{i}", n) == want[:-16], "   one tag bit changed: refused, and left encrypted")


# ---- ECDSA ---------------------------------------------------------
print("ECDSA on P-256 and P-384")
CURVES = {
    256: (2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1,
          0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551,
          (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
           0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)),
    384: (2 ** 384 - 2 ** 128 - 2 ** 96 + 2 ** 32 - 1,
          0xffffffffffffffffffffffffffffffffffffffffffffffffc7634d81f4372ddf581a0db248b0a77aecec196accc52973,
          (0xaa87ca22be8b05378eb1c71ef320ad746e1d3b628ba79b9859f741e082542a385502f25dbf55296c3a545e3872760ab7,
           0x3617de4a96262c6f5d9e98bf9292dc29f8f41dbd289a147ce9da3113b5f0b8c00a60b1ce1d7e819d7a431d7c90ea0e5f))}
def ec_mul(bits, k, pt):
    p = CURVES[bits][0]
    def add(a, b):
        if a is None: return b
        if b is None: return a
        if a[0] == b[0] and (a[1] + b[1]) % p == 0: return None
        l = (3 * (a[0] * a[0] - 1) * pow(2 * a[1], -1, p) if a == b else (b[1] - a[1]) * pow(b[0] - a[0], -1, p))
        x = (l * l - a[0] - b[0]) % p
        return x, (l * (a[0] - x) - a[1]) % p
    r = None
    for bit in bin(k)[2:]:
        r = add(r, r)
        if bit == "1": r = add(r, pt)
    return r
def der_int(v):
    b = v.to_bytes((v.bit_length() + 8) // 8, "big")
    return b"\x02" + bytes([len(b)]) + b
def der_sig(r, s):
    body = der_int(r) + der_int(s)
    return b"\x30" + bytes([len(body)]) + body
def keypair(bits):
    d = rnd.randrange(1, CURVES[bits][1]); x, y = ec_mul(bits, d, CURVES[bits][2])
    return d, b"\x04" + x.to_bytes(bits // 8, "big") + y.to_bytes(bits // 8, "big")
def sign(bits, d, digest):
    n = CURVES[bits][1]
    e = int.from_bytes(digest[:bits // 8], "big")
    k = rnd.randrange(1, n); r = ec_mul(bits, k, CURVES[bits][2])[0] % n
    return r, pow(k, -1, n) * (e + r * d) % n

d256, q256 = keypair(256)
d384, q384 = keypair(384)
m1, m2 = hashlib.sha256(b"a message").digest(), hashlib.sha384(b"a message").digest()
r1, s1 = sign(256, d256, m1)
r2, s2 = sign(384, d384, m2)
r3, s3 = sign(256, d256, m2)
n256 = CURVES[256][1]
offcurve = q256[:-1] + bytes([q256[-1] ^ 1])
ecases = [  # (what, sig, point, hash, answer)
    ("P-256 with SHA-256", der_sig(r1, s1), q256, m1, 1),
    ("   the wrong hash", der_sig(r1, s1), q256, hashlib.sha256(b"another").digest(), 0),
    ("P-384 with SHA-384", der_sig(r2, s2), q384, m2, 1),
    ("a P-256 key with SHA-384, the hash cut to 256 bits", der_sig(r3, s3), q256, m2, 1),
    ("r = 0 is refused", der_sig(0, s1), q256, m1, 0),
    ("s = n is refused", der_sig(r1, n256), q256, m1, 0),
    ("a point that is not on the curve", der_sig(r1, s1), offcurve, m1, 0),
    ("a point of the wrong size", der_sig(r1, s1), q256[:64], m1, 0),
    ("not DER: an OCTET STRING", b"\x04" + der_sig(r1, s1)[1:], q256, m1, 0),
    ("a length that runs past the end", der_sig(r1, s1)[:-3], q256, m1, 0),
]
body, bufs, blobs = "", [], []
for i, (what, sig, pt, dg, _) in enumerate(ecases):
    body += f"S{i} K {len(sig)} Q{i} K {len(pt)} H{i} K {len(dg)} __ECDSA_DER C R{i} T\n"
    bufs.append((f"R{i}", 8)); blobs += [(f"S{i}", sig), (f"Q{i}", pt), (f"H{i}", dg)]
get = run(body, bufs, blobs, steps=60_000_000_000)
for i, (what, sig, pt, dg, want) in enumerate(ecases):
    got = struct.unpack("<q", get(f"R{i}", 8))[0]
    ok(got == want, f"{what}: {got}" + ("" if got == want else f" (wanted {want})"))


# ---- P-256 key exchange --------------------------------------------
print("P-256 key exchange (ECDH)")
da, qa = keypair(256)
db, qb = keypair(256)
shared = ec_mul(256, da, ec_mul(256, db, CURVES[256][2]))[0].to_bytes(32, "big")
p256 = CURVES[256][0]
gx, gy = CURVES[256][2]
xbig = b"\x04" + p256.to_bytes(32, "big") + gy.to_bytes(32, "big")     # x = p: not a field element
dcases = [  # (what, priv, peer, ok)
    ("a's key and b's point give the shared x", da.to_bytes(32, "big"), qb, 1),
    ("the point not on the curve is refused", da.to_bytes(32, "big"), offcurve, 0),
    ("a compressed point (02 X) is refused", da.to_bytes(32, "big"), b"\x02" + qb[1:], 0),
    ("x = p is refused", da.to_bytes(32, "big"), xbig, 0),
    ("the scalar 0 is refused", bytes(32), qb, 0),
    ("the scalar n is refused", n256.to_bytes(32, "big"), qb, 0),
]
body = "KP KPUB __P256_KEY C KOK T\n"
bufs, blobs = [("KP", 32), ("KPUB", 65), ("KOK", 8)], []
for i, (what, d, pt, _) in enumerate(dcases):
    body += f"D{i} Q{i} X{i} __P256_DH C R{i} T\n"
    bufs += [(f"X{i}", 32), (f"R{i}", 8)]; blobs += [(f"D{i}", d), (f"Q{i}", pt)]
get = run(body, bufs, blobs, steps=60_000_000_000)
kp, kpub = int.from_bytes(get("KP", 32), "big"), get("KPUB", 65)
ok(struct.unpack("<q", get("KOK", 8))[0] == 1 and 0 < kp < n256 and
   kpub == b"\x04" + b"".join(v.to_bytes(32, "big") for v in ec_mul(256, kp, CURVES[256][2])),
   "a fresh key pair: the public point is priv G")
for i, (what, d, pt, want) in enumerate(dcases):
    got = struct.unpack("<q", get(f"R{i}", 8))[0]
    good = got == want and (not want or get(f"X{i}", 32) == shared)
    ok(good, f"{what}: {got}" + ("" if good else f" (wanted {want})"))

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
