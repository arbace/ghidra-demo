# arbace-ghidra

Ghidra as the subject of a verifiable Java → Go transpilation through Arbace.

- **Subject:** Ghidra 12.2, tag `Ghidra_12.2_build`, commit `8ca9077040cc43cd790babcfccf19475622a3e9a`, Apache License 2.0.
  Ghidra is pinned and fetched, never forked or edited: no Ghidra source is committed here.
- **This repository holds** everything specific to Ghidra: the pin and fetch, the build plan of Ghidra's modules, the launcher and
  export glue, any program variants (each with its reason; target: none through G3), the recorded JDK references, Arbace's results
  and the check driver with its negative controls.
- **Arbace holds** only general machinery for large Java programs, tested by Arbace's own fixtures. Rule: a change goes into Arbace
  only if it would serve another large Java program unchanged.
- **Results** are reported here, not in Arbace's REAP matrix or crops score.

The plan (milestones G0-G5) and the survey behind it: Arbace's `.tmp/plans/GHIDRA-CASE-STUDY.md` (2026-11-10).

## Layout

- `pin/ghidra.edn`: the subject's pin (tag, commit, the tarball's size and SHA-256); `bin/fetch-ghidra [--check]` fetches
  it into the store and extracts it, refusing any byte that differs (and an archive whose embedded commit differs).
- `pin/maven.edn`: the Maven artifacts of the headless closure, the build-time tools (ANTLR 3, JavaCC) and the tests'
  (JUnit 4, hamcrest), with the transitive ones Gradle's compile class path resolves: each artifact's role, the
  modules that declare it, its licence; jar, sources jar and POM pinned by size and SHA-256. `bin/fetch-deps
  [--check|--record]`. `bin/fetch-deps --prove` is the sources proof: every library G1-G4's plans build from a sources jar
  (`plan/sources-proof.edn`) is compiled by jdk26u's javac, and each class is held to the binary jar's by `bin/lib/gx1.py`'s
  rules. It writes `ref/sources-proof.edn` (plan/G3.md §8). The last run had 34 libraries and 18,173 classes; none of the 2,298
  classes the runs load differs: 2,277 are equal, 3 are equal but for their casts, 6 are switch maps, and 12 are left out
  because their sources need libraries no pin holds.
- `pin/msv-sources.edn` (GX1): the sources of xsdlib, isorelax and relaxngDatatype 20050913, which Maven Central lacks, from
  their projects' own releases (four archives pinned by size and SHA-256, with the archives' licences and copies of the binary
  jars checked); `bin/fetch-msv-sources [--check|--record|--prove]` fetches them into the store's `deps/msv-sources/` and makes
  the three sources jars in `deps/maven/` (`bin/fetch-deps` runs it); `--prove` writes `ref/msv-sources-proof.edn`.
  Licences: `LICENSES.md`.
- The store (never committed): `ARBACE_GHIDRA_STORE`, by default the directory holding this clone when it is Arbace's
  `.tmp/ghidra/repo` (else `/root/arbace/.tmp/ghidra`): `src/` the tarball and its tree, `deps/maven/` the artifacts in
  Maven's layout.
- `census/g1.edn` and `census/G1.md`: G1's census (GH1 (a)), made by `bin/census-g1` (light, deterministic) from the
  pinned inputs and jdk26u's sources.
- `plan/softwaremodeling.edn`: G1's build plan, the model Arbace's `bin/java-project` reads; `bin/read-g1 [--check
  front|nread|classes]` reads it module by module; `bin/compare-classes` judges the class files against `ref/`;
  `results/read-g1.edn`, the read half's numbers.
- `plan/G1.md`: G1's plan: what the census changed, Arbace's work items (A1-A13 with their GH numbers), the JDK
  reference to record, the build plan's shape, the order of work, and since §9 A8's design and results.
