"""What CATG64 learned between version 1.0 and 1.1 of this app: sound, USB, SATA, more cores,
virtual PCs, the browser's insides, and the programs that read DNA."""
from .dsl import q, t, order, explain
L = lambda f, s: f"lib/{f}.aa|{s}"
P = lambda f, s: f"examples/apps/{f}.aa|{s}"

# -- hardware ---------------------------------------------------------------
q("sys", "How does a PC's second processor core get work in CATG64?",
  "A program hands out parts of a sum with ONCORES", ["Every window gets a core of its own", "The BIOS spreads the programs", "The timer moves tasks between cores"],
  "One cook runs the kitchen. The others only chop, and only when asked.",
  "`ONCORES (routine parts bytes -- ok)` runs the routine once for each part number, on all cores, and returns when all parts are done. Whoever finishes takes the next part. The OS and its windows stay on one core.",
  "`landscape` and `world` draw their pictures this way; `family` compares genes.", L("smp", "part from 0 to parts-1, on all cores"))
q("sys", "Why may a part that runs on another core not call PUTN?",
  "The kernel's routines keep their numbers in variables that are there only once", ["Other cores have no screen", "PUTN is too slow", "Other cores run in 32-bit mode"],
  "Two people writing on the same notepad at the same time.",
  "Each core gets its own copy of the program's memory, 0x200000 to 0xFFFFFF, but the kernel's variables above 0x1000000 are shared. Results go to `SHARED`, a place for each part.",
  "No printing, no files, no FILLRECT and no ONCORES inside a part.", L("smp", "none of them (no printing, no files"))
q("sys", "What is DMA?",
  "A device moves data to or from memory by itself", ["The CPU copies each byte through a port", "A kind of fast memory chip", "A way to encrypt a disk"],
  "You give the courier the address, instead of carrying every box yourself.",
  "Direct memory access. The AHCI driver writes a small table that says what to read and where it goes. The controller does the rest and clears a bit when it is done.",
  "The IDE driver does the opposite, programmed I/O: 256 words read by the CPU, one by one.", L("ahci", "data goes; the controller reads both, moves the data itself (DMA)"))
q("sys", "A device using DMA knows nothing of page tables. What must a driver do about it?",
  "Look up the physical address first", ["Turn paging off", "Use only even addresses", "Ask the BIOS for the address"],
  "The courier needs the real street address, not your nickname for the place.",
  "A task's memory at 0x400000 really lies somewhere else. So the SATA driver translates every address, and no transfer crosses a 2 MB page, because the next page may lie elsewhere.",
  "The same bug would show up only for programs in windows, not in the shell.", L("ahci", "The card knows nothing of page tables"))
q("sys", "What is a ring buffer, as used by USB and sound drivers?",
  "A fixed piece of memory that is filled round and round", ["A file that grows", "A list sorted by size", "A backup of the last message"],
  "A carousel: one puts things on, the other takes them off.",
  "Writer and reader each have a position and start again at the front. USB's entries carry a bit that says whose turn it is, and it is turned over every time round.",
  "The sound card plays 32 buffers of 10 ms in a ring.", L("usb", "through rings in memory, of 16-byte entries (TRB)"))
q("sys", "How can the rest of the OS use a USB keyboard without knowing about USB?",
  "The driver turns its reports into the bytes of an old PS/2 keyboard", ["The BIOS translates it", "Every program has a USB library", "USB keyboards send letters, not keys"],
  "An interpreter at the door: inside, everyone goes on speaking the old language.",
  "A USB keyboard in its simple \"boot protocol\" sends 8 bytes with the keys that are down. `lib/usb.aa` makes scan codes of the changes and hands them to the same routine as the PS/2 interrupt.",
  "So Ctrl, F12 and KEYDOWN work the same with both.", L("usb", "sends, and goes the same way from there"))
