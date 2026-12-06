# G5's judging guide (2026-12-06, branch g5-judging-1206, off g5a)

How to explain each difference between the Go build's G5 outputs and the JDK's quickly, and decide whether it is a bug to fix
or a class to record. It extends plan/G4-judging.md (merged here from g4a), which still holds for the export and the meta.
`bin/run-g5 judge` gives the verdict (SHA-256 equality, plan/G5.md §5). This guide and `bin/g5-diff` explain it. The rule
stands: the target is 6 of 6 equal, any difference is triaged (A37) before a class is proposed, and a class is the user's
decision, as GJ1 and GJ2 were for G1.

## 1. The procedure

1. `bin/run-g5 judge`. Note, for each ELF, which of the export, the reopened export, the C, the reopened C and the meta differ,
   and the status.
2. Before any diff, read the run's log, `WORK/runs/NAME.log`, and Ghidra's own, `WORK/runs/NAME/settings/*-ghidra/*/application.log`:
   `grep -nE 'j2g: |Analyzer Error|Exception|ERROR|Error loading class|could not be loaded|[Dd]ecompiler|Exec failed|timeout|Bad command|C markup' NAME.log`.
   - G4's reading (plan/G4-judging.md §1 step 2) holds: a j2g stub throws `UnsupportedOperationException("j2g: ...")`, which
     Ghidra catches and logs.
   - G5's own messages (DecompileProcess, DecompInterface, DecompileResults): "Decompiler process died" (EOF on the
     decompiler's stdout: it crashed or was destroyed), "Could not find decompiler executable" / "Cannot run program ...
     Exec failed" (the lookup or `Runtime.exec`), "Unable to start decompiler process" / "Unable to restart decompiler
     process", "Could not register program: ..." (registerProgram: the pspec, cspec, translator or core types refused),
     "timeout" (the GTimer fired: `DecompileException("process", "timeout")`), "Unable to decode C markup" (ClangMarkup over
     the response), "Bad command" (a protocol word the decompiler did not know), and the analyzers' "Unexpected exception"
     from Call Convention ID or Decompiler Switch Analysis.
   - The decompiler's own words reach the C file: `:open-message` on the program line (DecompInterface.getLastMessage when
     `openProgram` failed) and each function's `:error`.
3. `bin/g5-diff REF RUN`, REF the store's `work/g5/ref/analyze/release/out` (the release-mode reference: the judged meta; its
   exports and C equal every other reference run's), RUN `work/run-g5/runs/out`.
   - It prints each pair's first real difference. The export and the meta go to `bin/g4-diff` (section, item, fields, where to
     look). The C is compared here: the program line, the functions by entry, each function's header fields, then its C
     lines (the line in the function and in the file, its part, the first token that differs and its kind), and where to look.
   - The last line sums it: `g5-diff: N of 6 ELFs equal; differ: NAME (export decompile meta reopen-...)`.
   - `--all` lists every difference; `--ignore :c-body`, `--ignore :instructions` ... look past what is already triaged.
4. Find the earliest cause, in this order:
   - the C file's program line (`:sha256`: the input; `:open false`: the decompiler never ran for G5Export);
   - the meta (`:extension-points-loaded`, then `:analyzers-*` and `:tasks-run`: the Decompiler module's analyzers loaded and
     run);
   - the export, from cause to effect as G4's §4 (the C is made from the analysed program, so an export difference comes
     first);
   - the C: a function's header (`:completed`, `:timed-out`, `:error`), then its first differing line.
5. If the export is equal and the C differs, the cause is either an input the export does not record (§3 rows 3 and 5) or
   the protocol (§3 rows 1, 2, 6). After one function's `:error` or `:timed-out`, DecompInterface starts a new decompiler for
   the next: later functions with their C present mean the restart worked (look at the first failure); every later function
   failing too means the process cannot be started again (row 1 or 2).
