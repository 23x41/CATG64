// bio.js: the biology behind the playground's Biology tab.
// Pure functions, no page code: read DNA out of FASTA / GenBank / bare text, count
// bases, GC content along the sequence, the reverse complement, translation with the
// standard or a mitochondrial genetic code, open reading frames on all six frames,
// and what every single-letter mutation of a codon would do.  It also holds the
// notes on the 20 amino acids.  Works in the page (window.Bio) and in Node (require).
(function (root) {
"use strict";
const ORDER = "TCAG";

// ---- genetic codes (NCBI translation tables), codons in TCAG order ----
const STANDARD = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG";
const idx = c => 16 * ORDER.indexOf(c[0]) + 4 * ORDER.indexOf(c[1]) + ORDER.indexOf(c[2]);
function variant(changes) { const a = [...STANDARD]; for (const [c, aa] of Object.entries(changes)) a[idx(c)] = aa; return a.join(""); }
const CODES = {
  1: { name: "Standard code", table: STANDARD, starts: ["ATG"],
       note: "The genetic code of nuclei, bacteria and most viruses." },
  2: { name: "Vertebrate mitochondrial code", table: variant({ TGA: "W", ATA: "M", AGA: "*", AGG: "*" }), starts: ["ATG", "ATA"],
       note: "Mitochondria of vertebrates read 4 codons differently: TGA is tryptophan, not stop; ATA is methionine; AGA and AGG are stops." },
  5: { name: "Invertebrate mitochondrial code", table: variant({ TGA: "W", ATA: "M", AGA: "S", AGG: "S" }), starts: ["ATG", "ATA"],
       note: "Mitochondria of insects and other invertebrates: TGA is tryptophan, ATA methionine, AGA and AGG serine." },
};

// ---- the amino acids ----
const CLASSES = {
  hydrophobic: { label: "Hydrophobic", what: "oily side chains that avoid water; they pack into the core of a folded protein and span cell membranes" },
  polar:       { label: "Polar",       what: "side chains that like water and form hydrogen bonds, often on a protein's surface" },
  positive:    { label: "Positive",    what: "side chains with a + charge at body pH; they grip negatively charged DNA and RNA" },
  negative:    { label: "Negative",    what: "acidic side chains with a − charge at body pH; they often bind metal ions" },
  special:     { label: "Special",     what: "glycine (tiny and flexible), proline (a rigid kink) and cysteine (forms disulfide bridges)" },
  stop:        { label: "Stop",        what: "not an amino acid: the ribosome lets go and the protein is finished" },
};
const AA = {
  A: ["Alanine", "Ala", "hydrophobic", "no", "Its side chain is a single methyl group. Small and common, it is a favourite inside α-helices."],
  R: ["Arginine", "Arg", "positive", "conditional", "Long and positively charged; it holds onto DNA's phosphates. Your body makes the signalling gas nitric oxide from it. Six codons code for it."],
  N: ["Asparagine", "Asn", "polar", "no", "The first amino acid ever isolated, from asparagus juice in 1806. Cells hang sugar chains on it (N-linked glycosylation)."],
  D: ["Aspartic acid", "Asp", "negative", "no", "Negatively charged. Half of the sweetener aspartame is aspartic acid (the other half is phenylalanine)."],
  C: ["Cysteine", "Cys", "special", "conditional", "Its sulfur atom pairs with another cysteine's to make a disulfide bridge. Three of them hold insulin's two chains together, and many hold hair's keratin."],
  Q: ["Glutamine", "Gln", "polar", "conditional", "The most abundant free amino acid in your blood; a nitrogen carrier between organs. Huntington's disease comes from a too-long run of glutamines (CAG codons)."],
  E: ["Glutamic acid", "Glu", "negative", "no", "Negatively charged. Free glutamate is the brain's main excitatory signal and the taste of umami (MSG). Swapping one Glu for Val in β-globin causes sickle-cell disease."],
  G: ["Glycine", "Gly", "special", "conditional", "The smallest: its side chain is one hydrogen atom, so it fits where nothing else can. Every third amino acid in collagen is glycine."],
  H: ["Histidine", "His", "positive", "yes", "Can switch between charged and neutral near body pH, which makes it the busiest amino acid in enzyme active sites. In hemoglobin a histidine holds the iron of each heme."],
  I: ["Isoleucine", "Ile", "hydrophobic", "yes", "A branched-chain amino acid (with leucine and valine), mostly burned in muscle. One of only two amino acids with two chiral centres."],
  L: ["Leucine", "Leu", "hydrophobic", "yes", "The most common amino acid in proteins (about 1 in 10). Six codons code for it. 'Leucine zippers' clip proteins together."],
  K: ["Lysine", "Lys", "positive", "yes", "Positively charged. Cells tag the lysines of histones to switch genes on and off. Often the amino acid that cereal-based diets lack most."],
  M: ["Methionine", "Met", "hydrophobic", "yes", "Contains sulfur. Its codon ATG is the start codon, so almost every protein begins with Met (often trimmed off later). Only one codon codes for it."],
  F: ["Phenylalanine", "Phe", "hydrophobic", "yes", "Aromatic (a benzene ring). People with PKU cannot turn it into tyrosine, which is why diet drinks say 'contains phenylalanine'."],
  P: ["Proline", "Pro", "special", "conditional", "Its side chain loops back onto its own backbone, making a rigid kink that breaks helices. Collagen is full of it."],
  S: ["Serine", "Ser", "polar", "no", "Its OH group is where kinases attach phosphate to switch proteins on or off, and the business end of 'serine proteases' such as trypsin. Six codons code for it."],
  T: ["Threonine", "Thr", "polar", "yes", "Another phosphate-switch site. The last of the 20 common amino acids to be discovered, in 1935."],
  W: ["Tryptophan", "Trp", "hydrophobic", "yes", "The largest amino acid. Your body makes serotonin, melatonin and vitamin B3 from it. Only one codon codes for it: TGG."],
  Y: ["Tyrosine", "Tyr", "polar", "conditional", "Made from phenylalanine; the starting point for dopamine, adrenaline, thyroid hormones and melanin. 'Tyrosine kinases' such as EGFR and HER2 signal by tagging tyrosines."],
  V: ["Valine", "Val", "hydrophobic", "yes", "A branched-chain amino acid. The valine that replaces glutamic acid at position 6 of β-globin makes hemoglobin stick together: sickle-cell disease."],
  "*": ["Stop", "Stop", "stop", "", "No tRNA reads a stop codon; a release factor binds instead and the finished protein comes off the ribosome. TAA is called ochre, TAG amber and TGA opal. Rarely, TGA is read as a 21st amino acid, selenocysteine."],
};
const aaInfo = a => { const x = AA[a]; return x && { letter: a, name: x[0], abbr: x[1], cls: x[2], essential: x[3], fact: x[4] }; };

// ---- reading DNA out of text ----
const IUPAC = "ACGTURYSWKMBDHVN";
function parse(text, positions = false) {      // positions: also pos[i] = where base i is in text
  let from = 0, to = text.length, format = "bare sequence";
  const origin = /^ORIGIN\b.*$/m.exec(text);
  if (origin) {                                            // GenBank: the bases follow ORIGIN, up to //
    from = origin.index + origin[0].length; const end = text.indexOf("\n//", from); if (end >= 0) to = end;
    format = "a GenBank record";
  }
  const records = [], seq = [], pos = positions ? [] : null;
  let other = 0, rna = false, n = 0;
  for (let k = from; k < to; k++) {
    const atStart = k === from || text[k - 1] === "\n";
    if (atStart && (text[k] === ">" || text[k] === ";")) {
      let e = text.indexOf("\n", k); if (e < 0 || e > to) e = to;
      if (text[k] === ">") { records.push({ name: text.slice(k + 1, e).trim(), start: n }); format = "FASTA"; }
      k = e; continue;
    }
    const ch = text[k].toUpperCase();
    if (ch === "A" || ch === "C" || ch === "G" || ch === "T" || ch === "U") {
      seq.push(ch === "U" ? "T" : ch); if (ch === "U") rna = true;
      if (pos) pos.push(k); n++;
    } else if (IUPAC.includes(ch)) other++;
  }
  if (!records.length) records.push({ name: "", start: 0 });
  return { seq: seq.join(""), records, format, rna, other, pos };
}
// put base b (A C G T) at sequence position i of the text, keeping its case and RNA's U
function setBase(text, i, b, parsed = parse(text, true)) {
  const k = parsed.pos[i]; if (k === undefined) throw new Error("no base " + (i + 1));
  const old = text[k];
  let c = parsed.rna && b === "T" ? "U" : b;           // RNA is written with U
  if (old === old.toLowerCase()) c = c.toLowerCase();
  return text.slice(0, k) + c + text.slice(k + 1);
}
// the single-base changes from sequence a to sequence b (same length), or null
function baseEdits(a, b, max = 64) {
  if (a.length !== b.length) return null;
  const out = [];
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) { out.push({ i, b: b[i] }); if (out.length > max) return null; }
  return out;
}

// ---- composition ----
function composition(seq) {
  const c = { A: 0, C: 0, G: 0, T: 0 };
  for (const b of seq) c[b]++;
  const gc = c.G + c.C;
  return { counts: c, length: seq.length, gc: seq.length ? gc / seq.length : 0, skew: gc ? (c.G - c.C) / gc : 0,
           at_skew: c.A + c.T ? (c.A - c.T) / (c.A + c.T) : 0 };
}
function gcWindows(seq, points = 160) {             // GC fraction in sliding windows -> [{start, end, gc}]
  const n = seq.length; if (!n) return { window: 0, rows: [] };
  const w = Math.max(Math.min(n, 20), Math.round(n / points * 2)), step = Math.max(1, Math.floor((n - w) / (points - 1)) || 1);
  const pre = new Int32Array(n + 1);
  for (let i = 0; i < n; i++) pre[i + 1] = pre[i] + (seq[i] === "G" || seq[i] === "C");
  const rows = [];
  for (let s = 0; s + w <= n; s += step) rows.push({ start: s + 1, end: s + w, gc: (pre[s + w] - pre[s]) / w });
  return { window: w, rows };
}

// ---- strands, translation, reading frames ----
const COMP = { A: "T", C: "G", G: "C", T: "A", U: "A", R: "Y", Y: "R", S: "S", W: "W", K: "M", M: "K", B: "V", V: "B", D: "H", H: "D", N: "N" };
function revcomp(seq) { let o = ""; for (let i = seq.length - 1; i >= 0; i--) o += COMP[seq[i]] || "N"; return o; }
function translate(seq, code = 1, from = 0, to = seq.length) {
  const t = CODES[code].table; let p = "";
  for (let i = from; i + 3 <= to; i += 3) p += t[idx(seq.substr(i, 3))];
  return p;
}
// ORFs: a start codon, then codons up to and including a stop, at least minAa amino acids long
// (stop not counted).  Coordinates are 1-based on the given (forward) sequence.
function orfs(seq, minAa = 50, code = 1) {
  const t = CODES[code].table, starts = new Set(CODES[code].starts), out = [], n = seq.length;
  const strands = [["+", seq], ["-", revcomp(seq)]];
  for (const [strand, s] of strands) for (let f = 0; f < 3; f++) {
    let open = -1;
    for (let i = f; i + 3 <= n; i += 3) {
      const c = s.substr(i, 3);
      if (open < 0 && starts.has(c)) open = i;
      if (t[idx(c)] === "*") {
        if (open >= 0 && (i - open) / 3 >= minAa) out.push(orfAt(strand, f, open, i + 3, n));
        open = -1;
      }
    }
    if (open >= 0 && (Math.floor((n - open) / 3)) >= minAa)   // runs off the end: no stop
      out.push({ ...orfAt(strand, f, open, open + 3 * Math.floor((n - open) / 3), n), open: true });
  }
  return out.sort((a, b) => b.aa - a.aa);
}
function orfAt(strand, f, a, b, n) {               // a..b are 0-based [a, b) on that strand
  const aa = (b - a) / 3 - 1;
  return strand === "+" ? { strand, frame: f + 1, start: a + 1, end: b, aa, s: a, e: b }
                        : { strand, frame: -(f + 1), start: n - a, end: n - b + 1, aa, s: a, e: b };
}
function orfProtein(seq, o, code = 1) {            // -> {protein, codons}
  const s = o.strand === "+" ? seq : revcomp(seq), codons = [];
  for (let i = o.s; i + 3 <= o.e; i += 3) codons.push(s.substr(i, 3));
  const t = CODES[code].table;
  return { codons, protein: codons.map(c => t[idx(c)]).join("") };
}

// ---- mutations: every single-letter change to a codon ----
function mutations(codon, code = 1, first = false) {
  const t = CODES[code].table, was = t[idx(codon)], out = [];
  for (let p = 0; p < 3; p++) for (const b of "TCAG") {
    if (b === codon[p]) continue;
    const c = codon.slice(0, p) + b + codon.slice(p + 1), now = t[idx(c)];
    let kind;
    if (first && was === "M" && now !== "M") kind = "start lost";
    else if (now === was) kind = "silent";
    else if (now === "*") kind = "nonsense";
    else if (was === "*") kind = "stop lost";
    else kind = AA[now][2] === AA[was][2] ? "missense, similar" : "missense, different";
    out.push({ pos: p + 1, from: codon[p], to: b, codon: c, aa: now, kind });
  }
  return out;
}
const MUTATION_KINDS = {
  "silent": "the same amino acid: the protein does not change (a synonymous change)",
  "missense, similar": "a different amino acid of the same chemical kind: often mild",
  "missense, different": "a different kind of amino acid: more likely to hurt the protein",
  "nonsense": "a stop codon: the protein is cut short here",
  "stop lost": "the stop codon is gone: the ribosome reads on into the next bases",
  "start lost": "the start codon is gone: translation cannot begin here",
};

const Bio = { ORDER, CODES, CLASSES, AA, aaInfo, codonIndex: idx, parse, setBase, baseEdits, composition, gcWindows, revcomp, translate,
              orfs, orfProtein, mutations, MUTATION_KINDS };
if (typeof module !== "undefined" && module.exports) module.exports = Bio; else root.Bio = Bio;
})(typeof window !== "undefined" ? window : globalThis);
