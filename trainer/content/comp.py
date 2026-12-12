from .dsl import q, t, order, explain
C = "CATG64.py|"; R = "README.md|"

q("comp", "What does `tokenize()` return?",
  "A list of tokens, each with kind, value and position", ["x86 machine code", "A tree of expressions", "A dictionary of labels"],
  "It chops the text into words and notes where each one was, like a reader underlining words in a sentence.",
  "Each `Token` has `kind` (NUM STR SADDR LABEL DIR WORD SYM), `value`, `file`, `line` and `col`. The position is kept so later errors can say `file:line:col`.",
  "`:LP 5 D` becomes LABEL LP, NUM 5, SYM D.", C + "def tokenize(src")
q("comp", "Which token kind is `.quad`?",
  "DIR", ["WORD", "LABEL", "SYM"],
  "A dot and then letters is a directive: an instruction to the assembler, not to the CPU.",
  "A `.` followed by a letter makes a DIR token, lower-cased. A lone `.` is the ABS macro symbol.",
  "`.quad 5` is DIR quad, NUM 5.", C + 'toks.append(Token("DIR"')
q("comp", "Why does the assembler need no separate grammar or syntax tree?",
  "Each token can be assembled on its own, in order", ["The tree is built by nasm", "Python's parser reads `.aa` files", "The tree is stored in the genome"],
  "There are no brackets, no precedence, no nested sentences. Read a word, write its code, read the next.",
  "Postfix code is already in evaluation order. `Assembler.run()` is one loop over tokens that appends items.",
  "`2 3 A 4 M` needs no rules to know it is (2+3)*4.", C + "def run(self):\n        p, s")
q("comp", "How are macros expanded?",
  "Their tokens are pushed on the stream and read next", ["By replacing text before tokenizing", "By nasm's preprocessor", "At run time, through a table"],
  "The assembler puts the book it is reading aside, reads the macro's little page, then picks the book up again.",
  "`Stream` is a stack of token lists. `expand()` pushes the macro's tokens, stamped with the position of the use, so errors point at your line.",
  "`=` pushes the tokens of `EQ NOT`.", C + "def expand(self, macro, t)")
q("comp", "What stops a macro that uses itself from running forever?",
  "An error once the stream stack is over 200 deep", ["A 10-second timeout", "Macros are only expanded once", "Python's recursion limit, silently"],
  "The assembler counts how many pages deep it is and gives up at 200.",
  "`if len(self.s.stack) > 200: raise CATGError(\"... macros nest too deeply\")`.",
  "`.macro AA2` with a body of `AA2` gives \"macro AA2 nests too deeply\".", C + "macros nest too deeply")
q("comp", "What is an `Item`?",
  "One piece of the program: an opcode, data, zeros, alignment or an address", ["A line of source text", "One x86 instruction", "A 512-byte disk sector"],
  "The whole program becomes a list of building blocks. Most are opcodes, some are data.",
  "`kind` is `op`, `data`, `zero`, `align` or `addr`. An op also has a `name`, maybe an `imm`, a `ref` (unresolved name) and a `target`.",
  "`:X .quad 5` adds one data item of 8 bytes.", C + "class Item:")
q("comp", "While assembling, what does `labels` map a name to?",
  "The index of the next item in the list", ["Its final memory address", "Its line number", "Its codon"],
  "It remembers \"the 57th block\", not \"street address 0x1000390\", because the addresses are not known yet.",
  "`p.labels[t.value] = len(p.items)`. Addresses come later from `layout()`. Indexes also make genomes relocatable and let `appify` insert items.",
  "If LP is item 3, then `K LP` ends up as the address `addrs[3]`.", C + "p.labels[t.value] = len(p.items)")
q("comp", "How can a program jump to a label defined further down?",
  "The name is stored as a `ref` and resolved after all source is read", ["It can't; labels must come first", "The assembler reads the file backwards", "The CPU looks the name up while running"],
  "It leaves a blank with the name on it, and fills in the blanks at the end.",
  "The LIT gets `ref=name`. After the run, `resolve()` sets `target` to the label's item index or collects the name as missing.",
  "`DONE B ... :DONE` works.", C + "def resolve(prog: Program)")
