// Checks playground/crispr.js against known CRISPR facts:  node tests/crisprtest.js
const path = require("path");
const Bio = require(path.join(__dirname, "..", "playground", "bio.js"));
const C = require(path.join(__dirname, "..", "playground", "crispr.js"));
const { execFileSync } = require("child_process");
const fs = require("fs");
const ROOT = path.join(__dirname, "..");
let bad = 0;
const ok = (cond, what) => { console.log((cond ? "  ok    " : "  FAIL  ") + what); if (!cond) bad++; };
const rc = Bio.revcomp;

// ---- PAM finding, on a sequence where the answer can be counted by hand ----
// one SpCas9 site on the + strand: 20 bases, then AGG
const spacer = "GTCACCTCCAATGACTAGGG".slice(0, 20);
const plus = "TTTT" + spacer + "AGG" + "TTTT";
let gs = C.sites(plus, "SpCas9");
const fwd = gs.filter(g => g.strand === "+" && g.spacer === spacer);
ok(fwd.length === 1, `one + strand site for the planted protospacer (${fwd.length})`);
ok(fwd[0].start === 5 && fwd[0].end === 24 && fwd[0].pamStart === 25 && fwd[0].pamEnd === 27,
   `its coordinates are 1-based inclusive: 5–24, PAM 25–27 (${fwd[0].start}–${fwd[0].end}, PAM ${fwd[0].pamStart}–${fwd[0].pamEnd})`);
// SpCas9 cuts 3 bp before the PAM: between spacer positions 17 and 18, i.e. after base 21
ok(fwd[0].cut === 21 && fwd[0].overhang === 0, `blunt cut 3 bp before the PAM, after base 21 (${fwd[0].cut}, overhang ${fwd[0].overhang})`);
// the same site read on the other strand: CCN before the protospacer
const minus = "TTTT" + "CCT" + rc(spacer) + "TTTT";
const back = C.sites(minus, "SpCas9").filter(g => g.strand === "-" && g.spacer === spacer);
ok(back.length === 1 && back[0].pamStart === 5 && back[0].start === 8 && back[0].end === 27,
   `the same guide found on the − strand, PAM (CCT) at 5–7, protospacer 8–27 (${back[0] && [back[0].pamStart, back[0].start, back[0].end]})`);
// the PAM (CCT) ends at base 7, so 3 bases into the protospacer is after base 10
ok(back[0].cut === 10, `− strand cut is 3 bp from its PAM, after base 10 (${back[0].cut})`);
// every site really has its PAM where it says, on the right strand
const rand = (n, seed) => { let s = seed; let o = ""; for (let i = 0; i < n; i++) { s = (s * 1103515245 + 12345) & 0x7fffffff; o += "ACGT"[(s >> 16) & 3]; } return o; };
const T = rand(3000, 7);
let allGood = true, nGuides = 0;
for (const nuc of Object.keys(C.NUCLEASES)) {
  const N = C.NUCLEASES[nuc];
  for (const g of C.sites(T, nuc)) {
    nGuides++;
    const s = g.strand === "+" ? T : rc(T);
    const n = T.length;
    const a = g.strand === "+" ? g.start - 1 : n - g.end;          // protospacer start on its own strand
    if (s.substr(a, N.spacer) !== g.spacer) allGood = false;
    const p = g.strand === "+" ? g.pamStart - 1 : n - g.pamEnd;
    if (s.substr(p, N.pam.length) !== g.pam || !C.matchAt(s, N.pam, p)) allGood = false;
    if (N.side === "3'" ? p !== a + N.spacer : p !== a - N.pam.length) allGood = false;
  }
}
ok(allGood && nGuides > 1000, `every site of all 4 nucleases has its own PAM on its own strand (${nGuides} sites checked)`);
// NGG is a subset of NG, and a random sequence has about one NGG per 8 bases per strand
const ng = C.sites(T, "SpCas9-NG").length, ngg = C.sites(T, "SpCas9").length;
ok(ng > ngg * 2 && Math.abs(ngg / (2 * T.length) - 1 / 16) < 0.02, `NGG about 1 in 16 bases per strand, NG far more common (${ngg} NGG, ${ng} NG)`);
// Cas12a: PAM before the protospacer, staggered cut, 5-base 5' overhangs
const c12 = C.sites("AAAA" + "TTTA" + rand(23, 3) + "AAAA", "AsCas12a").filter(g => g.strand === "+" && g.pam === "TTTA");
ok(c12.length === 1 && c12[0].pamStart === 5 && c12[0].start === 9 && c12[0].overhang === 5,
   `Cas12a: TTTV at 5–8 then a 23-base spacer at 9, 5-base 5′ overhang (${c12[0] && [c12[0].pamStart, c12[0].start, c12[0].overhang]})`);
