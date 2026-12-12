from .dsl import q, t, order, explain
R = "README.md|"; C = "CATG64.py|"

q("lang", "What does a bare number such as `42` do in a `.aa` program?",
  "Pushes 42 onto the data stack", ["Jumps to line 42", "Prints 42", "Stores 42 in memory cell 42"],
  "Writing a number means \"put this on the pile\". Everything else in the language works on that pile.",
  "The tokenizer makes a NUM token and the assembler turns it into a `LIT` item, exactly as if you had written `K 42`.",
  "`42 PUTN CR` prints 42. `K 42 PUTN CR` is the same program.", C + 'if t.kind == "NUM":\n')
q("lang", "How do you call a routine named `FOO`?",
  "`FOO C`", ["`FOO B`", "`C FOO`", "`FOO R`"],
  "First say where (push the address), then say go (call it). Like everything here, the operand comes before the operation.",
  "A bare label pushes its address with `LIT`; `C` (CALL) pops the address and runs x86 `call rax`, which leaves a return address on the return stack.",
  "```\n5 SQ C PUTN H\n:SQ D M R\n```\nprints 25.", R + "FOO C = call FOO")
q("lang", "What is the difference between `D` and `d`?",
  "`D` is DUP, `d` is LIDT: single letters are case-sensitive", ["None, names ignore case", "`d` is DUP for bytes", "`d` is a label, `D` an opcode"],
  "There are 64 opcodes and only 26 letters, so capital and small letters each get their own job.",
  "For one-character words the tokenizer checks `word in ALL_SYMS` before any upper-casing. Longer names are upper-cased, so `putn` and `PUTN` match.",
  "`3 D M` is 9. `3 d` would try to load the interrupt table from address 3.", C + "case-sensitive: d is LIDT, D is DUP")
q("lang", "How long must a label or constant name be, at least?",
  "2 characters", ["1 character", "3 characters", "There is no minimum"],
  "All 52 single letters are already opcodes, so a one-letter name would be ambiguous.",
  "`define()` raises \"is an opcode or macro name\" for a one-character name found in `ALL_SYMS`. `.const` gives the clearer message \"constant names need 2+ characters\".",
  "`:L` is rejected; `:LP` is fine.", C + "constant names need 2+ characters")
q("lang", "Which line defines a 64-bit variable called COUNT, starting at 0?",
  "`:COUNT .quad 0`", ["`.const COUNT 0`", "`COUNT 0 T`", "`:COUNT .zero 1`"],
  "A label is a sticky note on a spot in memory; `.quad 0` puts eight zero bytes at that spot.",
  "`.const` makes an assemble-time number with no storage. `.zero 1` reserves one byte, so a 64-bit STORE there would overwrite the seven bytes after it.",
  "```\n5 COUNT T\nCOUNT F PUTN H\n:COUNT .quad 0\n```\nprints 5.", R + ".byte 1 2")
q("lang", "Where does `0 COUNT T` put what?",
  "The value 0 into the variable COUNT", ["COUNT's value into address 0", "The address of COUNT into cell 0", "A zero-length string at COUNT"],
  "Value first, then where. Read it as \"zero into COUNT\".",
  "STORE is `( q addr -- )`: the address is on top. The template loads the address from `[rbx]` and the value from `[rbx+8]`.",
  "`7 COUNT T COUNT F` leaves 7 on the stack.", C + '("T",  "STORE"')
q("lang", "What does `\"hello\"` on its own in a program do?",
  "Prints hello", ["Pushes the address of hello", "Stores hello in memory and nothing else", "Defines a label hello"],
  "A quoted string is a whole instruction here: \"say this\".",
  "It becomes three items: `LIT` (address of the text), `LIT __PUTS`, `CALL`. The text itself goes at the end of the program with a 0 byte after it.",
  "`\"hi\\n\" H` prints hi and a new line.", C + 'if t.kind == "STR":\n                p.items')
q("lang", "How do you push the *address* of a string without printing it?",
  "`&\"text\"`", ["`\"text\"`", "`*\"text\"`", "`K \"text\"`"],
  "The `&` says: do not read it aloud, just tell me where it is written.",
  "`&\"` makes an SADDR token, assembled to one `LIT` whose reference is the string's label. Identical strings share one copy through `string_label()`.",
  "`&\"abc\" STRLEN PUTN` prints 3.", C + 'if t.kind == "SADDR":\n                p.items')
