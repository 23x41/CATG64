// emu.js: a small CATG64 for the phone: assembles .aa source and runs it one opcode
// at a time.  Addresses, opcode sizes and results are CATG64.py's (trainer/test.py
// compares the two).  Library routines (PUTN, STRLEN ...) run as one step; opcodes
// that need the real machine (ports, tables, MSRs) stop with a message.
(function (root) {
"use strict";
const M = (1n << 64n) - 1n, BASE = 0x1000000n, DTOP = 0x180000n, RTOP = 0x200000n, EXIT = 0xFFFFFFFFFFFF0000n;
const s64 = v => BigInt.asIntN(64, v), u64 = v => BigInt.asUintN(64, v);
const ESC = { n: "\n", t: "\t", r: "\r", 0: "\0", "\\": "\\", '"': '"', "'": "'", e: "\x1b", b: "\b" };
const MSYM = { "+": "INC", "-": "DEC", "=": "NE", "/": "GE", "^": "LE", "|": "MAX", ";": "MIN", ".": "ABS", ",": "DEPTH", "$": "RAND", "&": "NIP", "`": "TUCK", "[": "DDUP", "]": "DDROP", "(": "ZERO", ")": "ONE", "?": "GETC" };
const ALIAS = { PUSH: "LIT", NOP: "START", LOAD: "FETCH", LOAD8: "FETCH8", LOAD16: "FETCH16", LOAD32: "FETCH32", INVERT: "INV", JUMP: "JMP", HLT: "WAIT" };
const MALIAS = { EMIT: "PUTC", PRINT: "PUTN" };
const CONST = { PROGRAM_BASE: BASE, DSTACK_TOP: DTOP, RSTACK_TOP: RTOP, FREE_MEM: 0x200000n, VGA_TEXT: 0xB8000n, COM1: 0x3F8n, TRUE: 1n, FALSE: 0n };
const LIB = ["PUTC", "PUTS", "PUTN", "PUTU", "PUTHEX", "STRLEN", "STREQ", "MAX", "MIN", "ABS", "SIGN", "DEPTH", "ATOI", "CLS"];
const isW = c => c !== undefined && /[A-Za-z0-9_]/.test(c), isA = c => c !== undefined && /[A-Za-z_]/.test(c), isD = c => c !== undefined && /[0-9]/.test(c);
class Err extends Error {}

let OPS = null, SYM = null, MAC = null, HW = null;
function init(data) {
  OPS = {}; SYM = {}; MAC = {}; HW = {};
  for (const o of data.ops) { OPS[o.n] = o; SYM[o.s] = o.n; }
  for (const m of data.macros) if (!/__/.test(m.x)) MAC[m.n] = m.x; else if (!LIB.includes(m.n)) HW[m.n] = 1;
  for (const k in data.consts) CONST[k] = BigInt(data.consts[k]);
  MAC.CR = "K 10 PUTC";
}

function tokenize(src, at0) {
  const t = []; let i = 0, line = 1; const n = src.length;
  const err = m => { throw new Err(`line ${line}: ${m}`); };
  const push = (k, v, a) => t.push({ k, v, line, a: at0 === undefined ? a : at0, b: at0 === undefined ? i : at0 });
  const esc = j => {
    const c = src[j];
    if (c === "x") { const h = src.slice(j + 1, j + 3); if (!/^[0-9a-fA-F]{2}$/.test(h)) err("bad \\x escape"); return [String.fromCharCode(parseInt(h, 16)), j + 3]; }
    if (c in ESC) return [ESC[c], j + 1];
    err(`unknown escape \\${c}`);
  };
  while (i < n) {
    const ch = src[i], a = i;
    if (ch === "\n") { line++; i++; continue; }
    if (/\s/.test(ch)) { i++; continue; }
    if (ch === "#") { while (i < n && src[i] !== "\n") i++; continue; }
    if (ch === '"' || (ch === "&" && src[i + 1] === '"')) {
      i += ch === "&" ? 2 : 1; let s = "";
      for (;;) {
        if (i >= n || src[i] === "\n") err("unterminated string");
        if (src[i] === '"') { i++; break; }
        if (src[i] === "\\") { const [e, j] = esc(i + 1); s += e; i = j; continue; }
        s += src[i++];
      }
      push(ch === "&" ? "SADDR" : "STR", s, a); continue;
    }
    if (ch === "'") {
      if (i + 2 < n && src[i + 1] !== "\\" && src[i + 2] === "'" && src[i + 1] !== "\n") { i += 3; push("NUM", BigInt(src.charCodeAt(a + 1)), a); continue; }
      if (src[i + 1] === "\\") { const [e, j] = esc(i + 2); if (src[j] === "'") { i = j + 1; push("NUM", BigInt(e.charCodeAt(0)), a); continue; } }
      i++; push("SYM", "'", a); continue;
    }
    if (ch === ":" && isW(src[i + 1])) { i++; while (isW(src[i])) i++; push("LABEL", src.slice(a + 1, i).toUpperCase(), a); continue; }
    if (ch === "." && /[A-Za-z]/.test(src[i + 1] || "")) { i++; while (isW(src[i])) i++; push("DIR", src.slice(a + 1, i).toLowerCase(), a); continue; }
    if (isD(ch) || (ch === "-" && isD(src[i + 1]))) {
      i++; while (isW(src[i])) i++;
      const txt = src.slice(a, i), neg = txt[0] === "-", body = (neg ? txt.slice(1) : txt).toLowerCase().replace(/_/g, "");
      if (!/^(0x[0-9a-f]+|0b[01]+|[0-9]+)$/.test(body)) err(`bad number '${txt}'`);
      const v = BigInt(body.replace(/^0+(?=\d)/, "")); push("NUM", neg ? -v : v, a); continue;
    }
    if (isA(ch)) {
      while (isW(src[i])) i++; const w = src.slice(a, i);
      if (w.length === 1 && (w in SYM || w in MSYM)) push("SYM", w, a); else push("WORD", w.toUpperCase(), a); continue;
    }
    if (ch in SYM || ch in MSYM) { i++; push("SYM", ch, a); continue; }
    err(`unexpected character '${ch}'`);
  }
  return t;
}

function assemble(src) {
  const items = [], labels = {}, consts = Object.assign({}, CONST), macros = {}, strs = {}, order = [];
  const stack = [[tokenize(src), 0]];
  const err = (t, m) => { throw new Err(`line ${t.line}: ${m}`); };
  const next = () => { while (stack.length) { const s = stack[stack.length - 1]; if (s[1] < s[0].length) return s[0][s[1]++]; stack.pop(); } return null; };
  const peek = () => { for (let k = stack.length - 1; k >= 0; k--) if (stack[k][1] < stack[k][0].length) return stack[k][0][stack[k][1]]; return null; };
  const args = t => { const o = []; for (;;) { const x = peek(); if (!x || x.line !== t.line || x.k === "DIR" || x.k === "LABEL") return o; o.push(next()); } };
  const reserved = n => n in OPS || n in ALIAS || n in MAC || n in MALIAS || LIB.includes(n) || (n.length === 1 && (n in SYM || n in MSYM));
  const define = (n, t) => { if (reserved(n)) err(t, `${n} is an opcode or macro name`); if (n in labels || n in consts || n in macros) err(t, `${n} is already defined`); };
  const strLabel = s => { if (!(s in strs)) { strs[s] = "__STR" + order.length; order.push(s); } return strs[s]; };
  const val = (t, ref) => {
    if (t.k === "NUM") return t.v;
    if (t.k === "WORD") { if (t.v in consts) return consts[t.v]; if (ref) return null; err(t, `${t.v} is not a constant`); }
    err(t, "expected a number");
  };
  const range = (v, bits, t) => { if (v < -(1n << BigInt(bits - 1)) || v >= 1n << BigInt(bits)) err(t, `${v} does not fit in ${bits} bits`); return v; };
  const bytes = (v, n) => { const o = []; v = u64(v); for (let k = 0; k < n; k++) { o.push(Number(v & 255n)); v >>= 8n; } return o; };
  const latin = (s, t) => [...s].map(c => { const v = c.codePointAt(0); if (v > 255) err(t, "only characters 0-255 allowed in strings"); return v; });
  const emit = (name, t, x) => items.push(Object.assign({ k: "op", name, line: t.line, a: t.a, b: t.b }, x));
  const expand = (n, t) => {
    if (stack.length > 200) err(t, "macros nest too deeply");
    if (LIB.includes(n)) { items.push({ k: "lib", name: n, line: t.line, a: t.a, b: t.b }); return; }
    if (!(n in MAC)) err(t, `${n} needs the real machine`);
    stack.push([tokenize(MAC[n], t.a).map(x => Object.assign(x, { line: t.line, a: t.a, b: t.b })), 0]);
  };
  for (let t; (t = next());) {
    if (t.k === "LABEL") { define(t.v, t); labels[t.v] = items.length; continue; }
    if (t.k === "NUM") { emit("LIT", t, { imm: t.v }); continue; }
    if (t.k === "STR") { items.push({ k: "lib", name: "SAY", ref: strLabel(t.v), line: t.line, a: t.a, b: t.b }); continue; }
    if (t.k === "SADDR") { emit("LIT", t, { ref: strLabel(t.v) }); continue; }
    if (t.k === "DIR") {
      const d = t.v;
      if (d === "const") { const a = args(t); if (a.length !== 2 || a[0].k !== "WORD") err(t, ".const NAME value (names need 2+ characters)"); define(a[0].v, a[0]); consts[a[0].v] = val(a[1]); continue; }
      if (d === "byte" || d === "word" || d === "dword") {
        const n = { byte: 1, word: 2, dword: 4 }[d], o = [], a = args(t); if (!a.length) err(t, `.${d} needs values`);
        for (const x of a) if (x.k === "STR") { if (n > 1) err(x, "strings only in .byte"); o.push(...latin(x.v, x)); } else o.push(...bytes(range(val(x), n * 8, x), n));
        items.push({ k: "data", data: o }); continue;
      }
      if (d === "quad") { const a = args(t); if (!a.length) err(t, ".quad needs values"); for (const x of a) { const v = val(x, true); items.push(v === null ? { k: "addr", ref: x.v, line: x.line } : { k: "data", data: bytes(range(v, 64, x), 8) }); } continue; }
      if (d === "string" || d === "ascii") { const a = args(t); if (a.length !== 1 || a[0].k !== "STR") err(t, `.${d} "text"`); items.push({ k: "data", data: latin(a[0].v, t).concat(d === "string" ? [0] : []) }); continue; }
      if (d === "zero" || d === "align") { const a = args(t); if (a.length !== 1) err(t, `.${d} n`); const v = val(a[0]); if (v < 0n || v > 1000000n || (d === "align" && v === 0n)) err(t, `bad .${d} ${v}`); items.push({ k: d, n: Number(v) }); continue; }
      if (d === "macro") {
        const a = args(t); if (a.length !== 1 || a[0].k !== "WORD") err(t, "write .macro NAME alone on its line"); define(a[0].v, a[0]);
        const body = []; for (;;) { const x = next(); if (!x) err(t, `.macro ${a[0].v} has no .endm`); if (x.k === "DIR" && x.v === "endm") break; if (x.k === "LABEL") err(x, "labels are not allowed inside macros"); body.push(x); }
        macros[a[0].v] = body; continue;
      }
      err(t, d === "endm" ? ".endm without .macro" : `.${d} works only on the computer`);
    }
    let name = null; const v = t.v;
    if (t.k === "SYM") { if (v in SYM) name = SYM[v]; else { expand(MSYM[v], t); continue; } }
    else if (v in OPS) name = v;
    else if (v in ALIAS) name = ALIAS[v];
    else if (v in MAC || v in MALIAS || LIB.includes(v)) { expand(MALIAS[v] || v, t); continue; }
    else if (v in HW && v !== "CR" || v.startsWith("__")) err(t, `${v} needs the real machine: run this one in CATG64 or the playground`);
    else if (v in macros) { if (stack.length > 200) err(t, `macro ${v} nests too deeply`); stack.push([macros[v].map(x => Object.assign({}, x)), 0]); continue; }
    else { emit("LIT", t, v in consts ? { imm: consts[v] } : { ref: v }); continue; }
    if (name === "LIT" || name === "INT") {
      const x = next(); if (!x) err(t, `${name} needs an operand`);
      const p = Object.assign({}, t, { b: x.b });
      if (x.k === "NUM") emit(name, p, { imm: x.v });
      else if (x.k === "WORD" && !reserved(x.v)) emit(name, p, x.v in consts ? { imm: consts[x.v] } : { ref: x.v });
      else if (x.k === "SADDR" && name === "LIT") emit("LIT", p, { ref: strLabel(x.v) });
      else err(x, `${name} needs a number or name`);
    } else emit(name, t);
  }
  items.push({ k: "op", name: "HALT", line: 0, a: -1, b: -1 });
  for (const s of order) { labels[strs[s]] = items.length; items.push({ k: "data", data: latin(s, { line: 0 }).concat([0]) }); }
  let a = BASE; const at = [];
  for (const it of items) {                       // layout: the same sizes as CATG64.py
    at.push(a);
    if (it.k === "op") a += BigInt(OPS[it.name].size);
    else if (it.k === "lib") a += it.name === "SAY" ? 43n : 26n;      // LIT [LIT] CALL
    else if (it.k === "data") a += BigInt(it.data.length);
    else if (it.k === "zero") a += BigInt(it.n);
    else if (it.k === "align") a += BigInt((it.n - Number(a % BigInt(it.n))) % it.n);
    else a += 8n;
  }
  at.push(a);
  for (const it of items) if (it.ref) {
    if (it.ref in labels) it.imm = at[labels[it.ref]];
    else if (it.ref in consts) it.imm = consts[it.ref];
    else throw new Err(`line ${it.line}: unknown name ${it.ref}`);
  }
  return { items, at, labels };
}

class Machine {
  constructor(src) {
    const p = assemble(src); this.p = p; this.pages = new Map(); this.code = new Map();
    this.ds = []; this.rs = [EXIT]; this.out = ""; this.steps = 0; this.done = ""; this.pc = BASE; this.last = null;
    p.items.forEach((it, i) => {
      const a = p.at[i];
      if (it.k === "op" || it.k === "lib") this.code.set(a, { it, next: p.at[i + 1] });
      else if (it.k === "data") it.data.forEach((b, k) => this.wb(a + BigInt(k), b));
      else if (it.k === "addr") this.wr(a, 8, it.imm);
    });
  }
  page(a) { const n = a >> 12n; let p = this.pages.get(n); if (!p) { if (this.pages.size > 4096) throw new Err("too much memory used"); this.pages.set(n, p = new Uint8Array(4096)); } return p; }
  chk(a) { if (a >= 0x8000000n) throw new Err(`page fault: address 0x${a.toString(16).toUpperCase()} is not there`); }
  rb(a) { a = u64(a); this.chk(a); const p = this.pages.get(a >> 12n); return p ? p[Number(a & 4095n)] : 0; }
  wb(a, v) { a = u64(a); this.chk(a); this.page(a)[Number(a & 4095n)] = v; }
  rd(a, n) { let v = 0n; for (let k = n - 1; k >= 0; k--) v = (v << 8n) | BigInt(this.rb(a + BigInt(k))); return v; }
  wr(a, n, v) { v = u64(v); for (let k = 0; k < n; k++) { this.wb(a + BigInt(k), Number(v & 255n)); v >>= 8n; } }
  push(v) { if (this.ds.length > 57000) throw new Err("data stack overflow"); this.ds.push(u64(v)); }
  pop() { if (!this.ds.length) throw new Err("the data stack is empty: this opcode needs more items"); return this.ds.pop(); }
  pick(n) { const i = this.ds.length - 1 - n; if (i < 0) throw new Err("that item does not exist: the stack is not that deep"); return this.ds[i]; }
  str(a) { let s = ""; for (let k = 0; k < 10000; k++) { const b = this.rb(a + BigInt(k)); if (!b) return s; s += String.fromCharCode(b); } return s; }
  say(s) { this.out += s; if (this.out.length > 20000) throw new Err("too much output"); }
  jump(a) { if (a === EXIT) { this.done = "returned"; return; } if (!this.code.has(a)) throw new Err(`jump to 0x${a.toString(16).toUpperCase()}, which is not an instruction`); this.pc = a; }
  cur() { const c = this.code.get(this.pc); return c && !this.done ? c.it : null; }
  step() {
    if (this.done) return false;
    const c = this.code.get(this.pc);
    try {
      if (!c) throw new Err("ran into data: there is no instruction here");
      this.steps++; this.last = c.it; this.pc = c.next;
      if (c.it.k === "lib") this.lib(c.it); else this.op(c.it.name, c.it.imm);
    } catch (e) { if (!(e instanceof Err)) throw e; this.done = e.message; this.failed = true; }
    return !this.done;
  }
  run(max) { while (this.steps < max && this.step()); if (!this.done) { this.done = `stopped after ${max} steps`; this.failed = true; } return this; }
  lib(it) {
    const n = it.name;
    if (n === "SAY") this.say(this.str(it.imm));
    else if (n === "PUTC") this.say(String.fromCharCode(Number(this.pop() & 255n)));
    else if (n === "PUTS") this.say(this.str(this.pop()));
    else if (n === "PUTN") this.say(s64(this.pop()).toString());
    else if (n === "PUTU") this.say(this.pop().toString());
    else if (n === "PUTHEX") this.say(this.pop().toString(16).toUpperCase().padStart(16, "0"));
    else if (n === "STRLEN") this.push(BigInt(this.str(this.pop()).length));
    else if (n === "STREQ") { const b = this.str(this.pop()), a = this.str(this.pop()); this.push(a === b ? 1n : 0n); }
    else if (n === "MAX" || n === "MIN") { const b = this.pop(), a = this.pop(), lt = s64(a) < s64(b); this.push((n === "MAX") === lt ? b : a); }
    else if (n === "ABS") { const a = s64(this.pop()); this.push(a < 0n ? -a : a); }
    else if (n === "SIGN") { const a = s64(this.pop()); this.push(a > 0n ? 1n : a < 0n ? -1n : 0n); }
    else if (n === "DEPTH") this.push(BigInt(this.ds.length));
    else if (n === "ATOI") { const m = /^ *(-?)(\d*)/.exec(this.str(this.pop())); const v = BigInt(m[2] || "0"); this.push(m[1] ? -v : v); }
    else if (n === "CLS") this.out = "";
  }
  op(n, imm) {
    const bin = f => { const b = this.pop(), a = this.pop(); this.push(f(a, b)); }, S = s64, B = v => (v ? 1n : 0n);
    switch (n) {
      case "LIT": this.push(imm); break;
      case "DUP": this.push(this.pick(0)); break;
      case "DROP": this.pop(); break;
      case "SWAP": { const b = this.pop(), a = this.pop(); this.push(b); this.push(a); break; }
      case "OVER": this.push(this.pick(1)); break;
      case "ROT": { const c = this.pop(), b = this.pop(), a = this.pop(); this.push(b); this.push(c); this.push(a); break; }
      case "PICK": { const k = this.pop(); if (k >= BigInt(this.ds.length)) throw new Err("PICK reaches below the bottom of the stack"); this.push(this.pick(Number(k))); break; }
      case "TOR": this.rs.push(this.pop()); break;
      case "RFROM": if (!this.rs.length) throw new Err("the return stack is empty"); this.push(this.rs.pop()); break;
      case "ADD": bin((a, b) => a + b); break;
      case "SUB": bin((a, b) => a - b); break;
      case "MUL": bin((a, b) => a * b); break;
      case "DIV": bin((a, b) => (b ? S(a) / S(b) : 0n)); break;
      case "MOD": bin((a, b) => (b ? S(a) % S(b) : 0n)); break;
      case "UDIVMOD": { const b = this.pop(), a = this.pop(); this.push(b ? a % b : 0n); this.push(b ? a / b : 0n); break; }
      case "NEG": this.push(-this.pop()); break;
      case "AND": bin((a, b) => a & b); break;
      case "OR": bin((a, b) => a | b); break;
      case "XOR": bin((a, b) => a ^ b); break;
      case "INV": this.push(~this.pop()); break;
      case "SHL": bin((a, b) => a << (b & 63n)); break;
      case "SHR": bin((a, b) => a >> (b & 63n)); break;
      case "SAR": bin((a, b) => S(a) >> (b & 63n)); break;
      case "EQ": bin((a, b) => B(a === b)); break;
      case "LT": bin((a, b) => B(S(a) < S(b))); break;
      case "GT": bin((a, b) => B(S(a) > S(b))); break;
      case "ULT": bin((a, b) => B(a < b)); break;
      case "NOT": this.push(B(this.pop() === 0n)); break;
      case "JMP": this.jump(this.pop()); break;
      case "JZ": { const a = this.pop(), f = this.pop(); if (!f) this.jump(a); break; }
      case "JNZ": { const a = this.pop(), f = this.pop(); if (f) this.jump(a); break; }
      case "CALL": { const a = this.pop(); this.rs.push(this.pc); this.jump(a); break; }
      case "RET": if (!this.rs.length) throw new Err("R with an empty return stack"); this.jump(this.rs.pop()); break;
      case "HALT": this.done = "halted"; break;
      case "FETCH": this.push(this.rd(this.pop(), 8)); break;
      case "FETCH8": this.push(this.rd(this.pop(), 1)); break;
      case "FETCH16": this.push(this.rd(this.pop(), 2)); break;
      case "FETCH32": this.push(this.rd(this.pop(), 4)); break;
      case "STORE": { const a = this.pop(); this.wr(a, 8, this.pop()); break; }
      case "STORE8": { const a = this.pop(); this.wr(a, 1, this.pop()); break; }
      case "STORE16": { const a = this.pop(); this.wr(a, 2, this.pop()); break; }
      case "STORE32": { const a = this.pop(); this.wr(a, 4, this.pop()); break; }
      case "MOVE": { const k = this.pop(), d = this.pop(), s = this.pop(); if (k > 1000000n) throw new Err("MOVE of more than 1,000,000 bytes"); const t = []; for (let i = 0n; i < k; i++) t.push(this.rb(s + i)); t.forEach((b, i) => this.wb(d + BigInt(i), b)); break; }
      case "FILL": { const b = Number(this.pop() & 255n), k = this.pop(), d = this.pop(); if (k > 1000000n) throw new Err("FILL of more than 1,000,000 bytes"); for (let i = 0n; i < k; i++) this.wb(d + i, b); break; }
      case "START": case "CLI": case "STI": break;
      case "OUTB": { const p = this.pop(), v = this.pop(); if (p === 0x3F8n) { if ((v & 255n) !== 13n) this.say(String.fromCharCode(Number(v & 255n))); break; } throw new Err("OUTB: only port 0x3F8 (serial) exists on the phone"); }
      default: throw new Err(`${n} needs the real machine: run this one in CATG64 or the playground`);
    }
  }
}
root.Emu = { init, Machine, assemble, tokenize, s64, Err };
if (typeof module !== "undefined") module.exports = root.Emu;
})(typeof window !== "undefined" ? window : globalThis);
