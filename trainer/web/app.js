// app.js: home, quizzes, spaced repetition, exams, look-up, progress.
"use strict";
const D = window.DATA, $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const OP = {}, BYCOD = {}, Q = {}, TR = {};
D.ops.forEach(o => { OP[o.n] = o; BYCOD[o.c] = o; });
D.q.forEach(q => { Q[q.id] = q; });
D.tracks.forEach(([id, name, what]) => { TR[id] = { id, name, what, q: D.q.filter(q => q.t === id) }; });
try { window.Emu.init(D); } catch (e) { window.Emu = null; }

// `code`, ```blocks```, **bold**, *italic*
function md(s) {
  const keep = [], hold = h => `\u0001${keep.push(h) - 1}\u0001`;
  s = String(s).replace(/```\n?([\s\S]*?)\n?```\n?/g, (_, c) => hold(`<pre>${esc(c)}</pre>`))
    .replace(/`` (.+?) ``/g, (_, c) => hold(`<code>${esc(c)}</code>`)).replace(/`([^`]+)`/g, (_, c) => hold(`<code>${esc(c)}</code>`));
  s = esc(s).replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/(^|[\s(])\*(\w[^*]*?)\*(?=[\s.,;:)]|$)/g, "$1<i>$2</i>");
  return s.replace(/\u0001(\d+)\u0001/g, (_, i) => keep[i]);
}
const cod = c => `<span class="cod">${[...c].map(b => `<span class="b${b}">${b}</span>`).join("")}</span>`;
const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

// ---- what is remembered ----
const KEY = "catg64-trainer", today = () => { const d = new Date(); return Math.floor((d - d.getTimezoneOffset() * 60000) / 86400000); };
const GAP = [0, 1, 2, 4, 8, 16, 35, 90];              // days until a question comes back, by box
let S = { v: 1, c: {}, d: {}, bm: {}, n: {}, ex: [], sprint: 0, goal: 20, helix: 1 };
const checkSave = o => o && o.v === 1 && ["c", "d", "bm", "n"].every(k => o[k] && typeof o[k] === "object" && !Array.isArray(o[k])) && Array.isArray(o.ex);
try { const o = JSON.parse(localStorage.getItem(KEY)); if (checkSave(o)) S = Object.assign(S, o); } catch (e) { /* first start */ }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { toast("Progress could not be saved"); } };
function grade(id, right) {
  const c = S.c[id] || [0, 0, 0, 0], t = today();
  if (right) { c[0] = Math.min(c[0] + 1, GAP.length - 1); c[2]++; } else { c[0] = Math.max(0, Math.min(c[0] - 2, 1)); c[3]++; }
  c[1] = t + (right ? GAP[c[0]] : 0); S.c[id] = c;
  const d = S.d[t] || [0, 0]; d[0]++; if (right) d[1]++; S.d[t] = d; save();
}
const due = q => { const c = S.c[q.id]; return c && c[1] <= today(); };
const weak = q => { const c = S.c[q.id]; return c && c[3] > 0 && c[0] <= 2; };
const mastery = qs => qs.reduce((s, q) => s + Math.min((S.c[q.id] || [0])[0], 5) / 5, 0) / (qs.length || 1);
function streak() { let t = today(), n = 0; if (!S.d[t]) t--; while (S.d[t]) { n++; t--; } return n; }

// ---- screens ----
const ICON = {
  home: '<path d="M6 3c0 6 12 6 12 12M18 3c0 6-12 6-12 12M6 15c0 3 2 5 4 6M18 15c0 3-2 5-4 6M8 6h8M8 12h8"/>',
  study: '<path d="M4 5h16v11H9l-5 4zM9 9h6M9 12h4"/>', labs: '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9"/>',
  look: '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l6 6"/>', me: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>' };
const TABS = [["home", "Home"], ["study", "Study"], ["labs", "Labs"], ["look", "Look up"], ["me", "Progress"]];
const VIEW = {}, hist = []; let cur = null;
const App = window.App = { VIEW, acts: {}, back, go };
function go(name, arg, keep) {
  if (cur && !keep) { cur.y = scrollY; hist.push(cur); if (hist.length > 40) hist.shift(); }
  show({ name, arg, y: 0 });
}
function show(v) {
  if (App.leave) { const f = App.leave; App.leave = null; f(); }
  cur = v; const tab = TABS.some(t => t[0] === v.name); document.body.classList.remove("full");
  $("#nav").innerHTML = TABS.map(([id, n]) => `<button data-tab="${id}" ${v.name === id ? 'aria-current="page"' : ""}><svg viewBox="0 0 24 24" aria-hidden="true">${ICON[id]}</svg>${n}</button>`).join("");
  if (tab) hist.length = 0;
  VIEW[v.name](v.arg || {}, v); scrollTo(0, v.y || 0);
}
function back() {                                     // also Android's back button; false = leave the app
  if (App.hold && !confirm(App.hold)) return true;
  App.hold = null;
  if (hist.length) { show(hist.pop()); return true; }
  if (cur && cur.name !== "home") { go("home", null, true); return true; }
  return false;
}
window.goBack = back;
const paint = html => { $("#view").innerHTML = html; };
const top_ = (title, extra = "") => `<div class="top"><button class="bk" data-act="back" aria-label="Back">←</button><h1>${esc(title)}</h1>${extra}</div>`;
let tt; function toast(s) { const t = $("#toast"); t.textContent = s; t.classList.add("on"); clearTimeout(tt); tt = setTimeout(() => t.classList.remove("on"), 2200); }
const buzz = ok => { try { window.Phone && Phone.buzz(!!ok); } catch (e) { /* no phone */ } };

document.addEventListener("click", e => {
  const tab = e.target.closest("[data-tab]");
  if (tab) { if (App.hold && !confirm(App.hold)) return; App.hold = null; go(tab.dataset.tab, null, true); return; }
  const b = e.target.closest("[data-act]"); if (b && !b.disabled) { const f = App.acts[b.dataset.act]; if (f) f(b.dataset.v, b, e); }
});
document.addEventListener("input", e => { const f = e.target.dataset && App.acts["in:" + e.target.dataset.in]; if (f) f(e.target.value, e.target); });
document.addEventListener("submit", e => { e.preventDefault(); const f = App.acts["do:" + e.target.dataset.do]; if (f) f(e.target); });
App.acts.back = back;
App.acts.go = (v, b) => go(v, b.dataset.arg ? JSON.parse(b.dataset.arg) : null);
const arg = o => `data-arg='${esc(JSON.stringify(o)).replace(/'/g, "&#39;")}'`;

