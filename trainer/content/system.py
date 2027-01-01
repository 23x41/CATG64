from .dsl import q, t, order, explain
A = "runtime.asm|"; C = "CATG64.py|"; R = "README.md|"; K = "examples/kernel.aa|"; S = "lib/std.aa|"

q("sys", "What is the IDT?",
  "A table of 256 entries that says where each interrupt's handler is", ["A list of files on disk", "The CPU's instruction cache", "The table of memory pages"],
  "The emergency numbers list on the wall: for every kind of alarm, who to call.",
  "Interrupt Descriptor Table. In long mode each gate is 16 bytes, so the table is 4 KB. CATG64 puts it at 0x100000.",
  "Vector 14, the page fault, is at 0x100000 + 14*16.", A + "IDT (256 x 16 bytes)")
q("sys", "What does the interrupt flag (IF) control?",
  "Whether the CPU accepts hardware interrupts", ["Whether exceptions happen", "Whether memory is writable", "Whether the fan runs"],
  "It's the \"do not disturb\" sign.",
  "IF is bit 9 of RFLAGS. CLI clears it and STI sets it. Exceptions such as page faults, and non-maskable interrupts, arrive regardless.",
  "Interrupts are off when your program starts.", "tools/sysbook/_glossary.html|bit 9 of RFLAGS")
q("sys", "What does `hlt` (the WAIT opcode) do?",
  "Stops the CPU until the next interrupt", ["Turns the computer off", "Ends the program", "Waits one second"],
  "Take a nap, and wake me when the bell rings.",
  "With IF set, any unmasked interrupt wakes it and execution goes on after the `hlt`. With IF clear it sleeps forever (apart from NMI and reset), which is exactly how HALT stops the machine.",
  "The OS idles in `hlt`, so a quiet VM uses almost no CPU.", S + "nothing to do: run the idle hook (network), then hlt")
q("sys", "A hardware IRQ 1 (keyboard) arrives. Which vector does it use in CATG64?",
  "33", ["1", "9", "14"],
  "The first 32 numbers belong to CPU errors, so devices start at 32.",
  "The runtime remaps the PICs to vectors 0x20 to 0x2F. With the BIOS default IRQ 0 to 7 would land on vectors 8 to 15, right on top of the CPU exceptions.",
  "Timer = 32, keyboard = 33, mouse (IRQ 12) = 44.", A + "remap the PICs to vectors 0x20-0x2F")
q("sys", "What is an EOI, and what if a handler forgets it?",
  "End Of Interrupt, sent to the PIC; without it, no more interrupts from that line", ["Error On Input; the CPU resets", "Enable Other Interrupts; nothing", "End Of Image; the disk stops"],
  "Tell the receptionist you've dealt with the visitor. Otherwise they won't send the next one.",
  "Write 0x20 to port 0x20, and for IRQ 8 to 15 to port 0xA0 as well. Until then the PIC holds back that line and all lower priorities.",
  "`K 0 EOI` in the timer handler.", S + ":__EOI")
q("sys", "How do you install a handler for vector 32?",
  "`MY_ISR 32 SETVEC`", ["`MY_ISR 32 LIDT`", "`32 MY_ISR C`", "`INT 32 MY_ISR`"],
  "Write your name next to number 32 on the list.",
  "SETVEC stores the address at `HANDLERS + 8*vector`. The IDT itself never changes: its stubs look the handler up in that table. 0 means default.",
  "Then `0 IRQON` unmasks the line and `STI` opens the door.", S + ":__SETVEC")
q("sys", "What does a CATG64 interrupt handler find on the data stack?",
  "`( frame vector -- )`: the saved registers' address and the vector", ["Nothing at all", "The key that was pressed", "The return address only"],
  "It gets the number of the alarm and a photo of what the CPU was doing.",
  "The frame lists 15 registers, then the vector (+120), error code (+128), RIP (+136), CS, RFLAGS, RSP and SS. The handler must drop both values and end with `R`.",
  "`! !` at the start of a simple timer handler drops them.", A + "is called with ( frame vector -- )")
