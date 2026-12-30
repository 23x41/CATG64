// jsweb.js -- Date and the browser's smaller objects, for lib/js.aa
//
// Run once, after lib/jsprelude.js, the first time a script names one of
// the globals in lib/js.aa's JS_LAZYN3 (Date, localStorage, history,
// XMLHttpRequest, URL, Event ...).  Natives it uses: __now and __uptime
// (the clock), __keep and __kept (text that outlives the page, for the
// storages), and in the browser __evproto and __elproto.
// Times are in UTC: this machine has no time zone.

// ---- Date -------------------------------------------------------------------
const __DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const __MONS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const __LDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const __LMONS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
function __dfc(y, m, d) {                       // days since 1970-01-01 of y-m-d (m 1..12)
  y -= m <= 2 ? 1 : 0;
  const era = Math.floor(y / 400), yoe = y - era * 400;
  const doy = Math.floor((153 * (m + (m > 2 ? -3 : 9)) + 2) / 5) + d - 1;
  return era * 146097 + yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy - 719468;
}
function __cfd(z) {                             // [y, m (1..12), d] of a day number
  z += 719468;
  const era = Math.floor(z / 146097), doe = z - era * 146097;
  const yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
  const doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
  const mp = Math.floor((5 * doy + 2) / 153);
  const d = doy - Math.floor((153 * mp + 2) / 5) + 1, m = mp < 10 ? mp + 3 : mp - 9;
  return [yoe + era * 400 + (m <= 2 ? 1 : 0), m, d];
}
function __mkdate(y, mo, d, h, mi, s, ms) {
  for (const v of arguments) if (!isFinite(v)) return NaN;
  y = Math.trunc(y); mo = Math.trunc(mo);
  y += Math.floor(mo / 12); mo = ((mo % 12) + 12) % 12;
  const t = (__dfc(y, mo + 1, 1) + Math.trunc(d) - 1) * 864e5 + Math.trunc(h) * 36e5 + Math.trunc(mi) * 6e4 + Math.trunc(s) * 1e3 + Math.trunc(ms);
  return Math.abs(t) > 8.64e15 ? NaN : t;
}
function __fields(t) {                          // [y, mo (0..11), d, h, mi, s, ms, weekday]
  const day = Math.floor(t / 864e5), r = t - day * 864e5;
  const [y, m, d] = __cfd(day);
  return [y, m - 1, d, Math.floor(r / 36e5), Math.floor(r / 6e4) % 60, Math.floor(r / 1e3) % 60, r % 1e3, ((day % 7) + 11) % 7];
}
const __p2 = (n) => (n < 10 ? "0" : "") + n;
const __p3 = (n) => (n < 10 ? "00" : n < 100 ? "0" : "") + n;
function __dparse(s) {
  s = String(s).trim();
  let i = 0;
  const num = (n) => { const a = i; while (i < s.length && s[i] >= "0" && s[i] <= "9" && (n === undefined || i - a < n)) i++; return a === i ? NaN : +s.slice(a, i); };
  // ISO: YYYY[-MM[-DD]][THH:mm[:ss[.sss]]][Z|+hh:mm]
  {
    let sign = 1, y;
    if ((s[0] === "+" || s[0] === "-") && s.length > 7) { sign = s[0] === "-" ? -1 : 1; i = 1; y = num(6); }
    else y = num(4);
    if (i === 4 || i === 7) {
      let mo = 1, d = 1, h = 0, mi = 0, sec = 0, ms = 0, off = 0, dateOnly = true, ok = true;
      if (s[i] === "-") { i++; mo = num(2); if (s[i] === "-") { i++; d = num(2); } }
      if (s[i] === "T" || s[i] === "t" || (s[i] === " " && s[i + 3] === ":")) {
        dateOnly = false; i++;
        h = num(2); if (s[i++] !== ":") ok = false; mi = num(2);
        if (s[i] === ":") { i++; sec = num(2); if (s[i] === "." || s[i] === ",") { i++; const a = i; const f = num(); ms = Math.floor(f / Math.pow(10, i - a - 3)); } }
        if (s[i] === "Z" || s[i] === "z") i++;
        else if (s[i] === "+" || s[i] === "-") {
          const sg = s[i++] === "-" ? -1 : 1, oh = num(2); if (s[i] === ":") i++; const om = num(2);
          off = sg * (oh * 60 + om);
        }
      }
      if (ok && i === s.length && mo >= 1 && mo <= 12 && d >= 1 && d <= 31 && h <= 24 && mi < 60 && sec < 60) {
        return __mkdate(sign * y, mo - 1, d, h, mi, sec, ms) - off * 6e4;
      }
      if (dateOnly && i === s.length) return NaN;
    }
  }
  // Other forms: words (month names), numbers, hh:mm[:ss], AM/PM, GMT+hhmm
  i = 0;
  let y = NaN, mo = NaN, d = NaN, h = 0, mi = 0, sec = 0, ms = 0, off = 0, pm = -1;
  const nums = [];
  while (i < s.length) {
    const c = s[i];
    if (c >= "0" && c <= "9") {
      const n = num();
      if (s[i] === ":") {
        h = n; i++; mi = num();
        if (s[i] === ":") { i++; sec = num(); if (s[i] === ".") { i++; const a = i; const f = num(); ms = Math.floor(f / Math.pow(10, i - a - 3)); } }
      } else if (s[i] === "/" ) {
        i++; const b = num(); let c2 = NaN;
        if (s[i] === "/") { i++; c2 = num(); }
        mo = n - 1; d = b; if (c2 === c2) y = c2 < 100 ? c2 + (c2 < 50 ? 2000 : 1900) : c2;
      } else if (s[i] === "-" && s[i + 1] >= "0" && s[i + 1] <= "9" && n > 31) {
        y = n; i++; mo = num() - 1; if (s[i] === "-") { i++; d = num(); }
      } else nums.push(n);
    } else if ((c === "+" || c === "-") && i > 0 && (s[i - 1] === " " || "TMCZ".includes(s[i - 1])) && s[i + 1] >= "0" && s[i + 1] <= "9" && nums.length + (y === y ? 1 : 0) >= 2) {
      const sg = c === "-" ? -1 : 1; i++;
      const a = i; const n = num();
      let oh, om;
      if (s[i] === ":") { i++; oh = n; om = num(); } else if (i - a > 2) { oh = Math.floor(n / 100); om = n % 100; } else { oh = n; om = 0; }
      off = sg * (oh * 60 + om);
    } else if ((c >= "a" && c <= "z") || (c >= "A" && c <= "Z")) {
      const a = i; while (i < s.length && ((s[i] >= "a" && s[i] <= "z") || (s[i] >= "A" && s[i] <= "Z"))) i++;
      const w = s.slice(a, i).toLowerCase();
      const k = __MONS.findIndex((m) => w.startsWith(m.toLowerCase()));
      if (k >= 0 && w.length >= 3) mo = k;
      else if (w === "am" || w === "pm") pm = w === "pm" ? 1 : 0;
      else if (w === "gmt" || w === "utc" || w === "z" || w === "ut") {}
      else if (__DAYS.some((x) => w.startsWith(x.toLowerCase()))) {}
      else if (w === "t") {}
      else return NaN;
    } else i++;
  }
  for (const n of nums) {
    if (d !== d && n <= 31 && mo === mo) d = n;
    else if (y !== y) y = n < 100 && nums.length > 1 ? n + (n < 50 ? 2000 : 1900) : n;
    else if (d !== d && n <= 31) d = n;
    else return NaN;
  }
  if (y !== y || mo !== mo) return NaN;
  if (d !== d) d = 1;
  if (pm === 1 && h < 12) h += 12;
  if (pm === 0 && h === 12) h = 0;
  return __mkdate(y, mo, d, h, mi, sec, ms) - off * 6e4;
}
function __dateargs(a) {
  const y = +a[0];
  return __mkdate(y >= 0 && y <= 99 && y === Math.trunc(y) ? 1900 + y : y, +a[1], a.length > 2 ? +a[2] : 1, a.length > 3 ? +a[3] : 0, a.length > 4 ? +a[4] : 0, a.length > 5 ? +a[5] : 0, a.length > 6 ? +a[6] : 0);
}
function Date(...a) {
  if (!(this instanceof Date)) return new Date().toString();
  let t;
  if (a.length === 0) t = __now();
  else if (a.length === 1) {
    const v = a[0];
    if (v instanceof Date) t = v["#t"];
    else if (typeof v === "string") t = __dparse(v);
    else { t = +v; t = isFinite(t) && Math.abs(t) <= 8.64e15 ? Math.trunc(t) : NaN; }
  } else t = __dateargs(a);
  this["#t"] = t;
}
Date.now = () => __now();
Date.parse = (s) => __dparse(s);
Date.UTC = (...a) => __dateargs(a.length ? a : [NaN]);
{
  const P = Date.prototype;
  const names = ["FullYear", "Month", "Date", "Hours", "Minutes", "Seconds", "Milliseconds"];
  names.forEach((n, k) => {
    P["get" + n] = P["getUTC" + n] = function () { const t = this["#t"]; return t !== t ? NaN : __fields(t)[k]; };
    P["set" + n] = P["setUTC" + n] = function (...v) {
      let t = this["#t"];
      if (t !== t) { if (k !== 0) return NaN; t = 0; }
      const f = __fields(t);
      for (let j = 0; j < v.length && k + j < 7; j++) f[k + j] = +v[j];
      return (this["#t"] = __mkdate(f[0], f[1], f[2], f[3], f[4], f[5], f[6]));
    };
  });
  P.getDay = P.getUTCDay = function () { const t = this["#t"]; return t !== t ? NaN : __fields(t)[7]; };
  P.getYear = function () { return this.getFullYear() - 1900; };
  P.getTime = P.valueOf = function () { return this["#t"]; };
  P.setTime = function (t) { t = +t; return (this["#t"] = isFinite(t) && Math.abs(t) <= 8.64e15 ? Math.trunc(t) : NaN); };
  P.getTimezoneOffset = function () { return this["#t"] !== this["#t"] ? NaN : 0; };
  const bad = (t) => t !== t;
  P.toISOString = function () {
    const t = this["#t"];
    if (bad(t)) throw new RangeError("Invalid time value");
    const f = __fields(t), y = f[0];
    const ys = y >= 0 && y <= 9999 ? ("000" + y).slice(-4) : (y < 0 ? "-" : "+") + ("00000" + Math.abs(y)).slice(-6);
    return ys + "-" + __p2(f[1] + 1) + "-" + __p2(f[2]) + "T" + __p2(f[3]) + ":" + __p2(f[4]) + ":" + __p2(f[5]) + "." + __p3(f[6]) + "Z";
  };
  P.toJSON = function () { return bad(this["#t"]) ? null : this.toISOString(); };
  const ys = (y) => (y < 0 ? "-" + ("00000" + -y).slice(-6) : ("000" + y).slice(-4));
  P.toDateString = function () {
    if (bad(this["#t"])) return "Invalid Date";
    const f = __fields(this["#t"]);
    return __DAYS[f[7]] + " " + __MONS[f[1]] + " " + __p2(f[2]) + " " + ys(f[0]);
  };
  P.toTimeString = function () {
    if (bad(this["#t"])) return "Invalid Date";
    const f = __fields(this["#t"]);
    return __p2(f[3]) + ":" + __p2(f[4]) + ":" + __p2(f[5]) + " GMT+0000 (Coordinated Universal Time)";
  };
  P["#@toStringTag"] = "Date";
  P.toString = function () { return bad(this["#t"]) ? "Invalid Date" : this.toDateString() + " " + this.toTimeString(); };
  P.toUTCString = P.toGMTString = function () {
    if (bad(this["#t"])) return "Invalid Date";
    const f = __fields(this["#t"]);
    return __DAYS[f[7]] + ", " + __p2(f[2]) + " " + __MONS[f[1]] + " " + ys(f[0]) + " " + __p2(f[3]) + ":" + __p2(f[4]) + ":" + __p2(f[5]) + " GMT";
  };
  P.toLocaleDateString = function (loc, o) {
    if (bad(this["#t"])) return "Invalid Date";
    const f = __fields(this["#t"]);
    o = o || {};
    if (!o.month && !o.year && !o.day && !o.weekday) return (f[1] + 1) + "/" + f[2] + "/" + f[0];
    const year = o.year === "2-digit" ? __p2(f[0] % 100) : o.year ? String(f[0]) : "";
    const day = o.day === "2-digit" ? __p2(f[2]) : o.day ? String(f[2]) : "";
    const wd = o.weekday === "long" ? __LDAYS[f[7]] : o.weekday ? __DAYS[f[7]] : "";
    let out;
    if (o.month === "long" || o.month === "short" || o.month === "narrow") {
      const m = o.month === "long" ? __LMONS[f[1]] : o.month === "short" ? __MONS[f[1]] : __LMONS[f[1]][0];
      out = m + (day ? " " + day : "") + (year ? (day ? ", " : " ") + year : "");
    } else {
      const m = o.month === "2-digit" ? __p2(f[1] + 1) : o.month ? String(f[1] + 1) : "";
      out = [m, day, year].filter((x) => x).join("/");
    }
    return wd ? (out ? wd + ", " + out : wd) : out;
  };
  P.toLocaleTimeString = function (loc, o) {
    if (bad(this["#t"])) return "Invalid Date";
    const f = __fields(this["#t"]);
    o = o || {};
    const h12 = o.hour12 !== false && o.hourCycle !== "h23";
    const h = h12 ? (f[3] % 12 || 12) : f[3];
    const hs = o.hour === "2-digit" || !h12 ? __p2(h) : String(h);
    const parts = o.hour || o.minute ? [hs, __p2(f[4])].concat(o.second ? [__p2(f[5])] : []) : [hs, __p2(f[4]), __p2(f[5])];
    return parts.join(":") + (h12 ? (f[3] < 12 ? " AM" : " PM") : "");
  };
  P.toLocaleString = function (loc, o) {
    if (bad(this["#t"])) return "Invalid Date";
    return this.toLocaleDateString(loc, o) + ", " + this.toLocaleTimeString(loc, o);
  };
  P["#s"] = function () { return bad(this["#t"]) ? "Invalid Date" : this.toISOString(); };
  P[Symbol.toPrimitive] = function (hint) { return hint === "number" ? this["#t"] : this.toString(); };
}

