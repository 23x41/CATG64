from .dsl import q, t, order, explain
A = "runtime.asm|"; C = "CATG64.py|"

q("asm", "Which register points at the top of the data stack?",
  "RBX", ["RSP", "RAX", "RIP"],
  "RBX is the finger resting on the top card of your pile.",
  "The top item is at `[rbx]`, the next at `[rbx+8]`. RSP is taken by the return stack, because `call`, `ret` and interrupts always use it.",
  "`mov rax,[rbx]` reads the top of the stack.", A + "RBX = data stack pointer")
q("asm", "The stacks \"grow down\". What does pushing a value do to RBX?",
  "Subtracts 8", ["Adds 8", "Adds 1", "Leaves it alone"],
  "The pile hangs from the ceiling: each new item goes below the last one.",
  "A cell is 8 bytes. LIT does `sub rbx,8` and then `mov [rbx],rax`. DROP is simply `add rbx,8`.",
  "With RBX = 0x180000 (empty), one push makes it 0x17FFF8.", C + '"LIT":   "mov rax, strict qword 0')
q("asm", "Why does LIT move RBX *before* writing to `[rbx]`?",
  "An interrupt in between could overwrite anything below RBX", ["It is faster", "x86 forbids `mov [rbx-8],rax`", "So the flags are set"],
  "Reserve your seat first, then put your bag on it. Otherwise someone may sit down in between.",
  "An interrupt handler pushes its own values at RBX-8 and RBX-16. Data written below RBX before the move could be lost. The second rule is the mirror: never read a slot after RBX has moved above it.",
  "`sub rbx,8 / mov [rbx],rax` is safe at every instruction boundary.", C + "Rules that keep interrupts safe")
q("asm", "What does `xor eax, eax` do?",
  "Sets RAX to 0", ["Flips the bits of EAX", "Compares EAX with itself only", "Swaps the halves of EAX"],
  "Anything XORed with itself is 0. It is the short way to write \"zero\".",
  "It takes 2 bytes (`31 C0`). Writing a 32-bit register clears the upper 32 bits as well, so the whole of RAX is 0. It also changes the flags.",
  "INB uses it so the upper bits are clean before `in al,dx`.", C + "_IN = ")
q("asm", "In 64-bit mode, what happens to the top half of RAX after `mov eax, [rax]`?",
  "It becomes 0", ["It stays as it was", "It copies the sign bit", "It is undefined"],
  "Writing to the 32-bit half wipes the other half clean.",
  "Every write to a 32-bit register zero-extends into the 64-bit one. Writes to AL or AX don't, which is why the 8 and 16-bit fetches use `movzx`.",
  "FETCH32 of 0xFFFFFFFF gives 4294967295, not -1.", C + '"FETCH32": _LD.format')
q("asm", "What does `movzx eax, byte [rax]` do?",
  "Loads one byte and fills the rest with zeros", ["Loads one byte and copies its sign", "Loads 8 bytes", "Stores AL in memory"],
  "Takes one small thing and puts it in a big clean box.",
  "\"Move with zero-extend.\" Its sibling `movsx` would copy the sign bit. A plain `mov al,[rax]` would leave the old address in the upper bits.",
  "This is FETCH8, the opcode used to walk through strings.", C + '"FETCH8":  _LD')
q("asm", "`cmp [rbx],rax` followed by `setl cl`. What ends up in CL?",
  "1 if `[rbx]` is less than RAX, signed; else 0", ["The smaller of the two", "The difference", "1 if RAX is less than `[rbx]`"],
  "cmp asks the question, setl writes down the answer as 1 or 0.",
  "`cmp` subtracts and keeps only the flags. `setl` is true when SF ≠ OF. `setb` is the unsigned version (CF = 1), used by ULT.",
  "The template clears ECX first, as `setl` only writes one byte.", C + '"LT":    _CMP.format')
q("asm", "What is the difference between `setl` and `setb`?",
  "`setl` is signed less-than, `setb` unsigned below", ["`setl` works on 64 bits, `setb` on bytes", "`setb` sets a whole byte to 255", "They are the same instruction"],
  "\"Less\" knows about negative numbers, \"below\" doesn't.",
  "Intel's words: *less/greater* for signed, *below/above* for unsigned. The bits are the same; only the flags tested differ.",
  "-1 is less than 1, but it isn't below 1: unsigned, it is the largest number there is.", C + '"ULT":   _CMP.format')