ok(c12[0].cutTop === 8 + 18 && c12[0].cutBottom === 8 + 23, `Cas12a cuts after 18 (top) and 23 (bottom) bases of the protospacer (${c12[0].cutTop}, ${c12[0].cutBottom})`);
// circular: a site that straddles the join is only found when the target is a plasmid
const join = spacer.slice(10) + "AGG" + rand(40, 11) + spacer.slice(0, 10);
ok(!C.sites(join, "SpCas9").some(g => g.spacer === spacer) &&
   C.sites(join, "SpCas9", { circular: true }).some(g => g.spacer === spacer),
   "a guide across a plasmid's join is found only with circular set");

// ---- off-targets ----
const off1 = spacer.slice(0, 1) + (spacer[1] === "A" ? "C" : "A") + spacer.slice(2);   // 1 mismatch, far from the PAM
const off2 = spacer.slice(0, 18) + (spacer[18] === "A" ? "C" : "A") + spacer.slice(19); // 1 mismatch, next to the PAM
const pool = "GGGG" + off1 + "CGG" + rand(60, 5) + off2 + "TGG" + "GGGG";
const hits = C.offTargets(spacer, pool, "SpCas9", { maxMm: 1 }).filter(h => !h.onTarget);
ok(hits.length === 2 && hits[0].match === off1, `both 1-mismatch off-targets found, the PAM-distal one ranked riskier (${hits.map(h => h.at).join("|")})`);
ok(hits[0].risk > 5 * hits[1].risk, `a mismatch beside the PAM is weighted far below one at the far end (${hits[0].risk.toFixed(3)} vs ${hits[1].risk.toFixed(4)})`);
ok(C.offTargets(spacer, "TTTT" + spacer + "AGG" + "TTTT", "SpCas9").filter(h => h.onTarget).length === 1,
   "the perfect match is reported, flagged onTarget");
ok(C.offTargets(spacer, "TTTT" + spacer + "ACT" + "TTTT", "SpCas9").length === 0,
   "a perfect match with no PAM is not a site at all");

// ---- scoring: the rules fire on the sequences they are about ----
const sc = s => C.score({ strand: "+", spacer: s, pam: "AGG", gc: (s.match(/[GC]/g) || []).length / s.length });
const fired = (s, id) => sc(s).notes.some(n => n.rule === id);
ok(fired("AAAAAAAAAAAAAAAAAAAA", "gc") && fired("GGGGGGGGGGGGGGGGGGGG", "gc"), "GC outside 30–80% is penalised at both ends");
ok(fired("GCATGCATTTTTGCATGCAT", "polyT") && sc("GCATGCATTTTTGCATGCAT").score <= 70, "TTTT in the spacer costs a lot (it terminates transcription)");
ok(fired("GTCACCTCCAATGACTAGGG", "gg-pam") && !fired("GTCACCTCCAATGACTAGGC", "gg-pam"), "G next to the PAM is noted as favourable");
ok(fired("GTCACCTCCAATGACTAGGT", "purine-end"), "a pyrimidine next to the PAM is penalised");
ok(sc("GTCACCTCCAATGACTAGAG").score === 100, `a clean guide scores 100 (${sc("GTCACCTCCAATGACTAGAG").score})`);
ok(sc("GTCACCTCCAATGACTAGAG").notes.every(n => n.level === "good"), "and reports no complaints");
const withOff = C.score(fwd[0], { offTargets: C.offTargets(spacer, pool, "SpCas9", { maxMm: 1 }) });
ok(withOff.score < 100 && withOff.notes.some(n => n.rule === "offtarget"), `off-targets lower the score and say so (${withOff.score})`);
ok(C.guides(T, "SpCas9").every((g, i, a) => !i || a[i - 1].score >= g.score), "guides() comes back best first");
ok(C.guidesNear(T, 1500, "SpCas9", { window: 30 }).every(g => Math.abs(g.cut - 1500) <= 30), "guidesNear only returns guides that cut inside the window");