- G4 (`plan/G4.md`): the headless analyzer, `analyzeHeadless`'s import, auto-analysis and export of an AX4 static ELF.
  - `bin/elf-g4 [--record|--check]` makes the six ELFs with Arbace's assembler and linker on stage 0; `pin/elf-g4.edn` is
    their pin.
  - `bin/ref-g4.d/launch/G4Headless.java` is the demo's launcher (`analyzeHeadless`'s steps without the OSGi bundle host) and
    `bin/ref-g4.d/export/G4Export.java` the canonical export (a GhidraScript too).
  - `bin/ref-g4` is the JDK reference (oracle tier, by hand): `ref/classes-g4-jdk26.edn`, `ref/analyze-jdk26.edn` with its
    controls (the real `analyzeHeadless`, reopened, determinism, another path, release mode, a narrower JDK, seeded input
    mutants, crossed pairs, a tampered export).
  - `census/g4.edn`, made by `bin/census-g4` from the reference's work (type closure, runtime closure, extension points,
    analyzers, reflective and native sites, threads, the project's files, the tree's files read).
  - `plan/g4.edn` (with `plan/g4-roots/`) is the program, as additions to `plan/softwaremodeling.edn`; `bin/run-g4` builds,
    runs and judges it (written, not run); `plan/mutants/g4-pcodeop-tostring.edn` is its sensitivity control.
  - `plan/G4-preflight.md`, `census/g4-preflight.edn`, made by `bin/preflight-g4` from a build's j2g report and the
    reference's class-load logs: the classes the JDK's runs load that the build lacks, ranked by first load, with the
    plan's `:roots-by` rules simulated over the release jars.

- G3 (`plan/G3.md`): Ghidra's disassembler and p-code over Arbace's own objects.
  - `census/g3.edn`, made by `bin/census-g3` (static, with G1's machinery, plus the JDK run's closure).
  - `launcher/src/ArbaceSleighExport.java`: the demo's launcher. It loads a Sleigh language through the Application as Ghidra's
    `SolverTest` does, and writes one export a file, one line an instruction with its p-code and references (`plan/G3.md` §2).
  - `bin/g3-corpus [--check]` makes the corpus, Arbace's AX4 and AR4 objects and static executables made by stage 0, with
    AX4c's listings. `pin/g3-corpus.edn` is its pin.
  - `bin/ref-g3` is the JDK reference (oracle tier, by hand): `ref/disasm-jdk26.edn`, `ref/disasm-closure-jdk26.edn` and
    `ref/decode3-g3.edn` (the three-way check against AX4c).
  - `plan/g3.edn` is the program, as Arbace's `program.edn` additions to `plan/softwaremodeling.edn`.
  - `bin/run-g3` builds it, runs it and judges it (`bin/lib/g3.py`).
  - `bin/lib/ghidra-cp.bash` is the reference's runtime class path, as `bin/ref-g1` builds it.

## Status

- `plan/softwaremodeling.edn`, `plan/tests-g1.edn`, `plan/antlr-tool.edn`: the programs Arbace builds (SleighCompile, the tests with
  RefJUnit, the ANTLR tool), as Arbace's `program.edn`; `bin/read-g1`, `bin/run-g1`, `bin/test-g1`, `bin/antlr-g1` drive Arbace over
  them and judge the results (`results/`) against `ref/`.
- **G0 done (2026-11-10).**
  - Ghidra 12.2's tarball is pinned: 80,858,383 bytes, SHA-256 `ade4fd6e…f3c3`, commit `8ca90770` checked in the
    archive's pax header, 20,548 files.
  - 55 Maven coordinates are pinned: 161 files, 158 fetched (54 MB), and 3 sources jars that do not exist upstream (msv
    of 2005).
  - The census and G1's plan are written.