q("lang", "What number means *true* in CATG64?",
  "1 from comparisons, though a jump accepts any non-zero value", ["-1 (all bits set)", "Only 255", "0, as in a shell exit code"],
  "Comparisons answer 1 for yes and 0 for no. When a jump asks \"is it true?\", anything but 0 counts.",
  "The compare templates use `setcc cl` after `xor ecx,ecx`, so the result is exactly 0 or 1. JZ and JNZ run `test rcx,rcx`, which only looks at zero or non-zero.",
  "`3 3 E` gives 1. `7 LP *` jumps, because 7 is not 0.", C + "# compare (true = 1)")
q("lang", "What does `'A'` push?",
  "65, the character's code", ["The address of the letter A", "The opcode ADD", "A copy of the second stack item"],
  "Letters are numbers to a computer. In quotes you get the number for that letter.",
  "The tokenizer sees `'`, one character and `'` and makes a NUM token with `ord()`. A `'` that is not part of such a triple is the PICK opcode.",
  "`'A' PUTN` prints 65; `'A' PUTC` prints A.", C + "is a character literal; a lone ' is PICK")
q("lang", "In `5 -3 A`, what is `-3`?",
  "The number minus three", ["The DEC macro and then 3", "The NEG opcode and then 3", "A syntax error"],
  "A minus sign glued to a digit is a negative number. On its own it means \"subtract one\".",
  "The tokenizer tests `ch == \"-\"` followed by a digit before it looks at symbols. A lone `-` is in `MACRO_SYMS` as DEC, which expands to `K 1 S`.",
  "`5 -3 A` leaves 2. `5 - 3 A` is 5-1+3 = 7.", C + '(ch == "-" and i + 1 < n and src[i+1].isdigit())')
q("lang", "What is the difference between `.string \"x\"` and `.ascii \"x\"`?",
  "`.string` adds a 0 byte at the end", ["`.ascii` adds a 0 byte at the end", "`.string` stores 16-bit characters", "`.ascii` prints it, `.string` stores it"],
  "The 0 byte is a full stop: it tells PUTS where to stop reading.",
  "One line of `directive()` handles both: `latin1(text) + (b\"\\0\" if d == \"string\" else b\"\")`.",
  "`:MSG .string \"hi\"` then `MSG PUTS` is safe. With `.ascii`, PUTS would run on into whatever follows.", C + 'if d in ("string", "ascii"):')
q("lang", "What does `.quad LABEL` store?",
  "The label's 64-bit address", ["The 8 bytes found at the label", "The label's name as text", "The label's line number"],
  "It writes down where something is, so the program can look it up later. This is how tables of routines are made.",
  "If the name is not a constant, the directive makes an `addr` item. `codegen` fills it with the target's final address, 8 bytes, little-endian.",
  "```\n:TAB .quad ONE_R TWO_R\n```\n`TAB 8 A F C` calls TWO_R.", C + 'p.items.append(Item("addr", ref=a.value')
q("lang", "Why can't you put a label inside a `.macro`?",
  "Each use would define the same label again", ["Macros may only hold numbers", "Labels are case-insensitive", "Macros are expanded after labels are resolved"],
  "A macro is pasted in wherever you use it. Use it twice and you would have two places with one name.",
  "`directive()` raises \"labels are not allowed inside macros\" while collecting the body. `define()` would reject the second copy anyway.",
  "Put a loop in a routine and call it, and keep macros for straight-line code.", C + "labels are not allowed inside macros")
q("lang", "Where does `.include \"file.aa\"` look for the file?",
  "Next to the including file, then in `lib/`", ["Only in `lib/`", "In every folder on your PATH", "In `examples/`, then `lib/`"],
  "Close to home first, then the shared library shelf.",
  "`for cand in (os.path.join(base, name), os.path.join(LIB_DIR, name))`. A file is only read once: its real path goes into `included`.",
  "The games use this to share `games.inc`, `bio.inc` and `ops.inc`.", C + "for cand in (os.path.join(base, name)")
q("lang", "What happens if a program includes the same file twice?",
  "The second include is ignored", ["Every label is defined twice and it fails", "The newer copy replaces the older one", "Its data is stored twice"],
  "The assembler remembers which files it has read and does not read them again.",
  "`include()` returns at once if `os.path.realpath(path)` is already in `p.included`, so no include guards are needed.",
  "Two libraries can both include `std.aa` safely.", C + "if real in self.p.included: return")
q("lang", "What does the macro `&` (NIP) do to `( a b )`?",
  "Leaves only b", ["Leaves only a", "Leaves b a b", "Leaves a AND b"],
  "It nips out the one underneath and keeps the top.",
  "NIP expands to `SWAP DROP`: `( a b -- b a -- b )`.",
  "`1 2 & PUTN` prints 2, and the 1 is gone.", C + '"NIP": "SWAP DROP"')
