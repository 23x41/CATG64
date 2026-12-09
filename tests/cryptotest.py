#!/usr/bin/env python3
"""Checks lib/crypto.aa against published test vectors:

    python3 tests/cryptotest.py

SHA-256, SHA-384, SHA-512 and HMAC are compared with Python's hashlib
and hmac; HKDF,
HKDF-Expand-Label and Derive-Secret with a short reference written here
from RFC 5869 and RFC 8446; ChaCha20, Poly1305 and the AEAD with the
vectors printed in RFC 8439 as well as a reference implementation; X25519
with the vectors in RFC 7748 and the ladder written out from its section 5;
RSA with keys and signatures made here and two made by OpenSSL.

Every routine is assembled into a tiny program, run on the emulator, and
its answer read straight out of the machine's memory.
"""
import hashlib, hmac, io, os, random, struct, sys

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
    prog = C.assemble(src + "\n" + LIB, "<cryptotest>")
    em = C.Emulator(prog.items, out=io.BytesIO(), inp=io.BytesIO())
    why = em.run(steps)
    if why != "halted": raise SystemExit(f"the program stopped: {why}")
    _, addrs = C.codegen(prog.items, C.PROGRAM_BASE)
    at = {n: addrs[i] for n, i in prog.labels.items() if i < len(addrs)}
    return lambda n, sz: bytes(em.mem[at[n]:at[n] + sz])


# ---- SHA-256 -------------------------------------------------------
print("SHA-256")
for msg in [b"", b"abc", b"a" * 55, b"a" * 56, b"a" * 63, b"a" * 64, b"a" * 65,
            b"The quick brown fox jumps over the lazy dog", bytes(range(256)) * 2]:
    get = run(f"MSG K {len(msg)} DIG __SHA256 C", [("DIG", 32)], [("MSG", msg)])
    ok(get("DIG", 32) == hashlib.sha256(msg).digest(), f"SHA-256 of {len(msg)} bytes")
# the same hash fed in pieces must match the one-shot
msg = bytes(range(200))
get = run("CTX __SHA_INIT C  CTX MSG K 7 __SHA_UPDATE C  CTX MSG K 7 A K 193 __SHA_UPDATE C"
          "  CTX DIG __SHA_FINAL C", [("CTX", 144), ("DIG", 32)], [("MSG", msg)])
ok(get("DIG", 32) == hashlib.sha256(msg).digest(), "fed in two pieces, same digest")

# ---- SHA-512 and SHA-384 -------------------------------------------
print("SHA-512 and SHA-384")
for n in (0, 3, 111, 112, 127, 128, 129, 300):
    m = bytes((i * 13 + 1) & 255 for i in range(n))
    get = run(f"MSG K {n} D5 __SHA512 C  MSG K {n} D3 __SHA384 C", [("D5", 64), ("D3", 48)], [("MSG", m)])
    ok(get("D5", 64) == hashlib.sha512(m).digest() and get("D3", 48) == hashlib.sha384(m).digest(),
       f"both over {n} bytes")

# ---- HMAC ----------------------------------------------------------
print("HMAC-SHA256")
for key, msg in [(b"key", b"The quick brown fox jumps over the lazy dog"), (b"", b""),
                 (b"k" * 64, b"x"), (b"k" * 100, b"y" * 5), (bytes(range(32)), b"m" * 200)]:
    get = run(f"KEYB K {len(key)} MSG K {len(msg)} DIG __HMAC C", [("DIG", 32)],
              [("KEYB", key), ("MSG", msg)])
    ok(get("DIG", 32) == hmac.new(key, msg, hashlib.sha256).digest(),
       f"HMAC, {len(key)}-byte key, {len(msg)}-byte message")

# ---- HKDF ----------------------------------------------------------
print("HKDF (RFC 5869) and the TLS 1.3 labels (RFC 8446 7.1)")
def hkdf_exp(prk, info, n):
    out, t, i = b"", b"", 1
    while len(out) < n:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest(); out += t; i += 1
    return out[:n]