// ---- the sgRNA ----
const sg = C.sgRNA(spacer, "SpCas9");
ok(C.SCAFFOLD.SpCas9.seq.length === 76, `the SpCas9 scaffold is the standard 76 bases (${C.SCAFFOLD.SpCas9.seq.length})`);
ok(sg.length === 96 && sg.dna === spacer + C.SCAFFOLD.SpCas9.seq, `sgRNA = 20-base spacer + 76-base scaffold = 96 (${sg.length})`);
ok(!/T/.test(sg.rna) && sg.rna.startsWith(spacer.replace(/T/g, "U")) && sg.rna.includes("GUUUUAGAGCUAGAAAUAGC"),
   "the RNA form has U for T and begins with the spacer");
ok(C.SCAFFOLD["SpCas9-F+E"].seq.length > C.SCAFFOLD.SpCas9.seq.length && C.sgRNA(spacer, "SpCas9", { scaffold: "SpCas9-F+E" }).scaffold === C.SCAFFOLD["SpCas9-F+E"].seq,
   "the F+E scaffold is the longer, extended-stem one and can be chosen");
ok(C.sgRNA(spacer, "SpCas9-NG").scaffold === C.SCAFFOLD.SpCas9.seq, "SpCas9-NG uses the SpCas9 scaffold");
ok(C.sgRNA(spacer, "SaCas9").scaffold !== C.SCAFFOLD.SpCas9.seq, "SaCas9 gets its own scaffold, not SpCas9's");
const c12g = C.sgRNA(rand(23, 3), "AsCas12a");
ok(c12g.at === "5'" && c12g.dna.startsWith("AATTTCTACTCTTGTAGAT") && c12g.dna.length === 42,
   `Cas12a: a single crRNA, 19-base repeat before the 23-base spacer (${c12g.dna.length})`);
// a spacer with no 5' G gets one added for T7, and keeps it if it has one
const noG = "ATCACCTCCAATGACTAGAG";
ok(C.sgRNA(noG, "SpCas9", { forT7: true }).addedG === "G" && C.sgRNA(spacer, "SpCas9", { forT7: true }).addedG === "",
   "a G is added at the 5′ end only when the spacer does not start with one");

// ---- in-vitro transcription template ----
const t7 = C.ivt(spacer, "SpCas9");
ok(t7.top.startsWith("TAATACGACTCACTATAG"), "the template starts with the T7 promoter");
ok(t7.top.endsWith("TTTT") && t7.top.includes(spacer) && t7.top.includes(C.SCAFFOLD.SpCas9.seq),
   "and holds the spacer, the scaffold and a poly-T terminator");
ok(t7.bottom === rc(t7.top), "the bottom strand is the reverse complement of the top");
ok(t7.oligos.length === 2 && t7.oligos[0].seq + rc(t7.oligos[1].seq).slice(t7.oligos[0].seq.length + t7.oligos[1].seq.length - t7.top.length) === t7.top,
   "two overlapping oligos that rebuild the whole template");
ok(t7.oligos[1].seq === rc(t7.top.slice(t7.top.length - t7.oligos[1].length)), "the reverse oligo is the reverse complement of the template's 3′ end");

// ---- the HDR donor ----
const target = rand(2000, 23);
const g0 = C.guidesNear(target, 1000, "SpCas9", { window: 20 })[0];
const insert = "ATG" + "AAACCC".repeat(20) + "TAA";
const d = C.donor(target, g0.cut, insert, { arm: 300, guide: g0 });
ok(d.left.length === 300 && d.right.length === 300, `arms are the length asked for (${d.left.length}, ${d.right.length})`);
ok(d.left === target.slice(g0.cut - 300, g0.cut).slice(0, 300 - 1) + d.left.slice(-1) || d.left === target.slice(g0.cut - 300, g0.cut),
   "the left arm is copied from the target just before the cut (bar any PAM-blocking base)");
