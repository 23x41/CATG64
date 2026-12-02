// Checks playground/bio.js against known biology:  node tests/biotest.js
const path = require("path");
const Bio = require(path.join(__dirname, "..", "playground", "bio.js"));
const fs = require("fs");
const D = path.join(__dirname, "..", "examples", "dna") + "/";
let bad = 0;
const ok = (cond, what) => { console.log((cond ? "  ok    " : "  FAIL  ") + what); if (!cond) bad++; };
const load = f => Bio.parse(fs.readFileSync(D + f, "utf8"));

// the standard code: 61 sense codons, 3 stops, 20 amino acids
const t = Bio.CODES[1].table;
ok([...t].filter(x => x === "*").length === 3 && new Set(t.replace(/\*/g, "")).size === 20, "standard code: 3 stops, 20 amino acids");
ok(Bio.CODES[2].table[Bio.codonIndex("TGA")] === "W" && Bio.CODES[2].table[Bio.codonIndex("AGA")] === "*", "vertebrate mito code: TGA=W, AGA=stop");
ok(Object.keys(Bio.AA).length === 21 && Object.values(Bio.AA).every(a => Bio.CLASSES[a[2]]), "21 amino-acid cards, each with a known class");
ok(["H","I","L","K","M","F","T","W","V"].every(a => Bio.AA[a][3] === "yes") && Object.values(Bio.AA).filter(a => a[3] === "yes").length === 9, "the 9 essential amino acids");

const ins = load("small/human-insulin.fa");
ok(ins.seq.length === 465, "insulin: 465 bases read");
const io = Bio.orfs(ins.seq, 30)[0], ip = Bio.orfProtein(ins.seq, io).protein;
ok(io.aa === 110 && ip.startsWith("MALWMRLLPLLALLALWGPDPAAA") && ip.endsWith("*"), `insulin: longest ORF is preproinsulin, 110 aa (${io.aa}, ${ip.slice(0, 12)}…)`);
ok(ip.includes("GIVEQCCTSICSLYQLENYCN"), "insulin: the A chain GIVEQCCTSICSLYQLENYCN is in it");

const hbb = load("small/human-beta-globin.fa");
const ho = Bio.orfs(hbb.seq, 30)[0], hp = Bio.orfProtein(hbb.seq, ho);
ok(ho.aa === 147 && hp.protein.startsWith("MVHLTPEEKS"), `beta-globin: 147 aa, MVHLTPEEKS… (${ho.aa})`);
ok(hp.codons[6] === "GAG" && Bio.mutations("GAG").some(m => m.codon === "GTG" && m.aa === "V" && m.kind === "missense, different"),
   "beta-globin: codon 6 (after Met) is GAG; GAG→GTG is Glu→Val, the sickle-cell change");

const cov = load("large/sars-cov-2.fa");
const co = Bio.orfs(cov.seq, 100);
ok(co[0].aa === 4405 && co[0].strand === "+", `SARS-CoV-2: longest ORF is ORF1a, 4405 aa (${co[0].aa})`);
ok(co.some(o => o.end === 25384 && o.start === 21536 && o.aa === 1282), "SARS-CoV-2: the spike ORF ends at 25,384 (first in-frame ATG at 21,536, 9 codons before the real start)");
const cc = Bio.composition(cov.seq);
ok(Math.abs(cc.gc - 0.38) < 0.005, `SARS-CoV-2: GC ${(cc.gc * 100).toFixed(1)}% (about 38%)`);

const dmd = load("large/human-dystrophin.fa");
ok(Bio.orfs(dmd.seq, 100)[0].aa === 3685, "dystrophin: 3685 aa");

const mt = load("large/human-mitochondrion.fa");
const m1 = Bio.orfs(mt.seq, 100, 1)[0].aa, m2 = Bio.orfs(mt.seq, 100, 2)[0].aa;
ok(m2 > m1, `human mtDNA: mitochondrial code gives longer ORFs than the standard one (${m2} vs ${m1} aa)`);

