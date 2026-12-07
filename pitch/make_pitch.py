# PITCH.pdf, the demo's pitch: four pages, not too technical (bin/pitch; python3 -I pitch/make_pitch.py OUT). Stdlib Python
# only: pitch/pdfmini.py writes the PDF with the standard fonts. Its figures are from the judged records (README.md's table,
# results/, ref/) and G5's j2g log (59,000 classes and 296,000 methods reached), December 2026: edit them here, never in the PDF.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdfmini import Doc, para, width, wrap
OUT = sys.argv[1] if len(sys.argv) > 1 else 'PITCH.pdf'
NAVY, TEAL, TEAL_L, INK, GREY, MUTE, PALE, AMBER, AMBER_P, TEAL_P = (
    '#14213D', '#0E7C7B', '#7FD1C7', '#1F2937', '#4B5563', '#6B7280', '#F1F4F8', '#B45309', '#FEF6E7', '#E8F5F3')
W, H, L, R = 595.28, 841.89, 50, 545.28
CW = R - L
doc = Doc(W, H, title='Ghidra, without the JVM: the Arbace Ghidra demo', author='The Arbace authors', date='20261207')

def footer(pg, n):
    pg.line(L, 40, R, 40, '#D1D5DB', 0.5)
    pg.text(L, 27, 'github.com/arbace/ghidra-demo', 'B', 8, TEAL); pg.link(L, 24, 125, 11, 'https://github.com/arbace/ghidra-demo')
    pg.text(R, 27, 'Ghidra, without the JVM  ·  %d / 4' % n, 'R', 8, MUTE, align='right')

def heading(pg, y, s, c=NAVY):
    pg.rect(L, y - 2, 4, 15, TEAL)
    pg.text(L + 12, y, s, 'B', 14, c)
    return y - 22

# ---------------- page 1 ----------------
pg = doc.page()
pg.rect(0, H - 250, W, 250, NAVY)
pg.text(L, H - 52, 'ARBACE  ·  GHIDRA DEMO  ·  DECEMBER 2026', 'B', 8.5, TEAL_L, spacing=1.6)
pg.text(L, H - 100, 'Ghidra, without the JVM', 'B', 34, '#FFFFFF')
y = para(pg, L, H - 134, "The NSA's open-source reverse-engineering suite, translated from Java into a single Go program, "
         'and proven, file by file, to give the same answers as on Java.', CW - 30, 14.5, 20, '#D6DEEA')
pg.text(L, H - 212, 'Open source (EPL 1.0)  ·  github.com/arbace/ghidra-demo  ·  built with Arbace, github.com/arbace/arbace',
        'R', 8.5, '#A9B6CA')
hl = 'Open source (EPL 1.0)  ·  github.com/arbace/ghidra-demo  ·  built with Arbace, github.com/arbace/arbace'
for u in ('github.com/arbace/ghidra-demo', 'github.com/arbace/arbace'):
    k = hl.rindex(u) if u.endswith('arbace/arbace') else hl.index(u)
    pg.link(L + width(hl[:k], 'R', 8.5), H - 215, width(u, 'R', 8.5), 12, 'https://' + u)

cards = [('59,000', 'Java classes compiled into one Go program'), ('5 of 5', 'milestones judged byte for byte against Java'),
         ('0', 'unexplained differences in the judged results'), ('2–3×', 'faster start to finish on the judged runs*')]
gap = 12; cw = (CW - 3 * gap) / 4; top = H - 278; ch = 84
for i, (big, lab) in enumerate(cards):
    x = L + i * (cw + gap)
    pg.rect(x, top - ch, cw, ch, PALE, 6)
    pg.rect(x, top - 3, cw, 3, TEAL)
    pg.text(x + 12, top - 36, big, 'B', 25, NAVY)
    para(pg, x + 12, top - 54, lab, cw - 22, 8.6, 11, GREY)

y = top - ch - 34
y = heading(pg, y, 'The idea')
y = para(pg, L, y, "**Ghidra** is the software reverse-engineering suite that the NSA's Research Directorate released as open source. "
         'Security analysts use it to take apart compiled programs, malware and firmware, and to turn machine code back into readable '
         'C. It is written in Java, so it runs wherever a Java Virtual Machine is installed, and nowhere else.', CW, 10.5, 15.2, INK)