- **The census's main corrections to the survey:**
  - SleighCompile starts log4j-core (`SleighPreprocessor`'s class initializer), so `ServiceLoader`, class resources and
    reflection roots (GH4 (ii)-(iv)) move into G1.
  - Its type closure is 2,809 Ghidra files, not 144.
  - The build compiles 150 specs, not 152.
  - G1's tests are 34 classes and 377 methods.
- **G1's reference on the JDK recorded (2026-11-10)**, the oracle tier, by hand (`bin/ref-g1`; jdk26u's
  `26.0.2.1-internal`; approved by the user, 2026-11-10):
  - `ref/antlr.edn`: ANTLR 3.5.2 over the 10 grammars, 18 classes (the census's names) and 12 `.tokens`, 6 s.
  - `ref/classes-jdk26.edn`: javac over the ten modules, 3,996 sources (18 generated) to 6,009 class files, and
    SoftwareModeling's test sets (130 sources, 165 classes); 108 s in all, peak RSS 1.0 GiB (SoftwareModeling).
  - `ref/sla-jdk26.edn`: SleighCompile over 39 modules, 150 `.sla` (12.3 MB, all version 4), 227 s; the longest spec
    x86-64 at 9 s. Three groups of specs compile to the same `.sla` (Dalvik ×3, Dalvik ×2, PIC24F/H).
  - `ref/sleigh-closure-jdk26.edn`: the runtime closure, 2,419 classes loaded, 1,800 initialized (596 with a
    `<clinit>` run). `SystemUtilities` is neither loaded nor initialized on SleighCompile's normal path.
  - `ref/junit-softwaremodeling-jdk26.edn`: the 34 classes, 377 of 377 methods pass, none writes to stdout, 71 s.
    `SolverTest` (`:plain` in the census) starts the Application in the development layout and compiles two
    languages into the tree, so the tests run on a private copy.
  - `ref/controls-jdk26.edn`: two runs are equal (class files 6,174 of 6,174, ANTLR's 30 files once its header date
    is masked, the tests 377 of 377), the `.sla` are equal from another path (150 of 150), and 150 crossed pairs differ.
- **G1's read half by day (2026-11-10)**: `plan/softwaremodeling.edn` (the ten modules, antlr-runtime, log4j-api and
  log4j-core from their sources jars cut to what resolves) read by Arbace's `bin/java-project` (Arbace's branch
  `ghidra-read`) through `bin/read-g1`, `results/read-g1.edn`:
  - front (both trees' forms equal): 4,893 of 4,893 files, the 13 modules; SoftwareModeling's ANTLR output peaks at
    9.2 GiB (one chunk of five), the rest at most 2.2 GiB.
  - nread (read without javac, the forms equal to javac's read): 3,229 of 3,232 files, 0 fallbacks, the 12 modules but
    SoftwareModeling (the night's); the 3 files are two bugs of repr/java's native provider, reproduced by Arbace-only
    sources and reported to Arbace.
  - classes (javac on Arbace, jars unpacked on the class path): the ten modules' 6,009 class files equal to the JDK's
    reference byte for byte (`bin/compare-classes`, its controls failing), all 13 modules under 1.5 GiB.
  - log4j's annotation-only compile dependencies and the disruptor's API pinned (approved by the user, 2026-11-10);
    log4j-core keeps 661 of 741 files, the 80 left out naming Jackson, Kafka, JMS, mail, ZeroMQ, Commons CSV and JCTools.
  - The night's (g1's slot, over 4 GiB): `ARBACE=<a checkout with ghidra-read> bin/read-g1 --check nread --modules
    SoftwareModeling` (expected near the front's 9.2 GiB, the ANTLR output's chunk).
- **G1 by day (2026-11-10/11)**: the read half (`results/read-g1.edn`: front 4,893 of 4,893 files, nread 3,229 of 3,232, the ten
  modules' 6,009 class files equal to the JDK's); Arbace's A1-A13 built but A8 (`plan/G1.md` §7); the run, tests and ANTLR drivers
  `bin/run-g1`, `bin/test-g1`, `bin/antlr-g1` with their plans (`plan/tests-g1.edn`, `plan/antlr-tool.edn`) and judges, each judge
  checked against its reference and with a row tampered. The heavy runs are night 18's (Arbace's `.tmp/night18/slots/`).
- **G1 by day, 2026-11-16** (`plan/G1.md` §8): nread over every module 4,893 of 4,893 equal (`results/read-g1.edn`); the census
  rerun, deterministic; the test program's 6,174 class files equal to the JDK's (`results/tests-classes-g1.edn`); `bin/run-g1
  analyze` over B2's world: 23 failing classes the run reaches, so A8 is to be built (`results/analyze-g1.edn`), and an Arbace
  resource-merge bug fixed (`mac/ghidra-g1n` `127eac68c`). The builds and runs wait for B2's executable (§8's list).
