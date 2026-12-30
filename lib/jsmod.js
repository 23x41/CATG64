// Modules (import, export), run when a script first needs them.  lib/jsparse.aa
// reads a module's text and says what it imports and exports; this file finds
// and loads the modules, links their names, and runs them, each after those it
// imports.  The natives:
//   __modparse(url, text)            [scope, program, imports, exports]
//       an import: [module, name there (0: all, undefined: nothing), name here, type]
//       an export: [module or 0, name there or here (0: all), name given out (undefined: export *), type]
//   __modlink(holder, name, scope, name there)   name is that one, whatever it becomes
//   __modset(holder, name, value)    __modhoist(scope, program): its functions made
//   __modrun(scope, program)         a promise    __modtext(url): [text, address] or undefined
const __mods = {};
let __modmap = null;                       // <script type=importmap>

function __modbase() { return typeof location === "object" ? location.href : ""; }

function __modjoin(spec, base) {           // spec, a path or a whole address, as seen from base
  if (spec.indexOf("://") > 0 || spec.startsWith("file:")) return spec;
  for (const c of ["?", "#"]) { const i = base.indexOf(c); if (i >= 0) base = base.slice(0, i); }
  let root = "", k = base.indexOf("://");
  if (k >= 0) {
    if (spec.startsWith("//")) return base.slice(0, k + 1) + spec;
    const e = base.indexOf("/", k + 3);
    root = e < 0 ? base : base.slice(0, e);
    base = e < 0 ? "/" : base.slice(e);
  } else if (base.startsWith("file:")) { root = "file:"; base = base.slice(5); }
  let tail = "";
  for (const c of ["?", "#"]) { const i = spec.indexOf(c); if (i >= 0) { tail = spec.slice(i) + tail; spec = spec.slice(0, i); } }
  const parts = spec[0] === "/" ? [] : base.split("/").slice(0, -1);
  for (const p of spec.split("/")) {
    if (p === ".") continue;
    if (p === "..") { if (parts.length > 1 || (parts.length && parts[0] !== "")) parts.pop(); }
    else parts.push(p);
  }
  return root + parts.join("/") + tail;
}

function __modurl(spec, base) {            // the address a module's name stands for
  spec = String(spec);
  if (!__modmap) {
    __modmap = {};
    const s = typeof document === "object" && document.querySelector("script[type=importmap]");
    if (s) __modmap = JSON.parse(s.textContent).imports || {};
  }
  if (Object.prototype.hasOwnProperty.call(__modmap, spec)) return __modjoin(__modmap[spec], __modbase());
  let best = "";
  for (const k in __modmap) if (k.endsWith("/") && spec.startsWith(k) && k.length > best.length) best = k;
  if (best) return __modjoin(__modmap[best] + spec.slice(best.length), __modbase());
  if (spec[0] !== "/" && !spec.startsWith("./") && !spec.startsWith("../") && spec.indexOf("://") < 0 && !spec.startsWith("file:"))
    throw new TypeError('cannot find the module "' + spec + '": a name starts with /, ./ or ../, or is in the import map');
  return __modjoin(spec, base);
}

function __modget(url, type) {             // the module at url, and all it imports, loaded
  if (__mods[url]) return __mods[url];
  const t = __modtext(url);
  if (!t) throw new TypeError("cannot load the module " + url);
  return __modfill(__mods[url] = { url }, type === "json" ? "export default " + t[0] : t[0], t[1] || url);
}

function __modfill(m, text, url) {
  try {
    [m.env, m.prog, m.imps, m.exps] = __modparse(url, text);
    m.imps.reverse(); m.exps.reverse();    // (they come last one first)
    m.from = {}; m.deps = [];
    for (const [spec, , , type] of m.imps)
      if (!m.from[spec]) m.deps.push(m.from[spec] = __modget(__modurl(spec, url), type));
  } catch (e) { delete __mods[m.url]; throw e; }
  return m;
}

function __modfind(m, name, seen) {        // what m gives out as name: [scope, name in it], [value], or null
  if (seen.some((s) => s[0] === m && s[1] === name)) return null;
  seen.push([m, name]);
  for (const [spec, there, out] of m.exps)
    if (out === name) return !spec ? [m.env, there] : there === 0 ? [__modspace(m.from[spec])] : __modfind(m.from[spec], there, seen);
  if (name === "default") return null;
  for (const [spec, , out] of m.exps)
    if (out === undefined) { const r = __modfind(m.from[spec], name, seen); if (r) return r; }
  return null;
}

function __modnames(m, seen) {
  if (seen.includes(m)) return [];
  seen.push(m);
  const r = [];
  for (const [spec, , out] of m.exps)
    for (const n of out === undefined ? __modnames(m.from[spec], seen).filter((n) => n !== "default") : [out]) if (!r.includes(n)) r.push(n);
  return r;
}

function __modbind(holder, name, r) { if (r.length === 1) __modset(holder, name, r[0]); else __modlink(holder, name, r[0], r[1]); }

function __modspace(m) {                   // import * as ...: an object with all m gives out
  if (m.space) return m.space;
  m.space = Object.create(null);
  for (const n of __modnames(m, []).sort()) __modbind(m.space, n, __modfind(m, n, []));
  return m.space;
}

function __modjoinup(m) {                  // its names linked to the modules they come from
  if (m.linked) return;
  m.linked = true;
  for (const d of m.deps) __modjoinup(d);
  __modhoist(m.env, m.prog);
  for (const [spec, there, here] of m.imps) {
    if (there === undefined) continue;
    const r = there === 0 ? [__modspace(m.from[spec])] : __modfind(m.from[spec], there, []);
    if (!r) { delete __mods[m.url]; throw new SyntaxError('the module "' + spec + '" has no export called ' + there); }
    __modbind(m.env, here, r);
  }
}

async function __modgo(m) {                // it and what it imports, run in order, each once
  const list = [], seen = [];
  const walk = (x) => { if (seen.includes(x)) return; seen.push(x); x.deps.forEach(walk); list.push(x); };
  __modjoinup(m);
  walk(m);
  for (const x of list) await (x.run || (x.run = __modrun(x.env, x.prog)));
  return __modspace(m);
}

async function __import(spec, base, opts) {
  if (typeof base !== "string") base = __modbase();
  return __modgo(__modget(__modurl(spec, base), opts && opts.with && opts.with.type));
}
function __importmeta(url) { return { url, resolve: (s) => __modurl(s, url) }; }

function __modmain(path) { return __modgo(__modget(path)); }                 // js FILE.mjs

async function __modpage() {               // a page's <script type=module>s, in order
  for (const s of document.querySelectorAll("script")) {
    if (s.getAttribute("type") !== "module") continue;
    try {
      const src = s.getAttribute("src");
      await __modgo(src ? __modget(__modjoin(src, __modbase())) : __modfill({ url: __modbase() }, s.textContent, __modbase()));
    } catch (e) { Promise.reject(e); }     // told like any exception; the next one runs
  }
}
