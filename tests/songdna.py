"""A song as a gene, as examples/apps/song.inc writes it, once more in Python."""
import itertools

CODONS = ["".join(c) for c in itertools.product("TCAG", repeat=3)]
SENSE = [c for c in CODONS if c not in ("TAA", "TAG", "TGA")]


def encode(b):
    v = [len(b)] + [int.from_bytes(b[i:i + 2], "little") for i in range(0, len(b), 2)]
    return "ATG" + "".join(SENSE[x // 3721] + SENSE[x // 61 % 61] + SENSE[x % 61] for x in v) + "TAA"


def decode(s):
    d = [SENSE.index(s[i:i + 3]) for i in range(3, len(s) - 3, 3)]
    v = [(d[i] * 61 + d[i + 1]) * 61 + d[i + 2] for i in range(0, len(d), 3)]
    return b"".join(x.to_bytes(2, "little") for x in v[1:])[:v[0]]


def fasta(title, b):
    s = encode(b); return "\n".join([">" + title] + [s[i:i + 60] for i in range(0, len(s), 60)]) + "\n"
