// art.js: the pictures of the playground's Art tab: lens, garden and creatures (examples/apps),
// drawn by the page itself.  The first half is rules, without a page: what each picture is made of.
// tests/arttest.py compares it with the Python models that test the OS's programs, so a gene
// grows the same plant and the same animal here and there.  The second half paints.
(function (root) {
"use strict";
const ORDER = "TCAG", CODE = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG";
const at4 = { T: 0, C: 1, A: 2, G: 3 }, COMP = { A: "T", C: "G", G: "C", T: "A" };
const codon = (s, i) => 16 * at4[s[i]] + 4 * at4[s[i + 1]] + at4[s[i + 2]];
const amino = c => CODE[codon(c, 0)];
const clean = s => s.replace(/[^ACGT]/g, "");
function revcomp(s) { const o = new Array(s.length); for (let i = 0, n = s.length; i < n; i++) o[n - 1 - i] = COMP[s[i]]; return o.join(""); }

// every reading frame from ATG to a stop (or the end) of 20 amino acids or more, longest first
function genes(seq) {
  const r = [], rc = revcomp(seq);
  for (const [sign, s] of [[1, seq], [-1, rc]]) for (let f = 0; f < 3; f++) {
    let start = -1;
    for (let i = f; i < s.length - 2; i += 3) {
      const c = codon(s, i);
      if (c === 35 && start < 0) start = i;                                  // ATG
      if (CODE[c] === "*") { if (start >= 0) r.push({ aa: (i - start) / 3, sign, start }); start = -1; }
    }
    if (start >= 0) r.push({ aa: Math.floor((s.length - start) / 3), sign, start });
  }
  const top = r.filter(g => g.aa >= 20).sort((a, b) => b.aa - a.aa);
  for (const g of top.slice(0, 5)) g.seq = (g.sign > 0 ? seq : rc).slice(g.start, g.start + 3 * g.aa + 3);
  return top;
}

// the OS's random numbers: FA_SEED (FNV-1a over the bases) and FA_RAND (xorshift64*)
const M64 = (1n << 64n) - 1n;
function seed(seq) {                         // in four pieces of 16 bits: BigInt is slow on a genome
  let a = 0x2325, b = 0x8422, c = 0x9CE4, d = 0xCBF2;
  for (let i = 0; i < seq.length; i++) {
    a ^= at4[seq[i]];                        // times 0x100000001B3
    let x = a * 0x1B3, y = b * 0x1B3 + (x >>> 16), z = c * 0x1B3 + a * 0x100 + Math.floor(y / 65536), w = d * 0x1B3 + b * 0x100 + Math.floor(z / 65536);
    a = x & 65535; b = y & 65535; c = z & 65535; d = w & 65535;
  }
  return (BigInt(d) << 48n | BigInt(c) << 32n | BigInt(b) << 16n | BigInt(a)) || 1n;
}
function dice(state) {
  return n => { state ^= state >> 12n; state ^= state << 25n & M64; state ^= state >> 27n;
                return Number(((state * 0x2545F4914F6CDD1Dn & M64) >> 32n) * BigInt(n) >> 32n); };
}

// ---- lens ------------------------------------------------------------
// 1: the chaos game.  How often each run of k bases comes, by the square it leads to
function fractal(seq, k) {
  const n = 1 << k, grid = new Uint32Array(n * n); let x = 0, y = 0, most = 0;
  for (let i = 0; i < seq.length; i++) {
    const b = seq[i]; x = (x | (b === "G" || b === "T" ? n : 0)) >> 1; y = (y | (b === "C" || b === "G" ? n : 0)) >> 1;
    if (i >= k - 1) { const c = ++grid[y * n + x]; if (c > most) most = c; }
  }
  return { n, grid, most };                  // y goes up
}
function fractalK(len) { let k = 3; while (k < 9 && 1 << 2 * k + 2 <= len) k++; return k; }
// 2: the walk.  A up, C down (y grows downward), G right, T left
function walk(seq) {
  const xs = new Int32Array(seq.length + 1), ys = new Int32Array(seq.length + 1); let x = 0, y = 0;
  for (let i = 0; i < seq.length; i++) {
    const b = seq[i]; if (b === "A") y--; else if (b === "C") y++; else if (b === "G") x++; else x--;
    xs[i + 1] = x; ys[i + 1] = y;
  }
  return { xs, ys };
}
// 3: the dot plot.  hit(i, j, turned): the k bases from i in a are those from j in b, or in its other strand
function dots(a, b, k, hit) {
  const bits = Math.min(18, 2 * k), size = 1 << bits, head = new Int32Array(size).fill(-1), next = new Int32Array(a.length), key = new Float64Array(a.length);
  const top = 4 ** (k - 1), slot = v => (v % 4294967291 * 2654435761 % 4294967296) >>> 0 >>> 32 - bits;
  const runs = (s, f) => { let v = 0; for (let i = 0; i < s.length; i++) { v = (i >= k ? v - at4[s[i - k]] * top : v) * 4 + at4[s[i]]; if (i >= k - 1) f(i - k + 1, v); } };
  runs(a, (i, v) => { key[i] = v; const h = slot(v); next[i] = head[h]; head[h] = i; });
  for (const [turned, s] of [[0, b], [1, revcomp(b)]])
    runs(s, (j, v) => { for (let i = head[slot(v)]; i >= 0; i = next[i]) if (key[i] === v) hit(i, j, turned); });
}
function dotsK(la, lb) { let k = 4; while (k < 16 && la * lb / 4 ** k * 2 >= Math.min(1000, (la + lb) * 4)) k++; return k; }
// 4: stained glass.  A pane for each codon of the longest gene, from the middle out
const GLASS = { D: 0xFF3048, E: 0xFF3048, K: 0x4A6CFF, R: 0x4A6CFF, H: 0x4A6CFF, S: 0x30D060, T: 0x30D060, N: 0x30D060, Q: 0x30D060, C: 0x30D060, Y: 0x30D060,
                A: 0xFFB020, V: 0xFFB020, L: 0xFFB020, I: 0xFFB020, M: 0xFFB020, F: 0xFFB020, W: 0xFFB020, G: 0xC050F0, P: 0xC050F0, "*": 0xFFFFFF };
function glass(gene) {
  const n = Math.floor(gene.length / 3), panes = []; let rings = 1; while (1 + 3 * rings * (rings - 1) < n) rings++;
  for (let r = 0; r < rings; r++) for (let p = 0; p < (6 * r || 1); p++) {
    const i = panes.length, c = i < n ? codon(gene, 3 * i) : -1, wide = 1 / (6 * r || 1), from = r ? (p - .5 * (r % 2)) * wide : 0;
    panes.push({ ring: r, from, to: from + wide, colour: c < 0 ? 0x1A1638 : dim(GLASS[CODE[c]], 184 + 24 * (c & 3)), codon: c < 0 ? "" : gene.slice(3 * i, 3 * i + 3) });
  }
  return { rings, panes };                   // from and to: clockwise from the top, 1 a round
}

// ---- garden ----------------------------------------------------------
const TURN = Math.PI / 512;
const rot = (a, b, t) => { const c = Math.cos(t * TURN), s = Math.sin(t * TURN); return [a.map((x, i) => x * c + b[i] * s), b.map((y, i) => y * c - a[i] * s)]; };
const norm = a => { const n = Math.hypot(...a); return a.map(x => x / n); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const GROW = { A: .6, V: .8, L: 1, I: 1, M: 1, F: 1.2, W: 1.4 }, LEAF = { K: 1.7, R: 2, H: 1.3 };
function drawn(seq) {                        // the codons that draw: to the first stop, 300 at most
  const p = []; for (let i = 0; i < seq.length - 2 && p.length < 300; i += 3) { p.push(seq.slice(i, i + 3)); if (amino(p[p.length - 1]) === "*") break; } return p;
}
// -> [{ kind, codon, p, a, b, size (thickness or shade), depth }]
function plant(seq) {
  const cod = drawn(seq), n = cod.length, out = [], stack = []; let left = n, depth = 0, p = [0, 0, 0], f = [0, 1, 0], l = [-1, 0, 0], u = [0, 0, 1];
  const leaf = (i, size, shade) => out.push({ kind: "leaf", codon: i, p, a: l.map((a, j) => size * (a * .8 + f[j] * .6)), b: u.map(x => x * size * .36), size: shade, depth });
  cod.forEach((c, i) => {
    const a = amino(c), shade = at4[c[2]];
    if (GROW[a]) {
      const d = GROW[a] * (depth ? 1 : .6), q = p.map((x, j) => x + d * f[j]);
      out.push({ kind: "rod", codon: i, p, a: q, b: null, size: .035 + .022 * Math.sqrt(left), depth }); p = q;
      f = norm([f[0], f[1] + (depth ? .10 : .25), f[2]]); l = norm(cross(u, f)); u = cross(f, l);
    } else if ("DEKRHG".includes(a)) {
      [l, u] = rot(l, u, 391);                                              // 137.5 degrees
      if (LEAF[a]) leaf(i, LEAF[a], shade);
      else if (a === "G") {
        const at = p.map((x, j) => x + .5 * l[j] + .35 * f[j]);
        out.push({ kind: "rod", codon: i, p, a: at, b: null, size: .03, depth: 4 });
        out.push({ kind: "flower", codon: i, p: at, a: u.map(x => .75 * x), b: norm(f.map((y, j) => y - l[j])).map(x => .75 * x), size: shade, depth });
      } else if (depth < 4 && left > 3) {
        stack.push([p, f, l, u, left, depth]); left = Math.floor(left / 3) + 3; depth++;
        [f, l] = rot(f, l, a === "D" ? 150 : 110);
      } else leaf(i, 1.5, shade);
    } else if (a === "S" || a === "T") [f, l] = rot(f, l, a === "S" ? 40 : -40);
    else if (a === "N" || a === "Q") [f, u] = rot(f, u, a === "N" ? 40 : -40);
    else if (a === "C" || a === "Y") [l, u] = rot(l, u, a === "C" ? 128 : -128);
    else if (a === "*") out.push({ kind: "flower", codon: i, p, a: l.map(x => 1.6 * x), b: u.map(x => 1.6 * x), size: shade, depth });
    left--;
    if (stack.length && (left <= 0 || a === "P")) {
      if (a !== "P") leaf(i, 1.2, shade);
      [p, f, l, u, left, depth] = stack.pop(); left = Math.min(left - 1, n - i - 1);
    }
  });
  return out;
}
const name = c => `${c} (${amino(c).replace("*", "stop")})`;
// a change to a gene: { i, b } base i becomes b, { i, del: 1 } it goes.  -> [the gene then, what that did]
function editPlant(seq, e) {
  if (e.del) return [seq.slice(0, e.i) + seq.slice(e.i + 1), `base ${e.i + 1} (${seq[e.i]}) is gone: every codon from number ${Math.floor(e.i / 3) + 1} on is read differently`];
  const now = seq.slice(0, e.i) + e.b + seq.slice(e.i + 1), c = e.i - e.i % 3, o = seq.slice(c, c + 3), w = now.slice(c, c + 3), x = amino(o), y = amino(w);
  return [now, `base ${e.i + 1}: codon ${c / 3 + 1} ${name(o)} becomes ${name(w)}, ` + (x === y ? (x === "*" ? "still a stop" : "the same amino acid: only a shade changes")
    : y === "*" ? "a stop: the plant is cut short" : x === "*" ? "and the stop is gone: it grows on" : "another amino acid")];
}

// ---- creatures -------------------------------------------------------
const REGIONS = ["eyes", "horns", "head", "neck", "body", "girth", "legs", "back", "tail", "skin", "gait"];
const EYES = 0, HORNS = 1, HEAD = 2, NECK = 3, BODY = 4, GIRTH = 5, LEGS = 6, BACK = 7, TAIL = 8, SKIN = 9, GAIT = 10;
const OILY = 0, ACID = 1, BASIC = 2, POLAR = 3, OTHER = 4, USUAL = [92, 31, 36, 61, 36], MOST = 1300;
const KIND = {}; ["AVLIMFW", "DE", "KRH", "STNQ", "CGPY"].forEach((s, k) => { for (const a of s) KIND[a] = k; });
const sin = a => Math.sin((a & 1023) * TURN), cos = a => Math.cos((a & 1023) * TURN);
const quot = (a, b) => Math.trunc(a / b), clamp = (x, a, b) => Math.min(b, Math.max(a, x));
function dim(c, n) { return (c >> 16 & 255) * n >> 8 << 16 | (c >> 8 & 255) * n >> 8 << 8 | (c & 255) * n >> 8; }
const mix = (a, b, n) => dim(a, 256 - n) + dim(b, n);
const RAINBOW = [0xFF5A4A, 0xFF9A38, 0xFFD84A, 0x6CD24C, 0x2CC8A8, 0x3C96FF, 0x6A5CFF, 0xD050E8, 0xFF5A4A];
const hue = n => { n = (n & 255) * 8; return mix(RAINBOW[n >> 8], RAINBOW[(n >> 8) + 1], n & 255); };

function animal(seq, reg) {
  const n = Math.floor(seq.length / 3), A = { seq, k: [], read: [], stop: 0, col: 0xD8D8E0, col2: 0xB0B0BC };
  A.reg = reg || REGIONS.map((_, r) => Math.floor((r + 1) * (n - 2) / 11) - Math.floor(r * (n - 2) / 11));
  let at = 1, gc = 0;
  A.reg.forEach((long, r) => {
    const num = [0, 0, 0, 0, 0]; let m = 0;
    for (let i = at; i < at + long && !A.stop; i++) {
      const c = codon(seq, 3 * i); if (CODE[c] === "*") { A.stop = i; break; }
      num[KIND[CODE[c]]]++; m++; if (r === SKIN && c & 1) gc++;              // the third base is C or G
    }
    at += long; A.read.push(m);
    A.k.push(num.map((x, i) => m && clamp(128 + quot((256 * x - m * USUAL[i]) * 48, Math.floor(Math.sqrt(USUAL[i] * (256 - USUAL[i]) * m))), 0, 255)));
  });
  if (A.read[SKIN]) {
    const s = A.k[SKIN], h = s[OILY] * 5 + s[ACID] * 3 + s[POLAR] * 7, shade = 160 + (Math.floor(gc * 256 / A.read[SKIN]) * 96 >> 8);
    A.col = dim(hue(h), shade); A.col2 = dim(hue(h + 64 + (s[OTHER] >> 1)), shade);
  }
  A.lin = (r, k, a, b) => a + A.k[r][k] / 256 * (b - a);
  A.some = (r, k) => A.k[r][k] >> 6;
  A.girth = A.lin(GIRTH, OILY, .28, .56); A.segs = 3 + (A.k[BODY][OILY] * 5 >> 8);
  A.legs = A.read[LEGS] ? A.some(LEGS, OILY) + 1 : 0; A.leg = A.legs ? A.lin(LEGS, ACID, .35, 1.2) : 0;
  A.stride = Math.max(A.leg, .3) * A.lin(GAIT, OILY, .15, .45);
  return A;
}
// the animal at this point of its step (1024 is a whole one) -> [{ kind, at: places one after the other, r, c }]
function shape(A, step) {
  const out = [], { lin, some, k: K } = A;
  const ball = (p, r, c) => out.push({ kind: "ball", at: p, r, c }), rod = (p, q, r, c) => out.push({ kind: "rod", at: [...p, ...q], r, c });
  const cone = (p, q, r, c) => out.push({ kind: "cone", at: [...p, ...q], r, c }), tri = (p, q, s, c) => out.push({ kind: "tri", at: [...p, ...q, ...s], r: null, c });
  const c1 = A.col, c2 = A.col2, dark = dim(c1, 205), g = A.girth, n = A.segs, gap = .62 * g, pat = some(SKIN, OTHER), seg = [];
  const y0 = .9 * A.leg + .75 * g + sin(2 * step) * lin(GAIT, BASIC, 0, .08) + (A.legs ? 0 : .25 * g);
  for (let i = 0; i < n; i++) {                                             // the back
    const arch = sin(Math.floor(256 * (2 * i + 1) / n)), r = g * (.72 + .28 * arch);
    const p = [sin(step + 90 * i) * lin(GAIT, POLAR, 0, .08), y0 + arch * lin(BODY, BASIC, -.1, .3), (n - 1) * gap / 2 - i * gap], c = i & pat & 1 ? c2 : c1;
    seg.push([p, r]); ball(p, r, c); ball([p[0], p[1] - .18 * r, p[2]], .9 * r, mix(c, 0xFFF4D8, 150));
    if (pat & 2) for (const s of [1, -1]) {
      ball([p[0] + .7 * s * r, p[1] + .45 * r, p[2] + .26 * r], .24 * r, c2); ball([p[0] + .43 * s * r, p[1] + .72 * r, p[2] - .28 * r], .2 * r, c2);
    }
  }
  const thick = lin(LEGS, BASIC, .05, .13), foot = thick * lin(LEGS, POLAR, 1.2, 2.3);
  for (let j = 0; j < A.legs; j++) {
    const [p, r] = seg[A.legs === 1 ? n >> 1 : Math.floor(j * (n - 1) / (A.legs - 1))];
    for (const s of [1, -1]) {
      const f = step + 512 * j + (s < 0 ? 512 : 0), hip = [p[0] + .65 * s * r, p[1] - .35 * r, p[2]];
      const toe = [hip[0] + .18 * s, Math.max(0, sin(f)) * A.leg * .3 + foot, hip[2] - cos(f) * A.stride];
      const knee = [(hip[0] + toe[0]) / 2 + .08 * s, (hip[1] + toe[1]) / 2, (hip[2] + toe[2]) / 2 + .18 * A.leg];
      ball(hip, 1.8 * thick, dark); rod(hip, knee, 1.25 * thick, dark); ball(knee, 1.3 * thick, dark);
      rod(knee, toe, thick, dark); ball([toe[0], toe[1], toe[2] + foot / 2], foot, c2);
    }
  }
  const hr = lin(HEAD, OILY, .24, .46), r0 = seg[0][1], x = seg[0][0][0], y = seg[0][0][1] + .3 * r0, z = seg[0][0][2] + .4 * r0;      // neck and head
  const up = quot(K[NECK][ACID] * 170, 256) + 60 + Math.floor(8 * sin(step) + 1e-9), long = lin(NECK, OILY, .05, 1.2) + g / 2 + hr / 4;
  const hy = y + sin(up) * long, hz = z + cos(up) * long;
  for (let k = 0; k < 8; k++) ball([x, y + (hy - y) * k / 8, z + (hz - z) * k / 8], .62 * g + (.58 * hr - .62 * g) * k / 8, c1);
  ball([x, hy, hz], hr, c1); const snout = lin(HEAD, BASIC, 0, .5);
  for (const k of [1, 2, 3]) ball([x, hy - .15 * hr, hz + snout * k / 3 + .55 * hr], (.72 - .1 * k) * hr, mix(c1, 0xFFF4D8, 60));
  ball([x, hy, hz + snout + .95 * hr], .15 * hr, 0x201820);
  if (K[HEAD][POLAR] >= 128) {
    const e = lin(HEAD, POLAR, -.25, .7);
    for (const s of [1, -1]) cone([x + .55 * s * hr, hy + .7 * hr, hz - .15 * hr], [x + s * (hr + e / 2), hy + .7 * hr + e, hz - .25 * hr], .28 * hr, dark);
  }
  const eyes = [[[0, .52, .85]], [[.55, .5, .67], [-.55, .5, .67]], [[0, .8, .6], [.65, .35, .68], [-.65, .35, .68]],
                [[.36, .75, .55], [-.36, .75, .55], [.75, .2, .63], [-.75, .2, .63]]][some(EYES, OILY)];
  const er = hr * lin(EYES, ACID, .2, .42), stalk = Math.max(0, K[EYES][POLAR] - 150) * 330 / 65536, iris = dim(hue(K[EYES][BASIC]), 190);
  for (const [a, b, c] of eyes) {
    const p = [x + a * (.9 * hr + stalk / 2), hy + b * .9 * hr + stalk, hz + c * .9 * hr];
    if (stalk) rod([x + a * hr / 2, hy + b * hr / 2, hz + c * hr / 2], p, .4 * er, dark);
    ball(p, er, 0xF8F8F8); ball([p[0] + .15 * a * er, p[1], p[2] + .5 * er], .7 * er, iris); ball([p[0] + .3 * a * er, p[1], p[2] + .9 * er], .4 * er, 0x101010);
  }
  const h = lin(HORNS, OILY, .15, .75);
  for (let k = 0; k < some(HORNS, OTHER); k++) for (const s of [1, -1]) {
    const b = [x + s * hr * (.25 + .2 * k), hy + .8 * hr, hz - .28 * k * hr];
    cone(b, [b[0] + .35 * s * h, b[1] + h, b[2] - h * lin(HORNS, BASIC, -.2, .5)], .18 * hr, 0xE8DCC0);
  }
  const kind = some(BACK, OTHER), big = lin(BACK, OILY, .12, .5);           // spikes, plates or wings
  if (kind === 1 || kind === 2) for (const [[x, y1, z], r] of seg) {
    const y = y1 + .85 * r;
    if (kind === 1) cone([x, y, z], [x, y + big, z - .3 * big], .3 * big, c2);
    else tri([x, y, z + .6 * big], [x, y + 1.4 * big, z], [x, y, z - .6 * big], c2);
  }
  if (kind === 3) {
    const [[x, y, z], r] = seg[1], span = lin(BACK, OILY, .7, 1.7), up = 70 + Math.floor(90 * sin(2 * step) + 1e-9);
    for (const s of [1, -1]) {
      const a = [x + .4 * s * r, y + .7 * r, z], tip = [a[0] + s * cos(up) * span, a[1] + sin(up) * span, z - .2], back = [a[0], a[1], z - .5];
      tri([a[0], a[1], z + .22], tip, back, c2); tri(back, tip, [(a[0] + tip[0]) / 2, (a[1] + tip[1]) / 2, z - .9], dim(c2, 215));
    }
  }
  if (A.read[TAIL]) {
    let [[x, y, z]] = seg[seg.length - 1], up = -40, at = x; const n = 3 + (K[TAIL][POLAR] * 9 >> 8), gap = lin(TAIL, ACID, .1, .24);
    for (let k = 0; k < n; k++) {
      y = Math.max(.08, y + sin(up) * gap); z -= cos(up) * gap; at = x + .03 * k * sin(step - 70 * k);
      ball([at, y, z], .65 * g * (n - k) / n + .05, k & pat & 1 ? c2 : c1); up += -6 + (K[TAIL][OILY] * 48 >> 8);
    }
    if (K[TAIL][OTHER] >= 150) ball([at, y, z - gap], .15, c2);
  }
  return out;
}
function firstAnimal(seq) {                  // of the longest gene of a sequence; null: it has none
  const g = genes(seq)[0]; if (!g) return null;
  const s = g.seq.slice(0, 3 * Math.min(MOST, g.aa + 1)); return animal(s.slice(0, s.length - s.length % 3));
}
const pairDice = (a, b) => dice(b === null ? seed(a) : (seed(a) * 3n & M64 ^ seed(b)) | 1n);
function change(seq, d) {                    // one new base -> [the gene, where]
  const at = 3 + d(seq.length - 6), by = d(3); return [seq.slice(0, at) + ORDER[(at4[seq[at]] + 1 + by) % 4] + seq.slice(at + 1), at];
}
function breed(a, b, d) {                    // -> { child, of (whom each region is from: 1 or 2), at (its new base) }
  const cut = 1 + d(10), both = [a, b], at = [1, 1], reg = [], of = []; let who = d(2), seq = a.seq.slice(0, 3);
  for (let r = 0; r < 11; r++) {
    if (d(4) === 0 && r || r === cut) who ^= 1;                              // the die is thrown for the first one too
    const n = both[who].reg[r]; reg.push(n); of.push(who + 1); seq += both[who].seq.slice(3 * at[who], 3 * (at[who] + n));
    at[0] += a.reg[r]; at[1] += b.reg[r];
  }
  seq += both[who].seq.slice(-3); const [now, where] = change(seq, d);
  return { child: animal(now, reg), of, at: where, before: seq };
}
function says(a, now, at) {                  // what base `at` did; a: the animal before
  const i = Math.floor(at / 3), o = a.seq.slice(3 * i, 3 * i + 3), n = now.slice(3 * i, 3 * i + 3), x = amino(o), y = amino(n);
  let r = 0, sum = a.reg[0]; while (i > sum) sum += a.reg[++r];
  const what = a.stop && a.stop < i ? ": after the stop, nothing changes" : y === "*" ? (x === "*" ? ": still a stop" : ": a stop! The rest is missing")
    : x === "*" ? ": the stop is gone, and the rest is back" : x === y ? `: the same amino acid, ${r === SKIN ? "only a shade" : "nothing"} changes`
    : KIND[x] === KIND[y] ? ": another of the same kind, nothing changes" : `: other ${REGIONS[r]}`;
  return `base ${at + 1}, ${name(o)} becomes ${name(n)}${what}`;
}
// two sequences and what was done since, one letter each: b breed, 1 2 the child replaces a parent, x y z
// mutate the left one, the child, the right one, X Y Z undo that.  The dice come from the bases, so the
// same letters always give the same family: that is what a share link holds
function family(a, b, story) {
  const d = pairDice(a, b), F = { who: [firstAnimal(a), null, b === null ? null : firstAnimal(b)], of: null, says: "", story: "" }, was = [F.who[0], null, F.who[2]];
  const step = c => {
    const w = F.who;
    if (c === "b") {
      if (!w[0] || !w[2]) { F.says = "breeding needs two parents"; return false; }
      const r = breed(w[0], w[2], d); w[1] = was[1] = r.child; F.of = r.of;
      F.says = `a child. Regions from ${r.of.join("")}, and one new base: ` + says(animal(r.before, r.child.reg), r.child.seq, r.at);
    } else if (c === "1" || c === "2") {
      if (!w[1]) { F.says = "there is no child yet"; return false; }
      const p = c === "1" ? 0 : 2; w[p] = was[p] = w[1]; w[1] = was[1] = null; F.of = null; F.says = `the child is the ${p ? "right" : "left"} parent now`;
    } else {
      const m = "xyz".indexOf(c), u = "XYZ".indexOf(c), i = Math.max(m, u);
      if (i < 0 || !w[i]) return false;
      if (u >= 0) { w[i] = was[i]; F.says = "its gene is as it was"; }
      else { const [now, at] = change(w[i].seq, d); F.says = says(w[i], now, at); w[i] = animal(now, w[i].reg); }
    }
    F.story += c; return true;
  };
  F.step = step;
  if (F.who[0] && F.who[2]) step("b");       // as in the OS, a child is there from the start
  F.story = ""; for (const c of story || "") step(c);
  return F;
}

// ---- painting: lens on a 2-D canvas ----------------------------------
const css = c => "#" + (c & 0xFFFFFF).toString(16).padStart(6, "0");
function between(stops, at) { const n = clamp(Math.floor(at * (stops.length - 1)), 0, stops.length - 2); return mix(stops[n], stops[n + 1], clamp(Math.round((at * (stops.length - 1) - n) * 256), 0, 256)); }
const HEAT = [0x2A1258, 0x7A28C8, 0xFF2BD6, 0xFFC030, 0xFFFFFF], HUES = [0xFF3048, 0xFFB020, 0xB8F040, 0x20E070, 0x20C8F0, 0x5070FF, 0xC050F0];
function bits(w, h, paint) {                 // a w x h picture of its own, painted dot by dot
  const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d"), im = x.createImageData(w, h);
  paint(new Uint32Array(im.data.buffer)); x.putImageData(im, 0, 0); return c;
}
const abgr = c => 0xFF000000 | (c & 255) << 16 | c & 0xFF00 | c >> 16 & 255;
function paintLens(canvas, view, o) {        // o: { a, b, k, gene } -> what the line under the picture says
  const g = canvas.getContext("2d"), W = canvas.width, H = canvas.height, unit = Math.max(1, Math.min(W, H) / 400), pad = 26 * unit;
  g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = "#080412"; g.fillRect(0, 0, W, H); g.imageSmoothingEnabled = false;
  g.font = `600 ${Math.round(15 * unit)}px ui-monospace,monospace`; g.textAlign = "center"; g.textBaseline = "middle";
  if (view === "fractal") {
    const f = fractal(o.a, o.k), side = Math.floor(Math.min(W, H) - 2 * pad), x = (W - side) >> 1, y = (H - side) >> 1;
    g.fillStyle = "#120828"; g.fillRect(x, y, side, side); let used = 0;
    g.imageSmoothingEnabled = f.n > side;
    g.drawImage(bits(f.n, f.n, p => { for (let r = 0; r < f.n; r++) for (let c = 0; c < f.n; c++) {
      const m = f.grid[(f.n - 1 - r) * f.n + c]; p[r * f.n + c] = m ? (used++, abgr(between(HEAT, Math.max(20, 255 * Math.sqrt(m / f.most)) / 256))) : abgr(0x120828); } }), x, y, side, side);
    for (const [b, px, py, c] of [["A", x - pad / 2, y + side - 8 * unit, 0x39E030], ["C", x - pad / 2, y + 8 * unit, 0x4A8CFF], ["G", x + side + pad / 2, y + 8 * unit, 0xFFC030], ["T", x + side + pad / 2, y + side - 8 * unit, 0xFF3048]]) { g.fillStyle = css(c); g.fillText(b, px, py); }
    return `${used.toLocaleString("en-US")} of ${(f.n * f.n).toLocaleString("en-US")} runs of ${o.k} bases occur; the commonest ${f.most.toLocaleString("en-US")} times`;
  }
  if (view === "walk") {
    const { xs, ys } = walk(o.a), n = o.a.length; let l = 0, r = 0, t = 0, b = 0;
    for (let i = 0; i <= n; i++) { if (xs[i] < l) l = xs[i]; if (xs[i] > r) r = xs[i]; if (ys[i] < t) t = ys[i]; if (ys[i] > b) b = ys[i]; }
    const s = Math.min(20 * unit, (W - 2 * pad) / (r - l + 1), (H - 2 * pad) / (b - t + 1)), X = i => W / 2 + (xs[i] - (l + r) / 2) * s, Y = i => H / 2 + (ys[i] - (t + b) / 2) * s;
    g.lineWidth = clamp(s * .6, 1.2 * unit, 8 * unit); g.lineCap = g.lineJoin = "round";
    const parts = Math.min(n, 240);
    for (let p = 0; p < parts; p++) {
      const from = Math.floor(p * n / parts), to = Math.floor((p + 1) * n / parts); let px = X(from), py = Y(from);
      g.strokeStyle = css(between(HUES, p / parts)); g.beginPath(); g.moveTo(px, py);
      for (let i = from + 1; i <= to; i++) { const x = X(i), y = Y(i); if (i === to || Math.abs(x - px) + Math.abs(y - py) >= .7) { g.lineTo(x, y); px = x; py = y; } }
      g.stroke();
    }
    for (const [i, c] of [[0, "#39ff14"], [n, "#ffffff"]]) { g.fillStyle = c; g.beginPath(); g.arc(X(i), Y(i), 5 * unit, 0, 7); g.fill(); }
    return `${n.toLocaleString("en-US")} steps, from the green dot to the white one; the ends are ${Math.abs(xs[n])} ${xs[n] < 0 ? "left" : "right"} and ${Math.abs(ys[n])} ${ys[n] < 0 ? "up" : "down"} from each other`;
  }
  if (view === "dots") {
    const { a, b, k } = o, s = Math.min((W - 2 * pad) / a.length, (H - 2 * pad) / b.length), w = Math.max(1, Math.round(a.length * s)), h = Math.max(1, Math.round(b.length * s)), x = (W - w) >> 1, y = (H - h) >> 1, count = [0, 0];
    const size = Math.max(Math.ceil(s), Math.round(unit)), runs = s >= 1 / k ? k : 1, col = [abgr(0x40B4FF), abgr(0xFF50C8)];
    g.drawImage(bits(w, h, p => { p.fill(abgr(0x140C28)); dots(a, b, k, (i, j, turned) => {
      count[turned]++;
      for (let q = 0; q < runs; q++) {
        const px = Math.floor((i + q) * s), py = Math.floor((turned ? b.length - 1 - j - q : j + q) * s);
        for (let v = py; v < Math.min(h, py + size); v++) for (let u = px; u < Math.min(w, px + size); u++) p[v * w + u] = col[turned];
      } }); }), x, y);
    return `runs of ${k} bases that both have: ${count[0].toLocaleString("en-US")} the same way round (blue), ${count[1].toLocaleString("en-US")} on the other strand (pink)`;
  }
  const { rings, panes } = glass(o.gene), rad = Math.min(W, H) / 2 - 8 * unit, one = rad / rings, lead = clamp(one * .12, .5, 3 * unit);
  g.translate(W / 2, H / 2); g.fillStyle = "#05040a"; g.beginPath(); g.arc(0, 0, rad, 0, 7); g.fill();
  for (const p of panes) {
    const a = p.from * 2 * Math.PI - Math.PI / 2, z = p.to * 2 * Math.PI - Math.PI / 2, r0 = p.ring * one + lead / 2, r1 = (p.ring + 1) * one - lead / 2;
    g.fillStyle = css(p.colour); g.beginPath();
    if (!p.ring) g.arc(0, 0, r1, 0, 7); else { g.arc(0, 0, r1, a + lead / 2 / r1, z - lead / 2 / r1); g.arc(0, 0, r0, z - lead / 2 / r0, a + lead / 2 / r0, true); }
    g.fill();
  }
  const light = g.createRadialGradient(-rad * .3, -rad * .4, 0, 0, 0, rad); light.addColorStop(0, "rgba(255,255,255,.22)"); light.addColorStop(1, "rgba(0,0,0,.18)");
  g.fillStyle = light; g.beginPath(); g.arc(0, 0, rad, 0, 7); g.fill();
  return `${Math.floor(o.gene.length / 3)} codons in ${rings} rings, from the middle out`;
}

// ---- painting: the garden and the animals, with WebGL 2 ---------------
// Everything is a ball, a rod or a cone (one mesh each, drawn many times) or a loose triangle.
const VS = `#version 300 es
in vec3 v; in vec3 a; in vec3 b; in float r; in vec3 c; uniform mat3 cam; uniform vec3 eye; uniform vec2 zoom; uniform int kind; out vec3 col, n, ray; out float far;
void main() { vec3 p; if (kind == 0) { n = v; p = a + v * r; } else if (kind == 3) { p = v; n = a; } else {
  vec3 d = b - a; float len = max(length(d), 1e-5); vec3 f = d / len, s = normalize(cross(f, abs(f.y) < .9 ? vec3(0, 1, 0) : vec3(1, 0, 0))), t = cross(s, f);
  vec3 o = s * v.x + t * v.z; float w = kind == 2 ? 1. - v.y : 1.; p = a + d * v.y + o * r * w; n = kind == 2 ? normalize(o + f * r / len) : o; }
  col = c; ray = p - eye; vec3 q = cam * ray; far = q.z; gl_Position = vec4(q.x * zoom.x, q.y * zoom.y, q.z * 1.002 - .2, q.z); }`;
const FS = `#version 300 es
precision highp float; in vec3 col, n, ray; in float far; uniform vec3 fog; uniform vec2 haze; out vec4 o;
void main() { vec3 m = normalize(n); if (dot(m, ray) > 0.) m = -m; float d = max(0., dot(m, normalize(vec3(-4, 6, -5))));
  o = vec4(mix(col * (.36 + .7 * d) + pow(d, 24.) * .12, fog, clamp((far - haze.x) / (haze.y - haze.x), 0., 1.)), 1); }`;
const SKYV = `#version 300 es
in vec3 v; out float h; void main() { h = v.y * .5 + .5; gl_Position = vec4(v.xy, .9999, 1); }`;
const SKYF = `#version 300 es
precision highp float; in float h; uniform vec3 top, low; out vec4 o; void main() { o = vec4(mix(low, top, h), 1); }`;
function meshes() {
  const ball = [], rod = [], cone = [], pt = (i, j) => { const a = Math.PI * i / 12, b = 2 * Math.PI * j / 18; return [Math.sin(a) * Math.cos(b), Math.cos(a), Math.sin(a) * Math.sin(b)]; };
  for (let i = 0; i < 12; i++) for (let j = 0; j < 18; j++) ball.push(...pt(i, j), ...pt(i, j + 1), ...pt(i + 1, j), ...pt(i + 1, j), ...pt(i, j + 1), ...pt(i + 1, j + 1));
  for (let j = 0; j < 12; j++) { const e = k => [Math.cos(2 * Math.PI * k / 12), Math.sin(2 * Math.PI * k / 12)], [x, z] = e(j), [u, w] = e(j + 1);
    rod.push(x, 0, z, x, 1, z, u, 0, w, u, 0, w, x, 1, z, u, 1, w); cone.push(x, 0, z, x, 1, z, u, 0, w); }
  return [ball, rod, cone].map(m => new Float32Array(m));
}
const vec = c => [(c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255];
function stage(canvas) {                     // -> null if there is no WebGL 2
  const gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true }); if (!gl) return null;
  const build = (v, f) => { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); gl.attachShader(p, x); }
    ["v", "a", "b", "r", "c"].forEach((n, i) => gl.bindAttribLocation(p, i, n)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("WebGL: " + gl.getProgramInfoLog(p));
    return n => gl.getUniformLocation(p, n) && [p, gl.getUniformLocation(p, n)] || [p, null]; };
  const main = build(VS, FS), sky = build(SKYV, SKYF), M = meshes().map(m => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, m, gl.STATIC_DRAW); return [b, m.length / 3]; });
  const flat = gl.createBuffer(), inst = gl.createBuffer(), full = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, full); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), gl.STATIC_DRAW);
  const lists = [[], [], []]; let tris = [];
  const S = {
    ball(p, r, c) { lists[0].push(p[0], p[1], p[2], 0, 0, 0, r, ...vec(c)); },
    rod(p, q, r, c) { lists[1].push(p[0], p[1], p[2], q[0], q[1], q[2], r, ...vec(c)); },
    cone(p, q, r, c) { lists[2].push(p[0], p[1], p[2], q[0], q[1], q[2], r, ...vec(c)); },
    tri(p, q, s, c) { const n = norm(cross(q.map((x, i) => x - p[i]), s.map((x, i) => x - p[i])).map(x => x || 1e-9)), k = vec(c); for (const v of [p, q, s]) tris.push(v[0], v[1], v[2], n[0], n[1], n[2], ...k); },
    // look: { eye, yaw, pitch (1024 a turn), top, low, fog, near, far }
    show(L) {
      const W = canvas.width, H = canvas.height, zoom = 2 * 205 / 256 * Math.min(1, W / H / 1.35);      // a narrow picture sees as much to the sides
      gl.viewport(0, 0, W, H); gl.enable(gl.DEPTH_TEST); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const on = (i, n, stride, off, div) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, off); gl.vertexAttribDivisor(i, div); };
      const off = () => { for (let i = 1; i < 5; i++) { gl.disableVertexAttribArray(i); gl.vertexAttribDivisor(i, 0); } };
      gl.useProgram(sky("top")[0]); gl.uniform3fv(sky("top")[1], vec(L.top)); gl.uniform3fv(sky("low")[1], vec(L.low));
      off(); gl.bindBuffer(gl.ARRAY_BUFFER, full); on(0, 3, 0, 0, 0); gl.depthMask(false); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true);
      const cy = Math.cos(L.yaw * TURN), sy = Math.sin(L.yaw * TURN), cp = Math.cos(L.pitch * TURN), sp = Math.sin(L.pitch * TURN);
      const right = [cy, 0, -sy], ahead = [sy * cp, sp, cy * cp], up = cross(ahead, right), U = n => main(n)[1];
      gl.useProgram(main("cam")[0]); gl.uniformMatrix3fv(U("cam"), true, [...right, ...up, ...ahead]); gl.uniform3fv(U("eye"), L.eye);
      gl.uniform2f(U("zoom"), zoom, zoom * W / H); gl.uniform3fv(U("fog"), vec(L.fog)); gl.uniform2f(U("haze"), L.near, L.far);
      lists.forEach((l, k) => { if (!l.length) return;
        gl.uniform1i(U("kind"), k); gl.bindBuffer(gl.ARRAY_BUFFER, M[k][0]); on(0, 3, 0, 0, 0);
        gl.bindBuffer(gl.ARRAY_BUFFER, inst); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(l), gl.STREAM_DRAW);
        on(1, 3, 40, 0, 1); on(2, 3, 40, 12, 1); on(3, 1, 40, 24, 1); on(4, 3, 40, 28, 1); gl.drawArraysInstanced(gl.TRIANGLES, 0, M[k][1], l.length / 10); l.length = 0; });
      off(); gl.uniform1i(U("kind"), 3); gl.bindBuffer(gl.ARRAY_BUFFER, flat); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(tris), gl.STREAM_DRAW);
      on(0, 3, 36, 0, 0); on(1, 3, 36, 12, 0); on(4, 3, 36, 24, 0); gl.drawArrays(gl.TRIANGLES, 0, tris.length / 9); off(); tris = [];
    },
    lawn(cx, a, b) { const x0 = Math.floor(cx / 4) - 12; for (let i = 0; i < 24; i++) for (let j = -8; j < 10; j++) { const x = 4 * (x0 + i), z = 4 * j, c = x0 + i + j & 1 ? b : a; S.tri([x, 0, z], [x, 0, z + 4], [x + 4, 0, z + 4], c); S.tri([x, 0, z], [x + 4, 0, z + 4], [x + 4, 0, z], c); } },
    round(p, rx, rz, h, c, turn = 0) { const e = k => { const a = 2 * Math.PI * k / 16, x = Math.cos(a) * rx, z = Math.sin(a) * rz; return [p[0] + x * Math.cos(turn) + z * Math.sin(turn), .02, p[2] - x * Math.sin(turn) + z * Math.cos(turn)]; }; for (let k = 0; k < 16; k++) S.tri([p[0], h, p[2]], e(k + 1), e(k), c); },
  };
  return S;
}