q("comp", "How does the compiler know which library files a program needs?",
  "It assembles, sees which `__NAMES` are missing, and adds files that define them", ["You list them in a header", "It always links everything in `lib/`", "It reads `import` lines"],
  "It tries, notices what is missing, fetches exactly those books and tries again.",
  "`assemble()` loops: `attempt(libs)` returns the missing names; `lib_labels()` finds `:__NAME` definitions by regex; matching files are added in `LIB_FILES` order.",
  "Using `PUTN` expands to `__PUTN C`, so `std.aa` is pulled in.", C + "add = [l for l in LIB_FILES")
q("comp", "Why is a `HALT` placed between your program and the library code?",
  "So a program that runs off its end doesn't fall into the library", ["The CPU needs a stop codon every 4 KB", "To align the library to 16 bytes", "To mark where strings start"],
  "Without a wall there, running past your last line would mean running through someone else's code.",
  "It is the `<std guard>` item, added before the libraries' items. Machine code has no natural end; the CPU runs whatever bytes come next.",
  "`1 PUTN` with no H prints 1 and then stops at the guard.", C + '<std guard>')
q("comp", "What does `layout()` compute?",
  "The address of every item", ["The bytes of every item", "The order of the sections", "The window layout of the GUI"],
  "It walks down the street and gives each building block its house number.",
  "It adds `OP_SIZE[name]`, `len(data)`, `n`, padding or 8 to a running address from the base. It can do this before any code exists because every opcode has a fixed size.",
  "With the base 0x1000000, `K 5 D` puts D at 0x1000011, since LIT is 17 bytes.", C + "def layout(items")
q("comp", "Why can addresses be computed in a single pass?",
  "Every opcode's template has a fixed length", ["Python sorts the items first", "All opcodes are 8 bytes long", "Jumps are always short"],
  "If every block's size is known beforehand, you can number the houses before building them.",
  "Many assemblers must choose short or long jumps and repeat until stable. Here every jump goes through an address on the stack, loaded by a LIT that is always 17 bytes.",
  "DROP is always 4 bytes, GETREG always 118.", C + "OP_SIZE = {k: len(v)")
q("comp", "In `codegen`, what does `code[2:10] = ...` do for a LIT?",
  "Writes the 8-byte value into the copied template", ["Cuts the opcode out of the code", "Skips the boot signature", "Sets bits 2 to 10 of RAX"],
  "The template is a form with one blank line. This fills in the blank.",
  "The template starts `48 B8`, which is `mov rax, imm64`; the immediate is the next eight bytes, little-endian, masked with `M64`.",
  "`K 1` gives `48 b8 01 00 00 00 00 00 00 00 ...`.", C + "code[2:10] =")
q("comp", "What does `(-a) % it.n` calculate for `.align`?",
  "How many padding bytes reach the next multiple of n", ["The remainder of a divided by n", "The previous multiple of n", "The number of items left"],
  "How many steps until the next round number.",
  "Python's `%` is never negative for a positive divisor, so `(-a) % n` is 0 when a is already aligned, and otherwise n minus the remainder.",
  "a = 13, n = 8: (-13) % 8 = 3, and 13 + 3 = 16.", C + 'elif it.kind == "align": a += (-a) % it.n')
q("comp", "What does masking with `M64` do to a negative number?",
  "Gives its 64-bit two's-complement pattern", ["Makes it positive by dropping the sign", "Sets it to 0", "Raises an error"],
  "Python's numbers are endless; the CPU's are 64 bits. The mask cuts the number to size, and -1 comes out as all ones.",
  "`-1 & ((1<<64)-1)` is 0xFFFFFFFFFFFFFFFF. `to_bytes(8)` would fail on a negative number without it.",
  "`K -1` is `48 b8 ff ff ff ff ff ff ff ff`.", C + "M64 = (1 << 64) - 1")
