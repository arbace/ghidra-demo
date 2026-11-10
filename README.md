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
  [--check|--record]`.
- The store (never committed): `ARBACE_GHIDRA_STORE`, by default the directory holding this clone when it is Arbace's
  `.tmp/ghidra/repo` (else `/root/arbace/.tmp/ghidra`): `src/` the tarball and its tree, `deps/maven/` the artifacts in
  Maven's layout.
- `census/g1.edn` and `census/G1.md`: G1's census (GH1 (a)), made by `bin/census-g1` (light, deterministic) from the
  pinned inputs and jdk26u's sources.
- `plan/G1.md`: G1's plan: what the census changed, Arbace's work items (A1-A13 with their GH numbers), the JDK
  reference to record, the build plan's shape and the order of work.

## Status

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
- **Next: G1** (`plan/G1.md` §5). It waits for the user's decision on GH4 (ii) and on fetching log4j's annotation-only
  compile dependencies.
