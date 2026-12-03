"""machine.py -- the playground's Machine tab: the CATG64 machine's state.

The playground's emulator (CATG64.Emulator) models the machine one opcode at
a time.  Its real state is what the opcodes' x86 code keeps between opcodes:
RIP, RBX (the data stack pointer), RSP (the return stack pointer), RFLAGS.IF,
CR0/2/3/4/8, the MSRs, the GDT base, the I/O ports and memory.  RAX, RCX and
the other scratch registers live only inside one opcode's machine code, so
there is nothing true to show for them.

The emulator starts the program where the boot loader would have jumped to
it, but leaves memory below 1 MB empty.  lay_boot_structures() puts there
what runtime.asm leaves on a real PC: the runtime itself at 0x7C00 (with its
GDT and interrupt stubs), the page tables at 0x1000 and the IDT at 0x100000,
so the program sees them and the Machine tab can decode them from memory.
"""
import bisect, struct
import CATG64 as C

RT_BASE = 0x7C00                    # the boot sector and runtime (runtime.asm ORG)
PT_BASE = 0x1000                    # PML4, then PDPT, then four page directories
PORT_LOG = 400                      # port reads and writes listed (all are counted)
IRQ_LOG = 200                       # interrupts and exceptions listed
CRASH_LOG = 40                      # stops kept with their machine state (safety off)
QUIET_PORTS = {0x3F8, 0x3FD, 0x3D4, 0x3D5}   # serial data, line status, VGA cursor: counted, not listed

EXC_NAMES = {0: "#DE divide error", 1: "#DB debug", 2: "NMI", 3: "#BP breakpoint", 4: "#OF overflow",
             5: "#BR bound range", 6: "#UD invalid opcode", 7: "#NM no FPU", 8: "#DF double fault",
             9: "FPU segment overrun", 10: "#TS invalid TSS", 11: "#NP segment not present",
             12: "#SS stack fault", 13: "#GP general protection", 14: "#PF page fault", 15: "reserved",
             16: "#MF x87 error", 17: "#AC alignment check", 18: "#MC machine check",
             19: "#XM SIMD error", 20: "#VE virtualization", 21: "#CP control protection"}
IRQ_NAMES = {0: "PIT timer", 1: "keyboard", 2: "cascade (PIC 2)", 3: "COM2", 4: "COM1", 5: "LPT2 / sound",
             6: "floppy", 7: "LPT1", 8: "CMOS clock", 9: "free", 10: "free", 11: "free",
             12: "PS/2 mouse", 13: "FPU", 14: "primary ATA", 15: "secondary ATA"}
PORT_NAMES = {0x20: "PIC 1 command", 0x21: "PIC 1 mask", 0xA0: "PIC 2 command", 0xA1: "PIC 2 mask",
              0x40: "PIT channel 0", 0x41: "PIT channel 1", 0x42: "PIT channel 2", 0x43: "PIT mode",
              0x60: "keyboard data", 0x61: "speaker / system control", 0x64: "keyboard controller",
              0x70: "CMOS index", 0x71: "CMOS data", 0x80: "POST code (delay)",
              0x1F0: "ATA data", 0x1F1: "ATA error / features", 0x1F2: "ATA sector count",
              0x1F3: "ATA LBA 0-7", 0x1F4: "ATA LBA 8-15", 0x1F5: "ATA LBA 16-23",
              0x1F6: "ATA drive / LBA 24-27", 0x1F7: "ATA status / command", 0x3F6: "ATA control",
              0x3D4: "VGA CRTC index", 0x3D5: "VGA CRTC data",
              0x3F8: "COM1 data", 0x3F9: "COM1 interrupts", 0x3FA: "COM1 FIFO", 0x3FB: "COM1 line control",
              0x3FC: "COM1 modem control", 0x3FD: "COM1 line status", 0x3FE: "COM1 modem status",
              0x3FF: "COM1 scratch", 0xCF8: "PCI config address", 0xCFC: "PCI config data"}