// ---- home ----
VIEW.home = () => {
  const t = S.d[today()] || [0, 0], all = D.q.filter(due).length, left = Math.max(0, S.goal - t[0]), seen = D.q.some(q => S.c[q.id]);
  paint(`<div class="hero"><canvas id="helix" aria-hidden="true"></canvas><div><h1>CATG64 Trainer</h1><span class="mute">64 codons, 64 opcodes, one system to know by heart</span></div></div>
  <div class="stats"><div><b>${streak()}</b><small>day streak</small></div><div><b>${t[0]}<span class="mute"> / ${S.goal}</span></b><small>today</small></div><div><b>${all}</b><small>to review</small></div></div>
  <button class="btn go w" data-act="quiz" ${arg({ mode: "mix", n: 10 })}>${seen ? (left ? "Continue today's mix" : "Goal reached: 10 more") : "Start: 10 mixed questions"}</button>
  <div class="btns"><button class="btn" data-act="go" data-v="exam">Exam</button><button class="btn" data-act="go" data-v="sprint">Codon sprint</button></div>
  <h2>Tracks</h2><div class="list">${D.tracks.map(([id]) => trackRow(TR[id])).join("")}</div>`);
  helix();
};
const trackRow = t => { const m = mastery(t.q), on = Math.round(m * 32) || (t.q.some(q => S.c[q.id]) ? 1 : 0), d = t.q.filter(due).length;
  return `<button data-act="go" data-v="track" ${arg({ t: t.id })}><span class="grow"><span class="row sp"><span class="t">${t.name}</span><small class="num">${d ? d + " to review" : Math.round(m * 100) + "%"}</small></span><span class="d">${t.what}</span><span class="strand" aria-hidden="true">${Array.from({ length: 32 }, (_, i) => `<i class="${i < on ? "on" : ""}"></i>`).join("")}</span></span></button>`; };

