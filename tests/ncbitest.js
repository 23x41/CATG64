// Checks playground/ncbi.js with a fake NCBI:  node tests/ncbitest.js
// (node tests/ncbitest.js --live  also asks the real NCBI a few questions)
const path = require("path");
const NCBI = require(path.join(__dirname, "..", "playground", "ncbi.js"));
let bad = 0;
const ok = (cond, what) => { console.log((cond ? "  ok    " : "  FAIL  ") + what); if (!cond) bad++; };

// a fake E-utilities: a few records, searches by term, the 429 and error answers
const REC = {
  "1": { uid: "1", accessionversion: "NM_000518.5", title: "Homo sapiens hemoglobin subunit beta (HBB), mRNA", slen: 12, organism: "Homo sapiens", genome: "genomic" },
  "2": { uid: "2", accessionversion: "NC_012920.1", title: "Homo sapiens mitochondrion, complete genome", slen: 12, organism: "Homo sapiens", genome: "mitochondrion" },
  "3": { uid: "3", accessionversion: "NM_002178.3", title: "Homo sapiens insulin like growth factor binding protein 6 (IGFBP6), mRNA", slen: 9, organism: "Homo sapiens" },
  "4": { uid: "4", accessionversion: "NM_001185097.2", title: "Homo sapiens insulin (INS), transcript variant 2, mRNA", slen: 9, organism: "Homo sapiens" },
  "5": { uid: "5", accessionversion: "NM_000207.3", title: "Homo sapiens insulin (INS), transcript variant 1, mRNA", slen: 9, organism: "Homo sapiens" },
  "6": { uid: "6", accessionversion: "NC_000913.3", title: "Escherichia coli K-12 complete genome", slen: 4641652, organism: "Escherichia coli" },
};
const BYACC = Object.fromEntries(Object.values(REC).flatMap(r => [[r.accessionversion, r.uid], [r.accessionversion.split(".")[0], r.uid]]));
const SEARCH = { "insulin[Title] AND human[Organism]": ["3", "4", "5"], "SARS-CoV-2[Organism]": ["6"] };
const asked = [];
let busy = 0;
async function fakeFetch(url) {
  const u = new URL(url), q = u.searchParams, what = u.pathname.split("/").pop().replace(".fcgi", "");
  asked.push({ what, q });
  const reply = (status, body) => ({ status, ok: status < 400, text: async () => typeof body === "string" ? body : JSON.stringify(body) });
  if (busy > 0) { busy--; return reply(429, "too many requests"); }
  if (q.get("tool") !== "catg64-playground" || q.get("db") !== "nuccore") return reply(400, "bad request");
  if (what === "esearch") {
    const key = Object.keys(SEARCH).find(k => q.get("term").startsWith(k));
    return reply(200, { esearchresult: { count: key ? String(SEARCH[key].length) : "0", idlist: key ? SEARCH[key] : [] } });
  }
  if (what === "esummary") {
    const ids = q.get("id").split(",").map(i => REC[i] ? i : BYACC[i]).filter(Boolean);
    return reply(200, ids.length ? { result: { uids: ids, ...Object.fromEntries(ids.map(i => [i, REC[i]])) } }
                                 : { error: "Invalid uid " + q.get("id"), result: { uids: [] } });
  }
  if (what === "efetch") {
    const r = REC[BYACC[q.get("id")]];
    if (q.get("rettype") === "ft") return reply(200, ">Feature gb|NC_012920.1|\n1\t100\tCDS\n\t\t\ttransl_table\t2\n");
    return reply(200, r ? `>${r.accessionversion} ${r.title}\nATGGTGCACCTG\n` : "Error: no such record");
  }
  return reply(404, "<html><body>not found</body></html>");
}
const c = NCBI.client({ fetch: fakeFetch, sleep: async () => {} });