MSR_NAMES = {0xC0000080: "EFER", 0x10: "TSC", 0x1B: "APIC base", 0xC0000100: "FS base",
             0xC0000101: "GS base", 0xC0000102: "kernel GS base", 0x174: "SYSENTER CS",
             0xC0000081: "STAR", 0xC0000082: "LSTAR", 0xC0000084: "FMASK"}
CR0_BITS = [(0, "PE", "protected mode"), (1, "MP", "monitor coprocessor"), (2, "EM", "x87 emulation"),
            (3, "TS", "task switched"), (4, "ET", "extension type"), (5, "NE", "native FPU errors"),
            (16, "WP", "write protect"), (18, "AM", "alignment mask"), (29, "NW", "not write-through"),
            (30, "CD", "cache disable"), (31, "PG", "paging")]
CR4_BITS = [(0, "VME", ""), (1, "PVI", ""), (2, "TSD", "RDTSC ring 0 only"), (3, "DE", "debug extensions"),
            (4, "PSE", "4 MB pages"), (5, "PAE", "physical address extension"), (6, "MCE", "machine check"),
            (7, "PGE", "global pages"), (8, "PCE", ""), (9, "OSFXSR", "SSE"), (10, "OSXMMEXCPT", ""),
            (12, "LA57", "5-level paging"), (13, "VMXE", ""), (16, "FSGSBASE", ""), (17, "PCIDE", ""),
            (18, "OSXSAVE", ""), (20, "SMEP", ""), (21, "SMAP", "")]
EFER_BITS = [(0, "SCE", "SYSCALL"), (8, "LME", "long mode enabled"), (10, "LMA", "long mode active"),
             (11, "NXE", "no-execute")]
RFLAGS_BITS = [(0, "CF", "carry"), (1, "1", "always 1"), (2, "PF", "parity"), (4, "AF", "adjust"),
               (6, "ZF", "zero"), (7, "SF", "sign"), (8, "TF", "trap"), (9, "IF", "interrupts enabled"),
               (10, "DF", "direction"), (11, "OF", "overflow")]
PTE_BITS = [(0, "P", "present"), (1, "RW", "writable"), (2, "US", "user"), (3, "PWT", ""), (4, "PCD", ""),
            (5, "A", "accessed"), (6, "D", "dirty"), (7, "PS", "large page"), (8, "G", "global"),
            (63, "NX", "no execute")]


def hx(v): return None if v is None else f"0x{v & C.M64:X}"


def bits(v, table):
    return [{"bit": b, "name": n, "on": bool(v >> b & 1), "what": w} for b, n, w in table]


def vector_name(v):
    if v < 32: return EXC_NAMES.get(v, "reserved")
    if 32 <= v < 48: return f"IRQ {v - 32}: {IRQ_NAMES[v - 32]}"
    return "software"


def port_name(p): return PORT_NAMES.get(p, "")


# ---------------------------------------------------------------------
# what the boot loader leaves in memory
# ---------------------------------------------------------------------
_RT = {}

# where runtime.asm's 64-bit routines start, as offsets from RT_BASE
# (tools/runtime_syms.py makes this from nasm's listing; tests/x86debugtest.py checks it)
RUNTIME_SYMS = {"long_entry": 0x684, "halt_forever": 0x73A, "isr_stubs": 0x750, "isr_common": 0x1750,
                "isr_return": 0x1787, "isr_default": 0x17A4, "exc_puts": 0x185D, "exc_hex": 0x186A,
                "exc_putc": 0x188E, "exc_ser": 0x1897}


