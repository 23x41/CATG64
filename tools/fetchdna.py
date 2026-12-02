#!/usr/bin/env python3
"""Download the real genes in examples/dna/ from NCBI (E-utilities efetch).

    python3 tools/fetchdna.py            # (re)writes examples/dna/*/ and the READMEs
    python3 tools/fetchdna.py large      # just one folder: small, medium or large

96 real sequences in three folders of 32:
  small    330 to 5,386 bases: short genes, and whole genomes of tiny viruses
  medium   2,000 to 10,000: famous human genes (p53, BRCA1, CFTR ...) and
           whole genomes of HIV, polio, hepatitis C, tobacco mosaic virus ...
  large    10,000 to 60,000: SARS-CoV-2, Ebola, measles, phages lambda and T7,
           mitochondrial genomes (human, Neanderthal, mouse, fly ...)
The accessions are pinned (with their versions), so the files are the same
every time.  `CATG64.py disk` puts them in /dna on every disk; the browser
playground lists them as examples.  Every one runs in gene mode.
"""
import os, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "dna")
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

TIERS = {"small": "330 to 5,386 bases", "medium": "2,000 to 10,000 bases", "large": "10,000 to 60,000 bases"}

# folder: [(file, what it is, accession, (first, last, strand) for a piece of a genome)]
SETS = {
"small": [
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
],
"medium": [
    # famous human genes (the full mRNA)
    ("human-tp53",             "Human p53, the tumour suppressor",             "NM_000546.6"),
    ("human-brca1",            "Human BRCA1 (breast cancer 1)",                "NM_007294.4"),
    ("human-cftr",             "Human CFTR (cystic fibrosis)",                 "NM_000492.4"),
    ("human-albumin",          "Human serum albumin",                          "NM_000477.7"),
    ("human-insulin-receptor", "Human insulin receptor",                       "NM_000208.4"),
    ("human-egfr",             "Human EGF receptor",                           "NM_005228.5"),
    ("human-collagen-1a1",     "Human collagen type I alpha 1",                "NM_000088.4"),
    ("human-ace2",             "Human ACE2 (the SARS-CoV-2 receptor)",         "NM_021804.3"),
    ("human-cd4",              "Human CD4 (the HIV receptor)",                 "NM_000616.5"),
    ("human-leptin",           "Human leptin",                                 "NM_000230.3"),
    ("human-estrogen-receptor","Human estrogen receptor 1",                    "NM_000125.4"),
    ("human-kras",             "Human KRAS oncogene",                          "NM_004985.5"),
    ("human-myc",              "Human MYC oncogene",                           "NM_002467.6"),
    ("human-telomerase",       "Human telomerase reverse transcriptase",       "NM_198253.3"),
    ("human-rhodopsin",        "Human rhodopsin (night vision)",               "NM_000539.3"),
    ("human-foxp2",            "Human FOXP2 (speech and language)",            "NM_014491.4"),
    ("human-lactase",          "Human lactase",                                "NM_002299.4"),
    ("human-pah",              "Human phenylalanine hydroxylase (PKU)",        "NM_000277.3"),
    ("human-factor-viii",      "Human clotting factor VIII (hemophilia A)",    "NM_000132.4"),
    ("human-her2",             "Human HER2 (ERBB2)",                           "NM_004448.4"),
    # whole virus genomes
    ("hiv-1",                  "HIV-1 (whole genome)",                         "NC_001802.1"),
    ("hpv-16",                 "Human papillomavirus 16 (whole genome)",       "NC_001526.4"),
    ("poliovirus",             "Poliovirus (whole genome)",                    "NC_002058.3"),
    ("hepatitis-c-virus",      "Hepatitis C virus, genotype 1 (whole genome)", "NC_004102.1"),
    ("hepatitis-a-virus",      "Hepatitis A virus (whole genome)",             "NC_001489.1"),
    ("hepatitis-e-virus",      "Hepatitis E virus (whole genome)",             "NC_001434.1"),
    ("norovirus",              "Norovirus GI (whole genome)",                  "NC_001959.2"),
    ("rubella-virus",          "Rubella virus (whole genome)",                 "NC_001545.2"),
    ("sv40",                   "Simian virus 40 (whole genome)",               "NC_001669.1"),
    ("tobacco-mosaic-virus",   "Tobacco mosaic virus (whole genome)",          "NC_001367.1"),
    ("phage-m13",              "Phage M13 (whole genome)",                     "NC_003287.2"),
    ("phage-qbeta",            "Phage Qbeta (whole genome)",                   "NC_001890.1"),
],
"large": [
    # coronaviruses
    ("sars-cov-2",             "SARS-CoV-2, Wuhan-Hu-1 (whole genome)",        "NC_045512.2"),
    ("sars-cov",               "SARS coronavirus, 2003 (whole genome)",        "NC_004718.3"),
    ("mers-cov",               "MERS coronavirus (whole genome)",              "NC_019843.3"),
    ("coronavirus-229e",       "Human coronavirus 229E, a cold (whole genome)","NC_002645.1"),
    ("coronavirus-oc43",       "Human coronavirus OC43, a cold (whole genome)","NC_006213.1"),
    # other viruses
    ("ebola-virus",            "Ebola virus, Zaire 1976 (whole genome)",       "NC_002549.1"),
    ("marburg-virus",          "Marburg virus (whole genome)",                 "NC_001608.4"),
    ("nipah-virus",            "Nipah virus (whole genome)",                   "NC_002728.1"),
    ("zika-virus",             "Zika virus (whole genome)",                    "NC_012532.1"),
    ("dengue-virus-1",         "Dengue virus 1 (whole genome)",                "NC_001477.1"),
    ("yellow-fever-virus",     "Yellow fever virus (whole genome)",            "NC_002031.1"),
    ("west-nile-virus",        "West Nile virus (whole genome)",               "NC_009942.1"),
    ("japanese-encephalitis",  "Japanese encephalitis virus (whole genome)",   "NC_001437.1"),
    ("chikungunya-virus",      "Chikungunya virus (whole genome)",             "NC_004162.2"),
    ("measles-virus",          "Measles virus (whole genome)",                 "NC_001498.1"),
    ("mumps-virus",            "Mumps virus (whole genome)",                   "NC_002200.1"),
    ("rabies-virus",           "Rabies virus (whole genome)",                  "NC_001542.1"),
    ("rsv-b",                  "Respiratory syncytial virus B (whole genome)", "NC_001781.1"),
    ("adenovirus-5",           "Human adenovirus 5 (whole genome)",            "AC_000008.1"),
    # bacteriophages
    ("phage-lambda",           "Phage lambda (whole genome)",                  "NC_001416.1"),
    ("phage-t7",               "Phage T7 (whole genome)",                      "NC_001604.1"),
    ("phage-p22",              "Salmonella phage P22 (whole genome)",          "NC_002371.2"),
    # mitochondria (whole genomes)
    ("human-mitochondrion",    "Human mitochondrial genome",                   "NC_012920.1"),
    ("neanderthal-mitochondrion","Neanderthal mitochondrial genome",           "NC_011137.1"),
    ("mouse-mitochondrion",    "Mouse mitochondrial genome",                   "NC_005089.1"),
    ("dog-mitochondrion",      "Dog mitochondrial genome",                     "NC_002008.4"),
    ("chicken-mitochondrion",  "Chicken mitochondrial genome",                 "NC_001323.1"),
    ("zebrafish-mitochondrion","Zebrafish mitochondrial genome",               "NC_002333.2"),
    ("fruitfly-mitochondrion", "Fruit fly mitochondrial genome",               "NC_024511.2"),
    # long human genes (the full mRNA)
    ("human-dystrophin",       "Human dystrophin (muscular dystrophy)",        "NM_004006.3"),
    ("human-brca2",            "Human BRCA2 (breast cancer 2)",                "NM_000059.4"),
    ("human-huntingtin",       "Human huntingtin (Huntington's disease)",      "NM_002111.8"),
],
}
GENES = [(tier, *g) for tier, gs in SETS.items() for g in gs]   # (folder, file, title, accession[, piece])