q("asm", "What does `cqo` do before `idiv rcx`?",
  "Copies RAX's sign through all of RDX", ["Clears RCX", "Converts RAX to unsigned", "Checks for division by zero"],
  "idiv divides a double-wide number. cqo stretches your number to double width and keeps its sign.",
  "`idiv` divides RDX:RAX (128 bits). For a negative RAX, RDX must be all ones. The unsigned `div` in UDIVMOD uses `xor edx,edx` instead.",
  "RAX = -7 gives RDX = 0xFFFFFFFFFFFFFFFF.", C + '"DIV":   ("mov rcx')
q("asm", "Why does the DIV template test for a divisor of -1?",
  "The most negative number divided by -1 overflows and would fault", ["-1 is slower", "To round toward zero", "idiv can't handle negative numbers"],
  "There is one negative number with no positive twin, and dividing it by -1 asks for that twin.",
  "-2^63 / -1 = 2^63 doesn't fit in 64 bits, so `idiv` raises #DE, the same exception as dividing by zero. `neg` just wraps.",
  "`0x8000000000000000 -1 V` gives the same number back, with no crash.", C + "cmp rcx,-1")
q("asm", "What does `test rcx, rcx` check in the JZ template?",
  "Whether RCX is zero", ["Whether RCX is even", "Whether RCX is a valid address", "Whether RCX equals RAX"],
  "It looks at a number without changing it: is it zero?",
  "`test` does an AND and keeps only the flags. ZF is set if the result is 0. It is shorter than `cmp rcx,0`.",
  "`test rcx,rcx / jnz .skip / jmp rax`", C + '"JZ":    "mov rax')
q("asm", "What does `call rax` do?",
  "Pushes the address of the next instruction on RSP's stack and jumps to RAX", ["Jumps to RAX and saves nothing", "Calls the BIOS", "Pushes RAX on the data stack"],
  "It leaves a note saying where to come back to, then goes.",
  "It is a jump that first does `push` of RIP-after-the-call. `ret` pops that address back into RIP. The bytes are `FF D0`.",
  "This is the end of the CALL template.", C + '"CALL":  "mov rax')
q("asm", "Which single byte is `ret`?",
  "`C3`", ["`90`", "`F4`", "`CC`"],
  "The shortest way home: one byte.",
  "`90` is `nop` (START), `F4` is `hlt` (WAIT) and `CC` is `int3`, which the debugger uses for breakpoints.",
  "RET's whole template is `c3`.", C + '"RET": "c3"')
q("asm", "Many of the templates start with byte `48`. What is it?",
  "The REX.W prefix: use 64-bit operands", ["The number of bytes that follow", "The letter H for HolyGATC", "A lock prefix"],
  "A prefix that says: the full 64 bits, please.",
  "Without it, `8B 03` would mean `mov eax,[rbx]`. With it, `48 8B 03` is `mov rax,[rbx]`. `push`, `pop`, `call` and `ret` are 64-bit without it.",
  "`48 83 C3 08` is `add rbx,8`.", C + '"DROP": "4883c308"')
q("asm", "How is the 64-bit number 1 stored in memory on x86?",
  "`01 00 00 00 00 00 00 00`", ["`00 00 00 00 00 00 00 01`", "`01` only", "`31`"],
  "The small end goes first.",
  "x86 is little-endian: the least significant byte is at the lowest address. The compiler writes `to_bytes(8, \"little\")`. Network protocols do the reverse, so `lib/net.aa` has helpers for that.",
  "0x1234 as a word is `34 12`.", C + 'to_bytes(8, "little")\n            elif')
q("asm", "What does `rep movsb` do?",
  "Copies RCX bytes from [RSI] to [RDI]", ["Moves RSI into RDI, RCX times", "Fills [RDI] with AL", "Compares two strings"],
  "A whole photocopying job in one instruction.",
  "Each step copies one byte and moves both pointers by one, forwards if DF is clear and backwards if set. `rep stosb` is the filling version, used by FILL.",
  "The MOVE opcode is built on it.", C + '"MOVE":  ("mov rcx')
