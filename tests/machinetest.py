#!/usr/bin/env python3
"""The playground's Machine tab data (playground/machine.py via pg.py):
registers, backtraces, the IDT/GDT/page tables laid down as the boot loader
does, interrupt and port logs, page walks and the memory inspector.

    python3 tests/machinetest.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "playground"))
os.chdir(ROOT)
import pg, machine as M, CATG64 as C  # noqa: E402

fails = 0
def check(what, ok, extra=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f"  ({extra})" if extra and not ok else ""))
    if not ok: fails += 1

def run(src, mode="aa"):
    r = json.loads(pg.api("run_program", src, mode, ""))
    assert r["ok"], r
    return r["v"]

# --- a recursion stopped at the bottom: the backtrace names every call ---
REC = """  K 3 DOWN C H
:DOWN                 # (n --) calls itself n times, halts at 0
  D N BOTTOM *
  K 1 S DOWN C R
:BOTTOM
  H
"""
v = run(REC)
m = v["report"]["machine"]
bt = m["backtrace"]
kinds = [f["kind"] for f in bt]
check("backtrace: now, 4 calls, exit", kinds == ["now", "call", "call", "call", "call", "exit"], kinds)
check("frame 0 is the HALT in BOTTOM", bt[0]["fn"] == "BOTTOM" and bt[0]["loc"]["line"] == 6 and bt[0]["loc"]["op"] == "HALT", bt[0])
check("inner calls are in DOWN, line 4", all(f["fn"].startswith("DOWN") and f["loc"]["line"] == 4 for f in bt[1:4]), bt[1:4])
check("outermost call is line 1", bt[4]["loc"]["line"] == 1 and bt[4]["loc"]["file"] == "playground.aa", bt[4])
check("return stack depth 4", m["rdepth"] == 4, m["rdepth"])

# --- registers and the boot-time structures ---
r = m["regs"]
check("CR0 has PE and PG", int(r["cr0"], 16) & 0x80000001 == 0x80000001, r["cr0"])
check("EFER has LME and LMA", int(r["efer"], 16) & 0x500 == 0x500, r["efer"])
check("flag tables decode", any(b["name"] == "PG" and b["on"] for b in m["flags"]["cr0"]))
g = m["gdt"]["entries"]
check("GDT: null, code 64-bit, data, user data, user code",
      [e["what"] for e in g] == ["null", "code, 64-bit", "data, writable", "data, writable", "code, 64-bit"]
      and g[4]["dpl"] == 3, [e["what"] for e in g])
gates = m["idt"]["gates"]
check("IDT: 256 present interrupt gates to the runtime's stubs",
      len(gates) == 256 and all(x["p"] and x["type"] == "interrupt" and x["stub"] and x["sel"] == 8 for x in gates))
emu = pg._LAST["emu"]
check("an IDT gate points at a real stub (push, push vector, jmp)",
      bytes(emu.mem[int(gates[33]["off"], 16):][:3]) == b"\x6a\x00\x68" and emu.mem[int(gates[33]["off"], 16) + 3] == 33)
check("the GDTR points at the runtime's GDT", bytes(emu.mem[0x7C00 + 510:0x7C00 + 512]) == b"\x55\xaa"
      and int(r["gdtr"]["base"], 16) > 0x7C00)

# --- page walks ---
w = pg.page_walk("DOWN")
check("walk(DOWN): 3 levels to a 2 MB page, identity mapped",
      [s["level"] for s in w["steps"]] == ["PML4", "PDPT", "PD"] and w["page"] == "2 MB"
      and w["phys"] == w["va"] and emu.code.by_addr.get(int(w["va"], 16)) == "DOWN", w)
w = pg.page_walk("0x123456789000")
check("walk above 4 GB: PML4 entry not present", "not present" in w.get("fault", "") and w["steps"][0]["index"] == 0x24, w)
w = pg.page_walk("0x9000000")
check("walk past the model's RAM: mapped, with a note", w.get("phys") == "0x9000000" and "past" in w.get("note", ""), w)
w = pg.page_walk("0x800000000000")
check("non-canonical address", not w["canonical"], w)
p = pg.peek("0x1000", 16)
check("peek the PML4", p["hex"].startswith("0320000000000000") and "page tables" in p["region"], p)
p = pg.peek("DOWN", 16)
check("peek a label: machine code, named", p["fn"] == "DOWN" and "this program" in p["region"], p)

# --- the memory map ---
names = [x["name"] for x in m["map"]]
check("memory map has the IDT, both stacks and the program",
      any("IDT" in n for n in names) and any("data stack" in n for n in names) and any("this program" in n for n in names))
rs = next(x for x in m["map"] if x["name"].startswith("return stack"))
check("return stack use is measured (4 calls + the exit address)", rs["used"] == 40, rs)

# --- hwtest.aa: interrupts, page faults and ports, all logged ---
v = run(open("tests/hwtest.aa").read())
m = v["report"]["machine"]
irq = m["irqs"]
sw = [e for e in irq if e["vec"] == 0x80]
check("INT 0x80 logged as software, with its handler", sw and sw[0]["kind"] == "software" and sw[0]["hname"], sw[:1])
pf = [e for e in irq if e["vec"] == 14]
check("page fault logged with CR2", pf and pf[0]["kind"] == "exception" and pf[0]["cr2"] == "0x123456789000", pf[:1])
hw = [e for e in irq if e["vec"] == 32]
check("timer IRQ0 logged as hardware", hw and all(e["kind"] == "hardware" for e in hw), hw[:1])
ports = {(p["port"], p["d"]) for p in m["ports"]}
check("PCI config ports counted", ("0xCF8", "out") in ports and ("0xCFC", "in") in ports, sorted(ports))
check("port log lists PCI, not serial", any(e["port"] == "0xCF8" for e in m["port_log"])
      and not any(e["port"] == "0x3F8" for e in m["port_log"]))
check("hwtest passes under the playground", "failures: 0" in v["out"], v["out"][-300:])

# --- an unhandled exception stops the run with its state kept ---
v = run("  K 1 K 2 A INT 6\n")             # INT as the very last opcode
m = v["report"]["machine"]
check("INT 6 without a handler: one stop with state", len(m["crashes"]) == 1
      and m["crashes"][0]["state"]["regs"]["rip"] == m["regs"]["rip"]
      and m["crashes"][0]["state"]["dstack"]["depth"] == 1, m["crashes"])
check("... and it is in the interrupt log", m["irqs"] and m["irqs"][0]["vec"] == 6)

# --- safety off: every stop of the DNA is kept with its machine state ---
gene = open("examples/dna/small/chicken-lysozyme.fa").read()
v = run(gene, "dna-raw")
m = v["report"]["machine"]
check("safety off: stops recorded with state", 0 < len(m["crashes"]) <= M.CRASH_LOG
      and all("regs" in c["state"] and c["g"] >= 0 for c in m["crashes"]), len(m["crashes"]))
check("safety off: steps of stops go up", [c["g"] for c in m["crashes"]] == sorted(c["g"] for c in m["crashes"]))

check("safety off: the report says raw, the output has the summary", v["report"]["kind"] == "raw" and "[safety off:" in v["out"], v["report"]["kind"])
d = v["report"]["dna"]
check("gene map: every codon reached once, stops counted", d["reached"] == d["codons"] and d["max"] == 1 and d["stops"] >= len(m["crashes"]), d)
check("stops pinned to bases inside the gene", all(c["base"] and d["start"] <= c["base"] < d["length"] for c in m["crashes"]))
seq = pg.extract_dna(gene)[0]
check("step bases match codons", all(seq[t["base"] - 1:t["base"] + 2] == t["codon"] for t in v["trace"][:200] if "base" in t))
g = run(gene, "dna")["report"]["dna"]
check("gene mode: a map too", g and g["reached"] == g["codons"] and g["stops"] == 0, g)
size = len(json.dumps(m))
check(f"machine data stays small ({size // 1024} KB)", size < 400_000, size)

print("failures:", fails)
sys.exit(1 if fails else 0)