function helix() {                                    // the strand is the codon table itself: base pairs of all 64 codons
  const cv = $("#helix"); if (!cv) return;
  const x = cv.getContext("2d"), r = Math.min(devicePixelRatio || 1, 2), W = cv.clientWidth, H = cv.clientHeight; cv.width = W * r; cv.height = H * r; x.scale(r, r);
  const col = { A: "#3dffa2", T: "#ff4fae", G: "#ffc24a", C: "#36d7ff" }, pair = { A: "T", T: "A", G: "C", C: "G" }, seq = D.ops.map(o => o.c).join("");
  const still = matchMedia("(prefers-reduced-motion:reduce)").matches || !S.helix; let run = true, t0 = 0;
  App.leave = () => { run = false; removeEventListener("resize", turn); };
  const turn = () => { if (cv.clientWidth !== W) { App.leave(); helix(); } }; addEventListener("resize", turn);
  const draw = ms => {
    if (!run) return; if (ms - t0 < 33 && !still) { requestAnimationFrame(draw); return; } t0 = ms;
    x.clearRect(0, 0, W, H); const t = still ? 2.2 : ms / 2600, step = 17, mid = 70, amp = 48, off = still ? 0 : Math.floor(ms / 900);
    x.font = "700 12px monospace"; x.textAlign = "center"; x.textBaseline = "middle";
    const n = Math.ceil(W / step) + 2;
    for (const front of [false, true]) for (let i = -1; i < n; i++) {
      const a = i * 0.34 + t, b = seq[(i + off + 192) % 192], px = i * step - (still ? 0 : (ms % 900) / 900 * step) + step;
      const y1 = mid + Math.sin(a) * amp, y2 = mid - Math.sin(a) * amp, z = Math.cos(a);
      if (!front) { const g = x.createLinearGradient(0, y1, 0, y2); g.addColorStop(0, col[b]); g.addColorStop(1, col[pair[b]]); x.strokeStyle = g; x.globalAlpha = 0.16 + 0.12 * Math.abs(Math.sin(a)); x.lineWidth = 2; x.beginPath(); x.moveTo(px, y1); x.lineTo(px, y2); x.stroke(); }
      for (const [y, q, zz] of [[y1, b, z], [y2, pair[b], -z]]) if ((zz > 0) === front) { x.globalAlpha = 0.35 + 0.65 * (zz + 1) / 2; x.fillStyle = col[q]; x.fillText(q, px, y); }
    }
    x.globalAlpha = 1; if (!still) requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}

// ---- study ----
const FORM = { stack: ["Stack prediction", "Work out what a program leaves behind", q => q.tr], print: ["What does it print?", "Read code, type the output", q => q.k === "type" && q.run && !q.tr],
  bug: ["Bug hunt", "Find what is wrong with a program", q => q.bug], order: ["Put in order", "Boot, interrupts, TLS, PCR: step by step", q => q.k === "order"],
  explain: ["Explain it", "Say it in your own words, then compare", q => q.k === "explain"], x86: ["Read the x86", "Which opcode made this machine code?", q => q.t === "asm" && q.op],
  codon: ["Codon to opcode", "All 64 by heart", q => q.op && /codon/.test(q.q)], amino: ["Codon to amino acid", "The genetic code", q => q.cod && /^Which amino/.test(q.q)] };
VIEW.study = () => {
  const w = D.q.filter(weak).length, b = D.q.filter(q => S.bm[q.id]).length, d = D.q.filter(due).length;
  const row = (t, s, a, off) => `<button data-act="quiz" ${arg(a)} ${off ? "disabled" : ""}><span class="grow"><span class="t">${t}</span><span class="d">${s}</span></span><span class="ar">${off ? "" : "→"}</span></button>`;
  paint(`<h1>Study</h1><h2>For you</h2><div class="list">${row("Mixed", "Reviews first, then new ones from every track", { mode: "mix", n: 10 })}${row("Reviews", d ? `${plural(d, "question")} to see again today` : "Nothing is due right now", { mode: "due", n: 20 }, !d)}${row("Weak spots", w ? `${plural(w, "question")} you have missed` : "Questions you miss collect here", { mode: "weak", n: 10 }, !w)}${row("Bookmarks", b ? plural(b, "saved question") : "Save a question with the bookmark button", { mode: "bm", n: 50 }, !b)}</div>
  <h2>By kind</h2><div class="list">${Object.entries(FORM).map(([k, f]) => row(f[0], `${f[1]} · ${D.q.filter(f[2]).length}`, { mode: "form", form: k, n: 10 })).join("")}</div>
  <h2>Flashcards</h2><div class="list">${Object.entries(DECK).map(([k, c]) => `<button data-act="go" data-v="cards" ${arg({ deck: k })}><span class="grow"><span class="t">${c.name}</span><span class="d">${c.what} · ${c.cards().length}</span></span><span class="ar">→</span></button>`).join("")}</div>`);
};
VIEW.track = ({ t }) => {
  const T = TR[t], seen = T.q.filter(q => S.c[q.id]).length, solid = T.q.filter(q => (S.c[q.id] || [0])[0] >= 4).length;
  paint(top_(T.name) + `<p class="mute">${T.what}</p><div class="stats"><div><b>${T.q.length}</b><small>questions</small></div><div><b>${seen}</b><small>seen</small></div><div><b>${solid}</b><small>known well</small></div></div>
  <button class="btn go w" data-act="quiz" ${arg({ mode: "track", t, n: 10 })}>Quiz me: 10 questions</button><div class="btns"><button class="btn" data-act="quiz" ${arg({ mode: "track", t, n: 30 })}>30 questions</button><button class="btn" data-act="go" data-v="exam" ${arg({ t })}>Exam</button></div>
  <h2>Read through it</h2><p class="mute">Every question with its answer, for when you would rather read.</p><div class="list">${T.q.filter(q => !q.op && !q.cod).map(qRow).join("")}</div>`);
};
const qTitle = q => md(q.q) + (q.code || q.c ? ` <code>${esc((q.c || "").split("\n")[0].slice(0, 46))}</code>` : "");
const qRow = q => `<button data-act="go" data-v="read" ${arg({ id: q.id })}><span class="grow"><span>${qTitle(q)}</span></span><span class="ar">→</span></button>`;
VIEW.read = ({ id }) => {
  const q = Q[id]; paint(top_(TR[q.t].name) + `<div class="q">${md(q.q)}</div>${codeBox(q)}${q.k === "explain" ? "" : answerBox(q)}${explain(q)}`);
};
const answerBox = q => q.k === "order" ? `<ol>${q.a.map(s => `<li>${md(s)}</li>`).join("")}</ol>` : `<div class="opt yes"><b>✓</b><span>${q.k === "type" ? `<code>${esc(q.a[0])}</code>` : optText(q, q.a[0])}</span></div>`;

// ---- choosing questions ----
function pick({ mode, t, n, form }) {
  let pool = D.q;
  if (mode === "track") pool = TR[t].q;
  if (mode === "form") pool = pool.filter(FORM[form][2]);
  if (mode === "due") return shuffle(pool.filter(due)).slice(0, n);
  if (mode === "weak") return shuffle(pool.filter(weak)).slice(0, n);
  if (mode === "bm") return shuffle(pool.filter(q => S.bm[q.id])).slice(0, n);
  const old = shuffle(pool.filter(due)).sort((a, b) => S.c[a.id][1] - S.c[b.id][1]).slice(0, Math.ceil(n * 0.6));
  // new ones: turn by turn from each track, and within it written questions before table drill
  const fresh = [], lanes = D.tracks.map(([id]) => { const u = shuffle(pool.filter(q => q.t === id && !S.c[q.id])), hand = u.filter(q => !q.op && !q.cod), drill = u.filter(q => q.op || q.cod), o = []; while (hand.length || drill.length) { if (hand.length) o.push(hand.pop()); if (hand.length) o.push(hand.pop()); if (drill.length) o.push(drill.pop()); } return o; });
  for (let more = true; more && fresh.length < n;) { more = false; for (const l of shuffle(lanes)) if (l.length) { fresh.push(l.shift()); more = true; } }
  const got = old.concat(fresh.slice(0, n - old.length));
  if (got.length < n) got.push(...shuffle(pool.filter(q => !got.includes(q))).sort((a, b) => (S.c[a.id] || [0])[0] - (S.c[b.id] || [0])[0]).slice(0, n - got.length));
  return shuffle(got);
}

// ---- a quiz ----
let Z = null;                                         // the quiz that is running
App.acts.quiz = (_, b) => startQuiz(JSON.parse(b.dataset.arg));
function startQuiz(a, again) {
  const qs = pick(a); if (!qs.length) { toast("Nothing to ask here right now"); return; }
  Z = { a, qs, i: 0, ok: 0, done: 0, miss: [], total: qs.length }; go("quiz", null, again);
}
VIEW.quiz = () => { if (!Z) { go("home", null, true); return; } if (Z.i >= Z.qs.length) { result(); return; }
  if (Z.x && Z.x.at === Z.i && Z.x.html) { document.body.classList.add("full"); paint(Z.x.html); } else ask();      // back from the stepper: as it was
  const x = Z.x; App.leave = () => { if (x.got !== null) x.html = $("#view").innerHTML; }; };
const optText = (q, s) => /^[-\d (]/.test(s) && q.num ? `<span class="num">${esc(s)}</span>` : md(s);
const codeBox = q => (q.c ? `<pre>${esc(q.c)}</pre>` : "");
function ask() {
  const q = Z.qs[Z.i], x = Z.x = { q, at: Z.i, got: null, sel: [], opts: q.k === "mc" ? shuffle(q.a) : q.k === "order" ? shuffle(q.a) : [] };
  if (q.k === "order") for (let k = 0; k < 9 && x.opts.every((s, i) => s === q.a[i]); k++) x.opts = shuffle(q.a);
  document.body.classList.add("full");
  paint(`<div class="top"><button class="bk" data-act="back" aria-label="Leave the quiz">×</button><span class="grow mute">${TR[q.t].name}</span><span class="num mute">${Z.i + 1} / ${Z.qs.length}</span></div><div class="prog"><i style="width:${100 * Z.i / Z.qs.length}%"></i></div>
  <div class="q">${md(q.q)}</div>${codeBox(q)}<div id="ans"></div><div id="more"></div><div class="act"><div id="act"></div></div>`);
  drawAnswer();
}
function drawAnswer() {
  const { q, opts, sel } = Z.x; let h = "", a = `<button class="btn" data-act="reveal">Show answer</button>`;
  if (q.k === "mc") h = opts.map((s, i) => `<button class="opt" data-act="opt" data-v="${i}"><b>${"ABCD"[i]}</b><span>${optText(q, s)}</span></button>`).join("");
  if (q.k === "type") { h = `<form data-do="check"><input type="text" id="typed" aria-label="Your answer" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="${q.num ? "Numbers with spaces between" : "Type your answer"}"></form>`; a += `<button class="btn go" data-act="check">Check</button>`; }
  if (q.k === "order") { h = `<p class="mute">Tap the steps in order. Tap one again to take it back.</p>` + opts.map((s, i) => { const n = sel.indexOf(i); return `<button class="opt ${n >= 0 ? "sel" : ""}" data-act="ord" data-v="${i}"><b>${n >= 0 ? n + 1 : "·"}</b><span>${md(s)}</span></button>`; }).join(""); a += `<button class="btn go" data-act="check" ${sel.length === opts.length ? "" : "disabled"}>Check</button>`; }
  if (q.k === "explain") { h = `<p class="mute">Say it out loud, or write a few words. Then compare.</p><textarea rows="4" id="typed" aria-label="Your explanation" placeholder="Optional notes"></textarea>`; a = `<button class="btn go" data-act="reveal">Compare with a good answer</button>`; }
  $("#ans").innerHTML = h; $("#act").innerHTML = a;
}
App.acts.ord = v => { const s = Z.x.sel, i = s.indexOf(+v); if (i >= 0) s.splice(i); else s.push(+v); drawAnswer(); };
const normal = s => { s = s.trim().replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/[−–]/g, "-").replace(/\s+/g, " ").toLowerCase(); return s.split(" ").map(w => (/^-?(0x[0-9a-f]+|\d+)$/.test(w) && w.length < 16 ? String((w[0] === "-" ? -1 : 1) * Number(w.replace("-", ""))) : w)).join(" "); };
const rightTyped = (q, s) => q.a.some(a => normal(a) === normal(s) || (!q.num && normal(a).replace(/ /g, "") === normal(s).replace(/ /g, "")));
App.acts.opt = v => { const { q, opts } = Z.x; finish(opts[v] === q.a[0], +v); };
App.acts.check = () => { const { q, sel, opts } = Z.x; if (q.k === "type") { const s = $("#typed").value; if (!s.trim()) { $("#typed").focus(); return; } Z.x.typed = s; finish(rightTyped(q, s)); } else if (sel.length === opts.length) finish(sel.every((i, n) => opts[i] === q.a[n])); };
App.acts["do:check"] = App.acts.check;
App.acts.reveal = () => finish(null);
function finish(ok, chosen) {
  if (Z.x.got !== null) return; const { q, opts, sel } = Z.x; Z.x.got = ok === null ? "shown" : ok;
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  if (q.k === "mc") $$("#ans .opt").forEach((b, i) => { b.disabled = true; b.classList.add(opts[i] === q.a[0] ? "yes" : i === chosen ? "no" : "off"); });
  else if (q.k === "order") $("#ans").innerHTML = q.a.map((s, n) => { const same = opts[sel[n]] === s; return `<div class="opt ${ok === null ? "" : same ? "yes" : "no"}"><b>${n + 1}</b><span>${md(s)}</span></div>`; }).join("");
  else if (q.k === "type") $("#ans").innerHTML = (ok === false ? `<div class="opt no"><b>×</b><span><code>${esc(Z.x.typed)}</code></span></div>` : "") + answerBox(q);
  else { const t = $("#typed"); if (t) { t.readOnly = true; if (!t.value) t.remove(); } }
  const say = ok === null ? (q.k === "explain" ? "" : `<div class="verdict nt">Here is the answer</div>`) : ok ? `<div class="verdict ok">Correct</div>` : `<div class="verdict ko">Not quite</div>`;
  $("#more").innerHTML = say + explain(q) + `<div class="tools"><button class="chip" data-act="mark" aria-pressed="${!!S.bm[q.id]}">Bookmark</button><button class="chip" data-act="note" aria-pressed="${!!S.n[q.id]}">Note</button></div><div id="note"></div>`;
  if (ok === null) $("#act").innerHTML = `<button class="btn" data-act="self" data-v="0">Study again</button><button class="btn go" data-act="self" data-v="1">I knew it</button>`;
  else { score(ok); $("#act").innerHTML = `<button class="btn go" data-act="next">${Z.i + 1 < Z.qs.length ? "Next" : "See result"}</button>`; buzz(ok); }
  const y = $("#more").getBoundingClientRect().top;     // keep the question in sight, but show that there is an explanation
  if (y > innerHeight * 0.6) scrollBy(0, y - innerHeight * 0.45);
}
function score(ok) {
  const q = Z.x.q; grade(q.id, ok);
  if (!Z.miss.includes(q)) { Z.done++; if (ok) Z.ok++; else { Z.miss.push(q); Z.qs.splice(Math.min(Z.i + 5, Z.qs.length), 0, q); } }   // a miss comes back a little later
}
App.acts.self = v => { score(v === "1"); Z.i++; show(cur); };
App.acts.next = () => { Z.i++; cur.y = 0; show(cur); };
App.acts.mark = (_, b) => { const id = Z.x.q.id; if (S.bm[id]) delete S.bm[id]; else S.bm[id] = 1; save(); b.setAttribute("aria-pressed", !!S.bm[id]); toast(S.bm[id] ? "Bookmarked" : "Bookmark removed"); };
App.acts.note = () => { const id = Z.x.q.id; $("#note").innerHTML = `<textarea rows="3" data-in="note" aria-label="Your note" style="margin-top:10px" placeholder="Your note, saved as you type">${esc(S.n[id] || "")}</textarea>`; $("#note textarea").focus(); };
App.acts["in:note"] = v => { const id = Z.x.q.id; if (v.trim()) S.n[id] = v; else delete S.n[id]; save(); };

// ---- what comes after an answer ----
function explain(q) {
  let h = "";
  const sec = (t, b) => { if (b) h += `<div class="exp"><h3>${t}</h3>${b}</div>`; };
  if (q.k === "explain") { sec("A good answer mentions", `<ul style="margin:0;padding-left:20px">${q.a.map(s => `<li>${md(s)}</li>`).join("")}</ul>`); sec("Model answer", `<p>${md(q.p)}</p>`); }
  else {
    sec("In plain words", q.p && `<p>${md(q.p)}</p>`); sec("Technically", q.x && `<p>${md(q.x)}</p>`);
    if (q.tr) sec("Step by step", `<table class="trace">${q.tr.map(r => `<tr><td>${esc(r[0])}</td><td>${r[1]}</td><td>${esc(r[2])}</td></tr>`).join("")}</table>`);
    sec("Example", q.e && `<div>${md(q.e)}</div>`);
    if (q.op) h += opCard(OP[q.op]);
    if (q.cod) h += codonCard(q.cod);
  }
  if (q.run && window.Emu) h += `<div class="btns"><button class="btn" data-act="go" data-v="step" ${arg({ code: q.c })}>Run it step by step</button></div>`;
  if (S.n[q.id]) sec("Your note", `<p>${esc(S.n[q.id])}</p>`);
  if (q.s) sec("Where to find it", `<p class="m">${esc(q.s)}</p>`);
  return h;
}
function opCard(o) {
  return `<div class="exp"><div class="row"><span class="cell" style="font-size:24px">${esc(o.s)}</span><div class="grow"><h3 style="color:var(--ink);font-size:17px;margin:0">${o.n}</h3><code>${esc(o.e)}</code></div><span style="font-size:20px">${cod(o.c)}</span></div></div>
  <div class="exp"><h3>In plain words</h3><p>${o.d}. ${o.w[0]}</p>${o.w.slice(1).map(p => `<p>${p}</p>`).join("")}</div>
  <div class="exp"><h3>x86-64, ${plural(o.size, "byte")}</h3><pre>${esc(o.asm.join("\n"))}</pre><p class="m mute" style="font-size:12.5px">${o.hex.length > 96 ? o.hex.slice(0, 96) + "…" : o.hex}</p></div>
  <div class="exp"><h3>Example: ${esc(o.ut)}</h3><p>${o.ux}</p><pre>${esc(o.code)}</pre>${o.out ? `<h3>It prints</h3><pre>${esc(o.out)}</pre>` : ""}</div>
  <div class="exp"><h3>Tips</h3><ul style="margin:0;padding-left:20px">${o.tips.map(t => `<li>${t}</li>`).join("")}</ul></div>
  <div class="exp"><h3>In a cell, and in a gene</h3><p>${cod(o.c)} codes for ${aaName(o.aa)}. Opcode byte <code>0x${o.b.toString(16).toUpperCase().padStart(2, "0")}</code>. In gene mode: ${o.gene}</p></div>`;
}
const aaName = a => (a === "*" ? "a stop" : `${D.aa[a].name.toLowerCase()} (${D.aa[a].abbr}, ${a})`);
function codonCard(c) {
  const a = D.table[c], i = D.aa[a], o = BYCOD[c], syn = Object.keys(D.table).filter(k => D.table[k] === a);
  return `<div class="exp"><h3>${cod(c)} in the cell</h3><p><b>${i.name}</b>${a === "*" ? "" : ` (${i.abbr}, ${a}) · ${D.classes[i.cls].label.toLowerCase()}`}</p><p>${md(i.fact)}</p><p class="mute">${D.classes[i.cls].label}: ${D.classes[i.cls].what}.</p><p>${syn.length > 1 ? "All its codons: " : "Its only codon: "}${syn.map(cod).join(" ")}</p></div>
  <div class="exp"><h3>${cod(c)} in CATG64</h3><p><code>${esc(o.s)}</code> ${o.n}: ${o.d.toLowerCase()}.</p></div>`;
}
function result() {
  const p = Math.round(100 * Z.ok / (Z.done || 1)), a = Z.a;
  paint(`<div class="top"><button class="bk" data-act="back" aria-label="Back">←</button><h1>Result</h1></div><div class="score" style="color:var(--${p >= 80 ? "A" : p >= 50 ? "G" : "T"})">${Z.ok}<span class="mute" style="font-size:28px"> / ${Z.done}</span></div><p class="mute" style="margin-top:8px">right the first time. ${plural((S.d[today()] || [0])[0], "answer")} today.</p>
  ${Z.miss.length ? `<h2>Look at these again</h2><div class="list">${Z.miss.map(qRow).join("")}</div>` : `<p>No misses. Those come back in a few days, when you have had time to forget them.</p>`}
  <div class="btns"><button class="btn" data-tab="home">Done</button><button class="btn go" data-act="again">${a.mode === "due" || a.mode === "weak" ? "Go on" : "10 more"}</button></div>`);
  App.hold = null;
}
App.acts.again = () => startQuiz(Object.assign({}, Z.a, { n: 10 }), true);

// ---- exam ----
let X = null;
VIEW.exam = ({ t }) => {
  const o = X && X.set ? X.set : { t: t || "all", n: 20 }; if (t) o.t = t; X = { set: o };
  const chip = (k, v, n) => `<button class="chip" data-act="exset" data-v="${k}:${v}" aria-pressed="${String(o[k]) === String(v)}">${n}</button>`;
  paint(top_("Exam") + `<p>No hints and no answers until the end, and the clock runs: 45 seconds a question.</p><h2>About</h2><div class="chips">${chip("t", "all", "Everything")}${D.tracks.map(([id, n]) => chip("t", id, n)).join("")}</div><h2>Questions</h2><div class="chips">${[10, 20, 40].map(n => chip("n", n, n)).join("")}</div>
  <button class="btn go w" data-act="exstart" style="margin-top:20px">Start: ${Math.round(o.n * 0.75)} minutes</button>${S.ex.length ? `<h2>Earlier exams</h2>${exams()}` : ""}`);
};
const exams = () => `<table>${S.ex.slice(-8).reverse().map(e => `<tr><td>${new Date(e[0]).toLocaleDateString()}</td><td>${e[1] === "all" ? "Everything" : TR[e[1]].name}</td><td class="num" style="text-align:right">${e[2]} / ${e[3]}</td></tr>`).join("")}</table>`;
App.acts.exset = v => { const [k, x] = v.split(":"); X.set[k] = k === "n" ? +x : x; VIEW.exam({}); };
App.acts.exstart = () => {
  const o = X.set, pool = (o.t === "all" ? D.q : TR[o.t].q).filter(q => q.k === "mc" || q.k === "type"); let qs = [];
  if (o.t === "all") { const l = D.tracks.map(([id]) => shuffle(pool.filter(q => q.t === id))); for (let i = 0; qs.length < o.n; i++) for (const a of l) if (a[i] && qs.length < o.n) qs.push(a[i]); }
  else qs = shuffle(pool).slice(0, o.n);
  X = { set: o, qs: shuffle(qs).map(q => ({ q, opts: q.k === "mc" ? shuffle(q.a) : null, v: null })), i: 0, end: Date.now() + o.n * 45000 }; go("paper", null, true);
};
VIEW.paper = () => {
  if (!X || !X.qs) { go("exam", null, true); return; } document.body.classList.add("full"); App.hold = "Leave the exam? It won't be counted.";
  const tick = () => { const s = Math.max(0, Math.round((X.end - Date.now()) / 1000)), e = $("#clock"); if (e) { e.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; e.style.color = s < 60 ? "var(--bad)" : ""; } if (!s) handIn(); };
  const h = setInterval(tick, 500); App.leave = () => clearInterval(h); paper(); tick();
};
function paper() {
  const e = X.qs[X.i], q = e.q;
  paint(`<div class="top"><button class="bk" data-act="back" aria-label="Leave the exam">×</button><span class="grow num" id="clock"></span><span class="num mute">${X.i + 1} / ${X.qs.length}</span></div><div class="prog"><i style="width:${100 * X.i / X.qs.length}%"></i></div><div class="q">${md(q.q)}</div>${codeBox(q)}
  ${q.k === "mc" ? e.opts.map((s, i) => `<button class="opt ${e.v === s ? "sel" : ""}" data-act="exopt" data-v="${i}"><b>${"ABCD"[i]}</b><span>${optText(q, s)}</span></button>`).join("") : `<input type="text" data-in="extype" aria-label="Your answer" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Type your answer" value="${esc(e.v || "")}">`}
  <div class="act"><div><button class="btn" data-act="exmove" data-v="-1" ${X.i ? "" : "disabled"}>Previous</button>${X.i + 1 < X.qs.length ? `<button class="btn go" data-act="exmove" data-v="1">Next</button>` : `<button class="btn go" data-act="exend">Hand in</button>`}</div></div>`); scrollTo(0, 0);
}
App.acts.exopt = v => { const e = X.qs[X.i]; e.v = e.opts[v]; $$("#view .opt").forEach((b, i) => b.classList.toggle("sel", i === +v)); };
App.acts["in:extype"] = v => { X.qs[X.i].v = v; };
App.acts.exmove = v => { X.i += +v; paper(); };
App.acts.exend = () => { const n = X.qs.filter(e => !e.v).length; if (n && !confirm(`${plural(n, "question")} without an answer. Hand in anyway?`)) return; handIn(); };
function handIn() {
  if (!X || !X.qs || X.over) return; X.over = true; App.hold = null;
  let ok = 0; for (const e of X.qs) { e.ok = !!e.v && (e.q.k === "mc" ? e.v === e.q.a[0] : rightTyped(e.q, e.v)); if (e.ok) ok++; grade(e.q.id, e.ok); }
  X.ok = ok; S.ex.push([Date.now(), X.set.t, ok, X.qs.length]); S.ex = S.ex.slice(-100); save(); go("marks", null, true);
}
VIEW.marks = () => {
  const n = X.qs.length, by = {}; X.qs.forEach(e => { const b = by[e.q.t] = by[e.q.t] || [0, 0]; b[1]++; if (e.ok) b[0]++; });
  paint(top_("Exam result") + `<div class="score">${Math.round(100 * X.ok / n)}%</div><p class="mute" style="margin-top:8px">${X.ok} of ${n} right</p><h2>By track</h2>${Object.entries(by).map(([t, b]) => `<div class="row sp" style="margin-bottom:4px"><span>${TR[t].name}</span><span class="num">${b[0]} / ${b[1]}</span></div><div class="bar" style="margin-bottom:14px"><i style="width:${100 * b[0] / b[1]}%"></i></div>`).join("")}
  <h2>Every question</h2><div class="list">${X.qs.map(e => `<button data-act="go" data-v="read" ${arg({ id: e.q.id })}><b style="color:var(--${e.ok ? "A" : "bad"})">${e.ok ? "✓" : "×"}</b><span class="grow">${qTitle(e.q)}${e.ok ? "" : `<span class="d">You: ${e.v ? optText(e.q, e.v) : "no answer"}</span>`}</span></button>`).join("")}</div>`);
};

// ---- codon sprint ----
let R = null;
VIEW.sprint = ({ on }) => {
  if (!on) { paint(top_("Codon sprint") + `<p>One minute. A codon appears; tap its opcode, or its amino acid. Three seconds are lost for a miss.</p><div class="stats"><div><b>${S.sprint || 0}</b><small>best score</small></div></div><button class="btn go w" data-act="sprint" data-v="op">Opcodes</button><div class="btns"><button class="btn" data-act="sprint" data-v="aa">Amino acids</button></div>`); return; }
  document.body.classList.add("full"); R = { kind: on, n: 0, end: Date.now() + 60000 };
  const tick = () => { const s = (R.end - Date.now()) / 1000, e = $("#clock"); if (s <= 0) { clearInterval(h); const best = R.n > (S.sprint || 0); if (best) { S.sprint = R.n; save(); } document.body.classList.remove("full"); paint(top_("Codon sprint") + `<div class="score">${R.n}</div><p class="mute" style="margin-top:8px">${best ? "A new best." : `Your best is ${S.sprint}.`}</p><button class="btn go w" data-act="sprint" data-v="${on}">Again</button>`); } else if (e) e.style.width = s / 0.6 + "%"; };
  const h = setInterval(tick, 100); App.leave = () => clearInterval(h); dash();
};
function dash() {
  const o = D.ops[Math.floor(Math.random() * 64)], name = R.kind === "op" ? x => `${x.s} ${x.n}` : x => (x.aa === "*" ? "Stop" : D.aa[x.aa].name);
  const set = [name(o)]; while (set.length < 4) { const n = name(D.ops[Math.floor(Math.random() * 64)]); if (!set.includes(n)) set.push(n); } R.right = set[0];
  paint(`<div class="top"><button class="bk" data-act="back" aria-label="Stop">×</button><span class="grow"></span><b class="num">${R.n}</b></div><div class="bar"><i id="clock" style="width:${(R.end - Date.now()) / 600}%"></i></div><div style="font-size:62px;text-align:center;margin:34px 0">${cod(o.c)}</div>${shuffle(set).map(s => `<button class="opt" data-act="dash"><span class="m">${esc(s)}</span></button>`).join("")}`);
}
App.acts.sprint = v => go("sprint", { on: v }, true);
App.acts.dash = (_, b) => { if (R.wait) return; if (b.textContent === R.right) { R.n++; dash(); } else { R.end -= 3000; R.wait = 1; buzz(false); b.classList.add("no"); $$("#view .opt").forEach(x => x.textContent === R.right && x.classList.add("yes")); setTimeout(() => { R.wait = 0; if (cur.name === "sprint" && R.end > Date.now()) dash(); }, 900); } };

// ---- flashcards ----
const DECK = {
  ops: { name: "Opcodes", what: "Symbol in front, meaning behind", cards: () => D.ops.map(o => ["op-" + o.n, `<span class="big">${esc(o.s)}</span>`, `<h3 style="font-size:20px">${o.n}</h3><p><code>${esc(o.e)}</code></p><p>${o.d}</p><p style="font-size:22px">${cod(o.c)}</p>`]) },
  aa: { name: "Amino acids", what: "Letter in front, name and character behind", cards: () => Object.keys(D.aa).filter(a => a !== "*").map(a => ["aa-" + a, `<span class="big">${a}</span>`, `<h3 style="font-size:20px">${D.aa[a].name}</h3><p class="mute">${D.aa[a].abbr} · ${D.classes[D.aa[a].cls].label}</p><p>${md(D.aa[a].fact)}</p>`]) },
  mac: { name: "Macros", what: "Name in front, what it expands to behind", cards: () => D.macros.filter(m => !/__/.test(m.x)).map(m => ["mac-" + m.n, `<span class="big" style="font-size:30px">${m.n}</span>${m.s ? `<p class="mute">symbol <code>${esc(m.s)}</code></p>` : ""}`, `<p><code>${esc(m.x)}</code></p>`]) },
  glo: { name: "Glossary", what: "Term in front, definition behind", cards: () => Object.keys(D.glossary).map(g => ["glo-" + g, `<span class="big" style="font-size:26px">${esc(g)}</span>`, `<p>${esc(D.glossary[g])}</p>`]) },
};
let F = null;
VIEW.cards = ({ deck }) => {
  const all = DECK[deck].cards(), rank = c => { const s = S.c["card-" + c[0]]; return !s ? 500 : s[1] <= today() ? s[0] : 1000 + s[1] - today(); };
  F = { deck, set: shuffle(all).sort((a, b) => rank(a) - rank(b)).slice(0, 20), i: 0, up: false }; flash();
};
function flash() {
  if (F.i >= F.set.length) { document.body.classList.remove("full"); paint(top_(DECK[F.deck].name) + `<p>That was ${plural(F.set.length, "card")}. The ones you didn't know come first next time.</p><div class="btns"><button class="btn" data-act="back">Done</button><button class="btn go" data-act="more">20 more</button></div>`); return; }
  const c = F.set[F.i]; document.body.classList.add("full");
  paint(top_(DECK[F.deck].name, `<span class="num mute">${F.i + 1} / ${F.set.length}</span>`) + `<button class="card flip" data-act="flip" aria-label="Turn the card">${c[1]}${F.up ? `<div style="border-top:1px solid var(--edge);width:100%;margin-top:18px;padding-top:16px">${c[2]}</div>` : `<small style="margin-top:22px">Tap to turn</small>`}</button><div class="act"><div>${F.up ? `<button class="btn" data-act="card" data-v="0">Study again</button><button class="btn go" data-act="card" data-v="1">I knew it</button>` : `<button class="btn go" data-act="flip">Turn the card</button>`}</div></div>`);
}
App.acts.flip = () => { F.up = true; flash(); };
App.acts.card = v => { grade("card-" + F.set[F.i][0], v === "1"); if (v === "0" && F.set.length < 40) F.set.push(F.set[F.i]); F.i++; F.up = false; flash(); };
App.acts.more = () => VIEW.cards({ deck: F.deck });

// ---- look up ----
const L = { tab: "ops", s: "" };
VIEW.look = () => {
  paint(`<h1>Look up</h1><div style="margin-top:14px"><input type="search" data-in="find" aria-label="Search everything" placeholder="Search opcodes, genes, terms, questions" autocapitalize="off" autocomplete="off" spellcheck="false" value="${esc(L.s)}"></div><div id="lk"></div>`); lookup();
};
App.acts["in:find"] = v => { L.s = v; lookup(); };
App.acts.ltab = v => { L.tab = v; lookup(); };
const geneRow = g => `<button data-act="go" data-v="gene" ${arg({ id: g.id })}><span class="grow"><span class="t">${g.id}</span><span class="d">${esc(g.note ? g.note.slice(0, 90) + (g.note.length > 90 ? "…" : "") : g.title.slice(0, 90))}</span></span><small class="num">${g.n.toLocaleString("en")}</small></button>`;
const opRow = o => `<button data-act="go" data-v="op" ${arg({ n: o.n })}><span class="cell" style="min-width:42px;text-align:center">${esc(o.s)}</span><span class="grow"><span class="t">${o.n}</span><span class="d">${o.d}</span></span>${cod(o.c)}</button>`;
const line = (t, d) => `<div><span class="grow"><span class="t">${t}</span><span class="d">${d}</span></span></div>`;
function lookup() {
  const s = L.s.trim(), low = s.toLowerCase(), box = $("#lk"); let h = "";
  if (s) {
    const has = (...a) => a.some(x => x && x.toLowerCase().includes(low));
    const ops = D.ops.filter(o => o.s === s || has(o.n, o.d, o.c)), ms = D.macros.filter(m => m.s === s || has(m.n)), gl = Object.keys(D.glossary).filter(g => has(g) || (low.length > 3 && has(D.glossary[g]))), ge = D.genes.filter(g => has(g.id, g.title, g.acc) || (low.length > 3 && has(g.note))), aa = Object.keys(D.aa).filter(a => a === s.toUpperCase() || has(D.aa[a].name, D.aa[a].abbr)), qs = low.length > 2 ? D.q.filter(q => !q.op && !q.cod && has(q.q, q.p, q.x)) : [];
    const sec = (n, a, f) => (a.length ? `<h2>${n}</h2><div class="list">${a.slice(0, 12).map(f).join("")}</div>${a.length > 12 ? `<p class="mute" style="margin-top:8px">and ${a.length - 12} more</p>` : ""}` : "");
    h = sec("Opcodes", ops, opRow) + sec("Macros", ms, m => line(`${m.n} ${m.s ? `<code>${esc(m.s)}</code>` : ""}`, `<code>${esc(m.x)}</code>`)) + sec("Amino acids", aa, a => line(`${a} ${D.aa[a].name}`, md(D.aa[a].fact))) + sec("Glossary", gl, g => line(esc(g), esc(D.glossary[g]))) + sec("Questions", qs, qRow) + sec("Genes", ge, geneRow);
    box.innerHTML = h || `<p class="mute" style="margin-top:24px">Nothing matches “${esc(s)}”.</p>`; return;
  }
  h = `<div class="chips scroll">${[["ops", "Opcodes"], ["aa", "Amino acids"], ["gene", "Genes"], ["mac", "Macros"], ["glo", "Glossary"]].map(([k, n]) => `<button class="chip" data-act="ltab" data-v="${k}" aria-pressed="${L.tab === k}">${n}</button>`).join("")}</div>`;
  if (L.tab === "ops") h += D.groups.map(g => `<h2>${g}</h2><div class="grid64">${D.ops.filter(o => o.g === g).map(o => `<button data-act="go" data-v="op" ${arg({ n: o.n })} aria-label="${o.n}"><b>${esc(o.s)}</b><small>${cod(o.c)}</small></button>`).join("")}</div>`).join("");
  if (L.tab === "aa") h += Object.entries(D.classes).map(([k, c]) => `<h2>${c.label}</h2><p class="mute">${c.what}</p><div class="list">${Object.keys(D.aa).filter(a => D.aa[a].cls === k).map(a => line(`<span class="m">${a}</span> ${D.aa[a].name} <small>${D.aa[a].abbr}</small>`, `${md(D.aa[a].fact)}<br>${Object.keys(D.table).filter(x => D.table[x] === a).map(cod).join(" ")}`)).join("")}</div>`).join("");
  if (L.tab === "gene") h += ["small", "medium", "large"].map(f => `<h2>/dna/${f}</h2><div class="list">${D.genes.filter(g => g.dir === f).map(geneRow).join("")}</div>`).join("");
  if (L.tab === "mac") h += `<p class="mute">Short names made from opcodes, or from calls into the library.</p><div class="list">${D.macros.map(m => line(`${m.n} ${m.s ? `<code>${esc(m.s)}</code>` : ""}`, `<code>${esc(m.x)}</code>`)).join("")}</div>`;
  if (L.tab === "glo") h += `<div class="list">${Object.keys(D.glossary).sort((a, b) => a.localeCompare(b)).map(g => line(esc(g), esc(D.glossary[g]))).join("")}</div>`;
  box.innerHTML = h;
}
VIEW.op = ({ n }) => { const i = D.ops.findIndex(o => o.n === n), p = D.ops[(i + 63) % 64], x = D.ops[(i + 1) % 64];
  paint(top_(n) + opCard(OP[n]).replace('class="exp"', 'class="exp" style="border:0;padding:0;margin:0"') + `<div class="btns"><button class="btn" data-act="opnav" data-v="${p.n}">← ${p.n}</button><button class="btn" data-act="opnav" data-v="${x.n}">${x.n} →</button></div>${window.Emu ? `<button class="btn w" data-act="go" data-v="step" ${arg({ code: OP[n].code })}>Open the example in the stepper</button>` : ""}`); };
App.acts.opnav = v => go("op", { n: v }, true);
VIEW.gene = ({ id }) => { const g = D.genes.find(x => x.id === id);
  paint(top_(id) + (g.note ? `<p>${esc(g.note)}</p>` : "") + `<table><tr><th>File</th><td class="m">/dna/${g.dir}/${g.id}.fa</td></tr><tr><th>Record</th><td>${esc(g.title)}</td></tr><tr><th>Accession</th><td class="m">${g.acc}</td></tr><tr><th>Length</th><td class="num">${g.n.toLocaleString("en")} bases</td></tr><tr><th>GC content</th><td class="num">${g.gc}%<div class="bar" style="margin-top:6px"><i style="width:${g.gc}%"></i></div></td></tr></table><h2>In CATG64 OS</h2><pre>gc dna/${g.dir}/${g.id}.fa\norf dna/${g.dir}/${g.id}.fa\ndna/${g.dir}/${g.id}.fa        # run it as a gene</pre>`); };

// ---- progress ----
VIEW.me = () => {
  const t = today(), days = Object.values(S.d), n = days.reduce((a, d) => a + d[0], 0), ok = days.reduce((a, d) => a + d[1], 0), wd = (t + 4) % 7, from = t - wd - 7 * 15;
  const marks = D.q.filter(q => S.bm[q.id]), notes = D.q.filter(q => S.n[q.id]);
  paint(`<h1>Progress</h1><div class="stats" style="margin-top:14px"><div><b>${streak()}</b><small>day streak</small></div><div><b>${n}</b><small>answers</small></div><div><b>${n ? Math.round(100 * ok / n) + "%" : "–"}</b><small>right</small></div></div>
  <h2>The last 16 weeks</h2><div class="heat" role="img" aria-label="${plural(days.length, "day")} studied">${Array.from({ length: 7 * 16 }, (_, i) => { const d = from + i, c = (S.d[d] || [0])[0]; return d > t ? "<span></span>" : `<i class="${c ? (c >= S.goal ? "l3" : c >= S.goal / 2 ? "l2" : "l1") : ""} ${d === t ? "td" : ""}"></i>`; }).join("")}</div>
  <h2>Tracks</h2><div class="list">${D.tracks.map(([id]) => trackRow(TR[id])).join("")}</div>
  ${S.ex.length ? `<h2>Exams</h2>${exams()}` : ""}${marks.length ? `<h2>Bookmarks</h2><div class="list">${marks.map(qRow).join("")}</div>` : ""}${notes.length ? `<h2>Notes</h2><div class="list">${notes.map(q => `<button data-act="go" data-v="read" ${arg({ id: q.id })}><span class="grow">${qTitle(q)}<span class="d">${esc(S.n[q.id])}</span></span></button>`).join("")}</div>` : ""}
  <h2>Daily goal</h2><div class="chips">${[10, 20, 40, 80].map(g => `<button class="chip" data-act="goal" data-v="${g}" aria-pressed="${S.goal === g}">${g}</button>`).join("")}</div>
  <h2>Moving helix</h2><div class="chips"><button class="chip" data-act="helix" data-v="1" aria-pressed="${!!S.helix}">On</button><button class="chip" data-act="helix" data-v="0" aria-pressed="${!S.helix}">Off</button></div>
  <h2>Backup</h2><p class="mute">Your progress is only on this phone. Save it to a file before you uninstall the app or change phones.</p><div class="btns"><button class="btn" data-act="bksave">Save to a file</button><button class="btn" data-act="bkload">Restore</button></div>
  <button class="btn w warn" data-act="wipe">Erase all progress</button><p class="mute" style="margin-top:24px;font-size:13px">${D.q.length} questions, made from CATG64 ${D.version}. Works offline; nothing leaves this phone.</p>`);
};
App.acts.goal = v => { S.goal = +v; save(); VIEW.me(); };
App.acts.helix = v => { S.helix = +v; save(); VIEW.me(); };
App.acts.bksave = () => {
  const s = JSON.stringify(S), name = `catg64-trainer-${new Date().toISOString().slice(0, 10)}.json`;
  if (window.Phone) { Phone.save(name, s); return; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([s], { type: "application/json" })); a.download = name; a.click();
};
App.acts.bkload = () => { if (window.Phone) { Phone.open(); return; } const f = document.createElement("input"); f.type = "file"; f.onchange = () => f.files[0].text().then(window.phoneOpened); f.click(); };
window.phoneOpened = s => {
  let o = null; try { o = JSON.parse(s); } catch (e) { /* not JSON */ }
  if (!checkSave(o)) { toast("That is not a CATG64 Trainer backup"); return; }
  if (!confirm("Replace the progress on this phone with the backup?")) return;
  S = Object.assign({ sprint: 0, goal: 20, helix: 1 }, o); save(); toast("Progress restored"); show(cur);
};
window.phoneSaved = ok => toast(ok ? "Saved" : "Not saved");
App.acts.wipe = () => { if (confirm("Erase all progress, bookmarks and notes? This can't be undone.")) { S = { v: 1, c: {}, d: {}, bm: {}, n: {}, ex: [], sprint: 0, goal: S.goal, helix: S.helix }; save(); toast("Erased"); VIEW.me(); } };
App.start = () => show({ name: "home", y: 0 });
