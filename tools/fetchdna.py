#!/usr/bin/env python3
"""Download the real genes in examples/dna/ from NCBI (E-utilities efetch).

    python3 tools/fetchdna.py          # (re)writes examples/dna/*.fa and README.txt

32 small sequences, 330 to 5,386 bases: genes from people, animals, a plant,
yeast and E. coli, and whole genomes of tiny viruses.  The accessions are
pinned (with their versions), so the files are the same every time.
`CATG64.py disk` puts them in /dna on every disk; the browser playground
lists them as examples.  Every one runs in gene mode.
"""
import os, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "dna")
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

# file, what it is, accession, (first, last, strand) for a piece of a genome
GENES = [
    # people
    ("human-insulin",          "Human insulin",                                "NM_000207.3"),
    ("human-beta-globin",      "Human hemoglobin beta",                        "NM_000518.5"),
    ("human-alpha-globin",     "Human hemoglobin alpha 1",                     "NM_000558.5"),
    ("human-glucagon",         "Human glucagon",                               "NM_002054.5"),
    ("human-oxytocin",         "Human oxytocin",                               "NM_000915.4"),
    ("human-vasopressin",      "Human arginine vasopressin",                   "NM_000490.5"),
    ("human-myoglobin",        "Human myoglobin",                              "NM_005368.3"),
    ("human-lysozyme",         "Human lysozyme",                               "NM_000239.3"),
    ("human-ubiquitin",        "Human ubiquitin B",                            "NM_018955.4"),
    ("human-histone-h4",       "Human histone H4",                             "NM_003538.4"),
    ("human-gastrin",          "Human gastrin",                                "NM_000805.5"),
    ("human-somatostatin",     "Human somatostatin",                           "NM_001048.4"),
    ("human-ghrelin",          "Human ghrelin",                                "NM_016362.5"),
    ("human-calcitonin",       "Human calcitonin",                             "NM_001741.3"),
    ("human-hepcidin",         "Human hepcidin",                               "NM_021175.4"),
    ("human-defensin-b1",      "Human beta-defensin 1",                        "NM_005218.4"),
    # animals, a plant, yeast
    ("mouse-insulin-2",        "Mouse insulin II",                             "NM_001185083.2"),
    ("chicken-lysozyme",       "Chicken lysozyme",                             "NM_205281.2"),
    ("zebrafish-insulin",      "Zebrafish preproinsulin",                      "NM_131056.1"),
    ("fruitfly-bicoid",        "Fruit fly bicoid (sets head and tail)",        "NM_176410.3"),
    ("yeast-cytochrome-c",     "Yeast cytochrome c (CYC1)",                    "NM_001181706.1"),
    ("arabidopsis-rubisco-ss", "Arabidopsis RuBisCO small subunit",            "NM_105379.4"),
    ("jellyfish-gfp",          "Jellyfish green fluorescent protein",          "M62653.1"),
    ("firefly-luciferase",     "Firefly luciferase",                           "M15077.1"),
    # bacteria (genes cut out of the E. coli K-12 genome; both on the minus strand)
    ("ecoli-reca",             "E. coli recA (DNA repair)",                    "NC_000913.3", (2822708, 2823769, 2)),
    ("ecoli-lacz",             "E. coli lacZ (beta-galactosidase)",            "NC_000913.3", (363231, 366305, 2)),
    # whole genomes
    ("viroid-pstvd",           "Potato spindle tuber viroid (whole genome)",   "NC_002030.1"),
    ("hepatitis-delta-virus",  "Hepatitis delta virus (whole genome)",         "NC_001653.2"),
    ("porcine-circovirus-1",   "Porcine circovirus 1 (whole genome)",          "NC_001792.2"),
    ("hepatitis-b-virus",      "Hepatitis B virus (whole genome)",             "NC_003977.2"),
    ("phage-ms2",              "Phage MS2 (whole RNA genome, as DNA)",         "NC_001417.2"),
    ("phage-phix174",          "Phage phiX174 (whole genome)",                 "NC_001422.1"),
]


def fetch(acc, piece=None):
    q = {"db": "nuccore", "id": acc, "rettype": "fasta", "retmode": "text"}
    if piece: q.update(seq_start=piece[0], seq_stop=piece[1], strand=piece[2])
    with urllib.request.urlopen(EFETCH + "?" + urllib.parse.urlencode(q), timeout=60) as r:
        text = r.read().decode("ascii")
    if not text.startswith(">"): raise SystemExit(f"{acc}: not FASTA:\n{text[:300]}")
    return text


def bases(fasta): return sum(len(l.strip()) for l in fasta.splitlines() if not l.startswith(">"))


def main():
    os.makedirs(OUT, exist_ok=True)
    index = ["Real DNA from NCBI (GenBank / RefSeq).  Each file runs as a gene:",
             "type its name, e.g.  human-insulin.fa   (or open it:  edit human-insulin.fa)", ""]
    for name, title, acc, *piece in GENES:
        text = fetch(acc, piece[0] if piece else None)
        open(os.path.join(OUT, name + ".fa"), "w").write(text)
        n = bases(text)
        where = f"{acc} {piece[0][0]}-{piece[0][1]}" if piece else acc
        index.append(f"{name + '.fa':28s} {n:5d} bases  {title}  [{where}]")
        print(f"{name:24s} {n:5d}  {text.splitlines()[0][:70]}")
        time.sleep(0.4)                                # NCBI asks for at most 3 requests a second
    index += ["", "Fetched with tools/fetchdna.py from https://www.ncbi.nlm.nih.gov/nuccore/"]
    open(os.path.join(OUT, "README.txt"), "w").write("\n".join(index) + "\n")


if __name__ == "__main__":
    main()