// ---- Intl (the en-US parts) -------------------------------------------------
const Intl = {
  DateTimeFormat: class { constructor(loc, o) { this.o = o; } format(d) { d = d === undefined ? new Date() : new Date(d); const o = this.o || {}; return o.hour || o.minute ? (o.year || o.month || o.day ? d.toLocaleString("en-US", o) : d.toLocaleTimeString("en-US", o)) : d.toLocaleDateString("en-US", o); } resolvedOptions() { return { locale: "en-US", timeZone: "UTC" }; } },
  NumberFormat: class {
    constructor(loc, o) { this.o = o || {}; }
    format(n) {
      const o = this.o;
      n = +n;
      if (o.style === "percent") n *= 100;
      const min = o.minimumFractionDigits !== undefined ? o.minimumFractionDigits : o.style === "currency" ? 2 : 0;
      const max = Math.max(min, o.maximumFractionDigits !== undefined ? o.maximumFractionDigits : o.style === "currency" ? 2 : o.style === "percent" ? 0 : 3);
      let s = Math.abs(n).toFixed(max);
      if (s.includes(".")) { while (s.endsWith("0") && s.length - s.indexOf(".") - 1 > min) s = s.slice(0, -1); if (s.endsWith(".")) s = s.slice(0, -1); }
      let [ip, fp] = s.split(".");
      if (o.useGrouping !== false) { let g = ""; while (ip.length > 3) { g = "," + ip.slice(-3) + g; ip = ip.slice(0, -3); } ip += g; }
      s = ip + (fp ? "." + fp : "");
      if (o.style === "currency") s = ({ USD: "$", EUR: "€", GBP: "£", JPY: "¥" }[o.currency] || o.currency + " ") + s;
      if (o.style === "percent") s += "%";
      return (n < 0 ? "-" : "") + s;
    }
  },
};

