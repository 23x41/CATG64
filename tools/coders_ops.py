"""The opcode pages of the coder's manual (tools/mkcoders.py).

For each opcode: what it does (paragraphs; <code>, <b>, <i> allowed), a use
case with a program that tools/mkcoders.py assembles and runs on the emulator
(its real output goes on the page), and tips.  `run` adds options to
`CATG64.py run`; `expect` is text the output must contain or the build fails.
Facts that come from CATG64.py (symbol, byte, codon, stack effect, x86-64
template, size, what a gene runs instead) are filled in by the generator.
"""

OPS = {
"LIT": dict(
    what=["Pushes a number onto the data stack. The number is part of the instruction: the 64-bit value sits "
          "right after the opcode in the machine code (x86 <code>mov rax, imm64</code>), and in DNA it is the "
          "codon that follows <code>AAA</code>.",
          "You rarely have to write <code>K</code>: a bare number, a <code>'c'</code> character, a "
          "<code>.const</code> name or a label name all assemble to a LIT. <code>K</code> is still the clearest "
          "way to say \"this is data\" at the start of a line, and it is what the disassembler shows."],
    use_title="Constants in every notation",
    use_text="Decimal, hex, binary and a character all push the same kind of 64-bit value.",
    code="""K 42 PUTN CR
K 0x2A PUTN CR
K 0b101010 PUTN CR
'A' PUTN CR
-1 PUTHEX CR
H""",
    expect="42",
    tips=["<code>K NAME</code> and a bare <code>NAME</code> both push a label's address or a constant's value.",
          "Negative numbers are two's complement: <code>-1</code> is all 64 bits set.",
          "Each LIT is 11 bytes of x86 code; a hot loop that reuses a constant can keep it on the stack instead."]),

"DUP": dict(
    what=["Copies the top of the stack, so the value is there twice. Almost every opcode consumes its inputs, "
          "so DUP is how you keep a value you still need after using it.",
          "The usual moment is just before a test: <code>D 0 L NEG *</code> checks the value and jumps, "
          "and the value itself is still there for whichever branch runs."],
    use_title="Square a number, keep a copy for a test",
    use_text="DUP before MUL squares; DUP before a compare keeps the value past the jump.",
    code="""12 D M PUTN CR          # 12 squared
-5 D 0 L POS J          # negative?  then
~                       # make it positive
:POS PUTN CR H""",
    expect="144",
    tips=["<code>D D</code> makes three copies; <code>U U</code> (OVER OVER) duplicates a pair.",
          "If a value is used once more much later, a variable is easier to read than a DUP and a long chain of SWAPs."]),

"DROP": dict(
    what=["Removes the top of the stack. Use it to throw away a result you do not need: one half of a two-result "
          "opcode like UDIVMOD, a flag you have already acted on, or a loop counter when the loop is over.",
          "In x86 it is a single <code>add rbx,8</code>: the value is not erased, the stack pointer just moves past it."],
    use_title="Keep only the remainder",
    use_text="UDIVMOD leaves remainder and quotient; drop the quotient.",
    code="""100 7 v                 # ( rem quot )
!                       # forget the quotient
PUTN CR                 # 100 mod 7
H""",
    expect="2",
    tips=["Two DROPs in a row (<code>! !</code>) is the DDROP macro, also written <code>]</code>.",
          "Dropping more than you pushed does not trap: the stack pointer walks above its top. "
          "<code>DEPTH</code> going negative is the sign."]),

"SWAP": dict(
    what=["Exchanges the top two values. Stack opcodes take their operands in a fixed order, so SWAP fixes "
          "values that arrived the other way round: <code>a b Z S</code> computes b - a."],
    use_title="Subtract in the other order",
    use_text="The year comes second here, so SWAP puts it first before SUB.",
    code="""1969 2026               # ( birth now )
Z                       # ( now birth )
S PUTN " years" CR H    # now - birth""",
    expect="57 years",
    tips=["Without the Z the result would be -57: SUB always computes second-from-top minus top.",
          "<code>Z !</code> (SWAP DROP) is NIP, written <code>&amp;</code>: it removes the second value."]),

"OVER": dict(
    what=["Copies the second value to the top: ( a b -- a b a ). It lets you use a value again without "
          "losing the one above it, which DUP cannot do."],
    use_title="x times (x + y)",
    use_text="OVER brings x back for the addition while the first x waits underneath.",
    code="""6 4                     # ( x y )
U                       # ( x y x )
A                       # ( x x+y )
M PUTN CR H             # x*(x+y) = 60""",
    expect="60",
    tips=["<code>U U</code> duplicates a pair (DDUP, <code>[</code>), handy before comparing two values you still need.",
          "OVER after a comparison copies whatever is under the flag, which is rarely what you meant."]),

"ROT": dict(
    what=["Rotates the top three values: the third comes to the top, ( a b c -- b c a ). It is how you reach "
          "a value two places down without disturbing the order of the other two. <code>@ @</code> rotates the "
          "other way (NROLL)."],
    use_title="a times b minus c, when c arrived first",
    use_text="The inputs come in as c a b. ROT brings c up so it can be parked on the return stack.",
    code="""5 6 7                   # ( c a b )
@                       # ( a b c )
{                       # park c on the return stack
M                       # a*b
}                       # c is back
S PUTN CR H             # 6*7 - 5 = 37""",
    expect="37",
    tips=["Three ROTs in a row put everything back where it was.",
          "Past three items, PICK or a variable is clearer than chains of ROT and SWAP."]),

"PICK": dict(
    what=["Replaces the index on top with a copy of the item that many places further down: <code>0 '</code> "
          "copies the item just under the index (like DUP), <code>1 '</code> the one under that (like OVER).",
          "It reads the stack in place, so it is the cheapest way to reach a value deep in the stack, such as "
          "a loop limit or an argument, without moving anything."],
    use_title="Reach the third item",
    use_text="Three values on the stack; 2 PICK copies the deepest one to the top.",
    code="""10 20 30                # ( a b c )
2 '                     # ( a b c a )
PUTN CR                 # 10
! ! ! H""",
    expect="10",
    tips=["The index counts from the item <i>under</i> the index itself, starting at 0.",
          "In a gene, PICK's index is masked to the number of items that are really there, so it cannot read past the stack."]),

"TOR": dict(
    what=["Moves the top of the data stack onto the return stack (Forth's <code>&gt;R</code>). The value is out of "
          "the way while you work on what is under it, and RFROM brings it back.",
          "The return stack is the CPU's own stack (RSP), where CALL keeps return addresses, so everything you "
          "push with <code>{</code> must be taken off with <code>}</code> before the routine's R."],
    use_title="Park a value during a calculation",
    use_text="(6 + 7) * 8 with the 8 already on the stack: park it, add, bring it back.",
    code="""6 7 8                   # ( a b c )
{                       # ( a b )        R: c
A                       # ( a+b )
}                       # ( a+b c )
M PUTN CR H             # 104""",
    expect="104",
    tips=["Never leave a value on the return stack across R: the routine would \"return\" to your number.",
          "A gene cannot use the return stack: TOR becomes DROP there."]),

"RFROM": dict(
    what=["Moves the top of the return stack back onto the data stack (Forth's <code>R&gt;</code>). It is the "
          "other half of TOR. <code>} D {</code> (RFETCH) copies it without taking it off."],
    use_title="Reverse three numbers",
    use_text="The return stack is last-in first-out too, so moving three items over and back reverses them.",
    code="""1 2 3                   # the top is 3
{ { {                   # R: 3 2 1  (1 on top)
} PUTN " " } PUTN " " } PUTN CR
H""",
    expect="1 2 3",
    tips=["Inside a routine the return address is on the return stack under anything you push, so balance <code>{</code> and <code>}</code> within the routine.",
          "In a gene RFROM becomes <code>0</code>: it pushes a zero instead."]),

"ADD": dict(
    what=["Adds the top two values: ( a b -- a+b ). It is 64-bit two's complement arithmetic, so it wraps "
          "silently on overflow, and the same opcode adds signed and unsigned numbers.",
          "ADD also does address arithmetic: <code>BUF 3 A</code> is the address of the fourth byte of BUF."],
    use_title="Sum 1 to 100",
    use_text="A running total under a counter; the loop ends when the counter passes 100.",
    code="""0 1                     # ( sum i )
:LOOP D { A } 1 A       # sum += i, i += 1
D 101 L LOOP *          # while i < 101
! PUTN CR H             # 5050""",
    expect="5050",
    tips=["<code>+</code> (INC) adds one, <code>-</code> (DEC) subtracts one.",
          "Overflow wraps: <code>0x7FFFFFFFFFFFFFFF 1 A</code> is the most negative number."]),

"SUB": dict(
    what=["Subtracts the top value from the one under it: ( a b -- a-b ). The order follows how you would write "
          "it: push a, push b, subtract.",
          "Like ADD it wraps on overflow and does not care about signed or unsigned; it is the comparison opcodes that decide how to read the result."],
    use_title="Days between two dates in the same year",
    use_text="Day of year of Christmas minus day of year of the 4th of July.",
    code="""359 185 S               # 25 Dec - 4 Jul
PUTN " days" CR H""",
    expect="174",
    tips=["<code>0 Z S</code> negates, but NEG (<code>~</code>) does it in one 3-byte instruction.",
          "To count down in a loop: <code>1 S D LOOP *</code> repeats until the value reaches 0."]),

"MUL": dict(
    what=["Multiplies the top two values: ( a b -- a*b ), keeping the low 64 bits of the product (x86 "
          "<code>imul</code>). The low 64 bits are the same for signed and unsigned numbers, so one opcode serves both."],
    use_title="10 factorial",
    use_text="Multiply a running product by a counter that steps down to 1.",
    code="""1 10                    # ( product n )
:LOOP D { M } 1 S       # product *= n, n -= 1
D LOOP *                # until n = 0
! PUTN CR H             # 3628800""",
    expect="3628800",
    tips=["Multiplying by a power of two is SHL: <code>3 &lt;</code> is *8 and is faster.",
          "21! no longer fits in 64 bits; the result wraps without a warning."]),

"DIV": dict(
    what=["Signed division: ( a b -- a/b ), truncating toward zero like C, so <code>-7 2 V</code> is -3, not -4.",
          "Two cases that would crash the CPU are made safe in the template: dividing by 0 gives 0, and dividing "
          "by -1 just negates (the one overflowing case, the most negative number / -1, cannot fault)."],
    use_title="An average, and the edge cases",
    use_text="Sum divided by count, then the rounding rule and the zero rule.",
    code="""72 85 91 A A 3 V PUTN CR    # the average of three scores
-7 2 V PUTN CR              # toward zero: -3
7 0 V PUTN CR H             # no fault, just 0""",
    expect="82",
    tips=["Need floor division? Subtract 1 from the quotient when the signs differ and the remainder is not 0.",
          "For unsigned numbers, or quotient and remainder at once, use UDIVMOD (<code>v</code>)."]),

"MOD": dict(
    what=["Signed remainder: ( a b -- a%b ). It takes the sign of the dividend, like C: <code>-7 3 %</code> is -1. "
          "A remainder by 0 or by -1 is 0, never a fault.",
          "MOD is the opcode of cycles and divisibility: even or odd, every n-th time round a loop, wrapping an index around a buffer."],
    use_title="Is it a leap year?",
    use_text="Divisible by 4, and not by 100 unless also by 400.",
    code="""2024 D 4 % N            # ( y  y%4==0 )
U 100 % 0 E N P         # and y%100 != 0
Z 400 % N O             # or y%400 == 0
PUTN CR H               # 1: a leap year""",
    expect="1",
    tips=["For a power of two, AND is cheaper: <code>x 7 P</code> is <code>x 8 %</code> for non-negative x.",
          "Python's <code>%</code> floors; this one truncates. -7 % 3 is 2 in Python and -1 here."]),

"UDIVMOD": dict(
    what=["Unsigned division that gives both results: ( u1 u2 -- rem quot ), the quotient on top. The x86 "
          "<code>div</code> instruction computes both at once, so this is the cheapest way to split a number into parts.",
          "Both values are read as unsigned 64-bit numbers, so it also divides addresses and hashes that have the top bit set. "
          "Dividing by 0 gives 0 and 0 instead of a fault."],
    use_title="Seconds into minutes and seconds",
    use_text="One opcode gives the minutes (quotient) and the leftover seconds (remainder).",
    code="""3725 60 v               # ( rem quot )
PUTN " min " PUTN " s" CR H""",
    expect="62 min 5 s",
    tips=["Printing a number in any base is a loop of <code>base v</code>, keeping each remainder as a digit.",
          "Want only one half? <code>v !</code> keeps the remainder, <code>v Z !</code> the quotient."]),

"NEG": dict(
    what=["Negates the top value in place: ( a -- -a ), two's complement. It is a single 3-byte instruction, "
          "the cheapest arithmetic opcode there is."],
    use_title="Absolute value by hand",
    use_text="Negate only when negative. (The library's ABS, symbol <code>.</code>, does the same.)",
    code="""-273 D 0 L POS J ~
:POS PUTN CR H          # 273""",
    expect="273",
    tips=["NEG of the most negative number is itself; that is the one value with no positive twin.",
          "<code>~ A</code> is a subtraction written the other way round: a b ~ A = a - b."]),

"AND": dict(
    what=["Bitwise AND of the top two values: ( a b -- a&amp;b ). Each result bit is 1 only where both inputs have a 1, "
          "so AND with a mask keeps the bits you want and clears the rest.",
          "Comparisons give exactly 0 or 1, so AND also works as a logical \"and\" of two flags."],
    use_title="Pull fields out of a packed value",
    use_text="The low byte, then the low nibble, of 0xCAFE.",
    code="""0xCAFE 0xFF P PUTHEX CR     # FE
0xCAFE 0xF P PUTHEX CR      # E
7 1 P PUTN CR H             # 1: 7 is odd""",
    expect="FE",
    tips=["<code>x 1 P</code> is the odd/even test.",
          "AND of two <i>non-flag</i> values is not a logical and: 2 AND 1 is 0. Turn them into flags first with <code>N N</code>."]),

"OR": dict(
    what=["Bitwise OR: ( a b -- a|b ). Each result bit is 1 where either input has a 1, so OR sets bits: "
          "flags in a status word, fields packed into one number.",
          "With 0/1 flags it is the logical \"or\"."],
    use_title="Build a colour from its parts",
    use_text="Red, green and blue shifted into place and ORed into one 24-bit RGB value.",
    code="""0xFF 16 <               # red
0x2B 8 < O              # green
0xD6 O                  # blue
PUTHEX CR H             # FF2BD6: neon pink""",
    expect="FF2BD6",
    tips=["Set bit n: <code>x 1 n &lt; O</code>.",
          "OR cannot clear bits; pair it with AND and INV for read-modify-write of a register."]),

"XOR": dict(
    what=["Bitwise exclusive or: ( a b -- a^b ). A result bit is 1 where the inputs differ. XOR with a mask "
          "flips those bits, and doing it twice gives the original back, which makes it the classic toggle "
          "and the simplest cipher."],
    use_title="Scramble and unscramble a word",
    use_text="XOR every byte with a key, print it, then XOR again to get the word back.",
    code=""".const KK 0x2A
"CATG" CR
0
:LP D WORD A D f KK X Z t 1 A D 4 L LP *  !
WORD PUTS CR             # scrambled
0
:MP D WORD A D f KK X Z t 1 A D 4 L MP *  !
WORD PUTS CR H           # back again
:WORD .string "CATG\"""",
    expect="CATG",
    tips=["<code>x x X</code> is always 0; <code>a b X N</code> is an equality test.",
          "XOR with -1 is INV."]),

"INV": dict(
    what=["Inverts every bit: ( a -- ~a ). Together with AND it clears bits: <code>x mask \\ P</code> keeps "
          "everything except the mask.",
          "Arithmetically, INV x is -x - 1."],
    use_title="Clear the low nibble",
    use_text="Invert the mask, then AND it in.",
    code="""0xFF 0x0F \\ P PUTHEX CR    # F0
5 \\ PUTN CR H               # -6""",
    expect="F0",
    tips=["INV is bitwise, NOT (<code>N</code>) is logical: INV 1 is -2, NOT 1 is 0.",
          "Clear bit n: <code>x 1 n &lt; \\ P</code>."]),

"SHL": dict(
    what=["Shifts left: ( a n -- a&lt;&lt;n ). Each step doubles the value; bits shifted past bit 63 are lost and "
          "zeros come in from the right. The count is taken modulo 64 by the CPU.",
          "It builds masks (<code>1 n &lt;</code>) and multiplies by powers of two."],
    use_title="Powers of two and a mask",
    use_text="1 shifted by 10 is 1024; 1 shifted by 12, minus 1, is a 12-bit mask.",
    code="""1 10 < PUTN CR              # 1024
1 12 < 1 S PUTHEX CR        # FFF
3 3 < PUTN CR H             # 3*8 = 24""",
    expect="1024",
    tips=["A shift count of 64 shifts by 0 (the CPU masks it): build a full mask as <code>-1</code>, not <code>1 64 &lt;</code>.",
          "Shifting a negative number left keeps working as multiplication until it overflows."]),

"SHR": dict(
    what=["Logical shift right: ( a n -- a&gt;&gt;n ). Zeros come in from the left, so it is unsigned division by a "
          "power of two and the way to move a field down before masking it."],
    use_title="Take a 32-bit value apart",
    use_text="Shift each byte down to the bottom and mask it.",
    code="""0x12345678 24 > PUTHEX CR             # 12
0x12345678 8 > 0xFF P PUTHEX CR       # 56
-1 60 > PUTN CR H                     # 15: zeros came in""",
    expect="15",
    tips=["For signed numbers use SAR (<code>a</code>): SHR turns -2 into a huge positive number.",
          "<code>x 3 &gt;</code> is the byte index of bit x; <code>x 7 P</code> is the bit within the byte."]),

"SAR": dict(
    what=["Arithmetic shift right: ( a n -- a&gt;&gt;n ). Copies of the sign bit come in from the left, so a negative "
          "number stays negative. It divides by a power of two rounding toward minus infinity."],
    use_title="Halve a negative number",
    use_text="SHR and SAR agree on positive numbers and part ways on negative ones.",
    code="""-20 2 a PUTN CR          # -5
-20 2 > PUTHEX CR        # SHR: a huge positive number
-7 1 a PUTN CR H         # -4: rounds down, DIV gives -3""",
    expect="-5",
    tips=["Fixed point maths (as in the mandelbrot game) multiplies and then shifts back with SAR, because values go negative.",
          "<code>x 63 a</code> is 0 for non-negative x and -1 for negative x: a sign mask."]),

"EQ": dict(
    what=["Compares the top two values: ( a b -- flag ), 1 if they are equal and 0 if not. Every CATG64 "
          "comparison gives exactly 1 or 0, so flags can be added, ANDed and stored like any other number."],
    use_title="Count the spaces in a sentence",
    use_text="Walk the string a byte at a time; EQ against ' ' gives 1 or 0, and adding the flags counts.",
    code="""0 TEXT                       # ( count p )
:LP D f D N END *             # stop at the 0 byte
' ' E @ A Z 1 A LP B          # count += (c == ' ')
:END ! ! PUTN CR H
:TEXT .string "sixty four codons make sixty four opcodes\"""",
    expect="6",
    tips=["Not equal is <code>E N</code>, the macro NE, symbol <code>=</code>.",
          "Comparing strings needs a loop or STREQ; EQ only compares two numbers (or two addresses)."]),

"LT": dict(
    what=["Signed less-than: ( a b -- flag ), 1 if a &lt; b. Signed means -1 is less than 0, which is what you want "
          "for counters and coordinates. For sizes and addresses use ULT."],
    use_title="The smallest of a list",
    use_text="Keep the best so far and replace it whenever LT says a new value is smaller.",
    code="""DATA F BEST T                  # best = the first value
1
:LP D 3 < DATA A F             # ( i x )
D BEST F L N NEXT *            # x < best ?
BEST T 0                       # yes: keep it
:NEXT ! 1 A D 8 L LP *
! BEST F PUTN CR H
.align 8
:DATA .quad 31 -4 17 9 -12 6 0 25
:BEST .quad 0""",
    expect="-12",
    tips=["<code>L N</code> is greater-or-equal (GE, <code>/</code>).",
          "A bounds check of two values is easier to get right through variables than with stack shuffles."]),

"GT": dict(
    what=["Signed greater-than: ( a b -- flag ), 1 if a &gt; b. It is LT with the operands the other way round, "
          "so you can keep values in their natural order."],
    use_title="Clamp to a maximum",
    use_text="If the value is greater than 100, replace it with 100.",
    code="""250 CLAMP C PUTN CR
42 CLAMP C PUTN CR H
:CLAMP D 100 G N OK * ! 100
:OK R""",
    expect="100",
    tips=["<code>G N</code> is less-or-equal (LE, <code>^</code>).",
          "The library's MAX and MIN (<code>|</code> and <code>;</code>) do clamping in one word."]),

"ULT": dict(
    what=["Unsigned less-than: ( a b -- flag ). Both values are read as unsigned, so a negative number counts as a "
          "huge positive one. That makes the classic one-compare range check work: <code>x - lo</code> is below "
          "<code>hi - lo</code> only when lo &lt;= x &lt; hi."],
    use_title="Is it a lowercase letter? One comparison",
    use_text="Subtract 'a'; anything below 'a' wraps to a huge number and fails the test.",
    code="""'q' LOWER C PUTN CR      # 1
'Q' LOWER C PUTN CR      # 0
'{' LOWER C PUTN CR H    # 0
:LOWER 'a' S 26 u R""",
    expect="1",
    tips=["Compare addresses and sizes with ULT: addresses above 2^63 are negative as signed numbers.",
          "UGT, UGE and ULE are macros built from ULT."]),

"NOT": dict(
    what=["Logical not: ( a -- flag ), 1 if a is 0 and 0 otherwise. It turns any number into a flag and flips "
          "flags: <code>L N</code> is \"not less\", <code>N N</code> turns any non-zero value into 1."],
    use_title="Jump when a value is zero",
    use_text="JNZ after NOT is \"jump if zero\" written with the jump you already use everywhere.",
    code="""0 N PUTN CR               # 1
7 N PUTN CR               # 0
3
:LP D PUTN " " 1 S D N END * LP B
:END ! CR H""",
    expect="3 2 1",
    tips=["NOT is logical, INV (<code>\\</code>) is bitwise.",
          "<code>N N</code> is the BOOL macro."]),

"JMP": dict(
    what=["Jumps to the address on the stack: ( addr -- ). A label name pushes its address, so "
          "<code>LOOP B</code> is \"go to LOOP\". The address is a real 64-bit pointer, so you can also jump "
          "through a table or to a computed address."],
    use_title="A loop with its test in the middle",
    use_text="Print until the counter reaches 5; B goes back to the top every time round.",
    code="""1
:TOP D PUTN " "
D 5 E OUT *
1 A TOP B
:OUT ! CR H""",
    expect="1 2 3 4 5",
    tips=["A routine entered with B must not R to leave: there is no return address for it. Use a flag tested by the caller.",
          "In a gene JMP becomes DROP: genes run straight through."]),

"JZ": dict(
    what=["Jumps if the flag is zero: ( flag addr -- ). Push the flag, push the target, then J. It is the "
          "\"if\" of CATG64: the code after J runs only when the flag was true, because a false flag jumps past it."],
    use_title="If / else",
    use_text="A flag decides between two messages.",
    code="""-3 TELL C
8 TELL C H
:TELL 0 L POS J "negative" CR R
:POS "positive" CR R""",
    expect="negative",
    tips=["Read <code>cond LABEL J</code> as \"unless cond, go to LABEL\".",
          "Both values are taken: the flag and the address are gone after J whether it jumps or not."]),

"JNZ": dict(
    what=["Jumps if the flag is not zero: ( flag addr -- ). It is the bottom of most loops: compute the "
          "\"go again\" condition, name the top, <code>*</code>."],
    use_title="Count down",
    use_text="Repeat while the counter is not zero.",
    code="""5
:LP D PUTN " " 1 S D LP *
! "lift-off" CR H""",
    expect="lift-off",
    tips=["<code>D LP *</code> keeps a copy of the counter for the next round; without the D the counter would be consumed by the test.",
          "Any non-zero value counts as true, not just 1."]),

"CALL": dict(
    what=["Calls the routine whose address is on the stack: ( addr -- ). The return address goes on the return "
          "stack and the routine ends with R. Arguments and results are simply what is on the data stack."],
    use_title="A routine with arguments and a result",
    use_text="CUBE takes one number and leaves its cube.",
    code="""3 CUBE C PUTN CR
-4 CUBE C PUTN CR H
:CUBE D D M M R""",
    expect="27",
    tips=["Write each routine's stack effect as a comment, ( n -- n^3 ), and keep to it.",
          "Library routines are called the same way; most macros (PUTN, CR...) are just <code>__NAME C</code>."]),

"RET": dict(
    what=["Returns to the caller (the address CALL left on the return stack). At the top level of a program, "
          "R ends the program. RET is also the stop codon TAG."],
    use_title="Leave a routine early",
    use_text="Return as soon as the answer is known.",
    code="""95 GRADE C CR 80 GRADE C CR 10 GRADE C CR H
:GRADE D 90 L N A_ * D 75 L N B_ * ! "C" R
:A_ ! "A" R
:B_ ! "B" R""",
    expect="A",
    tips=["Every path through a routine must leave the stacks the way it promised, including the early exits.",
          "In a gene RET becomes START, a no-op."]),

"HALT": dict(
    what=["Stops the program. On bare metal it is <code>cli; hlt</code> in a loop, the machine is done; in a "
          "disk program the shell catches it and you are back at <code>catg&gt;</code>. HALT is the stop codon TAA."],
    use_title="Stop on an error",
    use_text="HALT as the way out when there is nothing sensible left to do.",
    code="""10 0
D N FAIL *
V PUTN CR H
:FAIL "cannot divide by zero, stopping" CR H""",
    expect="cannot divide",
    tips=["The <code>Q</code>UIT macro of old (DROP HALT) is now spelled QUIT: <code>Q</code> is CPUID.",
          "In a gene HALT becomes START, so stop codons do not stop a gene."]),

"FETCH": dict(
    what=["Reads 64 bits from memory: ( addr -- value ). A label is an address, so <code>COUNT F</code> reads the "
          "variable COUNT defined with <code>:COUNT .quad 0</code>."],
    use_title="Variables",
    use_text="Two variables, read and combined.",
    code="""WIDTH F HEIGHT F M PUTN " pixels" CR H
:WIDTH  .quad 1920
:HEIGHT .quad 1080""",
    expect="2073600",
    tips=["Memory is little-endian: the low byte is at the lowest address.",
          "In a gene the address is folded into a 4 KB sandbox at 0xDFF000."]),

"STORE": dict(
    what=["Writes 64 bits to memory: ( value addr -- ). The value goes first and the address on top, so "
          "<code>0 COUNT T</code> reads \"0 into COUNT\"."],
    use_title="A counter variable",
    use_text="Increment a variable in a loop. (PSTO, <code>D F 1 A Z T</code>, is the same in one word.)",
    code="""0 N_ T
:LP N_ F 1 A N_ T N_ F 10 L LP *
N_ F PUTN CR H
:N_ .quad 0""",
    expect="10",
    tips=["The order is the opposite of many assemblers: value first, then where.",
          "Writing to an address you did not reserve overwrites whatever lives there, code included."]),

"FETCH8": dict(
    what=["Reads one byte and zero-extends it: ( addr -- b ), 0 to 255. Strings are bytes, so this is how you "
          "walk text."],
    use_title="String length by hand",
    use_text="Count bytes until the terminating zero. (STRLEN does this.)",
    code="""0
:LP D TEXT A f END J 1 A LP B
:END PUTN CR H
:TEXT .string "ATGAAACCCGGGTAA\"""",
    expect="15",
    tips=["<code>f</code> is a little F: the byte version of FETCH.",
          "For a signed byte, sign-extend it: <code>56 &lt; 56 a</code>."]),

"STORE8": dict(
    what=["Writes the low byte of a value: ( b addr -- ). The other 56 bits are ignored."],
    use_title="Uppercase a string in place",
    use_text="Clear bit 5 of every lowercase letter.",
    code="""TEXT
:LP D f D N END *          # ( p c ), stop at the 0
D 'a' S 26 u N SKIP *      # not a lowercase letter: leave it
0x20 X U t 0               # flip bit 5 and store it back
:SKIP ! 1 A LP B
:END ! ! TEXT PUTS CR H
:TEXT .string "codon to opcode\"""",
    expect="CODON TO OPCODE",
    tips=["<code>t</code> is a little T: the byte version of STORE.",
          "FILL is faster than a STORE8 loop for setting a block to one value."]),

"FETCH16": dict(
    what=["Reads 16 bits and zero-extends them: ( addr -- w ). Hardware tables and file formats are full of "
          "16-bit fields: the limit of a descriptor table, a port number, a BMP header."],
    use_title="Sum a table of 16-bit values",
    use_text="<code>.word</code> lays out 16-bit numbers; FETCH16 reads them back two bytes apart.",
    code="""0 0
:LP D 1 < TAB A h @ A Z 1 A D 5 L LP *
! PUTN CR H
:TAB .word 1000 2000 3000 40000 60000""",
    expect="106000",
    tips=["h and j are the 16-bit pair (h fetch, j store), k and l the 32-bit pair: the hjkl row of the keyboard.",
          "Zero-extended: a 16-bit -1 reads back as 65535."]),

"STORE16": dict(
    what=["Writes the low 16 bits of a value: ( w addr -- )."],
    use_title="Fill in a 10-byte descriptor pointer",
    use_text="LGDT and LIDT read a 16-bit limit and a 64-bit base; STORE16 writes the limit.",
    code="""4095 PTR j
0x100000 PTR 2 A T
PTR h PUTN " " PTR 2 A F PUTHEX CR H
:PTR .zero 10""",
    expect="4095",
    tips=["A port number for OUTW is also 16 bits, but it is passed on the stack, not stored."]),

"FETCH32": dict(
    what=["Reads 32 bits and zero-extends them: ( addr -- d ). Pixels in a 32-bit framebuffer, PCI registers "
          "copied to memory and most binary headers are 32-bit."],
    use_title="Read a pixel's colour",
    use_text="A 32-bit pixel is 0x00RRGGBB; read it and take the green channel out.",
    code="""PIX k PUTHEX CR
PIX k 8 > 0xFF P PUTN CR H
.align 4
:PIX .dword 0x0039FF14""",
    expect="255",
    tips=["Zero-extended: the 32-bit value 0xFFFFFFFF reads back as 4294967295, not -1."]),

"STORE32": dict(
    what=["Writes the low 32 bits of a value: ( d addr -- )."],
    use_title="Paint a row of pixels in a buffer",
    use_text="Eight 32-bit pixels, four bytes apart.",
    code="""0
:LP 0xFF2BD6 U 2 < ROW A l 1 A D 8 L LP *  !
ROW 28 A k PUTHEX CR H
.align 4
:ROW .zero 32""",
    expect="FF2BD6",
    tips=["The CPUID page uses STORE32 to put the vendor string together from three registers."]),

"MOVE": dict(
    what=["Copies a block of bytes: ( src dst n -- ), like C's memmove. It copies backwards when the blocks "
          "overlap the dangerous way, so shifting a buffer up by a few bytes works."],
    use_title="Copy, and shift inside a buffer",
    use_text="Copy a word into a buffer, then slide it right to make room for a prefix.",
    code="""SRC BUF 6 m
BUF BUF 3 A 7 m          # overlapping: moves right by 3
'D' BUF t 'N' BUF 1 A t 'A' BUF 2 A t
BUF PUTS CR H
:SRC .string "codon"
:BUF .zero 16""",
    expect="DNAcodon",
    tips=["n is a byte count. To copy 10 quads, n is 80.",
          "In a gene MOVE becomes three DROPs."]),

"FILL": dict(
    what=["Sets a block of bytes to one value: ( dst n byte -- ), like C's memset. Clearing a buffer, drawing "
          "a line of characters, resetting a table."],
    use_title="A ruler of dashes",
    use_text="Fill 20 bytes with '-', and a zero after them ends the string.",
    code="""LINE 20 '-' z
0 LINE 20 A t
LINE PUTS CR H
:LINE .zero 32""",
    expect="--------------------",
    tips=["z for zero-fill, the most common use: <code>BUF 512 0 z</code>.",
          "The value is a byte; to fill with a 32-bit pattern, use a STORE32 loop."]),

"INB": dict(
    what=["Reads a byte from an I/O port: ( port -- b ). PC hardware (the serial port, the keyboard controller, "
          "the real-time clock, the PIC) lives at port addresses separate from memory."],
    use_title="Ask the real-time clock how it counts",
    use_text="CMOS register 0x0B: bit 1 set means 24-hour time, bit 2 clear means BCD digits.",
    code="""0x0B 0x70 o              # select CMOS register B
0x71 i                    # read it
D 2 P "24-hour: " N N PUTN CR
4 P "binary:  " N N PUTN CR H""",
    expect="24-hour: 1",
    tips=["Port numbers are 16 bits: 0 to 0xFFFF.",
          "In a gene INB becomes DROP and pushes 0xFF, what an empty bus reads as."]),

"OUTB": dict(
    what=["Writes a byte to an I/O port: ( b port -- ). The value comes first, the port on top."],
    use_title="Print without the library",
    use_text="COM1's data register is port 0x3F8: a byte written there goes out of the serial line.",
    code="""'H' 0x3F8 o
'i' 0x3F8 o
10 0x3F8 o H""",
    expect="Hi",
    tips=["The library's PUTC also waits until the port is ready (it polls 0x3FD); bare OUTB is fine in an emulator and for single bytes.",
          "A wrong port write can reset the machine: 0xFE to port 0x64 does exactly that."]),

"INW": dict(
    what=["Reads 16 bits from an I/O port: ( port -- w ). The ATA disk's data register (0x1F0) delivers sectors "
          "this way, 256 words at a time."],
    use_title="Who made the PCI host bridge?",
    use_text="Select PCI device 00:00.0, then read its vendor ID: the low 16 bits of the config data port.",
    code="""0x80000000 0xCF8 Y        # bus 0, device 0, function 0, register 0
0xCFC I PUTHEX CR H       # 8086 = Intel""",
    expect="8086",
    tips=["A capital I is a bigger \"in\" than i: 16 bits instead of 8.",
          "In a gene INW becomes DROP and pushes 0xFFFF."]),

"OUTW": dict(
    what=["Writes 16 bits to an I/O port: ( w port -- ). Some devices take an index and a value in one 16-bit "
          "write: the VGA CRT controller reads the low byte as a register number and the high byte as its value."],
    use_title="Hide the text-mode cursor",
    use_text="CRTC register 0x0A (cursor start) with bit 5 set turns the cursor off, in one write.",
    code="""0x200A 0x3D4 p
"cursor off" CR H""",
    expect="cursor off",
    tips=["The low byte goes to the port, the high byte to port+1."]),

"INL": dict(
    what=["Reads 32 bits from an I/O port: ( port -- d ). PCI configuration space is read 32 bits at a time "
          "through port 0xCFC."],
    use_title="Device and vendor ID in one read",
    use_text="The first register of PCI device 00:00.0: device ID in the high half, vendor in the low.",
    code="""0x80000000 0xCF8 Y
0xCFC y PUTHEX CR H       # 1237 8086: Intel 440FX""",
    expect="12378086",
    tips=["y and Y are the 32-bit port pair: lowercase in, capital out.",
          "A missing device reads as 0xFFFFFFFF."]),

"OUTL": dict(
    what=["Writes 32 bits to an I/O port: ( d port -- ). Its everyday job is selecting a PCI register: bit 31 "
          "enables, then bus, device, function and register number."],
    use_title="Scan the first PCI slots",
    use_text="Write an address to 0xCF8 for each device, read 0xCFC, report the ones that answer.",
    code="""0
:LP D 11 < 0x80000000 O 0xCF8 Y
0xCFC y D 0xFFFFFFFF E SKIP *
"device " U PUTN ": " PUTHEX CR 0
:SKIP ! 1 A D 4 L LP *  ! H""",
    expect="device 0",
    tips=["Device is bits 11-15, function 8-10, register 2-7 of the address."]),

"START": dict(
    what=["Does nothing (x86 <code>nop</code>). It is the start codon ATG, which is why it exists: every gene "
          "begins with it, and a CATG64 genome starts with ATG too. In source it is <code>_</code>."],
    use_title="A marker in the code",
    use_text="A few STARTs leave a recognisable run of NOPs (and of ATG codons) you can find in a dump.",
    code="""_ _ _
"three no-ops ran" CR H""",
    expect="three no-ops",
    tips=["In a gene, the stand-in for HALT, RET, WAIT and the other unsafe opcodes is START."]),

"WAIT": dict(
    what=["Halts the CPU until the next interrupt (x86 <code>hlt</code>). With interrupts on, it is the "
          "low-power way to wait for the timer or a key; with interrupts off it waits forever. WAIT is the third stop codon, TGA."],
    use_title="Sleep through five timer ticks",
    use_text="Install a timer handler on IRQ0, unmask it, enable interrupts, then WAIT until it has counted five.",
    code="""TICK 0x20 SETVEC  0 IRQON  e
0
:LP w 1 A D 5 L LP *
"waited 5 times, ticks counted: " TICKS F 4 G N N PUTN " (at least 5)" CR H
:TICK TICKS F 1 A TICKS T EOI R
:TICKS .quad 0""",
    run=["--timer", "5000"],
    expect="waited 5 times",
    tips=["The OS's GETC loop does exactly this, so an idle machine uses no CPU.",
          "In a gene WAIT becomes START."]),

"CLI": dict(
    what=["Turns interrupts off (clears RFLAGS.IF). Code between CLI and STI cannot be interrupted, which is "
          "how you update something an interrupt handler also touches."],
    use_title="A critical section",
    use_text="Read and reset a counter the timer handler increments, without a tick landing in between.",
    code="""TICK 0x20 SETVEC 0 IRQON e
:LP TICKS F 3 L LP *
c                          # no ticks from here...
TICKS F  0 TICKS T
e                          # ...to here
"took the count" CR H
:TICK TICKS F 1 A TICKS T EOI R
:TICKS .quad 0""",
    run=["--timer", "5000"],
    expect="took the count",
    tips=["c clears, e enables.",
          "Keep the section short: the timer, keyboard and mouse wait while it runs."]),

"STI": dict(
    what=["Turns interrupts on (sets RFLAGS.IF). Install the handler and unmask its IRQ first, then STI."],
    use_title="Start counting ticks",
    use_text="Nothing is counted until e.",
    code="""TICK 0x20 SETVEC 0 IRQON
"before e: " TICKS F PUTN CR
e
:LP TICKS F 1 L LP *
"after e: ticking" CR H
:TICK TICKS F 1 A TICKS T EOI R
:TICKS .quad 0""",
    run=["--timer", "5000"],
    expect="after e: ticking",
    tips=["Interrupts on with no handler installed land in the runtime's default handler, which reports and stops."]),

"INT": dict(
    what=["Raises a software interrupt: <code>n 0x80</code> runs vector 0x80's handler and comes back. The "
          "vector is an immediate, the codon after ACA in DNA. It is how system calls are usually built."],
    use_title="A system call of your own",
    use_text="Put a handler on vector 0x80 with SETVEC, then call it with INT.",
    code="""ON80 0x80 SETVEC
"before " n 0x80 "after" CR H
:ON80 "[vector 0x80 ran] " R""",
    expect="[vector 0x80 ran]",
    tips=["Vectors 0-31 are CPU exceptions: <code>n 3</code> is a breakpoint, and with no handler the runtime reports it.",
          "In a gene INT becomes START and its value codon is skipped."]),

"LIDT": dict(
    what=["Loads the IDT register from 10 bytes in memory: a 16-bit limit and a 64-bit base. The IDT tells the "
          "CPU where each interrupt's handler is. The runtime sets one up at IDT_BASE; a kernel that builds its "
          "own table loads it with LIDT."],
    use_title="Point the CPU at an IDT",
    use_text="Write the descriptor (256 entries of 16 bytes) and load it; interrupts still reach their handlers.",
    code="""4095 IDTR j  IDT_BASE IDTR 2 A T
IDTR d
ON 0x81 SETVEC  n 0x81 H
:ON "interrupts still arrive after LIDT" CR R
:IDTR .zero 10""",
    expect="interrupts still arrive",
    tips=["d for the iDt. Load a table that is wrong and the next interrupt triple-faults the machine.",
          "In a gene LIDT becomes DROP."]),

"LGDT": dict(
    what=["Loads the GDT register from 10 bytes: limit and base of the global descriptor table, which holds the "
          "segment descriptors and the TSS descriptor. In 64-bit mode segments are mostly flat, but the CPU still "
          "needs the table for code selectors, user mode and the task register."],
    use_title="Your own GDT",
    use_text="Copy the runtime's five descriptors into a table of your own and load it; code selector 0x08 stays valid.",
    code="""0x00AF9A000000FFFF GDT 8 A T
0x00CF92000000FFFF GDT 16 A T
0x00CFF2000000FFFF GDT 24 A T
0x00AFFA000000FFFF GDT 32 A T
39 GDTR j  GDT GDTR 2 A T
GDTR b
"new GDT: " GDTR h 1 A 8 V PUTN " entries" CR H
:GDTR .zero 10
.align 8
:GDT .zero 40""",
    expect="5 entries",
    tips=["b for the base table everything else hangs on.",
          "The LTR page adds a TSS descriptor to a table like this one."]),

"LTR": dict(
    what=["Loads the task register with a selector: ( selector -- ). The TSS it names gives the CPU the stacks "
          "to switch to on an interrupt from user mode. The CPU marks the TSS descriptor busy, and loading a busy "
          "one faults, so a kernel does it once."],
    use_title="Build a TSS descriptor and load it",
    use_text="A GDT with a 16-byte TSS descriptor at 0x28; after LTR the type field changes from 9 (available) to 11 (busy).",
    code="""0x00AF9A000000FFFF GDT 8 A T  0x00CF92000000FFFF GDT 16 A T
0x00CFF2000000FFFF GDT 24 A T  0x00AFFA000000FFFF GDT 32 A T
TSS 0xFFFF P 16 <  103 O            # limit, base 0-15
TSS 16 > 0xFF P 32 < O              # base 16-23
0x89 40 < O                         # present, type 9
TSS 24 > 0xFF P 56 < O  GDT 40 A T
TSS 32 > GDT 48 A T
55 GDTR j  GDT GDTR 2 A T  GDTR b
"type " GDT 45 A f 15 P PUTN
0x28 r
" -> " GDT 45 A f 15 P PUTN CR H
:GDTR .zero 10
.align 8
:GDT .zero 56
:TSS .zero 104""",
    expect="9 -> 11",
    tips=["r for the task register.",
          "In a gene LTR becomes DROP."]),

"GETREG": dict(
    what=["Reads a CPU register by number: ( sel -- value ). 0, 2, 3, 4 and 8 are the control registers CR0 "
          "to CR8; 16 is RSP (the return stack), 17 the data stack pointer as it was before GETREG, 18 RFLAGS. "
          "Any other number gives 0."],
    use_title="Are interrupts on? Is paging on?",
    use_text="RFLAGS bit 9 is IF; CR0 bit 31 is PG.",
    code="""18 g 9 > 1 P "interrupts on: " PUTN CR
e 18 g 9 > 1 P "after e:       " PUTN CR c
0 g 31 > 1 P "paging on:     " PUTN CR H""",
    expect="after e:       1",
    tips=["g gets, s sets.",
          "In a gene GETREG becomes DROP and pushes 0."]),

"SETREG": dict(
    what=["Writes a CPU register by number: ( value sel -- ), the same numbers as GETREG. Writing 17 moves the "
          "data stack pointer, 16 the return stack pointer (dangerous: it is where the return addresses are), "
          "18 RFLAGS (only IF is honoured by the emulator)."],
    use_title="Empty the data stack in one go",
    use_text="Point the data stack back at its top: whatever was on it is gone.",
    code="""1 2 3 "depth " DEPTH PUTN CR
DSTACK_TOP 17 s
"depth " DEPTH PUTN CR H""",
    expect="depth 0",
    tips=["The kernel's shell does this after a program crashes, to start from a clean stack.",
          "Writing CR0, CR3 or CR4 changes paging and protection for the whole machine."]),

"RDMSR": dict(
    what=["Reads a model-specific register: ( msr -- value ), 64 bits. MSRs hold CPU settings that do not fit "
          "anywhere else: EFER (0xC0000080) has the long-mode bits, 0x10 is the time-stamp counter."],
    use_title="Is the CPU in long mode?",
    use_text="EFER bit 8 is LME (long mode enabled), bit 10 is LMA (long mode active).",
    code="""0xC0000080 q D PUTHEX CR
D 8 > 1 P "LME " PUTN CR
10 > 1 P "LMA " PUTN CR H""",
    expect="LMA 1",
    tips=["q for query.",
          "Reading an MSR the CPU does not have raises a general-protection fault on real hardware."]),

"WRMSR": dict(
    what=["Writes a model-specific register: ( value msr -- ). Read-modify-write is the safe pattern: RDMSR, "
          "set or clear your bit, WRMSR."],
    use_title="Turn on no-execute pages",
    use_text="Set EFER.NXE (bit 11) and read it back.",
    code="""0xC0000080 q 0x800 O 0xC0000080 W
0xC0000080 q PUTHEX CR H""",
    expect="D00",
    tips=["W for write. Before this change, W was the PUTC macro; write PUTC by name now.",
          "In a gene WRMSR becomes two DROPs."]),

"CPUID": dict(
    what=["Asks the CPU about itself: ( leaf sub -- eax ebx ecx edx ). Leaf 0 gives the highest leaf in EAX and the "
          "vendor string in EBX, EDX, ECX (in that order); leaf 1 gives family, model and feature flags. "
          "The emulator answers leaf 0 with its own vendor string."],
    use_title="The vendor string",
    use_text="Store EDX, ECX and EBX as 32-bit pieces in the right order, then print the 12 characters.",
    code="""0 0 Q                  # ( eax ebx ecx edx )
V_ 4 A l               # edx: characters 4-7
V_ 8 A l               # ecx: 8-11
V_ l                   # ebx: 0-3
!                      # eax
V_ PUTS CR H
:V_ .zero 16""",
    expect="CATG64EmuCPU",
    tips=["Q for query the CPU. Before this change, Q was QUIT.",
          "On VirtualBox with an Intel host this prints GenuineIntel."]),

"CTXSW": dict(
    what=["Switches contexts: ( save load -- ). It saves RSP and the data stack pointer to the 16 bytes at "
          "<i>save</i>, then loads both from <i>load</i>. Execution continues wherever the loaded RSP returns to, "
          "so two pieces of code can take turns, each with its own pair of stacks."],
    use_title="A coroutine",
    use_text="The coroutine counts from 100, the main loop from 1; each CTXSW hands over to the other.",
    code="""COROUT TS 8 S T                 # first switch "returns" into COROUT
TS 8 S CT T   DS CT 8 A T
1
:ML "main " D PUTN "  " GO C  1 A D 4 L ML *  ! CR H
:GO   CM CT x R
:BACK CT CM x R
:COROUT 100
:CL "co " D PUTN CR BACK C 1 A CL B
:CM .zero 16
:CT .zero 16
.zero 4096
:TS .quad 0
.zero 4096
:DS .quad 0""",
    expect="main 3  co 102",
    tips=["x for conteXt switch. The OS's <code>tasks</code> command and its disk-program loader are built on it.",
          "In a gene CTXSW becomes two DROPs."]),
}