q("asm", "Why does MOVE sometimes set the direction flag with `std`?",
  "To copy backwards when the destination overlaps the end of the source", ["To copy faster", "To copy 8 bytes at a time", "To clear the source afterwards"],
  "Shuffling books one place to the right on a full shelf, you must start at the right end or you bury books you still need.",
  "If src < dst < src+n, a forward copy would overwrite source bytes before reading them. The template copies from the end and then restores `cld`, which the rest of the code expects.",
  "`BUF BUF 1 A 10 m` shifts 10 bytes up by one, safely.", C + "std\\nrep movsb\\ncld")
q("asm", "What does `lea rax, [rbx+8]` do?",
  "Puts the address rbx+8 in RAX without reading memory", ["Loads the 8 bytes at rbx+8", "Adds 8 to RBX", "Locks the address"],
  "It works out the address but doesn't open the door.",
  "\"Load effective address.\" GETREG 17 uses it to report the data stack pointer as it was before the selector was pushed.",
  "If RBX is 0x1000, RAX becomes 0x1008.", C + "lea rax,[rbx+8]")
q("asm", "What is the difference between `neg` and `not`?",
  "`neg` gives -x, `not` flips every bit", ["`neg` is for floats", "`not` gives 1 or 0", "They do the same"],
  "One flips the sign and the other flips the switches. They differ by exactly one.",
  "-x = ~x + 1 in two's complement. The opcodes are NEG (`~`) and INV (`\\`). The opcode called NOT is a logical test and uses `cmp` and `sete`.",
  "x = 5: neg gives -5, not gives -6.", C + '"NEG":   "neg qword [rbx]"')
q("asm", "Why does `shl qword [rbx], cl` with CL = 64 change nothing?",
  "The CPU uses only the low 6 bits of the count", ["64 is too large and faults", "CL holds only 5 bits", "Shifting by 64 gives 0, which equals the input"],
  "The shift dial goes from 0 to 63, then starts at 0 again.",
  "For 64-bit operands the count is masked with 63, and 64 & 63 = 0. The emulator copies this with `b & 63`.",
  "`1 64 <` is 1, not 0.", C + "_SHIFT = ")
q("asm", "What is the difference between `shr` and `sar`?",
  "`shr` brings in zeros, `sar` copies the sign bit", ["`shr` rotates", "`sar` shifts left", "`sar` is twice as fast"],
  "One fills the gap with zeros. The other keeps negative numbers negative.",
  "Arithmetic shift divides by 2^n and rounds toward minus infinity; logical shift is unsigned division. In CATG64 they are `>` and `a`.",
  "-8 sar 1 = -4; -8 shr 1 = 9223372036854775804.", C + '"SAR":   _SHIFT')
q("asm", "Where does the BIOS load the boot sector?",
  "0x7C00", ["0x0000", "0x100000", "0x1000000"],
  "An old promise: every PC BIOS puts the first 512 bytes there and jumps to them.",
  "The file says `ORG 0x7C00` so that its labels get the right addresses. The rest of the runtime follows at 0x7E00, 512 bytes later.",
  "0x7C00 + 0x200 = 0x7E00.", A + "ORG 0x7C00")
q("asm", "Which two bytes must end a boot sector?",
  "`55 AA`", ["`AA 55`", "`C3 90`", "`4D 5A`"],
  "A password on the last line. Without it the BIOS says \"no bootable disk\".",
  "`dw 0xAA55` is stored little-endian, so the bytes on disk are 55 and then AA, at offsets 510 and 511.",
  "`build_image` checks `rt[510:512] != b\"\\x55\\xAA\"`.", A + "dw 0xAA55")
q("asm", "What does `times 510-($-$$) db 0` do?",
  "Pads with zeros up to byte 510", ["Repeats the code 510 times", "Reserves a 510-byte stack", "Waits 510 cycles"],
  "Fills the rest of the page with blanks so that the signature lands in the right place.",
  "`$` is the current address and `$$` the start of the section, so `$-$$` is the size so far. If the code were longer than 510 bytes, nasm would report an error.",
  "Then `dw 0xAA55` takes bytes 510 and 511.", A + "times 510-($-$$) db 0")
