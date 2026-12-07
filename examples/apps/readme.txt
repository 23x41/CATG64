CATG64 disk
===========
This text file lives on an ATA hard disk.  The kernel found the disk,
read the CATG64FS directory (sectors 0-7) and loaded this file with
its own PIO driver (lib/disk.aa) - no BIOS involved.

Programs on this disk (type ls):
  hello              arguments and stack of a loaded program
  primes N           sieve of Eratosthenes up to N
  calc EXPR          integer arithmetic: calc 2+3*(10-4)
  date               the CMOS clock, as a date (date EPOCH formats one)
  guess              guess the number
  orbit              Collatz orbit (the GATC64 example, unchanged)
  fault              an exception ends the program, not the OS

Games (ls games):
  games/snake        arrows or WASD, p pauses, q leaves

DNA (try the genes in /dna: ls dna/small):
  gc FILE            length, A C G T and GC content
  orf FILE [MIN [SHOW]]  open reading frames of MIN+ amino acids (50), longest first
  translate FILE [FRAME] the protein in frame 1 2 3, or -1 -2 -3 on the other strand
  e.g.  orf dna/small/human-beta-globin.fa   then   translate dna/small/human-beta-globin.fa 3

Type a program's name to run it, or: run NAME ARGS
