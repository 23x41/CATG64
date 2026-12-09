#!/usr/bin/env python3
"""Checks lib/crypto.aa against published test vectors:

    python3 tests/cryptotest.py

SHA-256 and HMAC are compared with Python's hashlib and hmac; HKDF,
HKDF-Expand-Label and Derive-Secret with a short reference written here
from RFC 5869 and RFC 8446; ChaCha20, Poly1305 and the AEAD with the
vectors printed in RFC 8439 as well as a reference implementation; X25519
with the vectors in RFC 7748 and the ladder written out from its section 5.

Every routine is assembled into a tiny program, run on the emulator, and
its answer read straight out of the machine's memory.
"""
import hashlib, hmac, io, os, struct, sys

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