def runtime_layout():
    """the runtime image and where its GDT, interrupt stubs and isr_common are"""
    if _RT: return _RT
    rt = C.runtime_bytes()
    s0 = rt.find(b"\x6a\x00\x68\x00\x00\x00\x00\xe9")
    while s0 >= 0 and rt[s0 + 16:s0 + 24] != b"\x6a\x00\x68\x01\x00\x00\x00\xe9":
        s0 = rt.find(b"\x6a\x00\x68\x00\x00\x00\x00\xe9", s0 + 1)
    g = rt.find(struct.pack("<QQQ", 0, 0x00AF9A000000FFFF, 0x00CF92000000FFFF))
    if s0 < 0 or g < 0: raise C.CATGError("runtime layout not recognised")
    _RT.update(rt=rt, stubs=RT_BASE + s0, common=RT_BASE + s0 + 256 * 16, gdt=RT_BASE + g, gdt_limit=5 * 8 - 1)
    return _RT


def lay_boot_structures(emu):
    L = runtime_layout()
    m = emu.mem
    m[RT_BASE:RT_BASE + len(L["rt"])] = L["rt"]
    m[PT_BASE:PT_BASE + 0x6000] = bytes(0x6000)                 # identity map 4 GB with 2 MB pages
    struct.pack_into("<Q", m, 0x1000, 0x2003)
    for k in range(4): struct.pack_into("<Q", m, 0x2000 + 8 * k, 0x3003 + 0x1000 * k)
    for k in range(2048): struct.pack_into("<Q", m, 0x3000 + 8 * k, 0x83 + 0x200000 * k)
    for v in range(256):                                         # IDT: interrupt gates to the stubs
        off = L["stubs"] + 16 * v
        struct.pack_into("<HHHHII", m, C.IDT_BASE + 16 * v, off & 0xFFFF, 0x08, 0x8E00,
                         (off >> 16) & 0xFFFF, off >> 32, 0)
    emu.gdt_base, emu.gdt_limit = L["gdt"], L["gdt_limit"]
    emu.idt_base, emu.idt_limit = C.IDT_BASE, 256 * 16 - 1


# ---------------------------------------------------------------------
# recording while the program runs
# ---------------------------------------------------------------------
class Recorder:
    def __init__(self):
        self.ports = {}                    # (port, "in"/"out") -> [count, last value]
        self.port_log = []
        self.irqs = []                     # interrupts and exceptions, in order
        self.irq_count = 0
        self.port_count = 0
        self.crashes = []                  # (step, why, state) for each stop

    def port(self, emu, d, port, size, v):
        self.port_count += 1
        port &= 0xFFFF
        e = self.ports.get((port, d))
        if e is None: self.ports[(port, d)] = [1, v, size]
        else: e[0] += 1; e[1] = v
        if port not in QUIET_PORTS and len(self.port_log) < PORT_LOG:
            self.port_log.append({"g": emu.steps - 1, "pc": emu.cur, "d": d, "port": port, "size": size, "v": v})

    def interrupt(self, emu, vec, ret_addr, err, kind, handler):
        self.irq_count += 1
        if len(self.irqs) < IRQ_LOG:
            self.irqs.append({"g": emu.steps - 1, "vec": vec, "kind": kind, "at": emu.cur, "ret": ret_addr,
                              "err": err, "handler": handler, "cr2": emu.cr.get(2, 0) if vec == 14 else None})