(async () => {
  ok(["NM_000518", "NM_000518.5", "NC_045512.2", "M62653.1", "AC_000008", "nm_000546"].every(NCBI.isAccession)
     && !["HBB", "TP53 mouse", "SARS-CoV-2", "12345", "NM_"].some(NCBI.isAccession), "accessions told from gene names");
  const qs = NCBI.queries("Hbb-bs mouse");
  ok(qs[0].term.startsWith("Hbb-bs[Gene Name] AND mouse[Organism]") && qs[1].term.startsWith("Hbb-bs*[Gene Name]")
     && qs.length === 4, "gene + organism: exact gene, prefix, genome, title (no any-organism search)");
  ok(NCBI.queries("TP53")[0].term.includes("human[Organism]") && NCBI.queries("TP53").length === 5, "gene alone: human first, any organism last");
  ok(NCBI.queries('x"] OR all[filter') .every(s => !/["\]]\s*OR/.test(s.term.split(" AND ")[0])), "brackets and quotes are taken out of the query");

  let r = await c.search("nm_000518");
  ok(r.hits.length === 1 && r.hits[0].acc === "NM_000518.5" && r.hits[0].bases === 12, "an accession: one record, with its version and length");
  ok(asked.at(-1).what === "esummary" && asked.at(-1).q.get("id") === "NM_000518", "  looked up with esummary, upper-cased");

  r = await c.search("insulin human");
  ok(r.hits.map(h => h.acc).join() === "NM_000207.3,NM_001185097.2,NM_002178.3", `insulin: INS variant 1, variant 2, then IGFBP6 (${r.hits.map(h => h.acc).join()})`);
  ok(/insulin/.test(r.how) && asked.filter(a => a.what === "esearch").length === 4, "  found by the 4th search (title words)");

  let err = "";
  try { await c.search("XX_999999"); } catch (e) { err = e.message; }
  ok(/no nucleotide record called XX_999999/.test(err), "a missing accession: " + err);
  try { await c.search("zzqq"); } catch (e) { err = e.message; }
  ok(/Nothing found for "zzqq"/.test(err), "nothing found: a hint what to type");
  try { await c.search("  "); } catch (e) { err = e.message; }
  ok(/Type an accession/.test(err), "an empty query");

  const hb = await c.load("NM_000518");
  ok(hb.acc === "NM_000518.5" && hb.fasta.startsWith(">NM_000518.5") && hb.bases === 12 && hb.code === 1, "load: FASTA, 12 bases, standard code");
  const mt = await c.load("NC_012920.1");
  ok(mt.code === 2 && asked.at(-1).q.get("rettype") === "ft", "a mitochondrion: genetic code 2 from the feature table");
  try { await c.load("NC_000913.3"); } catch (e) { err = e.message; }
  ok(/4,641,652 bases, more than the 2,000,000/.test(err), "a genome too long for the browser is refused before downloading it");

  busy = 2;
  r = await c.search("NM_000518");
  ok(r.hits.length === 1, "NCBI busy (429) twice: retried and got it");
  busy = 3;
  try { await c.search("NM_000518"); err = ""; } catch (e) { err = e.message; }
  ok(/NCBI is busy/.test(err), "busy three times: says so");
  busy = 0;

  const down = NCBI.client({ fetch: async () => { throw new TypeError("Failed to fetch"); }, sleep: async () => {} });
  try { await down.search("HBB"); } catch (e) { err = e.message; }
  ok(/Could not reach NCBI/.test(err), "offline: " + err);

  let t = 0; const slept = [];
  const timed = NCBI.client({ fetch: fakeFetch, sleep: async ms => { slept.push(ms); } });
  const realNow = Date.now; Date.now = () => t;
  try { await timed.search("NM_000518"); await timed.search("NM_000518"); } finally { Date.now = realNow; }
  ok(slept.length === 1 && slept[0] === 350, "requests are spaced 350 ms apart (NCBI's 3 a second)");

  if (process.argv.includes("--live")) {
    console.log("live NCBI:");
    const live = NCBI.client();
    const a = await live.search("HBB"); ok(a.hits[0].acc.startsWith("NM_000518"), "HBB -> " + a.hits[0].acc);
    const b = await live.search("SARS-CoV-2"); ok(b.hits[0].acc.startsWith("NC_045512"), "SARS-CoV-2 -> " + b.hits[0].acc);
    const m = await live.load("NC_012920.1"); ok(m.code === 2 && m.bases === 16569, `human mitochondrion: ${m.bases} bases, code ${m.code}`);
  }
  console.log(bad ? `${bad} FAILED` : "all passed");
  process.exit(bad ? 1 : 0);
})();