const rc = Bio.revcomp("ATGCCGTAN");
ok(rc === "NTACGGCAT", "reverse complement, IUPAC aware");
ok(Bio.parse(">x\nAUG cgu\n>y\nNNAC").seq === "ATGCGTAC" && Bio.parse(">x\nAUG").rna && Bio.parse(">a\nA\n>b\nC").records.length === 2, "FASTA: RNA, ambiguous letters, records");
ok(Bio.parse("LOCUS x\nORIGIN\n        1 atgaaatag\n//\n").seq === "ATGAAATAG", "GenBank ORIGIN section");
const minus = Bio.orfs(Bio.revcomp("CCC" + "ATG" + "AAA".repeat(60) + "TAA" + "GG"), 50)[0];
ok(minus.strand === "-" && minus.aa === 61, "an ORF on the minus strand is found");
ok(Bio.mutations("ATG", 1, true).every(m => m.kind === "start lost"), "every change to a start ATG loses the start");
ok(Bio.mutations("TGG").filter(m => m.kind === "nonsense").length === 2, "TGG (Trp): 2 single changes make a stop");
const g = Bio.gcWindows(cov.seq);
ok(g.rows.length > 100 && g.rows.every(r => r.gc >= 0 && r.gc <= 1), `GC windows: ${g.rows.length} of ${g.window} bases`);
// editing bases in place (mutate and run, share links)
const hbbText = fs.readFileSync(D + "small/human-beta-globin.fa", "utf8");
const sickleAt = ho.s + 3 * 6 + 1;                        // codon 7 (GAG), middle letter
const mutated = Bio.setBase(hbbText, sickleAt, "T");
const mp = Bio.parse(mutated);
ok(mutated.length === hbbText.length && mutated.split("\n")[0] === hbbText.split("\n")[0], "setBase keeps the FASTA header and line breaks");
ok(Bio.orfProtein(mp.seq, Bio.orfs(mp.seq, 30)[0]).protein.startsWith("MVHLTPVEKS"), "the sickle-cell change in the file: MVHLTPEEKS becomes MVHLTPVEKS");
ok(JSON.stringify(Bio.baseEdits(hbb.seq, mp.seq)) === JSON.stringify([{ i: sickleAt, b: "T" }]), "baseEdits finds exactly that one change");
ok(Bio.setBase(">x\naugc\n", 1, "C") === ">x\nacgc\n" && Bio.setBase(">x\nAUGC\n", 0, "T") === ">x\nUUGC\n", "lowercase stays lowercase; RNA keeps U");
ok(Bio.setBase("LOCUS x\nORIGIN\n        1 atgaaatag\n//\n", 3, "T").includes("1 atgtaatag"), "GenBank: edits land after the line numbers");
ok(Bio.baseEdits("ACGT", "ACG") === null && Bio.baseEdits("A".repeat(100), "C".repeat(100)) === null, "baseEdits gives up on length changes and on many changes");
const mm = Bio.orfs(Bio.revcomp("CCC" + "ATG" + "GAG".repeat(60) + "TAA" + "GG"), 50)[0];
const mfwd = Bio.revcomp("CCC" + "ATG" + "GAG".repeat(60) + "TAA" + "GG");
const mi = mfwd.length - 1 - (mm.s + 3 * 1 + 1);           // minus strand, codon 2, middle letter: A -> T means T -> A here
const mseq = mfwd.slice(0, mi) + "A" + mfwd.slice(mi + 1);
ok(Bio.orfProtein(mseq, Bio.orfs(mseq, 50)[0]).protein.startsWith("MVE"), "a minus-strand change maps back to the forward text");
// insertions and deletions (Try it on the insert-or-delete rows)
ok(Bio.editText(">x\nACGT\nACGT\n", [{ i: 3, del: 2 }]) === ">x\nACG\nCGT\n", "a deletion across a line break keeps the line break");
ok(Bio.editText(">x\nacgt\n", [{ i: 2, ins: "TT" }]) === ">x\nacttgt\n" && Bio.editText(">x\nACGU\n", [{ i: 4, ins: "AT" }]) === ">x\nACGUAU\n", "insertions keep lowercase, RNA's U, and can go at the very end");
ok(Bio.editText("LOCUS x\nORIGIN\n        1 atgaaatag\n//\n", [{ i: 3, del: 3 }]).includes("1 atgtag"), "GenBank: a deletion lands after the line numbers");
ok(Bio.applyEdits("AAACCCGGG", [{ i: 1, b: "T" }, { i: 6, del: 3 }, { i: 3, ins: "TT" }]) === "ATATTCCC" && Bio.editDelta([{ i: 6, del: 3 }, { i: 3, ins: "TT" }]) === -1, "several edits at once, applied from the end");
ok(JSON.stringify(Bio.diffEdits("ACGTACGT", "ACGACGT")) === JSON.stringify([{ i: 3, del: 1, ins: "" }]) && JSON.stringify(Bio.diffEdits("ACGT", "ACGGGT")) === JSON.stringify([{ i: 3, del: 0, ins: "GG" }]), "diffEdits finds one deletion or insertion");
ok(Bio.proteinChange("MKLV*", "MKLV*").kind === "silent" && Bio.proteinChange("MKLV*", "MKQV*", 0, 2).kind === "missense, different", "proteinChange: silent and missense");
ok(Bio.proteinChange("MKLVAG*", "MKRSP*", -1, 2).kind === "frameshift" && Bio.proteinChange("MKLVAG*", "MKVAG*", -3, 2).kind === "in-frame deletion" && Bio.proteinChange("MKLVAG*", "MKLLVAG*", 3, 2).kind === "in-frame insertion", "proteinChange: frameshift, in-frame deletion and insertion");
ok(Bio.proteinChange("MKLVAG*", "MK*", -3, 2).kind === "nonsense" && Bio.proteinChange("MKL*", "MKLVAG*", 0, 3).kind === "stop lost" && Bio.proteinChange("MKL*", "LKL*", 0, 0).kind === "start lost", "proteinChange: nonsense, stop lost, start lost");
const cftr = load("medium/human-cftr.fa").seq, co2 = Bio.orfs(cftr, 100)[0], cp = Bio.orfProtein(cftr, co2);
ok(co2.aa === 1480 && cp.codons[506] === "ATC" && cp.codons[507] === "TTT", `CFTR: 1480 amino acids, codons 507-508 are ATC TTT (${co2.aa}, ${cp.codons[506]} ${cp.codons[507]})`);
const df = co2.s + 3 * 506 + 2, dseq = Bio.applyEdits(cftr, [{ i: df, del: 3 }]);      // c.1521_1523delCTT
const dp = Bio.orfProtein(dseq, Bio.orfs(dseq, 100)[0]).protein, dch = Bio.proteinChange(cp.protein, dp, -3, 506);
ok(dch.kind === "in-frame deletion" && dch.lost === "F" && dch.got === "" && dch.newLen === 1479 && dp.slice(500, 510) === cp.protein.slice(500, 507) + cp.protein.slice(508, 511),
   `ΔF508: deleting CTT from CFTR loses one phenylalanine, ${dch.newLen} amino acids, the rest unchanged`);