def fetch(acc, piece=None):
    q = {"db": "nuccore", "id": acc, "rettype": "fasta", "retmode": "text", "tool": "catg64-fetchdna"}
    if piece: q.update(seq_start=piece[0], seq_stop=piece[1], strand=piece[2])
    with urllib.request.urlopen(EFETCH + "?" + urllib.parse.urlencode(q), timeout=120) as r:
        text = r.read().decode("ascii")
    if not text.startswith(">"): raise SystemExit(f"{acc}: not FASTA:\n{text[:300]}")
    return text


def bases(fasta): return sum(len(l.strip()) for l in fasta.splitlines() if not l.startswith(">"))


def readme(tier, rows):
    first = rows[0][0] if rows else "x.fa"
    return "\n".join([f"Real DNA from NCBI (GenBank / RefSeq), {tier}: {TIERS[tier]}.  Each file runs as a gene:",
                      f"type its name, e.g.  {first}   (or open it:  edit {first})", ""]
                     + [f"{f:30s} {n:6,d} bases  {title}  [{where}]" for f, n, title, where in rows]
                     + ["", "Fetched with tools/fetchdna.py from https://www.ncbi.nlm.nih.gov/nuccore/", ""])


def main():
    want = sys.argv[1:] or list(SETS)
    for tier in want:
        d = os.path.join(OUT, tier); os.makedirs(d, exist_ok=True)
        rows = []
        for name, title, acc, *piece in SETS[tier]:
            text = fetch(acc, piece[0] if piece else None)
            open(os.path.join(d, name + ".fa"), "w").write(text)
            n = bases(text)
            where = f"{acc} {piece[0][0]}-{piece[0][1]}" if piece else acc
            rows.append((name + ".fa", n, title, where))
            print(f"{tier:6s} {name:26s} {n:6d}  {text.splitlines()[0][:60]}")
            time.sleep(0.4)                            # NCBI asks for at most 3 requests a second
        open(os.path.join(d, "README.txt"), "w").write(readme(tier, rows))
    open(os.path.join(OUT, "README.txt"), "w").write("\n".join([
        "Real DNA from NCBI (GenBank / RefSeq): 96 sequences in three folders.", ""]
        + [f"  {t + '/':8s} {len(SETS[t])} files, {TIERS[t]}" for t in SETS]
        + ["", "cd small  (or medium, large), then  cat README.txt  for the list;",
           "type a file's name to run it as a gene, e.g.  human-insulin.fa", ""]))


if __name__ == "__main__":
    main()