q("sys", "What happens if a handler changes FRAME_RIP?",
  "The interrupted program resumes at the new address", ["Nothing, it's only a copy", "The CPU raises an exception at once", "The handler runs twice"],
  "Change the bookmark and the reader carries on from another page.",
  "Everything is restored from the frame and `iretq` takes RIP from it. It's how a kernel skips a faulting instruction, delivers signals or enters ring 3.",
  "`tests/hwtest.aa` recovers from a page fault this way.", R + "**edit** the frame")
q("sys", "What is a page fault?",
  "Exception 14: an address can't be translated or the access isn't allowed", ["A bad sector on the disk", "A missing web page", "A stack overflow in Python"],
  "You went to a house number that isn't on the map, or that you may not enter.",
  "The CPU pushes an error code (present? write? user?) and puts the bad address in CR2. If no handler is installed, the runtime prints the report and halts.",
  "The shell's `crash` command causes one on purpose.", "tools/sysbook/_glossary.html|Exception 14")
q("sys", "Which register holds the address that caused a page fault?",
  "CR2", ["CR0", "CR3", "RIP"],
  "CR2 is the CPU's note of the bad address.",
  "FRAME_RIP is the instruction that *made* the access and CR2 the address it *wanted*. Read it with `2 GETREG`.",
  "`CATG64 EXCEPTION 0E ERR … RIP … CR2 …`", A + "mov rdx, cr2")
q("sys", "What does CR3 hold?",
  "The physical address of the top page table (PML4)", ["The stack pointer", "The interrupt flag", "The last error code"],
  "It tells the CPU where to find the map.",
  "The boot code loads 0x1000. Writing CR3 also flushes the TLB, the CPU's memory of recent translations, so you reload it after changing tables.",
  "`3 GETREG PUTHEX` prints 0000000000001000.", A + "mov cr3, eax")
q("sys", "CATG64's page tables are an *identity map*. What does that mean?",
  "Every virtual address equals the physical one", ["Each program has its own copy", "Pages are named after files", "Only one page exists"],
  "The map shows every house at its real address.",
  "Paging is compulsory in long mode, but you can choose a boring map: address X goes to X. Here the first 4 GB are mapped with 2 MB pages. `lib/task.aa` later remaps 14 MB per task.",
  "Writing to 0xB8000 really reaches the VGA memory.", A + "page tables: identity map 4 GB with 2 MB pages")
q("sys", "Why are 2 MB pages handy for the boot code?",
  "Fewer tables: one level of the tree can be left out", ["They are required in long mode", "They can't cause page faults", "They use less electricity"],
  "Bigger tiles cover the floor with fewer pieces.",
  "With bit 7 (PS) set in a page-directory entry, it maps 2 MB directly and no page table is needed. 2,048 entries cover 4 GB, and all tables fit in 24 KB.",
  "Entry value 0x83 = present + writable + 2 MB page.", A + "present, writable, 2 MB page")
q("sys", "What is the GDT still used for in 64-bit mode?",
  "Code mode, privilege rings and the TSS", ["Memory limits for each segment", "The list of files", "Screen resolution"],
  "Once a map of memory; now mostly a list of badges: who may do what.",
  "Base and limit are ignored for code and data. But CS picks a descriptor that says \"64-bit code, ring 0\", and the TSS descriptor is needed for `ltr`.",
  "0x08 kernel code, 0x10 kernel data, 0x18 user data, 0x20 user code.", A + "; 0x08 kernel code, 64-bit")
q("sys", "What is the TSS for in long mode?",
  "It lists the stacks to switch to on interrupts", ["It stores a whole task's registers", "It is the system clock", "It holds the page tables"],
  "When the alarm goes, this card says which desk to use.",
  "RSP0 is the stack for coming from ring 3 to ring 0, and the IST entries are up to seven emergency stacks. Saving registers, as the name suggests, was its 32-bit job. Load its selector with LTR.",
  "A double-fault handler on its own IST stack survives a broken RSP.", "tools/sysbook/_glossary.html|Task-state segment")
