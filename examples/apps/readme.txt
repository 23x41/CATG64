CATG64 disk
===========
This text file lives on an ATA hard disk.  The kernel found the disk,
read the CATG64FS directory (sectors 0-7) and loaded this file with
its own PIO driver (lib/disk.aa) - no BIOS involved.

Programs on this disk (type ls):
  hello              arguments and stack of a loaded program
  primes N           sieve of Eratosthenes up to N
  calc EXPR          integer arithmetic: calc 2+3*(10-4)
  tune               a minuet, on the sound card
  music NAME         a song in the background: replication, drift, transcription
  piano [FILE]       play the keyboard as a piano, record it, save the tune as DNA
  wav FILE.wav       play a sound file and see it: wav songs/bells.wav
  scope              bars and a scope of whatever is playing
  tracker [FILE]     a music editor: patterns, instruments, mouse; a song is saved as DNA
  dnasong FILE       play a file: every codon is a different sound
  dnasong FILE drums blues     in a style and a scale
  dnasong FILE1 FILE2          two genes as a duet: hear where they differ
  badge FILE         a file's own icon and jingle; badge FOLDER shows all of them
  date               the CMOS clock, as a date (date EPOCH formats one)
  guess              guess the number
  orbit              Collatz orbit (the GATC64 example, unchanged)
  fault              an exception ends the program, not the OS

Games (ls games, and games/readme.txt):
  games/tictactoe    3x3, and it cannot be beaten
  games/reversi      flipping discs, 8x8, three moves ahead
  games/nim          three heaps, played by the nim-sum
  games/codon        ten questions on the 64 codons
  games/protein      read DNA back as protein
  games/mutate       one base to the amino acid named
  games/snake        arrows or WASD, p pauses, q leaves
  games/maze         a fresh maze; find the way out
  games/mandel       the Mandelbrot set, in fixed point
  games/hangman      a word out of this machine
  games/bulls        bulls and cows, ten guesses
  games/dice         push your luck to 100

DNA (try the genes in /dna: ls dna/small):
  gc FILE            length, A C G T and GC content
  orf FILE [MIN [SHOW]]  open reading frames of MIN+ amino acids (50), longest first
  translate FILE [FRAME] the protein in frame 1 2 3, or -1 -2 -3 on the other strand
  codonuse FILE [N]  the 64 codons of the longest gene (or the Nth), and how often each comes
  kmers FILE [K [SHOW]]  the most common runs of K bases (3), and how far from chance
  strand FILE [BASE]  the double helix itself, in 3-D (needs a graphics screen)
  garden FILE        every gene grows a plant; M changes a base, D deletes one
  creatures FILE [FILE2]  a gene as an animal; two of them have children, S saves one
  landscape FILE     a genome as an island to fly over: GC is height, genes are cities
  ribosome FILE      a gene being translated in 3-D, a bead and a note for each amino acid
  fold FILE [BASE [HOW MANY]]  an RNA folds by its base pairs; key 2: a protein puzzle
  family [FOLDER [WORD,WORD...]]  a family tree of the animals in /dna/large, from their DNA
  vault FILE [OUT.fa]   keep any file as DNA, with error correction; vault OUT.fa reads it
  secret FILE [NEWFILE TEXT]  hide a message in a gene, its protein stays the same; read it
  gel FILE           cut DNA with EcoRI and BamHI, and run the pieces on a gel
  oracle FILE [story]  a poem, or a story: every codon of the gene chooses a word
  phage [DROP]       you are a virus: land on a cell, inject, and get away
                     before it bursts (3-D, needs a graphics screen)
  racer [FILE]       a race through a double helix made of a gene, with music from its bases
  battle [FOLDER]    genes fight: silk is armour, conotoxin is poison
  crispr [JOB]       a CRISPR surgeon: find the guide, cut, and mend the gene (1 to 4)
  codonfall [FILE]   falling bases: finish a codon and its opcode runs on a little stack
  arcade [FILE]      three games on one sprite library: 1 wall  2 rocks  3 climb
                     (both keep their best scores on the disk: see scores, below)
  tank [FILE]        genomes that copy themselves, with mistakes, in a soup too small
  war [A B]          the core war: two genomes fight in one memory (dwarf gemini mice scanner)
  breeder [GOAL]     evolve a program towards a goal: number, count, shape, tune
  epidemic [N]       a virus spreads and mutates on a map, and its strains form a tree
  world              pick DNA for a creature, a landscape and a garden, and walk about in it
                     (or: world human-insulin ebola-virus arabidopsis-leafy cat-agouti)
  lens FILE [FILE2]  a fractal, a walk, a dot plot and stained glass: keys 1 2 3 4
  settings           colours, wallpaper, volume, clock, start-up program, screensaver
                     (kept in /catg.cfg; the desktop reads it when a window closes)
  scores [NAME]      the best scores every game keeps; scores clear NAME empties one
  files [FOLDER]     look through the disk: copy, move, rename, make and take away,
                     with pictures and DNA shown in a panel (needs a graphics screen)
  ncbi [NAME]        find a gene or a virus at NCBI, save its DNA in /dna/ncbi and open
                     it in 26 programs: ncbi insulin, ncbi LEP mouse, ncbi zika virus, ncbi NM_000207
                     (needs the internet and a graphics screen; F1 is help)
  sheet [FILE [DIR]] a spreadsheet of whole numbers: = starts a formula, with
                     SUM AVG MIN MAX COUNT over ranges; Ctrl+D fills it from a
                     folder of DNA (bases, GC and the four counts, a gene a row)
  notes [YEAR MONTH] a month at a time, with a note on any day; they are kept in
                     /notes.txt, a line to a day, in the order the days come
  view [FILE|FOLDER] look at a picture, full screen: PNG, GIF and JPEG, fitted or
                     one to one, with N and P for the others beside it
  e.g.  orf dna/small/human-beta-globin.fa   then   translate dna/small/human-beta-globin.fa 3

Type a program's name to run it, or: run NAME ARGS