q("sys", "How does CATG64 run another operating system in a virtual PC?",
  "AMD-V lets the CPU run it directly, and stops when it touches a device", ["It translates every instruction to codons", "It reboots into it", "It sends it to a server"],
  "The guest thinks it has the house to itself. It only meets the landlord when it touches a switch.",
  "VMRUN starts the guest with its own registers and nested page tables. An access to an intercepted port makes it exit, and `lib/hvpc.aa` plays the device.",
  "It needs an AMD processor with the feature switched on, and nested paging, which VirtualBox doesn't pass on, so it has run only in QEMU.", L("svm", "AMD-V: running a virtual PC on the real processor"))
q("sys", "All 64 codons are taken. How does the hypervisor use VMRUN, which has no opcode?",
  "A small piece of nasm code is included as bytes and called", ["A 65th opcode was added", "The INT opcode does it", "It changes its own code"],
  "The alphabet is full, so a sentence in another language is quoted.",
  "`svm.asm` is assembled into `svm.bin`, included with `.incbin`, and called with `C` like any routine.",
  "The code that wakes the other cores is stored in a similar way, made by `tools/smpcode.py`.", L("svm", "instructions needed (VMRUN, VMLOAD, ...) are in svm.asm"))
t("sys", "How many sound frames a second does CATG64 send to the sound card?", ["48000", "48,000", "48 000", "48 kHz", "48kHz"],
  "The usual rate of PC sound cards.",
  "48,000 stereo frames of 16 bits a channel. The mixer makes 480 of them in each 100 Hz timer tick.",
  "A frame is 4 bytes, so that is 192,000 bytes a second.", L("sound", "Both play 48000 stereo frames a second"))

# -- the OS -----------------------------------------------------------------
q("os", "How does music keep playing while a program computes?",
  "The timer interrupt starts the notes and keeps the card fed", ["The program checks a clock in its loop", "The sound card stores the whole song", "A second core plays it"],
  "A music box in the next room, wound up once.",
  "`SONG` copies the song and returns at once. 100 times a second the timer's handler sees whether a row is due and mixes the next 10 ms.",
  "Turn interrupts off for too long, and the music stops.", L("music", "The timer interrupt (__MUS_TICK) starts the notes"))
q("os", "How many sounds can `lib/sound.aa` play at the same time?",
  "Eight", ["One", "Two", "Sixty-four"],
  "A choir of eight.",
  "Eight voices are added together in software. The card itself only gets the finished mix. Songs share the voices with SOUND.",
  "`SOUND (wave pitch volume ms -- voice | -1)`", L("sound", "the card, and eight voices mixed for it"))
q("os", "What does the OS look for when it searches for its disk?",
  "A CATG64 file system, on IDE disks first and then on SATA", ["The biggest disk", "The first disk, whatever is on it", "A file called kernel.aa"],
  "It tries every door, but only walks in where its own name is on the bell.",
  "Units 0 to 3 are the IDE cables, 4 and up are SATA disks on an AHCI controller. A SATA disk without a CATG64 file system is somebody else's and is left alone.",
  "So a PC's own Windows or Linux disk is not touched.", L("disk", "(a SATA disk without one is somebody else's)"))
q("os", "Where are the desktop's settings kept?",
  "In the text file `/catg.cfg`", ["In the BIOS's memory", "Inside the kernel image", "On GitHub"],
  "A note on the fridge that anyone can read and change.",
  "Lines of `name=value`. The `settings` program writes it, the desktop reads it, and programs use CONFGET and CONFSET.",
  "An unknown name is passed over.", L("conf", "the machine's settings, kept in /catg.cfg"))
q("os", "F12 takes a screenshot. Why doesn't the keyboard's interrupt handler save the file itself?",
  "An interrupt must not use the disk", ["The keyboard has no access to memory", "PNG files are too large", "F12 is handled by the BIOS"],
  "The doorbell only rings. Somebody else goes to the door.",
  "The disk driver may be in the middle of a transfer when the interrupt comes. So the handler only notes the key, and the picture is saved when somebody next asks for input.",
  "The files are `/shots/shot-001.png` and up.", L("shot", "only notes that the key was pressed (an interrupt must not"))