q("sys", "What does a triple fault do?",
  "Resets the machine", ["Prints three errors", "Kills the program", "Starts the debugger"],
  "Reporting an error failed, and reporting that failed too. The CPU gives up and restarts.",
  "Exception → fault while delivering it (double fault, vector 8) → fault while delivering that. A typical cause is loading a wrong IDT.",
  "`lidt [idt_null]` before long mode means any surprise interrupt there would reset the PC.", "tools/sysbook/_glossary.html|Failure to deliver even a double fault")
q("sys", "What is an MSR?",
  "A numbered CPU register for settings, read with RDMSR", ["A memory sector record", "A kind of disk", "A network address"],
  "A long wall of numbered switches and dials inside the CPU.",
  "Model-specific register. 0xC0000080 is EFER, with the long-mode bits, and 0x10 is the time-stamp counter. `rdmsr` returns EDX:EAX, and the template joins the halves into one 64-bit number.",
  "`0xC0000080 RDMSR PUTHEX`", C + '"RDMSR": "mov rcx')
q("sys", "In which order does CPUID leaf 0 return the vendor string?",
  "EBX, EDX, ECX", ["EAX, EBX, ECX", "EBX, ECX, EDX", "ECX, EDX, EBX"],
  "Four letters at a time, in an order nobody expects.",
  "\"Genu\" in EBX, \"ineI\" in EDX and \"ntel\" in ECX. EAX has the highest leaf supported.",
  "`hello.aa` stores EDX at +4, ECX at +8 and EBX at +0.", "examples/hello.aa|CPUID")
q("sys", "What does CTXSW save and load?",
  "RSP and RBX: the two stack pointers", ["All 16 registers", "The page tables", "The screen contents"],
  "Swap the two piles and you have swapped the program, as everything it knows is on its piles.",
  "No other register lives between opcodes, so 16 bytes are a whole context. RIP needs no saving: it is the return address on the stack being switched away from.",
  "Always follow it with `R`: the RET returns into the *other* task.", C + '"CTXSW": ("mov rsi')
q("sys", "How do you start a brand new task with CTXSW?",
  "Give it a fresh return stack whose top cell is the entry address", ["Call it with C", "Put its name in the GDT", "Write its code to CR3"],
  "Forge a note that says \"come back to here\", although it was never there.",
  "The first switch to it runs `R`, which pops the entry address. If that happens inside an interrupt handler, the task starts with interrupts off and should begin with STI.",
  "`COROUT TS 8 S T` in the CTXSW example.", R + "To create a task, point its context at a fresh return stack")
q("sys", "What is *preemptive* multitasking?",
  "The timer takes the CPU from a program without asking", ["Programs take turns politely", "Two CPUs run at once", "The user chooses the program"],
  "The teacher's bell ends your turn, finished or not.",
  "A timer handler calls CTXSW. `tests/hwtest.aa` does this, and so does the desktop: a program that only computes is stopped after 2 ticks, but never inside a kernel routine, because those keep their numbers in variables every task shares.",
  "An endless loop hangs a cooperative system but not a preemptive one.", "lib/task.aa|# that only computes is stopped by the timer")
q("sys", "What does ring 0 mean?",
  "The most privileged level: every instruction is allowed", ["The first CPU core", "The boot sector", "The slowest mode"],
  "The machine room. Ring 3 is the lobby.",
  "CATG64 runs everything in ring 0, so a program can crash the machine. The GDT already has ring-3 segments, and the system opcode book has a program that goes down to ring 3 and back.",
  "`CLI` in ring 3 raises a general-protection fault.", R + "* everything runs in ring 0")
q("sys", "What does the PIT do?",
  "Produces timer interrupts at a chosen rate", ["Stores the date", "Controls the disk", "Maps memory"],
  "A metronome you can set.",
  "Programmable Interval Timer, base clock 1,193,182 Hz. `PITHZ` divides that by the rate you want and writes the divisor to port 0x40 in two bytes.",
  "`100 PITHZ` gives a divisor of 11931.", S + ":__PITHZ")
q("sys", "Why does the kernel talk to ports 0x70 and 0x71?",
  "They reach the CMOS clock (date and time)", ["They are the serial port", "They are the disk", "They control the speaker"],
  "The battery-backed watch on the motherboard.",
  "Write a register number to 0x70 and read its value from 0x71. Values are usually BCD: 0x59 means 59. The code waits while the update flag (register 0x0A, bit 7) is set.",
  "`EPOCH` reads it once, then counts timer ticks.", S + ":__CMOS")
