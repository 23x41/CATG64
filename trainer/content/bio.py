from .dsl import q, t, order, explain
N = "tools/genenotes.py|"; B = "playground/bio.js|"; R = "README.md|"; C = "CATG64.py|"

q("bio", "What are the four bases of DNA?",
  "Adenine, cytosine, guanine, thymine", ["Adenine, cytosine, guanine, uracil", "Alanine, cysteine, glycine, threonine", "Adenosine, choline, guanidine, thymidine"],
  "Four letters, A C G T, write every living thing's instructions.",
  "RNA uses uracil (U) in place of thymine. Alanine and friends are amino acids, and they share those one-letter codes, which is confusing.",
  "The compiler accepts RNA too: `strip_to_bases` turns U into T.", C + '.upper().replace("U", "T")')
q("bio", "Which bases pair with each other in DNA?",
  "A with T, and G with C", ["A with G, and C with T", "A with C, and G with T", "Any base with any other"],
  "Like jigsaw pieces: each fits only its partner.",
  "A-T has two hydrogen bonds and G-C three, so DNA rich in GC takes more heat to pull apart.",
  "ATGC pairs with TACG.", B + "const COMP = ")
q("bio", "Why are there exactly 64 codons?",
  "Three letters with four choices each: 4 x 4 x 4", ["There are 64 amino acids", "A chromosome has 64 genes", "It was chosen to match computers"],
  "Two letters give only 16 words, not enough for 20 amino acids. Three give 64, with room to spare.",
  "A codon holds 6 bits, 2 per base. That is why a 64-opcode machine maps onto codons one to one.",
  "In CATG64, AAA is 0 and TTT is 63.", C + "64 opcodes, one per codon")
q("bio", "64 codons but only 20 amino acids. What do the extra codons do?",
  "Most amino acids have several codons", ["They are never used", "They mark gene names", "They code for sugars"],
  "Several spellings for the same word.",
  "The code is *degenerate*: 61 codons make amino acids and 3 are stops. Leucine, serine and arginine have six each; methionine and tryptophan one.",
  "CATG64 has no synonyms: each codon is a different opcode.", B + "const STANDARD = ")
q("bio", "Which codon starts almost every protein, and what does it code for?",
  "ATG, methionine", ["TAA, nothing", "AAA, lysine", "TGG, tryptophan"],
  "Both \"begin here\" and a real building block.",
  "In eukaryotes the ribosome usually scans from the 5' end to the first good ATG. Bacteria also use GTG and TTG at times.",
  "In CATG64, ATG is START, a no-op, and every genome starts with it.", B + "Its codon ATG is the start codon")
q("bio", "Which are the three stop codons of the standard code?",
  "TAA, TAG, TGA", ["TAA, TTA, ATA", "TGA, TGG, TGT", "ATG, GTG, TTG"],
  "The full stops of the genetic language.",
  "Their nicknames are ochre (TAA), amber (TAG) and opal (TGA). No tRNA reads them; a release factor frees the protein.",
  "In CATG64: TAA = HALT, TAG = RET, TGA = WAIT. All three stop something.", R + "Stop codons: **TAA = HALT**")
q("bio", "What is transcription?",
  "Copying DNA into RNA", ["Turning RNA into protein", "Copying DNA into DNA", "Folding a protein"],
  "Writing out one recipe from the big cookbook, to take to the kitchen.",
  "RNA polymerase reads the template strand and builds RNA. *Translation* is the next step, at the ribosome. *Replication* copies all the DNA.",
  "T7's RNA polymerase makes the mRNA of vaccines in the factory.", N + '"phage-t7"')
q("bio", "What does a ribosome do?",
  "Reads mRNA three letters at a time and links amino acids", ["Copies DNA", "Produces energy", "Digests old proteins"],
  "The cook that reads the recipe and puts the pieces together.",
  "tRNAs bring the amino acids; each has an anticodon that pairs with a codon. Ribosomes are themselves mostly RNA.",
  "16S rRNA, in /dna/small, is part of the bacterial ribosome.", B + "the ribosome lets go and the protein is finished")
q("bio", "What is a *silent* mutation?",
  "The codon changes but the amino acid doesn't", ["A mutation nobody has found yet", "A lost gene", "A mutation that stops the protein"],
  "A different spelling of the same word.",
  "It's often in the third letter, where most of the code's spare room is. It can still matter a little, through splicing or speed of translation.",
  "GAA → GAG is glutamic acid both times.", B + '"silent": "the same amino acid')