const fs1 = Bio.applyEdits(hbb.seq, [{ i: ho.s + 3 * 6, del: 1 }]), fp = Bio.orfProtein(fs1, { ...ho, e: fs1.length - (fs1.length - ho.s) % 3 }).protein;
const fch = Bio.proteinChange(hp.protein, fp.slice(0, fp.indexOf("*") + 1), -1, 6);
ok(fch.kind === "frameshift" && fch.at === 6 && fch.newLen < 147, `β-globin, one base deleted at codon 7: a frameshift, ${fch.newLen} amino acids`);

// comparing two sequences (the Compare tab)
const B62 = "ARNDCQEGHILKMFPSTWYV";
ok([...B62].every(x => [...B62].every(y => Bio.blosum62(x, y) === Bio.blosum62(y, x))) && Bio.blosum62("W", "W") === 11 && Bio.blosum62("C", "C") === 9 && Bio.blosum62("I", "V") === 3 && Bio.blosum62("E", "V") === -2,
   "BLOSUM62 is symmetric, W/W 11, C/C 9, I/V 3, E/V -2");
const same = Bio.align("MKTAYIAKQR", "MKTAYIAKQR");
ok(same.a === same.b && same.score === [..."MKTAYIAKQR"].reduce((s, a) => s + Bio.blosum62(a, a), 0), "a protein lined up with itself: no gaps, the full score");
const gap = Bio.align("MKTAYIAKQRQISFVKSHFSRQ", "MKTAYIAKQRISFVKSHFSRQ");
ok(gap.a === "MKTAYIAKQRQISFVKSHFSRQ" && gap.b.replace(/-/g, "") === "MKTAYIAKQRISFVKSHFSRQ" && (gap.b.match(/-/g) || []).length === 1 && Bio.alignStats(gap).gapOpen === 1, "one deleted amino acid: one gap");
const inner = Bio.align("ACGTTGCA", "TTTTTACGTTGCATTTTT", { dna: true }), ist = Bio.alignStats(inner, true);
ok(inner.a === "-----ACGTTGCA-----" && ist.identity === 1 && ist.overhang === 10, "a short sequence inside a long one: free gaps at the ends");
const tt = Bio.alignStats({ a: "AACT", b: "GATT" }, true);
ok(tt.transitions === 2 && tt.transversions === 0 && Bio.alignStats({ a: "AC", b: "CA" }, true).transversions === 2, "transitions (A-G, C-T) and transversions");
const cprot = (f, min = 30, code = 1) => { const s = load(f).seq, o = Bio.orfs(s, min, code)[0], p = Bio.orfProtein(s, o, code); return { prot: p.protein.replace(/\*$/, ""), codons: p.codons.slice(0, -1) }; };
const hi = cprot("small/human-insulin.fa"), mi2 = cprot("small/mouse-insulin-2.fa");
const ial = Bio.align(hi.prot, mi2.prot), ist2 = Bio.alignStats(ial), icc = Bio.codonCompare(ial, hi.codons, mi2.codons);
ok(ist2.gaps === 0 && ist2.same === 90 && ist2.overlap === 110, `human vs mouse insulin: 90 of 110 amino acids identical, no gaps (${ist2.same}/${ist2.overlap})`);
ok(icc.same + icc.syn + icc.non === 110 && icc.syn === 29 && icc.non === 20, `…codon by codon: ${icc.same} same, ${icc.syn} silent, ${icc.non} amino acid changed`);
const aChain = ial.a.indexOf("GIVEQCCTSICSLYQLENYCN");
ok(aChain > 0 && ial.b.slice(aChain, aChain + 21) === "GIVDQCCTSICSLYQLENYCN", "…the A chain differs at one place (E→D)");
const zi = cprot("small/zebrafish-insulin.fa"), zal = Bio.align(hi.prot, zi.prot);
const cys = s => [...s].map((c, k) => c === "C" ? k : -1).filter(k => k >= 0);
ok(JSON.stringify(cys(zal.a)) === JSON.stringify(cys(zal.b)) && cys(zal.a).length === 6, "human vs zebrafish insulin: the 6 cysteines line up");
const oxy = load("small/human-oxytocin.fa").seq, avp = load("small/human-vasopressin.fa").seq;
const top = s => Bio.orfs(s, 30).slice(0, 10).map(o => Bio.orfProtein(s, o).protein.replace(/\*$/, ""));
const [oi, vi] = Bio.matchOrfs(top(oxy), top(avp)), op = top(oxy)[oi], vp = top(avp)[vi];
ok(oi > 0 && op.includes("CYIQNCPLG") && vp.includes("CYFQNCPRG"), "oxytocin vs vasopressin: matchOrfs skips oxytocin's longest ORF (another frame) for the real precursor");
const mb = load("small/human-myoglobin.fa").seq, hbs = load("small/human-beta-globin.fa").seq;
const [mbi, hbi] = Bio.matchOrfs(top(mb), top(hbs));
ok(top(mb)[mbi].startsWith("MGLSDGEWQLV") && top(hbs)[hbi].startsWith("MVHLTPEEKS"), "myoglobin vs β-globin (a quarter identical): matchOrfs finds the two globins");
const cv2 = top(load("large/sars-cov-2.fa").seq.slice(0, 30000)), cv1 = top(load("large/sars-cov.fa").seq.slice(0, 30000));
const [c2i, c1i] = Bio.matchOrfs(cv2, cv1);
ok(cv2[c2i].length > 4000 && cv1[c1i].length > 4000, "SARS-CoV-2 vs SARS: too big to align every pair, 3-letter runs pick ORF1a in both");
const hm = load("large/human-mitochondrion.fa").seq, nm = load("large/neanderthal-mitochondrion.fa").seq;
const t0 = Date.now(), mal = Bio.align(hm, nm, { dna: true }), mst = mal && Bio.alignStats(mal, true);
ok(mal && mal.band > 0 && mst.diff === 206 && mst.transitions === 195 && mal.a.replace(/-/g, "") === hm && mal.b.replace(/-/g, "") === nm,
   `human vs Neanderthal mtDNA, banded: 206 substitutions, 195 transitions (${mst?.diff}, ${mst?.transitions}; ${Date.now() - t0} ms)`);
