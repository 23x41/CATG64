from .dsl import q, t, order, explain
A = "runtime.asm|"; C = "CATG64.py|"; R = "README.md|"; K = "examples/kernel.aa|"

q("os", "What does the shell do with a word it doesn't know, such as `primes`?",
  "Looks for a built-in program, then a file of that name", ["Searches the internet", "Prints an error straight away", "Asks you to spell it again"],
  "Is it a command? A built-in program? A file? Only then: unknown command.",
  "`CMDTAB` is a table of name and routine addresses. If nothing matches, `__BN_FIND` searches the bundle and `FSFIND` the disk, and `RUNPROG` starts it.",
  "`primes 100` runs /primes with \"100\" in ARGV.", K + ":SH_UNK")
q("os", "At which address is a disk program loaded?",
  "0x400000", ["0x7C00", "0x100000", "0x1000000"],
  "Every program gets the same seat, at 4 MB.",
  "`APP_BASE` is 0x400000 and `APP_LIMIT` 0xE00000, so about 10 MB. Its data stack is just below at 0x300000 to 0x380000 and its return stack at 0x380000 to 0x400000.",
  "The kernel itself is at 0x1000000.", C + "APP_BASE     = 0x400000")
q("os", "How can several programs run in windows if all are loaded at 0x400000?",
  "Each task has its own physical memory mapped at the same addresses", ["They are moved when loaded", "Only one is really loaded", "Each one gets its own CPU core"],
  "Every guest lives in \"room 1\", but a switch changes which room the door opens to.",
  "A task switch rewrites seven 2 MB page-directory entries, so 0x200000 to 0xFFFFFF point at that task's own 14 MB. It also swaps the variables of the console, graphics and loader.",
  "Task k's memory starts at 0x10000000 + (k-1) * 14 MB.", "lib/task.aa|seven 2 MB page-directory entries")
q("os", "Is switching between the desktop's tasks preemptive or cooperative?",
  "Both: a program yields while it waits or prints, and the timer stops one that only computes", ["Only cooperative: an endless loop freezes the desktop", "Neither: each program has its own core", "The BIOS decides"],
  "The programs pass the microphone themselves, and a bell ends the turn of one who won't.",
  "`__TERM_EVENT` yields when the inbox is empty, and `__TERM_PUTC` yields every `TK_SLICE` (2) ticks. One that only computes is stopped by the timer after as many ticks (`__TK_PREEMPT`), but only in its own code: inside a kernel routine the timer waits for the next tick.",
  "The kernel is never stopped halfway through a disk write.", "lib/task.aa|# that only computes is stopped by the timer")
q("os", "How many program windows can be open at once?",
  "Seven", ["One", "Four", "Sixty-four"],
  "Eight task slots, and the desktop itself uses one.",
  "`TK_MAX` is 8 and slot 0 is the desktop. When all seven are in use, the window furthest back whose program has finished is closed to make room.",
  "It needs at least 354 MB of RAM; the VM gets 4,096 MB.", "lib/task.aa|.const TK_MAX")
q("os", "What is a FAT in CATG64FS?",
  "A table with one number per cluster, linking a file's clusters in a chain", ["A list of big files", "The folder with fonts", "A backup of the disk"],
  "A treasure hunt: each stop tells you where the next one is.",
  "File Allocation Table: a u32 per 4 KB cluster. 0 is free, 1 is the end of the chain, and anything else is the next cluster. Clusters 0 and 1 are reserved and the root folder is cluster 2.",
  "A 10,000-byte file uses 3 clusters: first → next → 1.", C + "FAT           u32 per cluster")
q("os", "How big is one directory entry in CATG64FS, and how many fit in a cluster?",
  "64 bytes, 64 per cluster", ["32 bytes, 128 per cluster", "512 bytes, 8 per cluster", "40 bytes, 102 per cluster"],
  "A neat 64 by 64.",
  "Name (40 bytes), type, kind, mode, first cluster, size and time. 4,096 / 64 = 64. A folder grows by adding another cluster to its chain.",
  "Names can be 39 characters: byte 40 is the closing 0.", C + "directory     a cluster chain of 64-byte entries")
