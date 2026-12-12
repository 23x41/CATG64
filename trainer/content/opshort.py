"""One line per opcode: the answer to "what does it do?"."""
SHORT = {
"LIT": "Pushes the number that follows it", "DUP": "Copies the top item", "DROP": "Removes the top item",
"SWAP": "Exchanges the top two items", "OVER": "Copies the second item to the top", "ROT": "Brings the third item to the top",
"PICK": "Copies the item n places down", "TOR": "Moves the top item to the return stack", "RFROM": "Moves an item back from the return stack",
"ADD": "Adds the top two", "SUB": "Subtracts the top from the second", "MUL": "Multiplies the top two", "DIV": "Divides, signed, dropping the remainder",
"MOD": "Gives the signed remainder", "UDIVMOD": "Divides unsigned and gives remainder and quotient", "NEG": "Changes the sign",
"AND": "Keeps the bits set in both", "OR": "Keeps the bits set in either", "XOR": "Keeps the bits that differ", "INV": "Flips all 64 bits",
"SHL": "Shifts left, filling with zeros", "SHR": "Shifts right, filling with zeros", "SAR": "Shifts right, copying the sign bit",
"EQ": "1 if the top two are equal", "LT": "1 if second < top, signed", "GT": "1 if second > top, signed", "ULT": "1 if second < top, unsigned", "NOT": "1 if the top is 0, else 0",
"JMP": "Jumps always", "JZ": "Jumps if the flag is 0", "JNZ": "Jumps if the flag is not 0", "CALL": "Calls a routine, leaving a return address", "RET": "Returns from a routine", "HALT": "Stops the machine, or ends the program",
"FETCH": "Reads 64 bits from memory", "STORE": "Writes 64 bits to memory", "FETCH8": "Reads one byte", "STORE8": "Writes one byte", "FETCH16": "Reads 16 bits", "STORE16": "Writes 16 bits",
"FETCH32": "Reads 32 bits", "STORE32": "Writes 32 bits", "MOVE": "Copies a block of bytes", "FILL": "Fills a block with one byte value",
"INB": "Reads 8 bits from an I/O port", "OUTB": "Writes 8 bits to an I/O port", "INW": "Reads 16 bits from an I/O port", "OUTW": "Writes 16 bits to an I/O port", "INL": "Reads 32 bits from an I/O port", "OUTL": "Writes 32 bits to an I/O port",
"START": "Does nothing; it marks the start", "WAIT": "Sleeps until the next interrupt", "CLI": "Switches interrupts off", "STI": "Switches interrupts on", "INT": "Raises a software interrupt",
"LIDT": "Loads the interrupt table register", "LGDT": "Loads the segment table register", "LTR": "Loads the task register (TSS)", "GETREG": "Reads a control register or stack pointer", "SETREG": "Writes a control register or stack pointer",
"RDMSR": "Reads a model-specific register", "WRMSR": "Writes a model-specific register", "CPUID": "Asks the CPU about itself", "CTXSW": "Switches both stacks to another task",
}
GROUPS = [("Stack", "LIT", 9), ("Arithmetic", "ADD", 7), ("Bits", "AND", 7), ("Compare", "EQ", 5), ("Control", "JMP", 6),
          ("Memory", "FETCH", 10), ("Port I/O", "INB", 6), ("CPU / system", "START", 14)]
