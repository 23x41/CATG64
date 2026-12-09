The 64 opcodes, one example program each

These are the use-case programs from the coder's manual, one per
opcode, named by the opcode's byte. Each file starts with a comment
saying what the opcode does. Read one with the editor, or build and
run it on the OS.

A few of them are system programs (CLI, LIDT, WRMSR and friends) that
expect the whole machine to themselves: they run as written under
`python3 CATG64.py run`, and on the OS they may stop or upset it.

  01-lit.aa            K  AAA  Constants in every notation
  02-dup.aa            D  AGT  Square a number, keep a copy for a test
  03-drop.aa           !  CCA  Keep only the remainder
  04-swap.aa           Z  CTG  Subtract in the other order
  05-over.aa           U  CTC  x times (x + y)
  06-rot.aa            @  CGA  a times b minus c, when c arrived first
  07-pick.aa           '  AGG  Reach the third item
  08-tor.aa            {  GTA  Park a value during a calculation
  09-rfrom.aa          }  GTG  Reverse three numbers
  10-add.aa            A  AAG  Sum 1 to 100
  11-sub.aa            S  TCT  Days between two dates in the same year
  12-mul.aa            M  ATA  10 factorial
  13-div.aa            V  AGC  An average, and the edge cases
  14-mod.aa            %  CCT  Is it a leap year?
  15-udivmod.aa        v  TAT  Seconds into minutes and seconds
  16-neg.aa            ~  CCC  Absolute value by hand
  17-and.aa            P  TGG  Pull fields out of a packed value
  18-or.aa             O  TGC  Build a colour from its parts
  19-xor.aa            X  CTA  Scramble and unscramble a word
  20-inv.aa            \  GCT  Clear the low nibble
  21-shl.aa            <  CAT  Powers of two and a mask
  22-shr.aa            >  CAC  Take a 32-bit value apart
  23-sar.aa            a  ATC  Halve a negative number
  24-eq.aa             E  AAC  Count the spaces in a sentence
  25-lt.aa             L  TTC  The smallest of a list
  26-gt.aa             G  TTG  Clamp to a maximum
  27-ult.aa            u  ATT  Is it a lowercase letter? One comparison
  28-not.aa            N  AAT  Jump when a value is zero
  29-jmp.aa            B  TTA  A loop with its test in the middle
  30-jz.aa             J  TCA  If / else
  31-jnz.aa            *  CGC  Count down
  32-call.aa           C  TGT  A routine with arguments and a result
  33-ret.aa            R  TAG  Leave a routine early
  34-halt.aa           H  TAA  Stop on an error
  35-fetch.aa          F  TTT  Variables
  36-store.aa          T  CTT  A counter variable
  37-fetch8.aa         f  GAT  String length by hand
  38-store8.aa         t  GAC  Uppercase a string in place
  39-fetch16.aa        h  GAA  Sum a table of 16-bit values
  40-store16.aa        j  GAG  Fill in a 10-byte descriptor pointer
  41-fetch32.aa        k  GCC  Read a pixel's colour
  42-store32.aa        l  GCA  Paint a row of pixels in a buffer
  43-move.aa           m  GCG  Copy, and shift inside a buffer
  44-fill.aa           z  GTT  A ruler of dashes
  45-inb.aa            i  GGT  Ask the real-time clock how it counts
  46-outb.aa           o  GGC  Print without the library
  47-inw.aa            I  GGA  Who made the PCI host bridge?
  48-outw.aa           p  GGG  Hide the text-mode cursor
  49-inl.aa            y  GTC  Device and vendor ID in one read
  50-outl.aa           Y  AGA  Scan the first PCI slots
  51-start.aa          _  ATG  A marker in the code
  52-wait.aa           w  TGA  Sleep through five timer ticks
  53-cli.aa            c  ACT  A critical section
  54-sti.aa            e  ACC  Start counting ticks
  55-int.aa            n  ACA  A system call of your own
  56-lidt.aa           d  ACG  Point the CPU at an IDT
  57-lgdt.aa           b  CGG  Your own GDT
  58-ltr.aa            r  CGT  Build a TSS descriptor and load it
  59-getreg.aa         g  CAA  Are interrupts on? Is paging on?
  60-setreg.aa         s  CAG  Empty the data stack in one go
  61-rdmsr.aa          q  CCG  Is the CPU in long mode?
  62-wrmsr.aa          W  TCG  Turn on no-execute pages
  63-cpuid.aa          Q  TCC  The vendor string
  64-ctxsw.aa          x  TAC  A coroutine