- **A8 and A8b built, 2026-11-16** (`plan/G1.md` §9; Arbace `ghidra-a8`): the classes outside Arbace's world (the platform's
  modules but java.base, the class path's binary jars) declared from their class files, each use a stub that throws when
  reached; `bin/run-g1 analyze` 1,835 failing classes to 20, the run-reached 23 to 0 (`results/analyze-g1.edn` `:after-a8`).
  Two stubs remained on the run's path; round 49 (the user) settled both: guava is a sources module (jsr305 3.0.2 and
  checker-qual 3.37.0 pinned; 201 files, read and compiled), and PropertyChangeEvent and PropertyChangeListener join Arbace's
  world (GH5 (iii); its jdk/ conversion pending a quiet memory window, `plan/G1.md` §9).
- **G4 by day, 2026-12-03** (`plan/G4.md`, branch g4a): the six ELFs pinned; the JDK reference over them, each export equal
  through the real `analyzeHeadless`, reopened, a second run, another path, release mode and a narrower JDK, and each
  control failing as it must; the census; the program plan and `bin/run-g4` written (not run); Arbace's items A28-A37 and the
  decision GY1; G5's needs (§9). Since g3a's merge (2026-12-03), `plan/g4.edn` builds msv and its three companions from
  their pinned sources (GX1 (a), GX2), and `bin/run-g4 plan` resolves them. GX3, bndlib's `aQute.bnd.version.Version` (its source needs aQute.libg,
  which no pin holds), is decided (b): `bin/ref-g4 releaselog` shows that release mode loads none of bnd's classes, so bndlib
  and bnd.util are Base's binary artifacts (plan/G4.md §7). Then every root comes from the mode the program runs in
  (release; the main session, 2026-12-03): `bin/run-g4 roots` reads the release-mode logs, asm's four jars, flatlaf and
  jgrapht-core are binary, slf4j's two leave the program, and the closure goes from 16,173 files and 26,089 classes to
  15,358 and 24,838 (plan/G4.md §7).
- **Next: G1** (`plan/G1.md` §5). It waits for the user's decision on GH4 (ii) and on fetching log4j's annotation-only
  compile dependencies.
- **G3 by day, 2026-12-03** (`plan/G3.md`, branch g3a):
  - **The census.** No Java program of Ghidra disassembles without the Application. The least of it is `SolverTest`'s, and
    the launcher's type closure is SleighCompile's 2,809 files exactly.
  - **The corpus.** 88 files (amd64: 40 objects and 17 executables; arm64: 16 and 15). All 56 objects equal llvm-mc's.
  - **The reference.** x86-64: 3,967 instructions and 31,287 p-code ops. AArch64: 946 and 2,600. All controls hold:
    determinism and path independence 88 of 88, crossed pairs 88 of 88, mutants 51 of 51, release mode 88 of 88.
  - **The three-way check.** 3,947 of 3,984 positions agree with AX4c, and the 37 others are classed (APX, FWAIT).
  - **The run.** The program plan and `bin/run-g3` are written; its build is a night slot. Its judge passes the JDK's own
    second run, 88 of 88, with both controls failing.
  - **GX1, decided (a), the user 2026-12-03:** the sources of msv's three binary-only companions, from their projects' own
    releases: msv's trunk r1680 on GitHub (xmlark/msv) for xsdlib, and SourceForge's ISO-RELAX 2003_01_08 and RELAX NG
    datatype 2001_10_11 (`pin/msv-sources.edn`, `bin/fetch-msv-sources`, which `bin/fetch-deps` runs; licences in
    `LICENSES.md`). The proof compiles them by jdk26u's javac and holds each class to the binary jar's
    (`ref/msv-sources-proof.edn`). relaxngDatatype is 16/16 equal, isorelax 52/58 (6 left out on purpose, not loaded), and
    xsdlib 118/118. All 48 classes the runs load are equal, and the negative control fails as it must.
  - **GX2, decided by the main session on 2026-12-03:** msv is built from r1680, the binary jar's source (516 of 516
    classes equal), as `msv:msv:20050913-r1680`. Maven Central's msv sources jar differs in 9 classes, 7 of them loaded
    (plan/G3.md §8).