# ---------------------------------------------------------------------
# reading the state
# ---------------------------------------------------------------------
class Code:
    """the program's opcodes by address, to name addresses and find call sites"""
    def __init__(self, emu, items, labels):
        self.ops = [(a, it) for it, a in zip(items, emu.addrs) if it.kind == "op"]   # in address order already
        self.addr = [a for a, _ in self.ops]
        by_addr = {}
        for k, v in labels.items():
            if v < len(emu.addrs): by_addr.setdefault(emu.addrs[v], k)
        self.lab = sorted(by_addr)
        self.by_addr = by_addr
        self.lo = C.PROGRAM_BASE
        self.hi = emu.addrs[-1] if emu.addrs else C.PROGRAM_BASE
        L = runtime_layout()
        self.stubs, self.common = L["stubs"], L["common"]

    def fn(self, a):
        """the label an address is in: LABEL or LABEL+off, or what it is"""
        if a is None: return ""
        if self.lo <= a < self.hi:
            j = bisect.bisect_right(self.lab, a) - 1
            if j < 0: return "(top level)"
            off = a - self.lab[j]
            return self.by_addr[self.lab[j]] + (f"+{off}" if off else "")
        if self.stubs <= a < self.stubs + 256 * 16: return f"isr_stubs[{(a - self.stubs) // 16}]"
        if a == self.common: return "isr_common"
        if RT_BASE <= a < RT_BASE + len(runtime_layout()["rt"]): return "runtime"
        return ""

    def loc(self, a):
        """source file and line of the opcode at a"""
        j = bisect.bisect_left(self.addr, a)
        if j < len(self.addr) and self.addr[j] == a:
            w = self.ops[j][1].where
            parts = w.split(":")
            if len(parts) >= 2 and parts[1].isdigit():
                return {"file": parts[0], "line": int(parts[1]), "op": self.ops[j][1].name}
            return {"file": w, "line": 0, "op": self.ops[j][1].name}
        return None

    def call_site(self, ret):
        """the CALL opcode a return address returns to just after, or None"""
        j = bisect.bisect_left(self.addr, ret) - 1
        if j < 0: return None
        a, it = self.ops[j]
        if it.name == "CALL" and a + C.OP_SIZE["CALL"] == ret: return a
        return None


def frame(code, kind, a, **k):
    f = {"kind": kind, "a": hx(a), "fn": code.fn(a), "loc": code.loc(a)}
    f.update(k)
    return f


def backtrace(emu, code, limit=64):
    """the call chain from the return stack, innermost first: frame 0 is the
    opcode running now, then one frame per CALL still waiting to return.
    Values a program moved there with >R are listed as values; an interrupt
    frame shows the vector and where it interrupted."""
    frames = [frame(code, "now", emu.cur)]
    p, seen = emu.rsp, 0
    while seen < limit:
        if not (C.RSTACK_BASE <= p < C.RSTACK_TOP or C.APP_DSTACK_TOP <= p < C.APP_RSTACK_TOP):
            frames.append({"kind": "lost", "a": hx(p)}); break
        try: v = emu.rd(p, 8)
        except Exception: break
        if v == C.EXIT_SENTINEL: frames.append({"kind": "exit"}); break
        if v == C.ISR_SENTINEL:
            f = p + 8
            vec, rip, old = emu.rd(f + 120, 8), emu.rd(f + 136, 8), emu.rd(f + 160, 8)
            frames.append(frame(code, "interrupt", rip, vec=vec, name=vector_name(vec)))
            p = old; seen += 1; continue
        c = code.call_site(v)
        if c is not None: frames.append(frame(code, "call", c, ret=hx(v)))
        else: frames.append({"kind": "value", "v": hx(v), "fn": code.fn(v)})
        p += 8; seen += 1
    else:
        frames.append({"kind": "more"})
    return frames