q("lang", "What does `` ` `` (TUCK) do to `( a b )`?",
  "`b a b`: a copy of the top goes underneath", ["`a b a`", "`a a b`", "`b b a`"],
  "It tucks a copy of the top under the second item, like tucking in a blanket.",
  "TUCK expands to `SWAP OVER`: `( a b -- b a -- b a b )`.",
  "`1 2 TUCK` leaves 2 1 2.", C + '"TUCK": "SWAP OVER"')
q("lang", "How would you write \"not equal\"?",
  "`E N`, or the macro `=` (NE)", ["`E \\`", "`X E`", "`L G O N`"],
  "Ask \"are they equal?\" and flip the answer.",
  "NE expands to `EQ NOT`. `E \\` is wrong: INV flips all 64 bits, so 1 becomes -2, which still counts as true.",
  "`3 4 =` gives 1; `3 3 =` gives 0.", C + '"NE": "EQ NOT"')
q("lang", "Why does `x N N` turn any non-zero number into exactly 1?",
  "The first NOT gives 0 for non-zero, the second turns that 0 into 1", ["NOT halves the number each time", "Two NOTs cancel and return x", "It keeps only the lowest bit"],
  "First question: \"is it zero?\" No. Second question: \"is that answer zero?\" Yes, so 1.",
  "NOT is logical: `( a -- a==0 )`. Unlike INV, applying it twice does not give the original back. The macro is called BOOL.",
  "`7 N N` is 1, `0 N N` is 0.", C + '"BOOL": "NOT NOT"')
q("lang", "Which loop prints 3 2 1?",
  "`3 :LP D PUTN 1 S D LP * !`", ["`3 :LP PUTN 1 S LP *`", "`3 :LP D PUTN 1 S LP * !`", "`3 :LP D PUTN 1 S D LP J !`"],
  "Keep a copy for printing (D), count down (1 S), keep a copy for the test (D), and go round while it is not 0.",
  "PUTN eats one copy and `*` (JNZ) eats the flag, so each needs its own DUP. The final `!` removes the 0 left on the stack.",
  "Leave out the second D and the counter itself is used up by the jump.", R + "jump if flag!=0")
q("lang", "You write `flag SKIP J`. When does it jump to SKIP?",
  "When the flag is 0", ["When the flag is 1", "Always", "When the flag is negative"],
  "J means \"jump if zero\". Read it as: unless the flag is true, skip ahead.",
  "JZ pops the address and the flag, then `test rcx,rcx / jnz .skip / jmp rax`.",
  "`x 0 L SKIP J \"negative\" :SKIP` prints only for negative x.", C + '"JZ":    "mov rax')
q("lang", "Which of these is a hexadecimal literal?",
  "`0x2A`", ["`2Ah`", "`$2A`", "`#2A`"],
  "`0x` in front means base 16. `0b` in front means base 2.",
  "`#` starts a comment and `$` is the RAND macro, so neither could mark a number. The tokenizer calls `int(body[2:], 16)`.",
  "`0x2A`, `42` and `0b101010` are the same number.", C + 'if lb.startswith("0x")')
q("lang", "What must be true of `{` and `}` inside a routine?",
  "Every `{` is undone by a `}` before `R`", ["They must be on the same line", "They may only be used in a loop", "There may be only one pair"],
  "The return address sits on the same pile. Leave something on top of it and the routine goes \"home\" to a nonsense address.",
  "TOR is x86 `push rax` and RFROM is `pop rax` on RSP, the stack `call` and `ret` use. An extra value there becomes RET's target.",
  "`{ 10 M } A R` is balanced: park, work, take back, return.", "tools/coders_ops.py|must be taken off with <code>}</code>")
q("lang", "What does `.zero 16` do?",
  "Reserves 16 bytes of zeros", ["Reserves 16 64-bit cells", "Clears 16 stack items", "Skips 16 lines"],
  "It leaves a blank space of that many bytes, ready to write in.",
  "It makes a `zero` item. `layout` adds n to the address and `codegen` writes `bytes(n)`. In a genome it costs three codons or so however long it is.",
  "`:VENDOR .zero 16` in `hello.aa` holds the CPU's 12-letter name and the 0 at its end.", C + 'elif it.kind == "zero": out += bytes(it.n)')
q("lang", "Which names may a program define itself?",
  "Any that are not an opcode, alias, macro or already defined", ["Any at all, the newest wins", "Only names starting with `__`", "Only names in capitals"],
  "Words the language already uses are taken.",
  "`RESERVED` is the set of opcode names, aliases and macros. `define()` also checks labels, constants and user macros. The library uses `__NAMES` to stay out of your way.",
  "`:DUP` fails; `:DUPE` is fine.", C + "RESERVED = set(OP_NAMES)")
