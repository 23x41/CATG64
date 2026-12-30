// jsregex.js -- regular expressions, for lib/js.aa
//
// Run once, after lib/jsprelude.js, the first time a script makes a
// RegExp (a /literal/ becomes __regexp("literal", "flags")) or calls
// match, matchAll or search.  The matcher itself is lib/jsrx.aa's
// __rxexec; this file parses and compiles the pattern, and replaces
// String.prototype.replace, replaceAll and split with ones that know
// regular expressions (and $1, $& ... and replacer functions).
// The pattern is parsed into a tree, then compiled into the program that
// lib/jsrx.aa's __rxexec runs (its opcodes are listed there).
function __rxparse(src, flags) {
  let i = 0, ngroups = 1;
  const names = {};
  const err = (m) => { throw new SyntaxError("Invalid regular expression: /" + src + "/: " + m); };
  const peek = () => src[i];
  const utf8 = () => {                                  // the code point at i, i past it
    const b = src.charCodeAt(i++);
    if (b < 0xC0) return b;
    const n = b < 0xE0 ? 1 : b < 0xF0 ? 2 : 3;
    let c = b & (n === 1 ? 31 : n === 2 ? 15 : 7);
    for (let k = 0; k < n && i < src.length; k++) c = (c << 6) | (src.charCodeAt(i++) & 63);
    return c;
  };
  const hex = (n) => { const h = src.substr(i, n); const v = parseInt(h, 16); if (h.length < n || v !== v) err("bad escape"); i += n; return v; };
  const classEsc = (c) => {                             // \d \w \s and their negations as ranges
    if (c === "d") return { neg: false, r: [[48, 57]] };
    if (c === "D") return { neg: true, r: [[48, 57]] };
    if (c === "w") return { neg: false, r: [[48, 57], [65, 90], [95, 95], [97, 122]] };
    if (c === "W") return { neg: true, r: [[48, 57], [65, 90], [95, 95], [97, 122]] };
    if (c === "s") return { neg: false, r: [[9, 13], [32, 32], [160, 160], [0x1680, 0x1680], [0x2000, 0x200A], [0x2028, 0x2029], [0x202F, 0x202F], [0x205F, 0x205F], [0x3000, 0x3000], [0xFEFF, 0xFEFF]] };
    if (c === "S") return { neg: true, r: [[9, 13], [32, 32], [160, 160], [0x1680, 0x1680], [0x2000, 0x200A], [0x2028, 0x2029], [0x202F, 0x202F], [0x205F, 0x205F], [0x3000, 0x3000], [0xFEFF, 0xFEFF]] };
    return null;
  };
  const escChar = () => {                               // after a \: one character's code
    const c = src[i++];
    if (c === "n") return 10; if (c === "t") return 9; if (c === "r") return 13;
    if (c === "f") return 12; if (c === "v") return 11; if (c === "0") return 0;
    if (c === "x") return hex(2);
    if (c === "u") {
      if (src[i] === "{") { i++; const j = src.indexOf("}", i); const v = parseInt(src.slice(i, j), 16); i = j + 1; return v; }
      return hex(4);
    }
    if (c === "c") { const l = src.charCodeAt(i++); return l % 32; }
    if (c === undefined) err("\\ at end of pattern");
    i--; return utf8();
  };
  function alt() {
    const alts = [seq()];
    while (peek() === "|") { i++; alts.push(seq()); }
    return alts.length === 1 ? alts[0] : { t: "alt", alts };
  }
  function seq() {
    const items = [];
    while (i < src.length && peek() !== "|" && peek() !== ")") items.push(quant());
    return { t: "seq", items };
  }
  function num() { const s = i; while (src[i] >= "0" && src[i] <= "9") i++; return s === i ? -1 : parseInt(src.slice(s, i), 10); }
  function quant() {
    let a = atom();
    for (;;) {
      const c = peek(); let min, max;
      if (c === "*") { min = 0; max = -1; i++; }
      else if (c === "+") { min = 1; max = -1; i++; }
      else if (c === "?") { min = 0; max = 1; i++; }
      else if (c === "{") {
        const save = i; i++;
        min = num();
        if (min < 0) { i = save; return a; }
        max = min;
        if (src[i] === ",") { i++; max = num(); }
        if (src[i] !== "}") { i = save; return a; }
        i++;
      } else return a;
      let greedy = true;
      if (peek() === "?") { greedy = false; i++; }
      if (a.t === "bol" || a.t === "eol" || a.t === "look") continue;
      a = { t: "rep", a, min, max, greedy };
    }
  }
  function atom() {
    const c = src[i];
    if (c === "(") {
      i++;
      if (src[i] === "?") {
        const k = src[i + 1];
        if (k === ":") { i += 2; const a = alt(); if (src[i++] !== ")") err("missing )"); return a; }
        if (k === "=" || k === "!") { i += 2; const a = alt(); if (src[i++] !== ")") err("missing )"); return { t: "look", neg: k === "!", a }; }
        if (k === "<" && (src[i + 2] === "=" || src[i + 2] === "!")) {
          const neg = src[i + 2] === "!"; i += 3; const a = alt(); if (src[i++] !== ")") err("missing )");
          return { t: "lookb", neg, a };
        }
        if (k === "<") {
          const j = src.indexOf(">", i); const name = src.slice(i + 2, j); i = j + 1;
          const n = ngroups++; names[name] = n;
          const a = alt(); if (src[i++] !== ")") err("missing )");
          return { t: "group", n, a };
        }
        err("bad group");
      }
      const n = ngroups++;
      const a = alt(); if (src[i++] !== ")") err("missing )");
      return { t: "group", n, a };
    }
    if (c === "[") return cls();
    if (c === ".") { i++; return { t: "any" }; }
    if (c === "^") { i++; return { t: "bol" }; }
    if (c === "$") { i++; return { t: "eol" }; }
    if (c === "\\") {
      i++;
      const e = src[i];
      const ce = classEsc(e);
      if (ce) { i++; return { t: "class", neg: ce.neg, r: ce.r }; }
      if (e === "b") { i++; return { t: "wordb" }; }
      if (e === "B") { i++; return { t: "nwordb" }; }
      if (e >= "1" && e <= "9") { const n = num(); return { t: "bref", n }; }
      if (e === "k" && src[i + 1] === "<") { const j = src.indexOf(">", i); const name = src.slice(i + 2, j); i = j + 1; return { t: "bref", name }; }
      return { t: "char", c: escChar() };
    }
    if (c === ")") err("unmatched )");
    if ((c === "*" || c === "+" || c === "?") ) err("nothing to repeat");
    return { t: "char", c: utf8() };
  }
  function cls() {
    i++;
    let neg = false;
    if (src[i] === "^") { neg = true; i++; }
    const r = [], subs = [];
    let first = true;
    while (i < src.length && (src[i] !== "]" || false)) {
      let lo;
      if (src[i] === "\\") {
        i++;
        const ce = classEsc(src[i]);
        if (ce) { i++; if (ce.neg) subs.push(ce); else r.push(...ce.r); first = false; continue; }
        if (src[i] === "b") { i++; lo = 8; } else lo = escChar();
      } else lo = utf8();
      let hi = lo;
      if (src[i] === "-" && src[i + 1] !== "]" && i + 1 < src.length) {
        i++;
        if (src[i] === "\\") { i++; const ce = classEsc(src[i]); if (ce) { i++; r.push([lo, lo], [45, 45]); if (!ce.neg) r.push(...ce.r); continue; } hi = escChar(); }
        else hi = utf8();
        if (hi < lo) err("range out of order in character class");
      }
      r.push([lo, hi]);
      first = false;
    }
    if (src[i] !== "]") err("missing ]");
    i++;
    if (subs.length) {                                    // [\D\W ...]: what the negated sets leave
      for (const s of subs) {
        let last = 0;
        const sorted = s.r.slice().sort((a, b) => a[0] - b[0]);
        for (const [a, b] of sorted) { if (a > last) r.push([last, a - 1]); last = b + 1; }
        r.push([last, 0x10FFFF]);
      }
    }
    return { t: "class", neg, r };
  }
  const tree = alt();
  if (i < src.length) err(src[i] === ")" ? "unmatched )" : "unexpected " + src[i]);
  return { tree, ngroups, names };
}

