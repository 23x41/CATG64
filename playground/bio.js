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

// ---- edits that change the length: insertions and deletions ----
// An edit is {i, b} (base i becomes b) or {i, del, ins}: delete `del` bases from base i,
// then put the bases `ins` there (ins alone inserts before base i; i may be the length).
const normEdit = e => e.b !== undefined ? { i: e.i, del: 1, ins: e.b } : { i: e.i, del: e.del || 0, ins: e.ins || "" };
const editDelta = edits => edits.reduce((d, e) => { const n = normEdit(e); return d + n.ins.length - n.del; }, 0);
function applyEdits(seq, edits) {                  // the same edits on a bare sequence
  for (const e of [...edits].map(normEdit).sort((x, y) => y.i - x.i)) seq = seq.slice(0, e.i) + e.ins + seq.slice(e.i + e.del);
  return seq;
}
// the same edits in the text, keeping its header, line breaks, case and RNA's U
function editText(text, edits) {
  for (const e of [...edits].map(normEdit).sort((x, y) => y.i - x.i)) {   // from the end, so earlier positions hold
    const p = parse(text, true), n = p.seq.length;
    if (e.i < 0 || e.i + e.del > n || (e.i === n && e.del)) throw new Error("no base " + (e.i + 1));
    if (e.del === 1 && e.ins.length === 1) { text = setBase(text, e.i, e.ins, p); continue; }
    const near = text[p.pos[Math.min(e.i, n - 1)]] ?? "A", lower = near !== near.toUpperCase();
    let ins = p.rna ? e.ins.replace(/T/g, "U") : e.ins; if (lower) ins = ins.toLowerCase();
    const at = e.i < n ? p.pos[e.i] : (n ? p.pos[n - 1] + 1 : text.length);
    let out = text.slice(0, at) + ins, k = at;
    for (let j = e.i; j < e.i + e.del; j++) { out += text.slice(k, p.pos[j]); k = p.pos[j] + 1; }   // drop the bases, keep line breaks
    text = out + text.slice(k);
  }
  return text;
}
// The edits that turn sequence a into b: base changes when the lengths match, else one
// edit covering everything between the common start and the common end.  null if large.
function diffEdits(a, b, max = 64) {
  if (a.length === b.length) return baseEdits(a, b, max);
  let p = 0; while (p < a.length && p < b.length && a[p] === b[p]) p++;
  let s = 0; while (s < a.length - p && s < b.length - p && a[a.length - 1 - s] === b[b.length - 1 - s]) s++;
  const e = { i: p, del: a.length - p - s, ins: b.slice(p, b.length - s) };
  return e.del + e.ins.length > 4 * max ? null : [e];
}
// What a change did to a protein: before and after are read from the same start up to the
// first stop ("*" kept), delta is how many bases were added (negative: removed), at is
// the codon the change is in.  -> {kind, at, ...} with at 0-based in the protein.
function proteinChange(before, after, delta = 0, at = -1) {
  const b = before, a = after, len = s => s.replace(/\*$/, "").length;
  if (a === b) return { kind: "silent", at: -1, lost: "", got: "", oldLen: len(b), newLen: len(a), stop: a.endsWith("*") };
  let p = 0; while (p < b.length && p < a.length && b[p] === a[p]) p++;
  let s = 0; while (s < b.length - p && s < a.length - p && b[b.length - 1 - s] === a[a.length - 1 - s]) s++;
  const lost = b.slice(p, b.length - s), got = a.slice(p, a.length - s);
  const r = { at: p, lost, got, oldLen: len(b), newLen: len(a), stop: a.endsWith("*") };
  if (at === 0 && b[0] === "M" && a[0] !== "M") return { ...r, kind: "start lost" };
  if (delta % 3) return { ...r, kind: "frameshift" };
  const expect = r.oldLen + delta / 3;                 // in frame, the length the change itself makes
  if (r.stop && r.newLen < expect) return { ...r, kind: "nonsense", at: r.newLen };   // a stop came early
  if (r.newLen > expect || (b.endsWith("*") && !r.stop)) return { ...r, kind: "stop lost" };
  if (delta < 0) return { ...r, kind: "in-frame deletion" };
  if (delta > 0) return { ...r, kind: "in-frame insertion" };
  return { ...r, kind: lost.length === 1 && AA[lost] && AA[got] && AA[lost][2] === AA[got][2] ? "missense, similar" : lost.length === 1 ? "missense, different" : "missense" };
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
      out.push({ ...orfAt(strand, f, open, open + 3 * Math.floor((n - open) / 3), n), aa: Math.floor((n - open) / 3), open: true });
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

// ---- comparing two sequences: alignment ----
// BLOSUM62, the usual score for lining up two proteins: how often each pair of amino
// acids replaces each other in related proteins (positive = often, negative = rarely).
const B62_ORDER = "ARNDCQEGHILKMFPSTWYV";
const B62_ROWS = `4 -1 -2 -2 0 -1 -1 0 -2 -1 -1 -1 -1 -2 -1 1 0 -3 -2 0
-1 5 0 -2 -3 1 0 -2 0 -3 -2 2 -1 -3 -2 -1 -1 -3 -2 -3
-2 0 6 1 -3 0 0 0 1 -3 -3 0 -2 -3 -2 1 0 -4 -2 -3
-2 -2 1 6 -3 0 2 -1 -1 -3 -4 -1 -3 -3 -1 0 -1 -4 -3 -3
0 -3 -3 -3 9 -3 -4 -3 -3 -1 -1 -3 -1 -2 -3 -1 -1 -2 -2 -1
-1 1 0 0 -3 5 2 -2 0 -3 -2 1 0 -3 -1 0 -1 -2 -1 -2
-1 0 0 2 -4 2 5 -2 0 -3 -3 1 -2 -3 -1 0 -1 -3 -2 -2
0 -2 0 -1 -3 -2 -2 6 -2 -4 -4 -2 -3 -3 -2 0 -2 -2 -3 -3
-2 0 1 -1 -3 0 0 -2 8 -3 -3 -1 -2 -1 -2 -1 -2 -2 2 -3
-1 -3 -3 -3 -1 -3 -3 -4 -3 4 2 -3 1 0 -3 -2 -1 -3 -1 3
-1 -2 -3 -4 -1 -2 -3 -4 -3 2 4 -2 2 0 -3 -2 -1 -2 -1 1
-1 2 0 -1 -3 1 1 -2 -1 -3 -2 5 -1 -3 -1 0 -1 -3 -2 -2
-1 -1 -2 -3 -1 0 -2 -3 -2 1 2 -1 5 0 -2 -1 -1 -1 -1 1
-2 -3 -3 -3 -2 -3 -3 -3 -1 0 0 -3 0 6 -4 -2 -2 1 3 -1
-1 -2 -2 -1 -3 -1 -1 -2 -2 -3 -3 -1 -2 -4 7 -1 -1 -4 -3 -2
1 -1 1 0 -1 0 0 0 -1 -2 -2 0 -1 -2 -1 4 1 -3 -2 -2
0 -1 0 -1 -1 -1 -1 -2 -2 -1 -1 -1 -1 -2 -1 1 5 -2 -2 0
-3 -3 -4 -4 -2 -2 -3 -2 -2 -3 -2 -3 -1 1 -4 -3 -2 11 2 -3
-2 -2 -2 -3 -2 -1 -2 -3 2 -1 -1 -2 -1 3 -3 -2 -2 2 7 -1
0 -3 -3 -3 -1 -2 -2 -3 -3 3 1 -2 1 -1 -2 -2 0 -3 -1 4`.split("\n").map(r => r.trim().split(/\s+/).map(Number));
function blosum62(x, y) {
  const i = B62_ORDER.indexOf(x), j = B62_ORDER.indexOf(y);
  if (i >= 0 && j >= 0) return B62_ROWS[i][j];
  if (x === "*" || y === "*") return x === y ? 1 : -4;
  return -1;
}
const DNA_SCORE = (x, y) => x === y ? 2 : -3;
const MAX_CELLS = 30e6;
// Line up sequences a and b (global alignment with affine gaps, Gotoh's method; gaps at
// either end are free, so a short sequence can sit inside a long one).  opt.dna scores
// bases instead of amino acids.  Long DNA is aligned in a band around the diagonal.
// -> {a, b, score, band} with "-" for gaps, or null when it would take too much memory.
function align(a, b, opt = {}) {
  const dna = !!opt.dna, sc = dna ? DNA_SCORE : blosum62;
  const go = opt.open ?? (dna ? 5 : 11), ge = opt.extend ?? (dna ? 2 : 1);  // a gap of k costs go + k*ge
  const n = a.length, m = b.length, max = opt.maxCells ?? MAX_CELLS;
  if (!n || !m) return { a: a + "-".repeat(m), b: "-".repeat(n) + b, score: 0, band: 0 };
  let w = m;                                                        // band half-width
  if ((n + 1) * (m + 1) > max) {
    w = Math.abs(n - m) + (opt.band ?? 400);
    if (n * (2 * w + 1) > max) return null;
  }
  const full = w >= m, W = full ? m : 2 * w + 1;
  const lo = i => full ? 1 : Math.max(1, Math.round(i * m / n) - w);
  const hi = i => full ? m : Math.min(m, Math.round(i * m / n) + w);
  const NEG = -1e8;
  let Hp = new Int32Array(m + 1), Hc = new Int32Array(m + 1);       // row 0: free leading gaps
  const F = new Int32Array(m + 1).fill(NEG);
  const tb = new Uint8Array(n * W);       // bits 0-1: H from diag/E/F; bit 2: E extends; bit 3: F extends
  let best = NEG, bi = 0, bj = 0;
  for (let i = 1; i <= n; i++) {
    const l = lo(i), h = hi(i), ai = a[i - 1], row = (i - 1) * W - (full ? 1 : l);
    Hc[l - 1] = l === 1 ? 0 : NEG;
    let E = NEG;
    for (let j = l; j <= h; j++) {
      let t = 0;
      const eo = Hc[j - 1] - go - ge, ee = E - ge;
      if (ee >= eo) { E = ee; t |= 4; } else E = eo;
      const fo = Hp[j] - go - ge, fe = F[j] - ge;
      if (fe >= fo) { F[j] = fe; t |= 8; } else F[j] = fo;
      let v = Hp[j - 1] + sc(ai, b[j - 1]);
      if (E > v) { v = E; t |= 1; }
      if (F[j] > v) { v = F[j]; t = (t & ~3) | 2; }
      Hc[j] = v; tb[row + j] = t;
    }
    if (h === m && Hc[m] > best) { best = Hc[m]; bi = i; bj = m; }   // free trailing gaps in a
    if (i < n) { const h2 = hi(i + 1); for (let j = h + 1; j <= h2; j++) { Hc[j] = NEG; F[j] = NEG; } }
    const s = Hp; Hp = Hc; Hc = s;
  }
  for (let j = lo(n); j <= m; j++) if (Hp[j] > best) { best = Hp[j]; bi = n; bj = j; }  // free trailing gaps in b
  const A = [], B = [];
  for (let k = n; k > bi; k--) { A.push(a[k - 1]); B.push("-"); }
  for (let k = m; k > bj; k--) { A.push("-"); B.push(b[k - 1]); }
  let i = bi, j = bj, st = 0;                                       // 0 = H, 1 = E, 2 = F
  while (i > 0 && j > 0) {
    const t = tb[(i - 1) * W + j - (full ? 1 : lo(i))];
    if (st === 0) {
      const k = t & 3;
      if (k === 0) { A.push(a[i - 1]); B.push(b[j - 1]); i--; j--; } else st = k;
    } else if (st === 1) { A.push("-"); B.push(b[j - 1]); j--; if (!(t & 4)) st = 0; }
    else { A.push(a[i - 1]); B.push("-"); i--; if (!(t & 8)) st = 0; }
  }
  for (; i > 0; i--) { A.push(a[i - 1]); B.push("-"); }
  for (; j > 0; j--) { A.push("-"); B.push(b[j - 1]); }
  return { a: A.reverse().join(""), b: B.reverse().join(""), score: best, band: full ? 0 : w };
}
// What an alignment says: identical and similar columns, gaps, and (for DNA) transitions
// (A<->G, C<->T, the common kind) against transversions.  Overhangs at either end, where
// only one sequence has letters, are counted apart and left out of the percentages.
function alignStats(al, dna = false) {
  const x = al.a, y = al.b, L = x.length;
  let s = 0; while (s < L && (x[s] === "-" || y[s] === "-")) s++;
  let e = L; while (e > s && (x[e - 1] === "-" || y[e - 1] === "-")) e--;
  const r = { columns: L, overlap: e - s, overhang: L - (e - s), same: 0, similar: 0, diff: 0, gaps: 0, gapOpen: 0,
              transitions: 0, transversions: 0 };
  const PUR = "AG";
  let run = 0;                                   // the gap run we are in: 0 none, 1 in a, 2 in b
  for (let k = s; k < e; k++) {
    const p = x[k], q = y[k];
    if (p === "-" || q === "-") { const g = p === "-" ? 1 : 2; r.gaps++; if (g !== run) r.gapOpen++; run = g; continue; }
    run = 0;
    if (p === q) { r.same++; r.similar++; continue; }
    r.diff++;
    if (dna) { if (PUR.includes(p) === PUR.includes(q)) r.transitions++; else r.transversions++; }
    else if (blosum62(p, q) > 0) r.similar++;
  }
  r.identity = r.overlap ? r.same / r.overlap : 0;
  r.similarity = r.overlap ? r.similar / r.overlap : 0;
  return r;
}
// Two coding sequences, lined up by their proteins' alignment: each column is "same"
// (identical codon), "syn" (a different codon for the same amino acid, a silent change),
// "non" (a different amino acid) or "gap".  codonsA/B hold one codon per letter of the
// unaligned proteins.  -> {cols: [...], same, syn, non, gap, baseDiffs}
function codonCompare(al, codonsA, codonsB) {
  const cols = [], r = { same: 0, syn: 0, non: 0, gap: 0, baseDiffs: 0 };
  let i = 0, j = 0;
  for (let k = 0; k < al.a.length; k++) {
    const p = al.a[k], q = al.b[k];
    const ca = p === "-" ? null : codonsA[i++], cb = q === "-" ? null : codonsB[j++];
    let kind;
    if (!ca || !cb) kind = "gap";
    else if (ca === cb) kind = "same";
    else { kind = p === q ? "syn" : "non"; for (let t = 0; t < 3; t++) if (ca[t] !== cb[t]) r.baseDiffs++; }
    r[kind]++; cols.push({ kind, ca, cb });
  }
  r.cols = cols;
  return r;
}

// Of a few proteins from each sequence (say their longest ORFs), the pair that looks most
// alike.  When they are small enough, by alignment score: distant relatives such as
// myoglobin and β-globin (a quarter identical) score far above chance.  Otherwise by the
// most runs of 3 amino acids in common, the longer pair on a tie: unrelated proteins
// share only a few by chance.  -> [i, j, score]
function matchOrfs(protsA, protsB, maxCells = 4e6) {
  let cells = 0; for (const p of protsA) for (const q of protsB) cells += p.length * q.length;
  if (cells <= maxCells) {
    let best = [0, 0, -Infinity];
    protsA.forEach((p, i) => protsB.forEach((q, j) => { const s = align(p, q).score; if (s > best[2]) best = [i, j, s]; }));
    return best;
  }
  const grams = p => { const s = new Set(); for (let i = 0; i + 3 <= p.length; i++) s.add(p.substr(i, 3)); return s; };
  const ga = protsA.map(grams), gb = protsB.map(grams);
  let best = [0, 0, -1];
  ga.forEach((A, i) => gb.forEach((B, j) => {
    let k = 0; const [s, l] = A.size < B.size ? [A, B] : [B, A];
    for (const x of s) if (l.has(x)) k++;
    if (k > best[2] || (k === best[2] && protsA[i].length + protsB[j].length > protsA[best[0]].length + protsB[best[1]].length)) best = [i, j, k];
  }));
  return best;
}

// ---- codon usage: how a gene picks among synonymous codons ----
// codons -> { total (sense codons counted), stops, gc3 (GC at third positions), used / sense
// (sense codons used / that exist in this code), top (most used sense codon),
// aas: [{ aa, n, codons: [{ codon, n, share (of its amino acid), rscu, perK (per 1000) }] }] }
// aas holds every amino acid of the code, codons in TCAG order; rscu 1 = an even share.
function codonUsage(codons, code = 1) {
  const t = CODES[code].table, counts = {};
  let total = 0, stops = 0, gc3 = 0;
  for (const c of codons) {
    if (c.length !== 3 || /[^ACGT]/.test(c)) continue;
    if (t[idx(c)] === "*") { stops++; continue; }
    counts[c] = (counts[c] || 0) + 1; total++;
    if (c[2] === "G" || c[2] === "C") gc3++;
  }
  const groups = {};
  for (let i = 0; i < 64; i++) (groups[t[i]] ??= []).push(ORDER[i >> 4] + ORDER[(i >> 2) & 3] + ORDER[i & 3]);
  const aas = Object.entries(groups).filter(([aa]) => aa !== "*").map(([aa, cs]) => {
    const n = cs.reduce((s, c) => s + (counts[c] || 0), 0);
    return { aa, n, codons: cs.map(c => { const k = counts[c] || 0;
      return { codon: c, n: k, share: n ? k / n : 0, rscu: n ? k * cs.length / n : 0, perK: total ? 1000 * k / total : 0 }; }) };
  });
  const sense = aas.reduce((s, a) => s + a.codons.length, 0);
  let top = null; for (const a of aas) for (const c of a.codons) if (c.n && (!top || c.n > top.n)) top = { ...c, aa: a.aa };
  return { total, stops, gc3: total ? gc3 / total : 0, used: Object.keys(counts).length, sense, top, aas };
}

const Bio = { ORDER, CODES, CLASSES, AA, aaInfo, codonIndex: idx, parse, setBase, baseEdits, composition, gcWindows, revcomp, translate,
              orfs, orfProtein, mutations, MUTATION_KINDS, blosum62, align, alignStats, codonCompare, matchOrfs, normEdit, editDelta, applyEdits, editText, diffEdits, proteinChange, codonUsage };
if (typeof module !== "undefined" && module.exports) module.exports = Bio; else root.Bio = Bio;
})(typeof window !== "undefined" ? window : globalThis);
