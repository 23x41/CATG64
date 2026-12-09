#!/usr/bin/env python3
"""Writes the coder's manual's 64 opcode examples as programs:

    python3 tools/mkopexamples.py

Each opcode page of the coder's manual (tools/coders_ops.py) has a use
case with a short program.  This puts every one of them in
examples/opcodes/ as NN-name.aa (NN is the opcode's byte, 01 to 64), with
a comment at the top saying what the opcode is, plus a README.txt.  Every
disk CATG64.py makes carries that folder as /examples, the way it carries
/dna (--no-examples leaves it out).  Run this again after changing an
example in tools/coders_ops.py; tools/mkcoders.py is what checks that
each one runs.
"""
import html, os, re, sys, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import CATG64 as C   # noqa: E402
import coders_ops    # noqa: E402

OUT = os.path.join(ROOT, "examples", "opcodes")


def plain(s):
    """the manual's paragraphs (a little HTML) as plain text"""
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def comment(text, width=72):
    return ["# " + line if line else "#" for line in textwrap.wrap(plain(text), width - 2)] or ["#"]


def main():
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith(".aa"): os.remove(os.path.join(OUT, old))
    index = []
    for sym, name, byte, imm, codon, effect in C.OPDEF:
        op = coders_ops.OPS[name]
        fname = f"{byte:02d}-{name.lower()}.aa"
        lines = ["# " + "=" * 69,
                 f"# {name}   symbol {sym}   codon {codon}   byte 0x{byte:02X}   {effect}",
                 "# " + "=" * 69]
        for para in op["what"]:
            lines += comment(para) + ["#"]
        lines += [f"# Example: {plain(op['use_title'])}"] + comment(op["use_text"])
        if op.get("run"):
            lines += ["#", f"# On the host it needs:  python3 CATG64.py run {fname} {' '.join(op['run'])}"]
        lines += ["#", "# From the coder's manual (tools/coders_ops.py); tools/mkopexamples.py wrote this file.",
                  "", op["code"].rstrip("\n"), ""]
        open(os.path.join(OUT, fname), "w", encoding="utf-8").write("\n".join(lines))
        index.append(f"  {fname:<20} {sym:<2} {codon}  {plain(op['use_title'])}")
    readme = ["The 64 opcodes, one example program each",
              "",
              "These are the use-case programs from the coder's manual, one per",
              "opcode, named by the opcode's byte. Each file starts with a comment",
              "saying what the opcode does. Read one with the editor, or build and",
              "run it on the OS.",
              "",
              "A few of them are system programs (CLI, LIDT, WRMSR and friends) that",
              "expect the whole machine to themselves: they run as written under",
              "`python3 CATG64.py run`, and on the OS they may stop or upset it.",
              ""] + index + [""]
    open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write("\n".join(readme))
    print(f"wrote {len(index)} examples and README.txt to {os.path.relpath(OUT, ROOT)}/")


if __name__ == "__main__":
    main()