q("os", "Why is a desktop screenshot only 1 or 2% of its raw size as PNG?",
  "Each row is stored as its difference from the row above, and equal runs shrink to almost nothing", ["Half of the pixels are left out", "Only 16 colours are kept", "The picture is made smaller"],
  "\"Same as above\" is a short sentence, however long the line.",
  "PNG's filter \"Up\" turns equal rows into zeros, and deflate writes long runs as one match. Nothing is lost.",
  "A 3-D picture, with few equal pixels, comes out at about a third.", L("shot", "desktop comes out at 1 or 2% of its size"))
q("os", "What does the JavaScript compiler in the OS produce?",
  "CATG64 opcodes, which are machine code", ["Python", "Another JavaScript program", "HTML"],
  "It stops translating aloud and writes the translation down.",
  "`lib/jsjit.aa` walks a busy function's tree once and writes an opcode template for each step. For unusual values it calls the evaluator's own routines, so the results are the same.",
  "So a web page's function can be read as DNA.", L("jsjit", "the busy JavaScript functions, compiled to codon code"))
q("os", "A page is opened again. How can the browser avoid loading a picture that hasn't changed?",
  "It asks \"only if it changed\", and the server answers 304", ["It compares the colours", "It always loads everything again", "It asks the DNS server"],
  "\"Anything new?\" \"No.\" That is a much shorter conversation.",
  "Within `max-age` the kept copy is used without asking. After that, If-None-Match or If-Modified-Since lets the server answer 304 without the data.",
  "`no-store` forbids keeping it at all.", L("webcache", "If-Modified-Since, so that it can answer 304"))
q("os", "Why do pictures from other sites get no cookies in the CATG64 browser?",
  "So that nobody can follow the reader from site to site", ["Pictures can't contain text", "Cookies are too big", "The disk would fill up"],
  "A shop may know you in the shop, but not follow you home.",
  "A picture, sheet, script or fetch from a site other than the page's neither sends nor leaves cookies. These third-party cookies are what trackers used.",
  "Cookies with a date are kept in `/cookies.txt`.", L("cookie", "and leaves none, so nobody follows the reader from site to site"))
q("os", "In CSS, two rules give the same element a colour. What decides, after !important and the origin?",
  "The more specific selector, then the later rule", ["The shorter rule", "The rule with the brighter colour", "Always the first rule"],
  "\"You in the red hat\" beats \"everybody\".",
  "An id counts more than a class, a class more than a tag. If they are equal, the one that comes later wins. `lib/css.aa` sorts the declarations this way and applies them in turn.",
  "`#menu` beats `.menu`, which beats `div`.", L("css", "sorted (origin, specificity, order, then !important)"))
q("os", "What should you know before typing `serve`?",
  "Anyone who can reach the computer can read the disk while it runs", ["It deletes the disk", "It needs a password file", "It only works with HTTPS"],
  "You open the shop, and there is no lock on the shelves.",
  "`serve` answers GET and HEAD on port 80 until you press q. Nobody can write, and the browser's cookies and bookmarks are never sent, but there is no password.",
  "Nothing listens before you type it.", L("webserve", "password: while it runs, whoever can reach this computer"))
q("os", "In `duo`, two computers play a game without a referee. How is cheating prevented?",
  "Each keeps the board and checks the other's moves against the rules", ["The server decides", "Moves are signed with a certificate", "The loser is asked"],
  "Two chess players by post, each with a board at home.",
  "Only moves go over the wire, as lines such as `M 1 4`. Both sides know the rules, and a move that isn't allowed changes nothing.",
  "What the other side sends is cleaned: no escape codes reach the screen.", L("duo", "Nobody is the referee"))