q("os", "Why is a CATG64FS disk limited to 4,096 MB?",
  "The kernel keeps the whole FAT in 4 MB of memory", ["IDE disks end there", "File names would be too long", "VirtualBox doesn't allow more"],
  "The index has to fit on the desk.",
  "4 MB / 4 bytes per entry = 1,048,576 clusters, times 4 KB = 4 GB. LBA28 itself would allow 128 GB.",
  "`--disk-size 4096` is the maximum.", C + "DISK_MAX_MB = 4096")
q("os", "How does `lib/disk.aa` read a sector from the IDE disk?",
  "It writes the LBA to ports 0x1F2 to 0x1F7, waits, then reads 256 words from 0x1F0", ["It asks the BIOS", "It reads the disk as memory", "It sends an email to the controller"],
  "Fill in the request form, wait for \"ready\", collect 256 parcels.",
  "That is ATA PIO (programmed I/O), polled: the drive's interrupt is off and the code watches the status register, with a timeout. INW reads the 16-bit data port.",
  "256 words * 2 bytes = 512 bytes = one sector.", R + "polled ATA (IDE) PIO driver, LBA28")
q("os", "Why can't the running kernel just use BIOS calls for the disk?",
  "BIOS disk services are 16-bit real-mode code", ["They are too slow", "The BIOS is erased after boot", "They cost a licence fee"],
  "The BIOS speaks an older language than the CPU is now speaking.",
  "`int 0x13` expects real mode and the BIOS's own interrupt table. In long mode, `int 0x13` would go to vector 19 of our own IDT. So each device needs a driver written for 64-bit mode.",
  "The boot code reads the whole kernel *before* switching modes.", R + "needs no BIOS and no IRQ")
q("os", "What does the in-OS command `dna X.aa` do?",
  "Builds the source and writes it as DNA, one codon per opcode", ["Looks the file up at NCBI", "Counts its bases", "Turns a gene into source"],
  "Your program, spelled in A, C, G and T.",
  "It uses the packed genome format, then decodes the result and checks that it gives the same machine code, byte for byte. On the desktop: select a source tile and press d.",
  "`dna hello.aa` writes `hello.fa`, and that runs like `hello.aa`.", R + "goes the other way: it builds the source")
q("os", "What does the OS do when you run `hello.aa` from the shell?",
  "Assembles it with its own assembler, then runs it", ["Interprets it line by line", "Sends it to your PC to compile", "Opens it in the editor"],
  "The OS carries its own compiler.",
  "`lib/asm.aa` makes the same bytes as `CATG64.py disk`. Left out are `.macro`, `.builtin`, `.incbin` and `.video`.",
  "`asm hello.aa hi` saves the result as a program called `hi`.", R + "the OS assembles the CATG64 source and runs")
q("os", "How does the monitor set a breakpoint?",
  "It replaces a byte with `CC` (int3)", ["It inserts a HALT opcode", "It slows down the timer", "It marks the page read-only"],
  "It puts a bell on the stair. Step on it and the debugger wakes up.",
  "INT3 raises vector 3. The monitor's handler puts the original byte back and shows the state. To step, it decodes the opcode at RIP and puts a temporary breakpoint at the next one.",
  "`b 400100`, then `c` to run to it.", R + "Breakpoints are INT3")
q("os", "What does DHCP do when you type `net`?",
  "Asks the network for an IP address", ["Encrypts the connection", "Looks up a web site", "Tests the cable"],
  "New in town: \"hello everyone, which address may I use?\"",
  "The client broadcasts over UDP and gets an address, gateway and DNS server. Without an answer it falls back to VirtualBox's NAT defaults.",
  "In VirtualBox's NAT the guest is usually 10.0.2.15 and the host 10.0.2.2.", "lib/net.aa|set the card up and ask DHCP")