y -= 6
y = para(pg, L, y, '**Arbace** is an open-source toolkit that reads Java source code and translates it into Go; Go\'s compiler then '
         'builds one self-contained program. For this demo we pointed Arbace at Ghidra 12.2, **its code used exactly as released** '
         'and fetched by its checksum, and built Ghidra\'s headless analyzer and decompiler as a single Linux executable: no Java installed, no '
         'class path, no warm-up. It is not a model rewriting Ghidra file by file: Arbace translates by rules, the same way every '
         'time, and the thinking goes into improving those rules (page 2).', CW, 10.5, 15.2, INK)
y -= 16
y = heading(pg, y, 'What "proven" means')
y = para(pg, L, y, 'We first run Ghidra on Java itself and record every output. Then we run the translated program on the same '
         'inputs, and a judge compares the two **byte for byte**. A pass only counts if the same judge also catches deliberate '
         'sabotage: outputs swapped between inputs, a tampered file, a copy of the program with a bug planted in it.', CW, 10.5, 15.2, INK)
y -= 14
res = ('**The result:** every milestone, from compiling Ghidra\'s processor descriptions to decompiling whole '
       'programs back to C, gives the same results on Go as on Java, byte for byte, apart from four files whose tiny differences are '
       'explained. Ghidra\'s own unit tests pass the same way: **1,247 of 1,247**.')
n = len(wrap(res, CW - 28, 10.5))
pg.rect(L, y - 12 - (n - 1) * 15 - 14, CW, (n - 1) * 15 + 34, TEAL_P, 6)
para(pg, L + 14, y - 8, res, CW - 28, 10.5, 15, '#134E4A')
para(pg, L, 58, '* Wall time per program, start to finish, on the six small judged programs, where Java\'s start-up weighs most: '
     '3.7 s against 11.4 s for the analysis, 4.5 s against 8.7 s with decompilation. Not a throughput benchmark.', CW, 7.5, 10, MUTE)
footer(pg, 1)

# ---------------- page 2: Arbace and a thinking model ----------------
pg = doc.page()
y = H - 70
y = heading(pg, y, 'Why Arbace, and not a thinking model on its own?')
y = para(pg, L, y, 'A capable language model can translate a Java file into Go, often a good one. Translating a whole '
         'application of 59,000 classes so that it behaves exactly the same, and keeps doing so release after release, is another '
         'problem. Here is how the two approaches compare on Ghidra.', CW, 10.5, 15.2, INK) - 8
cols3 = [(L, 84, ''), (L + 84, 205, 'A thinking model on its own'), (L + 289, CW - 289, 'Arbace')]
rows3 = [('Scale', '296,000 methods in 59,000 classes: far more than a model can hold at once. Files are translated piece by '
          'piece, and consistency across them is left to chance.',
          'Analyses the whole program at once (what is reachable, what overrides what, which classes start up when) and '
          'translates all of it mechanically.'),
         ('Faithfulness', 'Writes plausible, idiomatic Go that drifts on Java\'s fine print: integer overflow, string hashing, '
          'floating-point rounding, initialization order, the exact behaviour of Java\'s libraries.',
          'Keeps Java\'s semantics and brings Java\'s own standard library along, translated from the JDK\'s sources, so the '
          'program behaves the same, **byte for byte**.'),
         ('Repeatability', 'Two runs, two different ports. A fix is a hand edit to one file of one program.',
          'Same input, same output, every time. A fix goes into the translator **once and serves every program**.'),
         ('Upgrades', 'The port is a fork: each new Ghidra release means porting again, or merging by hand.',
          'Ghidra is never forked: a new release goes through the same pipeline, and only what is new needs attention.'),
         ('Proof', 'You invent your own checks, and people review hundreds of thousands of generated methods by eye.',
          'References, judges and negative controls come with it. People review the translator\'s rules, not its output.'),
         ('Cost', 'Tokens for every line, on every attempt.', 'Machine hours (2–2.5 hours a build); model time only for real gaps.')]