q("bio", "What is a *missense* mutation?",
  "One amino acid is swapped for another", ["The protein is cut short", "Nothing changes", "The reading frame shifts"],
  "One wrong word in the recipe: sometimes harmless, sometimes ruinous.",
  "How bad it is depends on how different the new amino acid is and where it sits. BLOSUM62 scores how often such swaps occur in nature.",
  "Sickle-cell disease: GAG (Glu) → GTG (Val) in beta-globin.", N + '"human-beta-globin"')
q("bio", "What is a *nonsense* mutation?",
  "A codon turns into a stop, so the protein is cut short", ["A codon for the wrong amino acid", "Random letters in the DNA", "A doubled gene"],
  "A full stop in the middle of a sentence.",
  "The shortened protein rarely works, and cells often destroy such mRNAs (nonsense-mediated decay).",
  "TGG (Trp) → TGA (stop).", B + '"nonsense": "a stop codon')
q("bio", "Why is deleting one base usually worse than changing one?",
  "Every codon after it is read wrong", ["The DNA breaks in two", "Deletions can't be copied", "It changes the chromosome number"],
  "THE CAT ATE THE RAT, minus one letter: THC ATA TET HER AT. Everything after it is garbage.",
  "It is a *frameshift*. The new frame usually runs into a stop codon soon. Deleting three bases keeps the frame.",
  "Load beta-globin in the playground and use Insert or delete.", R + "a **frameshift**")
q("bio", "The most common cystic fibrosis mutation, ΔF508, deletes three bases. What does the protein lose?",
  "One amino acid, a phenylalanine", ["Everything after position 508", "Three amino acids", "Its start codon"],
  "Three letters are one whole word, so the rest still reads correctly.",
  "It's an in-frame deletion in CFTR. The protein misfolds and the cell destroys it before it gets to the membrane.",
  "F is phenylalanine's one-letter code, and Δ means deletion.", N + '"human-cftr"')
q("bio", "What is an open reading frame (ORF)?",
  "A stretch from a start codon to a stop codon with no stop in between", ["A gene switched on", "A gap in the DNA", "The first 100 bases of a gene"],
  "A sentence that begins with a capital and runs to the first full stop.",
  "In random DNA, 3 of 64 codons are stops, so long stretches without one are rare. A long ORF is a hint that it's a real gene.",
  "`orf dna/small/human-beta-globin.fa` finds one of 147 amino acids.", R + "open reading frames, longest first")
q("bio", "How many reading frames does double-stranded DNA have?",
  "Six", ["One", "Three", "Sixty-four"],
  "Begin at letter 1, 2 or 3, on either strand.",
  "Frames +1, +2, +3 and -1, -2, -3. The minus frames are read on the reverse complement.",
  "`translate FILE -2` reads the second minus frame.", R + "1, 2 or 3, or -1, -2, -3 on the other strand")
q("bio", "What is the reverse complement of `ATGC`?",
  "`GCAT`", ["`TACG`", "`CGTA`", "`ATGC`"],
  "Swap each letter for its partner, then read from the other end.",
  "The complement is TACG; the strands run in opposite directions, so it's read backwards as GCAT.",
  "`dnakit` has `revcomp`.", B + "function revcomp(seq)")
q("bio", "What does GC content tell you?",
  "What share of the bases are G or C", ["How many genes there are", "How old the DNA is", "The number of chromosomes"],
  "How much of the text is written in those two letters.",
  "It differs between species and along a genome. G-C pairs hold tighter, so it affects the melting temperature, which matters for PCR.",
  "`gc FILE` in CATG64 OS prints it.", R + "length, A C G T, GC content")
q("bio", "Why are some amino acids found mostly inside a folded protein?",
  "Their side chains avoid water", ["They are heavier", "They are made last", "They are positively charged"],
  "Like oil drops in soup, they huddle together.",
  "The hydrophobic effect drives folding: leucine, isoleucine, valine and phenylalanine pack into the core, while charged and polar ones face the water.",
  "Segments that cross a membrane are long hydrophobic stretches.", B + "oily side chains that avoid water")
q("bio", "Which amino acid forms disulfide bridges?",
  "Cysteine", ["Serine", "Lysine", "Glycine"],
  "Its sulfur atoms grab each other like press studs.",
  "Two cysteines are oxidised to form an S-S bond. Insulin has three, and they hold its two chains in shape.",
  "Perming hair breaks and re-forms these bridges in keratin.", B + 'C: ["Cysteine"')