q("asm", "In real mode, which physical address is 07E0:0000?",
  "0x7E00", ["0x07E0", "0x7E000", "0x0E70"],
  "Multiply the first number by 16 (add a 0 in hex) and add the second.",
  "Physical = segment * 16 + offset. The loader moves its buffer forward by adding to the *segment*: one sector is 0x20 paragraphs of 16 bytes.",
  "0x07E0 * 0x10 = 0x7E00.", A + "chs_seg:        dw 0x07E0")
q("asm", "What does `int 0x13` with AH = 0x42 do?",
  "Asks the BIOS to read disk sectors by LBA number", ["Prints a character", "Reads the memory map", "Sets the screen mode"],
  "Phone the BIOS and ask it to fetch some boxes off the disk.",
  "SI points at a \"disk address packet\" with the count, the buffer and the 64-bit LBA. Older BIOSes lack it, so the code asks with AH = 0x41 and falls back to AH = 0x02 with cylinder, head and sector.",
  "The loader takes at most 64 sectors per call here.", A + "mov ah, 0x42")
q("asm", "What does calling `int 0x15` with EAX = 0xE820 in a loop give you?",
  "A list of memory regions and which are free", ["The total RAM in MB", "The boot drive number", "The CPU's speed"],
  "The BIOS reads out a list: this bit of memory is free, that bit is taken.",
  "Each call writes one 24-byte entry (base, length, type) at ES:DI and returns a continuation value in EBX, 0 after the last. The list ends up at 0x600 and its count at 0x504.",
  "The shell's `mem` command prints this table.", A + "; --- E820 memory map ---")
q("asm", "Why does the interrupt stub push a 0 for most vectors?",
  "So the frame has the same shape as for exceptions with an error code", ["To align the stack to 16", "Because 0 means success", "To clear RAX"],
  "Some alarms come with an extra slip of paper and some don't. The stub adds a blank slip so that everybody finds things in the same place.",
  "The CPU pushes an error code only for vectors 8, 10 to 14, 17, 21, 29 and 30. The others get `push 0`, so FRAME_RIP is always at +136.",
  "A page fault (14) has a real code; the timer (32) has the dummy 0.", A + "dummy error code")
q("asm", "How does an interrupt handler return to the interrupted code?",
  "With `iretq`", ["With `ret`", "With `jmp rax`", "With `sti`"],
  "An ordinary return only restores the place. This one also restores the flags, the stack and the privilege level.",
  "`iretq` pops RIP, CS, RFLAGS, RSP and SS. Your `.aa` handler ends with a plain `R` because the runtime's `isr_common` called it and runs `iretq` afterwards.",
  "`add rsp,16` first throws away the vector and error code.", A + "        iretq")
q("asm", "Why is `jmp 0x08:long_entry` needed after paging is switched on?",
  "It loads CS with a 64-bit code segment", ["It clears the screen", "It skips the BIOS", "It jumps to line 8"],
  "The CPU has changed gear, and the far jump lets the clutch in.",
  "Until CS is reloaded, the CPU goes on decoding 16-bit code. Selector 0x08 is GDT entry 1, whose L bit marks 64-bit code.",
  "The next instruction is assembled under `BITS 64`.", A + "jmp 0x08:long_entry")
q("asm", "What do `pushfq` and `cli` around `cpuid` protect in the CPUID template?",
  "RBX: cpuid overwrites the data stack pointer", ["The vendor string", "The return address", "The screen"],
  "cpuid scribbles on the very register that holds your place in the pile. No interruptions until it's put back.",
  "`cpuid` writes EAX, EBX, ECX and EDX. If an interrupt came while RBX held a feature word, the stub would push onto a random address. `popfq` restores IF as it was.",
  "RSI keeps the old RBX meanwhile.", C + '"CPUID": ("pushfq')
q("asm", "What does `a32 rep movsd` in `copy_high` rely on?",
  "\"Unreal mode\": real mode with 4 GB segment limits", ["Long mode", "Virtual 8086 mode", "The BIOS copy service"],
  "A trick: peek into protected mode, pick up the long ruler, and walk back out with it.",
  "Segment limits stay cached after leaving protected mode. With a 4 GB limit loaded, 32-bit addresses reach above 1 MB while BIOS calls still work.",
  "It moves 24 KB pieces from 0x1000 up to 0x1000000.", A + "a32 rep movsd")