// ---- storage ----------------------------------------------------------------
let __stores;
try { __stores = JSON.parse(__kept() || "{}"); } catch (e) { __stores = {}; }
const __origin = () => { try { return location.host || ""; } catch (e) { return ""; } };
class Storage {
  get length() { return Object.keys(this).length; }
  key(i) { const k = Object.keys(this)[i]; return k === undefined ? null : k; }
  getItem(k) { k = String(k); return Object.prototype.hasOwnProperty.call(this, k) ? this[k] : null; }
  setItem(k, v) {
    const old = this.getItem(k);
    this[String(k)] = String(v);
    if (!__keep(JSON.stringify(__stores))) { if (old === null) delete this[String(k)]; else this[String(k)] = old; throw new Error("QuotaExceededError: the storage is full"); }
  }
  removeItem(k) { delete this[String(k)]; __keep(JSON.stringify(__stores)); }
  clear() { for (const k of Object.keys(this)) delete this[k]; __keep(JSON.stringify(__stores)); }
}
function __storage(key) { return (__stores[key] = Object.setPrototypeOf(__stores[key] || {}, Storage.prototype)); }
const localStorage = __storage("l:" + __origin()), sessionStorage = __storage("s:" + __origin());

// ---- history ----------------------------------------------------------------
const history = {
  "#b": [], "#f": [], state: null, scrollRestoration: "auto",
  get length() { return this["#b"].length + this["#f"].length + 1; },
  pushState(st, title, url) { this["#b"].push(this.state); this["#f"] = []; this.state = st === undefined ? null : st; },
  replaceState(st) { this.state = st === undefined ? null : st; },
  go(n) {
    n = n | 0;
    if (n === 0) { if (typeof location === "object") location.reload(); return; }
    const from = n < 0 ? this["#b"] : this["#f"], to = n < 0 ? this["#f"] : this["#b"];
    let moved = false;
    for (let k = Math.abs(n); k > 0 && from.length; k--) { to.push(this.state); this.state = from.pop(); moved = true; }
    if (moved && typeof window === "object" && window.dispatchEvent) { const e = new Event("popstate"); e.state = this.state; window.dispatchEvent(e); }
  },
  back() { this.go(-1); },
  forward() { this.go(1); },
};