hh = 24
pg.rect(L + 84, y - hh + 7, 205, hh, AMBER_P, 3); pg.rect(L + 289, y - hh + 7, CW - 289, hh, NAVY, 3)
pg.text(L + 94, y - 8, cols3[1][2], 'B', 10, AMBER); pg.text(L + 299, y - 8, cols3[2][2], 'B', 10, '#FFFFFF')
y -= hh - 7
for i, (k, a, b) in enumerate(rows3):
    la = wrap(a, cols3[1][1] - 20, 9.4); lb = wrap(b, cols3[2][1] - 20, 9.4)
    rh = max(len(la), len(lb)) * 12.8 + 14
    pg.rect(L + 289, y - rh, CW - 289, rh, TEAL_P)
    pg.text(L + 2, y - 16, k, 'B', 10, NAVY)
    para(pg, cols3[1][0] + 10, y - 16, a, cols3[1][1] - 20, 9.4, 12.8, GREY)
    para(pg, cols3[2][0] + 10, y - 16, b, cols3[2][1] - 20, 9.4, 12.8, INK, bold_c='#0B5E5D')
    y -= rh
    pg.line(L, y, R, y, '#E5E7EB', 0.6)
y -= 30
y = heading(pg, y, 'Models still matter: Arbace puts them where they pay')
t1 = ('Arbace\'s own development uses language models, aimed at the translator instead of the application. '
      'A model studies a failing judge, finds the general cause, and fixes it once in Arbace, with a test; every Java program '
      'gains, and the judges confirm nothing else moved.')
t2 = ('**In this demo:** one such fix, to the order in which Java prepares a class\'s parents, brought back '
      '17 missing analyzers and loaders in a single step, for Ghidra and for any other program built the same way.')
n = len(wrap(t1, CW - 32, 10.5)) + len(wrap(t2, CW - 32, 10.5))
pg.rect(L, y - n * 15.2 - 14, CW, n * 15.2 + 22, TEAL_P, 6)
y = para(pg, L + 16, y - 8, t1, CW - 32, 10.5, 15.2, '#134E4A')
y = para(pg, L + 16, y - 4, t2, CW - 32, 10.5, 15.2, '#134E4A', bold_c='#0B5E5D')
pg.text(W / 2, 118, 'A model can write a port. Arbace delivers a proven one.', 'B', 16, NAVY, align='center')
pg.text(W / 2, 98, 'When Ghidra releases again, the same pipeline runs again.', 'R', 11, GREY, align='center')
footer(pg, 2)

# ---------------- page 3 ----------------
pg = doc.page()
y = H - 70
y = heading(pg, y, 'What has been proven')
y = para(pg, L, y, 'Five milestones, each a real piece of Ghidra built by Arbace and run on Go, each judged against Java\'s own run.',
         CW, 10.5, 15, GREY) - 6
cols = [(L, 106, 'Milestone'), (L + 106, 216, 'What Ghidra does'), (L + 322, CW - 322, 'Result on Go')]
rows = [('G1', 'Foundations', 'Compiles 150 processor descriptions into the files its disassembler loads; runs its grammar tool and '
         '377 of its unit tests.', '**148 of 150** files identical; 2 differ in the last bit of one logarithm (explained). '
         '**377 of 377** tests as on Java.'),
        ('G2', 'Database and framework', 'Runs 870 unit tests of Ghidra\'s database and core framework, with the full '
         'application started.', '**870 of 870** tests as on Java (77 compared by result alone: their printed output varies on Java too).'),
        ('G3', 'Disassembly', 'Turns the machine code of 88 object files and programs, x86-64 and ARM64, into instructions and '
         'Ghidra\'s p-code.', '**88 of 88** identical.'),
        ('G4', 'Analysis', 'Imports 6 Linux programs, runs the full auto-analysis, saves and reopens the project, and exports all '
         'it found: functions, references, symbols, data types.', '**6 of 6** identical, also after reopening.'),
        ('G5', 'Decompiler', 'Decompiles every function of the same 6 programs back to C.', '**6 of 6** identical C, also after '
         'reopening.')]