q("os", "What does ARP find out?",
  "The hardware (MAC) address that belongs to an IP address", ["The IP address of a name", "The fastest route", "Open TCP ports"],
  "\"Who has 10.0.2.2? Tell me where your door is.\"",
  "IP addresses lead between networks, but on the cable frames are delivered by MAC address. The answer is kept so it isn't asked for each packet.",
  "An idle CATG64 machine answers ARP and pings from GETC's idle hook.", "lib/net.aa|# Ethernet, ARP")
q("os", "Which protocol turns `example.com` into an IP address?",
  "DNS", ["DHCP", "ARP", "ICMP"],
  "The phone book of the internet.",
  "A small UDP question to port 53; the A record in the answer holds the IPv4 address. `dig NAME TYPE @SERVER` shows the raw result.",
  "`host example.com`", "lib/net.aa|a dotted address, or DNS A")
q("os", "Why does TCP need retransmission when IP doesn't have it?",
  "IP may lose packets; TCP promises they all arrive, in order", ["TCP is older", "IP packets are encrypted", "TCP is only used on Wi-Fi"],
  "IP posts letters and hopes. TCP numbers the pages and asks again for the missing ones.",
  "Each byte has a sequence number and the receiver acknowledges them. No ACK in time: send it again. `lib/net.aa` handles one TCP connection at a time.",
  "`wget` relies on it, `ping` (ICMP) doesn't.", R + "with retransmission")
q("os", "In TLS 1.3, what is X25519 used for?",
  "Agreeing on a secret key over an open line", ["Checking the server's name", "Compressing the page", "Signing the certificate"],
  "Two strangers mix paint in public and end up with the same secret colour.",
  "An elliptic-curve Diffie-Hellman exchange: each side sends a public key, and both compute the same shared secret. HKDF turns that into the traffic keys.",
  "If a server insists on P-256, it sends a HelloRetryRequest and the client tries again.", "lib/tls.aa|two groups, X25519 and P-256")
q("os", "What does the TLS client check about a certificate?",
  "Signatures up to a trusted root, the dates and the host name", ["Only that there is one", "The colour of the padlock", "The server's IP address"],
  "Is the passport genuine, not expired, and is it *yours*?",
  "`__X509_CHECK` gives 1 or a reason: 2 bad signature, 3 no trusted root, 4 dates, 5 wrong host, 7 the issuer is not a CA. The 113 roots are Mozilla's. Revocation isn't checked.",
  "CertificateVerify then proves that the server holds the matching private key.", R + "`__X509_CHECK (list n host hlen now -- result)`")
q("os", "What does an AEAD cipher like ChaCha20-Poly1305 give you?",
  "Secrecy and proof that nothing was changed", ["Secrecy only", "Smaller files", "A faster key exchange"],
  "A locked box with a seal: nobody can read it, and you can see if anyone tried.",
  "ChaCha20 encrypts and Poly1305 makes a 16-byte tag. If the tag is wrong, `__AEAD_OPEN` returns 0 and leaves the data encrypted.",
  "AES-128-GCM does the same job and is the second choice here.", R + "ChaCha20-Poly1305 AEAD; opening reports 0")
q("os", "Why were ChaCha20 and Poly1305 implemented first?",
  "They need only adds, XORs, shifts and multiplies", ["They are the oldest ciphers", "They use less memory than a page", "Browsers accept nothing else"],
  "They fit the tools in the toolbox.",
  "AES wants look-up tables and GCM a carryless multiply, and the 64 opcodes don't have that. AES-GCM came later, because servers such as NCBI's offer nothing else.",
  "Poly1305 uses five 26-bit limbs so that products fit in 64 bits.", R + "came first because they are only adds")
