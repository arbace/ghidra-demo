# G4's judging guide (2026-12-06, branch g4-judging-1206, off g4a)

How to explain each difference between the Go build's G4 outputs and the JDK's quickly, and decide whether it is a bug to fix
or a class to record. `bin/run-g4 judge` gives the verdict (SHA-256 equality, plan/G4.md §5.3). This guide and `bin/g4-diff`
explain the verdict. plan/G4.md §5.3's rule stands: the target is 6 of 6 equal, and any difference is triaged (A37) before a
class is proposed. A class is the user's decision, as GJ1 and GJ2 were for G1.

## 1. The procedure

1. `bin/run-g4 judge`. Note which of export, reopened export and meta differ for each ELF, and the status.
2. Before any diff, read the run's log, `WORK/runs/NAME.log`, and Ghidra's own log,
   `WORK/runs/NAME/settings/*-ghidra/*/application.log`:
   `grep -nE 'j2g: |Analyzer Error|Exception|ERROR|Error loading class|could not be loaded' NAME.log`.
   - A j2g stub throws `UnsupportedOperationException("j2g: ...")`. That is a RuntimeException, and Ghidra catches most of
     them: AutoAnalysisManager logs "Analyzer Error ... Analysis Task: X - j2g: ..." and goes on. The analyzer's work is then
     missing from the export, but its task is still in `:tasks-run`.
   - "Error loading class" from ClassSearcher is expected for the 17 refused classes outside A30's closure (plan/G4.md §5.1,
     A28's note). Any other name is an extension point the program lacks.
   - A status other than 0 with no export: the run stopped. That is a launch or runtime fault, not a judging question.
3. `bin/g4-diff REF RUN`. REF is the store's `work/g4/analyze/release/out`: the release-mode reference, whose meta is the
   judged one and whose exports equal every other reference run's. RUN is `work/run-g4/runs/out`.
   - It prints each pair's first real difference: the section, the item (its address), the fields that differ, and where to
     look.
   - `--all` lists every difference, with each section's counts.
   - `--ignore :data,:symbols` looks past a difference already triaged. One fault usually shows in several sections, for
     example a missing string as `:data`, `:symbols` and `:references`.
4. Find the earliest cause. The sections are listed in §4 roughly from cause to effect: `:memory`, then `:instructions`, then
   `:functions` and `:references`, then `:symbols`, `:data` and `:datatypes`. In the meta: `:extension-points-loaded`, then
   `:analyzers-*` and `:tasks-run`. Fix the earliest difference first; its effects usually go with it.
5. If export equal but the reopened export differs: the save and the read back (the database's buffer files,
   `LocalBufferFile`, `RandomAccessFile` and `FileChannel`: A34), not the analysis.

## 2. What the JDK itself shows (the controls, all over the six ELFs)

