Games on the CATG64 disk
========================
  snake              arrows or WASD, p pauses, q leaves

Type a name to play, or cd games first.

What a game needs from the kernel, and where it comes from (API_TABLE,
the table of kernel routines lib/disk.aa publishes for programs):

  EVENT            one key or mouse event, or -1 if none is waiting.
                   GETC and POLLC are no good for a game: they read
                   __KBHOOK, which the terminal fills with characters
                   only, so an arrow key never arrives.  EVENT is the
                   terminal's own queue - arrows are 1001 up, 1002
                   down, 1003 right, 1004 left, and the mouse is 2000
                   and up, with the column and row packed above the
                   code.
  COLS ROWS        the screen in characters, so a board can fit it
  __TICKS __HZ     the timer counter the kernel keeps, 100 a second:
                   the clock a game moves on.  WAIT (hlt) between
                   steps hands the CPU back until the next tick.

The screen is an xterm (lib/term.aa): the alternate screen (\e[?1049h)
keeps the shell's text safe while you play, \e[?25l hides the cursor,
and \e[48;5;Nm picks one of 256 background colours.  Put all three
back when you leave.