ok(d.seq === d.left + d.insert + d.right && d.length === 600 + insert.length, `the donor is left arm + insert + right arm (${d.length})`);
// the break falls inside the protospacer, so the insert splits it: the repaired DNA is not a target again
ok(d.recut.length === 0, "with the cut inside the protospacer the donor does not rebuild the target site");
// force the case where it does: cut outside any protospacer, arms that rebuild it
const far = C.guides(target, "SpCas9").find(g => {
  const last = Math.max(g.end, g.pamEnd); return last > 400 && last < 1600;
});
const farCut = Math.max(far.end, far.pamEnd) + 5;      // past the PAM: the site stays whole
const dd = C.donor(target, farCut, insert, { arm: 300, guide: far, nuclease: "SpCas9" });
ok(dd.recut.length > 0, "a cut away from the protospacer leaves it intact in the donor, and that is detected");
ok(dd.pamBlock && dd.pamBlock.from !== dd.pamBlock.to, `and a PAM-blocking base change is proposed (${dd.pamBlock && `${dd.pamBlock.from}→${dd.pamBlock.to} at ${dd.pamBlock.at + 1}`})`);
ok(dd.pamBlock && !C.offTargets(far.spacer, [{ name: "d", seq: dd.seq }], "SpCas9", { maxMm: 0 }).some(h => h.onTarget),
   "after the change the donor is no longer a perfect target");
ok(dd.seq.length === dd.left.length + dd.insert.length + dd.right.length, "the blocked donor's pieces still add up");
// splicing the donor in gives back the target with the insert in the middle
const sp = C.splice(target, g0.cut, d);
ok(sp.seq.length === target.length + insert.length, `splicing adds exactly the insert's length (${sp.seq.length - target.length})`);
ok(sp.seq.slice(sp.insertAt, sp.insertEnd) === insert, "and the insert sits where splice() says it does");
ok(sp.seq.slice(0, g0.cut) === target.slice(0, g0.cut) && sp.seq.slice(sp.insertEnd) === target.slice(g0.cut),
   "the target either side of the cut is unchanged");
// a plasmid: arms may cross the join, and the result is rotated, not broken
const ring = rand(600, 31);
const dr = C.donor(ring, 20, insert, { arm: 200, circular: true });
ok(dr.left.length === 200 && dr.left.slice(0, 180) === ring.slice(420), "on a circular target the left arm wraps across the join");
const spr = C.splice(ring, 20, dr, { circular: true });
ok(spr.seq.length === ring.length + insert.length && spr.seq.includes(insert), "splicing a plasmid keeps every base and adds the insert");
ok(!C.donor(ring, 20, insert, { arm: 200 }).circular && C.donor(ring, 20, insert, { arm: 200 }).left.length === 20,
   "without circular the arm simply stops at the end of the sequence");
let threw = false; try { C.donor(target, 99999, insert); } catch (e) { threw = true; }
ok(threw, "a cut outside the target is an error");

// ---- synthesis linting, on the real thing ----
const fa = path.join(ROOT, "playground", "examples", "1-hello.aa");
const gfa = path.join(require("os").tmpdir(), `crisprtest-${process.pid}-hello.fa`);
execFileSync("python3", [path.join(ROOT, "CATG64.py"), "compile", fa, "-o", gfa], { cwd: ROOT, stdio: "ignore" });
const genome = Bio.parse(fs.readFileSync(gfa, "utf8")).seq;
fs.unlinkSync(gfa);
ok(genome.startsWith("ATG") && genome.endsWith("TAA") && genome.length % 3 === 0,
   `hello.aa compiles to a genome: ATG … TAA, ${genome.length} bases, a whole number of codons`);