// ---- events -----------------------------------------------------------------
function Event(type, init) {
  init = init || {};
  this.type = String(type);
  this.bubbles = !!init.bubbles; this.cancelable = !!init.cancelable; this.composed = !!init.composed;
  this.defaultPrevented = false; this.timeStamp = __uptime(); this.isTrusted = false;
  this.target = null; this.currentTarget = null;
}
if (typeof __evproto === "function") {
  Event.prototype = __evproto();
  Event.prototype.constructor = Event;
} else {
  Event.prototype.preventDefault = function () { this.defaultPrevented = true; };
  Event.prototype.stopPropagation = Event.prototype.stopImmediatePropagation = function () {};
}
function CustomEvent(type, init) { Event.call(this, type, init); this.detail = init && init.detail !== undefined ? init.detail : null; }
CustomEvent.prototype = Object.create(Event.prototype);
CustomEvent.prototype.constructor = CustomEvent;
// An exception nothing caught (lib/jsdom.aa has shown it): window's "error"
// listeners and window.onerror; a promise's: "unhandledrejection".
function __onerror(rej, e, src, line, col) {
  const ev = new Event(rej ? "unhandledrejection" : "error", { cancelable: true });
  if (rej) { ev.reason = e; window.dispatchEvent(ev); return; }
  ev.message = "Uncaught " + e; ev.filename = src; ev.lineno = line; ev.colno = col; ev.error = e;
  const h = window.onerror;
  window.onerror = null;
  try {
    window.dispatchEvent(ev);
    if (h) h.call(window, ev.message, src, line, col, e);
  } finally { window.onerror = h; }
}
class EventTarget {
  constructor() { this["#l"] = []; }
  addEventListener(t, f) { if (typeof f === "function") this["#l"].push([String(t), f]); }
  removeEventListener(t, f) { this["#l"] = this["#l"].filter((r) => r[0] !== t || r[1] !== f); }
  dispatchEvent(e) {
    e.target = e.currentTarget = this;
    for (const [t, f] of this["#l"].slice()) if (t === e.type) f.call(this, e);
    const h = this["on" + e.type];
    if (typeof h === "function") h.call(this, e);
    return !e.defaultPrevented;
  }
}

// ---- XMLHttpRequest (on fetch: the answer is all there when send returns) ----
class XMLHttpRequest extends EventTarget {
  constructor() { super(); this.readyState = 0; this.status = 0; this.statusText = ""; this.responseText = ""; this.response = ""; this.responseType = ""; this.responseURL = ""; this["#h"] = {}; this.timeout = 0; this.withCredentials = false; this.upload = new EventTarget(); }
  open(method, url, async) { this["#m"] = String(method).toUpperCase(); this["#u"] = String(url); this["#async"] = async !== false; this.readyState = 1; this["#fire"]("readystatechange"); }
  setRequestHeader(k, v) { this["#h"][k] = v; }
  getResponseHeader(k) { k = String(k).toLowerCase(); return k === "content-type" ? this["#ct"] || null : null; }
  getAllResponseHeaders() { return this["#ct"] ? "content-type: " + this["#ct"] + "\r\n" : ""; }
  overrideMimeType() {}
  abort() { this["#aborted"] = true; this.readyState = 0; }
  "#fire"(t) { const e = new Event(t); this.dispatchEvent(e); }
  send(body) {
    const opts = body === undefined || body === null || this["#m"] === "GET" ? undefined : { body: String(body) };
    const done = (status, text, url) => {
      if (this["#aborted"]) return;
      this.status = status; this.statusText = status === 200 ? "OK" : status === 404 ? "Not Found" : "";
      this.responseURL = url || this["#u"];
      this.responseText = text;
      const t = text.trimStart();
      this["#ct"] = t[0] === "{" || t[0] === "[" ? "application/json" : t[0] === "<" ? "text/html" : "text/plain";
      if (this.responseType === "json") { try { this.response = JSON.parse(text); } catch (e) { this.response = null; } }
      else this.response = text;
      this.readyState = 4;
      this["#fire"]("readystatechange");
      this["#fire"](status ? "load" : "error");
      this["#fire"]("loadend");
    };
    fetch(this["#u"], opts).then((r) => r.text().then((t) => done(r.status, t, r.url)), () => done(0, ""));
  }
}
XMLHttpRequest.UNSENT = 0; XMLHttpRequest.OPENED = 1; XMLHttpRequest.HEADERS_RECEIVED = 2; XMLHttpRequest.LOADING = 3; XMLHttpRequest.DONE = 4;