q("bio", "Which amino acid breaks helices because it makes a rigid kink?",
  "Proline", ["Alanine", "Leucine", "Arginine"],
  "It's holding on to its own tail, so it can't bend with the rest.",
  "The side chain is bonded back to the backbone nitrogen, which leaves no hydrogen for the helix's hydrogen bond. Collagen, a different kind of helix, is full of it.",
  "Its codons are CCT, CCC, CCA and CCG.", B + 'P: ["Proline"')
q("bio", "What does *essential* mean for an amino acid?",
  "Your body can't make it, so you must eat it", ["It's in every protein", "It is the most important one", "Life began with it"],
  "Essential for your shopping list.",
  "For adult humans there are nine: His, Ile, Leu, Lys, Met, Phe, Thr, Trp and Val.",
  "Lysine is the one cereals are short of.", B + 'K: ["Lysine"')
q("bio", "Why do mitochondria need a different codon table?",
  "Their own genetic code reads a few codons differently", ["They have no DNA", "They use six bases", "They read DNA backwards"],
  "A village with its own dialect.",
  "In vertebrate mitochondria TGA is tryptophan and not a stop, ATA is methionine, and AGA and AGG are stops. The playground switches the table by itself for these genomes.",
  "Read human mtDNA with the standard code, and the proteins seem to stop too early.", B + "Vertebrate mitochondrial code")
q("bio", "What is an intron?",
  "A part of a gene that is cut out of the RNA before translation", ["A gene from a virus", "The first codon", "A protein's inner part"],
  "Scenes filmed but cut from the final movie.",
  "The spliceosome removes introns and joins the exons. Dystrophin's gene is 2.2 million bases, yet its mRNA is about 14,000.",
  "/dna/large has six human genes with their introns, to compare with their mRNAs.", N + '"human-dystrophin"')
q("bio", "How does HIV get into our chromosomes?",
  "It copies its RNA into DNA and inserts that", ["It splits the cell", "It is made of DNA already", "It swaps places with a chromosome"],
  "It writes itself into our cookbook.",
  "Reverse transcriptase makes the DNA copy and integrase inserts it. This reverse flow is what gives retroviruses their name.",
  "hiv-1.fa has 9,181 bases.", N + '"hiv-1"')
q("bio", "What is green fluorescent protein (GFP) used for?",
  "As a glowing tag, to see where a protein is in a living cell", ["To kill bacteria", "To copy DNA", "To store oxygen"],
  "A tiny lamp you can clip on to any protein.",
  "It comes from the jellyfish *Aequorea victoria* and needs no helper besides oxygen to become fluorescent. Nobel Prize in Chemistry 2008.",
  "DsRed, from a coral, is its red cousin.", N + '"jellyfish-gfp"')
q("bio", "What does PCR need Taq polymerase for?",
  "An enzyme that survives the heat used to separate the strands", ["To cut the DNA", "To colour the DNA", "To turn DNA into protein"],
  "Boil, cool, copy, thirty times over. You need a copier that doesn't melt.",
  "It comes from *Thermus aquaticus*, a hot-spring bacterium. Each cycle doubles the target, so 30 cycles give about a billion copies.",
  "2^30 is 1,073,741,824: check it with `1 30 < PUTN`.", R + "Taq and Pfu")
q("bio", "Why is a long run of the same base bad when ordering synthetic DNA?",
  "Synthesis and sequencing make mistakes on it", ["It's poisonous", "It can't form pairs", "It is patented"],
  "Try to say AAAAAAAAAAAA and count the A's.",
  "Vendors refuse runs past about ten. The compiler therefore stores runs of zero bytes as a `zero` item rather than as AAA AAA AAA...",
  "Eight zero bytes as plain data would be about 36 A's.", C + "Vendors refuse runs past about ten")
q("bio", "CATG64 gives each codon one opcode. What does this lose, compared with nature?",
  "Synonyms: every point mutation changes the program", ["The stop codons", "The start codon", "The reading frame"],
  "Nature has spare spellings that soften mistakes. Here every typo counts.",
  "In nature roughly a quarter of random single-base changes in codons are silent. Here none is. But whether the program's *result* changes depends on what the opcode does there.",
  "AAG → AAA: lysine either way in a cell, but ADD becomes LIT here.", C + "one codon per opcode with no synonyms")
t("bio", "Type the mRNA codon for the DNA codon ATG.", ["AUG"],
  "RNA writes U where DNA writes T.",
  "The mRNA has the same sequence as the coding strand, with U for T.",
  "TAA becomes UAA.", C + '.upper().replace("U", "T")')
t("bio", "Type the reverse complement of GATTACA.", ["TGTAATC"],
  "Partners first: CTAATGT. Then backwards: TGTAATC.",
  "Both strands are written 5' to 3' by convention, hence the reversal.",
  "Do it twice and you're back at GATTACA.", B + "function revcomp(seq)")