const L = C.lint(genome);
ok(L.gc < 0.40 && L.findings.some(f => f.id === "gc-low"), `the hello genome is AT-rich (GC ${(L.gc * 100).toFixed(1)}%) and that is flagged`);
const homo = L.findings.find(f => f.id === "homopolymer");
// CATG64.py packs runs of zero bytes into `zero` items, so the 38-base poly-A runs are
// gone; what is left is K's own AAA codon and the six-codon length field, which cannot
// be recoded. Still past the ~10 a vendor accepts, so still a blocker, but a short one.
ok(homo && homo.level === "bad" && homo.worst.length >= 10 && homo.worst.length < 25 && homo.worst.base === "A",
   `its remaining poly-A runs are flagged as a blocker (longest ${homo && homo.worst.length} × ${homo && homo.worst.base})`);
const ufa = path.join(require("os").tmpdir(), `crisprtest-${process.pid}-nopack.fa`);
execFileSync("python3", [path.join(ROOT, "CATG64.py"), "compile", fa, "--no-pack", "-o", ufa], { cwd: ROOT, stdio: "ignore" });
const unpacked = Bio.parse(fs.readFileSync(ufa, "utf8")).seq;
fs.unlinkSync(ufa);
const longest = s => Math.max(...[...s.matchAll(/(.)\1*/g)].map(m => m[0].length));
ok(unpacked.length > genome.length && longest(unpacked) > longest(genome) + 15,
   `--no-pack shows what the pass bought: ${unpacked.length} bases with a ${longest(unpacked)}-base run, against ${genome.length} with ${longest(genome)}`);
ok(!L.ok && L.findings.some(f => f.id === "length"), "so the genome does not pass the lint, and its length needs more than one fragment");
ok(C.lint("GCATGCATCGATCGTAGCTAGCATCGATCGATCGTAGCTAGCTAGCATCGATCGATCGATCGTAGCATCG").ok,
   "an ordinary balanced sequence passes");
const block = rand(64, 101);                            // 64 bases with no internal period
const rep = C.lint(rand(300, 41) + block + rand(300, 43) + block + rand(300, 47));
// at least the 64 planted bases; the flanks can agree by chance for a base or two more
ok(rep.repeat && rep.repeat.length >= 64 && rep.repeat.length <= 70 && rep.findings.some(f => f.id === "repeat"),
   `the repeated stretch is found and measured (${rep.repeat && rep.repeat.length} bases, 64 planted)`);
const tandem = C.lint(rand(200, 55) + "ACGTTGCA".repeat(8) + rand(200, 57));
ok(tandem.repeat && tandem.repeat.length >= 56 && tandem.repeat.length < 64,
   `a tandem repeat is caught as its own longest internal match (${tandem.repeat && tandem.repeat.length} bases: the 64-base block less its 8-base period)`);
ok(C.longestRepeat(rand(500, 53), 20) === null, "and a sequence with no long repeat says so");

// ---- fragments ----
const fr = C.fragments(genome, { max: 1500, overlap: 30 });
ok(fr.count >= 5 && fr.fragments.every(f => f.length <= 1530), `the ${(genome.length / 1000).toFixed(1)} kb genome splits into ${fr.count} fragments, none over 1530 bases`);
ok(fr.fragments[0].seq.slice(0, 1) === genome[0] && fr.fragments[fr.count - 1].seq.endsWith(genome.slice(-30)),
   "the first fragment starts at the first base and the last ends at the last");
let rebuilt = fr.fragments[0].seq;
for (let i = 1; i < fr.count; i++) {
  const ov = fr.fragments[i - 1].junction.seq;
  ok(fr.fragments[i].seq.startsWith(ov) || i === 0, `fragment ${i + 1} starts with the ${ov.length}-base overlap it shares with fragment ${i}`);
  rebuilt += fr.fragments[i].seq.slice(ov.length);
}
ok(rebuilt === genome, "assembling the fragments on their overlaps gives the genome back, base for base");
ok(C.fragments("ACGT".repeat(100)).count === 1, "a short insert needs only one fragment");