Every run below is the release route of `bin/ref-g4`'s `run_one` (the release layout's class path, `jvm_common`, a fresh
project and home for each ELF), with the extra JVM options named. Each is compared with `work/g4/analyze/release/out`
(exports, reopened exports and metas). They were run on 2026-12-06; `bin/ref-g4.d/knobs/run OUT NAME FLAGS...` repeats any of them (the
oracle tier, by hand, under the user's approval of 2026-11-10) and ends with `bin/g4-diff` against the reference. Each JVM ran 9-16 s (`-Xint` 41-47 s) at 0.24-0.48 GiB.

| control | what it changes | exports, reopened, metas |
|---|---|---|
| run2 (ref-g4 controls) | nothing: determinism | 6/6 equal |
| moved (ref-g4 controls) | the tree at another path, so different absolute paths and `ClassFileInfo` hashes | 6/6 equal |
| narrow (ref-g4 narrow) | no jdk.charsets, no jdk.localedata | 6/6 equal |
| release (ref-g4 controls) | release mode | exports 6/6 equal; meta = dev meta less 112 third-party extension points |
| hash2 | `-XX:+UnlockExperimentalVMOptions -XX:hashCode=2`: every identity hash is 1 | 6/6 equal |
| hash3 | `-XX:hashCode=3`: identity hashes from one global sequence, as jrt's are | 6/6 equal |
| nomath | `-XX:+UnlockDiagnosticVMOptions -XX:-InlineMathNatives`: no Math intrinsics or stubs, so the JDK's `Math` = `StrictMath` = jrt's (GJ2) | 6/6 equal |
| env | `TZ=Pacific/Kiritimati LC_ALL=C`, `-Duser.timezone=Pacific/Kiritimati -Duser.name=g4other` (the project's OWNER and the settings directory both changed) | 6/6 equal |
| xint | `-Xint`: 41-47 s a run against 9-16 s, so the timers and the analysis interleave differently | 6/6 equal |
| sortlist | `--patch-module java.base=` a `java.io.UnixFileSystem` whose `list` sorts its result, as jrt's `File.list` does (Go's `os.ReadDir`) | 6/6 equal |
| gcstress | `-XX:+UseSerialGC -Xmn8m -XX:SoftRefLRUPolicyMSPerMB=0`: a young collection every few MB, weak and soft references cleared eagerly | 6/6 equal |

So no identity hash, `Math` last bit, time zone, user name, path, extended charset, locale, timing, File.list order or
collection timing reaches a judged file on the JDK. A difference in the Go build is therefore not explained by any of them. It
is jrt or j2g doing something the JDK does not, or the program lacking something.

## 3. The sources, ranked by how likely each is to make an export differ

"JDK stable" says whether the JDK's own runs and the controls of §2 agree. "jrt" says whether jrt behaves as the JDK does,
from reading Arbace's `go/arbace/jrt`, `overlay/jdk` and `jdk/forms` (n2 9d841f72b).

| # | source | JDK stable | jrt | reaches a judged file | what it would look like | verdict |
|---|---|---|---|---|---|---|
| 1 | **a class or member the program lacks** (j2g stubs, A30 pruning, a refused class) or a runtime fault caught by Ghidra | n/a | n/a | yes, through swallowed exceptions | the log's `j2g:` / "Analyzer Error"; in the meta an extension point moved from `:extension-points-loaded` to `:extension-points-not-of-interest`, or an analyzer missing from `:analyzers-enabled`; in the export a missing run of `:instructions`, functions without their stack variables, missing `:data` strings or `:references` | **bug**: fix the roots (A28/A30, plan/g4.edn) or jrt, with a fixture |
| 2 | **thread scheduling and timers**: the program's private event queue (`DomainObjectChangeSupport`'s GhidraTimer, 25 ms then 500 ms) delivers events either on the timer thread or at AutoAnalysisManager's flushes. The analysis pool has one thread (`cpu.core.limit` 1) | yes, also under `-Xint` (§2) | Timer, executors and locks are the JDK's code translated, over jrt's threads and monitors; the speed differs | not on the JDK, even 4x slower | items present/absent in `:functions`, `:references` or `:data` without any exception in the log; run-to-run variation in the Go build itself (run it twice) | **bug** if the Go build varies (jrt's monitors/wait/notify or volatile); if it is stable but differs, triage as 1 |
| 3 | **GC and weak references**: listener `WeakSet`s, `DBObjectCache` | yes, also under gcstress (§2) | jrt clears a WeakReference when Go's GC collects the referent. It never clears a SoftReference, as the JDK with a 4 GiB heap does not either | not on the JDK | as 2, often a listener lost: analysis not triggered for a set | **bug** (a weakly held object the program still needed: jrt's reference.ae) |
| 4 | **File.list order** (Ghidra's `GModule.accumulateDataFilesByExtension`, `ModuleUtilities`' module scan, data files by extension) | yes: readdir order, the same on any copy on the same ext4 (the hash order of the names) | **differs**: jrt sorts (`UnixFileSystem_HostList` uses Go's `os.ReadDir`) | not on the JDK (sortlist, §2) | a different `.gdt`, `.ldefs` or noreturn list taken first: `:datatypes` or `:functions`' `:noreturn` | if it ever shows, **bug**: make jrt's `list0` return directory order (`(*os.File).Readdirnames`), see §6 |
| 5 | **Character and charset decoding** in string analysis (ASCII Strings' validity checks, `StringDataInstance`, UTF-8 decoding with replacement) | yes (narrow: without jdk.charsets) | jrt's `Character` and the base charsets are stand-ins (`standin_character.ae`, `standin_charset.ae`); the six ELFs' strings are ASCII | unlikely | a `:data` `/string-*` item present/absent or its `:value` with different `\uXXXX`/U+FFFD, and its `s_`/`DAT_` symbol | **bug** (jrt's tables) |
| 6 | **Math** (GJ2: jrt's `Math` is `StrictMath`). Reached by ASCII Strings' n-gram scores (`NGramUtils`, `Math.log10`), `AddressTable.getThresholdRunOfValidPointers` (`Math.log`, `Math.pow`: ceil(log(1e-9)/log(bytes/2^64)) ≈ 0.57 on these ELFs, far from an integer) and AddressSet's union strategy (same result either way) | yes | differs in the last bit (recorded, GJ2) | **no**: nomath = reference on 6/6 | — | it cannot explain a difference on these six ELFs. If the JDK with `-XX:-InlineMathNatives` ever gives the Go build's export, propose a GJ2-like class (§5) |
| 7 | **identity hash codes**: `Object.hashCode`, `Enum`, `Class`, lambdas as HashMap/HashSet keys; `toString()` with `@hash` | yes (HotSpot seeds its xorshift from a fixed seed) | values differ (jrt: one global sequence, mixed; deviation V3), iteration over identity-keyed maps differs | **no**: hash2 and hash3 = reference on 6/6; no `@` in any judged file | `ClassName@1b6d3586` in a text field, which would also be a dispatch fault | an `@hash` in a judged file is a **bug** (a `toString` not reached); an order alone cannot come from here |
| 8 | **HashMap/HashSet over content-hashed keys**: String, Address (`GenericAddress`: space hash and offset), records (`ClassFileInfo`) | yes | **matches**: `HashMap` is jdk26u's translated (`jdk/forms/java/util/HashMap.ae`); `String.hashCode` is s[0]*31^(n-1)... over UTF-16 units (string.ae); j2g's record `hashCode` is ObjectMethods' 31*h+c (decls.ae) | no: the export sorts everything it iterates | — | — |
| 9 | `Set.of` / `Map.of` iteration (`ImmutableCollections.SALT32L` from `System.nanoTime`) | yes: random on the JDK, and 11+ runs agree | the same code translated: random too | no | — | — |
| 10 | **UniversalIDs** (`UniversalIdGenerator`: `currentTimeMillis`), temp file names (`SecureRandom`), database record keys, domain file IDs, program IDs | yes: all differ between JDK runs, which agree | the same code | no: not exported (G4Export writes no keys, IDs or times) | — | — |
| 11 | timestamps, dates, the user and host name, absolute paths | yes (env, moved) | jrt's own `user.name`, clock and paths | no: not exported; extension points' modules are written by directory name | — | — |
| 12 | `Double.toString` | — | jrt: Go's shortest digits with the JDK 19+ rules (two digits when the shortest has one; plain for 1e-3 ≤ \|d\| < 1e7), numconv.ae | no: no float in any judged file (only `segment_1.1`, a name) | — | — |
| 13 | `String.format` and locale | yes | `user.language`/`user.country` en/US in the program's properties, as the JDK's; G4Export formats only `%04x`/`%02x` | no | — | — |
| 14 | `System.nanoTime`-based decisions | yes | — | none found on the path (AutoAnalysisManager only times tasks; `-Xint` changes every duration) | as 2 | as 2 |
| 15 | `NAME.threads.txt` (thread names; pool and log4j numbering differs between JDK runs: `Log4j2-TF-1`/`TF-2`) | no | — | **never judged** | — | information only (`bin/g4-diff --threads`, N1) |

## 4. Recognising a difference by section

| section | what produced it | first suspects |
|---|---|---|
| `:program` | the import: ElfLoader, the opinion (`x86.opinion`, `.ldefs`), `getExecutableSHA256` | MessageDigest (jrt digests), language/compiler choice |
| `:memory` | ElfLoader's blocks; `:sha256` over the block's bytes | FileBytes/ByteProvider, the database's buffers (A34), MessageDigest |
| `:instructions` | Sleigh's decode (G3 passed 88/88 on the same `.sla`), `PcodeOp.toString`, flows | a missing run is the disassembler stopped (an exception) or a flow not followed |
| `:functions` | Create Function, Stack, Non-Returning (`ElfFunctionsThatDoNotReturn`), Apply Data Archives (generic_clib_64.gdt), the `.cspec` | an analyzer's exception (log); the `.gdt` read (packed DB, jrt's Inflater) |
| `:references` | Operand/Data Reference, ELF Scalar Operand References, Create Address Tables, ElfLoader's IMPORTED | an analyzer's exception |
| `:symbols` | ElfLoader's symbol table and the analyzers' labels | the names follow what was created: usually an effect, not a cause |
| `:data` | ElfLoader's structures, ASCII Strings, Data Reference | §3 rows 5 and 6 (row 6 excluded by nomath) |
| `:datatypes` | the program's DataTypeManager, types from the archive | the archive's read; a `.conflict` suffix is a different resolve order |
| `:comments` | ElfLoader's EOL comments | text building |
| `:bookmarks` | analyzers' bookmarks (one "Error"/"Bad Instruction" each in p4-hello and loop-sum on the JDK: "Could not follow disassembly flow into non-existing memory", "Maximum run of repeated byte instructions exceeded") | an extra "Error" bookmark names the analyzer that failed |
| meta `:extension-points` | ClassSearcher's scan of the 13 module jars (JarFile over `java.class.path`, ExtensionPoint.manifest suffixes) | A29: JarFile entries, the module named from the jar's path (`MODULE/lib/MODULE.jar`, plan/G4.md §1.2) |
| meta `:extension-points-loaded` / `-not-of-interest` | `Class.forName` of each found name (A18) | a name moved from loaded to not-of-interest is a class the program lacks: A28/A30 roots |
| meta `:analyzers-enabled` / `-disabled` / `:tasks-run` | ClassSearcher's Analyzer instances, the analysis options | an analyzer missing: as above. A task missing while its analyzer is enabled: it was never scheduled (row 2 or 3) |
| meta `:modules`, `:ghidra`, `:release` | the Application layout and application.properties | the tree (`bin/run-g4 tree`), canonical paths |

## 5. Classes, if a difference survives triage

There is none to record now: §2 shows that no environmental source reaches a judged file on the JDK. If a difference is
reproduced on the JDK by one of §2's knobs (for example, the JDK run with that option gives the Go build's digest, as G1's GJ2
was proven with `-XX:-UseLibmIntrinsic`), propose a class in the GJ1/GJ2 form for the user to decide:

- **(identity order)** "equal but for the order of identity-hashed sets: the JDK's order is HotSpot's identity hashes, which
  Java leaves unspecified; the JDK with `-XX:hashCode=N` gives the Go build's digest." This is excluded on these six ELFs
  (hash2, hash3).
- **(Math)** "a recorded divergence (GJ2): `Math.X`'s last bit decides SECTION ITEM; the JDK without its Math intrinsics
  (`-XX:-InlineMathNatives`) gives the Go build's digest." This is excluded on these six ELFs (nomath).
- **(directory order)** "File.list's order, which Java leaves unspecified: the JDK with a sorted `UnixFileSystem.list` gives
  the Go build's digest." This is excluded on these six ELFs (sortlist). The better answer is §6's fix, not a class.

The judge would take such a class as G1's took GJ2: a second reference digest from the knob's JDK run (`ref/analyze-jdk26.edn`
gaining for example `:export-sha256-KNOB`), and an ELF passing "as CLASS" when its digest equals the knob's and the two
references differ. Its negative control holds each ELF to its neighbour's knob digest.

## 6. The one jrt divergence found, and its fix if ever needed

jrt's `File.list` (`go/arbace/jrt/filesystem.ae`, `UnixFileSystem_HostList_String__String1_native`) returns names sorted,
because `OSHost.ReadDir` uses Go's `os.ReadDir`, which sorts. The JDK's `list0` returns readdir order. Java leaves the order
unspecified, and on these runs it does not reach a judged file (sortlist), so nothing is changed now. If a later program
shows it, the fix is small and generic: open the directory and use `(*os.File).Readdirnames(-1)`, which keeps getdents'
order as the JDK's `readdir` loop does. Its unit test lists a directory whose creation order and hash order differ from the
sorted order and compares against `getdents`. The box's host (`hostbox_tamago`) would keep its own order. jrt's NIO
`DirectoryStream` already keeps directory order (`UnixNativeDispatcher_Readdir0`, getdents).

## 7. `bin/g4-diff`

- `bin/g4-diff REF RUN` (directories or two files); `--all`, `--ignore`, `--dev-meta`, `--raw`, `--threads` (its header).
- Normalisations: only N1, thread numbering in `NAME.threads.txt`. The export and the meta have none, because nothing in them
  varies on the JDK. A class the user records later becomes a named rule there, printed whenever it applies.
- `--self-test DIR` (exit 0 when all hold), run over `work/g4/analyze/release/out`:
  - the reference against itself shows nothing;
  - plan/G4.md §4's tampered line (the first COPY made COPx) is found in `:instructions` at its address, field `:pcode`;
  - a deleted reference is found as "only in A" at its line;
  - a loaded extension point moved to not-of-interest is found, and with `--all` in both sections;
  - `:program`'s `:compiler` changed is found by field;
  - `--ignore` leaves a change out but still exits 1.
- On the JDK's own runs:
  - run1 against run2, moved and narrow: every pair equal (exit 0, `--threads` too);
  - release against run1: exports equal; metas equal with `--dev-meta` (112 third-party extension points dropped);
  - without `--dev-meta` the metas differ, the first difference "only in B: aQute.bnd.annotation.plugin.BndPlugin". The helper
    does not hide what it is not told to.