q("comp", "Where do the x86 bytes for each opcode come from?",
  "From `TEMPLATE_HEX`, made ahead of time from `TEMPLATE_ASM` with nasm", ["nasm runs each time you compile", "They are downloaded", "Python's `struct` module makes them"],
  "Someone cooked them in advance, so you can compile without owning the kitchen.",
  "`tools/regen.py` assembles the text with nasm and writes the hex into the BLOBS block. `selftest` checks that the two still match.",
  "`\"ADD\": \"488b034883c308480103\"`", C + "The bytes live in the BLOBS block below")
q("comp", "What does `build_image()` write into bytes 3 to 14 of the boot sector?",
  "Sector counts, the wanted screen size and the bundle's address", ["The program's name", "The 0x55AA signature", "The first opcode"],
  "A note for the boot loader: how much to load, how big the screen should be, and where the extra programs go.",
  "Offset 3: runtime sectors. 5: kernel + bundle sectors. 7 and 9: width and height. 11: the bundle's address as a dword, or 0. `runtime.asm` declares the same fields.",
  "For a runtime of 0x2200 bytes, offset 3 holds 17.", C + "rt[3:5] =")
q("comp", "Why is the code padded with `(-len(code)) % 512` bytes?",
  "Disks are read in 512-byte sectors", ["The CPU fetches 512 bytes at a time", "To leave room for labels", "For the page tables"],
  "A disk only hands out whole boxes of 512 bytes, so the last box is filled up with zeros.",
  "The bundle must start on a sector boundary too, which is why `bundle_address()` uses the same padding.",
  "1,000 bytes of code get 24 more, making 2 sectors.", C + "code += bytes((-len(code)) % 512)")
q("comp", "Kernel plus built-in programs must fit in how much memory?",
  "16 MB", ["640 KB", "1.44 MB", "4 GB"],
  "They are loaded between 16 MB and 32 MB, so there are 16 MB of room.",
  "`PROGRAM_BASE` is 0x1000000 and `KERNEL_LIMIT` is 0x2000000. `build_image` raises an error that suggests high memory for big buffers.",
  "0x2000000 - 0x1000000 = 0x1000000 = 16,777,216 bytes.", C + "KERNEL_LIMIT = 0x2000000")
q("comp", "What does `appify()` change in a disk program?",
  "Kernel routines are called through a table, and HALT ends the program", ["It compresses the code", "It removes all comments", "It adds a window and an icon"],
  "A disk program borrows the kernel's routines instead of carrying its own, and \"stop\" means \"back to the shell\".",
  "A reference to an API name becomes `LIT slot, FETCH`. HALT becomes `LIT API_SLOT[__EXIT], FETCH, CALL`. Labels are remapped because items were inserted.",
  "`PUTN` becomes `K slot F C`.", C + "def appify(prog")
q("comp", "Why may names only be *appended* to `API_NAMES`?",
  "Programs built earlier hold the old slot numbers", ["Python lists can't be reordered", "The list must stay alphabetical", "The table is stored in ROM"],
  "Old programs remember \"routine number 5\". Renumber the routines and they would call the wrong one.",
  "Slot i lives at `API_TABLE + 8*i`, and that address is baked into every compiled program. It is the system's binary interface (ABI).",
  "Insert a name at the front and an old program's PUTN would call PUTS.", C + "Append only: the order is")
q("comp", "How does `codon_value()` turn a codon into a number?",
  "Two bits per base, first base highest: A=0 C=1 G=2 T=3", ["One byte per base", "By its place in the biology codon chart", "It counts the hydrogen bonds"],
  "Each letter is a digit in base 4, so three letters count from 0 to 63.",
  "`(BITS[c0] << 4) | (BITS[c1] << 2) | BITS[c2]`. AAA is 0 and TTT is 63.",
  "CAT = 1*16 + 0*4 + 3 = 19.", C + "def codon_value(c)")