hh = 22
pg.rect(L, y - hh + 6, CW, hh, NAVY, 3)
for x, w, t in cols: pg.text(x + 10, y - 9, t, 'B', 9.5, '#FFFFFF')
y -= hh - 6
for i, (g, name, what, res) in enumerate(rows):
    lw = wrap(what, cols[1][1] - 20, 9.5); lr = wrap(res, cols[2][1] - 20, 9.5)
    n = max(len(lw), len(lr), 2); rh = n * 13 + 14
    if i % 2: pg.rect(L, y - rh, CW, rh, PALE)
    pg.text(cols[0][0] + 10, y - 17, g, 'B', 15, TEAL)
    pg.text(cols[0][0] + 38, y - 16, name.split(' ')[0], 'B', 9, NAVY)
    if ' ' in name: pg.text(cols[0][0] + 38, y - 28, ' '.join(name.split(' ')[1:]), 'B', 9, NAVY)
    para(pg, cols[1][0] + 10, y - 16, what, cols[1][1] - 20, 9.5, 13, INK)
    para(pg, cols[2][0] + 10, y - 16, res, cols[2][1] - 20, 9.5, 13, INK, bold_c='#0B5E5D')
    y -= rh
pg.line(L, y, R, y, '#D1D5DB', 0.6)
y -= 34
y = heading(pg, y, 'How we keep ourselves honest')
items = ['**Automatic, byte for byte.** Every comparison is a script in the public repository; nothing is judged by eye.',
         '**Judges that must fail on purpose.** Swapped pairs, tampered files and planted bugs are rejected every time; a judge '
         'that let one through would itself fail.',
         '**Java held still.** Java was run under a dozen variations to show its own answers are stable, so a difference can '
         'only come from the translation.',
         '**Every difference written down.** Four files in the whole demo differ, each with its cause recorded and shown not to be '
         'a translation fault: two in the last bit of a logarithm, two in the order of an unordered set.']
for it in items:
    pg.rect(L + 2, y + 2.5, 4.5, 4.5, TEAL, 1)
    y = para(pg, L + 16, y, it, CW - 16, 10.2, 14.4, INK) - 5
y -= 18
y = heading(pg, y, 'General machinery, not a Ghidra port')
y = para(pg, L, y, 'Nothing in Arbace knows about Ghidra. A fix the demo needed went into Arbace only if it would serve any other '
         'large Java program unchanged, and it is tested by Arbace\'s own fixtures. Ghidra\'s code is used exactly as released; everything '
         'specific to it (pins, build plans, launchers, Java\'s reference runs and the judges) lives in the demo repository. '
         'The same toolkit that translated Ghidra is ready for the next large Java application.', CW, 10.5, 15.2, INK)
y -= 22
nums = [('59,000', 'Java classes in the Go program: Ghidra\'s, its libraries\' and Java\'s own'), ('296,000', 'methods translated'),
        ('1,247', 'of Ghidra\'s unit tests passing as on Java'), ('6,995', 'compiled class files identical to the official Java compiler\'s')]
gap = 12; cw4 = (CW - 3 * gap) / 4; ch4 = 64
for i, (big, lab) in enumerate(nums):
    x = L + i * (cw4 + gap)
    pg.rect(x, y - ch4, cw4, ch4, PALE, 6)
    pg.text(x + 11, y - 24, big, 'B', 17, TEAL)
    para(pg, x + 11, y - 39, lab, cw4 - 20, 8, 10, GREY)
footer(pg, 3)

# ---------------- page 4 ----------------
pg = doc.page()
y = H - 70
cw2 = (CW - 22) / 2; xa, xb = L, L + cw2 + 22
pros = ['**One file, no Java.** A self-contained Linux executable: nothing to install, no class path, no Java version to match.',
        '**The same answers.** Byte for byte what Ghidra gives on Java, checked automatically on every milestone.',
        '**Quick to start.** The judged analyses finish 2–3× sooner from start to finish (page 1): no JVM start-up, no warm-up.',
        '**Auditable.** Ghidra is fetched by checksum and never forked; every step is scripted and recorded, and anyone can '
        're-check the claims in ten minutes.',
        '**A path into Go.** Ghidra\'s analysis becomes Go code: a route to building it into Go tools, services and pipelines '
        'where a Java runtime is unwelcome.',
        '**Fixes that compound.** Each gap fixed in Arbace is fixed for every Java program, with a test; nothing is a '
        'one-off patch.']