// ---- melting temperature ----
// known values for these oligos (SantaLucia nearest-neighbour, 50 mM Na+, 250 nM)
const t20 = C.tm("GTCACCTCCAATGACTAGGG");            // 60% GC, 20-mer, 50 mM Na+, 250 nM
ok(t20 > 50 && t20 < 60, `Tm of a 60% GC 20-mer lands in the 50–60 °C band vendors report (${t20.toFixed(1)})`);
ok(C.tm("AAAAAAAAAAAAAAAAAAAA") < C.tm("GCGCGCGCGCGCGCGCGCGC"), "AT-only melts far below GC-only");
ok(Math.abs(C.tm("ACGTACGTACGT") - C.tm(rc("ACGTACGTACGT"))) < 1e-6, "a duplex has one Tm: the two strands agree");
ok(C.tm("ACG") !== null && C.tm("ACNGT") === null && C.tm("A") === null, "Tm needs at least 2 unambiguous bases");

// ---- primers ----
const pr = C.primers(target, 100, 400, { name: "arm", tailF: "GGGGG" });
ok(pr[0].seq === "GGGGG" + target.slice(100, 120) && pr[0].body === target.slice(100, 120), "the forward primer is the top strand with its tail in front");
ok(pr[1].body === rc(target.slice(380, 400)), "the reverse primer is the reverse complement of the far end");
ok(pr.every(p => p.tm > 40 && p.tm < 80), `both primers melt in a usable range (${pr.map(p => p.tm.toFixed(0)).join(", ")} °C)`);

// ---- restriction enzymes ----
const dg = C.digest("GGGG" + "GAATTC" + "AAAA" + "GAATTC" + "GGGG", { only: ["EcoRI", "BamHI"] });
const eco = dg.find(e => e.name === "EcoRI");
ok(eco.cuts === 2 && eco.hits[0].at === 5 && eco.hits[1].at === 15, `EcoRI finds both GAATTC sites (${eco.hits.map(h => h.at).join(", ")})`);
ok(eco.hits[0].top === 5 && eco.hits[0].bottom === 9 && eco.overhang === 4, "EcoRI cuts G^AATTC: 4-base 5′ overhang");
ok(dg.find(e => e.name === "BamHI").cuts === 0, "and BamHI does not cut it");
ok(C.ENZYMES.every(e => e.palindromic === (e.site === rc(e.site))) && C.ENZYMES.filter(e => !e.palindromic).length > 0,
   "the enzyme table knows which sites are palindromes");
ok(C.ENZYMES.filter(e => e.kind === "IIS").every(e => e.top > e.site.length), "the type IIS enzymes cut outside their recognition site");
const bsa = C.digest("TTTT" + "GGTCTC" + "ACGTACGT" + "TTTT", { only: ["BsaI"] })[0];
ok(bsa.cuts === 1 && bsa.hits[0].top === 11 && bsa.hits[0].bottom === 15, "BsaI cuts GGTCTC(1/5), 1 base past its site, 4-base overhang");
// a non-palindromic site is found on either strand
ok(C.digest("TTTT" + rc("GGTCTC") + "TTTT", { only: ["BsaI"] })[0].hits[0].strand === "-", "a type IIS site on the other strand is found as a − strand hit");
const vec = rand(1200, 61);
const uniq = C.uniqueCutters(vec + "GAATTC" + rand(300, 63), "GGGGGAATTCGGGG");
ok(!uniq.some(e => e.name === "EcoRI"), "an enzyme that cuts the insert is never offered as a way to open the vector");
const uniq2 = C.uniqueCutters(vec + "GAATTC" + rand(300, 63), "ACGTACGTACGT");
ok(uniq2.some(e => e.name === "EcoRI" && e.cuts === 1), "and when the insert is clean, the vector's single EcoRI site is offered");