function __rxcompile(src, flags) {
  const { tree, ngroups, names } = __rxparse(src, flags);
  const ic = flags.includes("i"), ml = flags.includes("m"), dotall = flags.includes("s");
  const code = [0];
  let nslots = ngroups * 2;
  const fold = (r) => {                                  // i: both cases of ASCII letters
    const out = r.slice();
    for (const [lo, hi] of r) {
      const a = Math.max(lo, 65), b = Math.min(hi, 90);
      if (a <= b) out.push([a + 32, b + 32]);
      const c = Math.max(lo, 97), d = Math.min(hi, 122);
      if (c <= d) out.push([c - 32, d - 32]);
    }
    return out;
  };
  const enc = (c) => {                                   // a code point as UTF-8 bytes
    if (c < 0x80) return [c];
    if (c < 0x800) return [0xC0 | c >> 6, 0x80 | c & 63];
    if (c < 0x10000) return [0xE0 | c >> 12, 0x80 | c >> 6 & 63, 0x80 | c & 63];
    return [0xF0 | c >> 18, 0x80 | c >> 12 & 63, 0x80 | c >> 6 & 63, 0x80 | c & 63];
  };
  function emit(n) {
    switch (n.t) {
      case "seq": for (const x of n.items) emit(x); return;
      case "char": {
        const c = n.c;
        if (ic && ((c >= 65 && c <= 90) || (c >= 97 && c <= 122))) { code.push(4, 0, 2, c | 32, c | 32, c & ~32, c & ~32); return; }
        for (const b of enc(c)) code.push(1, b);
        return;
      }
      case "any": code.push(dotall ? 3 : 2); return;
      case "class": {
        const r = ic ? fold(n.r) : n.r;
        code.push(4, n.neg ? 1 : 0, r.length);
        for (const [lo, hi] of r) code.push(lo, hi);
        return;
      }
      case "bol": code.push(ml ? 7 : 5); return;
      case "eol": code.push(ml ? 8 : 6); return;
      case "wordb": code.push(9); return;
      case "nwordb": code.push(10); return;
      case "group": code.push(13, n.n * 2); emit(n.a); code.push(13, n.n * 2 + 1); return;
      case "bref": code.push(ic ? 15 : 14, n.name !== undefined ? names[n.name] : n.n); return;
      case "look": case "lookb": {
        code.push(n.t === "look" ? 16 : 17, n.neg ? 1 : 0, 0);
        const at = code.length;
        emit(n.a);
        if (n.t === "lookb") code.push(18);
        code.push(0);
        code[at - 1] = code.length - at;
        return;
      }
      case "alt": {
        const ends = [];
        for (let k = 0; k < n.alts.length; k++) {
          if (k < n.alts.length - 1) {
            code.push(11, code.length + 3, 0);
            const fix = code.length - 1;
            emit(n.alts[k]);
            code.push(12, 0); ends.push(code.length - 1);
            code[fix] = code.length;
          } else emit(n.alts[k]);
        }
        for (const e of ends) code[e] = code.length;
        return;
      }
      case "rep": {
        const { a, min, max, greedy } = n;
        for (let k = 0; k < min; k++) emit(a);
        if (max === -1) {                                // a loop: each turn must move on
          const slot = nslots++;
          const top = code.length;
          code.push(11, 0, 0);
          const body = code.length;
          code.push(19, slot);
          emit(a);
          code.push(20, slot, top);
          const out = code.length;
          code[top + 1] = greedy ? body : out; code[top + 2] = greedy ? out : body;
        } else {
          const fixes = [];
          for (let k = min; k < max; k++) {
            const at = code.length;
            code.push(11, 0, 0);
            fixes.push(at);
            const body = code.length;
            emit(a);
            code[at + 1] = body;
          }
          const out = code.length;
          for (const at of fixes) { if (greedy) code[at + 2] = out; else { code[at + 2] = code[at + 1]; code[at + 1] = out; } }
        }
        return;
      }
    }
  }
  emit(tree);
  code.push(0);
  code[0] = nslots;
  return { prog: code, ngroups, names };
}