q("comp", "A genome stores numbers as varints. What does 0x20 (bit 5) in a group mean?",
  "More groups follow", ["The number is negative", "This is the last group", "The number is a label"],
  "Each codon carries 5 bits of the number and a flag that says \"there's more\".",
  "A codon holds 6 bits: 5 of data, low group first, plus the continue bit. Small numbers take one codon, big ones several.",
  "40 = 01000 + 1*32: the first group is 8 with the flag set, the second is 1.", C + "def _varint(u, out)")
q("comp", "Why does the genome use *zigzag* for signed numbers?",
  "So small negative numbers stay short", ["To make the DNA coil", "To hide the sign", "To catch copying errors"],
  "It deals the numbers out in turn: 0, -1, 1, -2, 2 ... so being negative costs almost nothing.",
  "n ≥ 0 maps to 2n and n < 0 to -2n-1. A raw -1 as 64 bits would need 13 groups of 5 bits; zigzag makes it 1.",
  "-1 → 1, 1 → 2, -2 → 3.", C + "def _zz(v)")
q("comp", "In a genome, how can a LIT tell a number from a label?",
  "By the lowest bit: 0 for a number, 1 for an item index", ["Labels use a different codon", "Labels are written in lower case", "By the length of the number"],
  "One bit in front says which kind it is: a number, or \"the address of block number n\".",
  "`(it.target << 1) | 1` for a label, `_zz(imm) << 1` for a number. Storing the item index keeps a genome relocatable.",
  "`K 0` is AAA AAA: the LIT codon, then the varint 0.", C + "_varint((it.target << 1) | 1")
q("comp", "How does every packed CATG64 genome begin and end?",
  "`ATG` + 6 length codons ... `TAA`", ["`TAA` ... `ATG`", "`ATG` ... `TAG`, with no length", "`>` ... `;`"],
  "The start codon, how long it is, the program, and the stop codon: shaped like a gene.",
  "Six codons hold 36 bits of body length. `packed_body()` checks the length; that is how a genome is told apart from ordinary DNA.",
  "The shortest genome has 24 bases: ATG, 6 codons, TAA.", C + "def packed_body(bases)")
q("comp", "How is raw data stored in a genome?",
  "3 bytes become 4 codons", ["1 byte becomes 1 codon", "8 bytes become 1 codon", "Data can't be stored in a genome"],
  "Three bytes are 24 bits and a codon holds 6, so four codons fit exactly.",
  "It is base64 with codons as the digits. An `ATG` + 1 + length header comes first, and the data is padded to a multiple of 3.",
  "\"CAT\" (3 bytes) takes 4 codons plus its header.", C + "d = it.data + bytes((-len(it.data)) % 3)")
q("comp", "Why does `pack_items()` cut runs of zero bytes out of data?",
  "Zeros would become long runs of A, which DNA synthesis can't make", ["Zeros crash the CPU", "To make the machine code faster", "Zeros can't be stored as DNA"],
  "Eight zero bytes would read AAAAAA... and the machines that write DNA stutter on that.",
  "A zero byte group encodes as AAA. A `zero` item is a few codons however long the run is, and `codegen` writes the same bytes, so the machine code doesn't change. The minimum run is 4.",
  "One `.quad` of a small number would give about 12 AAA codons in a row.", C + "PACK_MIN_ZEROS = 4")
q("comp", "In *gene mode*, what happens to a codon like TTA (JMP)?",
  "It is replaced by a harmless opcode with the same stack effect", ["It jumps as usual", "The program stops", "The codon is deleted"],
  "Real DNA was never written as a program. Anything that could run wild is swapped for something safe.",
  "`GENE_SAFE` maps JMP to DROP, HALT to START, INB to DROP + 0xFF and so on. The stack depth stays predictable.",
  "RET (TAG) becomes START, so stop codons don't stop a gene.", C + "GENE_SAFE = {")
