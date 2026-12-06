# G5's preflight (2026-12-06, before the first build at 19:00Z)

What G5's first Go build (plan/G5.md §5) will meet, read and checked without a build: the Decompiler module's classes under
G4's pruning and rules (§1), the process path on Arbace's jrt (§2), the decompiler executable's surroundings (§3), and the
plan changes this branch carries (§4). Arbace at n2-1205 `0e0931edf` (worktree g5-preflight-1206); the tools' host
`n2-1205/.tmp/g4-host-arbace` (SHA-256 `9fcd208b49658472…`); Ghidra 12.2 as pinned; the JDK jdk26u's own build.

## 0. Predicted failures, ranked

1. **Certain: G5's branch builds G4's old plan.** `g5a` (7b7f33e) forked from `g4a` at 699d106 and lacks g4a's five later
   commits (7a524b4, 497dce1, bca808c, 97324a2, bcf331a). `bin/run-g5` sources this branch's own `bin/run-g4` and
   `plan/g4.edn`, so G5's program would have no `:roots :entry :prune true` (j2g analyzes every class of the fourteen modules),
   no java.desktop subset (A32), no felix class jar, relative run directories (the fifth try's stop: "application.tempdir is
   not an absolute path"), no `:names-in` for the serial filters (its stop: "Invalid remote interface
   ghidra.framework.remote.RemoteRepositoryHandle") and no A28 note. **Fix (on this branch):** `origin/g4a` (bcf331a) merged,
   no conflict.
2. **Certain after the merge: `bin/run-g5 plan` exits 1**, "log4j-core comes before its dep commons-lang3". Its order check
   covered every module, and since 7a524b4 log4j-core depends on commons-lang3, which G4's `:add-modules` puts later (Arbace's
   java-project accepts that order: `bin/java-project plan` resolves G4's and G5's plans). Worse than a stop: `run-g4`'s plan
   step has already written G4's program.edn into `WORK/program` (`:main-class G4Headless`, 13 modules), and `run-g5 analyze`
   and `build` re-plan only when program.edn is missing, so a `build` after the failed `plan` would build G4's program under
   G5's name. **Fix (on this branch):** the check covers the modules plan/g5.edn inserts or replaces (Decompiler, g5demo).
   With it `run-g5 plan` writes G5's program (14 modules located, `:main-class G5Headless`, `:roots :entry`, `:prune true`,
   `:roots-by` with `:names-in`, `:resource-shadow`), the census's 176 classes check, `bin/java-project plan` resolves it (exit
   0), and `run-g5 selfcheck` passes (JDK outputs status 0, one C line changed status 1, the flipped decompiler refused).
3. **`run-g5 analyze` measured the wrong thing:** it was a copy of the old `run-g4 analyze` without `--own-roots entry
   --prune`. The build was unaffected (`bin/arbace-go --build-program` takes them from program.edn). **Fix (on this branch):**
   the two options, as `run-g4 analyze` has them.
4. **Noise, not a failure (shared with G4):** under `--prune`, ClassSearcher's `Class.forName` of a suffix-named class that is
   not a concrete extension point (pruned) throws ClassNotFoundException; Ghidra logs "Error loading class ..." and counts it a
   false positive, as the JDK counts the loaded class "not of interest", so the meta's `:extension-points-not-of-interest` is
   the same. The Decompiler module has no such class among the suffixes a headless run queries.
