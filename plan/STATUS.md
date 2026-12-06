# The demo's status, G1-G5 (2026-12-06, 18:10 UTC)

The goal is "100% for Rust independence and Ghidra completeness" (the user, 2026-12-03). For Ghidra, it means G1-G5 each
judged, and every non-pass in a recorded class. This page puts in one place what each milestone's judge checks, which
record it reads, and what is still missing. The plans (`plan/G*.md`) on each milestone's branch stay the detailed source.

Every judge below was rerun today over the committed records (all light: they read `results/` and `ref/` only). The numbers
in the table are those reruns' output, not copied from the plans.

The milestone branches (the repository was `arbace-ghidra.git` until 2026-12-06, now `ghidra-demo`) and their working
clones in Arbace's `.tmp/ghidra/`:

| milestone | branch | clone | head |
|---|---|---|---|
| G1 | `g1i` | `repo` | 7e8bff4 |
| G2 | `g2a` | `repo-g2` | 1cd2836 |
| G3 | `g3a` | `repo-g3` | 368a7a4 |
| G4 | `g4a` | `repo-g4` | 9ad8bb7 |
| G5 | `g5a` | `repo-g5` | 6feb314 |

`main` (fb82dbb) is G1's read half and an ancestor of every milestone branch. This page's branch, `status-1206`, is `main`
plus this file.