cons = ['**Heavy builds.** One translation and compilation takes 2–2.5 hours and about 30 GB of memory; rebuilding the whole '
        'demo takes about a day on a 64 GB machine.',
        '**A large binary.** About 1.5 GB: everything reachable is compiled in, not yet trimmed.',
        '**More memory at run time.** About 1 GB, against Java\'s 0.4 GB on the judged runs.',
        '**Headless only.** The analyzer, disassembler and decompiler, through the demo\'s own launcher: no graphical interface, no plug-in scripting, and a few '
        'decompiler-dependent analyzers left out.',
        '**A small test set.** Six small programs for full analysis and decompilation, 88 for disassembly; large real-world '
        'binaries come next.',
        '**Linux on x86-64 only, so far.** ARM64 should follow (Arbace builds for it) but is not yet proven.',
        '**The decompiler engine is still C++,** as in Ghidra itself: built from Ghidra\'s sources and run the way Ghidra runs it.',
        '**A few untranslated corners.** A few dozen classes the translator cannot handle yet are placeholders; none affects the '
        'judged results, and reaching one raises an error.']
def column(x, y, title, items, c, bg):
    pg.rect(x, y - 8, cw2, 26, bg, 4); pg.text(x + 12, y + 1, title, 'B', 12, c)
    y -= 30
    for it in items:
        pg.rect(x + 3, y + 2.5, 4.5, 4.5, c, 1)
        y = para(pg, x + 16, y, it, cw2 - 18, 9.4, 13.1, INK, bold_c=c) - 6
    return y
ya = column(xa, y, 'What you get', pros, TEAL, TEAL_P)
yb = column(xb, y, 'What to know today', cons, AMBER, AMBER_P)
y = min(ya, yb) - 16
y = heading(pg, y, 'What comes next')
nxt = [('This week', 'The Arbace changes behind every milestone reach Arbace\'s main branch, and the judges run again on that exact commit.'),
       ('Next', 'Larger, real-world binaries and more of Ghidra\'s analyzers; ARM64 on Linux and macOS.'),
       ('Then', 'Smaller executables and faster builds.')]
for k, v in nxt:
    pg.text(L, y, k, 'B', 10, TEAL)
    y = para(pg, L + 70, y, v, CW - 70, 10, 14, INK) - 4
y -= 14
bh = 120
pg.rect(L, y - bh, CW, bh + 8, NAVY, 6)
pg.text(L + 16, y - 12, 'Try it yourself', 'B', 13, '#FFFFFF')
pg.text(L + 16, y - 32, 'Check every claim from the records in about ten minutes, with no build and no Java:', 'R', 9.5, '#D6DEEA')
pg.rect(L + 16, y - 72, CW - 32, 32, '#0B1428', 4)
pg.text(L + 26, y - 53, 'git clone https://github.com/arbace/ghidra-demo', 'M', 9.5, TEAL_L)
pg.text(L + 26, y - 66, 'cd ghidra-demo && bin/demo check', 'M', 9.5, TEAL_L)
pg.link(L + 26 + 0.6 * 9.5 * 10, y - 56, 0.6 * 9.5 * 37, 12, 'https://github.com/arbace/ghidra-demo')
para(pg, L + 16, y - 88, 'Or rebuild everything from scratch on a fresh Alpine Linux machine (64 GB of memory, 150 GB of disk, '
     'about a day): **bin/demo all**. The README walks through all three levels, up to re-recording Java\'s side.',
     CW - 32, 9.5, 13, '#D6DEEA', bold_c='#FFFFFF')
para(pg, L, 72, 'Ghidra is open source under the Apache License 2.0, created and maintained by the NSA\'s Research Directorate, '
     'and used here unmodified. This demo is independent and is not affiliated with or endorsed by the NSA or the Ghidra project. '
     'Arbace and the demo are open source under the Eclipse Public License 1.0. Figures are from the demo\'s judged records, '
     'December 2026.', CW, 7.5, 10, MUTE)
footer(pg, 4)
doc.save(OUT)