q("comp", "How does gene mode keep memory writes safe?",
  "Addresses are folded into a 4 KB sandbox", ["Writes are ignored", "It asks first", "Memory is copied before each write"],
  "However wild the address, it always lands inside one small sandpit.",
  "Before each memory opcode it adds `LIT 0xFF8, AND, LIT GENE_SANDBOX, ADD`. The mask keeps 8-byte alignment too.",
  "Any address becomes 0xDFF000 to 0xDFFFF8.", C + "GENE_SANDBOX = 0xDFF000")
q("comp", "Why can gene mode know the stack depth at every codon?",
  "Genes have no jumps, so the path is a straight line", ["It runs the gene once first", "The depth is stored in the DNA", "The CPU reports it"],
  "With no turns in the road, you can work out where you'll be at every step.",
  "With jumps removed, depth is just the sum of fixed effects (`GENE_EFFECT`). If a codon needs more than there is, zeros are pushed first.",
  "A gene starting with AAG (ADD) first gets two zeros.", C + "depth is known at every codon")
q("comp", "How does the emulator know the program has returned?",
  "It starts with a fake return address, `EXIT_SENTINEL`, on the return stack", ["It checks for the last line", "It waits for a timeout", "It looks for TAA in memory"],
  "It leaves a note at the bottom of the pile: \"if you get back to here, you're done\".",
  "The sentinel 0xFFFFFFFFFFFF0000 is never a real code address. `jump()` raises `Stop(\"program returned\")` when it sees it. `ISR_SENTINEL` does the same for interrupt handlers.",
  "A top-level `R` ends the run.", C + "EXIT_SENTINEL = ")
q("comp", "What does `python3 tests/fuzz.py` compare?",
  "The emulator with the real machine code run on your CPU", ["Two versions of Python", "The manual with the code", "VirtualBox with QEMU"],
  "It invents random programs and checks that the pretend machine and the real one agree.",
  "`tests/harness.c` runs the generated x86-64 in a Linux process. Stacks and memory must match exactly.",
  "`python3 tests/fuzz.py 2000 1` runs 2,000 random programs.", R + "random programs: emulator vs native x86-64")
q("comp", "You changed an opcode's template in `TEMPLATE_ASM`. What next?",
  "Run `tools/regen.py`, then `selftest` and the fuzzer", ["Nothing, it is live", "Edit `TEMPLATE_HEX` by hand", "Reinstall Python"],
  "The text is only the recipe. You still have to bake the bytes and taste them.",
  "`regen.py` rewrites the BLOBS block with nasm. Without it the compiler keeps using the old bytes, and `selftest` reports the mismatch.",
  "`python3 tools/regen.py && python3 CATG64.py selftest && python3 tests/fuzz.py`", R + "python3 tools/regen.py && python3 CATG64.py selftest")
q("comp", "Which command turns `hello.aa` into DNA?",
  "`python3 CATG64.py compile hello.aa -o hello.fa`", ["`python3 CATG64.py build hello.aa -o hello.fa`", "`python3 CATG64.py run hello.aa`", "`python3 CATG64.py disk hello.aa`"],
  "`build` makes a bootable disk, `compile` makes a genome, `run` emulates.",
  "An image built from the genome is byte-identical to one built from the source.",
  "Then `python3 CATG64.py run hello.fa` runs the DNA.", C + ".aa -> genome FASTA")
t("comp", "How many bytes does one `LIT` take in the compiled program?", ["17"],
  "Two bytes of instruction, eight bytes of number, and seven to push it.",
  "`mov rax, imm64` is 10 bytes, `sub rbx,8` is 4 and `mov [rbx],rax` is 3.",
  "`48b8 0000000000000000 4883eb08 488903`", C + '"LIT": "48b8')
t("comp", "Which number does the codon CAT have? (A=0 C=1 G=2 T=3)", ["19"],
  "Read it as a base-4 number: 1, 0, 3.",
  "1*16 + 0*4 + 3*1 = 19. That is the codon's 6-bit value in a genome, and is not the opcode byte (SHL is 0x15).",
  "AAA = 0, TTT = 63.", C + "def codon_value(c)")