q("sys", "What is memory-mapped I/O?",
  "Device registers that appear as memory addresses", ["A copy of the disk in RAM", "Ports that remember values", "A map drawn on screen"],
  "Some mailboxes on the street belong to machines. Put a letter in and something happens.",
  "The VGA text screen at 0xB8000 and the e1000 network card work like this, with FETCH and STORE. Port I/O uses a separate address space and `in`/`out`.",
  "`0x4F41 0xB8000 j` puts a white-on-red A in the corner.", "lib/net.aa|:__N_RD")
q("sys", "In VGA text mode, what are the two bytes of each cell?",
  "Character, then colour", ["Red, then green", "Row, then column", "Two characters"],
  "One byte says which letter and the next says what ink and paper.",
  "The low byte is the character. The high byte is the attribute: background in the upper 4 bits, foreground in the lower 4. 80 x 25 cells take 4,000 bytes.",
  "0x4F is white on red, used for exception reports.", A + "white on red")
q("sys", "What does the A20 gate have to do with booting?",
  "Until it's open, address bit 20 is forced to 0", ["It turns on the screen", "It selects the boot drive", "It starts the second CPU"],
  "A leftover from the 1980s: one wire is held down, so some memory looks like other memory.",
  "Old programs relied on addresses wrapping at 1 MB, so PCs kept a switch for line A20. `runtime.asm` asks the BIOS (AX = 0x2401) and then sets bit 1 of port 0x92.",
  "Closed, a write to 0x100000 would land at 0x0.", A + "; --- A20 ---")
q("sys", "What does `mask` mean for an IRQ?",
  "The PIC ignores that line", ["The handler is hidden", "The vector is encrypted", "The CPU handles it twice"],
  "Earplugs for one particular bell.",
  "Ports 0x21 and 0xA1 hold one bit per line: 1 = masked. The runtime masks all 16 at boot. `IRQON` clears a bit, and for lines 8 to 15 also opens line 2, where the second PIC is connected.",
  "CLI silences all of them at the CPU; a mask silences one at the PIC.", S + ":__IRQON")
q("sys", "Why do exceptions end a disk program but not the whole OS?",
  "EXEC puts its own handlers on vectors 0 to 31 while the program runs", ["Programs run in ring 3", "The CPU restarts only the program", "The BIOS catches them"],
  "While a guest is in the house, the kernel answers the alarms itself.",
  "`__APP_RUN` saves the handler table, points 32 vectors at `__APP_FAULT` and restores all of it afterwards. The fault handler switches back to the kernel's stacks with CTXSW.",
  "`fault` at the prompt shows \"program stopped by exception ...\".", "lib/disk.aa|exceptions 0..31 end the program, not the machine")
q("sys", "Why should the code between CLI and STI be short?",
  "The timer, keyboard and network have to wait", ["The CPU overheats", "Memory is read-only meanwhile", "STI expires"],
  "Hold up the traffic only while you cross the road.",
  "A pending IRQ is remembered once per line; a second one from the same source can be lost. The proper pattern saves RFLAGS, clears IF and restores it, as the CPUID template does.",
  "At 100 Hz, more than 10 ms with interrupts off loses clock ticks.", "tools/sysbook/_glossary.html|Critical section")
t("sys", "At 100 Hz, how many timer ticks are there in 5 seconds?", ["500"],
  "100 a second, for 5 seconds.",
  "The kernel keeps the count in `__TICKS` and the rate in `__HZ`. Uptime is one divided by the other.",
  "`__TICKS F 100 V PUTN` prints the seconds.", K + "K 100 PITHZ")
t("sys", "How many entries does the IDT have?", ["256"],
  "One for every value of a byte.",
  "A vector is 8 bits. Entries 0 to 31 are reserved for CPU exceptions; the rest are free for IRQs and system calls.",
  "`dw 256*16 - 1` is the table's limit.", A + "dw 256*16 - 1")
