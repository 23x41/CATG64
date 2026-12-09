#!/usr/bin/env python3
"""Build lib/roots.aa, the root certificates lib/x509.aa trusts, from
curl's extract of Mozilla's CA list (https://curl.se/ca/cacert.pem):

    curl -o cacert.pem https://curl.se/ca/cacert.pem
    python3 tools/mkroots.py cacert.pem

For every root it keeps only what checking a chain needs: the subject
Name, exactly as encoded (an issuer is matched to it byte for byte), and
the public key.  Each entry in __ROOTS is

    type 1 byte      1 RSA, 2 EC P-256, 3 EC P-384, 4 EC P-521
    name 2 bytes     big-endian length, then the subject Name (DER)
    key  2 bytes     length, then the RSA modulus or the EC point
    exp  1 byte      length, then the RSA exponent (0 for EC)

and a type byte of 0 ends the list.  The certificate data is Mozilla's,
under the Mozilla Public License 2.0, which lib/roots.aa says too.

The small DER reader here is also what tests/x509test.py checks the
OS's own parser against.
"""
import hashlib, os, re, sys, base64

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OID_RSA = bytes.fromhex("2a864886f70d010101")
OID_EC = bytes.fromhex("2a8648ce3d0201")
CURVES = {bytes.fromhex("2a8648ce3d030107"): 2, bytes.fromhex("2b81040022"): 3,
          bytes.fromhex("2b81040023"): 4}


def tlv(d, i):
    """(tag, start of contents, end of contents) of the element at d[i]"""
    tag, n = d[i], d[i + 1]
    j = i + 2
    if n & 0x80:
        k = n & 0x7f
        n = int.from_bytes(d[j:j + k], "big")
        j += k
    return tag, j, j + n


def children(d, start, end):
    out, i = [], start
    while i < end:
        t, a, b = tlv(d, i)
        out.append((t, i, a, b))
        i = b
    return out


def parse(der):
    """the fields lib/x509.aa reads, worked out in Python"""
    _, a, b = tlv(der, 0)
    tbs, alg, sig = children(der, a, b)
    f = {"tbs": der[tbs[1]:tbs[3]], "sigalg": der[children(der, alg[2], alg[3])[0][2]:
                                                  children(der, alg[2], alg[3])[0][3]],
         "sig": der[sig[2] + 1:sig[3]]}
    items = children(der, tbs[2], tbs[3])
    if items[0][0] == 0xA0: items = items[1:]
    serial, inner, issuer, validity, subject, spki = items[:6]
    f["issuer"] = der[issuer[1]:issuer[3]]
    f["subject"] = der[subject[1]:subject[3]]
    nb, na = children(der, validity[2], validity[3])
    def when(t):
        s = der[t[2]:t[3]].decode()
        if t[0] == 0x17: s = ("20" if int(s[:2]) < 50 else "19") + s
        return int(s[:14])
    f["not_before"], f["not_after"] = when(nb), when(na)
    kalg, kbits = children(der, spki[2], spki[3])
    kalg = children(der, kalg[2], kalg[3])
    oid = der[kalg[0][2]:kalg[0][3]]
    key = der[kbits[2] + 1:kbits[3]]
    if oid == OID_RSA:
        _, sa, sb = tlv(key, 0)
        n, e = children(key, sa, sb)
        f["type"], f["n"], f["e"] = 1, key[n[2]:n[3]].lstrip(b"\0"), key[e[2]:e[3]]
    elif oid == OID_EC:
        f["type"], f["n"], f["e"] = CURVES.get(der[kalg[1][2]:kalg[1][3]], 0), key, b""
    else:
        f["type"], f["n"], f["e"] = 0, b"", b""
    f["san"], f["ca"] = [], False
    for t, i, a, b in items[6:]:
        if t != 0xA3: continue
        _, sa, sb = tlv(der, a)
        for _, ei, ea, eb in children(der, sa, sb):
            parts = children(der, ea, eb)
            eid, val = der[parts[0][2]:parts[0][3]], parts[-1]
            if eid == b"\x55\x1d\x11":
                _, ga, gb = tlv(der, val[2])
                f["san"] = [der[x[2]:x[3]].decode() for x in children(der, ga, gb) if x[0] == 0x82]
            elif eid == b"\x55\x1d\x13":
                _, ba, bb = tlv(der, val[2])
                c = children(der, ba, bb)
                f["ca"] = bool(c and c[0][0] == 1 and der[c[0][2]])
    return f


def pem_certs(text):
    """(name, DER) for every certificate in a PEM bundle"""
    out = []
    for m in re.finditer(r"(?:^|\n)([^\n#=][^\n]*)\n=+\n(?:#[^\n]*\n)*-----BEGIN CERTIFICATE-----\n(.*?)-----END",
                         text, re.S):
        out.append((m.group(1).strip(), base64.b64decode(m.group(2))))
    return out


def main():
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    raw = open(sys.argv[1], "rb").read()
    text = raw.decode("utf-8")
    date = re.search(r"Certificate data from Mozilla as of: ([^\n]*)", text)
    certs = pem_certs(text)
    if len(certs) != text.count("BEGIN CERTIFICATE"):
        raise SystemExit("some certificates were not understood")
    lines, kinds = [], {}
    for name, der in certs:
        f = parse(der)
        if not f["type"]: raise SystemExit(f"{name}: a key type this does not know")
        kinds[f["type"]] = kinds.get(f["type"], 0) + 1
        ent = (bytes([f["type"]]) + len(f["subject"]).to_bytes(2, "big") + f["subject"] +
               len(f["n"]).to_bytes(2, "big") + f["n"] + bytes([len(f["e"])]) + f["e"])
        safe = name.encode("ascii", "replace").decode()
        lines.append(f"  # {safe}\n")
        for i in range(0, len(ent), 24):
            lines.append("  .byte " + " ".join(str(x) for x in ent[i:i + 24]) + "\n")
    out = os.path.join(ROOT, "lib", "roots.aa")
    with open(out, "w", encoding="utf-8") as w:
        w.write(f"""# =====================================================================
# lib/roots.aa -- the root certificates lib/x509.aa trusts
#
# GENERATED by tools/mkroots.py; do not edit.  From curl's cacert.pem:
#   Certificate data from Mozilla as of: {date.group(1) if date else "?"}
#   sha256 of the file: {hashlib.sha256(raw).hexdigest()}
#   {len(certs)} roots: {kinds.get(1, 0)} RSA, {kinds.get(2, 0)} EC P-256, {kinds.get(3, 0)} EC P-384, {kinds.get(4, 0)} EC P-521
#
# The certificate data comes from Mozilla's root store (NSS certdata.txt)
# and is under the Mozilla Public License 2.0: https://mozilla.org/MPL/2.0/
#
# Each entry: type (1 RSA, 2 P-256, 3 P-384, 4 P-521), the subject Name
# with a 2-byte length, the key with a 2-byte length, the exponent with a
# 1-byte length.  Type 0 ends the list.
# =====================================================================
:__ROOTS
""")
        w.writelines(lines)
        w.write("  .byte 0\n")
    print(f"{out}: {len(certs)} roots, {kinds}")


if __name__ == "__main__":
    main()
