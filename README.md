# CATG64

**64 codons → 64 opcodes → real x86-64 machine code → boots in VirtualBox.**

## Start here

**In your browser, nothing to install:** open the
[playground](https://23x41.github.io/CATG64/) — write, run and step through
programs, and in its **Screen** tab give one a screen of its own. The same tab
will boot the whole OS and play **`world`**, the DNA role-playing game, out of
three genomes you pick: about four minutes to build the island and then a couple
of frames a second, because every pixel is drawn by the emulator in Python. It
is a curiosity; to really play, run it on a machine.

**On your own machine** you need Python 3 and VirtualBox. From the project's
folder:

```sh
python3 CATG64.py disk examples/apps/*.aa examples/apps/readme.txt examples/apps/games examples/apps/songs examples/orbit.aa -o apps.img
python3 CATG64.py build examples/kernel.aa -o os.img
python3 CATG64.py vbox os.img --disk apps.img --fresh
```

The first line makes a disk of programs, the second the OS, the third starts
them in a VM named "CATG64". Without VirtualBox, in the terminal:

```sh
python3 CATG64.py run examples/kernel.aa --timer 5000 --disk apps.img
```

At the `catg>` prompt, `help` lists the commands, `gui` opens the desktop, and

```
world human-beta-globin human-insulin cat-agouti
```

starts the game: the first genome is the creature you play, the second is the
island, the third its garden. WASD or the arrow keys walk, `Tab` opens your
pages, `F` fights what stands beside you, `Esc` leaves. The whole game is in
**[the game manual](MANUALS/world-game-manual.pdf)**; everything else in the
system is in **[the manual](https://23x41.github.io/CATG64/manual/)**.

**[Read the manual](https://23x41.github.io/CATG64/manual/)**: the language, all 64 opcodes with their x86-64 bytes, the machine, DNA, the playground and CATG64 OS, with screenshots and walkthroughs, also as [one PDF](https://23x41.github.io/CATG64/manual/CATG64-manual.pdf) (207 pages). Its source is in `manual/`; `python3 tools/mkmanual.py` builds the site and `python3 tools/mkpdf.py` rebuilds the PDF.

**All the manuals as PDFs are in [`MANUALS/`](MANUALS/)**: the main manual, the [coder's manual](MANUALS/CATG64-coders-manual.pdf) (86 pages), the [developer's manual](MANUALS/CATG64-Developers-Manual.pdf) (91 pages), and the three books below.

**[The compiler](MANUALS/CATG64-compiler.pdf)** (PDF, 114 pages): `CATG64.py` explained from zero, with every line of the compiler shown and explained: tokenizer, assembler, libraries, code generation, the bootable image and DNA. `python3 tools/mkcompilerbook.py` rebuilds it from `tools/compilerbook/`.

**[runtime.asm](MANUALS/CATG64-runtime-asm.pdf)** (PDF, 89 pages): the boot sector and 64-bit runtime, line by line. `python3 tools/mkruntimebook.py` rebuilds it from `tools/runtimebook/`.

**[world: the game of DNA](MANUALS/world-game-manual.pdf)** (PDF): the player's manual for `world` — how to start it, the keys, where every number on your creature comes from, how a fight goes, and what each thing in your bag is for. Its tables are built from the game's own source and its screens from the game running in the emulator. `python3 tools/mkgamebook.py` rebuilds it from `tools/gamebook/`.

**[CPU & System Opcodes](MANUALS/CATG64-system-opcodes.pdf)** (PDF, 121 pages): a book about the 14 opcodes that run the machine itself, START to CTXSW: interrupts, descriptor tables, control registers, MSRs, CPUID and context switching, each explained twice, technically and in plain words. It is written for anyone learning x86-64, and its examples were run on a real CPU. `python3 tools/mksystem.py` rebuilds it from `tools/sysbook/`.

CATG64 is the successor of HolyGATC/GATC64. The language keeps the same feel:
a stack machine with one-letter opcodes, `:LABELS`, `K` literals and `"strings"`.
Programs no longer run inside a Python VM. `CATG64.py` translates every opcode
into a fixed x86-64 instruction template and writes a bootable disk image. The
image has a boot sector, a switch from real mode straight into 64-bit long mode,
an IDT with interrupt stubs, and then your program. The 64 opcodes were
redesigned so an operating system can be written in them: byte/word/dword
memory access, port I/O, interrupts, control registers, MSRs, GDT/IDT/TSS
loading and context switching.

```
 hello.aa ──assemble──► items ──codegen──► x86-64 code ──► os.img ──► VirtualBox
              │                                ▲
              └──► genome (.fa) ───────────────┘   (ATG … codons … TAA)
```

## One gene, ten ways

This is the human insulin gene, 465 letters: `/dna/small/human-insulin.fa` on every disk. Ten things CATG64
makes of it, each with the command that does it (type `cd dna/small` first):

<table>
<tr>
<td width="50%" valign="top"><img src="images/tenways/program.webp" width="100%" alt="A program: human-insulin.fa">

**1. A program** · `human-insulin.fa`<br>
Every codon is an opcode, so the gene runs: 132 codons become 4,724 bytes of x86-64. What would harm the machine gets a safe stand-in.

</td>
<td width="50%" valign="top"><img src="images/tenways/molecule.webp" width="100%" alt="A molecule: strand human-insulin.fa">

**2. A molecule** · `strand human-insulin.fa`<br>
The double helix in the shape of real DNA, 10.5 pairs a turn.

</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="images/tenways/protein.webp" width="100%" alt="A protein: ribosome human-insulin.fa">

**3. A protein** · `ribosome human-insulin.fa`<br>
A ribosome reads the gene, and each amino acid adds a bead and a note.

</td>
<td width="50%" valign="top"><img src="images/tenways/fold.webp" width="100%" alt="A folded RNA: fold human-insulin.fa 60 200">

**4. A folded RNA** · `fold human-insulin.fa 60 200`<br>
200 letters of its RNA in the fold with the least energy, by Zuker's method.

</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="images/tenways/picture.webp" width="100%" alt="A picture: lens human-insulin.fa">

**5. A picture** · `lens human-insulin.fa`<br>
Stained glass: a pane for every codon, from the middle out, coloured by its amino acid's chemistry. Key 4.

</td>
<td width="50%" valign="top"><img src="images/tenways/song.webp" width="100%" alt="A song: dnasong human-insulin.fa">

**6. A song** · `dnasong human-insulin.fa`<br>
Every codon is a sound. **[Hear it](https://23x41.github.io/CATG64/insulin-song.mp3)**, recorded from the OS.

</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="images/tenways/poem.webp" width="100%" alt="A poem: oracle human-insulin.fa">

**7. A poem** · `oracle human-insulin.fa`<br>
The codons choose the words. A mutation changes a word, or everything after it.

</td>
<td width="50%" valign="top"><img src="images/tenways/plant.webp" width="100%" alt="A plant: garden human-insulin.fa">

**8. A plant** · `garden human-insulin.fa`<br>
Oily amino acids grow the stem, acids branch, bases put out leaves.

</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="images/tenways/animal.webp" width="100%" alt="An animal: creatures human-insulin.fa cat-agouti.fa">

**9. An animal** · `creatures human-insulin.fa cat-agouti.fa`<br>
Eleven stretches of the gene make eleven parts of the body. On the right is the cat's coat-colour gene, between them their child; `B` makes another.

</td>
<td width="50%" valign="top"><img src="images/tenways/track.webp" width="100%" alt="A game level: racer human-insulin.fa">

**10. A game level** · `racer human-insulin.fa`<br>
A race inside the helix: the strands are the road, stop codons the walls.

</td>
</tr>
</table>

1 to 4 follow real biology or real machine code; the rules of 5 to 10 are ours. Change one letter of the file and
see which of them notice. In the browser, without installing anything:
[the stained glass](https://23x41.github.io/CATG64/#ex=small/human-insulin&tab=art&art=glass),
[the plant](https://23x41.github.io/CATG64/#ex=small/human-insulin&tab=art&art=garden) and
[the animal](https://23x41.github.io/CATG64/#ex=small/human-insulin&tab=art&art=zoo&mate=small/cat-agouti).
`python3 tools/tenways.py` makes the pictures and the song again.

## What it can do

- **A compiler**: `CATG64.py`, one Python file, turns `.aa` source or DNA into x86-64 machine code and a bootable image.
- **An operating system**: a shell, a file system, a desktop with several windows, a text editor, its own assembler and a debugger.
- **A network stack**: e1000 driver, DHCP, DNS, TCP and TLS 1.3, with `wget` and `netkit`.
- **A web browser** with forms, pictures and JavaScript.
- **A hypervisor**: InvisOS, PwnSlopSy or CATG64 itself, each in a virtual PC, two at a time (AMD processors).
- **DNA**: every program can be written as a genome and run from it. 192 real genes are on every disk, with programs that read them.
- **A browser playground** with a debugger, biology tools and CRISPR design.
- **An Android app** to learn all of it.

Everything in the OS is CATG64 code, apart from the boot sector and runtime and the parts of JavaScript that are written in JavaScript.

**Contents:**
[One gene, ten ways](#one-gene-ten-ways) ·
[Quick start](#quick-start) ·
[Desktop](#the-desktop) ·
[Shell](#the-shell) ·
[Web browser](#the-web-browser) ·
[JavaScript](#javascript) ·
[Trainer app](#catg64-trainer-study-the-system-on-a-phone) ·
[Playground](#browser-playground) ·
[Commands](#commands) ·
[Opcodes](#the-64-opcodes) ·
[Machine](#machine-model) ·
[Virtual PCs](#virtual-pcs-amd-v) ·
[Genomes](#genome-format) ·
[Disk](#disk-and-programs) ·
[Programs in the OS](#making-and-running-programs-inside-the-os) ·
[Networking](#networking) ·
[Genes](#real-genes-from-ncbi-dna-on-every-disk) ·
[Testing](#testing) ·
[Limits](#limits)

## Quick start

The three commands are at the [top of this file](#start-here). `--fresh` starts
the VM with a new disk: leave it out later to keep the files you saved in the
OS. Without VirtualBox, `python3 CATG64.py run examples/kernel.aa --timer 5000
--disk apps.img` runs the same system in the terminal.

At the `catg>` prompt type `ls`, `cat readme.txt`, `hello a b c`, `primes 100`,
`calc 2+3*(10-4)`, `date`, `guess`, `orbit`, `fault`, and thirteen games
(`ls games`: `games/tictactoe`, `games/reversi`, `games/maze`, `games/mandel`,
`games/snake`, `games/nim`, `games/codon`, `games/protein`, `games/mutate`,
`games/hangman`, `games/bulls`, `games/dice`, `games/helix`), and `scores`, which
prints the best any of them has kept. See
[Disk and programs](#disk-and-programs).

**`games/helix`** is a first-person 3-D shooter inside an infected cell: textured
walls, doors, three kinds of virus, three levels, sound and music. W S or up/down
walk, A D step sideways, left/right turn, space shoots, E opens a door, M shows the
map, P pauses, Q quits. Collect A, C, G and T: they open the purple door to the
nucleus. It needs a graphics screen, so play it in VirtualBox. In a VM at
1920 × 1080 it draws 100 frames a second, as fast as the timer ticks.

`games/helix FILE` builds its three levels out of a gene, any gene:
`games/helix dna/small/human-insulin.fa`. The length sets the size, 3 × 3 rooms up to
500 bases and 7 × 7 from 20,000. The bases, read one by one as up, right, down and
left, dig the way through. G+C sets the look: membranes under 42 %, mitochondria under
56 %, else DNA. A stop codon in a passage's 24 bases hangs a door there, and codons
decide which viruses and supplies a room has. Level 2 is the other strand, level 3
starts in the middle. Every room can be reached, whatever the gene
(`examples/apps/games/genemap.inc`).

`games/helix easy`, `games/helix hard` (or 1, 2 and 3 on the title screen) say how hard it
is: the health and antibodies you begin with, how fast and how hard a virus is, how many
hits it takes, and what the whole game counts for &mdash; easy once, normal twice, hard four
times. **S** on the pause screen puts the game on the disk and stops; **R** on the title
screen takes it up again, at the start of the level it had reached. What you scored goes in
a table of the eight best, which the title screen and the screen you die on both show.

Every disk also has `/dna` (192 real genes) and `/examples` (one program per opcode).

## The desktop

**`gui`** opens the desktop: a DNA wallpaper (two double helices with colour-coded base pairs over a rain of A, T, G and C), a tile for every program,
folder, `.aa` source, DNA and text file in the current folder (and, at `/`, the six
programs built into the kernel, **edit**, the text editor, and the web browser), and a taskbar with a start menu, the running
program, the folder, the free disk space and a clock. One click opens a tile:
a folder becomes the current folder, anything else runs in a **window** over
the desktop. A right click (or Shift+Enter) asks for the program's arguments
first, so `calc 2+3*4` or `primes 500` work from the desktop. A text file opens
in the editor; `e` opens the selected text, `.aa` or DNA file in it, and the
**edit** tile asks which file to edit (a new name makes a new file). The window's
buttons maximize it or make it smaller again, and close it; closing a program
that is still running stops it. When the program ends its window stays, with
what it printed, until you close it (the × or Esc). Text programs print into
the window and graphics programs draw into it: while the console is in a
window, `GWIDTH`, `GHEIGHT`, the pixels and `GMOUSE` are the window's. The
keyboard works too: arrows and Enter, PgUp/PgDn for more pages, Backspace to
go up, Tab for the start menu (About, Shell, Reboot, Halt), Esc back to
`catg>`. It is `lib/gui.aa`; `lib/term.aa` keeps the console in the window's
rectangle (`__TERM_WINDOW`) and calls the desktop back whenever the program
waits for input, which is when the pointer moves, the clock ticks and the
buttons work. Drag a window by its title bar to move it.

**What is this?** Rest the pointer on a tile for half a second and a box says
what it is, with its kind and size. A DNA file shows its title line, an `.aa`
file the comment it begins with, a text file its first sentence. The programs
and folders that come with CATG64 have their words in a list at the end of
`lib/tips.aa`; put a line there for a program you add to the disk. For a
program of your own, keep its source beside it (`NAME.aa` next to `NAME`) and
the box shows the source's first comment. Moving off the tile, a key or a click
takes the box away.

**Several windows at once.** With 354 MB of RAM or more (the VM gets 4096 MB),
every program opens in a window of its own and runs in a **task** of its own
(`lib/task.aa`): its own 14 MB copy of the memory from 2 MB to 16 MB, so each
program still runs at `APP_BASE` and two copies of it don't collide. Open as
many as seven; when all seven are taken, the window furthest back whose
program has finished closes to make room. A click on a window brings it to the front, and the keys go to
the window in front while its program runs. A click on the desktop gives them
back to the desktop, so you can open another program while the first one
waits for a key. A window that another covers pauses its drawing until it is
uncovered. The tasks take turns: when one waits for input, and every 20
milliseconds while one prints or computes. The timer interrupt stops a program that only
computes, so an endless loop, also one in a web page's script, holds up nothing and its window
closes with its button. It does so only while the program is in its own code: the
kernel's routines keep their numbers in variables that all tasks share, so inside one of them, or in
a handler of the program's that the kernel called, it waits for a later tick. Every editor, and every window that
builds a program or writes DNA, has memory of its own for it besides those 14 MB: 18 MB for a text and 68 MB for the assembler,
taken when they are first needed and given back when the program in the window ends. So several files can be edited side by side
and programs built next to an open web page. There is one browser at a time (opening a second brings the first to the front), and
with less than about 500 MB of RAM also one editor and one DNA output. Pointing at a tile on the desktop gives the keys back to the
desktop, so `d`, `e` and Enter work on it even while a program waits. With less RAM the desktop runs
one program at a time, as before. Esc leaves the desktop once every window is
closed.

**How it looks** comes from the machine's settings (`/catg.cfg`, `lib/conf.aa`): one of four sets of colours (neon, lab, amber, ice),
the wallpaper (the two helices, a plain lab, or any DNA file read as the chaos game), the volume, whether the desktop makes its own
sounds, and a 12- or 24-hour clock with the hours from UTC. The `settings` program on the disk edits them, `lens` sets the wallpaper
to the gene it is showing with `W`, and the desktop reads the file again whenever a program has ended, so a change shows as soon as
the window is closed.

**Screensavers.** When nobody has touched the keyboard or the mouse for ten minutes the desktop gives its screen to `garden`,
`landscape` and `strand` in turn, three minutes each, every time with a DNA file picked by chance from `/dna/small` or `/dna/large`.
After fifteen minutes the screen goes black and the machine rests. Any key or the mouse brings the desktop back, and does nothing
else. `s` on the desktop starts it at once; `saver` and `wait` in `settings` choose one of them, a black screen or none, and the
minutes. They run in a task of their own (`lib/saver.aa`), so the windows stay as they are; programs that draw pixels wait meanwhile.
It needs the RAM for several windows (354 MB) and the disk's programs and `/dna`.

**Screenshots.** **F12** or **PrtSc** saves the screen as `/shots/shot-001.png` and up, anywhere: at the shell, on the desktop, in a
game, over a screensaver. The edge of the screen blinks when it is done. `shot` at the shell does the same (`lib/shot.aa`). `view`
shows the pictures, and `CATG64.py pull` copies them to your computer.

`tests/guitest.py` drives the desktop on the emulator with keys and the mouse,
`tests/multiwintest.py` several windows at once, `tests/memtest.py` that they stay out of each other's memory, and `tests/tasktest.py` the
tasks.

The screen is 1920 x 1080 (a 240 x 67 character console). `vbox` registers
that size with the VM's VESA BIOS; a VM or BIOS without it gets 1024 x 768.

## The shell

`help` lists the commands:

| | |
|---|---|
| **System** | `help` `shot` `clear` `echo TEXT` `uptime` `mem` `cpu` `regs` `tasks` `color N` `reboot` `halt` `crash` |
| **Genome** | `codon XYZ` `codons` |
| **Files** | `disk` `ls [FOLDER]` `cd [FOLDER]` `pwd` `cat NAME` `edit FILE` `sector N` |
| **Programs** | `gui` `programs` `NAME ARGS` (or `run NAME ARGS`) `X.aa ARGS` `X.fa` `asm X.aa [NAME]` `dna X.aa [Y.fa]` `debug NAME` `mon` |
| **Virtual PCs** | `vm` `vm start NAME` `vm show NAME` `vm stop NAME` `vm log` (see [Virtual PCs](#virtual-pcs-amd-v)) |
| **Network** | `net` `ping HOST [N]` `host NAME` `dig NAME [TYPE] [@SERVER]` `wget URL [FILE]` `browse URL\|FILE` `js [FILE]` `serve [PORT]` `duo [HOST] [PORT]` |

Six programs are built into the kernel (`programs` lists them). They were
converted from GATC and their source is in `gatc/`:

| program | |
|---|---|
| `shell` | SAK, a file shell |
| `dnakit` | DNA tools, such as the reverse complement |
| `life` | Conway's Game of Life |
| `paint` | a paint program for keyboard and mouse; pictures save as DNA |
| `hexeditor FILE` | a hex editor |
| `netkit` | 12 network tools |

## The web browser

`browse example.com` (or the browser's tile on the desktop) opens a page over
HTTP or HTTPS; `browse page.html` opens a file on the disk. The code is
`lib/browse.aa`, with the page tree in `lib/dom.aa`.

* **Pages**: headings, lists, preformatted text, links, bold and italic.
* **Style sheets** (`lib/css.aa`): `<style>`, linked sheets and `style=""`, with
  selectors, the cascade, `var()`, `calc()` and `@media`. Colours, backgrounds
  behind words, sizes (in whole multiples of the font), bold, underlining,
  alignment, `display: none` and `visibility` are drawn, and boxes
  (`lib/brbox.aa`): margins, padding, borders, backgrounds, widths, heights and
  centring, and tables: columns measured and lined up, `colspan` and `rowspan`,
  tables in tables. Menus, cards and columns made with flexbox, grid,
  inline-blocks and floats stand side by side as they should, grids with named
  areas too. `position: absolute` and `relative` put things over others, and
  `<details>` opens and closes with a click. Bars that stay put while the page
  scrolls (`position: fixed`) scroll with it. A page with no colours of its own keeps the browser's dark
  ones, and `c` turns a page's sheets off and on.
* **Address bar**: click it, or press `g`, `o` or Ctrl+L, then type an address.
* **Forms** (`lib/brform.aa`): text boxes, text areas, checkboxes, radio
  buttons, drop-down lists and buttons, sent with GET or POST.
* **Cookies** (`lib/cookie.aa`): a site that asks can remember a login or a
  basket. Each cookie goes back only to the site it came from, and pictures,
  sheets and scripts from other sites get none. Those with a date are kept in
  `/cookies.txt`; `about:cookies` in the address bar lists them all and can
  forget them.
* **Pictures** (`lib/img.aa`, `lib/brimg.aa`, `lib/brpic.aa`): PNG, JPEG
  (progressive too), WebP (`lib/webp.aa`; of one that moves, the first frame),
  GIFs that move, and SVG (`lib/svg.aa`), as files or written in the page.
  A `data:` address holds the picture itself. A box can have a background
  picture, placed, repeated and sized by its style sheet. They need 240 MB of
  RAM; with less, the page shows their alt text. SVG leaves out clipping,
  masks, filters, patterns and what moves.
* **JavaScript**: scripts run, can change the page, and get clicks, keys, form
  events and timers. See below.

| key | |
|---|---|
| arrows, PgUp PgDn Space, Home End, mouse wheel, scroll bar | scroll |
| Tab, Enter | next link or field, follow it |
| Backspace, `f` | back, forward again |
| `/` or Ctrl+F | find a word on the page: Enter or `n` the next place, `N` the one before, Esc ends |
| `b`, `B` | bookmark this page (or take it out), all the bookmarks; they are kept in `/bookmarks.txt` |
| `s`, `S` | save the focused link, or this page, on the disk (a click with the right button picks a link without opening it) |
| `u` | the page's source, and back |
| `r` | load the page again, asking the server about every picture, style sheet and script |
| `c` | the page's own style sheets, off or on |
| `q`, Esc | leave |

## JavaScript

`js FILE` runs a script and `js` alone opens a prompt (`.exit` leaves). The
same engine runs the scripts in web pages. It was written from scratch for
CATG64: a parser (`lib/jsparse.aa`), an evaluator that walks the tree, with a
garbage collector (`lib/js.aa`), and doubles in software (`lib/float.aa`),
because the machine has no floating-point opcodes.

* **Language**: closures, classes, destructuring, getters and setters,
  iterators, generators, `async`/`await`, labels, tagged templates, `Proxy`,
  exceptions and regular expressions.
* **Built in**: `Math`, `JSON`, `Date` (UTC), `Map`, `Set`, `Symbol`,
  `Promise`, `Reflect`, and the usual string and array methods.
* **Errors** say where: `(app.js:12:34)` is a file, a line and a column. A page
  hears of them through `window.onerror`, and `error.stack` has the place too.
* **In a page** (`lib/jsdom.aa`, `lib/jsweb.js`): the DOM, CSS selectors,
  events, timers, `fetch`, `XMLHttpRequest`, `localStorage`, `history`, `URL`.
* **jQuery** 3.7.1 runs as it is, and other libraries that ask what a value is
  or borrow an array's methods. With 224 MB of memory or more, functions can call
  each other 2000 deep, else 180.
* **Busy functions are compiled.** A function that is called a second time, or that
  has a loop, is turned into codon code (`lib/jsjit.aa`) with the same 64 templates
  the assembler in the OS uses, so it is DNA like any other program. Loops over whole
  numbers and arrays run 10 to 20 times faster, calls about 3 times. Functions that
  hold other functions, generators and `async` functions are still walked.
* **Modules**: `import` and `export` in `<script type="module">` and in
  `js NAME.mjs`, `import()`, `import.meta`, import maps, JSON modules, and
  `await` outside a function (`lib/jsmod.js`).
* **Missing**: many large sites need more than this engine has. On a machine
  with less than about a gigabyte of memory, `fetch` holds everything else up until its
  answer has arrived.

## CATG64 Trainer: study the system on a phone

An Android app for learning this project away from the computer. It teaches the
four things CATG64 is made of: the biology of codons, a stack language, x86-64
and how an OS works. It starts from the basics, so it also suits someone new to
the project.

<p>
<img src="trainer/screenshots/home.png" width="190" alt="Home screen">
<img src="trainer/screenshots/quiz.png" width="190" alt="A stack question with its explanation">
<img src="trainer/screenshots/codon.png" width="190" alt="The sickle-cell mutation in the codon lab">
<img src="trainer/screenshots/step.png" width="190" alt="Factorial running one opcode at a time">
</p>

**[Download CATG64-Trainer.apk](https://github.com/23x41/CATG64/releases/download/trainer-v1.0/CATG64-Trainer.apk)**
on the phone (Android 8.0 or newer) and open it. Android asks once to allow
installing apps from your browser; allow it and tap Install. The same file is in
the [`APK/`](APK) folder. The app works offline, with no account and no
permissions.

- **854 questions** in seven tracks: AA language, opcodes, compiler, assembly,
  system, OS and biology. Every one has an explanation; many show the stack step
  by step, an example, and the line in this repository it comes from.
- **Reviews**: what you miss comes back soon, what you know comes back after
  days, then weeks. Also exams, flashcards and a one-minute codon sprint.
- **Labs**: run `.aa` code one opcode at a time with both stacks in view, mutate
  a codon, read DNA in six frames, follow the boot in 17 steps, and read 22
  pieces of the real source with notes.
- **Look up**: the 64 opcodes, the amino acids, the 192 genes, macros and a
  glossary, with one search box.

**[The full guide](trainer/README.md)** has where to start, every feature, how to
back up your progress, the limits, and how to build the app or add questions.

## Browser playground

**Try it: https://23x41.github.io/CATG64/**

`playground/` runs the real `CATG64.py` compiler and emulator in a web page
(Python in the browser, through Pyodide). Write a program, run it, step
through it codon by codon with the data stack shown, read the x86-64 bytes of
every opcode, and see the program written as DNA. A 64-codon chart, laid out
like the genetic-code table, lights up with the codons your program uses.
Real DNA (the Ebola NP gene is one of the examples) runs in sandboxed gene mode.
Paste your own sequence: FASTA or GenBank straight from NCBI, bare letters with
line numbers, or RNA (ambiguous letters such as N are skipped).
With DNA in the editor, **safety off** runs every codon as its real opcode instead
(jumps, halts, port I/O): the emulator logs each crash and carries on with the
next codon, then lists what would have stopped a real machine.

**CRISPR** takes the genome the DNA tab writes and designs the molecules that
would put it into a plasmid: guide RNAs for SpCas9, SpCas9-NG, SaCas9 or Cas12a,
each scored against a stated checklist (not a trained predictor) with near-matches
weighted by distance from the PAM; the sgRNA itself, with the T7 template and
oligos to transcribe it; an HDR donor with homology arms and, where the repaired
DNA would still be a target, a PAM-blocking change; what a synthesis house would
say about the sequence; and which restriction enzymes open the target once without
cutting the insert. It ends with a round trip: splice the donor in, find the genome
in the result by its own length field, cut it back out and run it. A CATG64 genome
makes an awkward insert, and tracking down why turned into a compiler change. The
long poly-A runs were not literals: they were runs of zero bytes in data, nearly
all of them `.quad` holding a small number, where seven zero bytes of a 64-bit
little-endian value become twelve `AAA` codons in a row. `items_to_dna` now spells
those runs as `zero` items instead (`pack_items`, on by default, `--no-pack` to
turn it off), which is byte-for-byte the same machine code and drops `hello.aa`
from 9,255 to 8,418 bases, its longest run from 38 to 15, and its GC from 31.7%
to 34.9%. What is left genuinely cannot be recoded: `K`'s own codon is `AAA`, and
every genome opens with a six-codon length field whose top groups are zero, so
nine to sixteen A's start every genome ever compiled.
`playground/crispr.js`, `tests/crisprtest.js`, `tests/packtest.py`.

**Art** draws the DNA in the editor by the rules of the OS's `lens`, `garden` and
`creatures`: a fractal, a walk, a dot plot, stained glass, a garden of its five
longest genes, and an animal bred with another gene's. The page paints them itself
(2-D canvas and WebGL 2), so they need no Python, and `tests/arttest.py` holds them
to the models that test the OS's programs: the same gene is the same plant and the
same animal in both. A share link carries the mutations and the whole family:
[a garden](https://23x41.github.io/CATG64/#ex=small/human-beta-globin&tab=art&art=garden),
[a family](https://23x41.github.io/CATG64/#ex=small/human-beta-globin&tab=art&art=zoo&mate=small/cat-agouti&story=b1b).
`playground/art.js`, `tests/arttest.py`.

**Debug** runs a program that pauses: click a line number for a breakpoint
(or pause at a label, an opcode, a codon, a base of the DNA, a write to a
variable, a value that changes, every interrupt or every safety-off stop),
give it a condition such as `TOS == 0` or `[COUNT] > 5`, then Step, Step
over, Step out or Run to cursor (F11, F10, Shift+F11, Ctrl+F10; F5
continues). Watches show values at each pause, and the 2,000 steps before it
are kept, so Back shows how the program got there (`playground/debug.py`).
**Real x86** also runs the machine code on an x86-64 interpreter
(`playground/x86.js`) with every register. Debugging with it on pairs the
two machines: at every pause the x86 CPU catches up to the same opcode, then
F7 steps one instruction (Shift+F7 steps over a `call` or `int`), with the
disassembly, every register and flag, and x86 breakpoints on an address
(`isr_common`, `FACT+3`) or an instruction (`iretq`), conditions such as
`RAX == 5 && ZF` included.

```sh
python3 tools/mkplayground.py                          # builds playground/site/
cd playground/site && python3 -m http.server 8000      # open http://localhost:8000
```

The first visit downloads about 10 MB of Python; browsers cache it after
that. `.github/workflows/playground.yml` publishes the site with GitHub Pages
on every push to `main`.

## Commands

| command | what it does |
|---|---|
| `build SRC -o X.img` | bootable image (SRC = `.aa` source or a `.fa` genome) |
| `vbox X.img` | run the image in VirtualBox |
| `run SRC` | run in the built-in emulator (`--timer N` delivers IRQ0 every N steps, `--screen` dumps the VGA text screen, `--png X.png` gives it a framebuffer and saves the screen, `--wav X.wav` gives it a sound card and saves the sound, `--trace`, `--disk X.img` attaches an emulated ATA disk) |
| `disk FILES -o X.img` | hard-disk image with a CATG64FS file system (`/dna` and `/examples` are added; `--no-dna` and `--no-examples` leave them out): `.aa` files become programs, anything else is stored as a file (`--src` also stores each `.aa` source next to its program; `--disk-size N`, default 256, at most 4096 MB) |
| `pull X.img [PATHS] -o DIR` | copy files out of a disk (the VM's `X.img.vdi` when there is one) into a folder |
| `port X.aa … -o DIR` | convert GATC programs to CATG64 |
| `compile SRC -o X.fa` | write the program as a DNA genome (`--bin` = flat machine code, `--app` = as a disk program) |
| `disasm SRC` | listing: address, codon, opcode, operand (`--app` = as a disk program) |
| `translate X.fa` | read DNA codon by codon |
| `opcodes` | the opcode/codon table |
| `selftest` | check the opcode table, the genome round trip, and (with nasm) that every embedded machine-code blob matches its assembly source |

Any DNA that is not a CATG64 genome (a real FASTA file, for example) runs in
**gene mode**. Reading starts after the first ATG, each codon is an opcode, and
LIT/INT take the next codon as their value. Anything that could jump wild, hang
or touch hardware is replaced by a harmless equivalent with the same stack
effect, and memory accesses are folded into a 4 KB sandbox. Real FASTA runs
anyway, even on bare metal. `--gene` forces this mode.

### The VM

`vbox` creates a VM named `CATG64` the first time: type Other/Unknown (64-bit),
4096 MB of RAM (a VM made earlier with less is raised to it). A hard-disk image from `build` is converted to `os.img.vdi`
again on every run (so a rebuilt kernel is always picked up) and attached as
IDE primary master, and the VM boots from it; the `--disk` disk goes behind it
as primary slave. An image built with `--floppy` is attached as a floppy and
the VM boots from that, as before; `vbox` switches a VM either way. Every run also
gives it an Intel PRO/1000 MT network card (82540EM) on NAT, a PS/2 mouse and
32 MB of video memory, turns on its AC'97 sound card, and offers the kernel's `.video` size as a custom VESA mode. Later runs power it off if it's running, attach the new
image and start it again. Options: `--headless`, `--serial FILE` (COM1 output to
a file), `--name`, `--memory`, `--cpus` (4, or half of what your computer has if that is less), `--no-start`, `--no-sound`, `--no-net`, `--keep-net` (leave the network card as it is), `--disk X.img` (attach
a hard disk, see below), `--fresh` (rebuild that disk from `X.img`),
`--disk-size N` (grow that disk to N MB, keeping its files).

To set up a VM by hand: type **Other/Unknown (64-bit)**, convert the image with
`VBoxManage convertfromraw os.img os.vdi`, attach it to an IDE controller as
primary master and boot from hard disk (or, for a `--floppy` image: add a floppy
controller, attach the `.img` file and boot from floppy). A 32-bit VM type stops
at boot with "this CPU/VM has no 64-bit long mode".

## The 64 opcodes

Start codon **ATG = START** (a no-op). Stop codons: **TAA = HALT** (stop the machine),
**TAG = RET** (end a function), **TGA = WAIT** (`hlt`: sleep until an interrupt).

Stack notation is `( before -- after )`, with the top of the stack on the right.
Cells are 64-bit and true is 1. Branch and call targets come from the stack:
`LABEL J` means "push LABEL's address, then jump if zero".

| Codon | Sym | Name | x86 bytes | Stack effect |
|---|---|---|---|---|
| | | **Stack** | | |
| AAA | `K` | LIT | 17 | (-- n) — takes an immediate |
| AGT | `D` | DUP | 10 | (a -- a a) |
| CCA | `!` | DROP | 4 | (a --) |
| CTG | `Z` | SWAP | 14 | (a b -- b a) |
| CTC | `U` | OVER | 11 | (a b -- a b a) |
| CGA | `@` | ROT | 22 | (a b c -- b c a) |
| AGG | `'` | PICK | 11 | (n -- x)  0 PICK = DUP |
| GTA | `{` | TOR | 8 | (a --) (R: -- a) |
| GTG | `}` | RFROM | 8 | (-- a) (R: a --) |
| | | **Arithmetic** | | |
| AAG | `A` | ADD | 10 | (a b -- a+b) |
| TCT | `S` | SUB | 10 | (a b -- a-b) |
| ATA | `M` | MUL | 14 | (a b -- a*b) |
| AGC | `V` | DIV | 38 | (a b -- a/b) signed, b=0 -> 0 |
| CCT | `%` | MOD | 31 | (a b -- a%b) signed, b=0 -> 0 |
| TAT | `v` | UDIVMOD | 28 | (u1 u2 -- rem quot) unsigned |
| CCC | `~` | NEG | 3 | (a -- -a) |
| | | **Bits** | | |
| TGG | `P` | AND | 10 | (a b -- a&b) |
| TGC | `O` | OR | 10 | (a b -- a\|b) |
| CTA | `X` | XOR | 10 | (a b -- a^b) |
| GCT | `\` | INV | 3 | (a -- ~a) |
| CAT | `<` | SHL | 10 | (a n -- a<<n) |
| CAC | `>` | SHR | 10 | (a n -- a>>n) logical |
| ATC | `a` | SAR | 10 | (a n -- a>>n) arithmetic |
| | | **Compare (true = 1)** | | |
| AAC | `E` | EQ | 18 | (a b -- a==b) |
| TTC | `L` | LT | 18 | (a b -- a<b) signed |
| TTG | `G` | GT | 18 | (a b -- a>b) signed |
| ATT | `u` | ULT | 18 | (a b -- a<b) unsigned |
| AAT | `N` | NOT | 12 | (a -- a==0) |
| | | **Control** | | |
| TTA | `B` | JMP | 9 | (addr --) |
| TCA | `J` | JZ | 18 | (flag addr --) jump if flag==0 |
| CGC | `*` | JNZ | 18 | (flag addr --) jump if flag!=0 |
| TGT | `C` | CALL | 9 | (addr --) |
| TAG | `R` | RET | 1 | (--) stop codon |
| TAA | `H` | HALT | 4 | (--) stop codon: cli; hlt forever |
| | | **Memory** | | |
| TTT | `F` | FETCH | 9 | (addr -- q) 64-bit |
| CTT | `T` | STORE | 14 | (q addr --) 64-bit |
| GAT | `f` | FETCH8 | 9 | (addr -- b) |
| GAC | `t` | STORE8 | 13 | (b addr --) |
| GAA | `h` | FETCH16 | 9 | (addr -- w) |
| GAG | `j` | STORE16 | 14 | (w addr --) |
| GCC | `k` | FETCH32 | 8 | (addr -- d) |
| GCA | `l` | STORE32 | 13 | (d addr --) |
| GCG | `m` | MOVE | 48 | (src dst n --) memmove |
| GTT | `z` | FILL | 18 | (dst n byte --) |
| | | **Port I/O** | | |
| GGT | `i` | INB | 9 | (port -- b) |
| GGC | `o` | OUTB | 12 | (b port --) |
| GGA | `I` | INW | 10 | (port -- w) |
| GGG | `p` | OUTW | 13 | (w port --) |
| GTC | `y` | INL | 9 | (port -- d) |
| AGA | `Y` | OUTL | 12 | (d port --) |
| | | **CPU / system** | | |
| ATG | `_` | START | 1 | (--) start codon, no-op |
| TGA | `w` | WAIT | 1 | (--) stop codon: hlt until interrupt |
| ACT | `c` | CLI | 1 | (--) interrupts off |
| ACC | `e` | STI | 1 | (--) interrupts on |
| ACA | `n` | INT | 2 | (--) software interrupt n — takes an immediate |
| ACG | `d` | LIDT | 10 | (addr --) load IDTR from 10 bytes |
| CGG | `b` | LGDT | 10 | (addr --) load GDTR from 10 bytes |
| CGT | `r` | LTR | 10 | (selector --) load task register |
| CAA | `g` | GETREG | 118 | (sel -- val) CR0/2/3/4/8, 16 RSP, 17 DSP, 18 RFLAGS, 19 RDRAND |
| CAG | `s` | SETREG | 97 | (val sel --) |
| CCG | `q` | RDMSR | 15 | (msr -- q) |
| TCG | `W` | WRMSR | 20 | (q msr --) |
| TCC | `Q` | CPUID | 40 | (leaf sub -- eax ebx ecx edx) |
| TAC | `x` | CTXSW | 25 | (save load --) swap RSP/RBX contexts |

Each template obeys two rules that make it safe to interrupt at any
instruction: nothing is written below RBX before RBX moves down, and nothing is
read from a slot after RBX has moved past it. `DIV` and `MOD` never fault: they
give 0 for a zero divisor, and `MIN / -1` wraps. Division truncates toward
zero, and the remainder takes the sign of the dividend, as x86 `idiv` does.

### Syntax

```
# comment                     :LABEL            K 42      K LABEL     K 'A'   K -5   K 0xFF
"text"      print text (via std PUTS)            &"text"   push the address of a 0-terminated copy
NAME        a bare name pushes the label's address or the constant's value   (FOO C = call FOO)
.const NAME 123      .include "file.aa"      .macro NAME … .endm     (body on its own lines)
.byte 1 2 "abc"      .word  .dword  .quad 1 LABEL      .string "x" (0-terminated)    .ascii "x"
.zero N              .align N
```

Names are case-insensitive, but single characters are not: each of the 52
letters is its own opcode (`D` is DUP, `d` is LIDT), and 12 punctuation marks
are the rest, so all 64 opcodes have a symbol. Labels and constants need 2 or
more characters. A directive takes the rest of its line.
Predefined constants: `PROGRAM_BASE KERNEL_LIMIT BUNDLE_PTR IDT_BASE HANDLERS DSTACK_BASE DSTACK_TOP
RSTACK_BASE RSTACK_TOP FREE_MEM BOOT_DRIVE E820_COUNT E820_MAP VGA_TEXT COM1
API_TABLE APP_BASE APP_LIMIT APP_DSTACK_BASE APP_DSTACK_TOP APP_RSTACK_TOP
REG_CR0 REG_CR2 REG_CR3 REG_CR4 REG_CR8 REG_RSP REG_DSP REG_RFLAGS FRAME_RAX
FRAME_RBX … FRAME_VEC FRAME_ERR FRAME_RIP FRAME_CS FRAME_RFLAGS FRAME_RSP
FRAME_SS TRUE FALSE`.

### Macros and the standard library

The old GATC64 conveniences still work. They are now built from the 64 opcodes,
or they call `lib/std.aa`, which is linked in automatically when a program uses it:

| symbol / name | expands to |
|---|---|
| PUTC PUTN IN CR, `?` GETC | console (VGA screen + COM1, keyboard + COM1) |
| `+` INC, `-` DEC, `=` NE, `/` GE, `^` LE, `&` NIP, `` ` `` TUCK, `[` DDUP, `]` DDROP, `(` ZERO, `)` ONE | inline opcodes |
| `\|` MAX, `;` MIN, `.` ABS, `,` DEPTH, `$` RAND, SIGN | std library calls |
| QUIT | `DROP HALT` |
| UGT UGE ULE BOOL RDROP RFETCH NROLL UNDER TSWP PSTO MADD | inline opcodes |
| PUTS PUTU PUTHEX READLINE READNUM ATOI STREQ STRLEN CLS SETCOLOR POLLC SCAN | std library |
| SETVEC IRQON IRQOFF EOI PITHZ | interrupt helpers |
| DISKINIT ATAREAD ATAWRITE FSFIND FSLOAD FSSIZE EXEC, ARGV | disk driver, files, programs (`lib/disk.aa`) |
| EPOCH | seconds since 1970, from the CMOS clock plus the ticks since (`examples/apps/date.aa`) |
| EVENT COLS ROWS | one terminal event (keys the arrows and F1–F11 included, and the mouse; F12 takes a screenshot), and the size of the screen (`lib/term.aa`) |
| KEYDOWN | `( scancode -- flag )` is that key held down now? Scancode set 1, +0x80 for the keys sent with E0 (the arrows are 0xC8 0xCB 0xCD 0xD0); 0 asks whether the keyboard is this program's. Only the window in front sees keys, and keys from COM1 are never down, as a serial line has no releases (`lib/term.aa`, `games/helix`) |
| GWIDTH GHEIGHT GBEGIN GEND PSET PGET FILLRECT DRAWLINE BLIT GTEXT GTEXTS GTARGET GMOUSE | pixels on the framebuffer, `0x00RRGGBB`, clipped to the screen (`lib/gfx.aa`, `examples/apps/neon.aa`) |
| SOUND BEND TONE NOISE SNDPLAY SNDSTREAM SNDFEED SNDHEARD SNDVOL SNDOFF SNDLEFT SNDCARD | the sound card: eight voices at once (`lib/sound.aa`, [Sound](#sound)) |
| SONG SONGOFF SONGAT | a song in the background (`lib/music.aa`, [Sound](#sound)) |
| FSSAVE | `( path buffer bytes kind -- errno )` make a file, or replace what is in it; kind 0 is data, 1 a program, and errno 0 is done |
| BADGE BADGEDRAW JINGLE | `( path -- n )` `( n x y cell -- )` `( n -- ok )` a file's own icon and jingle (`lib/badge.aa`) |
| FSLIST | `( path buffer max -- n )` what is in a folder: n entries of 64 bytes each, the name first and the kind at byte 40 (1 a file, 2 a folder); -1 if there is no such folder |
| FSMKDIR FSDEL FSMOVE FSCOPY | `( path -- errno )` a new folder; `( path deep -- errno )` take away a file, an empty folder, or with deep = 1 a folder and all it holds; `( src dst -- errno )` a new name or another folder; `( src dst -- errno )` a file's bytes into a new file. 0 is done, else a Linux errno (`lib/fs.aa`, `examples/apps/files.aa`) |
| FSFREE FSTOTAL | `( -- bytes )` room left on the disk, and how big it is |
| WEBGET | `( url buffer max hook -- n )` a page or a file off the web, http or https, into memory: how many bytes came (`__HG_STATUS F` is the server's answer, 200 is good), -1 if nothing or not all of it came, -2 if Esc or Ctrl-C stopped it; `__WEB_WHY` is then a text that says why. Nothing is printed. `hook ( bytes -- )`, unless it is 0, is called every second (`lib/http.aa`, `examples/apps/ncbi.aa`) |
| RUNNEXT | `( name args -- )` when this program ends, run that one in its place, in the same window (`lib/disk.aa`) |
| RUNBACK | `( name args -- )` beside `RUNNEXT`: and when that one has ended, run this one. Text it left on the screen waits for a key first, unless a key ended it. With `RUNBACK`, `RUNNEXT` takes the name `edit` too: the editor |
| CORES | `( -- n )` how many processor cores can work, 1 to 8; the first call wakes them (`lib/smp.aa`, [More than one core](#more-than-one-core)) |
| ONCORES | `( routine parts bytes -- ok )` the routine `( part -- )` runs for every part from 0 to parts-1, on all cores, and then the program goes on |
| SHARED | `( -- address )` memory that all cores see, for the results |
| IMGINFO IMGDECODE IMGNEED | `( src n -- ok )` is it a PNG, GIF, JPEG, WebP or SVG, and how big (`__IMG_W F` `__IMG_H F` `__IMG_KIND F`); `( src n out max -- ok )` its pixels, 4 bytes each; `( -- bytes )` how big out must be (`lib/img.aa`) |

Files in `lib/` are linked in automatically when a program uses one of their
`__NAMES`, and only then.

`std.aa` keeps a VGA text console with scrolling, a hardware cursor and
colours, and mirrors everything to COM1 when a UART exists. Input reads the
PS/2 keyboard (scancode set 1, with shift; in the OS a USB one too, `lib/usb.aa`) and COM1. Setting `__KBHOOK` to the
address of a `( -- c | -1 )` routine replaces keyboard polling, as the kernel's
IRQ driver does. Setting `__IDLE` to 1 lets GETC `hlt` while waiting; only do
that when a timer interrupt is running.

## Machine model

| address | contents |
|---|---|
| `0x000500` | boot drive (byte), `0x504` E820 entry count, `0x508` `BUNDLE_PTR` (address of the built-in programs, 0 = none), `0x600` E820 map (24-byte entries) |
| `0x000C00` | `API_TABLE`: kernel routine addresses for disk programs |
| `0x001000` | page tables: identity map of the first 4 GB, 2 MB pages |
| `0x007C00` | boot sector, then the runtime at `0x7E00` |
| `0x0B8000` | VGA text screen |
| `0x100000` | IDT (256 gates) |
| `0x101000` | `HANDLERS`: 256 handler addresses, 0 = default |
| `0x110000`–`0x180000` | data stack (RBX), grows down from `DSTACK_TOP` |
| `0x180000`–`0x200000` | return stack (RSP), grows down from `RSTACK_TOP` |
| `0x200000`+ | `FREE_MEM`: yours (the kernel's `cat` borrows `0x200000`–`0x300000`) |
| `0x300000`–`0x380000` | data stack of a disk program |
| `0x380000`–`0x400000` | return stack of a disk program |
| `0x400000`–`0xE00000` | `APP_BASE`: a disk program and its data (up to `APP_LIMIT`) |
| `0x1000000`–`0x2000000` | `PROGRAM_BASE`: **your program** (code + data), then its built-in programs; together up to 16 MB (`KERNEL_LIMIT`) |
| `0x2000000`–`0x2900000` | the kernel's file system and network buffers (`lib/fs.aa`, `lib/net.aa`, …) |
| `0x2A70000`–`0x2C00000` | the browser's boxes and style sheets, and `0x17500000`–`0x18000000` with 384 MB or more (`lib/css.aa`) |
| `0x2C00000`–`0x3C80000` | the OS assembler's tables while it builds (`lib/asm.aa`) |
| `0x4000000`–`0x7000000` | JavaScript while a script runs (`lib/js.aa`, `lib/jsnet.aa`) |
| `0x7100000`–`0x7A00000` | the desktop's back buffer (`lib/gui.aa`) |
| `0x7A00000`–`0x7FDF000` | the web browser: page, links, history, forms |
| `0x8000000`–`0xE000000` | more room for JavaScript, with 224 MB of RAM or more |
| `0xE000000`+ | the browser's pictures, with 240 MB or more |
| `0x10000000`–`0x16200000` | the desktop's seven tasks, 14 MB each, with 354 MB or more (`lib/task.aa`) |
| `0x16400000`–`0x17500000` | the editor's text, cut lines and undo history, when there is room (`lib/edit.aa`) |
| `0x18000000`–`0x18200000` | the hypervisor's own tables (`lib/svm.aa`) |
| `0x18200000`+ | memory for virtual PCs, up to 4 GB (`lib/hvmem.aa`), 2 MB of it for each USB controller, and the windows' own editors and assemblers (`lib/task.aa`) |

The boot sector loads only the runtime. The runtime then reads your program
and the built-in programs into a 24 KB buffer in low memory, a piece at a
time, and copies each piece above 1 MB, so a program is no longer squeezed
into the ~600 KB below the VGA memory at `0xA0000`. `build` makes a hard-disk
image, padded to whole MB, so the limit is the 16 MB from `PROGRAM_BASE` to
`KERNEL_LIMIT` (it prints how much of that is used). With `--floppy` the disk
is the limit instead: program + built-in programs + 9 KB of boot code must fit
in 1,474,560 bytes. `build` says which limit was hit.

GDT selectors: `0x08` kernel code (64-bit), `0x10` kernel data, `0x18` user
data, `0x20` user code. The PICs are remapped to vectors 32–47 with every IRQ
masked, and interrupts start disabled. Your program is **called** by the
runtime. Returning from it, or `HALT`, stops the machine.

### Interrupts

Install a handler with `HANDLER VECTOR SETVEC` (this stores into `HANDLERS`).
Handlers are ordinary functions with the stack effect `( frame vector -- )`
that end with `R`. The stub saves every register in the frame and restores
them all afterwards, RBX included. This means a handler can:

* read the frame: `FRAME_ERR`, `FRAME_RIP`, … (for example, `D FRAME_RIP A F`)
* **edit** the frame: change `FRAME_RIP` to resume somewhere else (see the
  page-fault test in `tests/hwtest.aa`)
* switch tasks with `CTXSW`: the RET then returns into the *other* task's
  interrupt frame

IRQ *n* arrives on vector 32+*n* and its handler must send `K n EOI`. A vector
with no handler gets the default: exceptions print `CATG64 EXCEPTION vv ERR …
RIP … CR2 … DSP …` on the screen and COM1 and then halt; unhandled IRQs are
acknowledged and ignored. Don't use `INT n` on the vectors where the CPU pushes
an error code (8, 10–14, 17, 21, 29, 30).

### Tasks

`CTXSW ( save load -- )` stores RSP and RBX into the 16 bytes at `save` and
loads them from `load`. Always use it in a function whose next opcode is `R`:

```
:TO_TASK  CTX_K CTX_T CTXSW R
```

To create a task, point its context at a fresh return stack whose top cell
holds the entry address, plus a fresh data stack. The first switch "returns"
into the entry. A task first reached from inside an interrupt handler starts
with interrupts off, so its first opcode should be `STI`.
`examples/kernel.aa` (`tasks`) shows cooperative switching, and
`tests/hwtest.aa` shows preemptive switching from the timer interrupt. The
desktop runs its programs as tasks with their own memory (`lib/task.aa`).

## More than one core

The OS itself runs on one processor core. The others (up to seven) sleep until a program has them
do sums, with `lib/smp.aa`:

```
  WORK K 100 K 0 ONCORES !      # WORK for the parts 0 to 99, on every core there is
:WORK                           # (part --)
  D SUM C                       # ( part result )
  Z K 3 < SHARED A T R          # result to SHARED + 8 * part
```

A program keeps what it is doing in variables, so two cores can't work in the same memory. Each has its
own copy of the program, with everything in its variables, made when `ONCORES` begins (`bytes` of it
from `APP_BASE` on, 0 for all). What a part writes to a variable is lost at the end; results go to
`SHARED`, a place for each part: 6 MB, or 2 MB if there is one core. A part can call the program's own
routines, but none of the kernel's: no printing, no files, no `FILLRECT`. Whoever is done takes the next
part, so parts may differ in length. If a core crashes, `ONCORES` says 0 and the machine goes on.

With one core, in the emulator or without the memory (14 MB for each core and 26 MB for all), the same
program does one part after the other. `CORES` says how many work, and so does the shell's `cpu`.

`family` compares genes and builds its 100 test trees that way, and `g3d.inc` fills its picture with it
after `G3_CORES C`: `strand`, `garden`, `creatures`, `landscape`, `ribosome`, `fold` and `world` do. With
four cores, forty pictures of `garden` took 40 ticks instead of 237 in QEMU, and the picture is the
same to the last dot. Tested in QEMU and VirtualBox, not on a real PC.

## Sound

`lib/sound.aa` plays at 48 kHz, 16 bits, stereo, on an AC'97 sound card (Intel 82801AA and its near
relatives, which is what our VirtualBox machine has) or on Intel HD Audio (`lib/hda.aa`), which most
PCs made since about 2005 have. The HD Audio driver asks the sound chip how it is wired and switches
on every analog output with something at it: line out, loudspeakers, headphones. They all play at once,
plugging headphones in does not silence the loudspeakers, and there is no sound over HDMI. It is tested in
QEMU, not on a real PC: some laptops need switches of their own for their loudspeakers, which it does not know.
The kernel mixes up to eight voices in its timer interrupt, about 60 ms ahead
of the card, so a call starts a sound and comes straight back.

| word | stack | |
|---|---|---|
| `SOUND` | `( wave pitch volume ms -- voice \| -1 )` | wave: 0 square, 1 pulse, 2 triangle, 3 saw, 4 sine, 5 organ, 6 noise, 7 metal; +16 holds the level instead of fading. Pitch in hundredths of a hertz (44000 = A4), volume 0–255 |
| `BEND` | `( pitch voice -- )` | the voice slides to that pitch by its end |
| `TONE` `NOISE` | `( hz ms -- )` `( ms -- )` | the short way |
| `SNDPLAY` | `( addr n rate volume -- voice \| -1 )` | n signed 16-bit mono samples (at most 55296; they are copied) |
| `SNDSTREAM` | `( rate volume -- voice \| -1 )` | open a sound of any length; it begins after 0.1 s |
| `SNDFEED` | `( addr n voice -- taken \| -1 )` | more samples for it; it takes what fits (28672 wait at most), -1 when it has ended |
| `SNDHEARD` | `( addr n -- )` | the latest n samples (at most 4320) of everything that is playing |
| `SNDVOL` | `( 0..255 -- )` | everything louder or softer |
| `SNDOFF` `SNDLEFT` | `( -- )` `( -- n )` | stop this program's sounds; how many still play |
| `SNDCARD` | `( -- flag )` | is there a card? Without one the others do nothing |

A program's sounds stop when it ends, so wait for `SNDLEFT` to reach 0 first.
In the shell, `beep [HZ [MS]]` sounds a note. `tune` plays a minuet, and
**`dnasong FILE`** plays any file with a different sound for each of the 64
codons: the first base picks the instrument (T drums, C pulse, A organ, G
bass), the other two the note, ATG is a rising chime and the stop codons fall
away. A file that isn't DNA is turned into it first, two bits a base.

**Songs in the background** (`lib/music.aa`). A song is patterns of notes for up to
eight channels and 16 instruments. The timer interrupt starts its notes, so a
program can draw, compute or wait for a key meanwhile. The song and `SOUND` share
the eight voices.

| word | stack | |
|---|---|---|
| `SONG` | `( addr n flags -- ok )` | play the n bytes at addr (they are copied). Flags: 1 round and round, 2 go on after the program ends. 0: no card, or not a song |
| `SONGOFF` | `( -- )` | stop it |
| `SONGAT` | `( -- n )` | rows played so far, to draw in time with it; -1 when none plays |

`music NAME` plays `/songs/NAME.song` while you go on in the shell or on the desktop,
and `music off` stops it. Three come with it: `replication`, `drift` and
`transcription`. `tools/mksongs.py` writes them from lines of notes; the format is at
the top of `lib/music.aa`.

`vbox` gives the VM the card and plays through your computer's speakers
(`--no-sound`: no card). `run --wav out.wav --timer 500000` gives the emulator
one and writes what it played to a file.

## Virtual PCs (AMD-V)

CATG64 runs other operating systems, each in a PC of its own, two at a time.
They need no changes and don't notice. It has run **InvisOS** (to its graphical
login), **PwnSlopSy** from the PWNY project (to its shell), both of them at once,
and another **CATG64** with its desktop.

It needs an AMD processor, and has been tried only in QEMU on Linux with KVM, not
on a PC of its own. VirtualBox (7.2) can't run it: even with `--nested-hw-virt on` it
doesn't offer nested paging to its guests. The systems' disks go together on one disk,
packed by PWNY's `os/pack.py`: a name, the memory in MB, and its disk images.

```sh
python3 CATG64.py build examples/kernel.aa -o os.img
python3 path/to/PWNY/os/pack.py guests.img pwnslopsy:128=pwnslopsy.img invisos:128=boot.img,root.img
qemu-system-x86_64 -enable-kvm -cpu host -m 2G -serial stdio \
    -drive format=raw,file=os.img,index=0 -drive format=raw,file=guests.img,index=2
```

`-drive format=raw,file=apps.img,index=1` adds a disk of programs. A guest writes
to the copy in `guests.img`, never to the images it was made from.

| in the shell | |
|---|---|
| `vm` | the virtual PCs, what they are doing, and how much memory is free |
| `vm start NAME` | switch one on |
| `vm show NAME` | give it the screen, the keyboard and the mouse |
| `vm stop NAME` | switch it off; its memory is free again |
| `vm log` | every port, special register and BIOS call goes to the serial line (again: off) |

**Alt+F2** and **Alt+F3** switch to the two guests and **Alt+F1** back, from the
desktop too. On the serial line, Ctrl+] is Alt+F1. What a guest prints on its own
serial port comes out of the real one as `[name] text`.

Guests get turns of 4 ms whenever the kernel waits for a key, and while the
desktop is open. A disk program that computes holds them up, as it does the
desktop's other windows. While a guest has the screen, the kernel and its windows
wait, and the other guest goes on. A guest that never rests can't take the
processor, and one that reaches for memory outside its own is ended; `vm` says why.

**Network.** Each guest has an Intel 82540EM card of its own, which shares the real one:
it has its own hardware address, and gets its own IP address by DHCP. Guests reach the
network and each other. Commands in the shell such as `ping` hold the guests up while they
wait, so the shell can't ping a guest. The card's registers are memory that is looked at
whenever the guest stops, so it works for drivers that poll the card, as InvisOS's and
CATG64's do; it never interrupts.

What the virtual hardware does is written down in PWNY's `docs/hypervisor.md`,
which every host follows. Here it is all in `.aa`:

| file | |
|---|---|
| `lib/svm.asm`, `lib/svm.aa` | the AMD-V instructions, and the processor of a virtual PC |
| `lib/hvmem.aa` | memory for guests |
| `lib/hvpc.aa` | its interrupt controllers, timer, keyboard, mouse, serial port, clock and IDE disks |
| `lib/hvscreen.aa` | its graphics card, and text drawn with the console's font |
| `lib/hvnet.aa` | its network card, and who gets which frame |
| `lib/hvbios.aa` | its BIOS |
| `lib/hv.aa` | what stops a guest, turns, Alt+F1 to F3, and the `vm` command |

There is no opcode for VMRUN, and all 64 codons are taken, so `lib/svm.asm` has it
and its relatives as a few small routines. nasm makes `lib/svm.bin` of it,
`.incbin` brings that in, and they are called like any other routine. After a
change to it: `nasm -f bin lib/svm.asm -o lib/svm.bin`, then `python3 tests/hvtest.py`.

## Genome format

`compile` writes the program as DNA where **every opcode is its own codon**,
so a genome reads as the program it is (`translate`):

```
ATG  + 6 codons: body length  + body codons + TAA
op               → its codon; LIT/INT follow with a varint
varint           → 5 bits per codon, low bits first, 0x20 = more follows
immediate        → zigzag(value)<<1, or (target item<<1)|1 for a label (relocatable)
ATG + varint k   → 0 START, 1 data (length + 3 bytes per 4 codons), 2 zero-fill, 3 align, 4 address
```

An image built from a genome is byte-identical to one built from the source.

## Disk and programs

`lib/disk.aa` is a polled ATA (IDE) PIO driver, LBA28, written in CATG64. It
needs no BIOS and no IRQ: it switches the drive's interrupt off and waits on
the status register, with timeouts. `__DISK_INIT` probes all four legacy
positions (primary/secondary channel, master/slave) with IDENTIFY. If no disk
has a file system, it uses the first disk it found, so raw sector access still
works.

| routine | stack | |
|---|---|---|
| `DISKINIT` | `( -- ok )` | probe; happens by itself on first use |
| `ATAREAD` | `( lba n buf -- ok )` | read n 512-byte sectors |
| `ATAWRITE` | `( lba n buf -- ok )` | write n sectors, then flush the drive cache |
| `FSFIND` | `( name -- entry \| 0 )` | look a file up in the directory |
| `FSLOAD` | `( entry buf -- ok )` | read a file (whole sectors, so up to 511 bytes past its end) |
| `FSSIZE` | `( entry -- bytes \| -1 )` | a file's size, before you load it; -1 for a folder |
| `EXEC` | `( name -- status )` | load a program and run it: 0 ok, -1 no file, -2 not a program, -3 disk error, -4 too big, -5 crashed |

**CATG64FS** (version 2), made by `CATG64.py disk`: sector 0 holds the
superblock (`"CATG64FS"`, version, sizes, root folder), then a FAT with one
32-bit entry per 4 KB cluster, then the clusters. Folders are chains of
64-byte entries (name of up to 39 characters, type file / folder / symlink,
program flag, mode, first cluster, size, time); `lib/fs.aa` has the details.

**Disk size.** `disk` makes a **256 MB** disk unless `--disk-size N` says
otherwise; the most is **4096 MB**, because the kernel keeps the whole FAT in
4 MB of memory. The image is written as a sparse file and the VM's `.vdi`
grows as it fills, so a big, mostly empty disk takes only the room its files
use. To give a VM's disk more room later, keep its files and add
`--disk-size N` to `vbox`:

```
python3 CATG64.py vbox os.img --disk apps.img --disk-size 1024
```

That copies every file, folder and link onto a new 1024 MB disk, checks the
copy, and keeps the old disk as `apps.img.vdi.bak`. Disks only grow;
`--fresh --disk-size N` starts over from `apps.img` at that size.

**Disk programs** are ordinary `.aa` files. `disk` builds them in program mode:

* they're linked at `APP_BASE` (`0x400000`) and can be up to about 12 MB
* they don't carry their own copy of the library. Each kernel routine they use
  (`PUTS`, `GETC`, `"text"`, `DEPTH`, `SETVEC`, `ATAREAD`, …) is called through
  the table the kernel writes at `API_TABLE` (`K API_TABLE+8i F C`; the order
  is `API_NAMES` in `CATG64.py`, append-only). So keyboard input, the screen
  and the cursor are shared with the kernel.
* `ARGV` is the rest of the command line (`primes 100` gives `"100"`)
* `R` at the top level, `H`, or running off the end returns to the shell

`EXEC` starts the program on its own data and return stacks with `CTXSW`. While
it runs, exceptions 0–31 end the program instead of the machine. The kernel
reports `program stopped by exception 14 at … address …`, with the vector, RIP
and CR2 in `__APP_VEC`, `__APP_RIP` and `__APP_CR2`. Afterwards the kernel
puts back its interrupt handlers, the PIC masks, `__KBHOOK`, `__IDLE`, the text
colour and the interrupt flag, and the shell reprograms the timer.
A program that wrecks its own data stack pointer (RBX) or writes over kernel
memory can still take the machine down, because everything runs in ring 0.

In the shell: `disk` (drive, model, size, files), `ls`, `cat NAME`,
`sector N` (hex dump), `run NAME ARGS`, or just `NAME ARGS`.

`vbox --disk apps.img` converts the raw image to `apps.img.vdi` the first time
and attaches it as IDE primary master.

* **Later runs keep using that `.vdi`.** Whatever the OS saved on it (files
  written with `edit`, downloads from `wget`) is still there after a restart.
* **`--fresh` starts over** from the current `apps.img`. It drops what the OS
  saved. If `apps.img` is newer than the VM's disk, `vbox` says so and keeps
  the disk.
* **`pull` copies files back to your computer**:
  `python3 CATG64.py pull apps.img -o saved` (or `pull apps.img notes.txt work`
  for some paths). It reads the VM's `apps.img.vdi` directly, so VirtualBox
  isn't needed for it, but shut the VM down first so its writes are on the
  disk. What every disk comes with in `/dna` and `/examples` is left out
  unless you changed or added a file. `pull` also reads raw images.

A `.vdi`, `.vmdk` or `.vhd` given to `--disk` is attached as it is. `run --disk` (a raw image or a `.vdi`) gives
the emulator the same disk. Writes there stay in memory and the image file is
not changed.

### What is on every disk

Every disk also has `/examples`: the coder's manual's 64 opcode examples,
one `.aa` file per opcode (`01-lit.aa` to `64-ctxsw.aa`, each starting with
a comment on what the opcode does; `examples/README.txt` lists them). They
come from `tools/coders_ops.py` through `tools/mkopexamples.py`, which
writes `examples/opcodes/`; `--no-examples` leaves them off a disk.

Every disk also has 192 real genes in `/dna`, and three programs read them:

```
catg> gc dna/small/human-beta-globin.fa          # length, A C G T, GC content
catg> orf dna/small/human-beta-globin.fa         # open reading frames, longest first
    #  strand  frame     start       end      aa
    1       +      3        51       494     147
    2       -     -3       401         3     133  no stop: runs off the end
catg> translate dna/small/human-beta-globin.fa 3 # ...HNCVH*QPQTDTMVHLTPEEKSAVTALWGKVNV...
```

`orf FILE [MIN [SHOW]]` lists ORFs of at least MIN amino acids (50), the
longest SHOW of them (20; 0 lists all). `translate FILE [FRAME]` reads frame
1, 2 or 3, or -1, -2, -3 on the other strand. `codonuse FILE [N]` counts the 64
codons of the longest gene, or of the Nth longest. `kmers FILE [K [SHOW]]` lists
the most common runs of K bases (3, up to 8), and how many times as often each
comes as chance would give. Their numbers are the same as the playground's
Biology tab (`tests/biokittest.py` checks them against `playground/bio.js`, and
`kmers` against Python).

`strand FILE [BASE]` draws the file as the molecule it is: the double helix in
3-D, with the proportions of real B-DNA, A, C, G and T each in its colour, and
the hydrogen bonds as dots (two for A-T, three for G-C). Up and down go along
it, left and right turn it, + and - zoom, space stops it, Q quits.

`lens FILE [FILE2]` shows the same DNA in four ways, full screen; the number keys
switch, `+` and `-` change K in 1 and 3, Q quits:

1. **fractal**, the chaos game: start in the middle and go half of the way to the
   corner of each base in turn. Every run of K bases has a place of its own, bright
   when it is common
2. **walk**: A is a step up, C down, G right, T left, from red to violet
3. **dot plot**: one file across, the other down (or the same one twice). A dot is a
   run of K bases that both have, blue the same way round, pink on the other strand
4. **stained glass**: the longest gene from the middle out, a pane for each codon in
   the colour of its amino acid's chemistry

The first three are methods of real sequence analysis; the fourth is only for the eye.
Try `lens dna/large/human-mitochondrion.fa dna/large/mouse-mitochondrion.fa` and press 3.

`garden FILE` grows a plant from each of the file's five longest genes. The codons
are read one after the other: oily amino acids make the stem longer, acid ones begin
a branch, basic ones are leaves, G is a flower, and the stop is the big flower at the
top. M changes one base at random, D deletes one, U undoes it, and the plant grows
again from there. A change that keeps the amino acid only alters a shade, a new
stop cuts the plant short, and a deleted base makes the rest another plant. The
drawing rules are invented; the genes, the code and what mutations do to them are real.

`creatures FILE FILE2` makes an animal of the longest gene of each file, and breeds
them. The gene is cut into eleven regions, and each makes one part: eyes, horns, head,
neck, body, girth, legs, back, tail, skin and gait. What counts is how much oily, acid,
basic, polar and other amino acids the region has, against an average protein. B breeds
a child, which has each region whole from one parent or the other and one new mutation;
1 or 2 puts it in a parent's place, S saves it as `creature1.fa`, which can be opened
again, and M and U mutate and undo. A change that keeps the kind of amino acid does
nothing, and after a new stop the rest of the animal is missing. The body plan is
invented; the genes, crossing over and what mutations do to a protein are real.

`landscape FILE` makes an island of a genome and flies you over it, for example
`landscape dna/large/ebola-virus.fa`. The sequence is folded into a square by a Hilbert
curve, so near bases stay near. GC content is the height. Every stop codon is a spring:
its water runs downhill to the sea, and where enough of it comes together there is a
river. Genes are fields with a city in the middle, a house for an amino acid, and the
rest is forest. The autopilot follows the genome from the first base to the last; the
arrow keys take over, G goes to the next gene, N makes it night. The island is
invented; the GC content, stop codons and open reading frames it shows are real.

`ribosome FILE` translates a gene in front of you. The mRNA slides through a ribosome that
is cut open; for every codon a tRNA comes whose three letters pair with it, the chain goes
over to the new amino acid, and everything moves on. Each amino acid is one bead and one
note: its kind picks the colour and the instrument, its size how low the note is. At a stop
codon a release factor comes and the halves fall apart. + and - change the speed, left and
right the gene. The steps and the sequence are real; the notes are invented, and the chain
is drawn as one long helix, not folded as it would be.

`fold FILE [BASE [HOW MANY]]` folds up to 400 bases as RNA: it finds the pairs that give
the least free energy (Zuker's method, with Turner's measured energies) and draws the
helices and loops in 3-D. M changes a base and folds it again. Try
`fold dna/small/viroid-pstvd.fa`: the whole genome of this potato disease is one long rod.
Key 2 is a puzzle with the file's longest gene: fold a piece of its protein on a grid, with a
point for every two oily amino acids that touch; C lets the computer try. Some finer energy
rules are left out, so real RNA may fold differently, and the grid is Dill's simple model of a protein.

`family` draws a family tree of the 23 animals in `/dna/large` from their mitochondria, nine of
them extinct. It finds the genes they share, lays them on each other, counts what differs
(Kimura's distance) and joins the nearest (neighbour joining); a hundred more trees show which
branches are sure. 1 is the tree, 2 the same one round, 3 a table of how much each two share; up and
down choose an animal, R makes it the outsider. `family FOLDER WORD,WORD...` takes other files:
`family /dna/large dengue,zika,west-nile,yellow,japanese` is a tree of viruses. A tree
from one short piece of DNA is a good guess and not the truth: this one puts the birds beside the fish.

`secret FILE` hides a message in a gene. Most amino acids have several codons, so which one is
used can carry a bit or two, and the protein stays exactly the same. Type, and see the codons
change; as every codon is an opcode here, the program that the gene runs as changes too. Enter saves it as
a new `.fa` file, and `secret` on that file reads the message. Without the picture:
`secret dna/small/human-insulin.fa love.fa meet me`. It is hidden, not encrypted: anyone
with `secret` can read it.

`vault FILE` keeps any file as DNA, the way a real DNA archive does. The file is cut into
strands of 100 bytes — 2 for the strand's number, 78 of the file, 20 of Reed and Solomon's
parity — which are scrambled to balance GC, then written four bases to the byte. Each strand
mends up to 10 wrong bytes of its own, and one strand that is past mending, or missing
altogether, is worked out from a spare strand that is the XOR of all the others. Damage it on
purpose with D, B and K, press S to scrub, and watch the file come back. `vault FILE OUT.fa`
and `vault OUT.fa FILE` do it without the picture.

`gel FILE` cuts DNA with restriction enzymes and runs the pieces on an agarose gel: a ladder,
the DNA uncut, EcoRI, BamHI, and both. Short pieces run faster, long ones hold more dye and glow
brighter. The arrows choose a band and show where in the DNA it is from, S cuts it out and saves
it as a file, + and - change the agarose, and C joins the ends into a ring first. On
`dna/large/phage-lambda.fa` the bands are the ones every catalogue prints: 21226, 7421, 5804,
5643, 4878 and 3530 for EcoRI.

`badge FILE` shows a file's own icon and plays its own three-second jingle; `badge FOLDER` shows
all the files in it. Both are worked out from the file's size and first 64 KB (`lib/badge.aa`), so
another letter there gives another icon and another tune, and the same file looks and sounds the
same on every machine. The desktop shows the icons on its tiles, and `j` plays the jingle of the
chosen file. A program of your own can use `BADGE`, `BADGEDRAW` and `JINGLE`.

With a sound card the desktop has sounds of its own (a window opens, closes, a program crashes) and
a volume in the taskbar for everything that plays: click or draw along the bar, click the loudspeaker
to be silent, or use `+`, `-` and `m`.

`oracle FILE` reads a poem out of a gene, and `oracle FILE story` a story. A grammar offers the
choices and the codons make them, one each, so the same gene always tells the same text and a
mutation tells another. A word has the colour of the kind of amino acid that chose it. The
grammar is at the end of `oracle.aa`, in plain text, for your own words.

`tracker [FILE]` is a music editor: up to 64 patterns of 64 rows and eight channels, 16 instruments,
and an order to play them in, with the keyboard as a piano or with the mouse. The song plays in the
background while you edit. It is saved as DNA: ATG, 61 sense codons used as digits, TAA. So a
song is one long gene, which `ribosome` can translate and which runs as a program by its name.
`tracker songs/drift.song` opens a song that comes with the disk, and `music mysong.fa` plays one.
The DNA part is `song.inc`, for programs of your own.

`dnasong` also takes a style (`classic`, `ambient`, `chiptune`, `drums`) and a scale (`minor`, `major`,
`blues`, `dorian`, `whole`): `dnasong FILE ambient major`. With two files it plays a duet of their longest
genes: `dnasong dna/small/human-insulin.fa dna/small/mouse-insulin-2.fa`. Where they agree there is one note;
where they differ you hear both, with a clang, and see them in yellow (the same amino acid) or red
(another one); it slides over bases that only one of them has.

`piano [FILE]` makes the keyboard a piano: `Z S X D C …` is one octave, `Q 2 W 3 E …` the next, and the
mouse plays too. Enter records from the first note on, space plays the tune, and Enter while it plays
records over it. Ctrl+S saves it as DNA, like `tracker`, which can edit it.

`wav FILE.wav` plays a sound file of any length (8, 16, 24 or 32 bits, up to 96000 Hz, mono or stereo
mixed to one channel) with pause, seek and volume, and shows it as bars and a scope; `wav songs/bells.wav` is one
to try. `scope` shows the same pictures of whatever is playing: a song from `music`, or a program in
another window. For your own programs: `SNDSTREAM ( rate volume -- voice )` opens a sound of any length,
`SNDFEED ( addr n voice -- taken | -1 )` gives it more samples, `SNDHEARD ( addr n -- )` is the latest that all programs
play, `FSREAD ( id pos buf n -- count )` reads a part of a file, and `vis.inc` draws the pictures.

`phage` is a 3-D space shooter in a drop of water, and you are a bacteriophage. Land on a green bacterium,
slowly, and space injects your genome; then get away, for nine seconds later the cell bursts, and its 100 to 200
new phages infect the green cells nearby. Purple cells have CRISPR and cut your DNA. White antibodies come after you:
shoot them. Arrows turn, W is faster, S brakes and backs off, P pauses, Q quits. All green cells of the drop have to
go; there are three drops, and `phage 2` starts in the second.

`racer FILE` is a race through a double helix built from a real sequence. You are inside it, and its two strands wind round
you as roads, a coloured tile for each base with its partner's tile across. On a strand you gain speed. A stop codon
is a wall on one strand, so change to the other; ATG is light and throws you forward; behind you the helicase unzips the
DNA. The music is the sequence too, a note for every pair you pass. Left and right steer, P pauses, Q quits.

`battle` is a fight between genes. Choose one from `/dna/small` (or `battle FOLDER`); it meets six others, each stronger.
Every number comes from the real protein: glycine, alanine and serine are armour, so spider silk is hard to
hurt; cysteine is a sting, so the cone snail's venom poisons; charged amino acids are power. There are four types, and a
fourth move for what a gene is known for: silk ties up, luciferase blinds, antifreeze freezes. Keys 1 to 4, or the mouse.

`crispr` is a CRISPR surgeon. Four jobs on real genes: mend the sickle-cell letter in haemoglobin, knock out lacZ,
turn APOE4 into APOE3, and disable a hepatitis B gene. Move along the gene with the arrows or from PAM to PAM with
`n` and `p` (Cas9 cuts only beside an NGG or a CCN), take the 20 bases under the cursor as the guide with space, and
the program counts everywhere else that guide would cut too. `c` cuts, three bases from the PAM; then the cell mends
it, either by joining the ends and losing 1 to 3 bases (NHEJ, which shifts the frame and kills the gene) or from the
donor DNA (HDR, which only reaches 12 bases). The protein is translated again and the job is judged.

`codonfall` drops bases into a well, one at a time, and three in a line make a codon &mdash; which is an opcode of this machine. The 29 stack
opcodes really run, on a little stack drawn beside the well; `LIT` takes its number from the bases waiting at the top, as a gene keeps it too.
The 32 that jump, call, touch memory or drive the CPU cannot run in a game, so those three bases harden into grey scar that never clears. The
three stop codons &mdash; TAA, TAG and TGA, which here are HALT, RET and WAIT &mdash; empty the whole row or column, scar and all, which is the
only way to clear it. `codonfall FILE` takes the bases from a real gene in its own order, so a file always plays the same game; with no file they
are dice. Left and right move, down drops a row, space drops it at once, P pauses, Q quits.

`scores` prints the best scores every game keeps, and `scores clear NAME` empties one table.
A table is a text file of its own on the disk &mdash; `/helix.hi`, `/codonfall.hi`,
`/arcade-wall.hi` and its two fellows &mdash; one line to a score: the number, then whatever
the game wanted to say beside it ("hard, level 3", "level 7, 21 codons"). Any line that
begins with a number is read back, so a table written by hand in the editor is taken as it is
meant, and a game written tomorrow needs nothing changed in `scores`: `scores mygame`. It is
all `examples/apps/hiscore.inc`, 300 lines shared by the games, which also keeps the one game
a program may put by (`/NAME.sav`) &mdash; the bytes are the game's own business.

`arcade` is three small games on one sprite library (`spr.inc`), and all three are made out of the gene you give it.
**1 wall** is a wall of sixty bases with a paddle and a ball: every brick broken is a base read, and the ball comes back
faster at each level. **2 rocks** are plasmid rings that drift, wrap round the field and break in two when they are shot,
down to the smallest, which is worth the most. **3 climb** builds platforms out of the gene, a tile for each base in its own colour and a gap wherever a T
comes: climb to the top row, take the bases lying on the way and keep away from the enzymes that patrol them. In all
three, three bases read make a codon, and its amino acid is shown while you play &mdash; the gene is being translated as
the game goes on. The library underneath is small on purpose: a field measured in field pixels that is stretched to any
screen, sprites as bytes with a palette, boxes, lines, a quarter turn of a sine and one box-against-box test.

`tank` is an evolution tank. A thousand cells of soup hold up to 48 creatures, and a creature is nothing but a genome: a row of
codons, every one of them an opcode of this machine. Each has an instruction pointer, a stack, eight registers and a ration of
energy, and six of its codons run every tick &mdash; in an interpreter of its own (`soup.inc`), because a genome loose in memory
must never reach the kernel. The 34 codons that are only arithmetic, stack and jumps run as they do anywhere; the rest mean what
the tank makes of them: `INB` senses, `FILL` asks for a child's cells, `MOVE` copies one codon into it, `HALT` divides. The
ancestor is forty codons written by hand: it asks how long it is, takes a child that size, copies itself into it one codon at a
time, and divides. Energy comes in by the length of the genome, so a genome under four codons starves, and when the soup is full
the oldest creature is reaped for its cells. One copy in 64 comes out as any of the 64 codons instead of the one asked for, and
that is the whole of the variation &mdash; no fitness function and no goal. Lengths drift, strains appear and are drawn each in
its own colour, and what lives is whatever copies itself best. `W` saves the commonest genome as `tank.fa`, and `tank tank.fa`
starts a new soup from it.

`war` is Core War played with codons. One arena of 512 cells; two warriors are written into it far apart, each with one process, and a tick
gives each *warrior* one codon, so eight processes think eight times as slowly as one. A process dies when it runs TAA &mdash; HALT, a stop
codon &mdash; and a warrior with no processes left has lost, which makes the game: write cells the other one will run. `STORE8` writes
anywhere, `MOVE` copies a cell, `FETCH16` says who owns one, `FILL` splits off another process. A warrior does not know where it was loaded
until it asks (`LIT 0 INB LIT 3 SUB`), so every address it uses is counted from there. Four are built in &mdash; **dwarf** bombs the arena
from where it stands, **gemini** copies itself 384 cells on and jumps into the copy, **mice** does the same but leaves a process behind, and
**scanner** hunts for cells the other one owns &mdash; and `war mine.fa scanner` puts a genome of your own in the ring.

`breeder` evolves a program towards a goal. Thirty-two genomes of 4 to 32 codons begin as noise; every generation each is run in the sandbox
of `soup.inc` -- 150 codons, its own stack, eight registers, no way out of its own genome -- and what it emits through `OUTB` is judged. The
goals are **number** (leave 42, or any number you name), **count** (0 to 7 in order), **shape** (the diagonal of an 8&nbsp;x&nbsp;8 grid) and
**tune** (eight notes climbing); a near miss is worth something, which is the slope evolution climbs. Then the best four live on, twenty-six
children are bred from tournaments of three with crossover and mutation, and two strangers are made out of noise. `number` is usually solved
inside twenty generations and `count` inside a hundred; `shape` and `tune` can take a thousand, or stick on a local hill at 970 of 1000. `W`
saves the winner as `breeder.fa` -- a real program, which the assembler will read back, `dnasong` will play and `war` will fight.

`epidemic` puts 1728 hosts on a map and makes one of them ill. A strain is twelve codons, and the codons are what it is: the first three say how
catching it is, the next three how deadly, the next three how long it lasts, and the last three nothing at all -- a quiet part of the genome, and
so a mark of family. Each time it is passed on a codon may be copied wrongly, and if that virus takes hold it becomes a strain of its own, with its
parent remembered, so the tree on the right grows a branch. A host that has been ill remembers the strain, and for seventy ticks nothing within
four codons of it can touch them -- so a virus that drifts far enough slips past, and the later waves are made of the deeper branches. `V`
vaccinates, `M` is distancing, `I` brings a case in from outside, and `W` saves the commonest strain as `epidemic.fa`.

`settings` is where the machine is set up: the desktop's colours (**neon**, **lab**, **amber**, **ice**), its wallpaper (the two
helices, a plain lab, or a DNA file read as the chaos game), the volume, the desktop's own sounds, a 12- or 24-hour clock, the hours
from UTC, the **screensaver** and how long it waits, and a **start-up program** the kernel runs before the first prompt (`gui`, say, so the machine comes up on the desktop).
Arrows pick a setting and change it, Enter types the two that are text, `S` writes them, `R` reads the file again. They live in
`/catg.cfg`, lines of `name=value` that a person can edit by hand; `lib/conf.aa` is the store in the kernel that reads and writes
them, and a disk program reaches it with `CONFGET`, `CONFSET`, `CONFSAVE` and `CONFLOAD`. The desktop reads the file when it starts
and again whenever a program has ended, so closing the window is enough for the change to show. `lens` has a key of its own, `W`,
which makes the DNA file it is showing the wallpaper: the chaos game of a whole genome, behind the tiles.

`files` is the file manager: `files` opens the folder you are in, `files /dna` another one. The arrows pick a row, Enter
goes into a folder and the left arrow (or Backspace) comes back out, with the folder you came from picked. `C` copies,
`M` moves or renames, `N` makes a folder and `D` takes something away -- a file, or a folder and everything in it, after
a second `D`. A name or a whole path can be typed, so `M` with `/dna/mine.fa` moves a file into another folder. The mouse
does the same: a click picks a row, a second click on it opens a folder, and the five buttons under the list are **up**,
**new**, **copy**, **move** and **delete**. The panel on the right shows what the file holds: a **picture** (PNG, GIF,
JPEG, WebP or SVG, through `lib/img.aa`) fitted to the panel; **DNA** (`.fa`, `.fna`, `.fasta`, or any file beginning with `>`) as its
title, its length, how much of it is G or C and the chaos game of its first 100,000 bases; a program as its size; and
anything else as its first lines of text. The disk work itself is the kernel's: `FSMKDIR`, `FSCOPY`, `FSMOVE` and `FSDEL`
in `lib/fs.aa`, which any other program can use too.

`ncbi` finds any gene or virus at [NCBI](https://www.ncbi.nlm.nih.gov/), the public DNA library, and saves it on the disk. Open its tile in
`apps` on the desktop, type `insulin`, `LEP mouse`, `zika virus` or a record's number such as `NM_000207`, and press Enter (or click one of
those examples; `ncbi LEP mouse` in the shell starts with the search done). Every record in the list has a **Download** button, and **Download all** gets
the lot; they are saved as `/dna/ncbi/NM_000207.fa` and so on. **Open** then shows buttons for 28 things to do with the file, in 26 programs: see it (`lens`, `garden`,
`creatures`, `landscape`, `strand`, `ribosome`, `fold`, `gel`, `badge`), hear it (`dnasong`), play it (`helix`, `racer`, `codonfall`, `arcade`, `battle`, `world`), read it
(`oracle`, `translate`, `gc`, `orf`, `codonuse`, `kmers`, `family`) or change it (`secret`, `vault`, the editor). When that program ends, `ncbi` is back at the same file.
A button that is grey cannot open the file, and a click says why. **Save as**, **Rename** and **Delete** look after the files, and **F2** lists all your downloads, without the
network. **F1**, or the Help button, explains all of it on five pages. The searches are those of the playground's *Load from NCBI* (`playground/ncbi.js`), sent over the OS's own TLS 1.3.
NCBI sends DNA without saying how long it is, so the bases are counted and compared with the record's length: a download that broke off is not
saved. Records of up to 3,000,000 bases, which is what the DNA programs read.

`sheet` is a spreadsheet of whole numbers, 16 columns (`A` to `P`) by 128 rows: `sheet` on its own works on `/sheet.tsv`, `sheet budget.tsv`
on that file. Typing a letter or a digit begins a cell, Enter keeps it and Esc leaves it; Backspace on a cell empties it. A cell
that reads as a whole number is a number, one that begins with `=` is worked out, and anything else is text. A formula takes
`+ - * / %`, brackets, and cells by name (`=A1+B2*3`), with `SUM`, `AVG`, `MIN`, `MAX` and `COUNT` over a range (`=SUM(A1:A20)`)
or a list (`=MAX(A1,B1,99)`); they nest, and a range may hold worked-out cells. Cells are worked out when they are needed rather
than in order, so `=B1` may stand above `B1`; a ring of cells that need each other is marked `#err`, and a cell of
text counts as nothing in a sum. `^S` saves the sheet as tab-separated text, `^O` reads it again, `^R` works it all out again --
and **`^D` fills the sheet from DNA**: every FASTA file in the folder named on the command line (or `/dna/small`) becomes a row
of its name, how many bases it has, how much of it is G or C and the four base counts, with `COUNT`, `SUM` and `AVG` over them in
the row below, so a column of statistics over real genomes is three keys away.

`notes` is a month at a time with a note on any day of it: `notes` opens this month from the CMOS clock, `notes 2027 3` another.
The arrows pick a day (and carry over the ends of a month), `N` and `P` are the next and the last month, `T` is today, Enter
writes the day's note and Backspace rubs it out; a click picks a day and a second click on it begins writing. Everything is kept
in one plain text file, `/notes.txt`, a line of `YYYY-MM-DD text` to a note in the order the days come, so `cat /notes.txt` is the
whole diary and the editor can read it. The calendar itself is Howard Hinnant's days-from-civil and its inverse, the arithmetic
`date` uses: no tables, no leap-year cases, and right for any year the 64 bits reach.

`view` is the picture viewer: `view cat.png` shows that picture and lists the others in its folder, `view /pics` the first picture
of a folder, `view` the folder you are in. `N`, `P` or space walk them round and round (a click on the left or right half does the
same), `F` fits the picture to the screen and `1` draws it dot for dot, `+` and `-` go nearer and further, the arrows move about in
a picture bigger than the screen, `I` says what it is and `S` runs a slide show of three seconds a picture. PNG, GIF, JPEG, WebP and SVG are
read by `lib/img.aa`, the browser's own decoder; the picture is drawn by walking the screen rather than the picture, with the
screen-to-picture sum worked out once into a table, so shrinking leaves no gaps and holding a key still answers.

`world` puts three of these programs together: pick DNA for a creature, a landscape and a garden in drop-down menus of the
`/dna` folders, and walk about as that creature (`creatures`) on the island its landscape makes (`landscape`), between
plants grown from the garden's genes (`garden`). A second creature, if you pick one, wanders about and comes over to look
at you. The arrows or `W A S D` walk and turn, Shift runs, `+` `-` move the camera, `M` is the map, `N` night, `F` fights
what you stand by, Tab opens the info screen, `Q` offers to save before leaving and Esc leaves at once. `world human-insulin ebola-virus arabidopsis-leafy cat-agouti`
(creature, landscape, garden, second creature) skips the menus. Its parts are `isle.inc`, `flora.inc` and `fauna.inc`,
for programs of your own.

**`world` is also a role-playing game.** Your creature's health, armour, power, speed, sting and type are counted out of
its gene's protein by `battle`'s own rules; experience and fifty levels, a point to spend at each, and ATP for money;
three save slots on the disk (`/world1.rpg`); and an info screen on Tab with twelve tabs — you, your DNA, your bag, the
map, the book of what you have met, your records, and all the options (sound, difficulty, peaceful mode, text size,
camera, colours for colour-blind players, your own key for the map). The creatures of the island are **the island's own
genes**, so every landscape brings its own bestiary, with a keeper of the gene in each gene city and the other strand's
genes out at night; fights are turn-based, with four moves and the type circle acid ▸ base ▸ oil ▸ water ▸ acid. Things
to find, wear and make: chests by the houses and rivers, a shop in every city, and a bench where **three bases make a
codon, and the codon's amino acid is the thing**. The game has a manual of its own,
[`MANUALS/world-game-manual.pdf`](MANUALS/world-game-manual.pdf), built by `python3 tools/mkgamebook.py`; the RPG's
parts are `rpg.inc`, `rpginfo.inc`, `fight.inc` and `items.inc`, and `tests/rpgtest.py` tests them.

To draw in 3-D from a program of your own, include `examples/apps/g3d.inc`:
a camera, meshes, triangles, balls and rods, with a depth buffer, light and fog.
It is all fixed point, and its words are at the top of the file. With `G3_CORES C` after
`G3_INIT`, all of the machine's [processor cores](#more-than-one-core) fill the picture.

To read DNA in a program of your own, include `examples/apps/fasta.inc` (loads a
file) and `dna.inc`: genes, codon and k-mer counts, and random numbers that a
sequence decides, so the same file always gives the same ones. The words are at
the top of each file.

## Examples

* `examples/hello.aa`: printing, arithmetic, hex, CPUID vendor
* `examples/kernel.aa`: the OS. 100 Hz timer, IRQ keyboard
  driver with a ring buffer, `hlt` idle, [shell](#the-shell), and everything in `lib/`
* `examples/opcodes/`: one small program per opcode
* `examples/src/`: `countdown.aa`, source to assemble in the OS
* `examples/apps/`: disk programs (`hello`, `primes`, `calc`, `date`, `guess`,
  `fault`, `neon` (a synthwave sunset in pixels), `tune` (a minuet), `music` (songs in the background), `dnasong` (a
  file as music, a sound for every codon), and `gc`, `orf`, `translate`, `codonuse`, `kmers`, which share `fasta.inc` and `dna.inc`, `strand` (DNA in 3-D, with `g3d.inc`), `garden` (genes as plants), `creatures` (genes as animals), `landscape` (a genome as an island), `ribosome` (a gene being translated), `fold` (RNA folding and a protein puzzle), `family` (a family tree from DNA), `secret` (a message in a gene), `vault` (any file kept as DNA) `gel` (restriction enzymes and a gel), `badge` (a file's icon and jingle), `oracle` (a gene's poem and story), `tracker` (a music editor; songs are genes), `piano` (play, record, save as DNA), `wav` (plays sound files), `scope` (shows what is playing), `phage` (a 3-D shooter), `racer` (a race through a gene), `battle` (genes fight), `crispr` (a CRISPR surgeon), `codonfall` (falling bases whose codons run), `arcade` (three arcade games on `spr.inc`), `tank` (self-copying genomes under mutation, on `soup.inc`), `war` (Core War in codons), `breeder` (a genetic algorithm over codons), `epidemic` (a virus mutating on a map), `settings` (the machine's own colours, wallpaper, sounds, clock and start-up program), `files` (a file manager, with pictures and DNA in its panel), `sheet` (a spreadsheet, with a DNA folder as one of its sums), `notes` (a month at a time, with a note on any day), `ncbi` (genes from NCBI), `view` (a picture, full screen), `world` (walk about in a place made of three files), `scores` (the best scores the games keep on the disk), and `lens` (DNA in four pictures)) and a text
  file. Plain programs such as `examples/orbit.aa` also work as disk programs.
* `examples/apps/games/`: a folder of its own, so it lands on the disk as
  `/games`: thirteen games, most sharing `games.inc` (screen, input), `bio.inc` (the
  genetic code) and `ops.inc` (the 64 codons and their opcodes). `snake`,
  `maze` and `mandel` play on the terminal with `EVENT`, `COLS`, `ROWS` and the
  kernel's tick counter; `tictactoe` searches the whole game, `reversi` looks
  three moves ahead, `nim` plays the nim-sum, and `mandel` does the Mandelbrot
  set in fixed point because the machine has no floating-point opcodes. `helix` is
  a raycaster, a first-person shooter drawn in pixels with `BLIT`, `KEYDOWN` and `SOUND`.
  `games/readme.txt` says what a game needs from the kernel.
* `examples/orbit.aa`: a GATC64 program ported (see below)
* `tests/hwtest.aa`: checks every privileged feature on a real VM
* `tests/disktest.aa`: checks the disk driver (reads, writes, errors) and the loader

## Making and running programs inside the OS

The kernel has its own toolchain (`lib/asm.aa`, tables in `lib/asmtab.aa`):

* `X.aa ARGS` (or `run X.aa ARGS`): the OS assembles the CATG64 source and runs
  it. The in-OS assembler takes the whole language a disk program uses (opcodes,
  symbols, `K`, labels, strings, `'c'`, the macros and kernel routines, `.const`
  `.byte` `.word` `.dword` `.quad` `.string` `.ascii` `.zero` `.align` and
  `.include`), and its machine code is byte for byte what `CATG64.py disk` makes
  (`tests/asmtest.aa` checks the 11 example and GATC programs, 200 KB `paint`
  included). Errors say `file:line: what`. `.macro`, `.builtin`, `.incbin` and
  `.video` stay on the host.
* `X.fa ARGS` (also `.fasta .fna .fas .dna .seq .gatc .catg`): DNA. A packed
  CATG64 genome (`CATG64.py compile --app`) runs as the program it is; any
  other DNA runs as a gene, exactly as on the host, and the OS reports the
  codons and what is left on the stack. Big genomes work: `ecoli.fa` (504,642
  codons, 15 MB of machine code) runs from high memory.
* `asm X.aa [NAME]` (or `asm X.fa NAME`) builds the program file NAME, which
  then runs by name.
* `dna X.aa [Y.fa]` goes the other way: it builds the source and writes it as
  DNA, a codon for every opcode, in the format `CATG64.py compile --app` uses
  (`X.fa` unless you name it). It then decodes the DNA again and checks it is
  the same machine code, byte for byte; `X.fa` runs like `X.aa`. On the
  desktop, select a source tile and press **d**. Kernel routines (PUTS, ...)
  are reached through the API table, so the genome runs on CATG64, as a program.
* `ls` shows `.aa` files as `source` and FASTA as `DNA`.

Files made with the programs run this way: the SAK `shell` (`cat > hello.aa`,
`echo ... > x.aa`), `hexeditor`, `paint` (saves `.fa`) and `dnakit`
(`revcomp` writes `.fa`).

**Genes can't underflow.** Gene code is straight-line, so the stack depth is
known at every codon. A codon that would pop an empty stack gets zeros pushed
first, a `PICK` index is masked to what is below it, and past 50,000 items the
top is dropped before a push. The host (`CATG64.py run`) and the OS translate
genes the same way.

### The monitor (debugger)

`lib/mon.aa`: `debug NAME ARGS` runs any program
(a disk program, a built-in, `X.aa`, `X.fa`) and stops before its first
opcode; `mon` opens the monitor without a program. It works on CATG64 opcodes:

| command | |
|---|---|
| `s [n]` / `n [n]` | step n opcodes, into / over calls (Enter repeats) |
| `c` / `f` | continue / run until this routine returns |
| `b ADDR`, `b`, `bc N\|all` | breakpoints (16) |
| `u [ADDR] [N]` | disassemble: opcodes, values, labels, kernel routine names |
| `r`, `st`, `bt` | registers, the data stack, who called (return stack) |
| `d ADDR [N]`, `w ADDR V`, `wb ADDR V` | memory |
| `x NAME`, `q`, `h` | a label's address, end the program, help |

Numbers are hex (`0x` optional), `#123` is decimal, `.` is the current
address, and names are labels (for programs the OS assembled). An exception
inside a debugged program stops in the monitor, showing the vector, error code
and CR2. Reading a bad address in the monitor is caught. Breakpoints are INT3
bytes; a step decodes the opcode at RIP and puts a temporary breakpoint where it
goes next (JMP/JZ/JNZ/CALL/RET targets come from the program's stacks), and
calls into the kernel are stepped over.

### The text editor

**`edit FILE`** is a full-screen editor built into the kernel (`lib/edit.aa`),
so programs can be written, run and fixed without leaving CATG64 OS. It opens
a file on the disk, or starts a new one, and uses the whole screen (240 x 67
on the 1920 x 1080 console). The bottom lines show the file, `line L/N, col C`,
messages and the keys:

| key | |
|---|---|
| arrows, Home End PgUp PgDn, mouse wheel | move (`^A` / `^E`: start / end of the line) |
| Enter | new line, keeping the indentation |
| Backspace Delete Tab | as usual (tabs show as 8 columns) |
| `^S` | save (also `^O`) |
| `^Q` | quit (also `^X`); with unsaved changes it asks for a second `^Q` |
| `^Z` / `^Y` | undo / do it again |
| `^F` | find, ignoring case, from the cursor round the end; Enter on an empty prompt finds again (also `^W`) |
| `^T` | find and replace (also `^\`): it stops at each match for `y`, `n`, `a` = all the rest, or Esc |
| `^G` | go to a line |
| `^K` / `^U` | cut the line (several `^K` in a row collect lines) / paste |
| `^R`, `F5` | save and run the file (`X.aa`, DNA, or a program), then a key brings you back |
| `F2` `F3` `F10` | save, find again, quit |

Lines wider than the screen scroll sideways and are marked with `>`.

**Undo** (`^Z`) steps back through the changes one at a time, and `^Y` does them
again; letters typed one after another count as one change a line, and a whole
replace -- even a replace of every match in the file -- is one change too. The
history holds 896 KB of changes, and the oldest go when it is full.

**Colour.** A `.aa` or `.inc` source is drawn with its comments in green, strings in
yellow, numbers in magenta, `.directives` in cyan, `:labels` in bright magenta
and the opcodes and names in capitals in bright cyan. DNA (`.fa`, `.fna`,
`.fasta`, or any file that begins with `>`) is coloured base by base, in the
same colours `lens` uses: A green, C blue, G yellow, T red, and the title line
in cyan. Anything else is left in the terminal's own colours.

It holds up to 15 MB.

### What the browser keeps

`lib/webcache.aa` keeps the pictures, style sheets and scripts of the pages you
open in 64 MB of memory, when the machine has half a gigabyte to spare (nothing
goes to the disk, and it is gone when the OS stops). A file is used again for as
long as its server says (`Cache-Control`, a day at most), or ten minutes when it
does not say, and never kept when it says `no-store`. After that the server is
asked whether it has changed (`ETag`, `Last-Modified`), and need not send it
again. Pages themselves are always loaded.

### Several files at once

When a page has come, the browser asks for all it names, style sheets, scripts
and pictures, before it works out how to show it (`lib/brahead.aa`), on up to
seven connections side by side. `lib/netmany.aa` does that without a second
network stack: `lib/http.aa`, `lib/tls.aa` and the TCP in `lib/net.aa` still wait
in loops for one connection, but six workers run them too, each with its own
stacks and its own copy of their variables and buffers, and every time one of them
waits (`__NET_POLL`) the next has its turn. A segment for another than the one
running is laid aside until its turn comes. It takes another 64 MB of memory that
nobody else needs; on a smaller machine files come one after another, as before.

A script's `fetch` goes to the workers too: the page stays alive, and the promise
is kept when the answer is there. **Esc** while a page loads leaves out the files that
are still to come; `r` asks for them again.

## Networking

`lib/net.aa` + `lib/gatcnet.aa`: an Intel e1000 driver
(polled, its interrupt masked), Ethernet, ARP, IPv4, ICMP echo, UDP, a DHCP
client (falls back to VirtualBox's NAT defaults), DNS, and TCP (one connection,
with retransmission). For the browser it stays open: the next request to the same
server goes out on it (HTTP/1.1), with no new TCP and TLS handshake. The receive path sends replies from its own buffer and
never polls. The kernel commands are `net`, `ping HOST [N]`, `host NAME` and
`dig NAME [TYPE] [@SERVER]`, and `netkit` has all 12 of its tools: ping, dig,
whois (following referrals), nc, listen, http (HEAD), tcp port checks, resolve
and rev. Their output matches GATCnux's NetKit. `nc ... tls` and `https://`
speak TLS 1.3 (`lib/tls.aa`, below). To reach `listen` from the host, forward a NAT
port: `VBoxManage controlvm CATG64-OS natpf1 "nc,tcp,127.0.0.1,5555,,7777"`.

**Two machines on one network.** `CATG64-OS` and its clone `CATG64-OS-2` share
the VirtualBox NAT Network `catgnet` (10.0.3.0/24, DHCP), so they reach each
other and the internet. Each needs its own boot image and disk (VirtualBox
locks media a running VM uses): `vm/os.img` + `vm/disk.img` and `vm/os-2.img` +
the clone's disk. `--keep-net` stops `vbox` from resetting their card to plain NAT:

```sh
python3 CATG64.py build examples/kernel.aa -o vm/os.img && cp vm/os.img vm/os-2.img
python3 CATG64.py vbox vm/os.img --disk vm/disk.img --name CATG64-OS --keep-net
python3 CATG64.py vbox vm/os-2.img --disk "$HOME/VirtualBox VMs/CATG64-OS-2/CATG64-OS-2-disk2.vdi" --name CATG64-OS-2 --keep-net
```

An idle machine answers pings and ARP: `GETC` runs
`__IDLEHOOK` (set to `__NET_IDLE`) before each `hlt`.

### wget

**`wget URL [FILE]`** downloads over HTTP into a file (`lib/http.aa`). With no
FILE the name comes from the URL (`index.html` if it has none), and `-` shows
the body on the screen instead. It follows up to 5 redirects, shows progress,
and Ctrl-C keeps what has arrived. The body goes to the disk as it comes, so
files can be much bigger than the 1 MB TCP buffer (3 MB arrives in about
1.6 s in VirtualBox). `https://` URLs go through TLS 1.3 (`lib/tls.aa`): the
server's certificate chain must lead to one of Mozilla's roots and name the
host, or nothing is fetched and wget says why.

The practical use is moving files from your computer into CATG64 OS. In
VirtualBox (NAT) the host is `10.0.2.2`:

```sh
cd folder-with-files && python3 -m http.server 8000           # on the host
```
```
catg> net
catg> wget http://10.0.2.2:8000/ebola.fa
catg> edit hello.aa
```

### serve: the disk as web pages

**`serve [PORT]`** answers another computer's browser (`lib/webserve.aa`,
port 80 unless you name one) until `q` or Esc. Nothing listens before that or
after it. The first page is the disk's folder; every folder is a page, every file
can be opened or downloaded, and *its DNA* shows a file as a picture: a coloured
square for each base, 128 in a row. A file of A C G T has its letters drawn, any
other file its bytes, four bases each, up to 32768 bases.

It only reads: anything but GET and HEAD is refused, and so are the browser's
own `/cookies.txt` and `/bookmarks.txt`. There is no password and no
encryption: while it runs, whoever can reach the address can read the disk.

A VM on VirtualBox's NAT can't be reached from outside, not even from your own
machine, until you forward a port to it. With the VM running:

```sh
VBoxManage controlvm CATG64 natpf1 "serve,tcp,127.0.0.1,8080,,80"
```

Then type `serve` in the VM and open `http://localhost:8080/` on your machine.
The `127.0.0.1` keeps it to your own machine. `VBoxManage controlvm CATG64
natpf1 delete serve` takes it away again.

TCP here has one connection at a time, and a browser opens several. Whoever
comes while one is being served is written down (up to 32) and answered in turn.

### duo: talk and play with another computer

One of the two types **`duo`** and waits; the other types **`duo ADDRESS`**, and
the first one's screen says which address that is. What you type then goes to the
other screen (`lib/duo.aa`).

| typed | |
|---|---|
| `/ttt` `/four` `/reversi` | begin a game: tic-tac-toe, four in a row, reversi. Who begins it is X and moves first |
| `5`, or `d3` in reversi | a move, when it is your turn |
| `/name X` | what you are called |
| `/quit`, Esc | leave |

Neither computer is the referee: both hold the board, know the rules and check the
other's moves. The talk is lines of plain text over TCP, port 6464, not encrypted.
Nothing from the other side but letters, digits and signs reaches the screen.

Two VMs on VirtualBox's NAT Network (above) reach each other directly. If both are on
plain NAT, forward a port to the one that waits, and join through the host:

```sh
VBoxManage controlvm CATG64 natpf1 "duo,tcp,127.0.0.1,6464,,6464"
```

Then `duo` in that VM and `duo 10.0.2.2` in the other.

## Cryptography: lib/crypto.aa

The primitives a TLS 1.3 client needs, written in codon assembly and
checked against published test vectors by `tests/cryptotest.py` and
`tests/gcmecdsatest.py` (many minutes on the emulator, most of it X25519, RSA and ECDSA):

| routine | what it is |
| --- | --- |
| `__SHA256 (buf n out --)` | SHA-256; also `__SHA_INIT`, `__SHA_UPDATE`, `__SHA_FINAL` for data that arrives in pieces |
| `__SHA512` / `__SHA384 (buf n out --)` | SHA-512 and SHA-384 of a message already in memory, for certificates signed with them |
| `__HMAC (key klen msg mlen out --)` | HMAC-SHA256 (RFC 2104) |
| `__HKDF_EXT` / `__HKDF_EXP` | HKDF-Extract and HKDF-Expand (RFC 5869) |
| `__HK_EXPL` / `__HK_DERIVE` | TLS 1.3 HKDF-Expand-Label and Derive-Secret (RFC 8446 7.1) |
| `__CC_BLOCK` / `__CC20` | ChaCha20, one block or a whole stream XORed in place (RFC 8439) |
| `__PY_INIT` / `__PY_UPD` / `__PY_FIN`, `__POLY1305` | Poly1305, incrementally or in one call |
| `__AEAD_SEAL` / `__AEAD_OPEN` | ChaCha20-Poly1305 AEAD; opening reports 0 and leaves the buffer encrypted if the tag is wrong |
| `__GCM_SEAL` / `__GCM_OPEN` | AES-128-GCM with the same arguments and the same answers; `__AES_KEY (key --)` and `__AES_ENC (in out --)` are the block cipher alone |
| `__X25519 (scalar u out --)` | X25519 key agreement (RFC 7748); `__X25519B` multiplies by the base point, `__X25519K (priv pub --)` makes a random key pair |
| `__RSA_V15` / `__RSA_PSS (sig slen mod mlen exp elen hash -- ok)` | RSA signature checks with SHA-256 (RFC 8017), PKCS#1 v1.5 and PSS, moduli up to 4096 bits; `__RSA_V15X` takes SHA-384 and SHA-512 too; `__RSA_PUB` gives the raw `sig^exp mod n` |
| `__ECDSA_DER (sig slen point plen hash hlen -- ok)` | ECDSA signature checks on P-256 and P-384 (FIPS 186-4): the DER signature X.509 and TLS carry, the key as an uncompressed point (65 or 97 bytes, which also picks the curve) |
| `__P256_DH (priv peer out -- ok)` | P-256 key exchange (ECDH, TLS's secp256r1): the x of priv times the peer's point (04 X Y, checked on the curve), 32 bytes; `__P256_KEY (priv pub -- ok)` makes a random key pair |
| `__RNG_BYTES (buf n --)` | random bytes; `__RNG_HW (-- ok)` says whether the CPU's own generator is behind them |

ChaCha20 and Poly1305 came first because they are only adds, XORs and
shifts: no lookup tables, and no carryless multiply, which this machine
cannot do. A 32-bit word lives in a 64-bit cell and is masked after every
add. Poly1305 keeps its accumulator in five limbs
of 26 bits so that every partial product stays inside 64 bits, since
`MUL` gives the low half only.

X25519 does its arithmetic mod 2^255 - 19 in sixteen signed 64-bit
cells of 16 bits each, the layout TweetNaCl uses: a product is 256
multiplies whose sum is folded back using 2^256 = 38 (mod p), and every
partial sum stays far inside 64 bits. The ladder swaps its two points
with a mask rather than a branch, and its loop counts do not depend on
the key. One X25519 takes about 40 seconds on the Python emulator and a
small fraction of a second on a real CPU.

RSA keeps a number as cells of 32 bits, so one cell times another plus
two carries still fits the 64 bits `MUL` returns, and takes its powers
with Montgomery multiplication. The modulus may arrive with the leading
zero byte of a DER INTEGER. A 2048-bit check with e = 65537 takes about
20 seconds on the emulator. Only verification is here: a TLS client
with no certificate of its own never signs anything.

AES-128-GCM came later, because many servers (NCBI among them) offer
nothing else. AES is the usual table version: the S-box is worked out
once at first use, along with four tables of 32-bit words, so a round is
sixteen look-ups. GCM's multiply in GF(2^128) is done four bits at a
time from sixteen multiples of H (Shoup's method), in two 64-bit cells,
since there is no carryless multiply instruction to lean on. Look-ups
indexed by secret bytes leak through the cache, so this half is weaker
against a local attacker than ChaCha20; the client offers ChaCha20 first.

ECDSA reuses the RSA code's cells and Montgomery multiply, switching the
modulus between the curve's prime and its order (`__BN_SETMOD`). Points
are Jacobian, the two scalar multiplications are one pass (Shamir's
trick), and the public key is checked to be on the curve. One P-256
check takes about a minute on the emulator, a P-384 one about three.

**Where the randomness comes from.** `GETREG` selector 19 is the CPU's
`RDRAND` (`REG_RDRAND`), added for this; ask `CPUID` leaf 1 first,
because it is only there if bit 30 of ECX is set, and both emulators
answer 0 on purpose. When there is no `RDRAND`, `lib/crypto.aa` falls
back to a pool of timestamp-counter readings taken across a jittery
loop. That fallback is weak, and on a quiet virtual machine it may be
very weak.

### Certificates: lib/x509.aa and lib/roots.aa

`__X509_CHECK (list n host hlen now -- result)` takes the certificates a
server sent (pairs of address and length, the server's own first), the
host name and the time as `YYYYMMDDHHMMSS` (`__X5_CIVIL` turns Unix
seconds into that), and answers 1 when the chain is good. Otherwise it says why:
0 a certificate it cannot read, 2 a signature that does not check, 3 no
way to a trusted root, 4 outside its dates, 5 not issued for this host,
6 an algorithm it does not have yet, 7 an issuer that is not a CA.

It reads DER itself (`__DER_RD`) and fills a record per certificate with
its signature, names, dates, key, subjectAltName and basicConstraints
(`__X5_PARSE`). Host names are matched against the dNSNames only, with
`*.` standing for exactly one label. Intermediates may arrive in any
order. Issuers are matched to subjects byte for byte.

The trusted roots are Mozilla's, taken from curl's `cacert.pem` by
`python3 tools/mkroots.py cacert.pem`, which writes `lib/roots.aa`: 113
roots, 74 RSA and 39 elliptic-curve (the certificate data is under the
Mozilla Public License 2.0). `tests/x509test.py` checks the parser field
by field against the reader in `tools/mkroots.py`, checks host names and
dates, and checks whole chains: test chains made with openssl, plus
the chains example.com, github.com and en.wikipedia.org sent on 2026-12-09
(wikipedia's is ECDSA from the leaf to the root).

Signatures may be RSA (SHA-256, -384 or -512) or ECDSA on P-256 or P-384
(SHA-256 or -384). Answer 6 is left for the rest: P-521, Ed25519, RSA
with SHA-1. Not checked: revocation, name constraints, key usage, path
lengths, and critical extensions it doesn't know.

### TLS 1.3: lib/tls.aa

`__TLS_START (host -- ok)` turns a connected TCP socket into a TLS 1.3
connection (RFC 8446): two cipher suites, `TLS_CHACHA20_POLY1305_SHA256`
and `TLS_AES_128_GCM_SHA256`, two key exchanges, X25519 and P-256, and servers that
sign with RSA-PSS or ECDSA (P-256 with SHA-256, P-384 with SHA-384). Before
it says yes it checks the certificate chain with `__X509_CHECK`, checks
that the server holds the certificate's key (CertificateVerify), and
checks both Finished messages. If anything fails it says why in
`__TL_WHY`. After that, `lib/net.aa` passes received TCP bytes to the TLS layer,
which decrypts them into `__TQ_RX` as before, so wget and netkit read
them unchanged. Sending goes through `__NET_SEND`, and `__TCP_CLOSE`
sends close_notify first. There is no session resumption, no 0-RTT, no
client certificates. The first ClientHello carries only an X25519 key; a
server that wants P-256 instead (www.ncbi.nlm.nih.gov is one) answers with a
HelloRetryRequest, and the client sends a second ClientHello with a P-256
key, echoing the server's cookie if it sent one.

`tests/tlstest.py` runs the client on the emulator against a TLS 1.3
server written in Python in the same file: one full fetch, one more
with AES-128-GCM records and an ECDSA certificate, one with a server
that will only take P-256 and asks for it with a HelloRetryRequest and a
cookie, then six
servers that misbehave on purpose (an alert, TLS 1.2 only, the wrong
host, an untrusted root, a bad CertificateVerify, a bad Finished).
Each must be refused with the right reason. `python3 tests/tlstest.py
--live example.com` runs the emulated handshake against the real server. It
takes about 5 minutes, and most servers give up before answering the request.

On real hardware the handshake takes a fraction of a second. On the
Python emulator it takes minutes, mostly X25519 and the signature checks.

> **This is hobby cryptography.** It is written against the test vectors
> and nothing more: no side-channel hardening (the big-number code
> branches and its timing depends on its inputs), no independent review,
> and one author who is also its only reviewer. It is here because
> building a TLS client out of 64 codons is a good problem, not because
> it is safe. Don't protect anything real with it.

## Real genes from NCBI: /dna on every disk

`examples/dna/` holds 192 real sequences from NCBI in three folders of 64
(2.1 MB in all). `README.txt` in each folder lists every file with its accession.

* **`small/`**, 330 to 5,386 bases. Short genes and the genomes of tiny
  viruses. Human insulin, the globins, oxytocin, myoglobin, lysozyme,
  ubiquitin, APOE, GAPDH, actin, EPO ...; insulin and lysozyme from mouse,
  chicken and zebrafish; jellyfish GFP and aequorin, coral DsRed, firefly,
  Renilla and glowing-mushroom luciferases, bacteriorhodopsin; tardigrade
  Dsup, spider silk, silk fibroin, antifreeze protein, an alpaca nanobody,
  a conotoxin; RuBisCO, cannabis THCA synthase, caffeine synthase, chilli
  *Pun1*, artemisinin's first enzyme, *LEAFY*; beta-lactamase, 16S rRNA,
  nitrogenase, *Deinococcus recA*; and the genomes of a viroid, hepatitis
  delta and B, circovirus and phages MS2 and phiX174.
* **`medium/`**, 2,000 to 10,000 bases. Famous human mRNAs: p53, BRCA1,
  CFTR, albumin, the insulin and EGF receptors, ACE2, CD4, leptin, KRAS,
  MYC, telomerase, rhodopsin, FOXP2, lactase, factor VIII, HER2, PAX6,
  SOX2, the prion protein, sonic hedgehog, APP, alpha-synuclein, BDNF,
  RB1, the LDL receptor, tau, PTEN, ALDH2. The lab toolkit: Taq and Pfu
  polymerases, EcoRI, BamHI, Cas9, pUC19, pBR322, transposon Tn5,
  channelrhodopsin. Whole operons and clusters: *lac*, *trp*, *rrnB*,
  violacein. Fly *eyeless*, *Antennapedia* and *period*, worm *daf-2*,
  maize *Ac*, Bt toxin, taxadiene synthase. Plus the genomes of HIV-1,
  HPV-16, polio, hepatitis A, C and E, norovirus, rubella, SV40, TMV,
  and phages M13 and Qbeta.
* **`large/`**, 10,000 to 60,000 bases. Whole genomes of SARS-CoV-2,
  SARS, MERS, two cold coronaviruses, Ebola, Marburg, Nipah, Zika,
  dengue, yellow fever, West Nile, Japanese encephalitis, chikungunya,
  measles, mumps, rabies, RSV, adenovirus 5, and phages lambda, T7 and
  P22. Mitochondrial genomes of human, Neanderthal, Denisovan, chimpanzee,
  bonobo, gorilla, orangutan, mouse, dog, chicken, zebrafish, fruit fly,
  platypus, coelacanth, great white shark and octopus, and of the extinct
  mammoth, thylacine, cave bear, aurochs, moa, quagga and Steller's sea
  cow. Six human genes with their introns (beta-globin, APOE, MC1R,
  rhodopsin, myoglobin, p53) against the mRNAs of the same genes. The long
  human mRNAs of dystrophin, BRCA2, huntingtin, APOB, ATM, NF1, APC,
  fibrillin, RYR1, usherin and nesprin-1. The human ribosomal DNA repeat
  and the penicillin cluster of *Penicillium*.

* **The OS:** `CATG64.py disk` puts them in `/dna` on every disk it makes.
  `--no-dna` leaves them out, and `CATG64.py disk -o d.img` alone makes a
  disk with just them. In CATG64 OS:
  * `cd /dna/large` then `ls`;
  * `sars-cov-2.fa` runs one as a gene;
  * `edit sars-cov-2.fa` shows it.
* **The playground** lists them under three headings, one per folder.
  Small genes come with the page; medium and large ones download when
  you pick them.
* **Any other gene: Load from NCBI** (the last entry in the playground's
  example list). Type an accession (`NM_000518`, `NC_045512.2`), a gene
  symbol with an organism (`HBB`, `Hbb-bs mouse`, `TP53 chicken`; human if
  you leave it out) or a virus (`Zika virus`). One match loads at once;
  more are listed, reference transcript first. The browser asks NCBI
  E-utilities itself (they allow it), so there is no server in between.
  * Records up to 2 million bases; mitochondrial genomes get their genetic
    code from the record.
  * What you load stays in the list ("Loaded from NCBI", the last 20).
  * Share links name the record (`#ex=ncbi:NM_000518.5&edits=70T&tab=bio`),
    and Compare can fetch its B from NCBI too.
  * The code is `playground/ncbi.js`; `node tests/ncbitest.js` checks it
    against a fake NCBI (`--live` also asks the real one).
* **The playground's Biology tab** reads whatever DNA is in the editor the
  way a cell would. It has:
  * a short note on each of the 192 genes (`tools/genenotes.py`);
  * base composition, GC content and GC skew, with a GC-along-the-sequence chart;
  * open reading frames on all six frames, with the standard or a
    mitochondrial genetic code (mitochondrial genomes pick theirs
    automatically);
  * the protein of any ORF, coloured by amino-acid chemistry;
  * its codon usage: for each amino acid, how often the ORF uses each of
    its synonymous codons (E. coli lacZ writes 54 of its 96 leucines as
    CTG), GC at third letters, codons never used, and a copy-as-table
    button for a spreadsheet;
  * a mutation explorer: click an amino acid to see what all 9 single-letter
    changes of its codon would do (load beta-globin and find the sickle-cell
    change);
  * the reverse complement, and a numbered base view;
  * short lessons, plus cards for the 20 amino acids.

* **Mutate and run.** Each row of the mutation explorer has a **Try it**
  button. It changes that base in the editor, keeping your formatting
  (minus-strand genes included), and runs the DNA again. A card then
  compares the two versions:
  * **as a gene:** silent, missense, nonsense, or start or stop lost, with
    the proteins side by side;
  * **as a program:** the opcode that changed in the compiled program, how
    each run ended, the steps, output and stack, and the step where the two
    runs part, with a button to step through from there.

  **Undo** puts the original back.

  Under the 9 single-letter changes, **Insert or delete** offers 5 more:
  * delete 1 or 2 letters, or insert one: a **frameshift**;
  * delete the whole codon, or repeat it: an **in-frame** deletion or
    insertion.

  Each row says what the protein would become, and Try it runs it. The
  card then shows the frameshift's wrong amino acids up to the new stop,
  or the amino acids lost or gained, and the new length. Load *Human CFTR*,
  click amino acid 508 (F) and delete the codon to get the protein of the
  cystic fibrosis mutation ΔF508. The real mutation deletes CTT, one base
  earlier, which gives the same protein. This link has the real one:
  `#ex=medium/human-cftr&edits=1591-3&tab=bio`.
* **Share** (next to Run) copies a link that reopens the playground just as
  it is: the example, the tab, the selected ORF and amino acid, the genetic
  code, the trace step and the selected codon. Changes to an example are
  stored as base edits, so a mutation link stays short. For example
  `#ex=small/human-beta-globin&edits=70T&tab=bio` opens the sickle-cell
  change (`70-3` deletes 3 bases from base 70, `70+A` inserts an A before it), and `#ex=large/sars-cov-2&edits=23403G&tab=bio` the D614G spike
  mutation. Your own code goes in the link compressed. Opening a link
  doesn't touch the work the page saved for you.
* **Compare** lines up the DNA in the editor (A) against another sequence
  (B): any example, or one you paste.
  * **Proteins:** it takes an ORF from each and aligns the proteins
    (BLOSUM62, affine gaps). It shows identity, similarity and gaps, then
    compares codon by codon: same codon, silent change, or a different
    amino acid. It picks the ORFs that match best, so the oxytocin mRNA's
    longer ORF in another frame is skipped.
  * **Whole DNA:** a base-by-base alignment (banded for long, similar
    genomes), with transitions vs transversions and a list of every
    difference.

  A strip marks where the two differ, and **Swap** trades A and B. Eight
  suggested pairs come with a note on what to look for:
  * human, mouse and zebrafish insulin;
  * human and chicken lysozyme;
  * hemoglobin alpha vs beta, and myoglobin vs beta;
  * oxytocin vs vasopressin;
  * human vs Neanderthal mitochondrial DNA (206 substitutions, 195 of them
    transitions);
  * SARS-CoV-2 vs SARS.

  Share links keep the comparison: `#ex=small/human-oxytocin&tab=cmp&vs=small/human-vasopressin`.
* **Take the tour** (top of the page, or a link ending in `#tour`) is a
  14-step guided tour that works the real page. It goes from a program to
  its codons, its DNA and its trace, then to β-globin, its protein, the
  sickle-cell mutation (it presses Try it), and a comparison. Whatever was
  in the editor is put back at the end (or on Esc), unless you choose to
  stay.

  The codon chart can be coloured by amino-acid chemistry, and each codon's
  panel shows its amino-acid card. With CATG64 code in the editor, the tab
  reads your compiled program as if it were a gene. The biology lives in
  `playground/bio.js`, which has no page code, so Node can run it.
* `python3 tools/fetchdna.py` downloads them again (`tools/fetchdna.py
  large` fetches one folder). The accessions and versions are pinned in
  it, so the files come out the same.

To fetch another gene inside the OS, use the `ncbi` program. On your computer
(then put it on the disk):

```sh
curl -o insulin.fa "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NM_000207&rettype=fasta&retmode=text"
```

## Porting GATC64 programs

Most code carries over: the letters, labels, strings, `K LABEL B/J/*`, and
`? ,`. `W Y I Q` are opcodes now: write `PUTC PUTN IN QUIT`. Old programs that never touch memory otherwise run as they are. The one real change is **memory**. GATC64 had 4096 numbered
cells, while CATG64 has real byte-addressed RAM. Replace cell numbers with
variables: `K 0 K 5 T` becomes `K 0 COUNT T` with `:COUNT .quad 0` (see
`examples/orbit.aa`). Other differences: `/` and `%` truncate toward zero like
the CPU, true is 1, and GETC no longer has a terminal echoing for it (READLINE
echoes).

## Testing

```sh
python3 CATG64.py selftest       # tables, genome round trip, blobs == nasm output
python3 tests/fuzz.py 2000 1     # random programs: emulator vs native x86-64 (needs gcc + nasm)
```

The other tests are run the same way (`python3 tests/NAME.py`, `node
tests/NAME.js`). Most boot the kernel or a program on the emulator:

| tests | what they check |
|---|---|
| `symtest` `packtest` `dnatest` | one symbol per opcode, genome packing, `dna X.aa` |
| `fstest` `edittest` `pulltest` `montest` | the file system, the editor, copying files out, the monitor |
| `apptest` `gametest` `biokittest` | calc, date and snake; twelve of the games; the DNA programs |
| `helixtest` | the 3-D game: its walls against a raycaster in Python, a bot that plays every level to its end, `KEYDOWN`, and levels out of genes, cell for cell against the same rules in Python |
| `scoretest` | the best scores on the disk (`hiscore.inc`): hundreds of scores through a program built on it against the same rules in Python, a table written by hand read as it is meant, the bytes a game puts by and takes up again; helix on easy, normal and hard, a game of it saved and resumed, the score it records when you die; codonfall and the arcade ending a game and writing their own tables; the OS's own build of `scores` |
| `g3dtest` | the 3-D library, pixel by pixel against a ray caster in Python; `strand`, and the OS's own assembler building it |
| `gardentest` | `garden`: every part of nine plants against the same rules in Python, and the plants after mutations |
| `creaturestest` | `creatures`: every number and part of the animals of ten genes against the same rules in Python; children, mutants, and saved ones read again |
| `landscapetest` | `landscape`: every place of three islands (height, water, genes, houses) against the same rules in Python; the picture, the autopilot and the keys |
| `ribosometest` | `ribosome`: its genes, the note of every codon and the place of every bead against the same rules in Python; the picture and the keys |
| `foldtest` | `fold`: the least energy of every piece of four RNAs against the same rules in Python, the fold added up loop by loop, its drawing, and the protein puzzle |
| `familytest` | `family`: genes, alignment, distances, every branch and the hundred trees' method against the same rules in Python; the root, the keys, and the OS's own build of it |
| `vaulttest` | `vault`: Reed and Solomon over GF(256), every strand and every saved file against the same code in Python; damaged, burst and destroyed strands mended; the screen, the keys and the OS's own build of it |
| `secrettest` | `secret`: every file it saves, byte for byte, against the same code in Python (both strands, RNA, small letters, N), proteins unchanged, every codon on the screen; no message by chance in any gene of `/dna`; the OS's own build of it |
| `geltest` | `gel`: every piece of phage lambda and of a ring against string searches in Python, every band in the pixels, the saved pieces; the OS's own build of it |
| `tiptest` | the box that says what a tile is: what it says for sources, DNA, text, other files, folders and programs, where it is and when it goes; every program in `examples/apps` has a description |
| `desksoundtest` | the desktop's sounds, and the volume in its taskbar: by key, click and drag, on the screen and in the samples the card played |
| `badgetest` | `badge` and the desktop's tiles: the 49 squares and every note of the jingle against the same rules in Python; 2000 files, no two alike; the OS's own build of it |
| `oracletest` | `oracle`: 25 poems and stories, every word, colour and line, against the same grammar followed in Python; 6000 made-up genes; the OS's own build of it |
| `trackertest` | `tracker`, `song.inc`, `music`: songs typed and clicked in, byte for byte what the kernel is given to play and what is saved, against the same in Python; three songs there and back; the OS's own build |
| `songtest` | `dnasong`'s styles, scales and duets: every sound asked for, against the same rules in Python, on all codons, on real pairs of genes and on one with known mutations |
| `pianotest` | `piano`: the pitch of every key and click, a recording against the times the keys were struck, and the tune as DNA |
| `wavtest` | `wav`, `scope`: every sample the card played against the file, in six formats; the spectrum against Python's; `SNDSTREAM`, `SNDFEED`, `SNDHEARD`, `FSREAD` |
| `phagetest` | `phage`: flying, landing, injecting, bursting, antibodies and CRISPR against the same rules in Python; the scanner; a bot that clears all three drops with the keys |
| `racertest` | `racer`: the track, every tick of the ride and every note against the same rules in Python; the road's colours in the picture; a bot that wins two races |
| `battletest` | `battle`: the numbers of 64 fighters from their proteins, and whole matches with the same dice, turn by turn against the same rules in Python; how often a gene wins |
| `crisprtest` | `crispr`: PAM sites, guides, off-target counting, the cut, NHEJ and HDR and the protein that comes out, against the same rules in Python; a bot that wins all four jobs |
| `codonfalltest` | `codonfall`: the well, where a base lands, all 64 codons and every opcode on its little stack, scars, stop codons, chains and the score, against the same rules in Python; 240 drops compared one by one; the OS's own build of it |
| `arcadetest` | `arcade`, `spr.inc`: all three games played tick by tick against the same rules in Python -- the ball and the wall of bases to the 256th of a pixel, the rings that split, the climber on platforms made out of a gene -- and the library's sine table, boxes and sprites against the dots they put on the screen; the OS's own build of it |
| `tanktest` | `tank`, `soup.inc`: the whole soup kept a second time in Python -- every cell, who owns it, each creature's pointer, stack, registers, energy, age and child buffer, and the dice behind its mutations -- compared after every tick, hundreds of ticks with mutation and hundreds without; all 64 codons on a genome written around each; the tables held equal to `OPDEF` in `CATG64.py`; the OS's own build of it |
| `wartest` | `war`: the whole arena kept a second time in Python -- all 512 cells, who owns each, every process with its pointer, stack and registers -- compared after every tick of whole battles between the four warriors; the four genomes assembled from opcode names and held equal to the program's tables; all 64 codons; the OS's own build of it |
| `breedertest` | `breeder`: the whole breeder kept a second time in Python -- the genomes, the sandbox each is run in with the dice it is given, what each emits and scores, the sort, the tournaments, the crossovers, the mutations and the strangers -- compared after every generation of whole runs until the goals are solved; the targets and codon colours; the OS's own build of it |
| `epidemictest` | `epidemic`: the whole epidemic kept a second time in Python -- every host and what it is, which strain it has and how long it has had it, what it remembers being ill with, the codons and parent of every strain, and the dice behind every infection, mutation and death -- compared tick by tick over whole epidemics; the escape rule, the vaccine and the distancing keys, the file it saves, the picture, and the OS's own build of it |
| `rpgtest` | the game in `world`: the hero's numbers from a real protein against `battletest`'s own Python rules, the experience curve, a point spent, the save read back (and a shorter one from an earlier step), every tab of the info screen, the island's genes as creatures, turn-based fights move by move, peaceful mode and the night, the bag, making things out of bases, wearing them, chests and shops |
| `worldtest` | `world`: the island, the plants and both animals against the same rules in Python; where the plants stand; thousands of steps of a walk past houses, lakes and shores; the second creature's moods; far plants, which are pictures, against real ones; the menus by keyboard and mouse |
| `settingstest` | the settings: the file read with comments, odd spaces, a negative number and a name the OS does not know; the file written and read back; every setting changed by its own step and stopped at its limits; typing the text ones; the desktop's colours, wallpaper, volume, sounds, clock and tz taken from it; the wallpaper drawn from a gene, every dot of the chaos game against Python; the start-up command the kernel runs; `W` in `lens`; the OS's own build of it |
| `savertest` | the screensavers: when they come, what they are given, their turns, the black screen, that the key which ends one reaches nothing else, a window's text drawn again after it; screenshots read back with Pillow and compared dot for dot: the shell, noise, and runs of every length |
| `filestest` | the file manager: the listing sorted folders first and then by name; going in and out of folders; new, copy, move and delete, each checked against the bytes on the disk afterwards; the mouse, its five buttons and the second click; the panel for DNA, a PNG, text and a program; the chaos game and the decoded picture pixel for pixel against the same in Python; a folder that is not there and a name too long; the OS's own build of it |
| `ncbiapptest` | `ncbi`, against a fake NCBI: the searches it sends, what it takes for a record's number and the order of its list, all compared with `playground/ncbi.js` run in node; the file saved byte for byte, opened again without asking, on to `lens` and back; download all; save as, rename and delete; which programs are grey, and why; `ncbiapptest.py open`: other programs with the file, and back; no network, NCBI busy or in trouble, downloads cut short, records too big; the help pages, the mouse, the pixels; the OS's own build of it |
| `servetest` | the web server: folders, files, pictures of DNA, twenty browsers at once, and all it must refuse, asked by a client written in Python |
| `duotest` | `duo`: a chat and whole games of all three kinds against a player written in Python with rules of its own; moves that aren't allowed, both beginning at once, codes for the screen in what they say |
| `manytest` | several connections at once: the real TCP and HTTP against a peer written in Python, their segments mixed up; answers handed to a script; a refused port; Esc |
| `webcachetest` | connections that stay open: which requests share one, in chunks, after redirects, when the server hangs up; what is kept between pages, for how long, `r`, 304 |
| `webgettest` | `WEBGET`: files in pieces, chunked ones, error pages, Esc before and during a download, a server that goes quiet, none at all; nothing printed meanwhile |
| `runnexttest` | `RUNNEXT`: a program that has another take its place, at the shell and in a window, whose title changes too; `RUNBACK`: the first one comes back, after the editor as well, but not when its window was closed |
| `sheettest` | the spreadsheet: whole sheets of formulas -- numbers, brackets, cells, the five functions, ranges, lists and nesting, every way of writing one wrongly -- against the same grammar and the same truncating division written out again in Python; rings of cells; typing, the cursor and the edges of the sheet; the file saved and read again, byte for byte; the DNA fill against the bases counted in Python; the highlight in the pixels; the OS's own build of it |
| `notestest` | the notes and calendar: the weekday of twelve days and the length of seven months against Python's `datetime`, leap years, century years and years before 1970 included; all 42 squares of a month, by clicking each one; writing, rubbing out and the order the lines are kept in, with `/notes.txt` compared byte for byte after every change; `N`, `P`, `T` and the arrows over the ends of months and years; today in green and the panel of the month's notes in the pixels; the OS's own build of it |
| `viewtest` | the picture viewer: the pictures it draws worked out again dot for dot in Python from the same screen-to-picture sum -- fitted, one to one, zoomed in and moved about; the folder listed and sorted; `N`, `P`, space and the mouse round and round; a JPEG out of `tests/data` through `lib/img.aa`; the slide show on its clock; the OS's own build of it |
| `lenstest` | `lens`: every pixel of its fractal, walk and dot plots, and every pane of its glass, against Python |
| `memtest` | windows' own memory, in QEMU: three editors at once, programs and DNA built beside a page whose script checks its own data, two DNA outputs at once, all memory given back, and little RAM |
| `smptest` | the other processor cores, in QEMU: machines with 1 to 16, sums in 24 parts, 200 small jobs, a core that crashes, two windows at once, too little memory, and 3-D scenes that have to be the same on 1, 2 and 4 cores |
| `usbtest` | USB keyboards and mice, in a QEMU machine without the old kind: keys, repeat, `KEYDOWN`, hubs, plugging in and pulling out |
| `ahcitest` | the SATA driver, in QEMU: files read, written and read back out of the image; a disk of somebody else's left as it was |
| `hdatest` | the HD Audio driver, in QEMU: the pitch, length and loudness of what came out of six machines' cards |
| `soundtest` | the sound driver, measured in the samples the card played; `dnasong`, `tune` |
| `musictest` | songs in the background, every note on its tick; `music`, `FSSAVE` |
| `tasktest` `guitest` `multiwintest` `gfxtest` | tasks, also ones that only compute, the desktop with keys and mouse, several windows, the graphics calls |
| `hvtest` | the hypervisor, in QEMU on an AMD processor (elsewhere only its machine code is checked) |
| `cryptotest` `gcmecdsatest` `x509test` `tlstest` | the cryptography, certificates and TLS 1.3 |
| `csstest` | style sheets: the cascade, selectors, lengths, `calc()`, custom properties, `@media`, colours and shorthands, element by element; `--chromium` puts the same questions to Chromium |
| `boxtest` | where the browser puts things: the place and size of every box on pages of margins, widths, heights, tables, flex rows, grids, floats and inline-blocks, equal to Chromium's (`--chromium` asks it again) |
| `browsetest` `domtest` `jstest` `jsdomtest` | the browser, the page tree, JavaScript (against node's output), scripts in pages |
| `imgtest` `jpegtest` `webptest` `imgnettest` | PNG and GIF, JPEG, WebP and SVG, pictures over the network (some need Pillow) |
| `machinetest` `debugtest` `x86test` `x86debugtest` | the playground's machine state, debugger and x86 interpreter |
| `biotest.js` `ncbitest.js` `crisprtest.js` | the playground's biology, NCBI loading and CRISPR |
| `arttest` | the playground's Art tab: every plant, animal, child and mutation equal to the models of `garden` and `creatures`, and the pictures of `lens` worked out once more |
| `trainer/test.py` | the Android app's stepper (after `trainer/data.py`) |

`.github/workflows/tests.yml` runs nearly all of them on every push to `main`, in
fifteen jobs side by side. The desktop tests are the slowest, at over half an hour.
A pull request runs only the tests of what it changed: `python3 tools/picktests.py`
lists them for your branch, and `python3 tools/picktests.py FILE...` for some files.

`HV_GUESTS=guests.img python3 tests/hvtest.py` also starts PwnSlopSy and InvisOS from
that packed disk, alone and together.

Three programs test what needs a real VM or a disk:

```sh
python3 CATG64.py build tests/hwtest.aa -o hw.img && python3 CATG64.py vbox hw.img --serial hw.log --headless
python3 CATG64.py disk examples/apps/*.aa examples/apps/readme.txt -o apps.img
python3 CATG64.py run tests/disktest.aa --disk apps.img      # then the same in VirtualBox:
python3 CATG64.py build tests/disktest.aa -o dt.img && python3 CATG64.py vbox dt.img --disk apps.img --serial dt.log --headless
python3 CATG64.py disk --src examples/apps/*.aa gatc/*.aa examples/orbit.aa -o t.img
python3 CATG64.py run tests/asmtest.aa --disk t.img          # the OS's assembler against CATG64.py
```

`tests/fuzz.py` runs the generated machine code natively in a Linux process
(`tests/harness.c`) and requires the final stacks and memory to match the
emulator's exactly. `hwtest` covers what user space can't reach: CR/MSR/RFLAGS,
INT and IDT frames, LIDT, page-fault recovery, PCI and VGA port I/O, LGDT with
LTR and a TSS, timer IRQ with WAIT, and preemptive multitasking.

## Changing the machine code

The templates live as assembly text in `TEMPLATE_ASM` in `CATG64.py`, and the
boot sector + runtime live in `runtime.asm`. Users don't need nasm, because the
assembled bytes are embedded. After editing either one:

```sh
python3 tools/regen.py && python3 CATG64.py selftest && python3 tests/fuzz.py
```

## Limits

* the OS and its windows run on one processor core; the others only do sums for a program that asks
  (`lib/smp.aa`), eight in all, and none if the firmware has switched the processor to x2APIC
* everything runs in ring 0 (the GDT has user segments, and LTR,
  frame editing and the U bit in your own page tables are the path to ring 3)
* the kernel and its built-in programs boot from a hard disk and can take up
  to 16 MB together (about 2.8 MB is used now: a 2.1 MB kernel + 0.7 MB of
  built-ins; `tests/bigboot.aa` boots a 12 MB one). Programs on the data disk
  can be up to about 12 MB.
* disks: ATA/IDE and SATA (AHCI, `lib/ahci.aa`), not NVMe, RAID mode, USB or CD-ROMs. A SATA disk is only
  used if a CATG64 file system is on it (`CATG64.py disk`), so a PC's own disks are left alone. Tested in QEMU,
  not on a real PC
* USB: keyboards and mice on an xHCI controller (USB 3, in PCs since about 2012), also behind hubs (`lib/usb.aa`);
  no USB disks or anything else, no older controllers by themselves, and it needs about 400 MB of RAM. Something
  plugged into a hub later is not noticed until the next start. Tested in QEMU and VirtualBox, not on a real PC
* it starts through a BIOS: a PC with UEFI needs its compatibility mode (CSM), which many made since 2020 no longer have
* the desktop runs up to seven programs at once, the shell one. The timer stops a program
  that only computes, but not the kernel's own long work (laying out a big page, assembling),
  and not a program on a stack of its own making. A program can't EXEC another one
* `https://` needs a server that takes X25519 or P-256 and ChaCha20-Poly1305 or
  AES-128-GCM, with an RSA, ECDSA P-256 or ECDSA P-384 certificate chain
  (nearly all do; P-521 and Ed25519 certificates, AES-256-only servers and
  servers that insist on P-384 or another key exchange don't work); the editor holds
  up to 15 MB
* the browser has no fixed bars, and leaves out what style sheets add before
  and after things (`::before`, `::after`); its JavaScript lacks some of the language and
  of what browsers offer, so many modern sites only partly work
* networking: one network card (Intel e1000), IPv4 only; one TCP connection
  at a time, except in the browser
* virtual PCs need AMD-V with nested paging (no Intel), have one processor, at most
  3 GB, no sound and no network, and there is room for two. A guest's disk is read
  while everyone else waits
* the emulator models the CPU, COM1, the PIC masks, a timer (`--timer`), a PCI
  host bridge, the VGA CRTC registers and one ATA disk. It has no keyboard IRQ
  and no network card: its console input arrives over COM1 from your terminal.
  Code loaded at run time (disk programs) is decoded from the template bytes.

## License

MIT, see [LICENSE.md](LICENSE.md). The root certificates in `lib/roots.aa`
are under the Mozilla Public License 2.0, and the console font keeps its
own terms (see [NOTICE.md](NOTICE.md)).