q("os", "Every file has its own icon and jingle on the desktop. Where do they come from?",
  "From random numbers started by a number made from the file's bytes", ["They are stored in the directory entry", "An artist drew them", "From the file's name"],
  "A fingerprint you can see and hear.",
  "The size and the first 64 KB are mixed into one number, a hash. The same bytes always give the same icon; another byte there gives another one.",
  "So you notice a changed file by its icon.", L("badge", "the same icon and jingle on every machine"))
explain("os", "Explain why a program in an endless loop no longer freezes the desktop, and why the kernel itself still can.",
  ["Tasks yield when they wait or print", "The timer stops a task that only computes", "Not inside kernel routines: their variables are shared", "So long kernel work is not interrupted"],
  "A program normally gives the CPU back itself, when it waits for a key or has printed for a while. One that only computes never does, so the timer interrupt looks which task is running and switches after 2 ticks. That is only safe in the program's own code. The kernel's routines keep their numbers in variables that every task uses: stop one halfway and let another task call it, and the first one continues with wrong numbers. So inside the kernel the timer waits, and long kernel work, such as laying out a big page, still holds everything up.",
  L("task", "the kernel's routines keep their numbers in variables that every task"))

# -- biology, from the programs that read DNA --------------------------------
q("bio", "What does Cas9 need next to its target before it cuts?",
  "A PAM: the three bases NGG", ["A stop codon", "A start codon", "A poly-A tail"],
  "The right street isn't enough; the house needs a green door.",
  "The guide RNA matches 20 bases, and directly after them must come any base and two Gs (for the usual Cas9). On the other strand that reads CCN.",
  "In `crispr`, n and p jump from PAM to PAM.", P("crispr", "a PAM, the three bases NGG"))
q("bio", "What is an off-target in CRISPR?",
  "A similar place where Cas9 cuts by mistake", ["A gene without a PAM", "A cell that dies", "A guide that is too long"],
  "A key that also opens the neighbour's door.",
  "Cas9 tolerates some mismatches, more of them far from the PAM. Close to it, in the seed, it is strict. Good guides have few near matches elsewhere.",
  "The `crispr` game takes 12 points for each.", P("crispr", "(the seed) and careless further off"))
q("bio", "Why does DNA run through a gel from the minus to the plus side?",
  "Its phosphates are negatively charged", ["It is heavier than water", "The dye pulls it", "The enzymes push it"],
  "Opposites attract.",
  "Every phosphate in the backbone carries a negative charge. The gel's net holds long pieces back, so short ones get further.",
  "`gel dna/large/phage-lambda.fa`", P("gel", "DNA is negative, so the"))
q("bio", "EcoRI cuts at GAATTC. What is special about that sequence?",
  "Its reverse complement is the same", ["It contains a start codon", "It has no G or C", "It occurs only in bacteria"],
  "It reads the same on both strands, like a palindrome.",
  "GAATTC on one strand is GAATTC on the other, read 5' to 3'. The enzyme cuts each strand after its G, which leaves overhanging, \"sticky\" ends.",
  "BamHI's GGATCC is one too.", P("gel", "EcoRI cuts G^AATTC and BamHI cuts G^GATCC"))
q("bio", "What decides how `fold` folds an RNA?",
  "The pairing with the least free energy", ["The most base pairs at any price", "The order of its codons", "Chance"],
  "A ball rolls to the lowest point of the valley.",
  "Zuker's method finds it among all folds without crossing pairs: stacked pairs hold the molecule together, loops cost energy. The energies were measured in the laboratory.",
  "G–C pairs hold better than A–U, and G–U pairs are possible too.", P("fold", "of all: Zuker's method (1981)"))
q("bio", "How does neighbour joining build a family tree?",
  "From how different each pair of sequences is, joining two at a time", ["From the species' names", "By the age of the fossils", "From the length of the genomes"],
  "Seat the closest relatives together first, then treat them as one.",
  "It starts with a table of distances between all pairs. In every step it joins the two that make the tree shortest. Repeating this with positions drawn by lot (the bootstrap) shows how sure each branch is.",
  "`family` does this with the mitochondria in /dna/large.", P("family", "Neighbour joining (Saitou and Nei 1987)"))
