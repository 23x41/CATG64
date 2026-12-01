CATG64 disk
===========
This text file lives on an ATA hard disk.  The kernel found the disk,
read the CATG64FS directory (sectors 0-7) and loaded this file with
its own PIO driver (lib/disk.aa) - no BIOS involved.

Programs on this disk (type ls):
  hello              arguments and stack of a loaded program
  primes N           sieve of Eratosthenes up to N
  guess              guess the number
  orbit              Collatz orbit (the GATC64 example, unchanged)
  fault              an exception ends the program, not the OS

Type a program's name to run it, or: run NAME ARGS