// ---- URL --------------------------------------------------------------------
const __qenc = (s) => encodeURIComponent(s).split("%20").join("+");
const __qdec = (s) => { try { return decodeURIComponent(s.split("+").join(" ")); } catch (e) { return s; } };
class URLSearchParams {
  constructor(init) {
    this["#p"] = [];
    if (init instanceof URLSearchParams) this["#p"] = init["#p"].map((p) => p.slice());
    else if (Array.isArray(init)) for (const [k, v] of init) this.append(k, v);
    else if (init && typeof init === "object") for (const k of Object.keys(init)) this.append(k, init[k]);
    else if (init !== undefined) {
      let s = String(init);
      if (s[0] === "?") s = s.slice(1);
      for (const part of s.split("&")) {
        if (!part) continue;
        const i = part.indexOf("=");
        this["#p"].push(i < 0 ? [__qdec(part), ""] : [__qdec(part.slice(0, i)), __qdec(part.slice(i + 1))]);
      }
    }
  }
  get size() { return this["#p"].length; }
  append(k, v) { this["#p"].push([String(k), String(v)]); this["#up"](); }
  delete(k) { this["#p"] = this["#p"].filter((p) => p[0] !== k); this["#up"](); }
  get(k) { const p = this["#p"].find((p) => p[0] === k); return p ? p[1] : null; }
  getAll(k) { return this["#p"].filter((p) => p[0] === k).map((p) => p[1]); }
  has(k) { return this["#p"].some((p) => p[0] === k); }
  set(k, v) {
    k = String(k); v = String(v);
    const i = this["#p"].findIndex((p) => p[0] === k);
    if (i < 0) this["#p"].push([k, v]);
    else { this["#p"][i][1] = v; this["#p"] = this["#p"].filter((p, j) => j <= i || p[0] !== k); }
    this["#up"]();
  }
  sort() { this["#p"].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)); this["#up"](); }
  forEach(f, that) { for (const [k, v] of this["#p"]) f.call(that, v, k, this); }
  entries() { return new __ListIter(this["#p"].map((p) => p.slice())); }
  keys() { return new __ListIter(this["#p"].map((p) => p[0])); }
  values() { return new __ListIter(this["#p"].map((p) => p[1])); }
  [Symbol.iterator]() { return this.entries(); }
  toString() { return this["#p"].map((p) => __qenc(p[0]) + "=" + __qenc(p[1])).join("&"); }
  "#up"() { const u = this["#url"]; if (u) { const s = this.toString(); u["#q"] = s ? "?" + s : ""; } }
}
function __urlrest(s) {                         // path?query#hash
  const h = s.indexOf("#"), hash = h < 0 ? "" : s.slice(h);
  if (h >= 0) s = s.slice(0, h);
  const q = s.indexOf("?");
  return q < 0 ? [s, undefined, hash] : [s.slice(0, q), s.slice(q), hash];
}
function __urlsplit(s) {                        // scheme://user@host:port/path?query#hash
  const c = s.indexOf(":");
  if (c < 1) return null;
  for (let i = 0; i < c; i++) {
    const ch = s[i];
    if (!((ch >= "a" && ch <= "z") || (ch >= "A" && ch <= "Z") || (i > 0 && ((ch >= "0" && ch <= "9") || ch === "+" || ch === "." || ch === "-")))) return null;
  }
  let rest = s.slice(c + 1), auth;
  if (rest.startsWith("//")) {
    let e = 2;
    while (e < rest.length && !"/?#".includes(rest[e])) e++;
    auth = rest.slice(2, e); rest = rest.slice(e);
  }
  const [path, query, hash] = __urlrest(rest);
  return { scheme: s.slice(0, c).toLowerCase(), auth, path, query: query || "", hash };
}
function __dots(path) {
  const out = [];
  const segs = path.split("/");
  segs.forEach((seg, i) => {
    if (seg === "..") { if (out.length > 1) out.pop(); if (i === segs.length - 1) out.push(""); }
    else if (seg === ".") { if (i === segs.length - 1) out.push(""); }
    else out.push(seg);
  });
  return out.join("/");
}
class URL {
  constructor(url, base) {
    url = String(url).trim();
    let p = __urlsplit(url);
    if (!p) {
      if (base === undefined) throw new TypeError("Invalid URL: " + url);
      const b = base instanceof URL ? base : new URL(base);
      let [path, query, hash] = __urlrest(url);
      if (url.startsWith("//")) { p = __urlsplit(b.protocol + url); }
      else {
        if (path === "") { path = b.pathname; if (query === undefined) query = b.search; }
        else if (path[0] !== "/") path = b.pathname.slice(0, b.pathname.lastIndexOf("/") + 1) + path;
        p = { scheme: b.protocol.slice(0, -1), auth: b.host === "" && !b.href.startsWith(b.protocol + "//") ? undefined : (b.username ? b.username + (b.password ? ":" + b.password : "") + "@" : "") + b.host, path, query: query || "", hash };
      }
    }
    let auth = p.auth;
    this.username = ""; this.password = "";
    if (auth !== undefined && auth.includes("@")) {
      const at = auth.lastIndexOf("@"), cred = auth.slice(0, at);
      auth = auth.slice(at + 1);
      const c = cred.indexOf(":");
      this.username = c < 0 ? cred : cred.slice(0, c); this.password = c < 0 ? "" : cred.slice(c + 1);
    }
    const special = { http: "80", https: "443", ftp: "21", ws: "80", wss: "443" };
    this.protocol = p.scheme + ":";
    this["#slash"] = auth !== undefined;
    let host = auth === undefined ? "" : auth.toLowerCase(), port = "";
    const ci = host.lastIndexOf(":");
    if (ci >= 0 && !host.endsWith("]")) { port = host.slice(ci + 1); host = host.slice(0, ci); }
    if (port === special[p.scheme]) port = "";
    this.hostname = host; this.port = port;
    let path = p.path;
    if (special[p.scheme] !== undefined || p.scheme === "file") { path = __dots(path.split("\\").join("/")) || "/"; if (path[0] !== "/") path = "/" + path; }
    this.pathname = path;
    this["#q"] = p.query === "?" ? "" : p.query;
    this.hash = p.hash === "#" ? "" : p.hash;
    this["#sp"] = null;
  }
  get host() { return this.hostname + (this.port ? ":" + this.port : ""); }
  set host(v) { const i = v.lastIndexOf(":"); if (i < 0) { this.hostname = v; this.port = ""; } else { this.hostname = v.slice(0, i); this.port = v.slice(i + 1); } }
  get origin() { return ["http:", "https:", "ws:", "wss:", "ftp:"].includes(this.protocol) ? this.protocol + "//" + this.host : "null"; }
  get search() { return this["#q"]; }
  set search(v) { v = String(v); this["#q"] = v === "" || v === "?" ? "" : v[0] === "?" ? v : "?" + v; if (this["#sp"]) this["#sp"]["#p"] = new URLSearchParams(this["#q"])["#p"]; }
  get searchParams() {
    if (!this["#sp"]) { this["#sp"] = new URLSearchParams(this["#q"]); this["#sp"]["#url"] = this; }
    return this["#sp"];
  }
  get href() {
    const cred = this.username ? this.username + (this.password ? ":" + this.password : "") + "@" : "";
    return this.protocol + (this["#slash"] ? "//" + cred + this.host : "") + this.pathname + this["#q"] + this.hash;
  }
  set href(v) { Object.assign(this, new URL(v)); }
  toString() { return this.href; }
  toJSON() { return this.href; }
  "#s"() { return "URL " + this.href; }
  static canParse(u, b) { try { new URL(u, b); return true; } catch (e) { return false; } }
}

