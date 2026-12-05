// crispr.js: the wet-lab side of the CRISPR tab.  Pure functions, no page code, so the
// tests can run them in Node: find PAMs and score guides, build the sgRNA (spacer +
// scaffold) and the T7 template that transcribes it, design an HDR donor with homology
// arms around a cut, lint a sequence for synthesis, scan for restriction sites, and
// splice the donor in so the result can be decoded back to CATG64 code.
//
// Coordinates.  Every position is on the sequence as given (the "+" strand, the "top"
// strand).  `start`/`end` in results are 1-based and inclusive, the way a genome browser
// shows them.  `cut` is a 0-based *gap* index: the number of bases before the cut, so
// seq.slice(0, cut) + seq.slice(cut) is the uncut sequence.
//
// Works in the page (window.Crispr) and in Node (require).
(function (root) {
"use strict";
const Bio = typeof require !== "undefined" && typeof module !== "undefined" && module.exports
  ? require("./bio.js") : root.Bio;
const revcomp = Bio.revcomp;

// ---- IUPAC matching, for PAMs and restriction sites ----
const IUPAC = { A: "A", C: "C", G: "G", T: "T", R: "AG", Y: "CT", S: "CG", W: "AT", K: "GT",
                M: "AC", B: "CGT", D: "AGT", H: "ACT", V: "ACG", N: "ACGT" };
const matchAt = (seq, pat, i) => {               // does pat (IUPAC) match seq at i?
  if (i < 0 || i + pat.length > seq.length) return false;
  for (let k = 0; k < pat.length; k++) { const s = IUPAC[pat[k]]; if (!s || !s.includes(seq[i + k])) return false; }
  return true;
};
const iupacRe = pat => new RegExp([...pat].map(c => { const s = IUPAC[c] || c; return s.length > 1 ? `[${s}]` : s; }).join(""), "g");

// ---- the nucleases ----
// pam: the PAM, IUPAC.  side: which end of the protospacer the PAM sits on.  spacer: how
// many bases the guide reads.  cut: for blunt enzymes, how many bases from the PAM-proximal
// end of the protospacer the break falls (SpCas9 cuts 3 bp from the PAM, i.e. between
// spacer positions 17 and 18).  For staggered enzymes, cutTop/cutBottom are measured from
// the PAM-distal end and the ends are 5' overhangs.
const NUCLEASES = {
  SpCas9: { label: "SpCas9", pam: "NGG", side: "3'", spacer: 20, blunt: true, cut: 3,
            scaffold: true, note: "The workhorse. PAM 5′-NGG-3′ just after the 20-base protospacer; a blunt double-strand break 3 bp before the PAM." },
  "SpCas9-NG": { label: "SpCas9-NG", pam: "NG", side: "3'", spacer: 20, blunt: true, cut: 3,
            scaffold: true, note: "An engineered SpCas9 that only needs NG, so it reaches AT-rich DNA where NGG is scarce. Lower activity per site than wild-type SpCas9 on NGG." },
  SaCas9: { label: "SaCas9", pam: "NNGRRT", side: "3'", spacer: 21, blunt: true, cut: 3,
            scaffold: true, note: "From Staphylococcus aureus: smaller protein (fits one AAV), longer PAM 5′-NNGRRT-3′, 21-base spacer. Its sgRNA scaffold is its own, not SpCas9's." },
  AsCas12a: { label: "AsCas12a (Cpf1)", pam: "TTTV", side: "5'", spacer: 23, blunt: false,
            cutTop: 18, cutBottom: 23, scaffold: false,
            note: "PAM 5′-TTTV-3′ comes before the protospacer, the guide is a single crRNA with no tracrRNA, and the cut is staggered: 5-base 5′ overhangs, not a blunt end." },
};

// ---- finding guides ----
// Every protospacer+PAM in `seq`, on both strands.  opt.circular searches across the join
// too (a plasmid has no ends).  -> [{strand, spacer, pam, start, end, pamStart, pamEnd,
// cut, cutTop, cutBottom, overhang, gc}] in + strand order.
function sites(seq, nuclease = "SpCas9", opt = {}) {
  const N = NUCLEASES[nuclease]; if (!N) throw new Error("unknown nuclease: " + nuclease);
  const n = seq.length, out = [];
  const span = N.pam.length + N.spacer;
  const work = opt.circular ? seq + seq.slice(0, Math.min(span, n)) : seq;
  const wrap = i => ((i % n) + n) % n;            // + coords, 1-based output wraps too
  for (const strand of ["+", "-"]) {
    const s = strand === "+" ? work : revcomp(work);
    const m = s.length;
    for (let i = 0; i + span <= m; i++) {
      // in this strand's own coordinates the PAM is at pamI and the protospacer at protoI
      const pamI = N.side === "3'" ? i + N.spacer : i, protoI = N.side === "3'" ? i : i + N.pam.length;
      if (!matchAt(s, N.pam, pamI)) continue;
      const spacer = s.substr(protoI, N.spacer), pam = s.substr(pamI, N.pam.length);
      if (/[^ACGT]/.test(spacer + pam)) continue;       // skip N and other ambiguous letters
      // back to + strand coordinates
      const to = k => strand === "+" ? k : m - k;       // a gap index on this strand -> + strand
      const a = strand === "+" ? protoI : m - (protoI + N.spacer);     // protospacer start, 0-based +
      if (a >= n) continue;                              // wholly inside the duplicated tail
      const pa = strand === "+" ? pamI : m - (pamI + N.pam.length);
      const g = { strand, spacer, pam, start: wrap(a) + 1, end: wrap(a + N.spacer - 1) + 1,
                  pamStart: wrap(pa) + 1, pamEnd: wrap(pa + N.pam.length - 1) + 1,
                  gc: (spacer.match(/[GC]/g) || []).length / spacer.length };
      if (N.blunt) {
        const c = N.side === "3'" ? protoI + N.spacer - N.cut : protoI + N.cut;   // gap on this strand
        g.cut = wrap(to(c)); g.cutTop = g.cut; g.cutBottom = g.cut; g.overhang = 0;
      } else {                                           // staggered: 5' overhangs
        const t = protoI + N.cutTop, b = protoI + N.cutBottom;
        const T = to(t), B = to(b);
        g.cutTop = wrap(strand === "+" ? T : B); g.cutBottom = wrap(strand === "+" ? B : T);
        g.cut = g.cutTop; g.overhang = N.cutBottom - N.cutTop;
      }
      out.push(g);
    }
  }
  const seen = new Set();
  return out.filter(g => { const k = g.strand + g.start + g.spacer; if (seen.has(k)) return false; seen.add(k); return true; })
            .sort((x, y) => x.start - y.start || (x.strand < y.strand ? -1 : 1));
}

// sites() again on the same sequence, from a small cache: scoring a whole target asks for
// the off-targets of every guide, and each of those would otherwise rescan everything.
const siteCache = [];
function sitesCached(seq, nuclease, circular) {
  let h = 0;                      // the whole sequence, hashed: a donor differs from its
  for (let i = 0; i < seq.length; i++) h = (h * 31 + seq.charCodeAt(i)) | 0;   // target only in the middle
  const key = `${nuclease}|${circular ? 1 : 0}|${seq.length}|${h}|${seq.slice(0, 24)}`;
  const hit = siteCache.find(c => c.key === key);
  if (hit) return hit.val;
  const val = sites(seq, nuclease, { circular });
  siteCache.unshift({ key, val });
  siteCache.length = Math.min(siteCache.length, 6);
  return val;
}

// ---- off-target search ----
// Mismatches close to the PAM hurt an off-target far more than mismatches at the far end,
// so a hit with its mismatches in the "seed" is unlikely to be cut.  These are the CFD-style
// positional weights, PAM-distal (position 1) to PAM-proximal (position 20): roughly how
// much activity survives one mismatch there.  Used only to rank hits, never as a promise.
const MM_WEIGHT = [0.9, 0.85, 0.8, 0.8, 0.75, 0.7, 0.7, 0.65, 0.6, 0.5,
                   0.45, 0.4, 0.35, 0.3, 0.25, 0.2, 0.15, 0.1, 0.07, 0.05];
const weightFor = (pos, len) => MM_WEIGHT[Math.min(MM_WEIGHT.length - 1,
  Math.round((pos / Math.max(1, len - 1)) * (MM_WEIGHT.length - 1)))];
// Hits for `spacer` anywhere in the given sequences, up to maxMm mismatches, each with a
// valid PAM.  seqs: [{name, seq, circular}] or a bare string.  -> [{name, strand, start,
// match, pam, mm, at: [positions, 0-based from the PAM-distal end], risk}] worst first.
function offTargets(spacer, seqs, nuclease = "SpCas9", opt = {}) {
  const maxMm = opt.maxMm ?? 3, N = NUCLEASES[nuclease];
  const list = (typeof seqs === "string" ? [{ name: "target", seq: seqs }] : seqs).filter(s => s && s.seq);
  const out = [];
  for (const rec of list) {
    for (const g of sitesCached(rec.seq, nuclease, rec.circular)) {
      if (g.spacer.length !== spacer.length) continue;
      const at = [];
      for (let k = 0; k < spacer.length; k++) if (g.spacer[k] !== spacer[k]) { at.push(k); if (at.length > maxMm) break; }
      if (at.length > maxMm) continue;
      // position from the PAM-distal end, for the weights
      let risk = 1;
      for (const k of at) risk *= weightFor(N.side === "3'" ? k : spacer.length - 1 - k, spacer.length);
      out.push({ name: rec.name || "target", strand: g.strand, start: g.start, end: g.end,
                 match: g.spacer, pam: g.pam, mm: at.length, at, cut: g.cut,
                 risk: at.length ? risk : 1, onTarget: at.length === 0 });
    }
  }
  return out.sort((a, b) => b.risk - a.risk || a.mm - b.mm);
}

// ---- scoring a guide ----
// A transparent rule-based score, NOT a trained model.  Published predictors (Doench 2016
// "Rule Set 2", DeepSpCas9) are machine-learned on thousands of measured guides and do
// better; this is a checklist of the rules everyone agrees on, so every point lost names
// itself.  Treat it as "nothing obviously wrong", not as predicted activity.
const RULES = [
  { id: "gc", penalty: 25, test: g => g.gc < 0.3 || g.gc > 0.8,
    why: g => `GC ${Math.round(g.gc * 100)}% is outside 30–80%: ${g.gc < 0.3 ? "a weak, floppy guide" : "it binds too tightly and tolerates mismatches"}` },
  { id: "gc-ideal", penalty: 8, test: g => (g.gc < 0.4 || g.gc > 0.7) && g.gc >= 0.3 && g.gc <= 0.8,
    why: g => `GC ${Math.round(g.gc * 100)}% is usable but outside the 40–70% sweet spot` },
  { id: "polyT", penalty: 30, test: g => /TTTT/.test(g.spacer),
    why: () => "TTTT in the spacer: a run of U's is a transcription terminator, so the sgRNA comes out truncated" },
  { id: "homopolymer", penalty: 10, test: g => /(.)\1{3,}/.test(g.spacer) && !/TTTT/.test(g.spacer),
    why: g => `a run of ${/(.)\1{3,}/.exec(g.spacer)[0]}: repeats line up out of register and lower activity` },
  { id: "gg-pam", penalty: 0, bonus: 8, test: g => /[G]$/.test(g.spacer),
    why: () => "G right before the PAM: the most favourable base there" },
  { id: "purine-end", penalty: 6, test: g => !/[AG]$/.test(g.spacer),
    why: () => "a pyrimidine (C or T) right before the PAM is the least favourable base there" },
  { id: "gc-seed", penalty: 8, test: g => { const s = g.spacer.slice(-8); return (s.match(/[GC]/g) || []).length < 2; },
    why: () => "almost no G or C in the 8 bases next to the PAM, where binding starts" },
  { id: "selfcomp", penalty: 10, test: g => hairpin(g.spacer) >= 7,
    why: g => `a ${hairpin(g.spacer)}-base self-complementary stem: the guide folds back on itself instead of on its target` },
];
// the longest stem the sequence can form with itself (a crude hairpin check)
function hairpin(s) {
  const rc = revcomp(s); let best = 0;
  for (let len = Math.min(12, s.length >> 1); len > best; len--)
    for (let i = 0; i + len <= s.length; i++)
      if (rc.includes(s.substr(i, len))) { best = len; break; }
  return best;
}
// g: a site from sites().  opt.offTargets: hits from offTargets() for this guide.
// -> the same guide with {score, notes: [{level, text}]}.
function score(g, opt = {}) {
  let s = 100; const notes = [];
  for (const r of RULES) {
    if (!r.test(g)) continue;
    if (r.bonus) { notes.push({ level: "good", text: r.why(g), rule: r.id }); continue; }
    s -= r.penalty;
    notes.push({ level: r.penalty >= 20 ? "bad" : "warn", text: r.why(g), rule: r.id, cost: r.penalty });
  }
  const off = (opt.offTargets || []).filter(o => !o.onTarget);
  if (off.length) {
    const worst = off[0], near = off.filter(o => o.risk > 0.1).length;
    const cost = Math.min(35, Math.round(off.reduce((t, o) => t + o.risk, 0) * 40));
    s -= cost;
    notes.push({ level: near ? "bad" : "warn", rule: "offtarget", cost,
      text: `${off.length} other place${off.length === 1 ? "" : "s"} in the DNA you gave it match with ${off.length === 1 ? `${worst.mm} mismatch${worst.mm === 1 ? "" : "es"}` : `up to ${Math.min(...off.map(o => o.mm))} mismatches`} and a usable PAM`
            + (near ? `; ${near} of them with the mismatches far from the PAM, where they are tolerated` : "; all with mismatches near the PAM, where they are not tolerated") });
  }
  if (!notes.some(n => n.level !== "good")) notes.push({ level: "good", text: "no rule broken", rule: "clean" });
  return { ...g, score: Math.max(0, Math.min(100, s)), notes };
}
// sites() + offTargets() + score(), sorted best first.  opt.also: extra sequences (the
// vector backbone, say) to search for off-targets.
function guides(seq, nuclease = "SpCas9", opt = {}) {
  const pool = [{ name: "target", seq, circular: opt.circular }, ...(opt.also || [])];
  return sites(seq, nuclease, opt)
    .map(g => score(g, { offTargets: offTargets(g.spacer, pool, nuclease, opt) }))
    .sort((a, b) => b.score - a.score || Math.abs((opt.near ?? 0) - a.cut) - Math.abs((opt.near ?? 0) - b.cut));
}
// The guides that cut closest to `at` (a gap index), best score first within `window` bases.
function guidesNear(seq, at, nuclease = "SpCas9", opt = {}) {
  const w = opt.window ?? 40;
  const d = c => { const n = seq.length; const raw = Math.abs(c - at); return opt.circular ? Math.min(raw, n - raw) : raw; };
  return guides(seq, nuclease, opt).filter(g => d(g.cut) <= w)
    .map(g => ({ ...g, distance: d(g.cut) }))
    .sort((a, b) => b.score - a.score || a.distance - b.distance);
}

// ---- the sgRNA itself ----
// The SpCas9 single-guide RNA: the spacer, then the scaffold that Cas9 holds onto (the
// crRNA repeat and tracrRNA fused into one molecule, Jinek 2012 / Mali 2013).
const SCAFFOLD = {
  SpCas9: { seq: "GTTTTAGAGCTAGAAATAGCAAGTTAAAATAAGGCTAGTCCGTTATCAACTTGAAAAAGTGGCACCGAGTCGGTGC",
            label: "SpCas9 sgRNA scaffold",
            note: "The standard scaffold: lower stem, bulge, upper stem, nexus and two 3′ hairpins." },
  "SpCas9-NG": { ref: "SpCas9" },
  "SpCas9-F+E": { seq: "GTTTAAGAGCTATGCTGGAAACAGCATAGCAAGTTTAAATAAGGCTAGTCCGTTATCAACTTGAAAAAGTGGCACCGAGTCGGTGC",
            label: "SpCas9 sgRNA scaffold, F+E",
            note: "Chen 2013: the fourth T of the lower stem flipped to A (so U4-A flips out a transcription-terminator-like run) and the stem extended by 5 bp. Usually gives more signal, and it is what most imaging and screening work uses now." },
  SaCas9: { seq: "GTTTTAGTACTCTGGAAACAGAATCTACTAAAACAAGGCAAAATGCCGTGTTTATCTCGTCAACTTGTTGGCGAGAT",
            label: "SaCas9 sgRNA scaffold",
            note: "SaCas9 needs its own scaffold; the SpCas9 one does not work with it." },
};
const scaffoldFor = n => { const s = SCAFFOLD[n]; return s && (s.ref ? { ...SCAFFOLD[s.ref], label: SCAFFOLD[s.ref].label } : s); };
const T7 = "TAATACGACTCACTATAG";              // the last G is the first base transcribed
// The RNA molecule to order or transcribe.  opt.scaffold picks a variant key, opt.dna
// returns it as DNA.  -> {spacer, scaffold, rna, dna, length, addedG, notes}
function sgRNA(spacer, nuclease = "SpCas9", opt = {}) {
  const N = NUCLEASES[nuclease] || NUCLEASES.SpCas9;
  spacer = spacer.toUpperCase().replace(/U/g, "T");
  if (!N.scaffold) {                                    // Cas12a: one crRNA, no tracrRNA
    const dr = "AATTTCTACTCTTGTAGAT";                   // AsCas12a direct repeat, 5' of the spacer
    const dna = dr + spacer;
    return { spacer, scaffold: dr, scaffoldLabel: "AsCas12a crRNA direct repeat", at: "5'",
             dna, rna: dna.replace(/T/g, "U"), length: dna.length, addedG: "",
             notes: ["Cas12a guides are a single crRNA: a 19-base direct repeat, then the spacer. No tracrRNA and no sgRNA scaffold."] };
  }
  const sc = scaffoldFor(opt.scaffold || nuclease) || scaffoldFor("SpCas9");
  const notes = [];
  let addedG = "";
  if (opt.forT7 && spacer[0] !== "G") {                 // T7 starts at a G and needs it
    addedG = "G";
    notes.push("The spacer does not start with G, so a G was added at the 5′ end (a 21-base guide). T7 RNA polymerase starts at the G of its promoter, and a 5′ G is also what the U6 promoter wants. An extra 5′ G is standard practice and usually costs little activity.");
  }
  const dna = addedG + spacer + sc.seq;
  if (/TTTT/.test(spacer)) notes.push("TTTT inside the spacer will cut the transcript short: pick another guide.");
  return { spacer, added: addedG, addedG, scaffold: sc.seq, scaffoldLabel: sc.label, scaffoldNote: sc.note,
           at: "3'", dna, rna: dna.replace(/T/g, "U"), length: dna.length, notes };
}
// Everything needed to make that RNA by in-vitro transcription: the double-stranded T7
// template, and the two overlapping oligos that build it without a plasmid.
// -> {top, bottom, oligos: [{name, seq, length}], transcript, note}
function ivt(spacer, nuclease = "SpCas9", opt = {}) {
  const g = sgRNA(spacer, nuclease, { ...opt, forT7: true });
  const term = opt.terminator === false ? "" : "TTTT";       // a run of U's ends transcription
  const top = T7 + g.dna.replace(/^G/, (m, i) => g.addedG ? "" : m) + term;
  // the transcript starts at the promoter's G; if we added our own G, the promoter's G is it
  const transcript = (g.addedG ? g.dna : g.dna).replace(/T/g, "U");
  const anneal = opt.anneal ?? 20;
  const half = Math.ceil((top.length + anneal) / 2);
  return { top, bottom: revcomp(top), length: top.length, transcript,
           promoter: T7, terminator: term, spacer: g.spacer, scaffoldLabel: g.scaffoldLabel,
           oligos: [{ name: "sgRNA-T7-F", seq: top.slice(0, half), length: half },
                    { name: "sgRNA-T7-R", seq: revcomp(top.slice(top.length - half)), length: half }],
           anneal,
           notes: [...g.notes,
             `Anneal the two oligos (they overlap by ${2 * half - top.length} bases), fill in with a polymerase, and transcribe with T7. Or order the ${top.length}-base template as one double-stranded fragment.`,
             "The transcript starts at the G of the T7 promoter, so the RNA begins with the spacer's own G where it has one."] };
}

// ---- the HDR donor ----
// Insert `insert` at the break, with homology arms copied from the target either side.
// The cell (or the yeast/E. coli recombination machinery, or a Gibson reaction in a tube)
// lines the arms up with the cut ends and copies the insert in between.
// opt: {arm = 500, circular, guide (to check the PAM survives), blockPam = true, name}
// -> {left, right, insert, seq, arm, cut, length, recut: [...], pamBlock, edited, notes}
function donor(target, cut, insert, opt = {}) {
  const n = target.length, arm = opt.arm ?? 500;
  const circular = !!opt.circular;
  if (cut < 0 || cut > n) throw new Error(`cut ${cut} is outside the target (${n} bases)`);
  const grab = (from, len) => {                       // len bases starting at `from`, wrapping if circular
    if (!circular) { const a = Math.max(0, Math.min(n, from)), b = Math.max(a, Math.min(n, from + len)); return target.slice(a, b); }
    let s = ""; for (let k = 0; k < len; k++) s += target[((from + k) % n + n) % n];
    return s;
  };
  const left = grab(cut - arm, arm), right = grab(cut, arm);
  const notes = [];
  if (!circular && (left.length < arm || right.length < arm))
    notes.push(`The target runs out: the arms are ${left.length} and ${right.length} bases, not ${arm}. For a plasmid tick "circular" so the arms can cross the join.`);
  let ins = insert, pamBlock = null;
  // Does the donor hand Cas9 an intact protospacer+PAM again?  If the break is inside the
  // protospacer the insert splits it and the answer is no, which is what you want.
  const edited = grab(cut - arm, arm) + ins + grab(cut, arm);
  const nuclease = opt.nuclease || "SpCas9";
  let recut = [];
  if (opt.guide) {
    recut = offTargets(opt.guide.spacer, [{ name: "donor", seq: edited }], nuclease, { maxMm: 0 })
      .filter(o => o.onTarget);
    if (recut.length && (opt.blockPam ?? true)) {
      // kill the PAM of the first re-cut site by changing its invariant bases
      const site = recut[0];
      const b = blockPam(edited, site, nuclease);
      if (b) {
        pamBlock = b;
        // the change lands in an arm or in the insert; re-derive the pieces from the blocked copy
        const blocked = b.seq;
        const L = blocked.slice(0, left.length), I = blocked.slice(left.length, left.length + ins.length),
              R = blocked.slice(left.length + ins.length);
        notes.push(`The donor rebuilt the protospacer and its PAM, so Cas9 would cut the repaired DNA again. ${b.note}`);
        return finish(L, I, R, blocked, b);
      }
      notes.push("The donor rebuilds the protospacer and its PAM and no PAM-blocking change was found: pick another guide, or mutate the PAM by hand.");
    }
  }
  return finish(left, ins, right, edited, null);

  function finish(L, I, R, ed, b) {
    const seq = L + I + R;
    return { left: L, right: R, insert: I, seq, length: seq.length, arm, cut, circular,
             edited: ed, recut, pamBlock: b,
             notes: [...notes,
               `Arms of ${L.length} and ${R.length} bases around a ${I.length}-base insert: a ${seq.length}-base double-stranded donor.`,
               L.length >= 300 ? "Arms this long suit a PCR product or a plasmid donor and give the best knock-in rates for a big insert."
                               : "Short arms like these are for a single-stranded oligo (ssODN) or a Gibson/HiFi assembly, not for cell-based HDR of a big insert."] };
  }
}
// Change the PAM so the enzyme cannot come back.  Returns {seq, at, from, to, note} or null.
function blockPam(seq, site, nuclease = "SpCas9") {
  const N = NUCLEASES[nuclease];
  const pamLen = N.pam.length;
  // where the PAM sits, 0-based on `seq`, and on which strand it reads
  const protoStart = site.strand === "+" ? site.start - 1 : site.end - N.spacer;
  const at = N.side === "3'"
    ? (site.strand === "+" ? protoStart + N.spacer : protoStart - pamLen)
    : (site.strand === "+" ? protoStart - pamLen : protoStart + N.spacer);
  if (at < 0 || at + pamLen > seq.length) return null;
  const before = seq.substr(at, pamLen);
  // the invariant positions of the PAM (not N) are the ones worth breaking
  const fixed = [...N.pam].map((c, k) => [c, k]).filter(([c]) => IUPAC[c].length < 4);
  for (const [c, k] of fixed) {
    const cur = site.strand === "+" ? seq[at + k] : revcomp(seq.substr(at, pamLen))[k];
    for (const b of "ACGT") {
      if (IUPAC[c].includes(b)) continue;                 // must leave the PAM's alphabet
      const put = site.strand === "+" ? b : revcomp(b);
      const i = site.strand === "+" ? at + k : at + pamLen - 1 - k;
      const out = seq.slice(0, i) + put + seq.slice(i + 1);
      if (offTargets(site.match, [{ name: "x", seq: out }], nuclease, { maxMm: 0 }).some(o => o.onTarget)) continue;
      return { seq: out, at: i, from: seq[i], to: put, pamBefore: before,
               pamAfter: site.strand === "+" ? out.substr(at, pamLen) : revcomp(out.substr(at, pamLen)),
               note: `Base ${i + 1} of the donor was changed ${seq[i]}→${put}, which breaks the PAM (${site.strand === "+" ? before : revcomp(before)} → ${site.strand === "+" ? out.substr(at, pamLen) : revcomp(out.substr(at, pamLen))}) so the repaired DNA is no longer a target. In a coding region you would pick a synonymous change instead.` };
    }
  }
  return null;
}
// What the DNA looks like after the cut is repaired from the donor: the target with the
// insert (and any PAM-blocking change) in place.  -> {seq, insertAt, insertEnd}
function splice(target, cut, don, opt = {}) {
  const n = target.length, circular = !!opt.circular;
  const armL = don.left.length, armR = don.right.length;
  // the donor's arms replace the target's own copies of them
  const from = cut - armL, to = cut + armR;
  if (!circular) {
    const a = Math.max(0, from), b = Math.min(n, to);
    return { seq: target.slice(0, a) + don.seq + target.slice(b), insertAt: a + armL, insertEnd: a + armL + don.insert.length };
  }
  let keep = "";                                          // the target outside the arms, rotated to start at `to`
  for (let k = 0; k < n - (to - from); k++) keep += target[((to + k) % n + n) % n];
  return { seq: don.seq + keep, insertAt: armL, insertEnd: armL + don.insert.length, rotated: ((to % n) + n) % n };
}

// ---- making the DNA: synthesis linting and fragments ----
// What a synthesis house will complain about.  CATG64 genomes are unusual DNA: one codon
// per opcode with no synonyms, so the usual fix (swap in a synonymous codon) is not
// available -- the only way to break a run is to change the program.
function lint(seq, opt = {}) {
  const n = seq.length, out = [];
  const gc = (seq.match(/[GC]/g) || []).length / (n || 1);
  const add = (level, id, text, extra) => out.push({ level, id, text, ...extra });
  if (gc < 0.25) add("bad", "gc-low", `Overall GC is ${(gc * 100).toFixed(1)}%. Below about 25% most vendors will not guarantee the synthesis: AT-rich DNA melts apart during assembly and is hard to sequence.`);
  else if (gc < 0.35) add("warn", "gc-low", `Overall GC is ${(gc * 100).toFixed(1)}%, below the 35–65% band vendors like. Expect a surcharge or a longer turnaround.`);
  else if (gc > 0.65) add(gc > 0.75 ? "bad" : "warn", "gc-high", `Overall GC is ${(gc * 100).toFixed(1)}%, above the 35–65% band: GC-rich DNA forms structures that stall the polymerase.`);
  // GC in 100-base windows: a vendor checks local as well as overall GC
  const w = Math.min(100, n); let worstLo = null, worstHi = null;
  if (n >= w && w > 0) {
    let k = 0; for (let i = 0; i < w; i++) if (seq[i] === "G" || seq[i] === "C") k++;
    const check = (i, k) => { const f = k / w;
      if (f <= (worstLo?.gc ?? 1)) worstLo = { start: i + 1, end: i + w, gc: f };
      if (f >= (worstHi?.gc ?? 0)) worstHi = { start: i + 1, end: i + w, gc: f }; };
    check(0, k);
    for (let i = w; i < n; i++) { k += (seq[i] === "G" || seq[i] === "C") - (seq[i - w] === "G" || seq[i - w] === "C"); check(i - w + 1, k); }
    if (worstLo && worstLo.gc < 0.2) add("warn", "gc-window", `A ${w}-base window at ${worstLo.start}–${worstLo.end} is only ${(worstLo.gc * 100).toFixed(0)}% GC. Local stretches this AT-rich are where assembly fails even when the overall GC is fine.`, { span: worstLo });
    if (worstHi && worstHi.gc > 0.8) add("warn", "gc-window", `A ${w}-base window at ${worstHi.start}–${worstHi.end} is ${(worstHi.gc * 100).toFixed(0)}% GC.`, { span: worstHi });
  }
  // homopolymers
  const runs = [];
  for (const m of seq.matchAll(/(.)\1{5,}/g)) runs.push({ base: m[1], length: m[0].length, start: m.index + 1, end: m.index + m[0].length });
  runs.sort((a, b) => b.length - a.length);
  const bad = runs.filter(r => r.length >= 10), warn = runs.filter(r => r.length >= 6 && r.length < 10);
  if (bad.length) add("bad", "homopolymer", `${bad.length} run${bad.length === 1 ? "" : "s"} of 10 or more identical bases, the longest ${bad[0].length} × ${bad[0].base} at ${bad[0].start}–${bad[0].end}. Vendors refuse runs past about 10 (polymerases slip and lose count), and Sanger reads come out unreadable after one.`, { runs: bad.slice(0, 20), worst: bad[0] });
  else if (warn.length) add("warn", "homopolymer", `${warn.length} run${warn.length === 1 ? "" : "s"} of 6–9 identical bases, the longest ${warn[0].length} × ${warn[0].base} at ${warn[0].start}–${warn[0].end}.`, { runs: warn.slice(0, 20), worst: warn[0] });
  // direct repeats: the longest sequence that appears twice (sampled, so it stays fast)
  const rep = longestRepeat(seq, opt.repeatMin ?? 20);
  if (rep) add(rep.length >= 60 ? "bad" : "warn", "repeat", `A ${rep.length}-base stretch appears twice, at ${rep.a + 1} and ${rep.b + 1}. Repeats this long make the fragments assemble in the wrong order and recombine out in the cell.`, { repeat: rep });
  if (n > 3000) add("note", "length", `${n} bases is past the usual single-fragment limit (about 1.8–3 kb for a gBlock-style fragment). It has to be ordered as overlapping pieces and assembled, or cloned into a vector.`);
  return { gc, length: n, runs, worstWindow: { low: worstLo, high: worstHi }, repeat: rep, findings: out,
           ok: !out.some(f => f.level === "bad") };
}
// the longest sequence of at least `min` bases that occurs twice, by hashing k-mers
function longestRepeat(seq, min = 20) {
  const n = seq.length; if (n < 2 * min) return null;
  let best = null;
  for (let k = Math.min(200, n >> 1); k >= min; k = Math.floor(k / 2)) {
    const seen = new Map();
    for (let i = 0; i + k <= n; i++) {
      const s = seq.substr(i, k), j = seen.get(s);
      if (j !== undefined) {                      // extend the match as far as it goes
        let a = j, b = i, len = k;
        while (b + len < n && seq[a + len] === seq[b + len]) len++;
        if (!best || len > best.length) best = { a, b, length: len, seq: seq.substr(a, Math.min(len, 60)) };
        break;
      }
      seen.set(s, i);
    }
    if (best) break;
  }
  return best;
}
// Cut a long insert into fragments that can be ordered and assembled, each overlapping the
// next so Gibson/HiFi assembly can stitch them.  opt: {max = 1500, overlap = 30, circular}
// -> {fragments: [{n, name, start, end, seq, length, gc, tm}], overlap, note}
function fragments(seq, opt = {}) {
  const max = opt.max ?? 1500, ov = opt.overlap ?? 30, n = seq.length;
  const count = Math.max(1, Math.ceil((n - ov) / (max - ov)));
  const step = Math.ceil((n - ov) / count);
  const out = [];
  for (let i = 0; i < count; i++) {
    const s = i * step, e = Math.min(n, s + step + ov);
    const f = seq.slice(s, e);
    out.push({ n: i + 1, name: `${opt.name || "insert"}-f${i + 1}`, start: s + 1, end: e, seq: f, length: f.length,
               gc: (f.match(/[GC]/g) || []).length / (f.length || 1),
               junction: e < n ? { seq: seq.slice(e - ov, e), tm: tm(seq.slice(e - ov, e)) } : null });
  }
  return { fragments: out, overlap: ov, count,
           note: count === 1 ? `${n} bases fits in one synthetic fragment.`
             : `${count} fragments of about ${step + ov} bases, each sharing its last ${ov} bases with the next one. Assemble them in order (Gibson, HiFi or In-Fusion); the shared ends tell the reaction how they fit together.` };
}
// Melting temperature, nearest-neighbour (SantaLucia 1998 unified parameters) with his
// salt correction on the entropy, for 50 mM Na+ and 250 nM of each strand.  Within a few
// degrees of what a vendor's calculator says -- enough to check that assembly junctions
// and primers are in range, not enough to set an annealing temperature by.
const NN = { AA: [-7.9, -22.2], AT: [-7.2, -20.4], TA: [-7.2, -21.3], CA: [-8.5, -22.7],
             GT: [-8.4, -22.4], CT: [-7.8, -21.0], GA: [-8.2, -22.2], CG: [-10.6, -27.2],
             GC: [-9.8, -24.4], GG: [-8.0, -19.9] };
const nnPair = p => NN[p] || NN[revcomp(p)] || [0, 0];
function tm(s, opt = {}) {
  s = s.toUpperCase(); if (s.length < 2 || /[^ACGT]/.test(s)) return null;
  let dh = 0, ds = 0;
  for (let i = 0; i + 2 <= s.length; i++) { const [h, e] = nnPair(s.substr(i, 2)); dh += h; ds += e; }
  const init = b => b === "G" || b === "C" ? [0.1, -2.8] : [2.3, 4.1];     // helix initiation
  for (const b of [s[0], s[s.length - 1]]) { const [h, e] = init(b); dh += h; ds += e; }
  const conc = opt.conc ?? 250e-9, na = opt.na ?? 0.05;
  ds += 0.368 * (s.length - 1) * Math.log(na);          // SantaLucia's salt correction, on dS
  return (dh * 1000) / (ds + 1.987 * Math.log(conc / 4)) - 273.15;   // /4: not self-complementary
}
// Primers to amplify a region, with optional tails for Gibson assembly into a cut vector.
function primers(seq, from, to, opt = {}) {
  const len = opt.length ?? 20;
  const f = seq.slice(from, from + len), r = revcomp(seq.slice(to - len, to));
  const mk = (name, body, tail) => ({ name, tail: tail || "", body, seq: (tail || "") + body,
                                      length: (tail || "").length + body.length, tm: tm(body) });
  return [mk((opt.name || "amp") + "-F", f, opt.tailF), mk((opt.name || "amp") + "-R", r, opt.tailR)];
}

// ---- restriction sites ----
// site: the recognition sequence (IUPAC).  top/bottom: where the cuts fall, counted in
// bases from the start of the recognition sequence.  Type IIS enzymes cut outside their
// site, which is what Golden Gate uses.
const ENZYMES = [
  ["EcoRI", "GAATTC", 1, 5], ["BamHI", "GGATCC", 1, 5], ["HindIII", "AAGCTT", 1, 5],
  ["XhoI", "CTCGAG", 1, 5], ["SalI", "GTCGAC", 1, 5], ["XbaI", "TCTAGA", 1, 5],
  ["SpeI", "ACTAGT", 1, 5], ["NheI", "GCTAGC", 1, 5], ["AvrII", "CCTAGG", 1, 5],
  ["BglII", "AGATCT", 1, 5], ["AgeI", "ACCGGT", 1, 5], ["MluI", "ACGCGT", 1, 5],
  ["NotI", "GCGGCCGC", 2, 6], ["AscI", "GGCGCGCC", 2, 6], ["NcoI", "CCATGG", 2, 4],
  ["NdeI", "CATATG", 2, 4], ["ClaI", "ATCGAT", 2, 4], ["PstI", "CTGCAG", 5, 1],
  ["KpnI", "GGTACC", 5, 1], ["SacI", "GAGCTC", 5, 1], ["ApaI", "GGGCCC", 5, 1],
  ["PacI", "TTAATTAA", 5, 3], ["EcoRV", "GATATC", 3, 3], ["SmaI", "CCCGGG", 3, 3],
  ["PmeI", "CACGTG", 3, 3], ["SspI", "AATATT", 3, 3],
  ["BsaI", "GGTCTC", 7, 11, "IIS"], ["BsmBI", "CGTCTC", 7, 11, "IIS"],
  ["BbsI", "GAAGAC", 8, 12, "IIS"], ["SapI", "GCTCTTC", 8, 11, "IIS"],
].map(([name, site, top, bottom, kind]) => ({ name, site, top, bottom, kind: kind || "II",
  palindromic: site === revcomp(site), overhang: bottom - top }));
// Where each enzyme cuts `seq`.  opt.only: a list of names.  opt.circular wraps.
// -> [{name, site, kind, overhang, hits: [{strand, at, top, bottom}]}] with hits.length > 0
// first, then the enzymes that do not cut at all (useful: those are the ones you can use).
function digest(seq, opt = {}) {
  const n = seq.length, circular = !!opt.circular;
  const hay = circular ? seq + seq.slice(0, 11) : seq;
  const list = opt.only ? ENZYMES.filter(e => opt.only.includes(e.name)) : ENZYMES;
  return list.map(e => {
    const hits = [];
    for (const strand of e.palindromic ? ["+"] : ["+", "-"]) {
      const pat = strand === "+" ? e.site : revcomp(e.site);
      for (const m of hay.matchAll(iupacRe(pat))) {
        if (m.index >= n) continue;
        const at = m.index;
        const top = strand === "+" ? at + e.top : at + e.site.length - e.bottom;
        const bottom = strand === "+" ? at + e.bottom : at + e.site.length - e.top;
        if (!circular && (top > n || bottom > n)) continue;
        hits.push({ strand, at: at + 1, end: ((at + e.site.length - 1) % n) + 1, top: top % n, bottom: bottom % n });
      }
    }
    hits.sort((a, b) => a.at - b.at);
    return { ...e, hits, cuts: hits.length };
  }).sort((a, b) => (b.cuts > 0) - (a.cuts > 0) || a.cuts - b.cuts || a.name.localeCompare(b.name));
}
// Enzymes that cut the vector exactly once and never cut the insert: where to open a plasmid.
function uniqueCutters(vector, insert, opt = {}) {
  const v = digest(vector, { circular: opt.circular ?? true }), i = insert ? digest(insert) : [];
  const byName = Object.fromEntries(i.map(e => [e.name, e.cuts]));
  return v.filter(e => e.cuts === 1 && !byName[e.name]).map(e => ({ ...e, at: e.hits[0].at }));
}

// ---- showing double-stranded DNA ----
// Lay a duplex out in blocks for display: the top strand 5'→3' with the bottom strand
// beneath it 3'→5', the way it is drawn on paper.  marks: [{start, end, label, cls}] with
// 1-based inclusive positions, drawn as a ruler line under the pair.
// -> {width, rows: [{start, end, top, bottom, mark}]}
function duplex(seq, opt = {}) {
  const w = opt.width ?? 60, rows = [], n = seq.length;
  const bottom = [...seq].map(b => Bio.revcomp(b)).join("");     // complement, left to right
  const marks = opt.marks || [];
  for (let i = 0; i < n; i += w) {
    const t = seq.slice(i, i + w), b = bottom.slice(i, i + w);
    let mark = null;
    if (marks.length) {
      const line = new Array(t.length).fill(" ");
      for (const m of marks) for (let k = Math.max(m.start - 1, i); k <= Math.min(m.end - 1, i + t.length - 1); k++)
        line[k - i] = m.ch || "=";
      const s = line.join("");
      if (s.trim()) mark = s;
    }
    rows.push({ start: i + 1, end: i + t.length, top: t, bottom: b, mark });
  }
  return { width: w, length: n, rows, marks };
}
// A cut, drawn: the two ends the nuclease leaves, with any 5' overhang shown.
// -> {left: {top, bottom}, right: {top, bottom}, overhang, blunt, text}
function ends(seq, g, opt = {}) {
  const pad = opt.pad ?? 12, n = seq.length;
  const bottomOf = s => [...s].map(b => Bio.revcomp(b)).join("");
  const a = Math.max(0, Math.min(g.cutTop, g.cutBottom)), b = Math.min(n, Math.max(g.cutTop, g.cutBottom));
  const over = b - a;
  const Lt = seq.slice(Math.max(0, a - pad), a), Rt = seq.slice(b, Math.min(n, b + pad));
  const mid = seq.slice(a, b);
  // a 5' overhang: the top strand is longer on the right piece, the bottom on the left
  const left = { top: Lt + (g.cutTop <= g.cutBottom ? "" : mid), bottom: bottomOf(Lt + (g.cutTop <= g.cutBottom ? mid : "")) };
  const right = { top: (g.cutTop <= g.cutBottom ? mid : "") + Rt, bottom: bottomOf((g.cutTop <= g.cutBottom ? "" : mid) + Rt) };
  return { left, right, overhang: over, blunt: over === 0, middle: mid,
           text: over === 0 ? "A blunt break: both strands cut at the same base."
             : `A staggered break leaving ${over}-base 5′ overhangs (${mid}).` };
}

// ---- reading a CATG64 genome out of an edited plasmid ----
// A CATG64 genome says how long it is, which is what makes it findable in a plasmid full
// of other DNA: ATG, then six codons holding the body's codon count (6 bits each, most
// significant first), then the body, then TAA.  Looking for "ATG ... TAA" would not work,
// because TAA is the HALT opcode and turns up all through the body.  So: try every ATG,
// read the length field, and check that a TAA really does land where it promises.
// codon_value in CATG64.py: A=0 C=1 G=2 T=3, first base the high bits.
const BITS = { A: 0, C: 1, G: 2, T: 3 };
const codonValue = c => (BITS[c[0]] << 4) | (BITS[c[1]] << 2) | BITS[c[2]];
// -> {start, end, seq, length, codons, exact} (1-based, end inclusive) or null.  opt.genome:
// a genome we already have, looked for by its own bases first.
function findGenome(seq, opt = {}) {
  const known = opt.genome;
  if (known) { const i = seq.indexOf(known); if (i >= 0) return { start: i + 1, end: i + known.length, seq: known, length: known.length, codons: known.length / 3 - 8, exact: true }; }
  const n = seq.length, out = [];
  for (let i = 0; i + 27 <= n; i++) {
    if (seq.substr(i, 3) !== "ATG") continue;
    let len = 0, ok = true;
    for (let k = 0; k < 6; k++) {
      const c = seq.substr(i + 3 + 3 * k, 3);
      if (/[^ACGT]/.test(c)) { ok = false; break; }
      len = len * 64 + codonValue(c);
    }
    if (!ok || len < 1 || len > 1 << 24) continue;
    const end = i + 3 + 18 + 3 * len;                   // where the closing TAA must start
    if (end + 3 > n || seq.substr(end, 3) !== "TAA") continue;
    const bases = seq.slice(i, end + 3);
    if (/[^ACGT]/.test(bases)) continue;
    out.push({ start: i + 1, end: end + 3, seq: bases, length: bases.length, codons: len, exact: false });
  }
  return out.sort((a, b) => b.length - a.length)[0] || null;
}

// ---- a target to practise on ----
// A small, honest cloning vector stand-in: an origin-ish AT-rich stretch, a marker-ish
// ORF and a short multiple cloning site.  Not a real plasmid, and labelled as such.
const PRACTICE = {
  name: "pCATG-practice",
  note: "A 1,200-base stand-in for a cloning vector: not a real plasmid. It has no origin of replication and no resistance marker, so nothing could be grown from it. What it does have is a multiple cloning site (EcoRI KpnI SalI PstI NotI XbaI SpeI BamHI HindIII, at 521–576), 51% GC, no runs or repeats to trip over, and 146 NGG sites to choose a guide from.",
  circular: true,
  mcs: { start: 521, end: 576 },
  seq: "ACATCGATACCCACACCCGCCCGAAGACGGATTAGTGTTGACTGGCATGGTGGGATGCCC" +
       "TGTCACCAATGACTGTTTGTTGCTAGCCTACCTGCACTGTTACGGGAGTGCCGATGGTCA" +
       "CCGCAGGACAGCCCAGTGATACCGCGTATGGCAGTCACGGGCGCGGCGTATCTCAATAGA" +
       "TACCTCGCCCAGTGGCGATTTCTCTTCTTTCATGTCTGCACCTGACGTGCGGATTTAAGA" +
       "CTAACTTAACCGGTTAACATGCTACAAGATCAAACATGGACTTTACTACCCTCAGCAGGA" +
       "CGGTTACAAGCGTCTCGTATGCACGACTCGCGGGCGAAGCGGCCCATGCCAGATAGATGG" +
       "ACTTCTACCCGTCATGCCATACCCTTGATTTGTCGAAGGGCCAAACATAAGAACTTTAGT" +
       "GGGATGCGTTCGGGATGATAGAATCGGCGACCCTCTTCTACAGAGATGGGATCGTGGGAG" +
       "CTGGGCCCAAGAGCCTACCTGCACTGTGCGCCAAGACGTAGAATTCGGTACCGTCGACCT" +
       "GCAGGCGGCCGCTCTAGAACTAGTGGATCCAAGCTTAGCTACCACAATACTGGCAACCAA" +
       "ACCAGAACGGAGTCGGGCTTTACTTCAAATTGTTGGTGGACTTCAACTGGACGTGAGAAT" +
       "CCGGCCTAACCTTTCAAACTGTTATGAAGTGATTTGGTGCATACCAAGTACAGAGGAGTA" +
       "GTTTATATGAGAGACCGGGATCAATGCCAATTGGCCAAGATAACATGCGAGGACTTCAGT" +
       "ATAAAGTGTATTCTTTGCATGCATGCTGGCCTCGACCCTTCGAACCCAACTACGCTATAA" +
       "AGAATCAGTAAGACGCGATAACTATTTCATGCACATGTCTTGACAACAATTCTTGACATA" +
       "GAAGTAAGCTACGATGCCCGCATGTCTCTTTGGCTCCCTGCTCCTTCTACTAGATTGGGC" +
       "GCGTCGATCTCAAACCGCGCCCAGTGGCGAGCATCCATTTAGTAAACTGTAGTAGTCCTC" +
       "TTAACGGAGCCCTCGCCACGAGAGGAACTTCTACCTGGTCACCTTAATGGTTGGACGTGA" +
       "GAAGACGTGGTGCCATCGTGACTCGTACCCTCGCACGTCTACATCGTGCTAAGATACGTT" +
       "TCGCGCGGCATCTACATTTCATGTCGATACGTGACCTCGACCCTTTGCACTATCCAGCCC",
};

const Crispr = { NUCLEASES, SCAFFOLD, T7, ENZYMES, MM_WEIGHT, RULES, PRACTICE,
                 matchAt, iupacRe, sites, sitesCached, offTargets, score, guides, guidesNear, hairpin,
                 sgRNA, ivt, scaffoldFor, donor, blockPam, splice,
                 lint, longestRepeat, fragments, tm, primers,
                 digest, uniqueCutters, duplex, ends, findGenome };
if (typeof module !== "undefined" && module.exports) module.exports = Crispr; else root.Crispr = Crispr;
})(typeof window !== "undefined" ? window : globalThis);