const __rxcache = {};
class RegExp {
  constructor(src, flags) {
    if (this === undefined) return new RegExp(src, flags);   // RegExp(...) without new
    if (src instanceof RegExp) { if (flags === undefined) flags = src.flags; src = src.source; }
    src = src === undefined ? "(?:)" : String(src);
    flags = flags === undefined ? "" : String(flags);
    const key = flags + "/" + src;
    this["#c"] = __rxcache[key] || (__rxcache[key] = __rxcompile(src, flags));
    this.source = src; this.flags = flags; this.lastIndex = 0;
  }
  get global() { return this.flags.includes("g"); }
  get ignoreCase() { return this.flags.includes("i"); }
  get multiline() { return this.flags.includes("m"); }
  get sticky() { return this.flags.includes("y"); }
  get dotAll() { return this.flags.includes("s"); }
  get unicode() { return this.flags.includes("u"); }
  exec(s) {
    s = String(s);
    const c = this["#c"], g = this.global || this.sticky;
    const start = g ? this.lastIndex : 0;
    if (start > s.length) { this.lastIndex = 0; return null; }
    const r = __rxexec(c.prog, s, start, this.sticky);
    if (r === null) { if (g) this.lastIndex = 0; return null; }
    if (g) this.lastIndex = r[1];
    const m = [];
    for (let k = 0; k < c.ngroups; k++) m.push(r[2 * k] < 0 || r[2 * k + 1] < 0 ? undefined : s.slice(r[2 * k], r[2 * k + 1]));
    m.index = r[0]; m.input = s;
    let groups;
    for (const name of Object.keys(c.names)) { if (!groups) groups = Object.create(null); groups[name] = m[c.names[name]]; }
    m.groups = groups;
    return m;
  }
  test(s) { return this.exec(s) !== null; }
  toString() { return "/" + this.source + "/" + this.flags; }
  [Symbol.split](s, limit) { return String.prototype.split.call(s, this, limit); }
}
function __regexp(src, flags) { return new RegExp(src, flags); }