q("os", "Should you protect real secrets with CATG64's crypto?",
  "No: it's hobby crypto with no review and no side-channel hardening", ["Yes, it passes the test vectors", "Yes, TLS 1.3 is always safe", "Only on Sundays"],
  "Getting the right answer isn't the same as keeping the secret.",
  "Test vectors show that results are correct. Timing and cache behaviour can still leak keys, and nobody else has examined the code. The README says so plainly.",
  "It's there because building TLS from 64 codons is a good problem.", R + "**This is hobby cryptography.**")
q("os", "What are the browser's three steps from HTML to pixels?",
  "Tokenise, lay out, draw", ["Compile, link, run", "Fetch, zip, print", "Encrypt, sign, send"],
  "Read the words, decide where they go, then paint them.",
  "Tokenising builds a tree of nodes (`lib/dom.aa`), layout turns it into \"runs\" of styled text at positions, and drawing paints the runs in view with `lib/gfx.aa`.",
  "Scrolling only repeats the last step.", "lib/browse.aa|Then three steps:")
q("os", "Why does the desktop draw into a buffer before the screen?",
  "So you never see a half-drawn picture", ["To save memory", "The screen can't be written directly", "To take screenshots"],
  "The painter works behind a curtain and shows only the finished picture.",
  "Double buffering: everything is composed in memory (`__GFX_TARGET`) on a copy of the wallpaper, then copied in one go.",
  "Without it, moving a window would flicker.", "lib/gui.aa|The desktop is drawn into a buffer in memory")
q("os", "One pixel on the framebuffer is 0x00RRGGBB. What colour is 0x0000FF00?",
  "Green", ["Red", "Blue", "Yellow"],
  "Red, green and blue in that order; only the middle one is on.",
  "32 bits per pixel, the top byte unused. Being little-endian, the bytes in memory are blue, green, red, 0.",
  "`0x0000FF00` is 0 red, 255 green, 0 blue.", R + "pixels on the framebuffer, `0x00RRGGBB`")
q("os", "What does `--fresh` do with `vbox --disk apps.img`?",
  "Starts over from `apps.img` and drops what the OS saved", ["Updates the kernel only", "Cleans up the screen", "Makes a backup first and merges"],
  "A clean copy. What you wrote inside the VM is gone.",
  "Normally later runs keep using `apps.img.vdi`, with files you made with `edit` or `wget`. Use `pull` first to copy them to your computer.",
  "`python3 CATG64.py pull apps.img -o saved`", R + "**`--fresh` starts over**")
q("os", "What does setting `__IDLE` to 1 change?",
  "GETC sleeps with `hlt` while waiting for a key", ["The screen turns off", "Programs run slower", "The timer stops"],
  "Nap between knocks on the door, not stare at it.",
  "Only do it when a timer interrupt is running; otherwise nothing wakes the CPU. The kernel sets it right after switching on IRQ 0.",
  "That's why an idle VM hardly uses your PC's CPU.", K + "GETC may hlt")
q("os", "What is the *bundle* in the OS image?",
  "Programs built into the kernel image, such as paint and dnakit", ["A zip file on the disk", "The set of all libraries", "The boot sector"],
  "A packed lunch that travels with the kernel.",
  "`.builtin` adds a program. The image holds a \"CATG64BN\" header with names, offsets and sizes; the loader leaves the address at BUNDLE_PTR (0x508).",
  "`programs` lists them, and they work without any disk.", C + "def build_bundle(builtins)")
t("os", "How many bytes is one disk sector?", ["512"],
  "The standard box size.",
  "A CATG64FS cluster is 8 sectors, 4,096 bytes. ATAREAD takes a sector number (LBA) and a count.",
  "The boot sector is exactly one of these.", R + "read n 512-byte sectors")
t("os", "How many 4 KB clusters does a 10,000-byte file use?", ["3"],
  "Two are too few (8,192), so three.",
  "Round up: (10,000 + 4,095) / 4,096 = 3. The last one is partly empty, and the entry's size field says where the file ends.",
  "An empty file uses none: its first cluster is 0.", C + "FS_CLUSTER = 4096")
