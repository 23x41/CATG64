// jsprelude.js -- built-ins written in JavaScript, for lib/js.aa
//
// Run once, in the global scope, the first time a script names one of
// them (__JS_LAZY): Map Set WeakMap WeakSet WeakRef queueMicrotask.
// Names that start with # are hidden: console.log, Object.keys,
// for-in, JSON and {...o} leave them out.  An object used as a key gets
// a hidden number (#oid); other keys are found through a string made
// from their type and value.  Arrays and symbols as keys are searched
// for one by one.
var __oids = 0;
function __hk(k) {
  const t = typeof k;
  if (t === "string") return "s" + k;
  if (t === "number") return k !== k ? "NaN" : "n" + (k === 0 ? 0 : k);
  if (t === "boolean" || k === undefined || k === null) return "p" + k;
  if ((t === "object" || t === "function") && !Array.isArray(k)) {
    let id = k["#oid"];
    if (id === undefined) { id = ++__oids; k["#oid"] = id; }
    return "o" + id;
  }
  return undefined;
}
const __gone = {};
class __ListIter {
  constructor(a) { this["#a"] = a; this["#p"] = 0; }
  next() {
    const a = this["#a"], p = this["#p"];
    if (p >= a.length) return { value: undefined, done: true };
    this["#p"] = p + 1;
    return { value: a[p], done: false };
  }
  [Symbol.iterator]() { return this; }
}
class __Coll {
  constructor() { this["#k"] = []; this["#v"] = []; this["#i"] = {}; this["#n"] = 0; }
  #find(k) {
    const h = __hk(k);
    if (h !== undefined) { const s = this["#i"][h]; return s === undefined ? -1 : s; }
    const ks = this["#k"];
    for (let j = 0; j < ks.length; j++) if (ks[j] === k) return j;
    return -1;
  }
  #put(k, v) {
    let s = this.#find(k);
    if (s >= 0) { this["#v"][s] = v; return; }
    s = this["#k"].length;
    this["#k"].push(k); this["#v"].push(v); this["#n"]++;
    const h = __hk(k);
    if (h !== undefined) this["#i"][h] = s;
  }
  get size() { return this["#n"]; }
  has(k) { return this.#find(k) >= 0; }
  delete(k) {
    const s = this.#find(k);
    if (s < 0) return false;
    const h = __hk(k);
    if (h !== undefined) delete this["#i"][h];
    this["#k"][s] = __gone; this["#v"][s] = undefined; this["#n"]--;
    if (this["#k"].length > 32 && this["#n"] * 2 < this["#k"].length) this.#pack();
    return true;
  }
  #pack() {
    const ok = this["#k"], ov = this["#v"];
    this["#k"] = []; this["#v"] = []; this["#i"] = {}; this["#n"] = 0;
    for (let j = 0; j < ok.length; j++) if (ok[j] !== __gone) this.#put(ok[j], ov[j]);
  }
  clear() { this["#k"] = []; this["#v"] = []; this["#i"] = {}; this["#n"] = 0; }
  #list(which) {
    const ks = this["#k"], vs = this["#v"], out = [];
    for (let j = 0; j < ks.length; j++) {
      if (ks[j] === __gone) continue;
      out.push(which === 0 ? ks[j] : which === 1 ? vs[j] : [ks[j], vs[j]]);
    }
    return out;
  }
  keys() { return new __ListIter(this.#list(0)); }
  values() { return new __ListIter(this.#list(1)); }
  entries() { return new __ListIter(this.#list(2)); }
  forEach(f, that) {
    const ks = this["#k"], vs = this["#v"];
    for (let j = 0; j < ks.length; j++) if (ks[j] !== __gone) f.call(that, vs[j], ks[j], this);
  }
}
class Map extends __Coll {
  constructor(it) { super(); if (it != null) for (const e of it) this.set(e[0], e[1]); }
  get(k) { const s = this.#find(k); return s < 0 ? undefined : this["#v"][s]; }
  set(k, v) { this.#put(k, v); return this; }
  [Symbol.iterator]() { return this.entries(); }
  static groupBy(list, f) {
    const m = new Map(); let i = 0;
    for (const x of list) { const k = f(x, i++); if (m.has(k)) m.get(k).push(x); else m.set(k, [x]); }
    return m;
  }
}
class Set extends __Coll {
  constructor(it) { super(); if (it != null) for (const x of it) this.add(x); }
  add(x) { this.#put(x, x); return this; }
  values() { return new __ListIter(this.#list(0)); }
  keys() { return this.values(); }
  entries() { return new __ListIter(this.#list(0).map(x => [x, x])); }
  forEach(f, that) { for (const x of this.#list(0)) f.call(that, x, x, this); }
  [Symbol.iterator]() { return this.values(); }
  union(o) { const s = new Set(this); for (const x of o.keys()) s.add(x); return s; }
  intersection(o) { const s = new Set(); for (const x of this.#list(0)) if (o.has(x)) s.add(x); return s; }
  difference(o) { const s = new Set(); for (const x of this.#list(0)) if (!o.has(x)) s.add(x); return s; }
  isSubsetOf(o) { for (const x of this.#list(0)) if (!o.has(x)) return false; return true; }
}
class WeakMap extends Map {}
class WeakSet extends Set {}
class WeakRef {
  constructor(o) { this["#o"] = o; }
  deref() { return this["#o"]; }
}
function queueMicrotask(f) { Promise.resolve().then(() => f()); }

// ---- what the built-in objects lacked ---------------------------------------
const __AP = Array.prototype;
function __arrof(o) { const a = [], n = Math.trunc(o.length) || 0; for (let i = 0; i < n; i++) a[i] = o[i]; return a; }
function __alike(f, o, args) {       // an array's method f on an object that has a length: what it changed goes back
  if (f.name === "toString") return Object.prototype.toString.call(o);
  if (f.name === "concat") return [o].concat(...args);
  const a = __arrof(o), n = a.length, r = f.apply(a, args);
  if (typeof o === "string" || !/^(push|pop|shift|unshift|splice|sort|reverse)$/.test(f.name)) return r;
  for (let i = 0; i < a.length; i++) o[i] = a[i];
  for (let i = a.length; i < n; i++) delete o[i];
  o.length = a.length;
  return r === a ? o : r;
}
__AP.at = function (i) { i = Math.trunc(i) || 0; if (i < 0) i += this.length; return this[i]; };
__AP.flat = function (depth = 1) {
  const out = [];
  const go = (a, d) => { for (const x of a) if (Array.isArray(x) && d > 0) go(x, d - 1); else out.push(x); };
  go(this, depth);
  return out;
};
__AP.flatMap = function (f, that) { return this.map(f, that).flat(1); };
__AP.findLast = function (f, that) { for (let i = this.length - 1; i >= 0; i--) if (f.call(that, this[i], i, this)) return this[i]; };
__AP.findLastIndex = function (f, that) { for (let i = this.length - 1; i >= 0; i--) if (f.call(that, this[i], i, this)) return i; return -1; };
__AP.entries = function () { return new __ListIter(__arrof(this).map((x, i) => [i, x])); };
__AP.keys = function () { return new __ListIter(__arrof(this).map((x, i) => i)); };
__AP.values = function () { return new __ListIter(__arrof(this)); };
__AP[Symbol.iterator] = __AP.values;
const __clip = (i, n, d) => { i = i === undefined ? d : Math.trunc(i) || 0; return i < 0 ? Math.max(n + i, 0) : Math.min(i, n); };
__AP.fill = function (v, s, e) { const n = this.length; for (let i = __clip(s, n, 0), j = __clip(e, n, n); i < j; i++) this[i] = v; return this; };
__AP.reduceRight = function (f, ...init) {
  let i = this.length - 1, acc;
  if (init.length) acc = init[0];
  else { if (i < 0) throw new TypeError("Reduce of empty array with no initial value"); acc = this[i--]; }
  for (; i >= 0; i--) acc = f(acc, this[i], i, this);
  return acc;
};
__AP.lastIndexOf = function (x, from) {
  const n = this.length;
  let i = from === undefined ? n - 1 : from < 0 ? n + from : Math.min(from, n - 1);
  for (; i >= 0; i--) if (this[i] === x) return i;
  return -1;
};
__AP.copyWithin = function (t, s, e) {
  const n = this.length, part = this.slice(__clip(s, n, 0), __clip(e, n, n));
  t = __clip(t, n, 0);
  for (let i = 0; i < part.length && t + i < n; i++) this[t + i] = part[i];
  return this;
};
__AP.toSorted = function (f) { return this.slice().sort(f); };
__AP.toReversed = function () { return this.slice().reverse(); };
__AP.toSpliced = function (...a) { const c = this.slice(); c.splice(...a); return c; };
__AP.with = function (i, v) { const c = this.slice(); if (i < 0) i += c.length; if (i < 0 || i >= c.length) throw new RangeError("Invalid index : " + i); c[i] = v; return c; };
Array.of = function (...a) { return a; };

Object.fromEntries = function (it) { const o = {}; for (const e of it) o[e[0]] = e[1]; return o; };
Object.defineProperties = function (o, ps) { for (const k of Object.keys(ps)) Object.defineProperty(o, k, ps[k]); return o; };
Object.is = function (a, b) { return a === b ? a !== 0 || 1 / a === 1 / b : a !== a && b !== b; };
Object.hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
Object.getOwnPropertyDescriptor = function (o, k) {
  if (!Object.hasOwn(o, k)) return undefined;
  const a = __acc(o, k);
  return a ? { get: a[0], set: a[1], enumerable: true, configurable: true } : { value: o[k], writable: true, enumerable: true, configurable: true };
};
Object.getOwnPropertyDescriptors = function (o) { const r = {}; for (const k of Object.keys(o)) r[k] = Object.getOwnPropertyDescriptor(o, k); return r; };
function __defs(o, ps) { return Object.defineProperties(o, ps); }
Object.isFrozen = function () { return false; };
Object.isSealed = function () { return false; };
Object.seal = function (o) { return o; };
Object.preventExtensions = function (o) { return o; };
Object.isExtensible = function () { return true; };
Object.groupBy = function (list, f) {
  const o = {}; let i = 0;
  for (const x of list) { const k = f(x, i++); (o[k] || (o[k] = [])).push(x); }
  return o;
};
const __OP = Object.prototype;
__OP.isPrototypeOf = function (o) { while (o != null) { o = Object.getPrototypeOf(o); if (o === this) return true; } return false; };
__OP.propertyIsEnumerable = function (k) { return this.hasOwnProperty(k); };
__OP.toLocaleString = function () { return this.toString(); };

const Reflect = {
  get: (o, k) => o[k], has: (o, k) => k in o, set(o, k, v) { o[k] = v; return true; },
  deleteProperty: (o, k) => delete o[k], ownKeys: o => Object.getOwnPropertyNames(o),
  apply: (f, that, args) => f.apply(that, args),
  construct(f, args, nt) { const o = new f(...args); if (nt && nt !== f) Object.setPrototypeOf(o, nt.prototype); return o; },
  getPrototypeOf: o => Object.getPrototypeOf(o), setPrototypeOf(o, p) { Object.setPrototypeOf(o, p); return true; },
  defineProperty(o, k, d) { Object.defineProperty(o, k, d); return true; },
  getOwnPropertyDescriptor: (o, k) => Object.getOwnPropertyDescriptor(o, k),
  isExtensible: () => true, preventExtensions: () => true,
};
Proxy.revocable = function (t, h) { return { proxy: new Proxy(t, h), revoke() { for (const k of ["get", "set", "has", "ownKeys", "apply"]) h[k] = () => { throw new TypeError("the proxy has been revoked"); }; } }; };
String.raw = function (s, ...vs) { const r = s.raw; let out = ""; for (let i = 0; i < r.length; i++) { out += r[i]; if (i < vs.length && i < r.length - 1) out += vs[i]; } return out; };
const __SP = String.prototype;
__SP.at = function (i) { i = Math.trunc(i) || 0; if (i < 0) i += this.length; return this[i]; };
__SP.codePointAt = function (i) { return this.charCodeAt(i); };
__SP.normalize = function () { return this; };
__SP.localeCompare = function (o) { o = String(o); return this < o ? -1 : this > o ? 1 : 0; };
String.fromCodePoint = function (...cs) { return cs.map(c => String.fromCharCode(c)).join(""); };

Promise.allSettled = function (list) {
  return Promise.all([...list].map(p => Promise.resolve(p).then(
    value => ({ status: "fulfilled", value }), reason => ({ status: "rejected", reason }))));
};
Promise.race = function (list) {
  return new Promise((ok, fail) => { for (const p of list) Promise.resolve(p).then(ok, fail); });
};
Promise.any = function (list) {
  const ps = [...list];
  return new Promise((ok, fail) => {
    let left = ps.length; const errs = [];
    if (!left) fail(new Error("All promises were rejected"));
    ps.forEach((p, i) => Promise.resolve(p).then(ok, e => { errs[i] = e; if (--left === 0) { const a = new Error("All promises were rejected"); a.errors = errs; fail(a); } }));
  });
};
Promise.withResolvers = function () { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };

function structuredClone(v) {
  if (v === null || typeof v !== "object") return v;
  if (Array.isArray(v)) return v.map(structuredClone);
  if (v instanceof Map) return new Map([...v].map(([k, x]) => [structuredClone(k), structuredClone(x)]));
  if (v instanceof Set) return new Set([...v].map(structuredClone));
  const o = {};
  for (const k of Object.keys(v)) o[k] = structuredClone(v[k]);
  return o;
}
// percent-encoding: strings here are UTF-8 bytes already
const __HEX = "0123456789ABCDEF";
function __enc(s, keep) {
  s = String(s); let out = "";
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i), ch = s[i];
    if ((c >= 48 && c <= 57) || (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || keep.includes(ch)) out += ch;
    else out += "%" + __HEX[c >> 4] + __HEX[c & 15];
  }
  return out;
}
function __dec(s, keep) {
  s = String(s); const out = [];
  for (let i = 0; i < s.length; i++) {
    if (s[i] === "%" && i + 2 < s.length) {
      const n = parseInt(s.substr(i + 1, 2), 16);
      if (n === n && !keep.includes(String.fromCharCode(n))) { out.push(n); i += 2; continue; }
    }
    out.push(s.charCodeAt(i));
  }
  return __bytes(out);
}
function encodeURIComponent(s) { return __enc(s, "-_.!~*'()"); }
function encodeURI(s) { return __enc(s, "-_.!~*'();/?:@&=+$,#"); }
function decodeURIComponent(s) { return __dec(s, ""); }
function decodeURI(s) { return __dec(s, ";/?:@&=+$,#"); }
const __B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function btoa(s) {
  s = String(s); let out = "";
  for (let i = 0; i < s.length; i += 3) {
    const a = s.charCodeAt(i), b = s.charCodeAt(i + 1), c = s.charCodeAt(i + 2);
    const n = (a << 16) | ((b || 0) << 8) | (c || 0);
    out += __B64[n >> 18 & 63] + __B64[n >> 12 & 63] + (i + 1 < s.length ? __B64[n >> 6 & 63] : "=") + (i + 2 < s.length ? __B64[n & 63] : "=");
  }
  return out;
}
function atob(s) {
  s = String(s); const out = []; let bits = 0, n = 0;
  for (let i = 0; i < s.length; i++) {
    const d = __B64.indexOf(s[i]);
    if (d < 0) continue;
    n = ((n << 6) | d) & 0xFFFFFF; bits += 6;
    if (bits >= 8) { bits -= 8; out.push((n >> bits) & 255); }
  }
  return __bytes(out);
}

for (const [o, n] of [[Map.prototype, "Map"], [Set.prototype, "Set"], [WeakMap.prototype, "WeakMap"], [WeakSet.prototype, "WeakSet"], [Promise.prototype, "Promise"], [Math, "Math"], [JSON, "JSON"]]) o["#@toStringTag"] = n;