q("bio", "How can a message be hidden in a gene without changing its protein?",
  "By choosing between codons that mean the same amino acid", ["By adding a second stop codon", "By reversing the gene", "By replacing the introns"],
  "Say the same thing with other words, and let the choice of words be the code.",
  "Leucine has six codons, so choosing one of four carries 2 bits. Methionine and tryptophan have one each and carry nothing.",
  "`secret dna/small/human-insulin.fa mine.fa meet me at noon`", P("secret", "in its protein, so the choice can carry a message"))
q("bio", "Species use the codons for one amino acid unequally often. Why does this matter when a human gene is put into bacteria?",
  "Codons that are rare there can slow the ribosome down", ["Bacteria read only DNA without T", "The protein gets other amino acids", "Bacteria have 32 codons"],
  "An accent: everyone understands, but it takes longer.",
  "This is codon usage bias. Common codons tend to have plenty of matching tRNA. So genes are often rewritten with the host's favourite codons, and the protein stays the same.",
  "`codonuse` counts all 64 in a gene.", P("codonuse", "in which they like"))
q("bio", "Files stored as DNA need error correction. What does `vault` use?",
  "Reed and Solomon's parity in every strand", ["A second copy of each base", "A stop codon after each byte", "Nothing: DNA makes no errors"],
  "Enough spare pieces that the puzzle can be finished even if some are wrong.",
  "Each strand has 100 bytes, 20 of them parity, which mends up to 10 wrong bytes anywhere in it. CDs and QR codes use the same family of codes.",
  "Press D to damage a base and S to mend it.", P("vault", "of Reed and Solomon's parity (1960)"))
q("bio", "In `epidemic`, why does a virus that mutates far enough infect people again?",
  "Their immune memory only fits strains like the one they had", ["It becomes a bacterium", "People forget after one day", "Mutated viruses are always deadlier"],
  "The guard knows a face. A good enough disguise gets past.",
  "In the program a host that was ill is safe from strains less than four codons away, for seventy ticks. In real life this is antigenic drift, the reason for a new flu vaccine each year.",
  "The family tree on the right shows the strains branching.", P("epidemic", "remembers the strain that made it ill"))
q("bio", "What does a genetic algorithm such as `breeder` need to find a program?",
  "Variation, and a score that decides who has children", ["A programmer who knows the answer", "A very large genome", "A network connection"],
  "Keep the best, copy them with mistakes, repeat.",
  "32 random genomes run in a sandbox and are judged by what they emit. The better ones are mixed and mutated for the next generation. Nobody writes the solution.",
  "`breeder number 1234`", P("breeder", "Thirty-two genomes, 4 to 32 codons each, begin as noise"))
order("bio", "Put one turn of the ribosome in order, as `ribosome` shows it.",
  ["A tRNA with the matching three letters comes to the A site", "The chain moves over to the new amino acid", "Everything moves on by one codon", "The empty tRNA leaves through the E site"],
  "Arrive, take over, step, leave.",
  "The A site takes the arriving tRNA, the P site holds the one with the chain, and the E site is the exit.",
  P("ribosome", "a tRNA comes to the free place on the right (the A site)"))

# -- the language -----------------------------------------------------------
q("lang", "What does `0x11 KEYDOWN` tell a game that EVENT doesn't?",
  "Whether the key is held down right now", ["How often it was pressed today", "Which window has the focus", "The key's colour"],
  "EVENT is the doorbell. KEYDOWN looks whether the finger is still on it.",
  "Events come when something changes. To steer while a key is held, a game asks in every picture. KEYDOWN takes the key's scancode (0x11 is W), not its letter.",
  "`games/helix` steers this way.", "CATG64.py|\"KEYDOWN\": \"__TERM_KEYDOWN C\"")