// ---- drawing the duplex ----
const dup = C.duplex("ACGTACGTAC", { width: 4 });
ok(dup.rows.length === 3 && dup.rows[0].top === "ACGT" && dup.rows[0].bottom === "TGCA", "duplex: the bottom row is the complement, left to right (not reversed)");
ok(dup.rows.map(r => r.top).join("") === "ACGTACGTAC" && dup.rows[2].start === 9 && dup.rows[2].end === 10, "the rows tile the sequence and carry 1-based positions");
ok(C.duplex("ACGTACGTAC", { width: 4, marks: [{ start: 2, end: 6, ch: "=" }] }).rows[0].mark === " ===", "a mark is drawn under the bases it covers");
// a blunt cut and a staggered one, drawn
const bl = C.ends("A".repeat(20) + "C".repeat(20), { cutTop: 20, cutBottom: 20 }, { pad: 5 });
ok(bl.blunt && bl.left.top === "AAAAA" && bl.right.top === "CCCCC" && bl.left.bottom === "TTTTT", "a blunt cut leaves two flush ends");
const st = C.ends("A".repeat(20) + "GGGGG" + "C".repeat(20), { cutTop: 20, cutBottom: 25 }, { pad: 5 });
ok(st.overhang === 5 && st.middle === "GGGGG" && st.right.top.startsWith("GGGGG") && st.right.bottom.length === 5,
   "a staggered cut puts the overhang on the right piece's top strand");
ok(st.left.bottom.endsWith("CCCCC") && st.left.bottom.length === st.left.top.length + 5,
   "and on the left piece's bottom strand, which runs 3′→5′ so its 5′ end sticks out");

// ---- the round trip: splice the genome into a plasmid, read it back, run it ----
const vector = rand(1500, 71);
const gBest = C.guidesNear(vector, 700, "SpCas9", { window: 30, circular: true })[0];
const dG = C.donor(vector, gBest.cut, genome, { arm: 400, guide: gBest, circular: true });
const edited = C.splice(vector, gBest.cut, dG, { circular: true }).seq;
ok(edited.length === vector.length + genome.length, `the plasmid grows by exactly the genome's ${genome.length} bases`);
const found = C.findGenome(edited, { genome });
ok(found && found.exact && found.seq === genome, "findGenome locates the inserted genome in the plasmid, base for base");
const blind = C.findGenome(edited);
ok(blind && blind.seq === genome, "and finds it without being told, by reading the genome's own six-codon length field");
ok(C.findGenome(rand(5000, 91)) === null, "and finds nothing in a plasmid that holds no genome");
ok(C.findGenome(genome).codons * 3 + 24 === genome.length, `the length field agrees with the genome's size (${C.findGenome(genome).codons} codons of body)`);
// hand the recovered bases to the real assembler: does the program still run?
const tmp = path.join(require("os").tmpdir(), "crisprtest-" + process.pid + ".fa");
fs.writeFileSync(tmp, ">recovered from the spliced plasmid\n" + found.seq.replace(/(.{60})/g, "$1\n") + "\n");
let ran = "";
try { ran = execFileSync("python3", [path.join(ROOT, "playground", "pg.py"), tmp], { cwd: ROOT, encoding: "utf8" }); }
catch (e) { ran = "FAILED: " + (e.stdout || "") + (e.stderr || ""); }
finally { try { fs.unlinkSync(tmp); } catch (e) {} }
ok(/Hello/i.test(ran), `the genome cut out of the spliced plasmid still runs and prints hello (${ran.trim().split("\n")[0]})`);

// ---- the practice target ----
const P = C.PRACTICE;
ok(P.seq.length === 1200 && !/[^ACGT]/.test(P.seq), `the practice vector is 1,200 clean bases (${P.seq.length})`);
const pg = (P.seq.match(/[GC]/g) || []).length / P.seq.length;
ok(pg > 0.45 && pg < 0.55 && C.lint(P.seq).ok, `balanced at ${(pg * 100).toFixed(1)}% GC and passes the synthesis lint`);
ok(C.sites(P.seq, "SpCas9", { circular: true }).length > 100 && C.guides(P.seq, "SpCas9", { circular: true }).filter(g => g.score === 100).length > 20,
   "and offers plenty of guides, many of them breaking no rule");
const mcs = C.digest(P.seq, { circular: true }).filter(e => e.cuts === 1 && e.hits[0].at >= P.mcs.start && e.hits[0].at <= P.mcs.end);
ok(mcs.length >= 8 && ["EcoRI", "BamHI", "HindIII", "NotI", "SalI"].every(n => mcs.some(e => e.name === n)),
   `its multiple cloning site really holds ${mcs.length} unique sites (${mcs.map(e => e.name).join(" ")})`);

console.log(bad ? `${bad} FAILED` : "all passed");
process.exit(bad ? 1 : 0);