// ---- the window's smaller parts -------------------------------------------
const performance = { now: () => __uptime() - __t0, timeOrigin: __now(), mark() {}, measure() {}, getEntriesByType: () => [], getEntriesByName: () => [] };
const __t0 = __uptime();
var name = "";
const innerWidth = 1024, innerHeight = 768, outerWidth = 1024, outerHeight = 768, devicePixelRatio = 1;
const screen = { width: 1024, height: 768, availWidth: 1024, availHeight: 768, colorDepth: 24, pixelDepth: 24 };
function matchMedia(q) {
  q = String(q);
  let matches = false;
  const t = q.toLowerCase().split(" ").join("");
  const at = Math.max(t.indexOf("(min-width:"), t.indexOf("(max-width:"));
  if (at >= 0) { const px = parseInt(t.slice(at + 11)); matches = t[at + 2] === "i" ? innerWidth >= px : innerWidth <= px; }
  else if (t.includes("prefers-color-scheme:dark")) matches = true;
  else if (t.includes("screen") || t.includes("all")) matches = true;
  return { matches, media: q, onchange: null, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} };
}
function getComputedStyle(el) {
  const st = el && el.style;
  return {
    getPropertyValue: (p) => (st ? st.getPropertyValue(p) : "") || (p === "display" ? (el.hidden ? "none" : "block") : ""),
    get display() { return this.getPropertyValue("display"); },
    get visibility() { return (st && st.visibility) || "visible"; },
    get color() { return (st && st.color) || "rgb(0, 0, 0)"; },
  };
}
function scrollTo() {}
function scrollBy() {}
const scrollX = 0, scrollY = 0, pageXOffset = 0, pageYOffset = 0;
function requestIdleCallback(f) { return setTimeout(() => f({ didTimeout: false, timeRemaining: () => 50 }), 1); }
function cancelIdleCallback(id) { clearTimeout(id); }
class TextEncoder {
  get encoding() { return "utf-8"; }
  encode(s) { s = String(s === undefined ? "" : s); const out = []; for (let i = 0; i < s.length; i++) out.push(s.charCodeAt(i) & 255); return out; }
}
class TextDecoder {
  get encoding() { return "utf-8"; }
  decode(b) { return b === undefined ? "" : __bytes(Array.from(b)); }
}
class AbortController {
  constructor() { this.signal = new EventTarget(); this.signal.aborted = false; this.signal.reason = undefined; }
  abort(r) { if (this.signal.aborted) return; this.signal.aborted = true; this.signal.reason = r; this.signal.dispatchEvent(new Event("abort")); }
}
class MutationObserver { constructor(f) { this.f = f; } observe() {} disconnect() {} takeRecords() { return []; } }
class ResizeObserver { constructor(f) { this.f = f; } observe() {} unobserve() {} disconnect() {} }
class IntersectionObserver {                    // everything is taken to be in view (lazy images load)
  constructor(f, o) { this.f = f; this.root = null; this.rootMargin = (o && o.rootMargin) || "0px"; this.thresholds = [0]; }
  observe(el) { setTimeout(() => this.f([{ target: el, isIntersecting: true, intersectionRatio: 1, time: performance.now() }], this), 0); }
  unobserve() {} disconnect() {} takeRecords() { return []; }
}
const crypto = {
  getRandomValues(a) { for (let i = 0; i < a.length; i++) a[i] = Math.floor(Math.random() * 256); return a; },
  randomUUID() {
    const h = "0123456789abcdef";
    let s = "";
    for (let i = 0; i < 36; i++) s += i === 8 || i === 13 || i === 18 || i === 23 ? "-" : i === 14 ? "4" : i === 19 ? h[8 + Math.floor(Math.random() * 4)] : h[Math.floor(Math.random() * 16)];
    return s;
  },
};
function HTMLElement() { throw new TypeError("Illegal constructor"); }
if (typeof __elproto === "function") { HTMLElement.prototype = __elproto(); }
const Element = HTMLElement, Node = HTMLElement;
Object.assign(Node, { ELEMENT_NODE: 1, ATTRIBUTE_NODE: 2, TEXT_NODE: 3, COMMENT_NODE: 8, DOCUMENT_NODE: 9, DOCUMENT_FRAGMENT_NODE: 11 });