def expand_label(secret, label, ctx, n):
    info = struct.pack(">H", n) + bytes([len(label) + 6]) + b"tls13 " + label + bytes([len(ctx)]) + ctx
    return hkdf_exp(secret, info, n)

salt, ikm = bytes.fromhex("000102030405060708090a0b0c"), bytes([0x0b] * 22)
get = run(f"SALT K {len(salt)} IKM K {len(ikm)} DIG __HKDF_EXT C", [("DIG", 32)],
          [("SALT", salt), ("IKM", ikm)])
ok(get("DIG", 32) == hmac.new(salt, ikm, hashlib.sha256).digest(), "HKDF-Extract")
prk, info = hashlib.sha256(b"prk").digest(), b"info-bytes"
for n in (1, 31, 32, 33, 80):
    get = run(f"PRK INFO K {len(info)} K {n} DIG __HKDF_EXP C", [("DIG", 96)],
              [("PRK", prk), ("INFO", info)])
    ok(get("DIG", n) == hkdf_exp(prk, info, n), f"HKDF-Expand, {n} bytes out")
sec, lab, ctx = hashlib.sha256(b"s").digest(), b"derived", hashlib.sha256(b"").digest()
get = run(f"SEC LAB K {len(lab)} CTXB K {len(ctx)} K 32 DIG __HK_EXPL C", [("DIG", 32)],
          [("SEC", sec), ("LAB", lab), ("CTXB", ctx)])
ok(get("DIG", 32) == expand_label(sec, lab, ctx, 32), "HKDF-Expand-Label")
msgs = b"handshake messages here"
get = run(f"SEC LAB K {len(lab)} MSGS K {len(msgs)} DIG __HK_DERIVE C", [("DIG", 32)],
          [("SEC", sec), ("LAB", lab), ("MSGS", msgs)])
ok(get("DIG", 32) == expand_label(sec, lab, hashlib.sha256(msgs).digest(), 32), "Derive-Secret")

# ---- ChaCha20 ------------------------------------------------------
print("ChaCha20 (RFC 8439)")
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

key, nonce = bytes(range(32)), bytes.fromhex("000000090000004a00000000")
get = run("KEYB NONC K 1 DIG __CC_BLOCK C", [("DIG", 64)], [("KEYB", key), ("NONC", nonce)])
blk = get("DIG", 64)
ok(blk == chacha_block(key, nonce, 1), "the block function, RFC 8439 2.3.2")
ok(blk[:4] == bytes.fromhex("10f1e7e4"), "its first word is 0xe4e7f110 as the RFC prints it")
pt = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip "
      b"for the future, sunscreen would be it.")
n2 = bytes.fromhex("000000000000004a00000000")
get = run(f"KEYB NONC K 1 PT K {len(pt)} __CC20 C", [], [("KEYB", key), ("NONC", n2), ("PT", pt)])
ok(get("PT", len(pt)) == chacha20(key, n2, 1, pt), "encrypting the RFC 8439 2.4.2 sample")
for n in (0, 1, 63, 64, 65, 200):
    data = bytes((i * 7 + 3) & 255 for i in range(n))
    get = run(f"KEYB NONC K 5 PT K {n} __CC20 C", [], [("KEYB", key), ("NONC", n2), ("PT", data)])
    ok(get("PT", n) == chacha20(key, n2, 5, data), f"ChaCha20 over {n} bytes")