def gdt(emu):
    base = getattr(emu, "gdt_base", None)
    if base is None: return {"base": None, "entries": []}
    limit = getattr(emu, "gdt_limit", 0x27)
    out = []
    for k in range(min((limit + 1) // 8, 16)):
        try: d = emu.rd(base + 8 * k, 8)
        except Exception: break
        acc, fl = d >> 40 & 0xFF, d >> 52 & 0xF
        lim = (d & 0xFFFF) | (d >> 48 & 0xF) << 16
        bse = (d >> 16 & 0xFFFFFF) | (d >> 56 & 0xFF) << 24
        if d == 0: what = "null"
        elif not acc & 0x10: what = "system (TSS / LDT)"
        elif acc & 0x8: what = "code, " + ("64-bit" if fl & 2 else "32-bit" if fl & 4 else "16-bit")
        else: what = "data, writable" if acc & 2 else "data, read-only"
        out.append({"sel": hx(8 * k), "raw": f"{d:016X}", "base": hx(bse), "limit": hx(lim),
                    "dpl": acc >> 5 & 3, "present": bool(acc & 0x80), "what": what})
    return {"base": hx(base), "limit": limit, "entries": out}


def idt(emu, code):
    """all 256 gates as decoded from memory, plus the CATG64 handler each
    vector's stub calls (the HANDLERS table; 0 = the runtime's default)"""
    base = getattr(emu, "idt_base", C.IDT_BASE)
    gates = []
    for v in range(256):
        try: lo, hi = emu.rd(base + 16 * v, 8), emu.rd(base + 16 * v + 8, 8)
        except Exception: break
        off = (lo & 0xFFFF) | (lo >> 48 & 0xFFFF) << 16 | (hi & 0xFFFFFFFF) << 32
        attr = lo >> 40 & 0xFF
        h = emu.rd(C.HANDLERS + 8 * v, 8)
        g = {"v": v, "name": vector_name(v) if v < 48 else "", "off": hx(off), "sel": lo >> 16 & 0xFFFF, "type": {0xE: "interrupt", 0xF: "trap"}.get(attr & 0xF, f"type {attr & 0xF}"),
             "p": bool(attr & 0x80), "dpl": attr >> 5 & 3, "ist": lo >> 32 & 7,
             "stub": off == code.stubs + 16 * v, "handler": hx(h) if h else None,
             "hname": code.fn(h) if h else ("default: prints and stops" if v < 32 else "default: EOI" if v < 48 else "default: returns")}
        gates.append(g)
    return {"base": hx(base), "limit": getattr(emu, "idt_limit", 4095), "gates": gates}


def walk(emu, va):
    """the 4-level page walk for a virtual address, as the CPU does it"""
    va &= C.M64
    steps = []
    canon = (va >> 47) in (0, (1 << 17) - 1)
    res = {"va": hx(va), "canonical": canon, "steps": steps, "cr3": hx(emu.cr.get(3, 0))}
    if not canon:
        res["fault"] = "not canonical: bits 63..48 must copy bit 47 (#GP)"; return res
    if not emu.cr.get(0, 0) >> 31 & 1:
        res["phys"] = hx(va); res["note"] = "paging is off (CR0.PG = 0)"; return res
    table = emu.cr.get(3, 0) & 0x000FFFFFFFFFF000
    levels = [("PML4", 39), ("PDPT", 30), ("PD", 21), ("PT", 12)]
    for name, shift in levels:
        idx = va >> shift & 511
        ea = table + 8 * idx
        try: e = emu.rd(ea, 8)
        except Exception:
            res["fault"] = f"the {name} table at {hx(table)} is outside RAM"; return res
        st = {"level": name, "index": idx, "table": hx(table), "entry_at": hx(ea), "entry": f"{e:016X}",
              "flags": [n for b, n, _ in PTE_BITS if e >> b & 1]}
        steps.append(st)
        if not e & 1:
            res["fault"] = f"{name}[{idx}] is not present: a page fault (#PF)"; return res
        nxt = e & 0x000FFFFFFFFFF000
        if name in ("PDPT", "PD") and e & 0x80:
            size = 1 << shift
            phys = (e & 0x000FFFFFFFFFF000 & ~(size - 1)) + (va & (size - 1))
            st["page"] = "1 GB" if name == "PDPT" else "2 MB"
            res["phys"] = hx(phys); res["page"] = st["page"]; break
        if name == "PT":
            res["phys"] = hx(nxt + (va & 0xFFF)); res["page"] = "4 KB"; break
        table = nxt
    if "phys" in res and int(res["phys"], 16) >= C.EMU_MEM:
        res["note"] = f"mapped, but past the {C.EMU_MEM >> 20} MB of RAM the playground's machine has"
    return res


def regions(emu, code, items_end):
    """the memory map: what lives where, with how much of each stack is in use"""
    dused = max(0, C.DSTACK_TOP - emu.rbx) if C.DSTACK_BASE <= emu.rbx <= C.DSTACK_TOP else None
    rused = max(0, C.RSTACK_TOP - emu.rsp) if C.RSTACK_BASE <= emu.rsp <= C.RSTACK_TOP else None
    L = runtime_layout()
    R = [("interrupt vectors (real mode) and BIOS data", 0, 0x500, None),
         ("boot info: drive, e820 count, bundle, video", 0x500, 0x600, None),
         ("e820 memory map", 0x600, 0xC00, None),
         ("API table (kernel routines for disk programs)", C.API_TABLE, 0x1000, None),
         ("page tables: PML4 0x1000, PDPT 0x2000, PDs 0x3000-0x6FFF", PT_BASE, 0x7000, None),
         ("boot sector and runtime (GDT, interrupt stubs)", RT_BASE, RT_BASE + len(L["rt"]), None),
         ("VGA text screen", 0xB8000, 0xB8FA0, None),
         ("IDT (256 gates x 16 bytes)", C.IDT_BASE, C.IDT_BASE + 4096, None),
         ("CATG64 handler table (256 x 8 bytes)", C.HANDLERS, C.HANDLERS + 2048, None),
         ("data stack (RBX, grows down)", C.DSTACK_BASE, C.DSTACK_TOP, dused),
         ("return stack (RSP, grows down)", C.RSTACK_BASE, C.RSTACK_TOP, rused),
         ("free memory (programs' buffers)", C.FREE_MEM, C.APP_DSTACK_BASE, None),
         ("disk programs: data stack", C.APP_DSTACK_BASE, C.APP_DSTACK_TOP, None),
         ("disk programs: return stack", C.APP_DSTACK_TOP, C.APP_RSTACK_TOP, None),
         ("disk programs: code", C.APP_BASE, C.APP_LIMIT, None),
         ("GATC cells", C.GATC_CELLS, C.PROGRAM_BASE, None),
         ("this program: kernel code and data", C.PROGRAM_BASE, items_end, None),
         ("free memory", items_end, C.EMU_MEM, None)]
    return [{"name": n, "lo": hx(lo), "hi": hx(hi), "size": hi - lo, "used": u} for n, lo, hi, u in R]


def e820(emu):
    n = emu.rd(0x504, 4)
    out = []
    for k in range(min(n, 32)):
        b, l, ty, _ = struct.unpack_from("<QQII", emu.mem, 0x600 + 24 * k)
        out.append({"base": hx(b), "len": hx(l), "type": {1: "usable", 2: "reserved", 3: "ACPI", 4: "ACPI NVS"}.get(ty, str(ty))})
    return out


def registers(emu):
    cr = emu.cr
    efer = emu.msr.get(0xC0000080, 0)
    fl = emu.flags()
    return {
        "rip": hx(emu.cur), "next": hx(emu.pc), "rbx": hx(emu.rbx), "rsp": hx(emu.rsp), "rflags": hx(fl),
        "cr0": hx(cr.get(0, 0)), "cr2": hx(cr.get(2, 0)), "cr3": hx(cr.get(3, 0)), "cr4": hx(cr.get(4, 0)),
        "cr8": hx(cr.get(8, 0)), "efer": hx(efer),
        "gdtr": {"base": hx(getattr(emu, "gdt_base", None)), "limit": getattr(emu, "gdt_limit", None)},
        "idtr": {"base": hx(getattr(emu, "idt_base", C.IDT_BASE)), "limit": getattr(emu, "idt_limit", 4095)},
        "cs": "0x08", "ds": "0x10", "ss": "0x10",
    }


def flags_of(emu):
    return {"cr0": bits(emu.cr.get(0, 0), CR0_BITS), "cr4": bits(emu.cr.get(4, 0), CR4_BITS),
            "efer": bits(emu.msr.get(0xC0000080, 0), EFER_BITS), "rflags": bits(emu.flags(), RFLAGS_BITS)}


def pic(emu):
    m1, m2 = emu.ports.get(0x21, 0xFF), emu.ports.get(0xA1, 0xFF)
    irqs = [{"irq": n, "vec": 32 + n, "name": IRQ_NAMES[n], "masked": bool((m1 if n < 8 else m2) >> (n & 7) & 1)}
            for n in range(16)]
    return {"mask1": hx(m1), "mask2": hx(m2), "base1": "0x20", "base2": "0x28", "irqs": irqs,
            "timer": emu.timer, "iflag": emu.iflag}


def dstack(emu, code, n=16):
    depth = (C.DSTACK_TOP - emu.rbx) // 8
    vals = []
    if 0 < depth <= 1 << 20:
        for j in range(min(depth, n)):
            v = emu.rd(emu.rbx + 8 * j, 8)
            vals.append({"v": hx(v), "dec": str(C.s64(v)), "fn": code.fn(v)})
    return {"depth": depth, "top": vals}


def state(emu, code):
    """registers, flags and the stacks: what changes from step to step"""
    return {"regs": registers(emu), "flags": flags_of(emu), "backtrace": backtrace(emu, code),
            "dstack": dstack(emu, code), "rdepth": max(0, (C.RSTACK_TOP - emu.rsp) // 8 - 1)}


def machine(emu, code, rec, items_end):
    """everything the Machine tab shows, at the end of a run"""
    ports = [{"port": hx(p), "d": d, "name": port_name(p), "count": c, "last": hx(v), "size": s}
             for (p, d), (c, v, s) in sorted(rec.ports.items())]
    log = [dict(e, pc=hx(e["pc"]), port=hx(e["port"]), v=hx(e["v"]), fn=code.fn(e["pc"]), name=port_name(e["port"]))
           for e in rec.port_log]
    irqs = [dict(e, at=hx(e["at"]), ret=hx(e["ret"]), fn=code.fn(e["at"]), name=vector_name(e["vec"]),
                 handler=hx(e["handler"]) if e["handler"] else None,
                 hname=code.fn(e["handler"]) if e["handler"] else None, cr2=hx(e["cr2"]), err=hx(e["err"]))
            for e in rec.irqs]
    msrs = [{"msr": hx(k), "name": MSR_NAMES.get(k, ""), "v": hx(v)} for k, v in sorted(emu.msr.items())]
    msrs.append({"msr": "0x10", "name": "TSC (the model counts 7 per opcode)", "v": hx(emu.steps * 7 + 1000)})
    out = state(emu, code)
    out.update({
        "gdt": gdt(emu), "idt": idt(emu, code), "pic": pic(emu), "msrs": msrs,
        "cpuid": "CATGuCPU64Em", "map": regions(emu, code, items_end), "e820": e820(emu),
        "ports": ports, "port_log": log, "port_count": rec.port_count, "quiet_ports": [hx(p) for p in sorted(QUIET_PORTS)],
        "irqs": irqs, "irq_count": rec.irq_count,
        "crashes": rec.crashes, "walk": walk(emu, emu.cur),
        "mem_bytes": C.EMU_MEM, "steps": emu.steps,
        "bitdefs": {"cr0": CR0_BITS, "cr4": CR4_BITS, "efer": EFER_BITS, "rflags": RFLAGS_BITS},
    })
    return out


def region_of(emu, code, items_end, a):
    for r in regions(emu, code, items_end):
        if int(r["lo"], 16) <= a < int(r["hi"], 16): return r["name"]
    return "outside RAM" if a >= C.EMU_MEM else ""


def peek(emu, code, items_end, a, n=256):
    """n bytes at a, for the memory inspector"""
    a &= C.M64
    n = max(16, min(int(n), 1024))
    if a >= C.EMU_MEM: return {"a": hx(a), "error": f"past the end of RAM ({C.EMU_MEM >> 20} MB)"}
    n = min(n, C.EMU_MEM - a)
    return {"a": hx(a), "n": n, "hex": bytes(emu.mem[a:a + n]).hex(), "region": region_of(emu, code, items_end, a),
            "fn": code.fn(a)}