t("bio", "Translate ATG GCC TAA into one-letter amino acids (use * for stop).", ["MA*", "M A *"],
  "Start (M), alanine (A), stop.",
  "GCN, with any third letter, is alanine. ATG is the only codon for methionine.",
  "The ribosome doesn't add anything for the stop.", B + "function translate(seq")
t("bio", "How many bases code for a protein of 100 amino acids, stop codon included?", ["303"],
  "Three letters for each, and three for the stop.",
  "100*3 + 3 = 303. The real mRNA is longer, as it has untranslated ends (UTRs) on both sides.",
  "Beta-globin: 147 amino acids with the Met, 444 bases with the stop.", B + "function translate(seq")

order("bio", "Put the path from gene to protein in order.",
  ["DNA in the nucleus", "Transcription into pre-mRNA", "Splicing out the introns", "mRNA leaves the nucleus", "The ribosome translates codons", "The protein folds"],
  "Cookbook, copy the recipe, cut the notes, go to the kitchen, cook, arrange on the plate.",
  "That is how it goes in eukaryotes. Bacteria have no nucleus and few introns, and their ribosomes start while the RNA is still being made.",
  N + '"human-dystrophin"')
order("bio", "Put the steps of one PCR cycle in order.",
  ["Heat to separate the strands", "Cool so the primers bind", "Warm up so the polymerase copies"],
  "Open, attach, copy.",
  "About 95 °C, then 50 to 65 °C, then 72 °C. After n cycles there are up to 2^n copies.",
  R + "Taq and Pfu")

explain("bio", "Explain the sickle-cell mutation from DNA to symptom.",
  ["One base: GAG becomes GTG", "Glutamic acid becomes valine at position 6 of beta-globin", "An oily patch makes hemoglobin molecules stick together", "Red cells turn sickle-shaped and block vessels"],
  "In the beta-globin gene a single A becomes T, turning the codon GAG into GTG. The protein then has valine where glutamic acid should be, at position 6 (7 if you count the first Met). Glutamic acid is charged and likes water; valine is oily. That oily patch on the surface fits into a pocket of another hemoglobin, and without oxygen they chain up into stiff fibres. Red cells bend into sickles, block small vessels and break early. With one copy of the mutation people are mostly well and are partly protected from malaria, which is why it persists.",
  N + '"human-beta-globin"')
explain("bio", "Explain why the genetic code is called degenerate, and why that is useful.",
  ["Several codons for one amino acid", "Mostly the third letter varies", "So many point mutations are silent", "Similar codons often mean similar amino acids"],
  "Degenerate only means that there are several spellings for the same thing: 61 codons for 20 amino acids. The spare room is mostly in the third letter: GCT, GCC, GCA and GCG are all alanine. So many single-letter errors change nothing. Even when the amino acid does change, neighbouring codons tend to mean chemically similar ones, which softens the blow. CATG64 makes the opposite choice: 64 codons, 64 opcodes, no forgiveness.",
  B + "const STANDARD = ")
explain("bio", "Explain what happens when CATG64 runs human insulin as a program.",
  ["Reading starts after the first ATG", "Each codon becomes its opcode", "Unsafe opcodes are replaced, memory is sandboxed", "It runs to the end and leaves numbers on the stack", "It has nothing to do with the biological function"],
  "The compiler looks for the first ATG and reads three bases at a time. Each codon is looked up in the opcode table: AAG adds, CTG swaps, AAA pushes the value of the next codon. Jumps, stops and hardware access are replaced by harmless opcodes, memory addresses land in a 4 KB sandbox, and zeros are pushed if the stack would run empty. At the end it reports the number of codons and the stack depth. It tells you nothing about insulin itself: the cell reads those codons with another table.",
  C + "def gene_items(text)")
explain("bio", "Compare the cell and the CATG64 machine: what plays which part?",
  ["DNA = the stored program (disk image or .fa)", "Codon = opcode", "Ribosome = the CPU's fetch and execute", "Codon table = the template table", "Limits: cells have no jumps, proteins fold"],
  "DNA is the program in storage, and mRNA the working copy loaded for use. A codon is an instruction. The genetic code, which says what each codon means, is like the table from opcode to x86 template. The ribosome moves along and does what each codon says, like a CPU's fetch and execute loop. Start and stop codons work in both. The comparison breaks down too: a ribosome never jumps back or tests a condition, and its output is a chain that folds and then does the work, whereas a CPU works on data while it runs.",
  R + "64 codons → 64 opcodes → real x86-64 machine code")