5. **Cost, not a failure (shared with G4):** A28's glob `$ghidra/Ghidra/*/*/data/ExtensionPoint.manifest` reads the pinned
   tree's 22 manifests (74 suffixes: Debugger's, VersionTracking's `Validator` ...), not the run tree's 14 modules'. With the
   Decompiler module it roots DecompilePlugin and the four hover plugins (`Plugin`), CppExporter (`Exporter`) and, if they are
   extension points, DecompilerValidator and DecompilerParameterIDValidator, so the decompiler's GUI (DecompilerProvider,
   DecompilerPanel ...) is analyzed and translated, Swing outside the world. A narrower glob (the 14 modules' manifests) is G4's
   decision; G5 changes nothing here.

No class of the Decompiler module is predicted missing (§1), and no gap was found in the process path (§2) or in what the
decompiler executable is given (§3).

## 1. The Decompiler module's classes under `--prune` and the rules

- **How the JDK reaches them** (census/g5.edn `:new`, 60 Decompiler classes, release mode):
  - `decompiler.DecompilerInitializer` by ClassSearcher (`ModuleInitializer extends ExtensionPoint`; Generic's manifest's
    `Initializer`), loaded at start (calls.classlog line 2842); its `run()` registers `DecompilerCommentsActionFactory` with
    PluggableServiceRegistry (a constructor in its code);
  - DecompilerCallConventionAnalyzer, DecompilerSwitchAnalyzer, DecompilerFunctionAnalyzer by ClassSearcher (`Analyzer`, Base's
    manifest), all three concrete AbstractAnalyzer subclasses;
  - the rest by code: G5Export names DecompInterface, DecompileOptions, DecompileResults and DecompiledFunction;
    DecompInterface names DecompileProcess, DecompileProcessFactory, DecompileCallback, DecompilerDisposer, the Clang tree;
    the analyzers name the parallel decompiler, `DecompilerParallelConventionAnalysisCmd` and DecompilerUtils.
- **The rules root what ClassSearcher finds:** A28's `:subtype-of ghidra.util.classfinder.ExtensionPoint :concrete true` with
  the manifests' suffixes (read from the files since Arbace's 73499fc3e) takes DecompilerInitializer and the three analyzers
  (Decompiler is a program module; Decompiler.jar is on `java.class.path` and in the tree, so A18's scan lists its entries).
- **Data files that name classes:** none in the module. `data/` holds `decompiler.theme.properties` (colors and fonts) and
  `src/main/resources` two PNGs and a GIF; the module has no Class.forName, ServiceLoader or ClassSearcher call of its own
  (grep over its 207 sources). The decompiler process reads nothing by class name either: `registerProgram` sends the pspec,
  cspec, translator and core types as text (§3). `BasicCompilerSpec.buildInjectLibrary`'s forName of a language's
  `pcodeInjectLibraryClass` is G4's path, unchanged by G5.
- **Reachability check:** a token closure over the fourteen modules', ANTLR's, JavaCC's and the demo's sources (simple names,
  coarser than A30's scope-aware resolution) from G5Headless, G5Export, DecompilerInitializer and the three analyzers alone
  reaches all 157 Ghidra and demo classes of the census's `:new` (DecompileProcess ← DecompInterface ← G5Export;
  DecompilerParallelConventionAnalysisCmd ← DecompilerCallConventionAnalyzer). A30 resolves the same code references, so every
  class the JDK loads by code is kept; the classes loaded by name are A28's.
- **java.base:** the 19 census classes are ProcessImpl's path; 17 are in jdk/forms, ProcessStartEvent and
  StackTraceElement$HashedModules are `:jdk-not-in-go-build` with their reasons (plan/g5.edn). The JDK's world is not pruned
  by A30.
- **Missing classes predicted: none.** Fixes: none needed for the module.

## 2. The process path on Arbace's jrt

**Read** (jdk26u at baf63fb, `/root/jdk26u`; Arbace at 0e0931edf):
- `Runtime.exec(String[])`: `overlay/jdk/java.base/jdk/internal/jrt/RuntimeExec.java` → `ProcessBuilder.start`, the variant
  `overlay/jdk/variants/ProcessBuilder.ae` jdk26u's start without the JFR event and the logger (the IOException text the
  same).
- `ProcessImpl` (`overlay/jdk/variants/ProcessImpl.ae`): `start` is jdk26u's line for line (argument block, environment
  block, redirects, `toCString`); `forkAndExec` calls jrt's `hostForkAndExec`; `initStreams` and `destroy(boolean)` are
  jdk26u's LINUX branches (ProcessPipeOutputStream/InputStream over the pipes, the completion's `handle` setting `exitcode`,
  `hasExited`, `signalAll`, then `processExited` on the three streams; destroy under the lock unless `hasExited`, then the
  three streams closed). `waitFor(long, TimeUnit)` and `isAlive()` are jdk26u's, untranslated by a variant.