t("sys", "Which vector number is the page fault? (decimal)", ["14", "0x0E", "0E"],
  "Number fourteen on the list of CPU errors.",
  "The report prints it in hex, as 0E. 13 is general protection, 8 the double fault, 3 the breakpoint and 0 the divide error.",
  "`CATG64 EXCEPTION 0E`", "tools/sysbook/_glossary.html|Exception 14")

order("sys", "Put the set-up of a timer interrupt in a safe order.",
  ["CLI: interrupts off", "SETVEC: install the handler", "PITHZ: set the timer's rate", "IRQON: unmask line 0", "STI: interrupts on", "WAIT: sleep until a tick"],
  "Tell someone to answer the bell before you connect the bell.",
  "If interrupts came on before the handler was there, ticks would go to the default handler and be lost. The kernel follows this order, starting with interrupts off from boot.",
  K + "TIMER_ISR K 32 SETVEC")
order("sys", "A timer tick arrives. Put what happens in order.",
  ["The CPU pushes SS, RSP, RFLAGS, CS, RIP", "The stub pushes an error code and the vector", "isr_common pushes 15 registers", "The handler from HANDLERS is called", "The handler sends EOI and returns", "The registers are popped", "iretq resumes the program"],
  "Save everything, deal with it, put everything back.",
  "After the pushes the frame's address and the vector go on the data stack. The order of the saved registers is what makes the FRAME_ constants work.",
  A + "isr_common:")

explain("sys", "Explain how virtual addresses become physical ones.",
  ["CR3 points at the top table", "Parts of the address index each level", "The entry holds the next table or the page", "Entry bits hold permissions", "The TLB remembers results"],
  "The CPU cuts the address into 9-bit pieces. CR3 says where the top table (PML4) is. The first piece picks an entry there, which points to the next table (PDPT), where the second piece picks, and so on through the page directory. With 2 MB pages the walk stops there and the low 21 bits are the place within the page. Each entry also says whether the page is present, writable and open to ring 3; if not, you get a page fault. The TLB remembers recent answers, so this isn't done for each access.",
  A + "PML4[0] -> PDPT")
explain("sys", "Explain the difference between an interrupt, an exception and a software interrupt.",
  ["Interrupt: from a device, any time", "Exception: caused by the current instruction", "Software interrupt: INT n, on purpose", "All go through the IDT", "CLI only blocks the first"],
  "A hardware interrupt comes from outside, such as a timer or key, and can arrive between any two instructions. An exception is caused by the instruction being run: dividing by zero, or touching a page that isn't there. A software interrupt is the program itself running `INT n`, the classic way to make a system call. All three look up a vector in the IDT and use the same stub and frame. CLI holds back only hardware interrupts.",
  "tools/sysbook/_glossary.html|An event caused by the current instruction")
explain("sys", "Explain how CTXSW lets two programs take turns on one CPU.",
  ["Each task has two stacks", "All its state is on them", "CTXSW saves RSP and RBX, loads the other pair", "The next R returns into the other task"],
  "A CATG64 program keeps all it knows on its data stack and return stack; no register carries anything between opcodes. So each task gets its own pair of stacks, and \"which task is running\" just means which pair RSP and RBX point at. CTXSW stores the current pair in one 16-byte context and loads the other. The `R` that follows pops a return address from the *new* stack, and so continues where that task last called CTXSW. Call it from the timer handler and neither program notices.",
  R + "`CTXSW ( save load -- )` stores RSP and RBX")
explain("sys", "Explain why the PICs must be remapped.",
  ["By default IRQ 0 to 7 use vectors 8 to 15", "Those belong to CPU exceptions", "You couldn't tell a timer tick from a double fault", "The runtime moves them to 32 to 47"],
  "In the original PC the BIOS let IRQ 0 to 7 arrive on vectors 8 to 15. Intel uses those same numbers for exceptions: 8 is the double fault, 13 general protection, 14 the page fault. A handler for vector 8 couldn't know if a clock ticked or the system was collapsing. So the runtime reprograms both PICs with four command bytes each, moving them to 32 to 47, above the range reserved for the CPU, and then masks all lines until a driver asks for one.",
  A + "remap the PICs")