t("asm", "Type the x86 instruction that the START opcode (ATG) compiles to.", ["nop"],
  "It does nothing, on purpose.",
  "Its byte is `90`. ATG is the start codon, and its opcode has to be harmless so a gene can begin with it.",
  "`\"START\": \"nop\"`", C + '"START": "nop"')
t("asm", "RBX is 0x180000 when the stack is empty. After three pushes, what is RBX? (hex)", ["0x17FFE8", "17FFE8"],
  "Three steps of 8 down.",
  "3 * 8 = 24 = 0x18, and 0x180000 - 0x18 = 0x17FFE8.",
  "DEPTH works the other way: (top - RBX) >> 3.", "lib/std.aa|items on the data stack")
t("asm", "Which instruction loads the IDT register?", ["lidt"],
  "Load IDT: it tells the CPU where the table of handlers is.",
  "Its operand is 10 bytes in memory: a 16-bit limit and a 64-bit base. `lgdt` does the same for the GDT.",
  "`lidt [rax]` is the end of the LIDT template.", C + '"LIDT":  "mov rax')

order("asm", "Put the ADD template's instructions in order.",
  ["mov rax,[rbx]", "add rbx,8", "add [rbx],rax"],
  "Pick up the top number, move the finger down one, add the number to what's there.",
  "One value is consumed and the result is written over the other. The flags are ignored.",
  C + "_BIN2 = ")
order("asm", "Put the steps from real mode to long mode in order, as `runtime.asm` does them.",
  ["Build the page tables", "Load the GDT", "Point CR3 at the PML4", "Set PAE in CR4", "Set LME in the EFER MSR", "Set PG and PE in CR0", "Far-jump to 64-bit code"],
  "Draw the map, hand over the map, switch on the options, pull the big lever, then jump.",
  "Long mode becomes active when paging is enabled with LME and PAE already set. This file sets PG and PE together and so goes straight from real mode, without a stop in 32-bit protected mode.",
  A + "; --- enter long mode directly from real mode ---")

explain("asm", "Explain what a calling convention is, and what CATG64's is.",
  ["An agreement on where arguments and results go", "Here: all on the data stack at RBX", "Return address on RSP's stack", "Scratch registers never live between opcodes"],
  "When one piece of code calls another, both must agree where the inputs are, where the result goes and which registers may be changed. C on Linux passes arguments in RDI, RSI, RDX and so on. CATG64 passes everything on the data stack: arguments are whatever is on top, results are left there, and the number of each is simply the routine's stack effect. RAX, RCX, RDX, RSI and RDI are scratch inside one opcode and hold nothing in between, so no register has to be saved around a call.",
  A + "scratch inside an opcode")
explain("asm", "Explain two's complement: how can -1 and 18446744073709551615 be the same bits?",
  ["64 bits are just a pattern", "Negative numbers count back from 2^64", "Add, subtract, multiply don't care", "Compare, divide and shift right do"],
  "Sixty-four ones can be read as the largest unsigned number, 2^64 - 1, or as -1, the number which gives 0 when you add 1 and drop the carry. Like a car's odometer rolling back from 000 to 999. Addition, subtraction and the low half of a product give the same bits either way, so there is only one ADD, SUB and MUL. Where the reading matters there are two opcodes: LT and ULT, DIV and UDIVMOD, SAR and SHR.",
  C + "def s64(v)")
explain("asm", "Walk through the LIT template's three instructions.",
  ["mov rax, imm64 loads the number", "sub rbx,8 makes room", "mov [rbx],rax writes it", "The order is interrupt-safe"],
  "`mov rax, imm64` carries the number inside the instruction: two opcode bytes (48 B8) followed by the 8-byte value the compiler filled in. `sub rbx,8` moves the data stack pointer down by one cell. `mov [rbx],rax` stores the number as the new top. Doing the `sub` before the store matters: an interrupt can come between any two instructions, and its handler pushes below RBX.",
  C + '"LIT":   "mov rax, strict qword 0')