// ---- more of the DOM, for libraries (jQuery, Backbone ...) -------------------
// What lib/jsdom.aa has no native for, made from what it has.  __attrs(el)
// gives an element's attributes as [name, value, name, value ...].
let DocumentFragment;
if (typeof __elproto === "function") {
  const P = __elproto(), D = Object.getPrototypeOf(document);
  const def = (o, k, get, set) => Object.defineProperty(o, k, { get, set, configurable: true });
  const val = (o, k, v) => Object.defineProperty(o, k, { value: v, writable: true, configurable: true });
  const VOID = { area: 1, base: 1, br: 1, col: 1, embed: 1, hr: 1, img: 1, input: 1, link: 1, meta: 1, source: 1, track: 1, wbr: 1 };
  const __attrq = (v) => v.split("&").join("&amp;").split('"').join("&quot;");
  const isFrag = (n) => n instanceof DocumentFragment;

  // A fragment keeps its children in an element of its own that is never placed.
  DocumentFragment = function DocumentFragment() { val(this, "__host", document.createElement("div")); };
  DocumentFragment.prototype = Object.create(P);
  const FP = DocumentFragment.prototype;
  val(FP, "constructor", DocumentFragment);
  def(FP, "nodeType", () => 11);
  def(FP, "nodeName", () => "#document-fragment");
  def(FP, "parentNode", () => null);
  for (const k of ["firstChild", "lastChild", "childNodes", "children", "firstElementChild", "lastElementChild", "textContent", "innerHTML"])
    def(FP, k, function () { return this.__host[k]; }, function (v) { this.__host[k] = v; });
  for (const k of ["insertBefore", "removeChild", "querySelector", "querySelectorAll", "getElementsByTagName", "getElementsByClassName", "contains", "hasChildNodes", "append"])
    val(FP, k, function (...a) { return this.__host[k](...a); });
  val(FP, "appendChild", function (c) { return this.__host.appendChild(c); });
  val(FP, "getElementById", function (id) { return this.__host.querySelector("#" + id); });
  val(FP, "cloneNode", function (deep) { const f = new DocumentFragment(); if (deep) f.__host.innerHTML = this.__host.innerHTML; return f; });

  // appendChild / insertBefore / replaceChild take a fragment's children
  const ap = P.appendChild, ib = P.insertBefore;
  val(P, "appendChild", function (c) {
    if (isFrag(c)) { let k; while ((k = c.__host.firstChild)) ap.call(this, k); return c; }
    return ap.call(this, c);
  });
  val(P, "insertBefore", function (c, ref) {
    if (ref === undefined || ref === null) return this.appendChild(c);
    if (isFrag(c)) { let k; while ((k = c.__host.firstChild)) ib.call(this, k, ref); return c; }
    return ib.call(this, c, ref);
  });
  val(P, "replaceChild", function (n, old) { this.insertBefore(n, old); this.removeChild(old); return old; });
  val(P, "hasChildNodes", function () { return !!this.firstChild; });
  val(P, "normalize", function () {});
  val(P, "webkitMatchesSelector", function (s) { return this.matches(s); });
  val(P, "getAttributeNode", function (n) {
    return this.nodeType === 1 && this.hasAttribute(n) ? { name: n, nodeName: n, value: this.getAttribute(n), specified: true } : null;
  });
  def(P, "attributes", function () {
    const a = this.nodeType === 1 ? __attrs(this) : [], r = [];
    for (let i = 0; i < a.length; i += 2) r.push({ name: a[i], nodeName: a[i], localName: a[i], value: a[i + 1], nodeValue: a[i + 1], specified: true });
    return r;
  });
  def(P, "outerHTML", function () {
    if (this.nodeType !== 1) return this.textContent;
    const t = this.tagName.toLowerCase(), a = __attrs(this);
    let s = "<" + t;
    for (let i = 0; i < a.length; i += 2) s += " " + a[i] + '="' + __attrq(a[i + 1]) + '"';
    return VOID[t] ? s + ">" : s + ">" + this.innerHTML + "</" + t + ">";
  });
  val(P, "cloneNode", function (deep) {
    if (this.nodeType === 3) return document.createTextNode(this.data !== undefined ? this.data : this.textContent);
    if (this.nodeType === 9) return this;
    const e = document.createElement(this.tagName), a = __attrs(this);
    for (let i = 0; i < a.length; i += 2) e.setAttribute(a[i], a[i + 1]);
    if (deep) e.innerHTML = this.innerHTML;
    return e;
  });
  val(P, "compareDocumentPosition", function (o) {
    if (o === this) return 0;
    const up = (n) => { const r = []; for (; n; n = n.parentNode) r.unshift(n); return r; };
    const a = up(this), b = up(o);
    if (a[0] !== b[0]) return 1 | 32 | (a[0] !== document ? 2 : 4);   // not in one tree
    let i = 0;
    while (i < a.length && i < b.length && a[i] === b[i]) i++;
    if (i === a.length) return 16 | 4;                                // o is inside this
    if (i === b.length) return 8 | 2;                                 // this is inside o
    for (let n = a[i]; n; n = n.nextSibling) if (n === b[i]) return 4; // o follows
    return 2;
  });
  def(P, "ownerDocument", function () { return document; });
  def(P, "namespaceURI", function () { return this.nodeType === 1 ? "http://www.w3.org/1999/xhtml" : null; });
  // no layout to ask: sizes are 0, but a shown element has one box
  const shown = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentNode) if (n.style && n.style.display === "none") return false; return true; };
  const rect = () => ({ x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0 });
  val(P, "getBoundingClientRect", rect);
  val(P, "getClientRects", function () { return shown(this) ? [rect()] : []; });
  for (const k of ["offsetWidth", "offsetHeight", "offsetTop", "offsetLeft", "clientWidth", "clientHeight", "clientTop", "clientLeft", "scrollWidth", "scrollHeight"]) def(P, k, () => 0);
  for (const k of ["scrollTop", "scrollLeft"]) def(P, k, () => 0, () => {});
  def(P, "offsetParent", function () { return this.parentNode && this.parentNode.nodeType === 1 ? document.body : null; });
  // form fields
  def(P, "defaultValue", function () { return this.tagName === "TEXTAREA" ? this.textContent : this.getAttribute("value") || ""; },
    function (v) { if (this.tagName === "TEXTAREA") this.textContent = v; else this.setAttribute("value", v); });
  def(P, "defaultChecked", function () { return this.hasAttribute("checked"); },
    function (v) { if (v) this.setAttribute("checked", ""); else this.removeAttribute("checked"); });
  const opt = function () { return this.tagName === "SELECT" ? this.querySelectorAll("option") : undefined; };
  def(P, "options", opt);
  def(P, "selectedIndex", function () {
    if (this.tagName !== "SELECT") return undefined;
    const o = opt.call(this), i = o.findIndex((x) => x.hasAttribute("selected"));
    return i >= 0 ? i : o.length && !this.multiple ? 0 : -1;
  }, function (i) { const o = opt.call(this)[i]; if (o) this.value = o.hasAttribute("value") ? o.getAttribute("value") : o.textContent; });
  def(P, "selectedOptions", function () { const i = this.selectedIndex; return !(i >= 0) ? [] : this.multiple ? opt.call(this).filter((x) => x.selected) : [opt.call(this)[i]]; });
  def(P, "selected", function () {
    const s = this.closest("select");
    return !s ? this.hasAttribute("selected") : s.multiple ? this.hasAttribute("selected") : s.options[s.selectedIndex] === this;
  }, function (v) {
    const s = this.closest("select");
    if (v && s && !s.multiple) s.selectedIndex = s.options.indexOf(this);
    else if (v) this.setAttribute("selected", ""); else this.removeAttribute("selected");
  });
  def(P, "index", function () { const s = this.tagName === "OPTION" && this.closest("select"); return s ? s.options.indexOf(this) : undefined; });
  def(P, "multiple", function () { return this.hasAttribute("multiple"); }, function (v) { if (v) this.setAttribute("multiple", ""); else this.removeAttribute("multiple"); });
  def(P, "elements", function () {
    if (this.tagName !== "FORM") return undefined;
    const r = this.querySelectorAll("input, select, textarea, button");
    for (const e of r) { const n = e.getAttribute("name") || e.id; if (n && !(n in r)) r[n] = e; }
    return r;
  });
  def(P, "form", function () { return this.closest ? this.closest("form") : null; });
  val(P, "select", function () {});
  val(P, "setSelectionRange", function () {});
  // the document's own
  let wrote = null, before = null;                              // the script that writes, and the node it writes before
  val(D, "write", (...a) => {
    const s = document.currentScript;
    if (!s || !s.parentNode) return;                            // only while the page is read: after that it would wipe it
    if (wrote !== s) { wrote = s; before = s.nextSibling; }
    const d = document.createElement("div");
    d.innerHTML = a.join("");
    while (d.firstChild) s.parentNode.insertBefore(d.firstChild, before);
  });
  val(D, "writeln", (...a) => document.write(...a, "\n"));
  def(D, "ownerDocument", () => null);
  def(D, "namespaceURI", () => null);
  for (const [k, q] of [["forms", "form"], ["images", "img"], ["links", "a[href]"], ["scripts", "script"]]) def(D, k, () => document.querySelectorAll(q));
  def(D, "activeElement", () => document.body);
  def(D, "location", () => location, (v) => { location.href = v; });
  def(D, "defaultView", () => window);
  val(D, "createDocumentFragment", () => new DocumentFragment());
  val(D, "createComment", () => document.createTextNode(""));   // no comment nodes: an empty text stands in
  val(D, "implementation", {
    hasFeature: () => true,
    createHTMLDocument(title) {                                 // a detached stand-in, enough to parse HTML into
      const h = document.createElement("html"), head = document.createElement("head"), body = document.createElement("body");
      h.appendChild(head); h.appendChild(body);
      return { nodeType: 9, documentElement: h, head, body, title: title || "", implementation: this,
        createElement: (n) => document.createElement(n), createTextNode: (t) => document.createTextNode(t),
        createDocumentFragment: () => new DocumentFragment(), createComment: () => document.createTextNode("") };
    },
  });
}
