# G4's preflight: the classes the next build will lack (2026-12-06)

A census, made before the judged build finishes, of the classes the JDK's G4 runs load that the program built by Arbace
will not have, ranked by how early a run reaches them. Read-only: nothing was built or run. The inputs:

- the JDK's runs: bin/ref-g4 releaselog's class-load logs (`work/g4/analyze/release-classlog/classlog`, release mode,
  all six ELFs, 6,854 distinct classes once the hidden classes, lambdas and proxies are left out), and bin/ref-g4 init's
  `-Xlog:class+init` logs (`work/g4/init/initlog`; these are from development mode, used only to tell a class the run
  initialized from one it only loaded);
- the fifth try's build (n2 at a864ac6e5): j2g's `report.edn` (sha256 `32296420…de73`, the same bytes as
  `work/run-g4/j2g-report.edn`) and the java-project's `forms.all` list (the world's own and `:jdk-extra` top-level
  classes);
- the release jars (`work/g4/release/ghidra`), the pinned tree's data files, and Arbace's `go/arbace/jrt/manifest.edn`
  (jrt's hand-written classes).

The judged build differs from the fifth try in three ways, and the census simulates them: (a) the run's directories are
absolute (plan 97324a2), which changes no class; (b) `:names-in` over the tree's `*.serial.filter` (Arbace f914ecaf4);
(c) A28's ExtensionPoint rule reading the tree's 21 `ExtensionPoint.manifest` files (Arbace 73499fc3e). Both rules are
simulated as `arbace/j2g/meta.ae`'s `rule-roots` does them, over the release jars' class files:

| rule | files | classes selected | of them pruned in the fifth try |
|---|---|---|---|
| ExtensionPoint, `:concrete true` (75 suffixes) | 21 | 632 | 470 |
| `:names-in` `*.serial.filter` | 1 | 17 | 3 (RemoteRepositoryHandle, RemoteBufferFileHandle, RemoteManagedBufferFileHandle) |

From their nests, the prune's reach (every class a class file names: CONSTANT_Class, descriptors and signatures, the
qualified tokens of string constants) keeps 2,110 more of the pruned top-level classes. Of the classes the JDK loads,
305 that the fifth try pruned are kept now. All 213 extension points the JDK's runs load by the time of the export
(the meta's `:extension-points-loaded`) are covered by the rule.

Script: `bin/preflight-g4 [REPORT [FORMS-LIST]]` (`bin/preflight-g4.py`, `bin/lib/edn.py`). It writes
`census/g4-preflight.edn` and five TSV tables in `work/run-g4/preflight/` (`loaded.tsv`, `named-lacking.tsv`,
`refused-supers.tsv`, `reflective.tsv`, `no-new.tsv`). Once the judged build's report exists, run it again on that
report to check this prediction; there the rules are not simulated again (they selected their classes in that build).

## The prediction

**The judged build's run should get past GhidraObjectInputFilter and then stop at about 2.5 s, during the
ModuleInitializers. The cause is `java.awt.datatransfer.DataFlavor`, which is outside the world.** Before the analysis
failure GoFuncData (another agent is fixing it), no other class that a run initializes and the program's code names is
missing. The JDK internals that jrt replaces are not counted here. After that point, every
missing class the JDK's runs load is either a ClassSearcher false positive or a log4j plugin. Neither stops a run: each
only prints an ERROR line.

Times are the earliest across the six ELFs. Each run's clock differs a little: in `calls`, GhidraObjectInputFilter
loads at 1.88 s, the ModuleInitializers at 2.94 s, ElfLoader at 5.05 s and G4Export at 10.6 s. The fifth try got as
far as GhidraObjectInputFilter, so any class the JDK loads before 1.88 s and the program lacks has already been run
past.

### The ranked list (the top 10)

| # | first load | class(es) | why the program lacks it | effect | fix |
|---|---|---|---|---|---|
| 1 | 0.83 s | log4j-core's 17 plugins with optional dependencies (JsonConfigurationFactory, YamlConfigurationFactory, the Csv, Gelf, Json, Xml and Yaml layouts, Jms, Kafka, JeroMq and Smtp appenders, the Disruptor and JCTools queue factories, MutableThreadContextMapFilter) | not in the world: A3's cut leaves them out (they do not compile without Jackson, Kafka and the rest) | none. log4j's PluginRegistry loads every class in Log4j2Plugins.dat and skips the missing ones at info level; the JDK instantiates the ConfigurationFactories, which go inactive | none (already recorded in plan/G4.md §5.1) |
| 2 | 1.13 s | `log.Log4jDevelopmentPatternConverter` (+ `$MethodPattern`), pruned; `log.LogPanelAppender`, kept but not reached | log4j loads them by name: generic.log4j.xml says `packages="log"`, so ResolverUtil lists `log/` in Generic.jar, loads each class, keeps the `@Plugin` ones and calls their `@PluginFactory` methods by reflection. No root reaches them | not fatal. The fifth try's run printed twice `Error processing element LogPanelAppender … CLASS_NOT_FOUND` and `Unable to locate appender "logPanel"`. The release pattern uses no custom converter key | plan data, below (F2) |
| 3 | 1.88 s | the remote interfaces of `client.rmi.serial.filter` (RemoteRepositoryHandle, RemoteBufferFileHandle, RemoteManagedBufferFileHandle) | were pruned | was fatal (the fifth try's stop) | fixed by (b). The simulation roots all three; `java.rmi.Remote` is translated |
| 4 | 2.50 s | `ghidra.pcode.emu.PcodeStateInitializer` | pruned: a ClassSearcher false positive ("Initializer" suffix, an interface) | `log.error("Error loading class …")`. The class lands in `falsePositiveCache`, so the meta's `:extension-points-not-of-interest` is unchanged | none needed (F3) |
| **5** | **2.54 s** | **`java.awt.datatransfer.DataFlavor`, `UnsupportedFlavorException`, `Transferable`, `ClipboardOwner`** (outside the world), `MimeType` and `MimeTypeParameterList` (not in the program); the own classes `docking.dnd.GenericDataFlavor` (super DataFlavor) and `ghidra.framework.main.datatree.VersionInfoTransferable` (implements Transferable and ClipboardOwner), which j2g will refuse | the module java.datatransfer is not in the program (`:outside [:platform]`). Only java.desktop's headless subset is a `:jdk-extra` | **fatal.** `HeadlessGhidraApplicationConfiguration.performModuleInitialization` runs `FoundationInitializer.run()` with no try. That calls `new GhidraDataFlavorHandlerService()`, which initializes `DataTreeDragNDropHandler`. Its `<clinit>` reads `DataFlavor.stringFlavor` outside any try, and an outside stub throws there, so `Application.initializeApplication` fails | **plan data, below (F1)** |
| 6 | 3.66 s | `AbstractSinglePayloadFileSystem`, `AbstractFileSystem` | pruned: false positives ("FileSystem", abstract) | log.error only | none (F3) |
| 7 | 4.14 s | `FindOnceTableLoader`, `generic.jar.GClassLoader` | pruned: false positives ("Loader") | log.error only | none (F3) |
| 8 | 4.20 s | `ghidra.app.util.bin.format.golang.rtti.GoFuncData` | analysis failure (`getFuncDataValue` of type :null) | open | being fixed elsewhere |
| 9 | 7.38 s | `CountedDynamicDataType`, `IndexedDynamicDataType`, `RepeatedDynamicDataType`, `MetaDataType`, `StructuredDynamicDataType`, `DemangledDataType`, `AbstractDemangledFunctionDefinitionDataType` (+ their super `DemangledType`) | pruned: false positives ("DataType", abstract) | log.error only | none (F3) |
| 10 | 7.59 s | `HeadlessAnalyzer`, `FunctionAnalyzer`, `MySwitchAnalyzer`, `AbstractDemanglerAnalyzer`, `JitDataFlowBlockAnalyzer` (+ the classes their verification loads: `GhidraJarApplicationLayout`, `VarnodeOperation`, `MySwitchAnalyzer$MultipleRegInputsException`, `JitVal`, `CountsPcodeOps`, `JitControlFlowModel$JitBlock`, `JitDataFlowExecutor`) | pruned: false positives ("Analyzer") | log.error only | none (F3) |

The JDK loads `sun.awt.resources.awt` at 3.70 s. It is not a gap: Toolkit catches MissingResourceException, and the
program carries awt.properties as a resource, which `ResourceBundle.getBundle` reads since n2 fea9dc574.

### Why the root scan misses them

- **#5, DataFlavor.** This is not a missed root. A whole JDK module that the code runs is outside the world. The census
  checks every own class the runs initialize for JDK classes its code names that the world lacks
  (`named-lacking.tsv`, 51 classes). The JDK loads 9 of them:
  - java.datatransfer's four;
  - `java.lang.Object`, which is jrt's built-in;
  - the language runtime's `NoSuchFieldError`, `MatchException`, `java.lang.runtime.ObjectMethods` and
    `SwitchBootstraps`. NoSuchFieldError comes from javac's switch-map classes (`$1`). The other three are the
    bootstraps of records and pattern switches, which j2g lowers. Their users were translated in the fifth try (ClassFileInfo and
    the other records, NumericUtilities, log4j's switch maps), so j2g handled these sites there. The exception is
    OmfLoader, which only (c) roots.

  The other 42 (java.awt.dnd, Swing's tables, trees and UIManager, java.awt.geom, ImageIO, errorprone and checker
  annotations) sit on paths the runs never take. The census also checks the own classes the runs load for a supertype the world lacks
  (`refused-supers.tsv`). Exactly two: GenericDataFlavor and VersionInfoTransferable.
- **#2, log4j's `packages="log"`.** These are reflective: class names come from a package scan of a jar
  (ResolverUtil), and the factories are invoked by annotation. The program's resources carry no Log4j2Plugins.dat for
  Ghidra's plugins (the release jars have none either: log4j finds them by scanning). Being kept by the prune is not
  enough: only a root reaches a class. That is LogPanelAppender's case in the fifth try.
- **#4, #6, #7, #9, #10: ClassSearcher's false positives.** `loadExtensionPoint` calls
  `Class.forName(name, true, loader)` on every jar entry whose name ends with a manifest suffix. Then
  `isClassOfInterest` rejects the abstract, inner, non-public and non-ExtensionPoint ones. A28's rule roots only the
  concrete ExtensionPoint subtypes, so these 17, and the 8 classes their verification loads, stay pruned. A
  ClassNotFoundException there is caught (`processClassLoadError`) and the class goes into `falsePositiveCache`, as in
  the JDK. The meta is unchanged and only the log differs.

### Other reflective paths checked

- Every own class the runs load that no other class constructs, calls or reads a member of (`reflective.tsv`, 233
  classes: a load by name or Class object alone). 215 of them are roots: the rule's extension points, the services
  and the metadata. The 18 left over were reviewed:
  - the log4j plugins of #2;
  - three false positives;
  - the PropertyEditors docking's EditorInitializer registers (StringEditor, BooleanEditor, IntEditor). The init logs
    show they are never instantiated in a headless run;
  - the Go RTTI types, loaded by class literal and never initialized;
  - `DWARFSourceLanguage`, initialized in all six runs (7.56 s): `DWARFUtil.getStaticFinalFieldWithValue` reads its
    `public static final int` fields by reflection (`getDeclaredFields`, `getLong(null)`) to name the source language
    in DWARFImportSummary's "DWARF source languages:" log line. If j2g gives the class no member table for its
    constant fields, the line reads "Unknown DWARF Value: 0x…". That is the log only, not the export;
  - `UnknownRegister`, never initialized (the init logs show none of these initialized but DWARFSourceLanguage);
  - EnvironmentPropertySource, EnumEditor and GFileSystemFactoryIgnore, which are translated.
- Ghidra's other reflective-new sites the census lists (DataTypeManagerDB's built-in data types, FileSystemInfoRec,
  DecisionTree's constraints, the CustomOption StoredAnalyzerTimes on `--reopen`): their targets are extension points
  covered by the rule, or are constructed by `new` elsewhere.

## Totals

The 6,854 classes the JDK's runs load, against the fifth try's report with (b) and (c) simulated:

| class | count | what it means |
|---|---|---|
| translated (`:translated`) | 4,533 | in the program |
| jrt's hand-written | 65 | in the program |
| pruned in the fifth try, kept now by (b)/(c) | 305 | in the world; reached from the new roots |
| kept and statically reachable, not translated in the fifth try | 1,242 | in the world. Whether j2g's reachability reaches them is decided at method level. In the fifth try nearly all were downstream of the extension points (ProgramDB, ElfLoader, AutoImporter…), which nothing rooted then |
| **pruned, no root** | **27** | #2's converter (2), and 25 ClassSearcher false positives and their verification loads |
| **outside the world (A3 cut)** | **17** | #1's log4j plugins |
| **analysis failure** | **1** | GoFuncData |
| **JDK, outside the world (stubs)** | **12** | java.datatransfer 4 (#5), java.lang.module 7 (the JVM's own module bootstrap, before `main`), CharConversionException 1 (loaded, never initialized) |
| **JDK, missing (J2g_Missing)** | **14** | VarHandle, VarHandle$AccessMode, MhUtil, ReflectionFactory, Reflection, ModuleLayer, DirectBuffer, JavaLangInvokeAccess, ClassValue, BootstrapMethodError, InetAddressCachePolicy, JavaUtilConcurrentTLRAccess, NoSuchFieldError, ForkJoinPool$WorkQueue. All were the same in the fifth try, all before 1.88 s except ForkJoinPool$WorkQueue (jrt's own ForkJoinPool) |
| **JDK, refused** | **1** | Xerces' MalformedByteSequenceException (super CharConversionException unavailable); only on malformed UTF-8 |
| **JDK, not in the program, named by no program class** | **637** | the JVM's internals that jrt replaces: java.lang 215 (invoke 115), jdk.internal 182, jdk.charsets 134 (see below), java.util 28, sun.util 24, …; plus java.datatransfer's MimeType and MimeTypeParameterList (#5) |

Will lack, own classes: 27 pruned, 17 cut, 1 failing analysis. Two more will be refused once reached
(GenericDataFlavor, VersionInfoTransferable); F1 removes the cause. JDK classes: 27 outside, missing or refused, and
637 internals.

jdk.charsets: CharsetInfoManager calls `Charset.availableCharsets()` (2.85 s) and the JDK initializes 107 of
jdk.charsets' charsets. jrt's ExtendedCharsets holds 37 classes of that package, so the list differs. Nothing in the
export or the meta uses it (risk: low).

## java.desktop and java.xml against the `:jdk-extra` cuts

- **java.xml** (G4's closure in plan/g4.edn): the runs load 234 classes. All are in the world and 233 are translated.
  The one left over is MalformedByteSequenceException, refused (above). No gap.
- **java.desktop** (A32's `java-desktop-classes.txt`, the same file at a864ac6e5 and 0e0931edf): the runs load 103
  classes. 102 are in the world and translated. The one left over is `sun.awt.resources.awt`, left out on purpose: the
  build generates it from awt.properties, which the program carries as a resource, read since fea9dc574. No gap.
- **java.datatransfer**, which neither cut has: DataFlavor, MimeType, MimeTypeParameterList, UnsupportedFlavorException,
  Transferable and ClipboardOwner. This is the gap (#5, fatal; F1).

## The fixes proposed

**F1 (plan data, plan/g4.edn; needed before the run can pass the ModuleInitializers).** java.datatransfer as a third
`:jdk-extra`, cut by A3. The module is 16 files of plain Java and requires only java.base, so it needs no natives and
no variants. DataFlavor's `<clinit>` loads `java.lang.String`, `java.awt.Image`, `java.io.InputStream` and
`java.util.List` by name; all four are in the world.

```clojure
;; java.datatransfer (the 2026-12-06 preflight, plan/G4-preflight.md): FoundationInitializer, a ModuleInitializer, makes a
;; GhidraDataFlavorHandlerService, whose DataTreeDragNDropHandler's <clinit> builds DataFlavors (GenericDataFlavor) and
;; reads DataFlavor.stringFlavor: outside the world, a stub that throws in Application.initializeApplication
{:module "java.datatransfer"
 :closure {:roots ["java.awt.datatransfer.DataFlavor" "java.awt.datatransfer.Transferable"
                   "java.awt.datatransfer.ClipboardOwner" "java.awt.datatransfer.Clipboard"
                   "java.awt.datatransfer.UnsupportedFlavorException"]}}
```

This goes after java.desktop's entry in `:java :jdk-extra`. With it, GenericDataFlavor and VersionInfoTransferable
are no longer refused.

**F2 (plan data; not fatal, the log only).** Root Ghidra's two log4j plugins with their factories through the native-image
metadata j2g already reads (`meta/data-metadata-roots`: `allDeclaredMethods`, `allDeclaredConstructors`). Add the
module key `:resources ["$repo/plan/g4-resources"]` to g4demo in `:add-modules`, and add the file
`plan/g4-resources/META-INF/native-image/g4demo/reflect-config.json`:

```json
[{"name": "log.LogPanelAppender", "allDeclaredConstructors": true, "allDeclaredMethods": true},
 {"name": "log.Log4jDevelopmentPatternConverter", "allDeclaredConstructors": true, "allDeclaredMethods": true}]
```

Then check that log4j's package scan finds them: `ClassLoader.getResources("log")` must answer Generic.jar's `jar:` URL
(A5's entry locations, j2g's `meta/entries`). If it does not, the alternative is a Log4j2Plugins.dat for the `log`
package among g4demo's resources (log4j's PluginProcessor format). A generic j2g rule, `{:annotated-with
"org.apache.logging.log4j.core.config.plugins.Plugin"}` rooting the class and its `@PluginFactory` and
`@PluginBuilderFactory` methods, would also do it. That is not worth building for two classes.

**F3 (a note on the demo side, no change).** ClassSearcher's false positives stay out of the program. Each costs one
`log.error` in the run's log, and changes neither the export nor the meta. Rooting them would take a rule without
`:subtype-of` (every class whose simple name ends with a suffix, by its initializer only). That would add about 160
classes and their reach (HeadlessAnalyzer, the JIT analyzers) for nothing the judge sees.

Arbace: no code change is proposed. F1 and F2 are the plan's data, and both mechanisms exist (A15's `:jdk-extra`, A8's
native-image metadata).
