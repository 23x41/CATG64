#!/usr/bin/env python3
"""Where runtime.asm's 64-bit routines start, from a nasm listing: the table
playground/machine.py keeps as RUNTIME_SYMS (offsets from 0x7C00), so the
playground can name the runtime's code.  tests/x86debugtest.py checks the
table against nasm.

    python3 tools/runtime_syms.py          # prints the table
"""
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def syms(nasm="nasm"):
    with tempfile.TemporaryDirectory() as d:
        lst = os.path.join(d, "rt.lst")
        subprocess.run([nasm, "-f", "bin", "-o", os.path.join(d, "rt.bin"), "-l", lst, os.path.join(HERE, "runtime.asm")],
                       check=True, capture_output=True)
        lines = open(lst, errors="replace").read().splitlines()
    out, want, on = {}, None, False
    for l in lines:
        m = re.match(r"\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F(\[]", l)
        src = l[40:] if len(l) > 40 else ""
        lab = re.match(r"\s*([a-z_][a-z_0-9]*):", src)
        if lab and lab.group(1) == "long_entry": on = True
        if not on: continue
        if lab and not lab.group(1).startswith(("msg_", "hexdigits", "idt_ptr", "runtime_end")):
            if m: out[lab.group(1)] = int(m.group(1), 16)
            else: want = lab.group(1)
        elif want and m:
            out[want] = int(m.group(1), 16); want = None
    return out


if __name__ == "__main__":
    print({k: hex(v) for k, v in syms().items()})