t("comp", "Zigzag-encode -3. What do you get?", ["5"],
  "The order is 0, -1, 1, -2, 2, -3: count from 0 and -3 is number 5.",
  "For n < 0 it is -2n - 1, so 6 - 1 = 5.",
  "3 becomes 6.", C + "return (v << 1) if v >= 0")

order("comp", "Put the steps of compiling `hello.aa` into a disk image in order.",
  ["Tokenize the text", "Assemble tokens into items", "Add the library files it needs", "Resolve names to item indexes", "Lay out the addresses", "Generate the x86 bytes", "Join boot sector, runtime and code into an image"],
  "Words, then blocks, then missing parts, then addresses, then bytes, then the disk.",
  "`tokenize` → `Assembler.run` → the `assemble` loop with `lib_labels` → `resolve` → `layout` → `codegen` → `build_image`. (After libraries are added, the assembly is repeated from the start.)",
  C + "def build_image(items")
order("comp", "Put the parts of a packed genome in order.",
  ["ATG", "Six codons of length", "Opcode and data codons", "TAA"],
  "Start codon, how long, the program, stop codon.",
  "`\"ATG\" + head + body + \"TAA\"` in `items_to_dna()`.",
  C + 'return "ATG" + ""')

explain("comp", "Explain how CATG64 turns one letter of source into machine code.",
  ["Tokenizer makes a SYM token", "Assembler maps it to an opcode name and appends an Item", "layout gives it an address from its fixed size", "codegen copies its x86 template and fills in the value"],
  "Take `D`. The tokenizer makes a SYM token with its line and column. The assembler looks it up in `SYM_TO_OP`, finds DUP and appends an op item. `layout()` gives the item an address: each opcode has a fixed size, 10 bytes for DUP, so addresses are a running sum. `codegen()` then copies DUP's ready-made x86 bytes from `TEMPLATES`. If the opcode has an immediate, as LIT and INT do, the value is written into the copy. There is no optimiser: the same opcode always gives the same bytes.",
  C + "def codegen(items")
explain("comp", "Explain why CATG64 uses fixed templates instead of optimised code, and what that costs.",
  ["Simple and predictable", "Addresses known in one pass", "Code can be decoded back to opcodes (debugger, emulator)", "Costs speed: values go through memory between opcodes"],
  "Each opcode always produces the same bytes. That makes the compiler tiny, lets `layout` compute addresses in one pass, lets the debugger and emulator recognise opcodes in memory, and means each template can be tested on its own. The cost is speed: every opcode loads its inputs from the memory stack and stores the result back, so `2 3 A` touches memory several times where an optimising compiler would use registers, or just write 5.",
  C + "x86-64 templates.  RBX = data stack")
explain("comp", "Explain how a program on disk can call the kernel's PUTN without knowing its address.",
  ["Kernel writes routine addresses to API_TABLE at 0xC00", "The order is fixed by API_NAMES", "The program fetches slot i and calls it", "Append-only keeps old programs working"],
  "The kernel and the program are built separately, so the program can't know where PUTN ended up. They agree on one fixed place: a table at 0xC00. Before starting a program, the kernel copies its routine addresses there in the order of `API_NAMES`. In the program, `appify()` turns `PUTN` into \"push the slot's address, fetch, call\". Since a slot's number never changes and new names only go at the end, old programs run on new kernels.",
  C + "Kernel routines a disk program can use")
explain("comp", "Explain the difference between running a packed genome and running a real gene.",
  ["A packed genome has ATG + length + codons + TAA and runs exactly", "Any other DNA runs in gene mode", "Unsafe opcodes are swapped and memory is sandboxed", "Underflow is prevented by pushing zeros"],
  "A packed genome is a program written as DNA: the length in its header checks out, so `packed_body()` accepts it and it runs just like the source. Human insulin was never meant as a program. In gene mode, reading starts after the first ATG and each codon becomes its opcode, but jumps, halts, port access and the like become harmless stand-ins, addresses are folded into 4 KB, and zeros are pushed when the stack would run empty. The gene always runs through to its end.",
  C + "def gene_items(text)")
