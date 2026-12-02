// ncbi.js: load DNA from NCBI (GenBank / RefSeq) straight into the playground.
// Talks to NCBI E-utilities from the browser (they send CORS headers, so no
// server is needed): esearch to find records, esummary for their titles and
// lengths, efetch for the FASTA.  An accession (NM_000518, NC_045512.2) is
// looked up directly; anything else is a search: "HBB", "Hbb-bs mouse",
// "insulin human", "SARS-CoV-2".  No page code here: the page gives it fetch.
// Works in the page (window.NCBI) and in Node (require), like bio.js.
(function (root) {
"use strict";
const EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/";
const TOOL = "catg64-playground";
const MAX_BASES = 2000000;       // the playground runs genomes up to about this size (Campylobacter, 1.6 M)
const GAP_MS = 350;              // NCBI asks for at most 3 requests a second without an API key
const CURATED = "srcdb_refseq_known[PROP] AND biomol_mrna[PROP]";   // NM_ records, not predicted XM_ ones

// NM_000518, NM_000518.5, NC_045512.2, M62653.1, AC_000008, CP000025 ...
const isAccession = q => /^[A-Za-z]{1,2}_?\d{5,9}(\.\d+)?$/.test(q.trim());

// the searches to try in order, until one finds something
function queries(q) {
  const words = q.trim().replace(/[[\]()"]/g, " ").split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const g = words[0], org = words.slice(1).join(" "), o = org || "human", all = words.join(" ");
  const out = [
    { term: `${g}[Gene Name] AND ${o}[Organism] AND ${CURATED}`, how: `the gene ${g} in ${o}` },
    { term: `${g}*[Gene Name] AND ${o}[Organism] AND ${CURATED}`, how: `genes starting ${g} in ${o}` },
    { term: `${all}[Organism] AND refseq[filter] AND complete genome[Title]`, how: `complete genomes of ${all}` },
    { term: `${g}[Title] AND ${o}[Organism] AND ${CURATED}`, how: `${o} genes with ${g} in their name` },
  ];
  if (!org) out.push({ term: `${g}[Gene Name] AND ${CURATED}`, how: `the gene ${g} in any organism` });
  return out;
}

const accNum = a => +((/\d+/.exec(a) || ["0"])[0]);
// best first: a gene named just `word` ("Homo sapiens insulin (INS)" for "insulin"),
// then the reference transcript (a plain or "variant 1" title), then the oldest accession
function rank(hits, word = "") {
  const w = word.toLowerCase().replace(/[^a-z0-9-]/g, "");
  const named = h => w && new RegExp(`(^|[ (])${w}( \\(|\\))`, "i").test(h.title) ? 0 : 1;
  const v = h => { const m = /transcript variant (\d+)/.exec(h.title); return m ? +m[1] : 0; };
  return hits.slice().sort((a, b) => named(a) - named(b) || v(a) - v(b) || accNum(a.acc) - accNum(b.acc));
}

function client(opt = {}) {
  const fetchFn = opt.fetch || (typeof fetch !== "undefined" ? fetch.bind(root) : null);
  const sleep = opt.sleep || (ms => new Promise(r => setTimeout(r, ms)));
  let last = -Infinity;
  async function get(what, params, json) {
    const u = new URLSearchParams({ db: "nuccore", tool: TOOL, ...params });
    if (json) u.set("retmode", "json");
    for (let attempt = 0; ; attempt++) {
      const wait = last + GAP_MS - Date.now(); if (wait > 0) await sleep(wait);
      last = Date.now();
      let r;
      try { r = await fetchFn(EUTILS + what + ".fcgi?" + u.toString()); }
      catch (err) { throw new Error("Could not reach NCBI (are you online?): " + (err.message || err)); }
      if (r.status === 429 && attempt < 2) { await sleep(1000 * (attempt + 1)); continue; }
      if (r.status === 429) throw new Error("NCBI is busy (too many requests). Wait a few seconds and try again.");
      const text = await r.text();
      if (!r.ok) throw new Error(`NCBI answered ${r.status}: ${text.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim().slice(0, 200)}`);
      if (!json) return text;
      try { return JSON.parse(text); } catch { throw new Error("NCBI sent something that is not JSON: " + text.slice(0, 200)); }
    }
  }
  async function summaries(ids) {
    const d = await get("esummary", { id: ids.join(",") }, true);
    const res = d.result || {};
    const hits = (res.uids || []).map(u => res[u]).filter(r => r && r.accessionversion).map(r => ({
      uid: r.uid, acc: r.accessionversion, title: r.title || r.accessionversion, bases: +r.slen || 0,
      organism: r.organism || "", genome: r.genome || "", biomol: r.biomol || "" }));
    return { hits, error: d.error || "" };
  }
  // -> { hits: [{acc, title, bases, organism, genome}], how }: the records q names or finds
  async function search(q) {
    q = q.trim();
    if (!q) throw new Error("Type an accession such as NM_000518, or a gene such as HBB or \"Hbb-bs mouse\".");
    if (isAccession(q)) {
      const { hits } = await summaries([q.toUpperCase()]);
      if (!hits.length) throw new Error(`NCBI has no nucleotide record called ${q}.`);
      return { hits, how: `the record ${q.toUpperCase()}` };
    }
    for (const s of queries(q)) {
      const d = await get("esearch", { term: s.term, retmax: 40 }, true);
      const ids = d.esearchresult?.idlist || [];
      if (!ids.length) continue;
      const { hits } = await summaries(ids);
      if (hits.length) return { hits: rank(hits, q.trim().split(/\s+/)[0]).slice(0, 12), how: s.how, count: +d.esearchresult.count || hits.length };
    }
    throw new Error(`Nothing found for "${q}". Try a gene symbol and an organism ("TP53 mouse"), an accession ("NM_000546"), or a virus ("Zika virus").`);
  }
  // -> { acc, title, fasta, bases, code }: the record's FASTA, and the genetic code
  // to read it with (mitochondria use their own; taken from the record's features)
  async function load(hit) {
    if (typeof hit === "string") {
      const { hits } = await summaries([hit.toUpperCase()]);
      if (!hits.length) throw new Error(`NCBI has no nucleotide record called ${hit}.`);
      hit = hits[0];
    }
    if (hit.bases > MAX_BASES) throw new Error(`${hit.acc} is ${hit.bases.toLocaleString("en")} bases, more than the ${MAX_BASES.toLocaleString("en")} the playground can run.`);
    const fasta = await get("efetch", { id: hit.acc, rettype: "fasta" });
    if (!/^>/.test(fasta)) throw new Error(`NCBI did not send FASTA for ${hit.acc}: ${fasta.slice(0, 200)}`);
    let code = 1;
    if (hit.genome === "mitochondrion") {
      const ft = await get("efetch", { id: hit.acc, rettype: "ft" });
      code = +((/transl_table\s+(\d+)/.exec(ft) || [0, 1])[1]);
    }
    return { acc: hit.acc, title: hit.title, organism: hit.organism, fasta, code,
             bases: fasta.split("\n").filter(l => !l.startsWith(">")).join("").replace(/\s/g, "").length };
  }
  return { search, load, summaries };
}

const NCBI = { EUTILS, MAX_BASES, isAccession, queries, rank, client };
if (typeof module !== "undefined" && module.exports) module.exports = NCBI; else root.NCBI = NCBI;
})(typeof window !== "undefined" ? window : globalThis);