ok(Bio.align("A".repeat(20000), "C".repeat(5000), { dna: true }) === null, "too long and too different: align gives up instead of eating memory");
// codon usage
const usage = (f, code, min) => { const p = load(f), o = Bio.orfs(p.seq, min, code)[0]; return Bio.codonUsage(Bio.orfProtein(p.seq, o, code).codons, code); };
const lz = usage("small/ecoli-lacz.fa", 1, 100), lzL = lz.aas.find(a => a.aa === "L");
ok(lz.total === 1024 && lz.stops === 1 && lz.sense === 61 && lz.aas.length === 20, `lacZ: 1,024 sense codons and its stop, 61 sense codons, 20 amino acids (${lz.total})`);
ok(lzL.n === 96 && lzL.codons.find(c => c.codon === "CTG").n === 54 && lz.top.codon === "CTG", "lacZ: E. coli's favourite leucine codon CTG is 54 of 96");
ok(Math.abs(lz.aas.reduce((s, a) => s + a.codons.reduce((t, c) => t + c.perK, 0), 0) - 1000) < 1e-6
   && lz.aas.every(a => !a.n || Math.abs(a.codons.reduce((t, c) => t + c.rscu, 0) - a.codons.length) < 1e-9), "usage: per-thousand sums to 1000, RSCU to the codon count");
const ins2 = usage("small/human-insulin.fa", 1, 30);
ok(ins2.total === 110 && Math.abs(ins2.gc3 - 0.8) < 1e-9 && ins2.used === 42, `insulin: 80% GC at third positions, 42 of 61 codons used (${ins2.gc3}, ${ins2.used})`);
const mtu = usage("large/human-mitochondrion.fa", 2, 100), mtM = mtu.aas.find(a => a.aa === "M");
ok(mtu.sense === 60 && mtM.codons.map(c => c.codon).join() === "ATA,ATG" && mtM.codons[0].n === 24, "mitochondrial code: 60 sense codons, Met = ATA + ATG, ATA used 24 times");
ok(Bio.codonUsage(["ATG", "NNN", "AT", "TAA"]).total === 1 && Bio.codonUsage([]).top === null, "usage: odd codons skipped, stops counted apart, empty input");

console.log(bad ? `${bad} FAILED` : "all passed");
process.exit(bad ? 1 : 0);
