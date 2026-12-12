"""Questions about the opcode set as a whole (the ones per opcode are made by build.py)."""
from .dsl import q, t, order, explain
C = "CATG64.py|"; R = "README.md|"

q("ops", "How many of the 64 opcodes take an immediate value?",
  "Two: LIT and INT", ["One: LIT", "All of them", "None"],
  "Nearly every opcode finds what it needs on the stack. Only these two carry something along.",
  "`has_immediate` is True for LIT (a 64-bit number) and INT (the vector, 0 to 255).",
  "`K 42` and `n 0x80`.", C + "(symbol, name, byte, has_immediate, codon, stack effect)")
q("ops", "Which opcode pair moves values to and from the return stack?",
  "TOR `{` and RFROM `}`", ["DUP `D` and DROP `!`", "CALL `C` and RET `R`", "FETCH `F` and STORE `T`"],
  "The curly brackets: put it away, take it back.",
  "The x86 is `push rax` and `pop rax` on RSP. In Forth they are called >R and R>.",
  "`5 { ... }` gives the 5 back.", C + '"TOR":   "mov rax')
q("ops", "Which three opcodes are stop codons?",
  "HALT (TAA), RET (TAG), WAIT (TGA)", ["HALT, JMP, CLI", "RET, DROP, START", "WAIT, INT, CTXSW"],
  "Stop the machine, stop the routine, stop until something happens.",
  "The pairing is on purpose: each of the biological stop codons got an opcode that stops something.",
  "ATG, the start codon, is START.", C + "Stop codons: TAA = HALT, TAG = RET, TGA = WAIT")
q("ops", "`h j k l` are four opcodes. What do they have in common?",
  "They are the 16-bit and 32-bit fetch and store", ["They move the cursor", "They are the compare opcodes", "They are port I/O"],
  "Four neighbours on the keyboard: h fetches 16 bits, j stores 16, k fetches 32, l stores 32.",
  "FETCH16, STORE16, FETCH32, STORE32. The 8-bit pair is f and t, and the 64-bit pair F and T.",
  "`ADDR k` reads a 32-bit pixel.", "tools/coders_ops.py|hjkl row of the keyboard")
q("ops", "Which opcode gives two results from one division?",
  "UDIVMOD (`v`)", ["DIV (`V`)", "MOD (`%`)", "SAR (`a`)"],
  "One division, both halves of the answer.",
  "The x86 `div` gives the quotient in RAX and the remainder in RDX. The quotient ends up on top.",
  "`17 5 v` leaves 2 3: remainder 2, quotient 3.", C + '("v",   "UDIVMOD"')
q("ops", "Which opcodes talk to hardware ports?",
  "INB OUTB INW OUTW INL OUTL", ["FETCH and STORE only", "LIDT LGDT LTR", "GETREG and SETREG"],
  "In and out, in three sizes: 8, 16 and 32 bits.",
  "They are the x86 `in` and `out` instructions, which use an address space of 65,536 ports separate from memory.",
  "`'A' 0x3F8 o` sends an A to the serial port.", C + "# port I/O")
q("ops", "What is the shortest template in bytes?",
  "1 byte: RET, START, WAIT, CLI, STI", ["4 bytes: DROP", "3 bytes: NEG", "10 bytes: DUP"],
  "Some opcodes are one single x86 byte.",
  "`c3`, `90`, `f4`, `fa` and `fb`. The longest is GETREG with 118 bytes, as it's a chain of comparisons.",
  "NEG and INV take 3, DROP and HALT 4.", C + '"START": "90"')
q("ops", "What does `NOT` (N) do that `INV` (`\\`) doesn't?",
  "It answers \"is it zero?\" with 1 or 0", ["It flips all 64 bits", "It negates the number", "It compares two numbers"],
  "One is a question, the other a switch panel.",
  "NOT: `( a -- a==0 )`. INV: `( a -- ~a )`. For flags use NOT, for masks INV.",
  "`1 N` is 0; `1 \\` is -2.", C + '("N",  "NOT"')
q("ops", "Which opcode copies a block of memory, even when the two parts overlap?",
  "MOVE (`m`)", ["FILL (`z`)", "STORE (`T`)", "SWAP (`Z`)"],
  "The removal van.",
  "`( src dst n -- )`, with n in bytes. It's `memmove`, not `memcpy`: it copies backwards when needed.",
  "`SRC DST 80 m` copies ten 64-bit numbers.", C + '("m",   "MOVE"')
q("ops", "What are GETREG's selectors 16, 17, 18 and 19?",
  "RSP, the data stack pointer, RFLAGS, a hardware random number", ["RAX, RBX, RCX, RDX", "CR16 to CR19", "The four segment registers"],
  "The numbers up to 8 are control registers; these four are extras.",
  "19 is RDRAND, added for the crypto library. It tries 16 times and gives 0 if the CPU has none to offer. Ask CPUID leaf 1, ECX bit 30, first.",
  "`17 GETREG` is how DEPTH works.", C + "16 RSP, 17 DSP, 18 RFLAGS, 19 RDRAND")
q("ops", "How is each of the 64 opcodes written as one character?",
  "52 letters plus 12 punctuation marks", ["64 letters of different alphabets", "Letters plus the digits 0 to 9", "Only capitals, some twice"],
  "A to Z, a to z, and a dozen signs.",
  "Digits are free for numbers. Other punctuation marks, like `+ - = [ ]`, are macros for common combinations.",
  "52 + 12 = 64.", R + "12 punctuation marks")
q("ops", "Why does SETREG with selector 16 need care?",
  "It moves RSP, where the return addresses are", ["It erases the disk", "It switches the interrupts off", "It only works in ring 3"],
  "You pull the note with the way home out from under yourself.",
  "After `mov rsp,rax`, the next RET pops whatever is at the new place. Task switching does this on purpose, together with RBX, through CTXSW.",
  "Selector 17 moves the data stack pointer: the shell uses it to clean up.", "tools/coders_ops.py|Writing 17 moves the ")

explain("ops", "Name the groups the 64 opcodes fall into, with an example from each.",
  ["Stack: DUP, SWAP", "Arithmetic and bits: ADD, AND", "Compare: EQ, LT", "Control: JMP, CALL, HALT", "Memory: FETCH, STORE", "Port I/O: INB, OUTB", "CPU / system: CLI, LIDT, CTXSW"],
  "Nine opcodes shuffle the stack (LIT, DUP, SWAP ...). Seven calculate (ADD to NEG) and seven work on bits (AND, SHL ...). Five compare. Six control the flow (JMP, JZ, JNZ, CALL, RET, HALT). Ten use memory, in four sizes plus MOVE and FILL. Six do port I/O. The last fourteen control the CPU itself: interrupts, descriptor tables, control registers, MSRs, CPUID and context switching. 9+7+7+5+6+10+6+14 = 64.",
  R + "## The 64 opcodes")
explain("ops", "Explain how DUP, SWAP, OVER and ROT differ, using `1 2 3`.",
  ["DUP copies the top: 1 2 3 3", "SWAP exchanges the top two: 1 3 2", "OVER copies the second: 1 2 3 2", "ROT brings the third up: 2 3 1"],
  "Starting from 1 2 3 with 3 on top. DUP copies the top, giving 1 2 3 3. SWAP exchanges the top two, giving 1 3 2. OVER copies the second one to the top, giving 1 2 3 2. ROT takes the third from below and puts it on top, giving 2 3 1. DUP and OVER make the stack longer; SWAP and ROT only rearrange it.",
  C + "# stack\n")