q("lang", "Are the labels `:Loop` and `LOOP` the same name?",
  "Yes, names longer than one character ignore case", ["No, names are always case-sensitive", "Only inside one file", "Only if both are constants"],
  "Long names can be shouted or whispered; it is the same name.",
  "The tokenizer calls `.upper()` on labels and words. Only single characters keep their case.",
  "`:Loop 1 loop B` jumps to itself.", R + "Names are case-insensitive, but single characters are not")
q("lang", "What does `.const SIZE 512` cost in the finished program?",
  "Nothing by itself: it is only a number the assembler knows", ["8 bytes of memory", "One LIT at the start of the program", "512 bytes"],
  "It is a nickname for a number. The nickname never reaches the machine, only the number does.",
  "The value goes into `p.consts`. Each *use* becomes a `LIT` with that immediate, 17 bytes of x86.",
  "`SIZE 2 M` is exactly `512 2 M`.", C + 'if d == "const":')
t("lang", "What does this leave on the stack? (type the numbers, bottom first)", ["9 4"],
  "`@` (ROT) brings the third item to the top.",
  "ROT is `( a b c -- b c a )`: 4 5 9 becomes 5 9 4. Then `@` again gives 9 4 5, and `!` drops the 5.",
  "Two ROTs are the NROLL macro, a rotation the other way.", C + '"NROLL": "ROT ROT"', code="4 5 9 @ @ !")
t("lang", "Type the single character that starts a comment.", ["#"],
  "Everything after it on that line is for people, not for the machine.",
  "The tokenizer skips from `#` to the next newline without making a token.",
  "`D M   # squared`", C + 'if ch == "#":')
t("lang", "Which directive ends a `.macro`? (with its dot)", [".endm", "endm"],
  "`.macro NAME` opens, `.endm` closes, and the body goes on the lines in between.",
  "If the stream ends first you get \".macro NAME has no .endm\". An `.endm` alone is an error too.",
  "```\n.macro SQUARE\n  D M\n.endm\n7 SQUARE PUTN\n```", C + ".endm without .macro")

explain("lang", "Explain what a stack machine is and why CATG64 source reads \"backwards\".",
  ["Values are pushed on a stack", "Opcodes take their inputs from the top", "Results go back on the stack", "So operands come before the operation (postfix)"],
  "A stack machine has no named registers in its instructions. Numbers are pushed on a pile; an opcode takes what it needs from the top and puts its result back. Because the inputs must already be there, you write them first: `2 3 A` means push 2, push 3, add. This is postfix, or reverse Polish, order. It needs no brackets and no operator precedence, and every opcode can be a single symbol, and so a single codon.",
  R + "a stack machine with one-letter opcodes")
explain("lang", "Explain the difference between the data stack and the return stack.",
  ["Data stack holds values being worked on (RBX)", "Return stack holds return addresses (RSP)", "CALL pushes there, RET pops", "`{` and `}` move a value between them and must balance"],
  "The data stack is where your numbers live: every opcode reads and writes it, and RBX points at its top. The return stack is the CPU's own stack, with RSP at its top: CALL puts the address to come back to there, and RET takes it off. `{` (TOR) parks a number on the return stack and `}` (RFROM) takes it back. If you leave one parked when the routine reaches R, the CPU treats your number as an address and jumps into nowhere.",
  "runtime.asm|RBX = data stack pointer")
explain("lang", "Explain how an if/else is written in CATG64.",
  ["Compute a flag", "Push a label and use J to skip the true part when false", "End the true part with a jump over the else", "Labels mark the two places"],
  "First leave a flag on the stack, for example `x 0 L`. Then `ELSE_PART J` jumps away if the flag is 0, so the code right after it is the \"then\" part. That part ends with `DONE B`, an unconditional jump over the else. `:ELSE_PART` marks the alternative, and `:DONE` is where both meet. J and B consume what they take, so if you need the tested value later, duplicate it with D before the comparison.",
  C + '("J",  "JZ"')
explain("lang", "Explain why a program's strings end with a 0 byte and who adds it.",
  ["PUTS walks memory until it finds 0", "The length is not stored", "The assembler adds it for \"text\", &\"text\" and .string", "`.ascii` and `.byte` do not"],
  "Memory does not know where a text ends, so the language uses a convention: a 0 byte marks the end. `PUTS` fetches a byte, stops if it is 0, else prints it and moves on. For `\"text\"`, `&\"text\"` and `.string` the assembler adds that byte. `.ascii` and `.byte` store exactly what you wrote, which is right for fixed-size fields but makes PUTS run on into the next data.",
  "lib/std.aa|zero-terminated string")