# ---- Poly1305 ------------------------------------------------------
print("Poly1305 (RFC 8439)")
def poly1305(key, msg):
    r = int.from_bytes(key[:16], "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff
    s, p, a = int.from_bytes(key[16:], "little"), (1 << 130) - 5, 0
    for i in range(0, len(msg), 16):
        blk = msg[i:i + 16]
        a = (a + int.from_bytes(blk + b"\x01", "little")) % p if len(blk) < 16 else \
            (a + int.from_bytes(blk, "little") + (1 << 128)) % p
        a = (a * r) % p
    return ((a + s) & ((1 << 128) - 1)).to_bytes(16, "little")

pkey = bytes.fromhex("85d6be7857556d337f4452fe42d506a80103808afb0db2fd4abff6af4149f51b")
pmsg = b"Cryptographic Forum Research Group"
get = run(f"KEYB MSG K {len(pmsg)} TAG __POLY1305 C", [("TAG", 16)], [("KEYB", pkey), ("MSG", pmsg)])
ok(get("TAG", 16) == bytes.fromhex("a8061dc1305136c6c22b8baf0c0127a9"), "the tag in RFC 8439 2.5.2")
for n in (0, 1, 15, 16, 17, 32, 64, 257):
    m = bytes((i * 11 + 5) & 255 for i in range(n))
    get = run(f"KEYB MSG K {n} TAG __POLY1305 C", [("TAG", 16)], [("KEYB", pkey), ("MSG", m)])
    ok(get("TAG", 16) == poly1305(pkey, m), f"Poly1305 over {n} bytes")
# a key that drives the accumulator to the awkward top of the field
pkey2 = bytes.fromhex("0200000000000000000000000000000000000000000000000000000000000000")
m = bytes.fromhex("ffffffffffffffffffffffffffffffff")
get = run(f"KEYB MSG K {len(m)} TAG __POLY1305 C", [("TAG", 16)], [("KEYB", pkey2), ("MSG", m)])
ok(get("TAG", 16) == poly1305(pkey2, m), "Poly1305 where the final reduction has to borrow")

# ---- the AEAD ------------------------------------------------------
print("ChaCha20-Poly1305 AEAD (RFC 8439 2.8.2)")
akey, anon = bytes(range(0x80, 0xa0)), bytes.fromhex("070000004041424344454647")
aad = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
want_ct = bytes.fromhex(
    "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e8ca9671282fafb69"
    "da92728b1a71de0a9e060b2905d6a5b67ecd3b3692ddbd7f2d778b8c9803aee328091b58fab324e4fad67594"
    "5585808b4831d7bc3ff4def08e4b7a9de576d26586cec64b6116")
want_tag = bytes.fromhex("1ae10b594f09e26a7e902ecbd0600691")
seal = f"KEYB NONC AAD K {len(aad)} PT K {len(pt)} TAG __AEAD_SEAL C"
get = run(seal, [("TAG", 16)], [("KEYB", akey), ("NONC", anon), ("AAD", aad), ("PT", pt)])
ok(get("PT", len(pt)) == want_ct, "the ciphertext matches the RFC")
ok(get("TAG", 16) == want_tag, "and so does the tag")
opn = f"KEYB NONC AAD K {len(aad)} CT K {len(want_ct)} TAG2 __AEAD_OPEN C OKF T"
get = run(opn, [("OKF", 8)], [("KEYB", akey), ("NONC", anon), ("AAD", aad),
                              ("CT", want_ct), ("TAG2", want_tag)])
ok(struct.unpack("<Q", get("OKF", 8))[0] == 1, "opening it reports success")
ok(get("CT", len(pt)) == pt, "and gives the plaintext back")
for what, ct, tag, ad in [("tag", want_ct, bytes([want_tag[0] ^ 1]) + want_tag[1:], aad),
                          ("ciphertext", bytes([want_ct[0] ^ 1]) + want_ct[1:], want_tag, aad),
                          ("aad", want_ct, want_tag, bytes([aad[0] ^ 1]) + aad[1:])]:
    get = run(f"KEYB NONC AAD K {len(ad)} CT K {len(ct)} TAG2 __AEAD_OPEN C OKF T", [("OKF", 8)],
              [("KEYB", akey), ("NONC", anon), ("AAD", ad), ("CT", ct), ("TAG2", tag)])
    ok(struct.unpack("<Q", get("OKF", 8))[0] == 0, f"a changed {what} is rejected")
    ok(get("CT", len(ct)) == ct, f"   and the buffer is left encrypted")

# ---- X25519 --------------------------------------------------------
print("X25519 (RFC 7748; each one is about 40 seconds on the emulator)")
P25519 = 2 ** 255 - 19
def x25519(k, u):
    k = bytearray(k); k[0] &= 248; k[31] = (k[31] & 127) | 64
    k = int.from_bytes(k, "little")
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        b = (k >> t) & 1
        if swap ^ b: x2, x3, z2, z3 = x3, x2, z3, z2
        swap = b
        A, B, C, D = x2 + z2, x2 - z2, x3 + z3, x3 - z3
        AA, BB, DA, CB = A * A, B * B, D * A, C * B
        E = AA - BB
        x3, z3 = (DA + CB) ** 2 % P25519, x1 * (DA - CB) ** 2 % P25519
        x2, z2 = AA * BB % P25519, E * (AA + 121665 * E) % P25519
    if swap: x2, z2 = x3, z3
    return (x2 * pow(z2, P25519 - 2, P25519) % P25519).to_bytes(32, "little")

h = bytes.fromhex
k1, u1 = h("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4"), \
         h("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")
k2, u2 = h("4b66e9d4d1b4673c5ad22691957d6af5c11b6421e0ea01d42ca4169e7918ba0d"), \
         h("e5210f12786811d3f4b7959d0538ae2c31dbe7106fc03c3efc4cd549c715a493")
nine = bytes([9]) + bytes(31)
get = run("K1 U1 R1 __X25519 C  K2 U2 R2 __X25519 C  NI NI R3 __X25519 C",
          [("R1", 32), ("R2", 32), ("R3", 32)],
          [("K1", k1), ("U1", u1), ("K2", k2), ("U2", u2), ("NI", nine)])
ok(get("R1", 32) == h("c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"),
   "the first vector in RFC 7748 5.2")
ok(get("R2", 32) == h("95cbde9476e8907d7aade45cb4b873f88b595a68799fa152e6f8f7647aac7957"),
   "the second, whose u has its top bit set")
ok(get("R3", 32) == h("422c8e7a6227d7bca1350b3e2bb7279f7897b87bb6854b783c60e80311ae3079"),
   "one round of the iterated test, k = u = 9")
ok(x25519(k1, u1) == get("R1", 32), "and the Python ladder here agrees")

a_priv = h("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
b_priv = h("5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb")
a_pub = h("8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a")
b_pub = h("de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f")
shared = h("4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742")
get = run("AK AP __X25519B C  BK BP __X25519B C  AK BQ AS __X25519 C  BK AQ BS __X25519 C",
          [("AP", 32), ("BP", 32), ("AS", 32), ("BS", 32)],
          [("AK", a_priv), ("BK", b_priv), ("AQ", a_pub), ("BQ", b_pub)])
ok(get("AP", 32) == a_pub, "Alice's public key, RFC 7748 6.1")
ok(get("BP", 32) == b_pub, "Bob's public key")
ok(get("AS", 32) == shared, "the secret Alice works out")
ok(get("BS", 32) == shared, "is the one Bob works out")

# u at or above p is still a number mod p, and must be taken as one
big = (P25519 + 5).to_bytes(32, "little")
get = run("K1 UB RB __X25519 C  PK PB __X25519K C",
          [("RB", 32), ("PK", 32), ("PB", 32)], [("K1", k1), ("UB", big)])
ok(get("RB", 32) == x25519(k1, big), "a u that is not reduced (p + 5) is taken mod p")
pk = get("PK", 32)
ok(pk != bytes(32) and get("PB", 32) == x25519(pk, nine), "__X25519K: random key, matching public key")

# ---- RSA -----------------------------------------------------------
print("RSA signatures (RFC 8017: PKCS#1 v1.5 and PSS with SHA-256)")
rnd = random.Random(8017)
def prime(bits):
    while True:
        p = rnd.getrandbits(bits) | (3 << (bits - 2)) | 1
        if all(pow(a, p - 1, p) == 1 for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)): return p
def rsa_key(bits, e=65537):
    while True:
        p, q = prime(bits // 2), prime(bits - bits // 2)
        n, phi = p * q, (p - 1) * (q - 1)
        if n.bit_length() == bits and phi % e: return n, e, pow(e, -1, phi)
def be(x, n): return x.to_bytes(n, "big")
DI256 = h("3031300d060960864801650304020105000420")
def mgf1(seed, n):
    return b"".join(hashlib.sha256(seed + struct.pack(">I", c)).digest() for c in range((n + 31) // 32))[:n]
def sign_v15(key, mhash):
    n, e, d = key; k = (n.bit_length() + 7) // 8
    em = b"\0\1" + b"\xff" * (k - 3 - len(DI256) - 32) + b"\0" + DI256 + mhash
    return be(pow(int.from_bytes(em, "big"), d, n), k)
def sign_pss(key, mhash, slen=32):
    n, e, d = key; k = (n.bit_length() + 7) // 8
    embits = n.bit_length() - 1; emlen = (embits + 7) // 8
    salt = bytes(rnd.getrandbits(8) for _ in range(slen))
    hh = hashlib.sha256(bytes(8) + mhash + salt).digest()
    db = bytes(emlen - slen - 34) + b"\1" + salt
    mdb = bytearray(a ^ b for a, b in zip(db, mgf1(hh, len(db))))
    mdb[0] &= 0xff >> (8 * emlen - embits)
    return be(pow(int.from_bytes(bytes(mdb) + hh + b"\xbc", "big"), d, n), k)
def rsa_run(cases):
    """each case: (routine, sig, modulus bytes, exponent bytes, hash or output length)"""
    body, blobs, bufs = "", [], []
    for i, (fn, sig, mod, ex, hs) in enumerate(cases):
        blobs += [(f"SG{i}", sig), (f"NN{i}", mod), (f"EX{i}", ex)]
        last = f"OUT{i}" if fn == "__RSA_PUB" else f"HS{i}"
        if fn == "__RSA_PUB": bufs.append((last, hs))
        else: blobs.append((last, hs))
        bufs.append((f"OK{i}", 8))
        body += f"SG{i} K {len(sig)} NN{i} K {len(mod)} EX{i} K {len(ex)} {last} {fn} C OK{i} T\n"
    get = run(body, bufs, blobs)
    return [(struct.unpack("<Q", get(f"OK{i}", 8))[0],
             get(f"OUT{i}", c[4]) if c[0] == "__RSA_PUB" else None) for i, c in enumerate(cases)]

E3 = be(65537, 3)
mh = hashlib.sha256(b"a message").digest()
other = hashlib.sha256(b"another message").digest()
k1024, k2048 = rsa_key(1024), rsa_key(2048)
n1, n2 = be(k1024[0], 128), be(k2048[0], 256)
s = rnd.randrange(k2048[0])
v15, pss = sign_v15(k2048, mh), sign_pss(k2048, mh)
flipped = bytearray(v15); flipped[100] ^= 4
r = rsa_run([("__RSA_PUB", be(s, 256), b"\0" + n2, E3, 256),
             ("__RSA_V15", v15, n2, E3, mh), ("__RSA_V15", v15, n2, E3, other),
             ("__RSA_V15", bytes(flipped), n2, E3, mh),
             ("__RSA_PSS", pss, n2, E3, mh), ("__RSA_PSS", pss, n2, E3, other),
             ("__RSA_PSS", v15, n2, E3, mh)])
ok(r[0] == (1, be(pow(s, 65537, k2048[0]), 256)), "2048 bits: sig^e mod n, modulus with a DER leading zero")
ok(r[1][0] == 1, "PKCS#1 v1.5: a good signature passes")
ok(r[2][0] == 0, "   checked against the wrong hash, it fails")
ok(r[3][0] == 0, "   with one bit of the signature flipped, it fails")
ok(r[4][0] == 1, "PSS: a good signature passes")
ok(r[5][0] == 0, "   checked against the wrong hash, it fails")
ok(r[6][0] == 0, "   a v1.5 signature is not taken for PSS")

# moduli whose length is not a whole number of bytes, and 1024 bits
k1025, k1031 = rsa_key(1025), rsa_key(1031)
r = rsa_run([("__RSA_PSS", sign_pss(k1025, mh), be(k1025[0], 129), E3, mh),
             ("__RSA_PSS", sign_pss(k1031, mh, 0), be(k1031[0], 129), E3, mh),
             ("__RSA_V15", sign_v15(k1031, mh), be(k1031[0], 129), E3, mh),
             ("__RSA_V15", sign_v15(k1024, mh), n1, E3, mh),
             ("__RSA_PUB", be(k1024[0] + 1, 128), n1, E3, 128),
             ("__RSA_PUB", b"\1" * 127, n1, E3, 127),
             ("__RSA_PUB", b"\1" * 128, n1[:-1] + bytes([n1[-1] & 0xfe]), E3, 128)])
ok(r[0][0] == 1, "PSS, 1025-bit modulus (EM is a byte shorter than n)")
ok(r[1][0] == 1, "PSS, 1031-bit modulus and an empty salt")
ok(r[2][0] == 1, "v1.5, 1031-bit modulus")
ok(r[3][0] == 1, "v1.5, 1024-bit modulus")
ok(r[4][0] == 0, "a signature at or above n is refused")
ok(r[5][0] == 0, "a signature shorter than n is refused")
ok(r[6][0] == 0, "an even modulus is refused")

# signatures made by OpenSSL, so the encodings are not only checked
# against this file's own idea of them (openssl genpkey 2048, dgst -sha256)
OSSL_N = h(
    "d746cd6eadce779450f72f3e2c0d5d94ea66fb2ef3d4c4ba2a04b7a99b8f588dd2e1c67ac1df04b85eba3a697a16c961"
    "7c5b77aed0c4ffe37fa809fd1b30ce3199b879995f5c185634df72d9f3447c74869791a9ed752786c63a30249704f4f3"
    "42444bd2036c6cb9f83b5522652f4a216dcb919e233f3b2739faedac8e104b4e1ebdb851e0d2a8a132330c02e68f42a6"
    "76183659f0c9d19c948babbb3fa0d5f0799351dbda86528dfcc48a85840b039de1daca064ac3ad9a67a1ac73d5b6a7d5"
    "a7c0d9ca495f2763d4932db3a2afdccf755e391f2c063757c165aa7fc68d2cea37a981454c4cd8955a276dd3a0bfadc5"
    "3a44b8b25996da8c01c0e862e7ce65bf"
)
OSSL_V15 = h(
    "7132b24677e20cb704061e40601638f9d6ff5dafa9b6b603d731c50d50c806bdfa41b309461a97573932be380238bc12"
    "2b2069c74c04be322d28aaca0835a4bd04720feb2a5e6469642509ccae47407f8018491ce00261442ecddcbca59ceaab"
    "546b5f007824ce956bb7e0224ad6e0552c0ea703e54a963dd197efd336beb9e91c6f5b0ff0deb2342df6d9990d956f44"
    "95fee41dddf9677b39e1d31bf468c690b5bcd8ae49207f3d9b78dae7c7ab8c370d06f93e233c337140e833bdc795d980"
    "2f5a7cc863b1551f3d5c0df31e66621d9046c3d00f41c5970439070a7f22df325ae993a622eb1aa254f64d7cfce5cc13"
    "bea90d8659d2583c28d04c5e1bb0fe60"
)
OSSL_PSS = h(
    "413b9736061f381ebe13be4475a7976c73cb775fe1f3f23f35efb49f2ea246007da22d0b0cc7ff48462e4917698a368a"
    "27969277dbb161a39c9009acbb659d0755d251a323b232b30ade188c68d53c541fa1d2006dccd50284ee077506a36a82"
    "c3068903b101ee69eb5a49588a91b17f877f4a0071a75b02db3d5c79f3f47131800e0583159a4eb09cbf45d2c45a09e7"
    "d8a4fbceecff88bb7030e4ffadf02816f3f73295b3708c7a03555ca9720a48ccb4b37ebdcf36e6744da85d0b766d842d"
    "8b416540cd50d929170639c79852bb6bc8de6726d822b41e11e940718d6ac6fbdd59b63b8237a76f3f180a993b88db0e"
    "b70fef51035608b1e2acc785546a3672"
)
omh = hashlib.sha256(b"CATG64 checks an RSA signature made by OpenSSL").digest()
r = rsa_run([("__RSA_V15", OSSL_V15, OSSL_N, E3, omh), ("__RSA_PSS", OSSL_PSS, OSSL_N, E3, omh)])
ok(r[0][0] == 1, "OpenSSL's PKCS#1 v1.5 signature passes")
ok(r[1][0] == 1, "OpenSSL's PSS signature passes")

# v1.5 with SHA-384 and SHA-512, as certificates use (hid 1 and 2)
def sign_v15x(key, mhash, di):
    n, e, d = key; k = (n.bit_length() + 7) // 8
    em = b"\0\1" + b"\xff" * (k - 3 - len(di) - len(mhash)) + b"\0" + di + mhash
    return be(pow(int.from_bytes(em, "big"), d, n), k)
DI384 = h("3041300d060960864801650304020205000430")
DI512 = h("3051300d060960864801650304020305000440")
m384, m512 = hashlib.sha384(b"a message").digest(), hashlib.sha512(b"a message").digest()
blobs = [("SA", sign_v15x(k1024, m384, DI384)), ("SB", sign_v15x(k1024, m512, DI512)),
         ("NN", n1), ("EX", E3), ("HA", m384), ("HB", m512)]
get = run("SA K 128 NN K 128 EX K 3 HA K 1 __RSA_V15X C OA T  SB K 128 NN K 128 EX K 3 HB K 2 __RSA_V15X C OB T"
          "  SA K 128 NN K 128 EX K 3 HA K 2 __RSA_V15X C OC T", [("OA", 8), ("OB", 8), ("OC", 8)], blobs)
ok(struct.unpack("<Q", get("OA", 8))[0] == 1, "v1.5 with SHA-384")
ok(struct.unpack("<Q", get("OB", 8))[0] == 1, "v1.5 with SHA-512")
ok(struct.unpack("<Q", get("OC", 8))[0] == 0, "   a SHA-384 signature is not taken as SHA-512")

k4096 = rsa_key(4096)
r = rsa_run([("__RSA_V15", sign_v15(k4096, mh), be(k4096[0], 512), E3, mh)])
ok(r[0][0] == 1, "v1.5, 4096 bits, the largest modulus taken")

# ---- random bytes --------------------------------------------------
print("random bytes")
get = run("RB K 128 __RNG_BYTES C __RNG_HW C HW T", [("RB", 128), ("HW", 8)])
rb = get("RB", 128)
ok(struct.unpack("<Q", get("HW", 8))[0] == 0, "the emulator reports no RDRAND, so the pool is used")
ok(rb != bytes(128) and len(set(rb)) > 64, "the bytes it gives are not all the same")
get = run("RB K 64 __RNG_BYTES C RB2 K 64 __RNG_BYTES C", [("RB", 64), ("RB2", 64)])
ok(get("RB", 64) != get("RB2", 64), "two draws in one run differ")

print(f"failures: {bad}")
sys.exit(1 if bad else 0)