t("os", "Which shell command shows the BIOS's memory map?", ["mem"],
  "Three letters, short for memory.",
  "It prints the E820 table the boot code left at 0x600.",
  "`help` lists all the commands.", K + "BIOS (E820) memory map")

order("os", "Put the start of a disk program in order.",
  ["Find the file on the disk", "Load it at APP_BASE", "Publish the kernel's routine table", "Catch exceptions 0 to 31", "Make fresh stacks", "CTXSW into the program"],
  "Find it, seat it, hand it the phone list, set up the safety net, clear the desk, go.",
  "`__EXEC` finds and loads; `__APP_RUN` does the rest. When the program ends, another CTXSW comes back and everything is restored.",
  "lib/disk.aa|:__APP_RUN")
order("os", "Put the steps of fetching an https:// page in order.",
  ["DNS: name to address", "TCP connection", "TLS key exchange", "Check certificate and signature", "Send the HTTP request, encrypted", "Decrypt and read the answer"],
  "Find the house, knock, agree on a secret language, check the passport, ask, listen.",
  "`__NET_SEND` and `__NET_POLL` are the same for plain and encrypted connections, so `lib/http.aa` needs to know nothing about TLS.",
  "lib/tls.aa|on a connected TCP socket: the handshake")

explain("os", "Explain what an operating system kernel does, using CATG64 OS as the example.",
  ["Controls the hardware through drivers", "Runs programs and recovers when they crash", "Offers services (files, screen, network)", "Shares CPU and memory between programs"],
  "The kernel is the program that's always there. It drives the hardware: timer, keyboard, mouse, disk, network card, screen. It starts other programs, gives each a place in memory and its own stacks, and takes over again when one ends or crashes. It offers services, so a program calls PUTN without knowing about pixels or scan codes. With the desktop's tasks, it also shares the CPU and gives each program its own memory. CATG64 lacks one big thing that Linux has: protection, since everything runs in ring 0.",
  K + "What it does")
explain("os", "Explain what happens from pressing a key to the letter on screen.",
  ["The keyboard raises IRQ 1, vector 33", "The handler reads the scan code from port 0x60", "It goes through a buffer and is translated to a character", "GETC or the event loop returns it", "PUTC draws it"],
  "The keyboard controller raises IRQ 1. The PIC passes it on as vector 33, the CPU saves its state and the stub calls the kernel's handler. That reads the scan code (a key number, not a letter) from port 0x60, queues it and sends an EOI. The program, asleep in GETC, wakes up, takes the key from the queue and turns it into a character, taking Shift into account. READLINE stores it and calls PUTC, which draws the character's pixels from the font into the framebuffer.",
  "lib/std.aa|set-1 scancode -> ASCII, tracks shift")
explain("os", "Explain how a file system finds the bytes of `/games/snake`.",
  ["The superblock gives the root folder's cluster", "Search the folder's entries for `games`", "Follow to its cluster, search for `snake`", "Follow the chain in the FAT", "The size says where it ends"],
  "Sector 0, the superblock, says where the FAT and data start and that the root folder is cluster 2. Read that cluster: it's a list of 64-byte entries. Find the one called `games`; its first-cluster field says where that folder is. Read it and look for `snake`. That entry gives the file's first cluster and size. Load the cluster, look in the FAT for the next one, and go on until the FAT says 1, end of chain. The size tells how much of the last cluster counts.",
  C + "def lookup(self, path)")
explain("os", "Explain why HTTPS needs both key exchange and certificates.",
  ["Key exchange gives a shared secret nobody else can compute", "But it doesn't say who you are talking to", "The certificate ties the name to a key", "A signature proves possession of that key"],
  "Key exchange alone gives you a private line, but maybe to the wrong person: an attacker in the middle could make one secret with you and another with the server. A certificate says \"this public key belongs to example.com\", signed by an authority your system trusts. The server then signs the handshake with the matching private key. Both together mean a secret line *and* proof of who is at the other end.",
  "lib/tls.aa|must have the name we asked for")