- `go/arbace/jrt/process.ae`: the program's search as musl's execvp (a path with a slash run directly: DecompileProcess's
  absolute `exepath`), the env block null → the program's environment, dir null → its working directory, the pipes entered in
  jrt's file table, `IOE_FORMAT`'s texts with musl's strerror; `waitForProcessExit0` waits on the host's reaping goroutine,
  `destroy0` signals the child through the host's handle (SIGTERM, SIGKILL when forced), `isAlive0` from /proc.
- `go/arbace/jrt/hostproc_linux.ae`: `os.StartProcess` (clone with CLONE_VFORK; the child's ends dup'ed, the program's ends
  close-on-exec, so a second decompiler never inherits the first's stdin), `os.Pipe`; a goroutine per child reaps it (pidfd);
  the JDK's status encoding (exit status, or 0x80 + signal: 143 for SIGTERM); `procPipe` reads give EOF for an end another
  thread closed, writes "Broken pipe"/"Stream Closed" as the JVM's, `available` by FIONREAD.
- `ProcessHandleImpl` variant: the reaper a cached pool of daemon threads; `Process` variant: the pipe streams without
  Blocker.
- DecompileProcess's use (Decompiler `DecompileProcess.java`): `exec`, `waitFor(200 ms)`, `isAlive`, `getErrorStream()` only
  on a failed start; writes through the BufferedOutputStream (`write(byte[])`, `CachedEncoder.writeTo`) flushed before every
  blocking read (`readToResponse`, after each query's reply); reads byte by byte (`readToBurst`, `readToBuffer`,
  `ByteIngest.ingestStreamToNextTerminator`), -1 → "Decompiler process died"; the timeout a GTimer (java.util.Timer, A33)
  running `dispose()`, which queues `destroy()` and the two streams' close on DecompilerDisposer's ConcurrentQ thread.
  Nothing calls `Thread.interrupt` on the reader; the `waitFor`'s InterruptedException path only re-sets the flag.

**Divergences from jdk26u found: none** that DecompileProcess can see. **Gaps: none.**

**Proved on an existing executable** (the tools' host above, the interpreted level: `test/java/run.ae`, the test class
interpreted, the JDK classes the executable's compiled ones, jrt's process natives among them), against the JDK's runs of the
same sources, `plan/g5-preflight/`:
- `dpx.Main` (A38, plan/G5.md §5's proposal) against `/bin/cat`: `exec(String[])`; `waitFor(200 ms)` false on the live child,
  `isAlive` true; the streams ProcessPipeInputStream/OutputStream; a command (bursts 2 and 3 around three frames, one of 60,000
  bytes of every value but NUL) written, flushed and read back with DecompileProcess's `readToBurst`; 500 query-sized round
  trips, write-flush-read; `destroy()` (not forced) while the child blocks on stdin: `waitFor` 143, `exitValue` 143, `isAlive`
  false, a read and a write after it "Stream closed"; a child that ends on its own (`sh -c`): its burst, then -1 → "Decompiler
  process died", status 3; a missing executable: "Cannot run program ...: Exec failed, error: 2 (No such file or directory)".
  **Arbace's output = the JDK's, byte for byte** (`ref/main-jdk26.out`, `ref/main-arbace-interp.out`).
- `dpx.Decomp` against **the pinned decompiler** (`run-g5 tree`'s copy, SHA-256 `7530b93e…` as `pin/decompile-g5.edn`):
  started as DecompileProcess starts it; an unknown command answered "Bad command: bogusCommand" (bursts 6, 16, 17, 7);
  `flushNative` for architecture 0 answered with DecompileProcess's exception path (bursts 6, 10, `decompiler`, "No
  architecture registered with decompiler", 11); stdin closed → the decompiler exits by itself (status 1), stdout at -1; a
  second one destroyed while it blocks on stdin → 143. **Arbace's output = the JDK's, byte for byte**
  (`ref/decomp-jdk26.out`, `ref/decomp-arbace-interp.out`).
- **Control:** `dpx.Decomp` against `/bin/true` (a "decompiler" that exits at once) gives other output and status 1 on both
  (`waitFor(200 ms): true, isAlive false`, then `IOException: Stream closed` from ProcessBuilder$NullOutputStream: the reaper's
  `processExited` swapped the stdin stream, as on the JDK), so the comparison is sensitive.

To repeat (light, seconds):
```
J=/root/jdk26u/build/linux-x86_64-server-release/images/jdk; D=$WORK/tree/ghidra/Ghidra/Features/Decompiler/os/linux_x86_64/decompile
$J/bin/javac -d classes plan/g5-preflight/src/dpx/*.java && $J/bin/java -cp classes dpx.Main && $J/bin/java -cp classes dpx.Decomp $D
REPR_JAVA_EXE=<javac's tool> $ARBACE/bin/repr-java read forms plan/g5-preflight/src
ARBACE_PATH=$PWD/forms $EXE $ARBACE/test/java/run.ae $PWD/forms dpx.Main;  ARBACE_PATH=$PWD/forms $EXE $ARBACE/test/java/run.ae $PWD/forms dpx.Decomp -- $D
```
(javac's tool here: `/root/arbace/.tmp/gate-exe/javac-9ca3867c019561db2d88/arbace-javac`.) G5's own executable is built from
the same jrt sources, so the build carries this path; what it adds is j2g's reach over ProcessImpl's classes, which the census
check covers.

## 3. The decompiler executable's surroundings

- **Lookup:** `DecompileProcessFactory.getExePath` → `Application.getOSFile("decompile")`: first the caller's module
  (`getMyModuleRootDirectory`: the class older than Application on the stack, DecompileProcessFactory; its module by
  `getModuleForClass`, which needs the Decompiler module's `:location`, `$tree/Ghidra/Features/Decompiler/lib/Decompiler.jar`:
  in plan/g5.edn, G4's lesson), `build/os/linux_x86_64` then `os/linux_x86_64`; else every module. `Platform.CURRENT_PLATFORM`
  is LINUX_X86_64 from `os.name` Linux and `os.arch` amd64 (jrt's `osArch`: GOARCH; Ghidra's Architecture.X86_64 takes
  "x86_64" and "amd64"). The run tree (`run-g5 tree`, a copy of `bin/ref-g5`'s release tree) has
  `Ghidra/Features/Decompiler/{Module.manifest,data,lib/Decompiler.jar,os/linux_x86_64/decompile}`, the executable mode 755 (cp
  -a) and as pinned (the guard before each ELF). `exepath` is `File.getAbsolutePath()`, so the exec does not depend on the
  relative class path.
- **Working directory and environment:** `Runtime.exec(String[])` passes neither, so the child inherits the program's, as on
  the JDK: the run directory `WORK/runs/NAME` (bin/run-g4's `run_elf`). The decompiler reads no environment variable in
  `ghidra_process.cc`'s mode (SLEIGHHOME is the console's) and no file: `registerProgram` sends the pspec XML (read by the Java
  side from x86's `data/languages`, G4's path), the cspec, the translator (`encodeTranslator`, from the loaded `.sla`) and the
  core types over the pipe. It needs only its shared libraries (musl's loader, libstdc++.so.6, libgcc_s.so.1:
  pin/decompile-g5.edn), the host's, the same as the JDK run's.
- **The module's data files:** `decompiler.theme.properties` only (the GUI theme's defaults, in the tree as in the JDK's).
  Nothing the decompile reads is missing from the tree.

## 4. Plan changes on this branch (g5-preflight-1206), for tonight

1. `Merge g4a (bcf331a) into G5` (no conflict): G4's plan as tonight's G4 build has it.
2. `bin/run-g5`: the plan's module-order check covers only the modules plan/g5.edn adds or replaces (§0 item 2); `analyze`
   passes `--own-roots entry --prune` (§0 item 3).
3. `plan/g5.edn`: its comment no longer says the modules are rooted whole (`:roots :all`); it names G4's roots and A28's.
4. `plan/G5-preflight.md` (this file) and `plan/g5-preflight/` (the two programs, the JDK's and Arbace's outputs, the control).

No Arbace change: the gate key does not move.