// one plant, `grown` codons of it, turned by `turn` at x
const LEAVES = [0x28A03C, 0x3CC050, 0x78D848, 0x1E8250], PETALS = [0xFF4678, 0xFF8238, 0xFFD23C, 0xB85AFF, 0x58B8FF, 0xFFFFFF, 0xFF6AD0, 0xFF3030], APART = 4.2;
function sizeOf(parts, codons) {             // so that a long gene's plant still fits in
  let tall = 0, wide = 0; for (const p of parts) if (p.kind === "rod" && p.depth < 4) { tall = Math.max(tall, p.a[1]); wide = Math.max(wide, Math.abs(p.a[0]), Math.abs(p.a[2])); }
  return Math.min((codons * 393 + 104858) / 65536 / Math.max(tall, 2), 1.7 / Math.max(wide, .5));
}
function plantOn(S, P, x, turn, grown) {     // P: { parts, size, hue }
  const c = Math.cos(turn * TURN), s = Math.sin(turn * TURN), put = v => [x + P.size * (v[0] * c + v[2] * s), P.size * v[1], P.size * (v[2] * c - v[0] * s)];
  S.round([x, 0, 0], .8, .8, .14, 0x6A4428);
  for (const p of P.parts) {
    const age = grown - p.codon; if (age <= 0) break;
    const how = p.kind === "rod" ? Math.min(1, age) : Math.min(1, age / 12 + .1);
    if (p.kind === "rod") { S.rod(put(p.p), put(p.p.map((v, i) => v + how * (p.a[i] - v))), P.size * p.size, mix(0x8A5A30, 0x4CA048, Math.min(3, p.depth) * 85)); continue; }
    const at = (u, v) => put(p.p.map((q, i) => q + how * (u * p.a[i] + v * p.b[i])));
    if (p.kind === "leaf") { const o = at(0, 0), t = at(1, 0), k = LEAVES[p.size]; S.tri(o, at(.5, 1), t, k); S.tri(o, t, at(.5, -1), dim(k, 215)); continue; }
    const k = PETALS[p.size + (P.hue >> 2) & 7], o = at(0, 0), rim = (a, r) => at(r * Math.cos(a * TURN), r * Math.sin(a * TURN));
    for (let i = 0; i < 5; i++) { const a = 205 * i, tip = rim(a, 1.1); S.tri(o, rim(a - 73, .75), tip, k); S.tri(o, tip, rim(a + 73, .75), dim(k, 225)); }
    S.ball(o, P.size * how * .2 * Math.hypot(...p.a), 0xFFE890);
  }
}
const BETWEEN = 4.6;
function animalOn(S, A, spot, round, step) { // it walks a ring around its spot; round: 1024 once around
  const a = round * TURN, x0 = spot + 1.5 * Math.cos(a), z0 = 1.5 * Math.sin(a), c = Math.cos(-a), s = Math.sin(-a);
  const put = (v, i = 0) => [x0 + v[i] * c + v[i + 2] * s, v[i + 1], z0 + v[i + 2] * c - v[i] * s];
  S.round([x0, 0, z0], 1.25 * A.girth, .62 * A.girth * A.segs / 2 + A.girth, .021, 0x24502A, -a);
  for (const p of shape(A, Math.floor(step))) {
    if (p.kind === "ball") S.ball(put(p.at), p.r, p.c); else if (p.kind === "tri") S.tri(put(p.at), put(p.at, 3), put(p.at, 6), p.c); else S[p.kind](put(p.at), put(p.at, 3), p.r, p.c);
  }
}

const Art = { clean, revcomp, genes, seed, dice, fractal, fractalK, walk, dots, dotsK, glass, drawn, plant, sizeOf, editPlant, animal, shape, firstAnimal, breed, change, says, family,
              pairDice, REGIONS, codon, amino, paintLens, stage, plantOn, animalOn, APART, BETWEEN };
if (typeof module !== "undefined" && module.exports) module.exports = Art; else root.Art = Art;
})(typeof window !== "undefined" ? window : globalThis);
