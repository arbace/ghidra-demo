# ghidra-demo

**[PITCH.pdf](PITCH.pdf)**: the demo in four pages, for readers who want the benefits and the limits without the details.

Ghidra 12.2, a large Java program, translated to Go by Arbace (https://github.com/arbace/arbace), and checked against the
JDK's own runs, byte for byte, with every difference either judged equal or kept in a recorded class.

- **The subject.** Ghidra 12.2: tag `Ghidra_12.2_build`, commit `8ca9077040cc43cd790babcfccf19475622a3e9a`, under the
  Apache License 2.0. It is pinned by its tarball (80,858,383 bytes, SHA-256 `ade4fd6e…f3c3`, the commit checked in the
  archive's pax header) and fetched, never forked or edited. No Ghidra source is committed here.
- **The translation.** Arbace reads Ghidra's Java (and its libraries') into Java forms, and its translator j2g turns them
  into Go. Go's toolchain then builds one static executable, which runs where the JDK ran. Nothing of the JDK runs in the Go
  build.
- **The proof.** The JDK's runs are recorded once (the references in `ref/`). The Go build's runs are recorded the same way
  (the results in `results/`). A judge per milestone compares the two, and each judge has negative controls: changed or
  crossed inputs it must reject. A difference passes only by a class written down with its reason, and only after it is shown
  not to be a translation fault.

## The rule

Only general machinery enters Arbace. A change goes into Arbace only if it would serve another large Java program unchanged,
and it is tested by Arbace's own fixtures. Everything specific to Ghidra stays here: the pins, the build plans, the
launchers and export code, the dependency patches (each with its reason), the JDK references, Arbace's results and the
judges. Results are reported here, not in Arbace's own records.

## The milestones

Each milestone is a Ghidra program built by Arbace and run on the Go build. Its plan is `plan/G*.md`, and the status page
is `plan/STATUS.md`. The judged results as of 2026-12-06:

| milestone | the program | judge | judged result |
|---|---|---|---|
| G1 | SleighCompile over the 150 specs Ghidra's build compiles | `bin/run-g1 judge` | 148 of 150 `.sla` byte for byte; 2 (ARM8_le, ARM8m_le) in class GJ2: equal to the JDK's run with its libm intrinsics off (`Math.log`'s last bit) |
| G1 | ANTLR 3.5.2's tool over SoftwareModeling's 10 grammars | `bin/antlr-g1 judge` | 28 of 30 files equal (the date masked); 2 in class GJ1: equal but for the order of identity-hashed sets |
| G1 | SoftwareModeling's 34 test classes | `bin/test-g1 judge` | 377 of 377 methods as on the JDK (result and stdout) |
| G1 | the read: 13 modules of SoftwareModeling's slice | `bin/read-g1`, `bin/compare-classes` | 4,893 of 4,893 files (both fronts); without javac 4,893 of 4,893 (21 fallbacks to javac's answer); 6,009 of 6,009 class files equal to the JDK's; the test program's 6,174 of 6,174 |
| G1 | Arbace's samples that G1 touches | Arbace's `bin/arbace-go --build-program --check` | 10 of 10 samples; the 2 controls fail |
| G2 | DB's and Generic's 97 test classes, with the Application | `bin/test-g2 judge` | 870 of 870 methods as on the JDK: 793 by result and stdout, 77 by result alone in class `:flaky-jdk` (`test/g2/divergences.edn`); 0 unclassed; the test sets' 986 of 986 class files equal to the JDK's |
| G3 | the disassembler and p-code (the demo's ArbaceSleighExport) over 88 objects and executables, x86-64 and AArch64 | `bin/run-g3 judge` | 88 of 88 exports byte for byte; both controls fail |
| G3 | Ghidra's x86-64 decode against Arbace's decoder from LLVM's tables | `bin/ref-g3 decode3` | 3,947 of 3,984 positions agree; the 37 others all classed (35 APX, 2 FWAIT) |
| G4 | the headless analyzer (import, auto-analysis, export) over 6 pinned ELFs | `bin/run-g4 judge` | **6 of 6 ELFs: the export, the reopened export and the meta byte for byte the JDK's**; the controls (crossed pairs, a tampered export, a seeded mutant) fail as they must (2026-12-07, Arbace `0ac6b392d`) |
| G5 | the decompiler over the same ELFs | `bin/run-g5 judge` | **6 of 6 ELFs: the export, the reopened export, the decompiled C, the reopened C and the meta byte for byte the JDK's**; the controls (crossed pairs, a tampered C line, the RET mutants) fail as they must (2026-12-07, Arbace `0ac6b392d`). The native decompiler's own tests: unittests 204 of 204, datatests 89 of 89 |

Each record names the Arbace commit that produced it. G1's are in Arbace's `main`. G2's (`be72842fb`), G3's (`ee76ba0f0`)
and G4's are on Arbace's development branch until it merges.

## The demonstration

Three levels, each a superset of the one before. `bin/demo` runs them (`make help` lists the same steps).

### Level 1: check the claims from the records

About 10 minutes with the reading; the checks themselves take seconds. No build, no network, no JDK.

```sh
git clone https://github.com/arbace/ghidra-demo && cd ghidra-demo
bin/demo check          # or: make check
```

It runs every milestone's judge over the committed records (`results/` against `ref/`), each with its negative controls,
and prints a table: one line a check, with its verdict and the judge's own line. Records without a judge of their own (the
read, job 1, the three-way decode, the native decompiler's tests) are summarized and held to their own totals. A judge that
needs the store's work (the JDK's second runs, the Go runs' outputs) runs when the store holds it, after Level 2 or 3, and
is listed "skipped" before. G4's and G5's judges say "not yet" until their records are committed.

### Level 2: reproduce from scratch

On a fresh Alpine Linux edge host on amd64 with about 64 GB of memory and 150 GB of free disk. The builds and runs take
about 18-24 hours serially by `bin/demo`'s per-step estimates. Each whole-program build (one j2g run, then Go's build) took
1.5-2.5 hours at a 24-28 GiB peak in G1-G3's recorded runs; Arbace's own javac tool is about as large; G4's and G5's builds
are estimates until their first runs. `bin/demo` prints each heavy step's expected time and peak memory before it starts, refuses to start one
under its memory and disk floors, and resumes where it stopped (each step's log and mark in the store's `demo/`).

1. **The host.** The packages of Arbace's `doc/ALPINE.md`, as its one `apk add` line, then `bin/alpine-env check` in
   Arbace's checkout.
2. **TamaGo's Go**, go1.27.1 (https://github.com/usbarmory/tamago-go), as `ARBACE_GOROOT`. Its `VERSION` and `src/` are
   pinned by Arbace's `seed/goroot.sha256`, and `bin/seed --build` refuses another.
3. **Arbace**, beside this clone as `../arbace`, or wherever `ARBACE` names it. `bin/demo arbace` clones it when it is
   absent (`DEMO_ARBACE_REF` checks out a given commit). It checks the seed (`bin/seed --check`), builds stage 0 from it
   (`bin/seed --build`) and the program base (`bin/arbace-go --build`), takes jdk26u's sources by their pin (`bin/jdk26u`),
   and builds javac's tool (`bin/javac-vendor tool`). The tool's path goes to the work directory's `arbace.env`.
4. **The inputs.** `bin/demo fetch`: `bin/fetch-ghidra` and `bin/fetch-deps` into the store, then each with `--check`.
5. **Each milestone,** in order: `bin/demo g1`, `g2`, `g3`, `g4`, `g5`. Each runs the milestone's plan, Arbace's build, the
   run and the judge, as its plan describes:
   - G1: the read (`bin/read-g1 --check front`, `nread`, `classes`, then `bin/compare-classes` with its controls), ANTLR's tool
     (`bin/antlr-g1 build run judge`), SleighCompile (`bin/run-g1 build run judge`) and the tests (`bin/test-g1 plan classpath
     build run judge`);
   - G2: `bin/test-g2 plan classpath build run judge`;
   - G3: the corpus (`bin/g3-corpus`, then `--check`), then `bin/run-g3 plan tree build run judge`;
   - G4: the ELFs (`bin/elf-g4`), then `bin/run-g4 plan cutcheck tree build run judge`;
   - G5: the native decompiler (`bin/decompile-g5 build check`, by the host's g++, pinned by `pin/decompile-g5.edn`), then
     `bin/run-g5 plan tree build run retmutant judge`.

   The runs read some inputs the JDK side makes: ANTLR's output and SleighCompile's `.sla` files (`bin/ref-g1 antlr sleigh`),
   and G4's and G5's application trees and generated sources (`bin/ref-g4`, `bin/ref-g5`: `inputs compile tree release`).
   So Level 2 needs jdk26u's build too (Level 3, step 1). `bin/demo` runs those reference steps from a copy of the commit,
   so the committed `ref/` stays as it is.

`bin/demo all` runs steps 3 to 5 and then Level 1's check. The runs rewrite their `results/` files; `git diff results/`
shows what changed. The judges' verdicts are what must hold: timings and Arbace's commit differ.

### Level 3: re-record the JDK side

1. **jdk26u** (https://github.com/openjdk/jdk26u) at `baf63fbe42b8758448fee570a9d9bb914272d259`, configured with
   `--enable-headless-only --disable-warnings-as-errors` (boot JDK: Alpine's `openjdk25-jdk`) and built. `JDK` names its
   tree; by default it is `jdk26u` beside Arbace's checkout. Every reference runs on its image, never on another JDK.
2. **The references**, each script with its steps in its header: `bin/ref-g1` (ANTLR, javac, SleighCompile, JUnit, the
   controls; `sleigh-nolibm` for GJ2), `bin/ref-g2` (R1-R3: javac, JUnit, the controls), `bin/ref-g3` (the exports, their
   controls, the three-way decode, `junit` for G3's tests), `bin/ref-g4` and `bin/ref-g5` (the analyzer's and the
   decompiler's runs, the real `analyzeHeadless` beside the demo's launcher, the release layout, the controls). Also the
   sources proofs (`bin/fetch-deps --prove`, `bin/fetch-msv-sources --prove`) and the native decompiler's own tests
   (`bin/decompile-g5 tests`). Each writes its record in `ref/` (or `results/`); `git diff` against the committed one must show
   only timings and the JDK's paths.
3. **The JDK's determinism.** Each reference's `controls` step runs it again, in a second tree at another path, and checks
   that crossed pairs differ. For G4 and G5 the knob runs (`bin/ref-g4.d/knobs/run`, `bin/ref-g5.d/knobs/run`) vary what a
   translation could vary: identity hashes (`-XX:hashCode=2`, `=3`), the Math intrinsics, the time zone and user, `-Xint`,
   `File.list`'s order, GC stress, and for G5 the core count and a slowed decompiler pipe. Every knob gives 6 of 6 outputs
   equal to the release reference (`plan/G4-judging.md` §2, `plan/G5-judging.md` §2). So a difference on the Go build is a
   translation or runtime fault, or a missing class, never a JDK variance.

## Layout

- `pin/`: the subject's pin (`ghidra.edn`), the Maven artifacts (`maven.edn`), msv's companions' sources
  (`msv-sources.edn`), G3's corpus (`g3-corpus.edn`), G4's ELFs (`elf-g4.edn`) and G5's native decompiler
  (`decompile-g5.edn`).
- `census/`: each milestone's census, what the programs need (`bin/census-gN`).
- `plan/`: the milestones' plans (`G1.md` … `G5.md`, `STATUS.md`), and the programs Arbace builds as Arbace's
  `program.edn` (`softwaremodeling.edn`, `tests-g1.edn`, `antlr-tool.edn`, `tests-g2.edn`, `g3.edn`, `tests-g3.edn`,
  `g4.edn`, `g5.edn`), with the libraries' modules and roots and the mutants (sensitivity controls).
- `launcher/`, `bin/ref-g*.d/`: the demo's own Java: the launchers and exports (ArbaceSleighExport, G4Headless and
  G4Export, G5Headless and G5Export), the JUnit runner RefJUnit and its variants.
- `patches/`: the dependency patches (hamcrest 2.2, jdom2 2.0.6.1, Bouncy Castle 1.86's module-info), each with its reason.
- `ref/`: the JDK's references. `results/`: Arbace's results, and some judges' committed output. `test/`: the recorded
  classes of non-passes (`test/g2/divergences.edn`, `test/g3/divergences.edn`) and the mutant check.
- `PITCH.pdf`, `pitch/`: the pitch and its generator (`bin/pitch`, `make pitch`; Python's standard library alone, its figures
  from the records), with its layout check.
- `bin/`: the fetch scripts, the references (`ref-gN`, the oracle tier: by hand), the drivers and judges (`read-g1`,
  `run-gN`, `test-gN`, `antlr-g1`, `decompile-g5`), the diff tools (`g4-diff`, `g5-diff`), and `demo`.
- The store, never committed: `ARBACE_GHIDRA_STORE`, by default Arbace's `.tmp/ghidra` (`bin/lib/store.bash`). It holds
  `src/` (the tarball and its tree), `deps/` (the artifacts in Maven's layout) and `work/` (each run's work directory).

## License

The demo's own content is Copyright (c) the Arbace authors, under the Eclipse Public License 1.0, like Arbace.
`LICENSE.md` holds the full text and the third-party parts with their licenses: the dependency patches' lines (hamcrest,
jdom2, Bouncy Castle), the launchers that follow Ghidra's `HeadlessAnalyzer`, and what the records describe. Ghidra itself
(Apache License 2.0) is fetched by its pin and not included.