**Since 2026-12-06 (the public repository):** `main` merges the five milestone branches at the heads above (`g1i`, `g2a`,
`g3a`, and `g5a`, which holds `g4a`), so every judge runs from one tree; `bin/demo check` runs them all with their controls.
The merge adds `bin/run-g3 judge-record` (G3's judge over the committed record alone), G4's and G5's judges' "not yet" (exit
3) when their record is absent, and `bin/lib/store.bash` resolving `ARBACE`, the store and `JDK` with no host path.

## The table

"Arbace" is the `:arbace` the record names, or the commit the plan names when the record has none. Every Arbace commit
cited here is in Arbace's `n2-1205` (24786527b).

| milestone | what it is | judge | latest judged result | Arbace | demo commit | non-passes and their classes | missing for "judged, every non-pass classed" |
|---|---|---|---|---|---|---|---|
| G1 run | SleighCompile built by Arbace, run over the 150 specs | `bin/run-g1 judge` | **148 of 150** `.sla` byte for byte, **2 in GJ2**; 0 differ; control as in the reference | 1199b28bb (`jrt-gaps-1202`) | g1i 0fa796a | ARM8_le, ARM8m_le: **GJ2** (`Math.log`'s last bit; equal to `ref/sla-jdk26-nolibm.edn`) | nothing |
| G1 job 2 | ANTLR 3.5.2's tool built by Arbace, over SoftwareModeling's 10 grammars | `bin/antlr-g1 judge` | **28 of 30** files equal (date masked), **2 in GJ1**; 0 extra; control 9 crossed pairs as in the reference | 894edc481 | g1i 0fa796a | SleighParser.java, SleighParser_SemanticParser.java: **GJ1** (the order of identity-hashed sets) | nothing |
| G1 tests (job 4) | SoftwareModeling's 34 test classes on the Go build | `bin/test-g1 judge` | **377 of 377** methods (result and stdout), 0 extra; control fails | 098627886 (`ghidra-job4-1203`) | g1i d563f33 | none | nothing |
| G1 read (job 5) | the 13 modules of SoftwareModeling's slice read by repr/java and compiled by javac on Arbace | `bin/read-g1 --check front\|nread\|classes`, `bin/compare-classes` | front 4,893 of 4,893; nread 4,893 of 4,893 (21 fallbacks to javac's answer); classes 6,009 of 6,009 equal to the JDK's; the test program's 6,174 of 6,174 | train 12 ff359a582 (nread); java-night 989b6607a (tests' classes) | g1i 09be052, fa545bd | none | nothing (see the scope note under G1) |
| G1 job 1 | Arbace's own `test/programs` samples that G1 touches | Arbace's `bin/arbace-go --build-program --check ...` | **10 of 10** samples; outside's 2 controls fail | 9d7615fea | g1i 7e8bff4 (`results/job1-samples.edn`, a transcription) | none | nothing |
| G2 tests (job 7) | DB's and Generic's 97 test classes, with the Application, on the Go build | `bin/test-g2 judge` | **870 of 870** methods as on the JDK (round 4, 2026-12-06): 793 by result and stdout, 77 by result alone in the recorded class `:flaky-jdk`; **0 unclassed**; 97/97 classes; three controls fail as they must (results/junit-g2-go.judge.txt, g2a b9d521a, Arbace be72842fb) | be72842fb (n2-1205) | g2a b9d521a | none unclassed: the 77 `:flaky-jdk` rows are classed and judged by result (76 pass; ObjectValueMapTest.testSerialization fails as on the JDK). testBadXml passes since jrt's ResourceBundle reads the `java.properties` format (Arbace fea9dc574) | nothing |
| G2 other proofs | job 8 (SoftwareModeling's G2 subset), job 9 (G1's regression on G2's world), the mutant, the test sets' classes against R1 | `bin/test-g2 judge` over `ref/junit-softwaremodeling-g2-jdk26.edn`; `bin/run-g1 judge`, `bin/test-g1 judge`; `bin/compare-classes` | the class compare: **986 of 986** equal to R1 (`results/read-g2.edn`); jobs 8, 9 and the mutant prepared, not run (plan/G2.md §12.5; night scripts in Arbace's `.tmp/runs/g2-*-night.sh`) | | g2a 1cd2836 | | *(scope: hardening after the goal, the user 2026-12-06)* jobs 8, 9 and the mutant |
| G3 run | the demo's ArbaceSleighExport built by Arbace, over 88 objects (x86-64 and AArch64) | `bin/run-g3 judge` | **88 of 88** exports byte for byte; both controls fail (88 of 88 crossed, the tampered row) | ee76ba0f0 | g3a 163de26 | none (`results/disasm-classes.edn` not needed) | nothing |
| G3 three-way | Ghidra's x86-64 decode against AX4c, Arbace's decoder from LLVM's tables | `bin/ref-g3 decode3` (the JDK side; the Go side follows from 88 of 88) | 3,947 of 3,984 positions agree; 37 disagree, **all 37 classed**; control 57 of 57 crossed pairs disagree | (AX4c) | g3a 231b873 | `:apx-not-in-ghidra` 35, `:fwait-merged` 2, each with its `:why` in `ref/decode3-g3.edn` | nothing |
| G3 tests | SoftwareModeling's 23 test classes that load a language (187 `@Test` lines) | `bin/test-g3 judge` | the JDK's reference: 187 methods, 183 pass, 2 ignored, 2 assumption failures (root), 23 `:flaky-jdk`; `bin/test-g3 judge-ref` 187 of 187 with its controls; the Go build not run | | g3a 368a7a4 | | *(scope: hardening after the goal)* the Go build, run and judge (Arbace's `.tmp/runs/g3-tests-night.sh`) |
| G4 | the headless analyzer (G4Headless and G4Export) over 6 pinned ELFs, each export byte for byte the JDK's | `bin/run-g4 judge` | **no judged record.** The fifth try (Arbace a864ac6e5) ran 6 of 6 with status 1 (a relative `application.tempdir`; `results/analyze-go.edn`, uncommitted in repo-g4). The judged build (restarted at 13:53 with java.datatransfer) read its sources until about 17:30 and is in j2g (expected judged about 20:45 UTC) | 9d841f72b (n2, the restarted build) | g4a 9ad8bb7 (the build's plan at 0e8a021) | none yet. The judge has no classes: "the target is 6 of 6 equal", a difference triaged (A37) before any class is proposed | the build, its run and the judge; then a classes file only if a non-pass is not a fault |
| G5 reference | the native `decompile` built by the host's g++ and pinned; its own tests | `bin/decompile-g5 tests` | unittests **204 of 204**; datatests **89 of 89** files (733 of 733 patterns) | | g5a 8f0a05f | none | nothing |
| G5 Go | G4's program plus the Decompiler module, exec'ing the pinned decompiler; export and C byte for byte the JDK's (`ref/decompile-jdk26.edn`) | `bin/run-g5 judge` | **not built.** `bin/run-g5 selfcheck` over the JDK's own outputs: 6 of 6, its controls failing. The first build is queued under the heavy lock behind G4's translation (`.tmp/runs/g5-build1d-1206.sh`) | | g5a 6feb314 | none yet. No classes, as G4's | the build, its run, `retmutant` and the judge |

### Discrepancies against the brief

- **G1:** the brief's four jobs check out. G1 also has a fifth record, job 5 (the read), and job 1 has no record file.
- **G2's 77 `:flaky-jdk` rows: the mark was not a recorded class** (since `g2-classes-1206`, it is: item 2 below).
  - It is a result value written into the references (`ref/junit-{db,generic}-jdk26.edn`, 17 and 60 rows; 120 of 1,385
    over all three references), listed in `ref/controls-g2-jdk26.edn`'s `:flaky-jdk`.
  - Its reason is given once for the whole set, not per row: the references' header comment ("varied over R3's runs"),
    plan/G2.md §10 (R3) and §11.1 (R4). Every such row is a class's first method, whose captured stdout holds the test log's
    timestamp and the work tree's path. One more, `AsyncReferenceTest.testManyChanges`, prints a measured duration.
  - The judge skips these rows: it has no classes file. plan/G2.md §11.4 step 4 names `test/g2/divergences.edn` as "to be
    written".
  - What the Go run actually gives on the 77 (checked today): 76 pass. The other one, `ObjectValueMapTest.testSerialization`,
    fails with IllegalStateException, as it does on the JDK (plan/G2.md §10: the serial filter class is absent under Gradle
    too). So no result differs; only the stdout is unjudged.
- **G4:** "judged build running" is more precisely "queued". The 12:47 judged build was stopped at 13:53 and restarted with
  java.datatransfer (the pre-flight census's F1). At 14:30 the restarted build has no process yet: it waits in the lock's
  queue at 32 GiB, while G2's round 4 j2g holds a slot (queued from 13:03, running since about 13:51).
- **G5:** confirmed. The reference side is judged (above), and the Go side's first build waits for 19:00 UTC.

## G1: Sleigh's compiler, ANTLR, the tests and the read (`g1i`, plan/G1.md §12-§13)

To rerun the judges (light, in the clone `repo`):

```
bin/run-g1 judge        # results/sla-go.edn against ref/sla-jdk26.edn and ref/sla-jdk26-nolibm.edn (GJ2)
bin/antlr-g1 judge      # results/antlr-go.edn against ref/antlr.edn (GJ1: bin/lib/antlr_order.py)
bin/test-g1 judge       # results/junit-softwaremodeling-go.edn against ref/junit-softwaremodeling-jdk26.edn
```

- The read's numbers are in `results/read-g1.edn` (`:totals`, `:nread-next`) and `results/tests-classes-g1.edn` (`:totals`).
  The class-file compare is `bin/compare-classes` against `ref/classes-jdk26.edn`.
- GJ1 (the user, 2026-12-01) and GJ2 (the user, 2026-12-03) are recorded in plan/G1.md §13 and built into the judges. Each has
  a negative control: an extra name in an `// elements:` list fails, and so does an altered ARM8_le digest.
- Job 1's record is plan/G1.md §13 ("Job 1") and Arbace's journal entry of 2026-12-05. A summary file stood in the worktree
  `ghidra-job1-1203`, which has since been removed.
- **Scope note.** plan/G1.md §1's (read) proof names "Ghidra's 13,064 main files". The records cover SoftwareModeling's slice:
  13 modules, 4,893 files with the libraries. Other Ghidra modules were read later as parts of G2's and G4's programs (G4's
  plan: 34 modules, 18,134 files), but not into a read record with the front, nread and classes levels. Whether G1's read
  proof is the slice is for the main session to state.

## G2: DB's and Generic's tests (`g2a`, plan/G2.md §11-§12)

To rerun the judge (light, in `repo-g2`):

```
bin/test-g2 judge             # results/junit-g2-go.edn against ref/junit-db-jdk26.edn + ref/junit-generic-jdk26.edn
bin/test-g2 judge-selftest    # the judge over a reference judged by itself
```

- The judge's last output is committed as `results/junit-g2-go.judge.txt`. The rounds are in plan/G2.md §12 (737, 787 and 792
  of 793).
- Round 4: Arbace's `n2-1205/.tmp/runs/job7-r3.sh 4`, launched by `.tmp/runs/g2-r4-1206.sh`, on n2 at 0e0931edf
  (`jrt-rbprops-1206` and `j2g-namesin-1206` merged). Its steps are in `n2-1205/.tmp/night/junitg2-4/steps.txt`, and its work
  is the store's `work/test-g2-n2-1205-4`.
- G2's other proofs (plan/G2.md §1):
  - (read): front and nread 191 of 191 files (`results/read-g2.edn`). Its class files against R1 (`ref/classes-g2-jdk26.edn`)
    are not compared yet.
  - (regression): job 9 (G1's 150 `.sla` and 377 methods on G2's world) is not run.
  - (tests): job 8 (SoftwareModeling's `:generic-test` classes that load no language, `ref/junit-softwaremodeling-g2-jdk26.edn`)
    is not run.
  - The mutant (A20) is not run.

## G3: the disassembler and p-code (`g3a`, plan/G3.md §5-§8)

To rerun the judge (light, in `repo-g3`):

```
bin/run-g3 judge        # results/disasm-go.edn against ref/disasm-jdk26.edn; non-passes would need results/disasm-classes.edn
```

- The three-way check is `ref/decode3-g3.edn`, written by `bin/ref-g3 decode3` on the oracle tier (JDK and AX4c). Its classes
  and their reasons are inside the record.
- The tests (23 classes) are plan/G3.md §8 step 6. They are to be written after G2's `tests-g2.edn`: `plan/tests-g3.edn`,
  `bin/test-g3` and `bin/ref-g3 junit`.

## G4: the headless analyzer (`g4a`, plan/G4.md §5, plan/G4-judging.md, plan/G4-preflight.md)

To judge, after a build:

```
bin/run-g4 run judge    # results/analyze-go.edn against ref/analyze-jdk26.edn; controls: crossed pairs, a tampered export, the mutant
bin/g4-diff ...         # the first real difference per section (plan/G4-judging.md)
```

- The JDK's knob runs (identity hash, StrictMath, environment, `-Xint`, sorted `File.list`, GC stress) all give 6 of 6, equal
  to the release reference (`bin/ref-g4.d/knobs/run`). So any Go difference is a translation or runtime fault, or a missing
  class, not a JDK variance.
- The build in progress: Arbace's `.tmp/runs/g4-judged2-1206.sh`, steps in `.tmp/night/g4-1205/steps.txt`, work in the store's
  `work/run-g4`.

## G5: the decompiler (`g5a`, plan/G5.md, plan/G5-preflight.md)

To rerun the judges (in `repo-g5`):

```
bin/decompile-g5 tests     # the host build's own tests (results/decompile-tests-g5.edn)
bin/run-g5 selfcheck       # light: the judge over the JDK's own outputs, with its controls
bin/run-g5 run retmutant judge   # after the build: results/decompile-go.edn against ref/decompile-jdk26.edn
```

- DecompilerDependent is left out of the reference and of the program alike (decision (a), the user, 2026-12-05;
  plan/G5.md §6).
- G5b, the decompiler built by Arbace's C++ crop, is later (GH10 (b)). It is not part of G5's judgment here.
- The first build: Arbace's `.tmp/runs/g5-build1b-1206.sh`, steps in `.tmp/night/g5-1206/steps.txt`, work in the store's
  `work/run-g5`.

## What completes the goal for Ghidra

"Judged" below means each milestone's proofs as its plan lists them. If the goal means only each milestone's headline
program (SleighCompile, job 7, the 88 exports, the 6 ELFs, the 6 decompiles), the items marked *(scope)* drop out. The user
confirmed that reading on 2026-12-06: **the main judges only**; the *(scope)* items are hardening after the goal.

1. **G2: done.** Round 4 (2026-12-06): 870 of 870 as on the JDK, 0 unclassed (g2a b9d521a, plan/G2.md §12.4).
2. **G2, the classes file.** Done on `g2-classes-1206` (7a7ab70, 2026-12-06): `test/g2/divergences.edn`, the class `:flaky-jdk`
   with its reason and the 120 rows (the JDK's result and why the stdout varies), read by `bin/test-g2 judge`; the rows judged
   by result and failure class, an unclassed mark or a class row on an unmarked row failing, a crafted result change failing.
   Masking the timestamp and path in RefJUnit's capture (plan/G2.md §10) would shrink the class; not done.
3. **G2's other proofs** *(scope)*: job 8, job 9, the mutant, and `bin/compare-classes` of the test sets against R1.
4. **G3's tests** *(scope)*: write `plan/tests-g3.edn`, `bin/test-g3` and `bin/ref-g3 junit`, record the JDK's run, build the
   program, and judge the 23 classes, every non-pass classed.
5. **G4.** The restarted build (queued) runs, then `bin/run-g4 judge`. Then either 6 of 6, or rounds of A37 triage and Arbace
   fixes. A class is added only for a difference shown not to be a fault (the knob runs leave little room for one).
6. **G5.** The first build (19:00 UTC), then `run`, `retmutant` and `judge`. Then either 6 of 6, or rounds as G4's. G5's
   build reuses G4's program, so G4's faults reach it first.
7. **G1** *(scope)*: job 1's record file is `results/job1-samples.edn` on `g1-job1-record-1206` (7e8bff4: the 10 samples, the
   Arbace commit, each run, the controls; transcribed from the journal and plan/G1.md §13). Still to state: whether the read
   proof is SoftwareModeling's slice.
8. **Records.** Commit each judged result to its milestone branch, with the judge's output, as G2's `results/*.judge.txt`
   does. Update this page.
