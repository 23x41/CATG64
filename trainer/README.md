# CATG64 Trainer

An Android app for learning CATG64, from the DNA to the desktop, when you are
away from the computer.

CATG64 is a 64-bit operating system and compiler in which each of the 64 DNA
codons is also one of 64 opcodes. `AGT` is serine in a cell; in CATG64 it is
`DUP`, which copies the top of the stack. To know the system well you need some
biology, a stack language, x86-64 and how an OS works. The app teaches all four,
using the project's own code.

| Home | A question | Codon lab |
|---|---|---|
| ![Home screen](screenshots/home.png) | ![A stack question with its explanation](screenshots/quiz.png) | ![The sickle-cell mutation in the codon lab](screenshots/codon.png) |
| **Stack stepper** | **Look up** | **Boot timeline** |
| ![Factorial running one opcode at a time](screenshots/step.png) | ![The 64 opcodes](screenshots/look.png) | ![The boot process step by step](screenshots/boot.png) |

## Install

1. On the phone, download
   **[CATG64-Trainer.apk](https://github.com/23x41/CATG64/releases/download/trainer-v1.1/CATG64-Trainer.apk)**.
   The same file is in the [`APK/`](../APK) folder.
2. Open the download. Android asks once to allow installing apps from your
   browser: allow it.
3. Tap **Install**.

It needs Android 8.0 or newer and takes under 1 MB. It works offline and has no
ads, no account and no permissions, not even internet access. It is not on the
Play Store, so Android may warn that it does not know the developer.

## New to this? Start here

You don't need to know assembly or biology first.

1. **Labs, Codon lab.** Change a letter and watch the amino acid and the opcode
   change. This is the idea behind the whole project.
2. **Labs, Stack stepper.** Open *Square* and press **Step** until it ends.
3. **Study, Flashcards, Opcodes.** A few each day.
4. **Home, Start.** Ten mixed questions. Press **Show answer** whenever you don't
   know: that is how you learn it, and it comes back later.

## What you study

890 questions in seven tracks. There are no difficulty levels.

| Track | Questions | About |
|---|---:|---|
| AA Language | 134 | `.aa` source, thinking in stacks, labels, macros |
| 64 Opcodes | 206 | symbols, codons, stack effects, machine code |
| Compiler | 65 | `CATG64.py`, from tokens to a disk image to DNA |
| Assembly | 104 | x86-64, the opcode templates, `runtime.asm` |
| System | 48 | interrupts, paging, CPU tables, switching tasks, more cores, drivers |
| CATG64 OS | 51 | disk, programs, windows, network, TLS, sound, the browser |
| Biology | 282 | codons, amino acids, mutations, genes, CRISPR, gels, family trees |

Questions come in five forms: multiple choice, type the answer, put the steps in
order, find the bug, and explain it in your own words.

### After each answer

Every question has an explanation. Depending on the question you also get:

- **In plain words**: the idea without jargon.
- **Technically**: the exact details.
- **Step by step**: the stack after every opcode.
- **Example**: code, numbers or a real case.
- **Where to find it**: the file and line in this repository.
- **Run it step by step**: opens the program in the stepper.

You can bookmark a question or write a note on it.

## Ways to study

| Mode | What it does |
|---|---|
| Mixed | Reviews first, then new questions from every track |
| Reviews | Only what is due today |
| Weak spots | Questions you have missed and don't know well yet |
| By track or by kind | For example only the compiler, or only bug hunts |
| Flashcards | Opcodes, amino acids, macros and the glossary |
| Exam | 10, 20 or 40 questions, 45 seconds each, answers at the end |
| Codon sprint | One minute: codon to opcode, or codon to amino acid |

**How reviews work.** Each time you get a question right, it waits longer before
it returns: 1, 2, 4, 8, 16, 35, then 90 days. A question you miss returns a few
questions later, and is due again the same day.

## Labs

- **Stack stepper**: write `.aa` code, or open one of seven examples, and run it
  one opcode at a time, forwards and back. It shows both stacks, the output and
  the x86 instructions just executed.
- **Codon lab**: change any letter of a codon. See the new amino acid, the new
  opcode, the kind of mutation, and all nine codons one letter away.
- **DNA reader**: paste DNA and read it in all six frames, as protein and as
  opcodes. Includes normal and sickle-cell beta-globin.
- **Boot timeline**: 17 steps from power-on to the `catg>` prompt.
- **Code reader**: 22 pieces of the real source with notes on the lines, from
  printing a number to the page tables and the task switch.
- **Memory map**: 19 regions, what each is for and how big it is.
- **Number lab**: any number in hex, binary, signed, as bytes in memory and as
  the codons that store it.

## Look up

Search everything from one box, or browse the 64 opcodes (meaning, stack effect,
x86, bytes, example, tips), the amino acids, the 192 genes on the CATG64 disk,
the macros and a 91-term glossary.

## Progress and backup

The Progress tab shows your streak, the last 16 weeks, how well you know each
track, exam results, bookmarks and notes.

Progress is stored only on the phone, and **uninstalling the app deletes it**.
Use **Progress, Backup, Save to a file** first; **Restore** reads the file back,
also on another phone. Installing a newer version over the old one keeps it.

## Limits

- Opcodes that need real hardware (ports, interrupts, CPU registers and tables,
  task switching) stop the stepper with a message. Run those in the OS.
- The stepper runs a library routine such as `PUTN` as a single step.
- The stepper needs a reasonably recent *Android System WebView*, which the Play
  Store updates.
- Version 1.1 was tested on an Android 14 emulator, not yet on many real phones.
  If something is wrong, open an issue with the phone and Android version.
- The biology is for learning, not medical advice.

## Build it yourself

You need Python 3, a JDK, node, and the Android SDK with
`platforms;android-34` and any build-tools. There is no Gradle.

```sh
python3 trainer/build.py      # makes APK/CATG64-Trainer.apk
python3 trainer/test.py       # the stepper against CATG64.py's emulator
```

Open `trainer/web/index.html` in a browser to try the app without a phone (run
the build, or `trainer/data.py`, once first).

The first build makes a signing key in `~/.android/`. Android only installs an
update over an app signed with the same key, so a version you build yourself
cannot replace the downloaded one: uninstall that first, after a backup.

| Path | What it is |
|---|---|
| `content/` | the questions, puzzles, code notes and glossary |
| `data.py` | checks the content and writes `web/data.js` |
| `web/app.js` | quizzes, reviews, exams, look-up, progress |
| `web/labs.js` | the labs |
| `web/emu.js` | the assembler and one-step-at-a-time machine |
| `android/` | the small Java shell around the page |
| `build.py`, `test.py` | build the APK; test the stepper |

### Adding a question

Add it to a file in `content/` with the helpers in `content/dsl.py`, copying one
that is already there, then build.

`data.py` takes the opcodes, codons and machine code from the project itself. It
looks up the source reference of each question that has one and runs the example
programs on CATG64's emulator. If one no longer matches, the build stops, so the
app does not drift from the code.

## License

MIT, like the rest of CATG64: see [LICENSE.md](../LICENSE.md) and
[NOTICE.md](../NOTICE.md).