const __replace0 = __SP.replace, __split0 = __SP.split, __replaceAll0 = __SP.replaceAll;
function __expand(rep, m, s, pos, groups) {              // $& $1 $<name> $$ $` $'
  let out = "";
  for (let k = 0; k < rep.length; k++) {
    const c = rep[k];
    if (c !== "$" || k + 1 >= rep.length) { out += c; continue; }
    const d = rep[k + 1];
    if (d === "$") { out += "$"; k++; }
    else if (d === "&") { out += m[0]; k++; }
    else if (d === "`") { out += s.slice(0, pos); k++; }
    else if (d === "'") { out += s.slice(pos + m[0].length); k++; }
    else if (d >= "0" && d <= "9") {
      let n = +d, w = 1;
      const d2 = rep[k + 2];
      if (d2 >= "0" && d2 <= "9" && n * 10 + +d2 < m.length) { n = n * 10 + +d2; w = 2; }
      if (n > 0 && n < m.length) { out += m[n] === undefined ? "" : m[n]; k += w; }
      else out += c;
    } else if (d === "<" && groups) {
      const j = rep.indexOf(">", k);
      if (j < 0) { out += c; continue; }
      const v = groups[rep.slice(k + 2, j)];
      out += v === undefined ? "" : v; k = j;
    } else out += c;
  }
  return out;
}
function __rxreplace(s, re, rep, all) {
  const fn = typeof rep === "function";
  if (!fn) rep = String(rep);
  const g = all || re.global;
  let out = "", last = 0;
  re.lastIndex = 0;
  for (;;) {
    const m = re.global || re.sticky ? re.exec(s) : (g ? null : re.exec(s));
    if (!m) break;
    const pos = m.index;
    out += s.slice(last, pos);
    out += fn ? String(rep(...m, pos, s, ...(m.groups ? [m.groups] : []))) : __expand(rep, m, s, pos, m.groups);
    last = pos + m[0].length;
    if (!g) break;
    if (m[0].length === 0) { if (re.lastIndex >= s.length) { break; } re.lastIndex++; }
  }
  if (g) re.lastIndex = 0;
  return out + s.slice(last);
}
__SP.replace = function (p, rep) {
  const s = String(this);
  if (p instanceof RegExp) return __rxreplace(s, p, rep, false);
  if (typeof rep === "function") {
    p = String(p);
    const i = s.indexOf(p);
    return i < 0 ? s : s.slice(0, i) + String(rep(p, i, s)) + s.slice(i + p.length);
  }
  if (String(rep).includes("$")) {
    p = String(p);
    const i = s.indexOf(p);
    return i < 0 ? s : s.slice(0, i) + __expand(String(rep), [p], s, i) + s.slice(i + p.length);
  }
  return __replace0.call(s, p, rep);
};
__SP.replaceAll = function (p, rep) {
  const s = String(this);
  if (p instanceof RegExp) {
    if (!p.global) throw new TypeError("replaceAll must be called with a global RegExp");
    return __rxreplace(s, p, rep, true);
  }
  p = String(p);
  if (typeof rep !== "function" && !String(rep).includes("$")) return s.split(p).join(String(rep));
  let out = "", last = 0, i;
  const step = p.length || 1;
  while ((i = s.indexOf(p, last === 0 && out === "" ? 0 : last)) >= 0) {
    out += s.slice(last, i) + (typeof rep === "function" ? String(rep(p, i, s)) : __expand(String(rep), [p], s, i));
    last = i + p.length;
    if (p.length === 0) { out += s.slice(i, i + 1); last = i + 1; if (i >= s.length) break; }
  }
  return out + s.slice(last);
};
__SP.split = function (sep, limit) {
  const s = String(this);
  if (!(sep instanceof RegExp)) return __split0.call(s, sep, limit);
  const out = [], lim = limit === undefined ? 0x7FFFFFFF : limit >>> 0;
  if (lim === 0) return out;
  const re = new RegExp(sep.source, sep.flags.replace("g", "").replace("y", "") + "y");
  if (s.length === 0) return re.exec(s) ? out : [s];
  let p = 0, q = 0;
  while (q < s.length) {
    re.lastIndex = q;
    const m = re.exec(s);
    if (!m || re.lastIndex === p || m[0].length === 0 && q === p && false) { q++; continue; }
    const e = re.lastIndex;
    if (e === p) { q++; continue; }
    out.push(s.slice(p, q));
    if (out.length === lim) return out;
    for (let k = 1; k < m.length; k++) { out.push(m[k]); if (out.length === lim) return out; }
    p = q = e;
  }
  out.push(s.slice(p));
  return out;
};
__SP.match = function (re) {
  const s = String(this);
  if (!(re instanceof RegExp)) re = new RegExp(re);
  if (!re.global) return re.exec(s);
  const out = [];
  re.lastIndex = 0;
  for (;;) {
    const m = re.exec(s);
    if (!m) break;
    out.push(m[0]);
    if (m[0].length === 0) re.lastIndex++;
  }
  return out.length ? out : null;
};
__SP.matchAll = function (re) {
  const s = String(this);
  if (!(re instanceof RegExp)) re = new RegExp(re, "g");
  else if (!re.global) throw new TypeError("matchAll must be called with a global RegExp");
  const r = new RegExp(re.source, re.flags), out = [];
  for (;;) {
    const m = r.exec(s);
    if (!m) break;
    out.push(m);
    if (m[0].length === 0) r.lastIndex++;
  }
  return new __ListIter(out);
};
__SP.search = function (re) {
  if (!(re instanceof RegExp)) re = new RegExp(re);
  const r = new RegExp(re.source, re.flags.replace("g", "").replace("y", ""));
  const m = r.exec(String(this));
  return m ? m.index : -1;
};
RegExp.prototype["#@toStringTag"] = "RegExp";
