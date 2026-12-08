// x86.js: a real x86-64 interpreter for the CATG64 playground's "real x86" mode.
//
// The playground's usual emulator (CATG64.py) runs a CATG64 program one opcode at a
// time and only keeps what lasts between opcodes (RIP, RBX, RSP, IF, the control
// registers).  This file runs the program's actual machine code, instruction by
// instruction, the way a CPU does: all sixteen general registers, every RFLAGS bit,
// every memory access translated through the page tables, interrupts delivered
// through the IDT the runtime builds, and the runtime's own code (startup, interrupt
// stubs, the default exception report) running too.
//
// It decodes the instructions CATG64 code is made of: the 64 opcode templates and
// runtime.asm's 64-bit part (about 55 kinds: mov/add/sub/cmp/test/and/or/xor, shifts,
// mul/div, push/pop/call/ret, jcc/setcc, rep movs/stos, lods, in/out, the control
// registers, lgdt/lidt/ltr, cpuid, rdmsr/wrmsr, pushfq/popfq, int, iretq, cli/sti/hlt)
// and a little more of the same families.  Anything else stops the run and says so.
//
// The machine starts where the boot loader jumps into 64-bit mode (runtime.asm's
// long_entry): low memory holds what the 16-bit boot code leaves there (boot info,
// the e820 map, page tables, the runtime itself) and the program sits at 0x1000000.
// The 16-bit boot code itself (real mode, BIOS calls) is not run.
//
// Devices behave as in CATG64.py's emulator so the two can be compared step by step:
// COM1 serial in and out, the PIC masks, the PIT (IRQ 0 every `timer` opcodes, taken
// at an opcode boundary), the CMOS clock, PCI config 00:00.0 and the VGA cursor.
// RAM is 128 MB; the page tables map 4 GB, and an access past RAM is a page fault,
// as in the playground's machine.
//
// Pure code, no page: used by the playground's x86 worker and by tests (node).
(function (root) {
"use strict";

const M64 = (1n << 64n) - 1n;
const MASK = [0n, 0xFFn, 0xFFFFn, 0n, 0xFFFFFFFFn, 0n, 0n, 0n, M64];
const SIGN = [0n, 0x80n, 0x8000n, 0n, 0x80000000n, 0n, 0n, 0n, 1n << 63n];
const BITS = [0, 8, 16, 0, 32, 0, 0, 0, 64];
const R64 = ["rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi", "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"];
const R32 = ["eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi", "r8d", "r9d", "r10d", "r11d", "r12d", "r13d", "r14d", "r15d"];
const R16 = ["ax", "cx", "dx", "bx", "sp", "bp", "si", "di", "r8w", "r9w", "r10w", "r11w", "r12w", "r13w", "r14w", "r15w"];
const R8X = ["al", "cl", "dl", "bl", "spl", "bpl", "sil", "dil", "r8b", "r9b", "r10b", "r11b", "r12b", "r13b", "r14b", "r15b"];
const R8H = ["al", "cl", "dl", "bl", "ah", "ch", "dh", "bh"];
const SREG = ["es", "cs", "ss", "ds", "fs", "gs"];
const ALU = ["add", "or", "adc", "sbb", "and", "sub", "xor", "cmp"];
const SHIFT = ["rol", "ror", "rcl", "rcr", "shl", "shr", "sal", "sar"];
const CC = ["o", "no", "b", "ae", "e", "ne", "be", "a", "s", "ns", "p", "np", "l", "ge", "le", "g"];
const CF = 1, PF = 4, AF = 0x10, ZF = 0x40, SF = 0x80, TF = 0x100, IF = 0x200, DF = 0x400, OF = 0x800;
const ERRCODE = new Set([8, 10, 11, 12, 13, 14, 17, 21, 29, 30]);
const PARITY = new Uint8Array(256);
for (let i = 0; i < 256; i++) { let p = 1; for (let b = i; b; b >>= 1) p ^= b & 1; PARITY[i] = p; }
const RAM = 128 * 1024 * 1024;
const CHUNK = 1 << 16;
const hx = v => "0x" + (typeof v === "bigint" ? (v & M64) : BigInt(v)).toString(16).toUpperCase();
const s8 = v => (v << 24) >> 24;
const sx = (v, size) => BigInt.asIntN(BITS[size], v);

class Fault { constructor(vec, err, cr2, why) { this.vec = vec; this.err = err; this.cr2 = cr2; this.why = why; } }
class Halt { constructor(why) { this.why = why; } }

// ---------------------------------------------------------------- decoding
class Unsupported { constructor(at, bytes) { this.at = at; this.bytes = bytes; } }

function decode(m, rip) {
  // -> {len, k: kind, sz, ...}; m.fetch8(addr) reads code bytes
  let p = rip, opsz = 0, rep = 0, rex = 0, seg = -1;
  const b = () => m.fetch8(p++);
  let op = b();
  for (;;) {
    if (op === 0x66) opsz = 2;
    else if (op === 0xF3) rep = 0xF3;
    else if (op === 0xF2) rep = 0xF2;
    else if (op === 0x2E || op === 0x3E || op === 0x26 || op === 0x36 || op === 0x64 || op === 0x65) seg = op;
    else if (op === 0xF0) {}
    else break;
    op = b();
  }
  if (op >= 0x40 && op <= 0x4F) { rex = op; op = b(); }
  const W = rex & 8, R = rex & 4 ? 8 : 0, X = rex & 2 ? 8 : 0, B = rex & 1 ? 8 : 0;
  const vsz = W ? 8 : opsz || 4;               // operand size of a "v" instruction
  const d = { rip, rex, rep, k: "", sz: vsz };
  const imm = n => { let v = 0n; for (let i = 0; i < n; i++) v |= BigInt(b()) << BigInt(8 * i); return v; };
  const simm = n => BigInt.asIntN(8 * n, imm(n));
  const modrm = () => {
    const x = b(), mod = x >> 6, reg = ((x >> 3) & 7) | R, rm = x & 7;
    const e = { mod, reg, rx: (x >> 3) & 7 };
    if (mod === 3) { e.r = rm | B; return e; }
    e.base = -1; e.idx = -1; e.scale = 1; e.disp = 0n; e.riprel = false;
    if (rm === 4) {
      const s = b(); e.scale = 1 << (s >> 6);
      const ix = ((s >> 3) & 7) | X; if (ix !== 4) e.idx = ix;
      const bs = s & 7;
      if (bs === 5 && mod === 0) e.disp = simm(4); else e.base = bs | B;
    } else if (rm === 5 && mod === 0) { e.riprel = true; e.disp = simm(4); }
    else e.base = rm | B;
    if (mod === 1) e.disp = simm(1); else if (mod === 2) e.disp = simm(4);
    return e;
  };
  const fin = () => { d.len = p - rip; d.end = p; return d; };
  // one-byte map
  if (op < 0x40 && (op & 7) < 6) {
    d.k = "alu"; d.alu = op >> 3; const f = op & 7;
    if (f === 0) { d.sz = 1; d.e = modrm(); d.dir = 0; }
    else if (f === 1) { d.e = modrm(); d.dir = 0; }
    else if (f === 2) { d.sz = 1; d.e = modrm(); d.dir = 1; }
    else if (f === 3) { d.e = modrm(); d.dir = 1; }
    else if (f === 4) { d.k = "alui"; d.sz = 1; d.e = { mod: 3, r: 0 }; d.imm = imm(1); }
    else { d.k = "alui"; d.e = { mod: 3, r: 0 }; d.imm = vsz === 2 ? imm(2) : simm(4) & MASK[vsz]; }
    return fin();
  }
  if (op >= 0x50 && op <= 0x57) { d.k = "push"; d.r = (op & 7) | B; d.sz = opsz === 2 ? 2 : 8; return fin(); }
  if (op >= 0x58 && op <= 0x5F) { d.k = "pop"; d.r = (op & 7) | B; d.sz = opsz === 2 ? 2 : 8; return fin(); }
  if (op === 0x63 && W) { d.k = "movsxd"; d.e = modrm(); return fin(); }
  if (op === 0x68) { d.k = "pushi"; d.sz = 8; d.imm = simm(4) & M64; return fin(); }
  if (op === 0x6A) { d.k = "pushi"; d.sz = 8; d.imm = simm(1) & M64; return fin(); }
  if (op === 0x69 || op === 0x6B) { d.k = "imul3"; d.e = modrm(); d.imm = (op === 0x6B ? simm(1) : vsz === 2 ? simm(2) : simm(4)); return fin(); }
  if (op >= 0x70 && op <= 0x7F) { d.k = "jcc"; d.cc = op & 15; const r = simm(1); d.end = p; d.t = (BigInt(p) + r) & M64; d.len = p - rip; return d; }
  if (op >= 0x80 && op <= 0x83 && op !== 0x82) {
    d.k = "alui"; if (op === 0x80) d.sz = 1; d.e = modrm(); d.alu = d.e.rx;
    d.imm = op === 0x81 ? (vsz === 2 ? imm(2) : simm(4) & MASK[vsz]) : op === 0x83 ? simm(1) & MASK[vsz] : imm(1);
    return fin();
  }
  if (op === 0x84 || op === 0x85) { d.k = "test"; if (op === 0x84) d.sz = 1; d.e = modrm(); return fin(); }
  if (op === 0x86 || op === 0x87) { d.k = "xchg"; if (op === 0x86) d.sz = 1; d.e = modrm(); return fin(); }
  if (op >= 0x88 && op <= 0x8B) { d.k = "mov"; if (!(op & 1)) d.sz = 1; d.dir = op >> 1 & 1; d.e = modrm(); return fin(); }
  if (op === 0x8C) { d.k = "movfs"; d.sz = 2; d.e = modrm(); return fin(); }
  if (op === 0x8D) { d.k = "lea"; d.e = modrm(); return fin(); }
  if (op === 0x8E) { d.k = "movts"; d.sz = 2; d.e = modrm(); return fin(); }
  if (op === 0x8F) { d.e = modrm(); if (d.e.rx !== 0) throw new Unsupported(rip, op); d.k = "popm"; d.sz = 8; return fin(); }
  if (op === 0x90 && !B) { d.k = rep === 0xF3 ? "pause" : "nop"; return fin(); }
  if (op >= 0x90 && op <= 0x97) { d.k = "xchga"; d.r = (op & 7) | B; return fin(); }
  if (op === 0x98) { d.k = "cbw"; return fin(); }
  if (op === 0x99) { d.k = "cwd"; return fin(); }
  if (op === 0x9C) { d.k = "pushf"; d.sz = 8; return fin(); }
  if (op === 0x9D) { d.k = "popf"; d.sz = 8; return fin(); }
  if (op >= 0xA4 && op <= 0xAD && op !== 0xA6 && op !== 0xA7 && op !== 0xA8 && op !== 0xA9) {
    d.k = { 0xA4: "movs", 0xA5: "movs", 0xAA: "stos", 0xAB: "stos", 0xAC: "lods", 0xAD: "lods" }[op];
    if (!(op & 1)) d.sz = 1; return fin();
  }
  if (op === 0xA8 || op === 0xA9) { d.k = "testi"; if (op === 0xA8) { d.sz = 1; d.imm = imm(1); } else d.imm = vsz === 2 ? imm(2) : simm(4) & MASK[vsz]; d.e = { mod: 3, r: 0 }; return fin(); }
  if (op >= 0xB0 && op <= 0xB7) { d.k = "movri"; d.sz = 1; d.r = (op & 7) | B; d.imm = imm(1); return fin(); }
  if (op >= 0xB8 && op <= 0xBF) { d.k = "movri"; d.r = (op & 7) | B; d.imm = W ? imm(8) : imm(vsz); return fin(); }
  if (op === 0xC0 || op === 0xC1 || (op >= 0xD0 && op <= 0xD3)) {
    d.k = "shift"; if (!(op & 1)) d.sz = 1; d.e = modrm(); d.sh = d.e.rx;
    d.cnt = op <= 0xC1 ? Number(imm(1)) : op <= 0xD1 ? 1 : -1;      // -1: by CL
    return fin();
  }
  if (op === 0xC2) { d.k = "ret"; d.pop = Number(imm(2)); return fin(); }
  if (op === 0xC3) { d.k = "ret"; d.pop = 0; return fin(); }
  if (op === 0xC6 || op === 0xC7) { d.k = "movmi"; if (op === 0xC6) d.sz = 1; d.e = modrm(); d.imm = op === 0xC6 ? imm(1) : vsz === 2 ? imm(2) : simm(4) & MASK[vsz]; return fin(); }
  if (op === 0xCC) { d.k = "int"; d.v = 3; return fin(); }
  if (op === 0xCD) { d.k = "int"; d.v = Number(imm(1)); return fin(); }
  if (op === 0xCF) { d.k = "iret"; d.sz = vsz; return fin(); }
  if (op === 0xE8) { d.k = "call"; const r = simm(4); d.end = p; d.t = (BigInt(p) + r) & M64; d.len = p - rip; return d; }
  if (op === 0xE9 || op === 0xEB) { d.k = "jmp"; const r = op === 0xEB ? simm(1) : simm(4); d.end = p; d.t = (BigInt(p) + r) & M64; d.len = p - rip; return d; }
  if (op === 0xE4 || op === 0xE5 || op === 0xEC || op === 0xED) { d.k = "in"; d.sz = op & 1 ? (opsz || 4) : 1; d.port = op < 0xEC ? Number(imm(1)) : -1; return fin(); }
  if (op === 0xE6 || op === 0xE7 || op === 0xEE || op === 0xEF) { d.k = "out"; d.sz = op & 1 ? (opsz || 4) : 1; d.port = op < 0xEC ? Number(imm(1)) : -1; return fin(); }
  if (op === 0xF4) { d.k = "hlt"; return fin(); }
  if (op === 0xF5) { d.k = "cmc"; return fin(); }
  if (op === 0xF6 || op === 0xF7) {
    if (op === 0xF6) d.sz = 1; d.e = modrm(); d.g = d.e.rx;
    d.k = ["testi", "testi", "not", "neg", "mul", "imul1", "div", "idiv"][d.g];
    if (d.g < 2) d.imm = op === 0xF6 ? imm(1) : vsz === 2 ? imm(2) : simm(4) & MASK[vsz];
    return fin();
  }
  if (op >= 0xF8 && op <= 0xFD) { d.k = ["clc", "stc", "cli", "sti", "cld", "std"][op - 0xF8]; return fin(); }
  if (op === 0xFE || op === 0xFF) {
    if (op === 0xFE) d.sz = 1; d.e = modrm(); const g = d.e.rx;
    if (g === 0) d.k = "inc"; else if (g === 1) d.k = "dec";
    else if (op === 0xFF && g === 2) { d.k = "callm"; d.sz = 8; }
    else if (op === 0xFF && g === 4) { d.k = "jmpm"; d.sz = 8; }
    else if (op === 0xFF && g === 6) { d.k = "pushm"; d.sz = 8; }
    else throw new Unsupported(rip, op);
    return fin();
  }
  if (op === 0x0F) {
    const o2 = b();
    if (o2 === 0x00) { d.e = modrm(); if (d.e.rx !== 3) throw new Unsupported(rip, op); d.k = "ltr"; d.sz = 2; return fin(); }
    if (o2 === 0x01) { d.e = modrm(); if (d.e.mod === 3 || (d.e.rx !== 2 && d.e.rx !== 3)) throw new Unsupported(rip, op); d.k = d.e.rx === 2 ? "lgdt" : "lidt"; return fin(); }
    if (o2 === 0x1F) { d.k = "nop"; d.e = modrm(); return fin(); }
    if (o2 === 0x20 || o2 === 0x22) { const x = b(); d.k = o2 === 0x20 ? "movfcr" : "movtcr"; d.cr = ((x >> 3) & 7) | R; d.r = (x & 7) | B; d.sz = 8; return fin(); }
    if (o2 === 0x30) { d.k = "wrmsr"; return fin(); }
    if (o2 === 0x31) { d.k = "rdtsc"; return fin(); }
    if (o2 === 0x32) { d.k = "rdmsr"; return fin(); }
    if (o2 >= 0x40 && o2 <= 0x4F) { d.k = "cmov"; d.cc = o2 & 15; d.e = modrm(); return fin(); }
    if (o2 >= 0x80 && o2 <= 0x8F) { d.k = "jcc"; d.cc = o2 & 15; const r = simm(4); d.end = p; d.t = (BigInt(p) + r) & M64; d.len = p - rip; return d; }
    if (o2 >= 0x90 && o2 <= 0x9F) { d.k = "setcc"; d.cc = o2 & 15; d.sz = 1; d.e = modrm(); return fin(); }
    if (o2 === 0xA2) { d.k = "cpuid"; return fin(); }
    if (o2 === 0xC7) { d.e = modrm(); if (d.e.rx !== 6 || d.e.mod !== 3) throw new Unsupported(rip, op); d.k = "rdrand"; return fin(); }
    if (o2 === 0xAF) { d.k = "imul2"; d.e = modrm(); return fin(); }
    if (o2 === 0xB6 || o2 === 0xB7 || o2 === 0xBE || o2 === 0xBF) { d.k = o2 < 0xBE ? "movzx" : "movsx"; d.ssz = o2 & 1 ? 2 : 1; d.e = modrm(); return fin(); }
    throw new Unsupported(rip, 0x0F00 | o2);
  }
  throw new Unsupported(rip, op);
}

// ---------------------------------------------------------------- text (Intel syntax)
function regName(i, size, rex) {
  if (size === 8) return R64[i]; if (size === 4) return R32[i]; if (size === 2) return R16[i];
  return rex ? R8X[i] : (i < 8 ? R8H[i] : R8X[i]);
}
function memText(e, size) {
  const parts = [];
  if (e.riprel) parts.push("rip");
  if (e.base >= 0) parts.push(R64[e.base]);
  if (e.idx >= 0) parts.push(R64[e.idx] + (e.scale > 1 ? "*" + e.scale : ""));
  let s = parts.join("+");
  if (e.disp || !s) s += (e.disp < 0n ? "-" : s ? "+" : "") + "0x" + (e.disp < 0n ? -e.disp : e.disp).toString(16).toUpperCase();
  return (size ? ["", "byte ", "word ", "", "dword ", "", "", "", "qword "][size] : "") + "[" + s + "]";
}
function eText(d, size) { return d.e.mod === 3 ? regName(d.e.r, size, d.rex) : memText(d.e, size); }
function immText(v) { return hx(v); }
function text(d) {
  const sz = d.sz, G = () => regName(d.e.reg, sz, d.rex), E = (s = sz) => eText(d, s);
  const rp = d.rep === 0xF3 ? "rep " : "";
  switch (d.k) {
    case "alu": return `${ALU[d.alu]} ${d.dir ? G() + ", " + E() : E() + ", " + G()}`;
    case "alui": return `${ALU[d.alu]} ${E()}, ${immText(d.imm)}`;
    case "push": return `push ${regName(d.r, d.sz, 1)}`;
    case "pop": return `pop ${regName(d.r, d.sz, 1)}`;
    case "pushi": return `push ${immText(d.imm)}`;
    case "pushm": return `push ${E(8)}`;
    case "popm": return `pop ${E(8)}`;
    case "movsxd": return `movsxd ${G()}, ${E(4)}`;
    case "imul3": return `imul ${G()}, ${E()}, ${d.imm}`;
    case "imul2": return `imul ${G()}, ${E()}`;
    case "jcc": return `j${CC[d.cc]} ${hx(d.t)}`;
    case "cmov": return `cmov${CC[d.cc]} ${G()}, ${E()}`;
    case "setcc": return `set${CC[d.cc]} ${E(1)}`;
    case "rdrand": return `rdrand ${E()}`;
    case "test": return `test ${E()}, ${G()}`;
    case "testi": return `test ${E()}, ${immText(d.imm)}`;
    case "xchg": return `xchg ${E()}, ${G()}`;
    case "xchga": return `xchg ${regName(d.r, sz, d.rex)}, ${regName(0, sz, d.rex)}`;
    case "mov": return `mov ${d.dir ? G() + ", " + E() : E() + ", " + G()}`;
    case "movfs": return `mov ${E(2)}, ${SREG[d.e.rx] || "?"}`;
    case "movts": return `mov ${SREG[d.e.rx] || "?"}, ${E(2)}`;
    case "movri": return `mov ${regName(d.r, sz, d.rex)}, ${immText(d.imm)}`;
    case "movmi": return `mov ${E()}, ${immText(d.imm)}`;
    case "movzx": case "movsx": return `${d.k} ${G()}, ${E(d.ssz)}`;
    case "lea": return `lea ${G()}, ${memText(d.e, 0)}`;
    case "nop": return "nop"; case "pause": return "pause";
    case "cbw": return { 2: "cbw", 4: "cwde", 8: "cdqe" }[sz];
    case "cwd": return { 2: "cwd", 4: "cdq", 8: "cqo" }[sz];
    case "pushf": return "pushfq"; case "popf": return "popfq";
    case "movs": case "stos": case "lods": return rp + d.k + { 1: "b", 2: "w", 4: "d", 8: "q" }[sz];
    case "shift": return `${SHIFT[d.sh]} ${E()}, ${d.cnt < 0 ? "cl" : d.cnt}`;
    case "ret": return d.pop ? `ret ${d.pop}` : "ret";
    case "int": return d.v === 3 ? "int3" : `int ${hx(d.v)}`;
    case "iret": return sz === 8 ? "iretq" : "iret";
    case "call": return `call ${hx(d.t)}`;
    case "jmp": return `jmp ${hx(d.t)}`;
    case "callm": return `call ${E(8)}`;
    case "jmpm": return `jmp ${E(8)}`;
    case "in": return `in ${regName(0, sz, 1)}, ${d.port < 0 ? "dx" : hx(d.port)}`;
    case "out": return `out ${d.port < 0 ? "dx" : hx(d.port)}, ${regName(0, sz, 1)}`;
    case "hlt": case "cmc": case "clc": case "stc": case "cli": case "sti": case "cld": case "std": case "wrmsr": case "rdmsr": case "rdtsc": case "cpuid": return d.k;
    case "not": case "neg": case "mul": case "div": case "idiv": return `${d.k} ${E()}`;
    case "imul1": return `imul ${E()}`;
    case "inc": case "dec": return `${d.k} ${E()}`;
    case "ltr": return `ltr ${E(2)}`;
    case "lgdt": case "lidt": return `${d.k} ${memText(d.e, 0)}`;
    case "movfcr": return `mov ${R64[d.r]}, cr${d.cr}`;
    case "movtcr": return `mov cr${d.cr}, ${R64[d.r]}`;
  }
  return d.k;
}

// ---------------------------------------------------------------- the machine
class Machine {
  // o: {low: Uint8Array (memory from 0), code: Uint8Array, base, entry, haltAt,
  //     ops: Float64Array/array of opcode start addresses (sorted), user: Uint8Array (1 = the program's own),
  //     kinds: Uint8Array (opcode byte per op), input: Uint8Array, timer, recover, endOp,
  //     record: {rows, perOp, lib}, lockstep: n}
  constructor(o) {
    this.o = o;
    this.chunks = new Map();
    this.load(0, o.low);
    this.load(o.base, o.code);
    this.r = new Array(16).fill(0n);
    this.rip = o.entry;
    this.rflags = 0x2;
    this.cr = { 0: 0x80000011n, 2: 0n, 3: 0x1000n, 4: 0x20n, 8: 0n };
    this.msr = new Map([[0xC0000080, 0x500n]]);
    this.gdtr = { base: BigInt(o.gdt || 0), limit: o.gdtLimit || 0 };
    this.idtr = { base: 0n, limit: 0 };
    this.tr = 0;
    this.seg = [0, 0x08, 0, 0, 0, 0];
    this.tlb = new Map();
    this.cache = new Map();
    this.cachePages = new Map();
    this.ports = new Map([[0x21, 0xFF], [0xA1, 0xFF]]);
    this.lcr = 0; this.scratch = 0; this.pciAddr = 0; this.crtcIdx = 0; this.crtc = new Map(); this.cmosIdx = 0;
    this.input = o.input || new Uint8Array(0); this.inPos = 0; this.eof = false;
    this.out = [];
    this.timer = o.timer || 0; this.nextTick = this.timer;
    this.opIndex = new Map();
    for (let i = 0; i < o.ops.length; i++) this.opIndex.set(o.ops[i], i);
    this.opCount = 0; this.curOp = -1; this.icount = 0; this.ownIcount = 0; this.startup = -1;
    this.why = ""; this.done = false; this.pending = null;
    this.irqs = []; this.irqCount = 0;
    this.stops = []; this.stopCount = 0; this.stopBases = [];
    this.wild = 0;                              // instructions run since the last opcode boundary
    this.kindIcount = new Float64Array(256);   // instructions per opcode kind
    // recording
    this.rec = o.record || null;
    this.rows = new Map(); this.row = null; this.rowCount = 0;
    this.lock = o.lockstep ? [] : null;
    this.memlog = null;
  }

  // ---- physical memory: 64 KB chunks made on first write
  chunk(p, make) {
    const k = Math.floor(p / CHUNK);
    let c = this.chunks.get(k);
    if (!c && make) { c = { u8: new Uint8Array(CHUNK) }; c.dv = new DataView(c.u8.buffer); this.chunks.set(k, c); }
    return c;
  }
  load(at, bytes) { for (let i = 0; i < bytes.length; i += 4096) { const n = Math.min(4096, bytes.length - i); for (let j = 0; j < n; j++) this.pw8(at + i + j, bytes[i + j]); } }
  pr8(p) { const c = this.chunk(p, false); return c ? c.u8[p % CHUNK] : 0; }
  pw8(p, v) { this.chunk(p, true).u8[p % CHUNK] = v & 0xFF; }
  prd(p, size) {
    const c = this.chunk(p, false), o = p % CHUNK;
    if (!c) return 0n;
    if (size === 8) return c.dv.getBigUint64(o, true);
    if (size === 4) return BigInt(c.dv.getUint32(o, true));
    if (size === 2) return BigInt(c.dv.getUint16(o, true));
    return BigInt(c.u8[o]);
  }
  pwr(p, size, v) {
    const c = this.chunk(p, true), o = p % CHUNK;
    if (size === 8) c.dv.setBigUint64(o, v & M64, true);
    else if (size === 4) c.dv.setUint32(o, Number(v & 0xFFFFFFFFn), true);
    else if (size === 2) c.dv.setUint16(o, Number(v & 0xFFFFn), true);
    else c.u8[o] = Number(v & 0xFFn);
  }

  // ---- paging: the 4-level walk, with a TLB of 4 KB pages
  canon(a) {
    const hi = a >> 47n;
    if (hi !== 0n && hi !== 0x1FFFFn) throw new Fault(13, 0n, null, `address ${hx(a)} is not canonical`);
    return Number(a & 0xFFFFFFFFFFFFn);
  }
  xlate(lin, write, full) {
    const vp = Math.floor(lin / 4096);
    const t = this.tlb.get(vp);
    if (t !== undefined && (!write || t.d)) return t.p + lin % 4096;
    return this.walk(lin, write, full, vp) + lin % 4096;
  }
  walk(lin, write, full, vp) {
    let phys;
    if (!(this.cr[0] & 0x80000000n)) phys = vp * 4096;
    else {
      let table = Number(this.cr[3] & 0x000FFFFFFFFFF000n);
      for (const shift of [39, 30, 21, 12]) {
        const idx = Math.floor(lin / 2 ** shift) % 512, ea = table + idx * 8;
        const c = ea < RAM ? this.chunk(ea, false) : null;
        let lo = c ? c.dv.getUint32(ea % CHUNK, true) : 0;
        const hi = c ? c.dv.getUint32(ea % CHUNK + 4, true) : 0;
        if (!(lo & 1)) { this.cr[2] = full; throw new Fault(14, write ? 2n : 0n, full, `page not present (${["PML4", "PDPT", "PD", "PT"][(39 - shift) / 9]}[${idx}])`); }
        const leaf = shift === 12 || (shift !== 39 && (lo & 0x80));
        const nlo = lo | 0x20 | (leaf && write ? 0x40 : 0);           // the CPU sets Accessed, and Dirty on a write
        if (nlo !== lo && c) { c.dv.setUint32(ea % CHUNK, nlo >>> 0, true); lo = nlo; }
        const addr = (hi & 0xFFFFF) * 4294967296 + ((lo & 0xFFFFF000) >>> 0);
        if (leaf) { const size = 2 ** shift; phys = addr - addr % size + (Math.floor(lin / 4096) * 4096) % size; break; }
        table = addr;
      }
    }
    if (phys >= RAM) { this.cr[2] = full; throw new Fault(14, write ? 2n : 0n, full, `address ${hx(full)} is past the machine's ${RAM >> 20} MB of RAM`); }
    this.tlb.set(vp, { p: phys, d: !!write });
    return phys;
  }
  rd(a, size) {
    a &= M64;
    const lin = this.canon(a);
    let v;
    if (lin % 4096 + size <= 4096) v = this.prd(this.xlate(lin, false, a), size);
    else { v = 0n; for (let i = size - 1; i >= 0; i--) v = (v << 8n) | BigInt(this.pr8(this.xlate(this.canon((a + BigInt(i)) & M64), false, a + BigInt(i)))); }
    if (this.memlog && this.memlog.length < 16) this.memlog.push(["r", a, size, v]);
    return v;
  }
  wr(a, size, v) {
    a &= M64; v &= MASK[size];
    const lin = this.canon(a);
    if (lin % 4096 + size <= 4096) { const p = this.xlate(lin, true, a); this.pwr(p, size, v); this.touched(lin, size); }
    else {
      const ps = [];
      for (let i = 0; i < size; i++) ps.push(this.xlate(this.canon((a + BigInt(i)) & M64), true, a + BigInt(i)));   // all pages first: a fault writes nothing
      for (let i = 0; i < size; i++) { this.pw8(ps[i], Number((v >> BigInt(8 * i)) & 0xFFn)); }
      this.touched(lin, size);
    }
    if (this.memlog && this.memlog.length < 16) this.memlog.push(["w", a, size, v]);
  }
  touched(lin, size) {                   // code changed under the decode cache: forget those decodes
    if (!this.cachePages.size) return;
    for (let pg = Math.floor(lin / 4096); pg <= Math.floor((lin + size - 1) / 4096); pg++) {
      const s = this.cachePages.get(pg);
      if (s) { for (const x of s) this.cache.delete(x); this.cachePages.delete(pg); }
    }
  }
  fetch8(lin) { return this.pr8(this.xlate(this.canon(BigInt(lin)), false, BigInt(lin))); }

  // ---- registers
  getR(i, size, rex) {
    const v = this.r[i];
    if (size === 8) return v;
    if (size === 1 && !rex && i >= 4 && i < 8) return (this.r[i - 4] >> 8n) & 0xFFn;
    return v & MASK[size];
  }
  setR(i, size, v, rex) {
    v &= MASK[size];
    if (size === 8 || size === 4) this.r[i] = v;
    else if (size === 1 && !rex && i >= 4 && i < 8) this.r[i - 4] = (this.r[i - 4] & ~0xFF00n) | (v << 8n);
    else this.r[i] = (this.r[i] & ~MASK[size]) | v;
  }
  ea(d) {
    const e = d.e;
    let a = e.disp;
    if (e.riprel) a += BigInt(d.end);
    if (e.base >= 0) a += this.r[e.base];
    if (e.idx >= 0) a += this.r[e.idx] * BigInt(e.scale);
    return a & M64;
  }
  getE(d, size = d.sz) { return d.e.mod === 3 ? this.getR(d.e.r, size, d.rex) : this.rd(this.ea(d), size); }
  setE(d, v, size = d.sz) { if (d.e.mod === 3) this.setR(d.e.r, size, v, d.rex); else this.wr(this.ea(d), size, v); }
  push(v, size = 8) { const sp = (this.r[4] - BigInt(size)) & M64; this.wr(sp, size, v); this.r[4] = sp; }
  pop(size = 8) { const v = this.rd(this.r[4], size); this.r[4] = (this.r[4] + BigInt(size)) & M64; return v; }

  // ---- flags
  szp(r, size) {
    let f = this.rflags & ~(ZF | SF | PF);
    if (r === 0n) f |= ZF;
    if (r & SIGN[size]) f |= SF;
    if (PARITY[Number(r & 0xFFn)]) f |= PF;
    this.rflags = f;
  }
  setf(bit, on) { this.rflags = on ? this.rflags | bit : this.rflags & ~bit; }
  alu(op, a, b, size) {
    const m = MASK[size], sb = SIGN[size];
    let r;
    if (op === 0 || op === 2) {
      const c = op === 2 && (this.rflags & CF) ? 1n : 0n;
      r = (a + b + c) & m;
      this.szp(r, size); this.setf(CF, a + b + c > m); this.setf(OF, !!((a ^ r) & (b ^ r) & sb)); this.setf(AF, !!((a ^ b ^ r) & 0x10n));
    } else if (op === 5 || op === 7 || op === 3) {
      const c = op === 3 && (this.rflags & CF) ? 1n : 0n;
      r = (a - b - c) & m;
      this.szp(r, size); this.setf(CF, a < b + c); this.setf(OF, !!((a ^ b) & (a ^ r) & sb)); this.setf(AF, !!((a ^ b ^ r) & 0x10n));
    } else {
      r = op === 1 ? a | b : op === 4 ? a & b : a ^ b;
      this.szp(r, size); this.rflags &= ~(CF | OF | AF);
    }
    return op === 7 ? null : r;
  }
  cond(cc) {
    const f = this.rflags, c = !!(f & CF), z = !!(f & ZF), s = !!(f & SF), o = !!(f & OF), p = !!(f & PF);
    let t;
    switch (cc >> 1) {
      case 0: t = o; break; case 1: t = c; break; case 2: t = z; break; case 3: t = c || z; break;
      case 4: t = s; break; case 5: t = p; break; case 6: t = s !== o; break; default: t = z || s !== o;
    }
    return cc & 1 ? !t : t;
  }

  // ---- devices (as CATG64.py's Emulator does them)
  portIn(port, size) {
    port &= 0xFFFF;
    if (port === 0x3FD) { if (this.eof) throw new Halt("input exhausted"); return 0x61; }
    if (port === 0x3F8 && !(this.lcr & 0x80)) {
      if (this.inPos >= this.input.length) { this.eof = true; return 0; }
      return this.input[this.inPos++];
    }
    if (port === 0x3FF) return this.scratch;
    if (port === 0x3FB) return this.lcr;
    if (port === 0x64) return 0;
    if (port === 0xCFC) { const v = this.pciAddr === 0x80000000 ? 0x12378086 : 0xFFFFFFFF; return size === 4 ? v >>> 0 : v & (2 ** (8 * size) - 1); }
    if (port === 0x3D5) return this.crtc.get(this.crtcIdx) || 0;
    if (port === 0x71) return this.cmos(this.cmosIdx);
    if (this.ports.has(port)) return this.ports.get(port);
    return 2 ** (8 * size) - 1;
  }
  portOut(port, size, v) {
    port &= 0xFFFF; v = v % 2 ** (8 * size);
    if (port === 0x3F8 && !(this.lcr & 0x80)) { if (v !== 13) this.out.push(v & 0xFF); }
    else if (port === 0x3FB) this.lcr = v & 0xFF;
    else if (port === 0x3FF) this.scratch = v & 0xFF;
    else if (port === 0x21 || port === 0xA1) this.ports.set(port, v & 0xFF);
    else if (port === 0xCF8 && size === 4) this.pciAddr = v;
    else if (port === 0x3D4) { this.crtcIdx = v & 0xFF; if (size >= 2) this.crtc.set(this.crtcIdx, (v >> 8) & 0xFF); }
    else if (port === 0x3D5) this.crtc.set(this.crtcIdx, v & 0xFF);
    else if (port === 0x70) this.cmosIdx = v & 0x7F;
    else if (port === 0x64 && v === 0xFE) throw new Halt("reboot requested");
  }
  cmos(reg) {
    const t = new Date(), bcd = v => ((v / 10 | 0) << 4) | v % 10;
    return { 0: bcd(t.getUTCSeconds()), 2: bcd(t.getUTCMinutes()), 4: bcd(t.getUTCHours()), 7: bcd(t.getUTCDate()), 8: bcd(t.getUTCMonth() + 1),
             9: bcd(t.getUTCFullYear() % 100), 0x0A: 0x26, 0x0B: 0x02, 0x32: bcd(t.getUTCFullYear() / 100 | 0) }[reg] || 0;
  }

  // ---- interrupts, as the CPU delivers them in 64-bit mode (ring 0, no IST)
  handlerOf(vec) { try { return this.rd(0x101000n + BigInt(vec * 8), 8); } catch (e) { return 0n; } }
  deliver(vec, err, ret, kind) {
    const h = this.handlerOf(vec);
    this.irqCount++;
    if (this.irqs.length < 200) this.irqs.push({ g: this.opCount - 1, vec, kind, at: this.rip, err: err === null ? null : Number(err), handler: h ? hx(h) : null, cr2: vec === 14 ? hx(this.cr[2]) : null, i: this.icount });
    if (this.row) this.row.irq = { vec, kind, handler: h ? hx(h) : null };
    if (vec < 32 && !h) {
      const why = `CATG64 EXCEPTION ${vec.toString(16).toUpperCase().padStart(2, "0")} at ${hx(this.rip)}` + (vec === 14 ? ` (CR2 ${hx(this.cr[2])})` : "") + " (no handler)";
      if (this.o.recover) throw new Halt(why);
      this.pending = why;                     // the runtime's default handler prints it and halts
    }
    if (vec * 16 + 15 > this.idtr.limit) throw new Halt(`triple fault: vector ${vec} is past the IDT's limit`);
    let lo, hi;
    try { lo = this.rd(this.idtr.base + BigInt(vec * 16), 8); hi = this.rd(this.idtr.base + BigInt(vec * 16 + 8), 8); }
    catch (e) { throw new Halt(`triple fault: the IDT could not be read`); }
    const attr = Number((lo >> 40n) & 0xFFn);
    if (!(attr & 0x80)) throw new Halt(`triple fault: IDT gate ${vec} is not present`);
    const off = (lo & 0xFFFFn) | (((lo >> 48n) & 0xFFFFn) << 16n) | ((hi & 0xFFFFFFFFn) << 32n);
    const old = this.r[4], fl = this.rflags;
    try {
      this.r[4] = old & ~15n;
      this.push(0x10n); this.push(old); this.push(BigInt(fl)); this.push(0x08n); this.push(BigInt(ret));
      if (ERRCODE.has(vec) && kind === "exception") this.push(err ?? 0n);
    } catch (e) { this.r[4] = old; throw new Halt(`triple fault: the stack could not take the interrupt frame`); }
    if ((attr & 0xF) === 0xE) this.rflags &= ~IF;
    this.rflags &= ~TF;
    this.rip = Number(off);
    if (this.dbg) this.histPush({ a: ret, irq: vec, kind, g: this.opCount - 1, r: this.r.slice(), f: this.rflags, to: this.rip });
  }

  // ---- running
  boundary(oi) {
    if (this.timer && this.opCount >= this.nextTick) {
      this.nextTick = this.opCount + this.timer;
      if ((this.rflags & IF) && !(this.ports.get(0x21) & 1)) { this.deliver(32, null, this.rip, "hardware"); return true; }
    }
    if (this.startup < 0) this.startup = this.icount;
    this.opCount++; this.curOp = oi; this.wild = 0;
    if (this.dbg) this.dbg.opStart = [this.r[3], this.r[4]];
    if (this.lock && this.lock.length < this.o.lockstep) this.lock.push([this.rip, hx(this.r[3]), hx(this.r[4])]);
    const R = this.rec;
    this.row = null;
    if (R && this.rowCount < R.rows && (R.lib || this.o.user[oi])) {
      this.row = { g: this.opCount - 1, pc: this.rip, before: this.regs(), ins: [], more: 0 };
      this.rows.set(this.row.g, this.row); this.rowCount++;
    }
    return false;
  }
  regs() { return this.r.map(v => hx(v)).concat(hx(this.rflags)); }
  step() {
    const rip = this.rip;
    this.instStart = rip;                    // a faulting instruction restarts here
    const oi = this.opIndex.get(rip);
    if (oi !== undefined && this.boundary(oi)) return;
    const d = this.decodeAt(rip);
    const row = this.row;
    let before = null, fl = 0;
    if (row) {
      if (row.ins.length < this.rec.perOp) { before = this.r.slice(); fl = this.rflags; this.memlog = []; }
      else row.more++;
    }
    if (this.dbg && !this.memlog) this.memlog = [];
    this.icount++;
    if (this.curOp >= 0) {
      this.kindIcount[this.o.kinds[this.curOp]]++;
      if (this.o.user[this.curOp]) this.ownIcount++;
      if (++this.wild > 2_000_000 && this.o.recover) throw new Halt("ran 2,000,000 instructions without reaching an opcode: running through data");
    }
    try {
      this.exec(d);
    } finally {
      if (before) {
        const ch = [];
        for (let i = 0; i < 16; i++) if (this.r[i] !== before[i]) ch.push([i, hx(this.r[i])]);
        const rec = { a: rip, t: text(d), n: d.len };
        if (ch.length) rec.c = ch;
        if (this.rflags !== fl) rec.f = hx(this.rflags);
        if (this.memlog.length) rec.m = this.memlog.map(([w, a, s, v]) => [w, hx(a), s, hx(v)]);
        if (this.rip !== d.end && this.rip !== rip) rec.j = hx(this.rip);
        row.ins.push(rec);
      }
      if (this.dbg) this.histPush({ a: rip, d, g: this.opCount - 1, r: this.r.slice(), f: this.rflags, m: this.memlog, to: this.rip });
      this.memlog = null;
    }
  }
  decodeAt(rip) {
    let d = this.cache.get(rip);
    if (d === undefined) {
      try { d = decode(this, rip); }
      catch (e) {
        if (e instanceof Unsupported) {
          const bytes = []; for (let i = 0; i < 4; i++) { try { bytes.push(this.fetch8(rip + i).toString(16).padStart(2, "0")); } catch (x) { break; } }
          throw new Halt(`an instruction this interpreter does not run, at ${hx(rip)} (bytes ${bytes.join(" ")})`);
        }
        throw e;
      }
      this.cache.set(rip, d);
      for (const pg of new Set([Math.floor(rip / 4096), Math.floor((rip + d.len - 1) / 4096)])) {
        let s = this.cachePages.get(pg); if (!s) this.cachePages.set(pg, s = new Set()); s.add(rip);
      }
    }
    return d;
  }
  exec(d) {
    const sz = d.sz;
    this.rip = d.end;
    switch (d.k) {
      case "alu": {
        if (d.dir) { const r = this.alu(d.alu, this.getR(d.e.reg, sz, d.rex), this.getE(d), sz); if (r !== null) this.setR(d.e.reg, sz, r, d.rex); }
        else { const r = this.alu(d.alu, this.getE(d), this.getR(d.e.reg, sz, d.rex), sz); if (r !== null) this.setE(d, r); }
        return;
      }
      case "alui": { const r = this.alu(d.alu, this.getE(d), d.imm & MASK[sz], sz); if (r !== null) this.setE(d, r); return; }
      case "test": this.alu(4, this.getE(d), this.getR(d.e.reg, sz, d.rex), sz); return;
      case "testi": this.alu(4, this.getE(d), d.imm & MASK[sz], sz); return;
      case "mov": if (d.dir) this.setR(d.e.reg, sz, this.getE(d), d.rex); else this.setE(d, this.getR(d.e.reg, sz, d.rex)); return;
      case "movri": this.setR(d.r, sz, d.imm, d.rex); return;
      case "movmi": this.setE(d, d.imm); return;
      case "movzx": this.setR(d.e.reg, sz, this.getE(d, d.ssz), d.rex); return;
      case "movsx": this.setR(d.e.reg, sz, sx(this.getE(d, d.ssz), d.ssz) & MASK[sz], d.rex); return;
      case "movsxd": this.setR(d.e.reg, 8, sx(this.getE(d, 4), 4) & M64, d.rex); return;
      case "lea": this.setR(d.e.reg, sz, this.ea(d), d.rex); return;
      case "movts": { const v = Number(this.getE(d, 2)); if (d.e.rx < 6) this.seg[d.e.rx] = v; return; }
      case "movfs": this.setE(d, BigInt(this.seg[d.e.rx] || 0), 2); return;
      case "xchg": { const a = this.getE(d), b = this.getR(d.e.reg, sz, d.rex); this.setE(d, b); this.setR(d.e.reg, sz, a, d.rex); return; }
      case "xchga": { const a = this.getR(d.r, sz, d.rex), b = this.getR(0, sz, d.rex); this.setR(d.r, sz, b, d.rex); this.setR(0, sz, a, d.rex); return; }
      case "push": this.push(this.getR(d.r, sz, 1), sz); return;
      case "pop": { const v = this.pop(sz); this.setR(d.r, sz, v, 1); return; }
      case "pushi": this.push(d.imm); return;
      case "pushm": this.push(this.getE(d, 8)); return;
      case "popm": { const v = this.rd(this.r[4], 8); this.setE(d, v, 8); this.r[4] = (this.r[4] + 8n) & M64; return; }
      case "pushf": this.push(BigInt(this.rflags)); return;
      case "popf": { const v = Number(this.pop() & 0xFFFFFn); this.rflags = (v & 0x3F7FD5) | 0x2; return; }
      case "nop": case "pause": return;
      case "cbw": { const h = sz / 2; this.setR(0, sz, sx(this.getR(0, h, 1), h) & MASK[sz], 1); return; }
      case "cwd": this.setR(2, sz, this.getR(0, sz, 1) & SIGN[sz] ? MASK[sz] : 0n, 1); return;
      case "imul2": case "imul3": {
        const a = sx(this.getE(d), sz), b = d.k === "imul2" ? sx(this.getR(d.e.reg, sz, d.rex), sz) : d.imm;
        const full = a * b, r = full & MASK[sz];
        this.setR(d.e.reg, sz, r, d.rex);
        const over = sx(r, sz) !== full; this.setf(CF, over); this.setf(OF, over);
        return;
      }
      case "jcc": if (this.cond(d.cc)) this.jump(d.t); return;
      case "setcc": this.setE(d, this.cond(d.cc) ? 1n : 0n, 1); return;
      // no hardware random here, as in the Python emulator: return 0 with CF clear,
      // which is how lib/crypto.aa is told to fall back to its own entropy pool
      case "rdrand": this.setE(d, 0n, sz); this.f &= ~CF; return;
      case "cmov": { const v = this.getE(d); if (this.cond(d.cc)) this.setR(d.e.reg, sz, v, d.rex); else if (sz === 4) this.setR(d.e.reg, 4, this.getR(d.e.reg, 4, d.rex), d.rex); return; }
      case "jmp": this.jump(d.t); return;
      case "jmpm": this.jump(this.getE(d, 8)); return;
      case "call": this.push(BigInt(d.end)); this.jump(d.t); return;
      case "callm": { const t = this.getE(d, 8); this.push(BigInt(d.end)); this.jump(t); return; }
      case "ret": { const t = this.pop(); if (d.pop) this.r[4] = (this.r[4] + BigInt(d.pop)) & M64; this.jump(t); return; }
      case "shift": return this.shift(d);
      case "not": this.setE(d, ~this.getE(d) & MASK[sz]); return;
      case "neg": { const a = this.getE(d), r = this.alu(5, 0n, a, sz); this.setf(CF, a !== 0n); this.setE(d, r); return; }
      case "inc": case "dec": { const c = this.rflags & CF, r = this.alu(d.k === "inc" ? 0 : 5, this.getE(d), 1n, sz); this.rflags = (this.rflags & ~CF) | c; this.setE(d, r); return; }
      case "mul": case "imul1": return this.mul(d);
      case "div": case "idiv": return this.div(d);
      case "movs": case "stos": case "lods": return this.string(d);
      case "in": {
        const port = d.port < 0 ? Number(this.r[2] & 0xFFFFn) : d.port;
        const v = this.portIn(port, sz);
        this.setR(0, sz, BigInt(v), 1);
        if (this.row) (this.row.io ??= []).push(["in", port, sz, v]);
        return;
      }
      case "out": {
        const port = d.port < 0 ? Number(this.r[2] & 0xFFFFn) : d.port, v = Number(this.getR(0, sz, 1));
        if (this.row) (this.row.io ??= []).push(["out", port, sz, v]);
        this.portOut(port, sz, v);
        return;
      }
      case "cli": this.rflags &= ~IF; return;
      case "sti": this.rflags |= IF; return;
      case "cld": this.rflags &= ~DF; return;
      case "std": this.rflags |= DF; return;
      case "clc": this.rflags &= ~CF; return;
      case "stc": this.rflags |= CF; return;
      case "cmc": this.rflags ^= CF; return;
      case "hlt": return this.hlt(d);
      case "int": this.deliver(d.v, null, d.end, "software"); return;
      case "iret": {
        const rip = this.pop(), cs = this.pop(), fl = this.pop(), sp = this.pop(), ss = this.pop();
        this.rflags = (Number(fl & 0x3FFFFFn) & 0x3F7FD5) | 0x2; this.r[4] = sp; this.seg[1] = Number(cs & 0xFFFFn); this.seg[2] = Number(ss & 0xFFFFn);
        this.jump(rip);
        return;
      }
      case "lgdt": case "lidt": {
        const a = this.ea(d), lim = Number(this.rd(a, 2)), base = this.rd((a + 2n) & M64, 8);
        if (d.k === "lgdt") this.gdtr = { base, limit: lim }; else this.idtr = { base, limit: lim };
        return;
      }
      case "ltr": {
        const sel = Number(this.getE(d, 2)) & 0xFFF8;
        const a = this.gdtr.base + BigInt(sel + 5);
        this.wr(a, 1, this.rd(a, 1) | 2n);                // the CPU marks the TSS busy
        this.tr = sel;
        return;
      }
      case "movfcr": this.r[d.r] = this.cr[d.cr] ?? 0n; return;
      case "movtcr": {
        if (!(d.cr in this.cr)) throw new Fault(6, null, null, `no control register cr${d.cr}`);
        this.cr[d.cr] = this.r[d.r];
        if (d.cr === 0 || d.cr === 3 || d.cr === 4) this.tlb.clear();
        return;
      }
      case "rdmsr": {
        const m = Number(this.r[1] & 0xFFFFFFFFn);
        const v = m === 0x10 ? BigInt(this.opCount * 7 + 1000) : this.msr.get(m) ?? 0n;
        this.r[0] = v & 0xFFFFFFFFn; this.r[2] = (v >> 32n) & 0xFFFFFFFFn;
        return;
      }
      case "wrmsr": this.msr.set(Number(this.r[1] & 0xFFFFFFFFn), ((this.r[2] & 0xFFFFFFFFn) << 32n) | (this.r[0] & 0xFFFFFFFFn)); return;
      case "rdtsc": { const v = BigInt(this.opCount * 7 + 1000); this.r[0] = v & 0xFFFFFFFFn; this.r[2] = v >> 32n; return; }
      case "cpuid": {
        const leaf = Number(this.r[0] & 0xFFFFFFFFn);
        const le = s => BigInt(s.charCodeAt(0) | s.charCodeAt(1) << 8 | s.charCodeAt(2) << 16) | BigInt(s.charCodeAt(3)) << 24n;
        if (leaf === 0) { this.r[0] = 1n; this.r[3] = le("CATG"); this.r[1] = le("uCPU"); this.r[2] = le("64Em"); }
        else { this.r[0] = 0n; this.r[3] = 0n; this.r[1] = 0n; this.r[2] = 0n; }
        return;
      }
    }
    throw new Halt(`instruction kind ${d.k} at ${hx(d.rip)} is decoded but not run`);
  }
  jump(t) {
    t &= M64;
    this.canon(t);                                  // a non-canonical target faults (#GP)
    this.rip = Number(t);
  }
  shift(d) {
    const sz = d.sz, bits = BigInt(BITS[sz]), m = MASK[sz];
    let n = d.cnt < 0 ? Number(this.r[1] & 0xFFn) : d.cnt;
    n &= sz === 8 ? 63 : 31;
    if (!n) return;
    const a = this.getE(d), c = BigInt(n);
    let r, cf;
    switch (d.sh) {
      case 4: case 6: r = (a << c) & m; cf = c <= bits ? (a >> (bits - c)) & 1n : 0n; this.setf(OF, n === 1 ? !!(r & SIGN[sz]) !== !!cf : false); break;
      case 5: r = a >> c; cf = (a >> (c - 1n)) & 1n; this.setf(OF, n === 1 ? !!(a & SIGN[sz]) : false); break;
      case 7: { const s = sx(a, sz); r = (s >> c) & m; cf = (s >> (c - 1n)) & 1n; this.setf(OF, false); break; }
      case 0: { const k = c % bits; r = ((a << k) | (a >> (bits - k))) & m; cf = r & 1n; this.setE(d, r); this.setf(CF, !!cf); return; }
      case 1: { const k = c % bits; r = ((a >> k) | (a << (bits - k))) & m; cf = (r >> (bits - 1n)) & 1n; this.setE(d, r); this.setf(CF, !!cf); return; }
      default: throw new Halt(`${SHIFT[d.sh]} is not run by this interpreter`);
    }
    this.setE(d, r);
    this.szp(r, sz); this.setf(CF, !!cf);
  }
  mul(d) {
    const sz = d.sz, src = this.getE(d), bits = BigInt(BITS[sz]);
    let full, over;
    if (d.k === "mul") { full = this.getR(0, sz, 1) * src; over = (full >> bits) !== 0n; }
    else { full = sx(this.getR(0, sz, 1), sz) * sx(src, sz); over = sx(full & MASK[sz], sz) !== full; full &= (1n << (2n * bits)) - 1n; }
    if (sz === 1) this.setR(0, 2, full, 1);
    else { this.setR(0, sz, full & MASK[sz], 1); this.setR(2, sz, (full >> bits) & MASK[sz], 1); }
    this.setf(CF, over); this.setf(OF, over);
  }
  div(d) {
    const sz = d.sz, src = this.getE(d), bits = BigInt(BITS[sz]);
    const hi = sz === 1 ? (this.getR(0, 2, 1) >> 8n) : this.getR(2, sz, 1), lo = sz === 1 ? this.getR(0, 1, 1) : this.getR(0, sz, 1);
    if (src === 0n) throw new Fault(0, null, null, "divide by zero");
    let q, r;
    if (d.k === "div") {
      const n = (hi << bits) | lo; q = n / src; r = n % src;
      if (q > MASK[sz]) throw new Fault(0, null, null, "quotient too big");
    } else {
      const n = BigInt.asIntN(2 * BITS[sz], (hi << bits) | lo), s = sx(src, sz);
      q = n / s; r = n % s;
      if (q !== sx(q & MASK[sz], sz)) throw new Fault(0, null, null, "quotient too big");
      q &= MASK[sz]; r &= MASK[sz];
    }
    if (sz === 1) this.setR(0, 2, (r << 8n) | q, 1);
    else { this.setR(0, sz, q, 1); this.setR(2, sz, r, 1); }
  }
  string(d) {
    const sz = d.sz, step = BigInt(this.rflags & DF ? -sz : sz), rep = d.rep === 0xF3 || d.rep === 0xF2;
    const one = () => {
      if (d.k === "movs") { const v = this.rd(this.r[6], sz); this.wr(this.r[7], sz, v); this.r[6] = (this.r[6] + step) & M64; this.r[7] = (this.r[7] + step) & M64; }
      else if (d.k === "stos") { this.wr(this.r[7], sz, this.getR(0, sz, 1)); this.r[7] = (this.r[7] + step) & M64; }
      else { this.setR(0, sz, this.rd(this.r[6], sz), 1); this.r[6] = (this.r[6] + step) & M64; }
    };
    if (!rep) { one(); return; }
    const log = this.memlog; this.memlog = null;
    const n0 = this.r[1], di0 = this.r[7], si0 = this.r[6];
    try {
      while (this.r[1] !== 0n) { one(); this.r[1] = (this.r[1] - 1n) & M64; }
    } catch (e) { this.rip = d.rip; throw e; }        // a fault mid-way: RCX/RSI/RDI say how far it got; it runs again
    finally {
      this.memlog = log;
      if (log && n0) log.push([d.k === "lods" ? "r" : "w", d.k === "lods" ? si0 : di0, Number(n0 * BigInt(sz) > 1048576n ? 1048576n : n0 * BigInt(sz)), "rep"]);
    }
  }
  hlt(d) {
    if (this.rflags & IF) {
      if (this.timer && !(this.ports.get(0x21) & 1)) { this.opCount = Math.max(this.opCount, this.nextTick); return; }
      throw new Halt("WAIT with no interrupt that can wake it (use --timer N and enable IRQ0)");
    }
    if (this.pending) throw new Halt(this.pending);
    if (d.rip >= this.o.haltAt && d.rip < this.o.haltAt + 4) throw new Halt("program returned");
    throw new Halt("halted");
  }

  // run until the program ends, or for `slice` instructions (then come back: more to do)
  run(slice = Infinity) {
    const maxOps = this.o.maxOps || Infinity;
    for (let n = 0; n < slice; n++) if (this.done || this.tick(maxOps)) return true;
    return false;
  }
  tick(maxOps = this.o.maxOps || Infinity) {   // one instruction (or one interrupt taken), faults delivered; true at the end
    if (this.done) return true;
    if (this.opCount >= maxOps) { this.finish(`step limit ${maxOps.toLocaleString("en-US")} reached`); return true; }
    try { this.step(); }
    catch (e) {
      if (e instanceof Fault) {
        this.rip = this.instStart;
        try { this.deliver(e.vec, e.err, this.instStart, "exception"); }
        catch (h) { if (h instanceof Halt) { if (this.stopped(h.why)) return true; } else throw h; }
      } else if (e instanceof Halt) { if (this.stopped(e.why)) return true; }
      else throw e;
    }
    return false;
  }
  stopped(why) {
    // safety off: log it and go on with the next codon, as the CATG64.py emulator does
    const ops = this.o.ops;
    const end = this.o.recover && (this.curOp >= ops.length - 1 || why === "input exhausted");   // a triple fault too: a real PC would reset
    if (!this.o.recover || end) { this.finish(why); return true; }
    this.stopCount++;
    if (this.o.bases && this.o.bases[this.curOp] >= 0) this.stopBases.push(this.o.bases[this.curOp]);
    if (this.stops.length < 40) this.stops.push({ g: this.opCount - 1, why, op: this.curOp, rip: hx(this.rip), regs: this.regs() });
    this.pending = null;
    this.rip = ops[this.curOp + 1];
    return false;
  }
  finish(why) { this.done = true; this.why = why; this.row = null; }

  state() {
    return {
      why: this.why, regs: this.regs(), rip: hx(this.rip), rflags: hx(this.rflags),
      cr: Object.fromEntries(Object.entries(this.cr).map(([k, v]) => [k, hx(v)])),
      efer: hx(this.msr.get(0xC0000080) ?? 0n), msrs: [...this.msr].map(([k, v]) => [hx(k), hx(v)]),
      gdtr: { base: hx(this.gdtr.base), limit: this.gdtr.limit }, idtr: { base: hx(this.idtr.base), limit: this.idtr.limit },
      tr: hx(this.tr), seg: this.seg.map(hx),
      icount: this.icount, own: this.ownIcount, startup: this.startup, ops: this.opCount,
      irqs: this.irqs, irqCount: this.irqCount, stops: this.stops, stopCount: this.stopCount,
      out: this.outText(),
      kinds: [...this.kindIcount].map((n, k) => [k, n]).filter(x => x[1]),
      memChunks: this.chunks.size,
    };
  }
  outText() { let s = ""; for (let i = 0; i < this.out.length; i += 8192) s += String.fromCharCode(...this.out.slice(i, i + 8192)); return s; }
}

// ---------------------------------------------------------------- debugging
// The playground's debugger pauses this machine between instructions.  The
// opcode-level emulator (pg.py) decides where opcode-level pauses are; this
// machine catches up to them (toOp), steps single instructions, and stops at
// x86 breakpoints: an address or an instruction kind, with a condition.

class DebugError extends Error {}
const XTOK = /\s*(?:(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)|('(?:\\.|[^'])')|(&&|\|\||<<|>>|==|!=|<=|>=|[-+*/%&|^~!<>()\[\]])|([A-Za-z_.$?@][\w.$?@]*))/y;
const XLEVELS = [["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", ">", "<=", ">="], ["<<", ">>"], ["+", "-"], ["*", "/", "%"]];
const XFLAGS = { CF: 0, PF: 2, AF: 4, ZF: 6, SF: 7, TF: 8, IF: 9, DF: 10, OF: 11 };
const XSIZES = { byte: 1, word: 2, dword: 4, qword: 8 };
const S64 = v => BigInt.asIntN(64, v);

// an expression over the x86 machine -> a function (machine) => BigInt (signed 64-bit)
function compileX(textIn, names) {
  const toks = []; XTOK.lastIndex = 0; const t = textIn.trim();
  let i = 0;
  while (i < t.length) {
    XTOK.lastIndex = i; const m = XTOK.exec(t);
    if (!m || XTOK.lastIndex === i) throw new DebugError(`cannot read "${t.slice(i)}" in "${t}"`);
    if (m[1]) toks.push(["n", BigInt(m[1].replace(/_/g, ""))]);
    else if (m[2]) { const b = m[2].slice(1, -1); toks.push(["n", BigInt(b.startsWith("\\") ? ({ n: 10, t: 9, r: 13, 0: 0, "\\": 92, "'": 39 })[b[1]] ?? b.charCodeAt(1) : b.charCodeAt(0))]); }
    else if (m[3]) toks.push(["o", m[3]]);
    else toks.push(["w", m[4]]);
    i = XTOK.lastIndex;
  }
  if (!toks.length) throw new DebugError("empty expression");
  let p = 0;
  const peek = () => toks[p] || [null, null], take = () => toks[p++] || [null, null];
  const expect = o => { const [k, v] = take(); if (k !== "o" || v !== o) throw new DebugError(`expected ${o} in "${t}"`); };
  const bin = (op, a, b) => {
    const f = { "+": (x, y) => x + y, "-": (x, y) => x - y, "*": (x, y) => x * y,
      "/": (x, y) => { if (!y) throw new DebugError("division by zero"); return x / y; }, "%": (x, y) => { if (!y) throw new DebugError("division by zero"); return x % y; },
      "&": (x, y) => x & y, "|": (x, y) => x | y, "^": (x, y) => x ^ y, "<<": (x, y) => x << (y & 63n), ">>": (x, y) => x >> (y & 63n),
      "==": (x, y) => BigInt(x === y), "!=": (x, y) => BigInt(x !== y), "<": (x, y) => BigInt(x < y), ">": (x, y) => BigInt(x > y),
      "<=": (x, y) => BigInt(x <= y), ">=": (x, y) => BigInt(x >= y) }[op];
    if (op === "&&") return m => BigInt(!!a(m) && !!b(m));
    if (op === "||") return m => BigInt(!!a(m) || !!b(m));
    return m => S64(f(a(m), b(m)));
  };
  const level = l => {
    if (l === XLEVELS.length) return unary();
    let left = level(l + 1);
    while (peek()[0] === "o" && XLEVELS[l].includes(peek()[1])) { const op = take()[1]; left = bin(op, left, level(l + 1)); }
    return left;
  };
  const unary = () => {
    const [k, v] = peek();
    if (k === "o" && "-!~+".includes(v)) {
      take(); const f = unary();
      return { "-": m => S64(-f(m)), "!": m => BigInt(!f(m)), "~": m => S64(~f(m)), "+": f }[v];
    }
    return atom();
  };
  const mem = n => {
    expect("["); const a = level(0); expect("]");
    return m => { const addr = a(m) & M64; let v; try { v = m.rd(addr, n); } catch (e) { throw new DebugError(`cannot read ${n} bytes at ${hx(addr)}`); } return n === 8 ? S64(v) : v; };
  };
  const atom = () => {
    const [k, v] = take();
    if (k === "n") return () => S64(v);
    if (k === "o" && v === "(") { const f = level(0); expect(")"); return f; }
    if (k === "o" && v === "[") { p--; return mem(8); }
    if (k === "w") {
      const u = v.toUpperCase(), r = R64.indexOf(v.toLowerCase());
      if (XSIZES[v.toLowerCase()] && peek()[0] === "o" && peek()[1] === "[") return mem(XSIZES[v.toLowerCase()]);
      if (r >= 0) return m => S64(m.r[r]);
      const r32 = R32.indexOf(v.toLowerCase());
      if (r32 >= 0) return m => m.r[r32] & 0xFFFFFFFFn;
      if (u === "RIP") return m => BigInt(m.rip);
      if (u === "RFLAGS") return m => BigInt(m.rflags);
      if (u in XFLAGS) return m => BigInt((m.rflags >> XFLAGS[u]) & 1);
      if (/^CR[02348]$/.test(u)) return m => S64(m.cr[+u[2]] ?? 0n);
      if (u === "ICOUNT") return m => BigInt(m.icount);
      if (u === "OPS") return m => BigInt(m.opCount);
      if (names.has(v)) { const a = BigInt(names.get(v)); return () => a; }
      throw new DebugError(`unknown name "${v}": use RAX … R15, EAX, RIP, RFLAGS, ZF, CR2, a label, [address]`);
    }
    throw new DebugError(`unexpected "${v}" in "${t}"`);
  };
  const f = level(0);
  if (p !== toks.length) throw new DebugError(`unexpected "${toks[p][1]}" in "${t}"`);
  return f;
}

Object.assign(Machine.prototype, {
  // n: instructions kept for looking back; syms: [[address, name], ...] sorted by address
  debugOn(n = 2000, syms = []) {
    this.dbg = { n, hist: new Array(n), hn: 0, hits: new Map(), bps: [], errors: [], opStart: null };
    this.syms = syms; this.symAddr = syms.map(s => s[0]);
    this.names = new Map(syms.map(([a, k]) => [k, a]));
  },
  histPush(e) { const D = this.dbg; D.hist[D.hn % D.n] = e; D.hn++; },
  nameOf(a) {
    const A = this.symAddr; if (!A || !A.length) return "";
    let lo = 0, hi = A.length - 1, j = -1;
    while (lo <= hi) { const mid = (lo + hi) >> 1; if (A[mid] <= a) { j = mid; lo = mid + 1; } else hi = mid - 1; }
    if (j < 0 || a - A[j] > 0x10000) return "";
    const [b, k] = this.syms[j], off = a - b;
    if (k === "isr_stubs" && off < 256 * 16) return `isr_stub_${off >> 4}` + (off & 15 ? `+${off & 15}` : "");
    return off ? `${k}+${off}` : k;
  },
  // x86 breakpoints: [{type: "x86addr", addr: "0x7C40" | "isr_common", cond, after, off} | {type: "x86ins", ins: "iretq", ...}]
  setBps(list) {
    const D = this.dbg; D.bps = []; D.errors = [];
    for (const b of list || []) {
      if (b.off) continue;
      const key = b.type === "x86addr" ? `x86addr:${b.addr}` : `x86ins:${b.ins}`;
      try {
        const e = { key, after: Math.max(1, +b.after || 1), cond: b.cond ? compileX(b.cond, this.names) : null };
        if (b.type === "x86addr") {
          const t = String(b.addr).trim();
          if (this.names.has(t)) e.addr = this.names.get(t);
          else if (/^isr_stub_\d+$/.test(t) && this.names.has("isr_stubs")) e.addr = this.names.get("isr_stubs") + 16 * +t.slice(9);
          else if (/^(0x[0-9a-f]+|\d+)$/i.test(t)) e.addr = Number(BigInt(t));
          else throw new DebugError(`not an address or a name: ${t}`);
        } else if (b.type === "x86ins") e.ins = String(b.ins).trim().toLowerCase();
        else continue;
        D.bps.push(e);
      } catch (err) { D.errors.push({ key, error: err.message || String(err) }); }
    }
  },
  mnemonic(rip) {
    try { const w = text(this.decodeAt(rip)).split(/\s+/); return /^(rep|repe|repne|repz|repnz|lock)$/.test(w[0]) ? [w[0], w[1]] : [w[0]]; }
    catch (e) { return []; }
  },
  bpHit() {                                   // before the instruction at RIP: an x86 breakpoint here?
    const D = this.dbg;
    for (const b of D.bps) {
      if (b.addr !== undefined ? this.rip !== b.addr : !this.mnemonic(this.rip).includes(b.ins)) continue;
      if (b.cond) { try { if (!b.cond(this)) continue; } catch (e) { continue; } }
      const n = (D.hits.get(b.key) || 0) + 1; D.hits.set(b.key, n);
      if (n >= b.after) return { why: b.addr !== undefined ? `x86 breakpoint at ${this.nameOf(b.addr) || hx(b.addr)}` : `x86 breakpoint on ${b.ins}`, key: b.key };
    }
    return null;
  },
  timerDue() { return this.timer && this.opCount >= this.nextTick && (this.rflags & IF) && !(this.ports.get(0x21) & 1); },
  // where the opcode-level emulator is when this machine is here:
  //   "boundary": about to start an opcode (the emulator: paused before it, after opCount opcodes)
  //   "op": inside the opcode it last started (the emulator: paused before that one)
  //   "outside": elsewhere, e.g. the runtime's interrupt code (the emulator: before its next opcode)
  where() {
    if (this.opIndex.has(this.rip)) return "boundary";
    const ops = this.o.ops, k = this.curOp;
    if (k >= 0 && this.rip > ops[k] && (k + 1 >= ops.length || this.rip < ops[k + 1])) return "op";
    return "outside";
  },
  pos() { return this.where() === "op" ? this.opCount - 1 : this.opCount; },
  // one debugger command, run in slices: true when it has finished (paused or the program ended)
  //   kind "to": run until about to start opcode g (bps: stop at x86 breakpoints on the way)
  //   kind "si": one instruction (over: a call or int runs until it returns)
  command(c) {
    this.cmd = { ...c, first: true, result: null };
    if (c.kind === "si" && c.over) {
      let d = null; try { d = this.decodeAt(this.rip); } catch (e) {}
      if (d && !this.opIndex.has(this.rip) && (d.k === "call" || d.k === "callm" || d.k === "int")) { this.cmd.end = d.end; this.cmd.rsp0 = this.r[4]; }
    }
  },
  more(slice = 200000) {
    const c = this.cmd;
    for (let n = 0; n < slice; n++) {
      if (this.done) { c.result = { why: this.why, ended: true }; return true; }
      if (c.kind === "to" && this.opIndex.has(this.rip) && this.opCount >= c.g && !this.timerDue()) {
        c.result = { why: this.opCount === c.g ? "caught up" : "past it" }; return true;
      }
      if (c.kind === "si" && !c.first && c.end === undefined) { c.result = { why: "one instruction" }; return true; }
      if (c.kind === "si" && c.end !== undefined && !c.first && this.rip === c.end && this.r[4] >= c.rsp0) { c.result = { why: "stepped over" }; return true; }
      if (!c.first && (c.bps !== false)) { const h = this.bpHit(); if (h) { c.result = h; return true; } }
      c.first = false;
      this.tick();
    }
    return false;
  },
  dbgState(histMax = this.dbg.n) {
    const D = this.dbg, w = this.where(), k = this.curOp;
    const ent = e => {
      const o = { a: e.a, g: e.g, to: e.to, nm: this.nameOf(e.a) };
      if (e.irq !== undefined) { o.irq = e.irq; o.kind = e.kind; }
      else { o.t = text(e.d); o.n = e.d.len; if (e.m && e.m.length) o.m = e.m.map(([rw, a, s, v]) => [rw, hx(a), s, v === "rep" ? "rep" : hx(v)]); }
      return o;
    };
    const hist = [];
    const n = Math.min(D.hn, D.n, histMax);
    let prev = null;
    for (let j = D.hn - n; j < D.hn; j++) {
      const e = D.hist[j % D.n], o = ent(e);
      if (!prev) o.r = e.r.map(hx).concat(hx(e.f));
      else { const ch = []; for (let i = 0; i < 16; i++) if (e.r[i] !== prev.r[i]) ch.push([i, hx(e.r[i])]); if (ch.length) o.c = ch; if (e.f !== prev.f) o.f = hx(e.f); }
      hist.push(o); prev = e;
    }
    const next = [];
    let a = this.rip;
    for (let i = 0; i < 10; i++) {
      try {
        const d = this.decodeAt(a), bytes = [];
        for (let j = 0; j < d.len; j++) bytes.push(this.fetch8(a + j).toString(16).padStart(2, "0"));
        next.push({ a, t: text(d), n: d.len, b: bytes.join(" "), nm: this.nameOf(a), op: this.opIndex.has(a) ? this.opIndex.get(a) : undefined });
        if (["jmp", "jmpm", "ret", "iret", "hlt"].includes(d.k)) break;
        a = d.end;
      } catch (e) { break; }
    }
    const stack = [];
    for (let i = 0; i < 8; i++) { const p = this.r[4] + BigInt(8 * i); try { stack.push([hx(p), hx(this.rd(p, 8))]); } catch (e) { break; } }
    return {
      ...this.state(), where: w, pos: this.pos(), curOp: k, opAddr: w === "op" ? this.o.ops[k] : w === "boundary" ? this.rip : null,
      opStart: w === "op" && D.opStart ? D.opStart.map(hx) : w === "boundary" ? [hx(this.r[3]), hx(this.r[4])] : null,
      ripName: this.nameOf(this.rip), next, stack, hist, hits: Object.fromEntries(D.hits), errors: D.errors, done: this.done,
      timerDue: !!this.timerDue(),
    };
  },
});

const X86 = { Machine, decode, text, hx, R64, RAM, Fault, Halt, compileX, DebugError };
if (typeof module !== "undefined" && module.exports) module.exports = X86; else root.X86 = X86;
})(typeof self !== "undefined" ? self : globalThis);
