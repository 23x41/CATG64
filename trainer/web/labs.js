// labs.js: the stack stepper, codon lab, boot timeline, code reader, memory map, number lab.
"use strict";
VIEW.labs = () => {
  const row = (v, t, d) => `<button data-act="go" data-v="${v}"><span class="grow"><span class="t">${t}</span><span class="d">${d}</span></span><span class="ar">→</span></button>`;
  paint(`<h1>Labs</h1><p class="mute" style="margin-top:8px">Things to take apart.</p><div class="list">${row("step", "Stack stepper", "Write .aa code and run it one opcode at a time")}${row("codon", "Codon lab", "Change a letter: see the amino acid and the opcode change")}${row("strand", "DNA reader", "Any DNA as protein, as opcodes and reversed")}${row("boot", "Boot timeline", `From power-on to catg> in ${D.boot.length} steps`)}${row("code", "Code reader", `${D.code.length} pieces of the real source, explained line by line`)}${row("mem", "Memory map", "What lives at which address")}${row("number", "Number lab", "Hex, binary, signed, bytes and codons of any number")}</div>`);
};

// ---- stepper ----
const DEMOS = [["Square", "5 D M PUTN H"], ["Countdown", "3 :LP D PUTN CR\n1 S D LP * ! H"], ["Call and return", "4 CUBE C PUTN H\n:CUBE D D M M R"], ["Factorial", "5 FACT C PUTN H\n:FACT D 2 L BASE *\nD 1 S FACT C M R\n:BASE ! 1 R"], ["Variable", "7 COUNT T\nCOUNT F 1 A COUNT T\nCOUNT F PUTN H\n:COUNT .quad 0"], ["Walk a string", "MSG\n:LP D f D DONE J\nPUTC ' ' PUTC 1 A LP B\n:DONE ! ! H\n:MSG .string \"CATG\""], ["Return stack", "1 2 3 { { 10 A } } H"]];
let P = null;
VIEW.step = ({ code }, v) => {
  if (!window.Emu) { paint(top_("Stack stepper") + `<p>This phone's WebView is too old for the stepper. Update "Android System WebView" in the Play Store.</p>`); return; }
  P = { src: v.src !== undefined ? v.src : code || DEMOS[0][1], m: null, log: [], v }; v.src = P.src; edit();
};
const SYMKEYS = ["D", "!", "Z", "U", "@", "A", "S", "M", "V", "%", "E", "L", "G", "N", "*", "J", "B", "C", "R", "H", "F", "T", "{", "}", ":", "\"", "'", "P", "O", "X", "<", ">"];
function edit(msg) {
  P.m = null; document.body.classList.add("full");
  paint(top_("Stack stepper") + `<div class="chips scroll">${DEMOS.map((d, i) => `<button class="chip" data-act="demo" data-v="${i}">${d[0]}</button>`).join("")}</div><textarea id="src" rows="9" data-in="src" aria-label="Program" autocapitalize="off" autocorrect="off" autocomplete="off" spellcheck="false">${esc(P.src)}</textarea>
  <div class="keys" aria-label="Opcode keys">${SYMKEYS.map(k => `<button data-act="key" data-v="${esc(k)}">${esc(k)}</button>`).join("")}</div>${msg ? `<p style="color:var(--bad)">${esc(msg)}</p>` : `<p class="mute">Programs that need ports, interrupts or the disk only run on the real machine.</p>`}<div class="act"><div><button class="btn go" data-act="load">Step through it</button></div></div>`);
}
App.acts.demo = v => { P.src = P.v.src = DEMOS[v][1]; edit(); };
App.acts["in:src"] = v => { P.src = P.v.src = v; };
App.acts.key = v => { const t = $("#src"), s = t.selectionStart, pad = s && !/\s/.test(t.value[s - 1]) && !/[:"']/.test(t.value[s - 1]) ? " " : ""; t.setRangeText(pad + v, s, t.selectionEnd, "end"); P.src = P.v.src = t.value; t.focus(); };
App.acts.load = () => { try { P.m = new Emu.Machine(P.src); } catch (e) { edit(e.message); return; } P.n = 0; stepper(); };
function rerun(n) { const m = new Emu.Machine(P.src); while (m.steps < n && m.step()); P.m = m; stepper(); }
App.acts.one = () => { P.m.step(); stepper(); };
App.acts.prev = () => rerun(Math.max(0, P.m.steps - 1));
App.acts.all = () => { P.m.run(P.m.steps + 100000); stepper(); };
App.acts.edit = () => edit();
function stepper() {
  const m = P.m, it = m.cur(), l = m.last, fm = v => { const s = Emu.s64(v); return s > 9999999n || s < -9999999n ? "0x" + BigInt.asUintN(64, v).toString(16).toUpperCase() : s.toString(); };
  const where = it && it.a >= 0 ? [it.a, it.b] : null, info = x => { if (!x) return ""; if (x.k === "lib") return `<b>${x.name === "SAY" ? '"text"' : x.name}</b> <span class="mute">${x.name === "SAY" ? "prints the string" : "library routine, run in one step"}</span>`; const o = OP[x.name]; return `<b class="m">${esc(o.s)}</b> ${o.n} <code>${esc(o.e)}</code> ${cod(o.c)}<br><span class="mute">${o.d}</span>`; };
  const src = P.src, lo = where ? src.slice(0, where[0]) : src, mid = where ? src.slice(where[0], where[1]) : "", hi = where ? src.slice(where[1]) : "";
  document.body.classList.add("full");
  paint(top_("Stack stepper", `<span class="num mute">step ${m.steps}</span>`) + `<pre class="src">${esc(lo)}${mid ? `<mark>${esc(mid)}</mark>` : ""}${esc(hi)}</pre>
  <p style="min-height:50px">${m.done ? `<b style="color:var(--${m.failed ? "bad" : "A"})">${m.failed ? "Stopped: " + esc(m.done) : "Finished"}</b>` : `<small>Next</small><br>${info(it)}`}</p>
  <div class="two"><div><h3>Data stack</h3><div class="stk">${m.ds.slice(-9).map(v => `<div class="cell">${fm(v)}</div>`).join("") || '<span class="mute">empty</span>'}</div><small class="m">RBX 0x${(0x180000n - 8n * BigInt(m.ds.length)).toString(16).toUpperCase()}</small></div>
  <div><h3>Return stack</h3><div class="stk r">${m.rs.slice(-9).map(v => `<div class="cell">${v === 0xFFFFFFFFFFFF0000n ? "end of program" : fm(v)}</div>`).join("") || '<span class="mute">empty</span>'}</div><small class="m">RSP 0x${(0x200000n - 8n * BigInt(m.rs.length)).toString(16).toUpperCase()}</small></div></div>
  <h2>Output</h2><pre class="src">${esc(m.out) || " "}</pre>${l && l.k === "op" ? `<h2>What the CPU just did: ${l.name}</h2><pre>${esc(l.name === "LIT" ? OP.LIT.asm.join("\n").replace("strict qword 0", fm(l.imm)) : OP[l.name].asm.join("\n"))}</pre>` : ""}
  <div class="act"><div><button class="btn" data-act="edit">Edit</button><button class="btn" data-act="prev" ${m.steps ? "" : "disabled"}>Back</button><button class="btn" data-act="all" ${m.done ? "disabled" : ""}>Run</button><button class="btn go" data-act="one" ${m.done ? "disabled" : ""}>Step</button></div></div>`);
}

// ---- codon lab ----
let K = { c: "GAG", from: "GAG" };
const KIND = (a, b) => (a === b ? ["Silent", "the same amino acid", "A"] : b === "*" ? ["Nonsense", "the protein stops here", "bad"] : a === "*" ? ["Stop lost", "the ribosome reads on", "bad"] : D.aa[a].cls === D.aa[b].cls ? ["Missense, similar", "a different amino acid of the same kind", "G"] : ["Missense, different", "a different kind of amino acid", "T"]);
VIEW.codon = ({ c }) => { if (c) K = { c, from: c }; lab(); };
function lab() {
  const c = K.c, a = D.table[c], o = BYCOD[c], i = D.aa[a], near = []; for (let p = 0; p < 3; p++) for (const b of "ACGT") if (b !== c[p]) near.push(c.slice(0, p) + b + c.slice(p + 1));
  const ch = K.from !== c, k = KIND(D.table[K.from], a), val = "ACGT".indexOf(c[0]) * 16 + "ACGT".indexOf(c[1]) * 4 + "ACGT".indexOf(c[2]);
  paint(top_("Codon lab") + `<div class="bases">${[0, 1, 2].map(p => `<div><div class="L b${c[p]}">${c[p]}</div><div class="pick4">${[..."ACGT"].map(b => `<button class="b${b}" data-act="base" data-v="${p}${b}" aria-pressed="${c[p] === b}" aria-label="Letter ${p + 1}: ${b}"><span>${b}</span></button>`).join("")}</div></div>`).join("")}</div>
  <div class="two"><div class="card"><small>In a cell</small><h3 style="margin:4px 0;font-size:18px">${i.name}</h3><small>${a === "*" ? "ends the protein" : `${i.abbr} · ${a} · ${D.classes[i.cls].label}`}</small></div><button class="card" data-act="go" data-v="op" ${arg({ n: o.n })}><small>In CATG64</small><h3 style="margin:4px 0;font-size:18px"><span class="m">${esc(o.s)}</span> ${o.n}</h3><small>${o.d}</small></button></div>
  ${ch ? `<div class="card"><p>${cod(K.from)} → ${cod(c)}: <b style="color:var(--${k[2]})">${k[0]}</b>, ${k[1]}.</p><p>As a program, ${BYCOD[K.from].n} became ${o.n}.</p><button class="chip" data-act="keep">Compare from ${c} instead</button></div>` : ""}
  <p>${md(i.fact)}</p><p class="mute m" style="font-size:14px">number ${val} = ${val.toString(2).padStart(6, "0")} · mRNA ${c.replace(/T/g, "U")} · reverse complement ${rc(c)}</p>
  <h2>One letter away from ${c}</h2><div class="list">${near.map(n => { const z = KIND(a, D.table[n]); return `<button data-act="set" data-v="${n}">${cod(n)}<span class="grow"><span>${D.table[n] === "*" ? "Stop" : D.aa[D.table[n]].name}</span><span class="d" style="color:var(--${z[2]})">${z[0]}</span></span><span class="m mute">${BYCOD[n].n}</span></button>`; }).join("")}</div>`);
}
const rc = s => [...s].reverse().map(b => ({ A: "T", T: "A", G: "C", C: "G" }[b])).join("");
const relab = () => { const y = scrollY; lab(); scrollTo(0, y); };
App.acts.base = v => { K.c = K.c.slice(0, +v[0]) + v[1] + K.c.slice(+v[0] + 1); relab(); };
App.acts.set = v => { K.from = K.c; K.c = v; lab(); scrollTo(0, 0); };
App.acts.keep = () => { K.from = K.c; relab(); };

// ---- DNA reader ----
let W = { s: "ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCC", f: 0 };
const SAMPLE = [["Beta-globin", "ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCC"], ["Sickle cell", "ATGGTGCATCTGACTCCTGTGGAGAAGTCTGCC"], ["One base lost", "ATGGTGCATCTGACTCCTGGGAGAAGTCTGCC"]];
VIEW.strand = () => { paint(top_("DNA reader") + `<div class="chips scroll">${SAMPLE.map((x, i) => `<button class="chip" data-act="samp" data-v="${i}">${x[0]}</button>`).join("")}</div><textarea id="dna" rows="4" data-in="dna" aria-label="DNA sequence" autocapitalize="characters" autocorrect="off" spellcheck="false">${W.s}</textarea><div id="dn"></div>`); strand(); };
App.acts.samp = v => { W.s = SAMPLE[v][1]; $("#dna").value = W.s; strand(); };
App.acts["in:dna"] = v => { W.s = v; strand(); };
App.acts.frame = v => { W.f = +v; strand(); };
function strand() {
  const s = W.s.toUpperCase().replace(/U/g, "T").replace(/[^ACGT]/g, "").slice(0, 3000), r = rc(s), use = (W.f < 3 ? s : r).slice(W.f % 3), cs = use.match(/.{3}/g) || [], gc = s ? Math.round(100 * [...s].filter(b => b === "G" || b === "C").length / s.length) : 0;
  $("#dn").innerHTML = `<p class="mute num" style="margin-top:8px">${plural(s.length, "base")}, ${gc}% GC</p><div class="chips scroll">${["+1", "+2", "+3", "-1", "-2", "-3"].map((n, i) => `<button class="chip" data-act="frame" data-v="${i}" aria-pressed="${W.f === i}">Frame ${n}</button>`).join("")}</div>
  <h3>Protein</h3><pre class="src">${cs.map(c => D.table[c]).join("") || " "}</pre><h3>The same codons as opcodes</h3><pre class="src">${esc(cs.map(c => BYCOD[c].s).join(" ")) || " "}</pre><h3>Reverse complement</h3><pre class="src">${r || " "}</pre>
  <h2>Codon by codon</h2><div class="list">${cs.slice(0, 60).map(c => `<button data-act="go" data-v="codon" ${arg({ c })}>${cod(c)}<span class="grow">${D.table[c] === "*" ? '<b style="color:var(--bad)">Stop</b>' : D.aa[D.table[c]].name}</span><span class="m mute">${esc(BYCOD[c].s)} ${BYCOD[c].n}</span></button>`).join("")}</div>${cs.length > 60 ? `<p class="mute">and ${cs.length - 60} more</p>` : ""}`;
}

// ---- boot timeline ----
VIEW.boot = (a, v) => {
  const on = v.on === undefined ? 0 : v.on;
  paint(top_("Boot timeline") + `<ol class="boot">${D.boot.map((b, i) => `<li class="${i === on ? "on" : ""}"><button class="hd" data-act="bt" data-v="${i}" aria-expanded="${i === on}"><span class="no">${String(i + 1).padStart(2, "0")}</span><span class="grow"><b>${esc(b.title)}</b><br><small class="m">${esc(b.where)}</small></span></button>${i === on ? `<div class="in"><p>${md(b.p)}</p><p class="mute">${md(b.x)}</p>${b.code ? `<pre>${esc(b.code.join("\n"))}</pre><small class="m">${b.f}:${b.at}</small>` : ""}${i + 1 < D.boot.length ? `<div class="btns"><button class="btn" data-act="bt" data-v="${i + 1}">Next: ${esc(D.boot[i + 1].title)}</button></div>` : ""}</div>` : ""}</li>`).join("")}</ol>`);
};
App.acts.bt = v => { const c = App.now(); c.on = c.on === +v || (c.on === undefined && +v === 0) ? -1 : +v; VIEW.boot({}, c); const e = $(".boot li.on"); if (e) e.scrollIntoView({ block: "start" }); };
App.now = () => cur;

// ---- code reader ----
VIEW.code = () => paint(top_("Code reader") + `<p class="mute">Real code from the project. Lines with a bar have a note: tap them.</p>` + D.tracks.map(([id, name]) => { const l = D.code.map((c, i) => [c, i]).filter(x => x[0].t === id); return l.length ? `<h2>${name}</h2><div class="list">${l.map(([c, i]) => `<button data-act="go" data-v="piece" ${arg({ i })}><span class="grow"><span class="t">${esc(c.title)}</span><span class="d">${md(c.intro)}</span></span><span class="ar">→</span></button>`).join("")}</div>` : ""; }).join(""));
VIEW.piece = ({ i }, v) => {
  const c = D.code[i]; v.open = v.open || {};
  paint(top_(c.title) + `<p>${md(c.intro)}</p><div class="reader">${c.lines.map((l, k) => { const n = c.notes[k]; return n ? `<button class="ln n ${v.open[k] ? "on" : ""}" data-act="ln" data-v="${k}" aria-expanded="${!!v.open[k]}"><i>${c.at + k}</i><span>${esc(l)}</span></button>${v.open[k] ? `<div class="say">${md(n)}</div>` : ""}` : `<div class="ln"><i>${c.at + k}</i><span>${esc(l) || " "}</span></div>`; }).join("")}</div><small class="m">${c.f}:${c.at}</small><div class="btns"><button class="btn" data-act="lnall">${Object.keys(v.open).length ? "Close all notes" : "Open all notes"}</button><button class="btn" data-act="pnext" data-v="${(i + 1) % D.code.length}">Next piece</button></div>`);
};
const repiece = () => { const y = scrollY; VIEW.piece(cur.arg, cur); scrollTo(0, y); };
App.acts.ln = v => { const o = cur.open; if (o[v]) delete o[v]; else o[v] = 1; repiece(); };
App.acts.lnall = () => { if (Object.keys(cur.open).length) cur.open = {}; else for (const k in D.code[cur.arg.i].notes) cur.open[k] = 1; repiece(); };
App.acts.pnext = v => go("piece", { i: +v }, true);

// ---- memory map ----
VIEW.mem = (a, v) => {
  const size = n => (n >= 1048576 ? +(n / 1048576).toFixed(1) + " MB" : n >= 1024 ? +(n / 1024).toFixed(1) + " KB" : n + " bytes"), col = ["A", "C", "G", "T"];
  paint(top_("Memory map") + `<p class="mute">Lowest address first. Tap a region.</p><div class="mem">${D.mem.map(([s, e, n, p, k], i) => `<button data-act="mm" data-v="${i}" style="border-left-color:var(--${col[i % 4]})" aria-expanded="${v.on === i}"><span class="m mute" style="width:88px;font-size:12.5px">${s.replace(/^0x0+(?=.)/, "0x")}</span><span class="grow"><b>${n}</b>${v.on === i ? `<br><span>${md(p)}</span><br><small class="m">${s.replace(/^0x0+(?=.)/, "0x")} to ${e.replace(/^0x0+(?=.)/, "0x")}${k ? ", " + k : ""}</small>` : ""}</span><small class="num">${size(parseInt(e, 16) - parseInt(s, 16))}</small></button>`).join("")}</div>`);
};
App.acts.mm = v => { const y = scrollY; cur.on = cur.on === +v ? -1 : +v; VIEW.mem({}, cur); scrollTo(0, y); };

// ---- number lab ----
let N = "-42";
VIEW.number = () => { paint(top_("Number lab") + `<p class="mute">Decimal, 0x hex, 0b binary or 'c'.</p><input type="text" data-in="num" aria-label="Number" autocapitalize="off" autocomplete="off" spellcheck="false" value="${esc(N)}"><div id="nm" style="margin-top:16px"></div>`); numbers(); };
App.acts["in:num"] = v => { N = v; numbers(); };
function numbers() {
  const s = N.trim(), box = $("#nm"); let v = null;
  if (/^'.'$/.test(s)) v = BigInt(s.charCodeAt(1)); else if (/^-?(0x[0-9a-f]+|0b[01]+|\d+)$/i.test(s)) { v = BigInt(s.replace("-", "")); if (s[0] === "-") v = -v; }
  if (v === null) { box.innerHTML = `<p class="mute">${s ? "That is not a number yet." : "Type a number."}</p>`; return; }
  if (v >= 1n << 64n || v < -(1n << 63n)) { box.innerHTML = `<p style="color:var(--bad)">That does not fit in 64 bits.</p>`; return; }
  const u = BigInt.asUintN(64, v), i = BigInt.asIntN(64, v), hex = u.toString(16).toUpperCase().padStart(16, "0"), z = i >= 0n ? i << 1n : (-i << 1n) - 1n, g = []; let w = z << 1n;
  for (;;) { const p = w & 31n; w >>= 5n; g.push(Number(w ? p | 32n : p)); if (!w) break; }
  const cd = n => "ACGT"[n >> 4] + "ACGT"[(n >> 2) & 3] + "ACGT"[n & 3], rows = [["Signed", i], ["Unsigned", u], ["Hex", "0x" + hex.replace(/(.{4})(?=.)/g, "$1_")], ["Binary", u.toString(2).replace(/\B(?=(.{4})+$)/g, " ")], ["In memory", hex.match(/../g).reverse().join(" ")], ["Bits flipped (~)", BigInt.asIntN(64, ~i)], ["Negative", BigInt.asIntN(64, -i)], ["Zigzag", z]];
  box.innerHTML = `<table>${rows.map(r => `<tr><th>${r[0]}</th><td class="m" style="overflow-wrap:anywhere">${r[1]}</td></tr>`).join("")}<tr><th>As codons</th><td>${cod("AAA")} ${g.map(n => cod(cd(n))).join(" ")}</td></tr>${u > 31n && u < 127n ? `<tr><th>Character</th><td class="m">${esc(String.fromCharCode(Number(u)))}</td></tr>` : ""}</table><p class="mute" style="margin-top:12px">The codons are how a genome stores <code>K ${esc(String(i))}</code>: LIT, then zigzag shifted by one, five bits at a time.</p><pre>48 b8 ${hex.match(/../g).reverse().join(" ").toLowerCase()}   mov rax, ${i}\n48 83 eb 08                     sub rbx, 8\n48 89 03                        mov [rbx], rax</pre>`;
}