6. If the C is equal but the reopened C differs: the save and the read back (as G4's step 5), since the decompile after reopen
   asks the same questions of the read-back database.

## 2. What the JDK itself shows (the controls, all over the six ELFs)

Every run is the release route of `bin/ref-g5` (the release layout's class path, `jvm_common`, a fresh project, home and temp
directory an ELF, the decompiler guarded before each), with one setting changed, compared by `bin/g5-diff` with
`work/g5/ref/analyze/release/out`: exports, C, metas and their reopened copies. Run on 2026-12-06 by
`bin/ref-g5.d/knobs/run OUT NAME FLAGS...` (the oracle tier, by hand, under the user's approval of 2026-11-10 and GH10 (a)),
which ends with `bin/g5-diff` against the reference. Each JVM ran 10-17 s (slowpipe 20-43 s, `-Xint` 64-71 s) at 0.22-0.47 GiB, status 0.

| control | what it changes | exports, C, metas (and reopened) |
|---|---|---|
| run2 (ref-g5 controls) | nothing: determinism | 6/6 equal |
| run1, run2 against release | development mode | exports and C 6/6 equal; metas equal with `--dev-meta` |
| headless (ref-g5 controls) | the real analyzeHeadless with `-postScript G5Export.java` (OSGi) | exports and C 6/6 equal; its metas add three script providers; no reopen |
| hash2 | `-XX:+UnlockExperimentalVMOptions -XX:hashCode=2`: every identity hash is 1 | 6/6 equal |
| hash3 | `-XX:hashCode=3`: identity hashes from one global sequence, as jrt's are | 6/6 equal |
| nomath | `-XX:+UnlockDiagnosticVMOptions -XX:-InlineMathNatives`: the JDK's `Math` = `StrictMath` = jrt's (GJ2) | 6/6 equal |
| sortlist | `--patch-module java.base=` a `java.io.UnixFileSystem` whose `list` sorts, as jrt's `File.list` does | 6/6 equal |
| gcstress | `-XX:+UseSerialGC -Xmn8m -XX:SoftRefLRUPolicyMSPerMB=0`: a young collection every few MB, weak and soft references cleared eagerly | 6/6 equal |
| serial | `-Dcpu.core.override=1`: the analysis pool one thread (the parallel decompile of Call Convention ID and Switch Analysis serial; `threads.txt` shows Analysis-pool's one thread) | 6/6 equal |
| wide | `-Dcpu.core.override=8`: the pool up to eight (musl-string used 3 threads, the reference 2) | 6/6 equal |
| env | `TZ=Pacific/Kiritimati LC_ALL=C` in the environment (the decompiler inherits it), `-Duser.timezone=Pacific/Kiritimati -Duser.name=g5other` | 6/6 equal |
| slowpipe | the decompiler behind `bin/ref-g5.d/knobs/slowpipe.py`: both pipes relayed in 1-512-byte pieces, each after a 0-2 ms sleep (a tree of hard links, its `decompile` a wrapper, the pinned executable guarded); every run 1.5-3x slower | 6/6 equal |
| xint | `-Xint`: 64-71 s a run against 10-17 s, so the timers, the reaper and the pipes interleave differently | 6/6 equal |

So no identity hash, `Math` last bit, File.list order, collection timing, time zone, user name, JIT state, analysis thread
count or pipe timing reaches a judged file on the JDK. A difference in the Go build is therefore not explained by any of
them: it is jrt or j2g doing something the JDK does not, or the program lacking something.

## 3. G5's own sources of divergence, ranked by how likely each is to make a judged file differ

Beyond G4's (plan/G4-judging.md §3, all still in force: rows 1-15 there). "JDK stable": the reference runs and §2's knobs
agree. "jrt": read in Arbace's `go/arbace/jrt`, `overlay/jdk` (n2 at 4d3145804) and plan/G5-preflight.md §2.

| # | source | JDK stable | jrt | reaches a judged file | what it looks like | verdict |
|---|---|---|---|---|---|---|
| 1 | **a class or member the Decompiler path lacks, or a runtime fault there** (DecompInterface, DecompileProcess, DecompileCallback, PackedEncode/PackedDecode, ClangMarkup, HighFunction's decode; ProcessImpl's path: 19 java.base classes, census/g5.edn) | n/a | the preflight found none missing (plan/G5-preflight.md §1) | yes: DecompInterface catches and reports | `:open false` with `:open-message`; `:failed-to-start true`; `:error "..."` with no C; in analysis, Call Convention ID's "Unexpected exception": musl-string's memcpy/memmove/memset back to `:convention "unknown"` in the export, and a "Could not recover calling convention" WARNING bookmark | **bug**: A28/A30 roots or jrt, with a fixture |
| 2 | **the process protocol under load**: byte-by-byte reads of `ProcessPipeInputStream`, write-flush-read turns, EOF, the reaper's completion (`CompletableFuture`), `destroy()` and the restart after a timeout or error; the GTimer (java.util.Timer) armed and cancelled around every command | yes: slowpipe (every byte late and in fragments) and xint | jdk26u's code translated over jrt's pipes (file table, `procPipe`); proved byte for byte on `dpx.Main`/`dpx.Decomp` (preflight §2) but not under the analyzers' two concurrent processes | yes | "Decompiler process died", `:timed-out true` after 60 s, a function's C missing and the next ones present (a restart), a hang until the timeout | **bug** (jrt's pipes, monitors or Timer); run the ELF again: a varying result is a race |
| 3 | **inputs the export does not record**, which the decompiler asks for: data-type and symbol IDs (database keys: `progDataTypes.getID`, `Symbol.getID`, namespaces), the register context (`getTrackedRegisters`), PRE comments (DecompileOptions includes them), string data (`getStringData`: StringDataInstance with the program's charset), the pspec/cspec text and `encodeTranslator`, the core types | yes (all knobs, incl. serial and wide: the keys' order does not move the C) | the database is G4's path; the charsets are stand-ins (G4 row 5); the XML is java.xml translated | yes: only through the C | the export equal and the C different: a type name or cast, a string literal, a comment, a parameter's storage; or `:open false` with an XML message | **bug**; to split it from rows 1/2, see §6 |
| 4 | **the parallel decompile in analysis**: Call Convention ID (ConcurrentGraphQ over the call graph) and Decompiler Switch Analysis (ConcurrentQ) on AutoAnalysisManager's shared pool, 2 threads under `-max-cpu 1` (SystemUtilities: min(limit+1, processors+1, 10)), each with its own decompiler from a CachingPool; their results applied in completion order | yes: serial (1 thread) and wide (8) | jrt's `availableProcessors` is Go's `NumCPU` (64 here): the same pool of 2 | not on the JDK | an export's `:functions` convention or a `:bookmarks` warning that varies between Go runs | **bug** if the Go build varies (jrt's locks, ConcurrentQ's executor); else as 1 |
| 5 | **the protocol's encoding in Java**: PackedEncode/PackedDecode's integer arithmetic (signed bytes, shifts, long masks), `String.getBytes()` (default charset) for strings sent, the decoded attribute strings, `StringIngest` | yes | jrt's default charset is UTF-8 (system.ae: `file.encoding`, `native.encoding`), as the JDK's under `-Dfile.encoding=UTF8`; j2g's integer semantics are the oracle's and diffcheck's | yes | a wrong constant, address or name in one statement; or a decode exception as `:error` | **bug** (j2g or jrt), with a fixture of the encoder |
| 6 | **the C text's assembly in Java**: PrettyPrinter joins each ClangLine with `System.getProperty("line.separator")`; IllegalCharCppTransformer cleans names with `Character` tests; G5Export splits on `\n` and escapes non-ASCII | — | `line.separator` is "\n" (system.ae, its test); every name in these C files is ASCII | only if those break | every C line of B ending in `\u000d` (g5-diff: a difference at the line's end, kind indent/punct), or a name with `_` in place of a character | **bug** (jrt's property or Character tables) |
| 7 | **timeouts**: 60 s a function (G5Export) and 60 s in the two analyzers, wall time on the Java side while the decompiler waits for callbacks | yes: xint (4x slower) and slowpipe (4x slower) still far from them | the Go build answers callbacks more slowly, still far from 60 s for functions the JDK does in milliseconds | only on a stall | `:timed-out true :completed false`, no C; "timeout" in the log | a stall is row 2's **bug**; a genuinely slow build is not a class (raise nothing: find the stall) |
| 8 | **the decompiler's own non-determinism**: its C++ (process mode) reads no clock and no random source (only the console's `ifacedecomp.cc` times itself); a few containers are keyed by pointer (multiEntrySet, recmap, maxPrecisionMap), whose order follows the allocation order of one input | yes: four reference runs and ten knob runs, ASLR on in all | the same pinned executable (the guard), its environment the program's | not for identical input bytes | — | excluded unless the input differs (then it is row 3 or 5) |
| 9 | **generated identifiers**: the decompiler's names (`uVarN`, `param_N`, `local_X`, `xStack_X`, `in_`, `extraout_`, `unaff_`) and numbering are native, made in its own order; Java's counters on the path (LocalSymbolMap's unique ids, PcodeDataTypeManager's temporary ids, database keys) are sequential, not time- or hash-based | yes | — | only as an effect | a renumbering (g5-diff says "a renumbering" when masking the numbers makes the function equal): a different set or order of varnodes, so an earlier input difference | not a cause: look before it |
| 10 | **hash-ordered structures on the Java side**: HashMap<Long> (the core types, LocalSymbolMap's symbols encoded into a localdb), HashMap<String> (calling conventions), HashMap<Integer> (PcodeSyntaxTree's refs), identity-hashed sets (DynamicHash's dedup keeps list order; DecompilerUtils' HashSet<Varnode> is the GUI's slices; ClangTokenGroup and the token lists are ArrayLists in stream order) | yes: hash2, hash3 | jdk26u's HashMap translated, content hashes equal (G4 row 8) | no | — | — |
| 11 | **the C printer's options**: G5Export's `DecompileOptions.grabFromProgram` (the program's options, never set here: the defaults, max width 100, indent 2, comment indent 20, C-style comments, PRE/WARN/header comments on, integers best fit) and the "decompile" style, encoded by `DecompileOptions.encode` from constants | yes: env (time zone, locale, user) | no font, locale or tool option is read | no | every function differing in layout (wrapping, indentation, comments present or absent) | if ever, **bug**: an option read differently (Options' property maps) |
| 12 | **float printing**: decompiled float constants are printed by the C++ decompiler (FloatFormat), never by Java's `Double.toString`; no C file of these six holds a float literal | — | not on the path | no | — | — |
| 13 | **thread names and timings** (the decompiler's worker threads, DecompilerDisposer's queue thread) | no | — | never judged | `NAME.threads.txt` | information only (`--threads`) |

## 4. Recognising a difference by section

The export and meta sections: plan/G4-judging.md §4, plus:

| file / section | what produced it | first suspects |
|---|---|---|
| export `:functions` `:convention`, `:signature` (IMPORTED ones: musl-string's memcpy, memmove, memset are `__stdcall`) | Call Convention ID (the decompiler run during analysis on a pool of 2) | §3 rows 1, 2, 4: the process during analysis; the log's "Unexpected exception" |
| export `:bookmarks` WARNING "Could not recover calling convention" | DecompilerCallConventionAnalyzer when `applyTo` fails | the decompile failed in analysis (rows 1, 2) |
| export `:instructions`, `:references` near computed jumps | Decompiler Switch Analysis (jump tables recovered by the decompiler) | as above |
| meta `:analyzers-enabled` / `:tasks-run` lacking "Call Convention ID" or "Decompiler Switch Analysis"; `:extension-points-loaded` lacking `ghidra.app.plugin.core.analysis.Decompiler*` or `ghidra.app.plugin.core.decompiler.DecompilerInitializer` | ClassSearcher over Decompiler.jar (A28's rules) | A28/A30 roots; Decompiler.jar on `java.class.path` (plan/g5.edn) |
| C `:program` line: `:sha256` | `getExecutableSHA256` | the wrong ELF; MessageDigest |
| C `:program` line: `:open false`, `:open-message` | DecompInterface.openProgram: the executable's lookup (Application.getOSFile, the module's `:location`), `Runtime.exec`, registerProgram (pspec, cspec, translator, core types) | rows 1, 2, 3 (the specs' XML) |
| C `:functions`: a function only in A or B | G5Export lists the program's non-external functions | the export's `:functions` (an analysis difference) |
| C function header `:completed` `:valid` `:timed-out` `:failed-to-start` `:error` | DecompileResults | rows 1, 2, 7 |
| C function header `:signature` | the decompiler's prototype from the function's stored signature | the export's `:functions` signature and convention; row 3 |
| C prototype line | as `:signature` | as `:signature` |
| C declarations | the decompiler's locals and their types | row 3 (the types sent), row 9 (names follow) |
| C body: integer constant | the bytes and register values the Java side answered | export `:memory` `:sha256`; row 3 (tracked registers); row 5 |
| C body: a program symbol (`FUN_`, `DAT_`, `s_`, `LAB_`, a name) | getSymbol/getMappedSymbols | export `:symbols`; row 3 |
| C body: string literal | getStringData | row 3 (charsets); export `:data` |
| C body: a warning comment (`/* WARNING: ... */`) | the decompiler meeting bad instructions or flows (the JDK's C has 7, e.g. "Bad instruction - Truncating control flow here") | the bytes or p-code the Java side sent (export `:instructions`, `:memory`) |
| C body: a PRE comment | the program's comments (DecompileOptions includes PRE) | export `:comments` |
| C: indentation, line ends | the decompiler's break tokens; PrettyPrinter, `line.separator` | row 6 |
| C: the same lines in another order | the decompiler's output order follows its input | row 3 (an input in another order), row 10 (excluded) |
| reopened C only | the read-back database | as G4's step 5 |

## 5. Classes, if a difference survives triage

There is none to record now: §2 shows that no environmental source reaches a judged file on the JDK. If one of §2's knobs
reproduces a difference (the JDK run with that setting gives the Go build's digest), propose a class in the GJ1/GJ2 form for
the user to decide. G4's three wordings (identity order, Math, directory order: plan/G4-judging.md §5) stand; G5 adds:

- **(analysis thread order)** "equal but for the order in which the parallel decompile's results were applied in analysis:
  Ghidra applies them in completion order; the JDK with `-Dcpu.core.override=N` gives the Go build's digest." Excluded on
  these six ELFs (serial, wide).
- **(pipe timing)** "the decompiler's answers depend on when its pipe's bytes arrive: the JDK with the slowpipe decompiler gives
  the Go build's digest." Excluded on these six ELFs (slowpipe); it would also be a Ghidra bug worth reporting, since the
  protocol is framed.
- **(slow host)** a timeout (`:timed-out true`) is not classed: the functions take milliseconds on the JDK, and a 60 s timeout
  in the Go build is a stall (§3 row 2) until shown otherwise.

The judge takes such a class as G1's took GJ2: a second reference digest from the knob's JDK run (`ref/decompile-jdk26.edn`
gaining, for example, `:decompile-sha256-KNOB`), an ELF passing "as CLASS" when its digest equals the knob's and the two
references differ, its negative control each ELF held to its neighbour's knob digest.

## 6. Splitting the analysis from the decompile (proposed, not built)

When the export is equal and the C differs, the quickest split is a crossed run: the JDK's G5Export over the Go run's saved
project (`WORK/runs/NAME/project`, kept by `bin/run-g4`'s `run_elf`), and the Go build's over the JDK's. A launcher that opens a
project and runs `G5Export.write` on each saved program (G5Headless's `--reopen` half alone, as its own class beside it:
G5Headless must stay G4Headless rewritten) would answer it in seconds on the JDK. If the JDK's C over the Go build's database
equals the JDK's own C, the database is right and the Go build's decompile path (rows 1, 2, 5, 6) is wrong; if it equals the
Go build's C, the database differs in something the export does not record (row 3). Build it only if a difference needs it.

## 7. `bin/g5-diff`

- `bin/g5-diff REF RUN` (directories or two files of one kind); `--all`, `--ignore` (bin/g4-diff's sections and `:c`,
  `:c-header`, `:c-body`), `--dev-meta`, `--threads` (its header).
- The export and the meta go to `bin/g4-diff` file by file (its normalisations: N1 in `threads.txt` only).
- The C has no normalisation: nothing in it varies on the JDK (§2). The masking of generated names' numbers is a diagnosis
  ("a renumbering"), never applied to the verdict.
- `--self-test DIR` (exit 0 when all hold), run over `work/g5/ref/analyze/release/out` (on its largest C, musl-string):

  - the reference against itself shows nothing (6 of 6 ELFs equal, every pair);
  - a space added to a C line (memset's line 11) is found at that line of that function, with its file line;
  - a generated name renumbered through a function (memset's `bVar4` made `bVar9`) is found as a generated name, in the
    declarations, and named "a renumbering";
  - a function deleted (`entry`) is found as "only in A" at its header line;
  - two declarations swapped are found as "the same lines in another order", the first moved line a declaration;
  - a timeout crafted (`:completed false`, `:timed-out true`, the C emptied) is found by its header fields, the hint naming
    the GTimer;
  - an integer constant changed (`entry`'s 10 made 11) is found as an integer constant;
  - a float constant's last digits (0.1 against 0.1000000000000001, crafted on both sides: these C files hold no float) are
    found as a float constant, the hint naming the decompiler's FloatFormat;
  - the program line's `:sha256` changed is found in `:program` (and the functions still compared);
  - a call renamed (`put_str(` made `FUN_00badbad(` in `entry`) is found as a program symbol, the hint naming getSymbol;
  - `--ignore :c` leaves a C change out but still exits 1;
  - in directories, a change only in `reopen/musl-string.decompile.edn` is found there, the first C equal, and the summary
    line names `musl-string (reopen-decompile)`;
  - the export's first COPY made COPx is found by `bin/g4-diff` in `:instructions`, field `:pcode`;
  - a missing `NAME.decompile.edn` is reported absent.

- On the JDK's own runs:

  - run1 and run2 (development mode) against release with `--dev-meta`: 6 of 6 ELFs equal, every pair (exit 0);
  - without `--dev-meta` their metas differ, first "only in B: aQute.bnd.annotation.plugin.BndPlugin" (G4's mode control);
  - the real analyzeHeadless (`work/g5/ref/headless/out`): exports and C equal 6 of 6; its metas differ by the three script
    providers it loads (`JavaScriptProvider`, `JythonStubScriptProvider`, `UnsupportedScriptProvider`), and it writes no
    reopened copies (reported absent);
  - the input mutants (`analyze/mutant-inputs`, `analyze/ret-inputs`): the program line's `:sha256` differs; on G4's mutant
    musl-string "the functions, their headers and their C are equal" (plan/G5.md §3: informative); on the RET mutant calls'
    `entry` loses its body (C 19|8 lines, the first difference a declaration only in A);
  - §2's ten knob runs: each 6 of 6 equal.

## 8. The scripts this branch changes

- `bin/ref-g5.d/knobs/run` (new) sources `bin/ref-g5` with `REF_G5_LIB=1`, as `bin/ref-g5` sources `bin/ref-g4` with
  `REF_G4_LIB=1`. So `bin/ref-g5` gains the guard (no step run when sourced), and both scripts find their repository from
  `${BASH_SOURCE[0]}` in place of `$0` (the same directory when run, the right one when sourced from `bin/ref-g5.d/knobs/`).
- `bin/ref-g5.d/knobs/slowpipe.py` (new): the slowpipe knob's relay.
- `bin/g5-diff` (new) calls `bin/g4-diff` for the export and the meta.
- No Arbace change is proposed: nothing found in jrt needs a fix for G5 (`line.separator` "\n", the default charset UTF-8,
  `availableProcessors` Go's `NumCPU`: the analysis pool of 2 as on the JDK).
