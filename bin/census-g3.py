#!/usr/bin/env python3
# bin/census-g3.py: G3's census (plan/G3.md §1) as data (census/g3.edn), from the pinned tree alone: G1's census (bin/census-g1.py:
# its index of the tree, jdk26u's sources and the pinned artifacts, its static type-name closure, executed from its own text up to
# its "G1's roots" marker, so that every census reads the tree the same way) over G3's roots: the demo's launcher
# (launcher/src/ArbaceSleighExport.java, indexed as a file of its own), the languages G3 loads, and the SoftwareModeling test
# classes that load a language (G2's census's :g3, GH17). Run by bin/census-g3 (python3 -I). Nothing is compiled or run; the
# run-time closure is the JDK reference's (ref/disasm-closure-jdk26.edn, read when present).
#
#   :program      whether a program of Ghidra's disassembles a Sleigh language and emits p-code without the Application: the
#                 Java mains and GhidraLaunchables of SoftwareModeling and Emulation, and the sites that tie the language's load
#                 to the Application (each a file and line of the pinned tree)
#   :launcher     the launcher's static type closure (as census/g1.edn's :sleigh-compile), and what it adds to SleighCompile's
#   :languages    the languages G3 loads and the files each reads; every .ldefs of the tree (the provider reads them all)
#   :run-time     the JDK run's closure (loaded, initialized, by source), the needs it witnesses, and G1's reach flags counted
#                 over the Ghidra classes it loaded
#   :tests        SoftwareModeling's test classes that load a language: their @Test lines and the language IDs they name
import sys, os, re, collections, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
g1 = open(os.path.join(HERE, 'census-g1.py'), encoding='utf-8').read()
MARK = "# ---------------------------------------------------------------- G1's roots"
assert MARK in g1, 'census-g1.py lacks its roots marker'
exec(compile(g1.split(MARK, 1)[0], 'census-g1.py', 'exec'))   # TREE, G, ghidra, jdk, deps, dep_src, analyze, closure, ...

LAUNCHER = args['launcher']; CLOSURE = args.get('closure'); OUT3 = args['out3']
def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'
def rel(p): return os.path.relpath(p, TREE)
def cmap(c): return '{' + ' '.join(f'{q(k)} {v}' for k, v in sorted(c.items())) + '}'
def vec(xs): return '[' + ' '.join(q(x) for x in xs) + ']'

# the launcher, indexed as a file of its own module
ROOT = 'ArbaceSleighExport'
ghidra[ROOT] = ('launcher', 'main', LAUNCHER, 'demo')

# ---------------------------------------------------------------- :program
def lines_matching(path, rx):
    out = []
    for i, l in enumerate(open(path, encoding='utf-8', errors='replace'), 1):
        if re.search(rx, l): out.append(i)
    return out
mains = []
for fqn, (mod, sset, p, area) in sorted(ghidra.items()):
    if mod in ('SoftwareModeling', 'Emulation') and sset == 'main':
        t = open(p, encoding='utf-8', errors='replace').read()
        if re.search(r'public\s+static\s+void\s+main\s*\(', t) or re.search(r'implements\s+[\w, ]*GhidraLaunchable', t):
            mains.append(fqn)
SITES = [  # (file, the regex of the line, why)
    ('Framework/SoftwareModeling/src/main/java/ghidra/app/plugin/processors/sleigh/SleighLanguageValidator.java',
     r'Application\.getModuleDataFile', 'the RELAX NG schemas (language_definitions.rxg, processor_spec.rxg, compiler_spec.rxg) are '
     "the module's data files: the class initializer asks the Application; SleighLanguage's initialize validates the .pspec with them"),
    ('Framework/SoftwareModeling/src/main/java/ghidra/app/plugin/processors/sleigh/SleighLanguageProvider.java',
     r'Application\.findFilesByExtensionInApplication', "the provider's singleton finds every .ldefs of the Application's modules"),
    ('Framework/SoftwareModeling/src/main/java/ghidra/app/plugin/processors/sleigh/SleighLanguageFile.java',
     r'Application\.get', "a stale or missing .sla is compiled in-process (SleighCompile) from the installation directory's "
     'sleighArgs; a user-directory .sla lives under the Application\'s settings'),
    ('Framework/SoftwareModeling/src/main/java/ghidra/app/plugin/processors/sleigh/ModuleDefinitionsMap.java',
     r'Application\.getModuleRootDirectories', "a .slaspec's freshness scan resolves module names through the Application"),
    ('Framework/SoftwareModeling/src/main/java/ghidra/program/model/lang/DefaultLanguageService.java'
     if os.path.exists(os.path.join(G, 'Framework/SoftwareModeling/src/main/java/ghidra/program/model/lang/DefaultLanguageService.java'))
     else 'Framework/SoftwareModeling/src/main/java/ghidra/program/util/DefaultLanguageService.java',
     r'ClassSearcher', "the language service gathers its LanguageProviders by ClassSearcher (the Application's class search); "
     'the launcher asks SleighLanguageProvider directly, as SolverTest does'),
    ('Framework/SoftwareModeling/src/test/java/ghidra/app/plugin/assembler/sleigh/SolverTest.java',
     r'initializeApplication|getSleighLanguageProvider', "Ghidra's own minimal pattern, which the launcher follows: a plain "
     'ApplicationConfiguration (no class search), the development layout, the provider\'s singleton'),
    ('Features/Decompiler/src/decompile/cpp/sleighexample.cc', r'int4 main|int main',
     "the one program that disassembles and lifts without the Application: C++, the decompiler's native library's example (G5's "
     'side, the C++ crop), not Java'),
]
sites = []
for f, rx, why in SITES:
    p = os.path.join(G, f)
    if os.path.exists(p): sites.append((f, lines_matching(p, rx), why))
    else: sites.append((f, [], 'MISSING ' + why))

# ---------------------------------------------------------------- :launcher
lc = summarize('launcher', [ROOT])
sc = summarize('sleigh-compile', ['ghidra.pcodeCPort.slgh_compile.SleighCompile'])
lg = set(lc['ghidra']) - {ROOT}; sg = set(sc['ghidra'])
added = sorted(lg - sg)
added_by = collections.Counter(ghidra[f][0] + ('' if ghidra[f][1] == 'main' else '/' + ghidra[f][1]) for f in added)
desk = sorted(r for r in lc['jdk'] if jdk.get(r) == 'java.desktop'); xml = sorted(r for r in lc['jdk'] if jdk.get(r) == 'java.xml')
flags_l = {k: len([f for f in v if f != ROOT]) for k, v in lc['flags'].items()}

# ---------------------------------------------------------------- :languages
LDEFS = []
for root, dirs, files in os.walk(os.path.join(G, 'Processors')):
    dirs.sort()
    for f in sorted(files):
        if f.endswith('.ldefs'): LDEFS.append(os.path.join(root, f))
LANG_RX = re.compile(r'<language\b(.*?)</language>', re.S)
ATTR = lambda a, t: (re.search(a + r'\s*=\s*"([^"]*)"', t) or [None, None])[1]
langs = {}
for p in LDEFS:
    t = open(p, encoding='utf-8', errors='replace').read()
    for m in LANG_RX.finditer(t):
        body = m.group(1)
        lid = ATTR('id', body)
        langs[lid] = {'ldefs': rel(p), 'sla': ATTR('slafile', body), 'pspec': ATTR('processorspec', body),
                      'manual': ATTR('manualindexfile', body), 'variant': ATTR('variant', body),
                      'cspecs': re.findall(r'<compiler\s+name="[^"]*"\s+spec="([^"]*)"\s+id="([^"]*)"', body)}
G3_LANGS = {'x86:LE:64:default': 'amd64', 'AARCH64:LE:64:v8A': 'arm64'}
def lang_files(lid):
    L = langs[lid]; d = os.path.dirname(os.path.join(TREE, L['ldefs']))
    fs = [L['ldefs'], rel(os.path.join(d, L['sla'][:-4] + '.slaspec')), rel(os.path.join(d, L['pspec']))]
    fs += [rel(os.path.join(d, s)) for s, _ in L['cspecs']]
    return fs
RXG = sorted(rel(os.path.join(r, f)) for r, ds, fs in os.walk(os.path.join(G, 'Framework/SoftwareModeling/data/languages')) for f in fs if f.endswith('.rxg'))

# ---------------------------------------------------------------- :tests
LANGLOAD = re.compile(r'\bProgramBuilder\b|\bgetLanguageService\b|\bSleighLanguageProvider\b')
LID = re.compile(r'"([A-Za-z0-9_]+:(?:LE|BE):(?:8|16|24|32|64):[A-Za-z0-9_. -]+)"')
def chain_of(fqn):
    chain = []; cur = fqn
    while cur and len(chain) < 20:
        a = analyze(cur)
        if not a or not a['extends']: break
        sup = None
        for r in a['refs']:
            if r.rsplit('.', 1)[-1] == a['extends'].split('.')[-1]: sup = r; break
        if not sup or sup in chain: break
        chain.append(sup); cur = sup
    return chain
tests = []
for fqn, (mod, sset, p, area) in sorted(ghidra.items()):
    if mod != 'SoftwareModeling' or sset not in ('test', 'test.slow'): continue
    a = analyze(fqn)
    if not a or not re.search(r'@Test\b', a['body']): continue
    if re.search(r'\babstract\s+class\b', a['body']): continue
    ch = [c for c in chain_of(fqn) if c in ghidra]
    texts = [open(ghidra[x][2], encoding='utf-8', errors='replace').read() for x in [fqn] + ch]
    if not any(LANGLOAD.search(strip(t)) for t in texts): continue
    ids = sorted({m for t in texts for m in LID.findall(t)})
    tests.append({'class': fqn, 'set': sset, 'tests': len(re.findall(r'@Test\b', a['body'])), 'languages': ids,
                  'base': ch[0] if ch else None})

# ---------------------------------------------------------------- :run-time (the JDK reference's closure, when recorded)
rt = None
if CLOSURE and os.path.exists(CLOSURE):
    t = open(CLOSURE).read()
    runs = []
    for m in re.finditer(r'\{:run "([^"]+)" :loaded (\d+) :initialized (\d+) :clinit-run (\d+)\n :ghidra-initialized (\d+) :ghidra-clinit-run (\d+)\n'
                         r' :by-source (\{[^}]*\})\n :ghidra-by-module (\{[^}]*\})\n :marks (\{[^}]*\})\n :ghidra-classes\n \[(.*?)\]\}', t, re.S):
        gcls = re.findall(r'"([^"]+)"', m.group(10))
        fl = collections.Counter()
        for c in gcls:
            top = c.split('$')[0]
            a = analyze(top) if top in ghidra else None
            if a:
                for x in a['flags']: fl[x] += 1
        runs.append((m.groups()[:9], gcls, fl))
    rt = runs

# ---------------------------------------------------------------- write
o = []
w = o.append
w(';; G3\'s census (plan/G3.md §1), written by bin/census-g3 from the pinned tree (pin/ghidra.edn), jdk26u\'s sources, the pinned Maven')
w(';; artifacts (pin/maven.edn) and the demo\'s launcher, with G1\'s census\'s machinery (static, type-name level: bin/census-g1.py\'s')
w(';; header); :run-time from the JDK reference\'s closure (ref/disasm-closure-jdk26.edn, bin/ref-g3). Read with the Clojure reader.')
w('{:subject {:tag "Ghidra_12.2_build" :commit "8ca9077040cc43cd790babcfccf19475622a3e9a"}')
w(' :program')
w(' {:standalone-without-application false')
w('  :why "every Java path to a SleighLanguage passes through the Application: the validator\'s schemas, the provider\'s .ldefs search, the .sla\'s freshness and compile; no main of SoftwareModeling or Emulation disassembles"')
w(f'  :mains-in-softwaremodeling-and-emulation {vec(mains)}')
w('  :sites')
w('  [' + '\n   '.join(f'{{:file {q(f)} :lines [{" ".join(map(str, ls))}] :why {q(why)}}}' for f, ls, why in sites) + ']')
w('  :least "the Application initialized with a plain ApplicationConfiguration in the layout found from the class path (GhidraApplicationLayout: '
  'the development layout over a private copy of the tree), SleighLanguageProvider.getSleighLanguageProvider(), Disassembler.getDisassembler(Language, '
  'AddressFactory, ...) and pseudoDisassembleBlock over a ByteMemBuffer: no ClassSearcher, no project, no Program, no database"')
w('  :launcher {:class "ArbaceSleighExport" :source "launcher/src/ArbaceSleighExport.java" :package "the default package" '
  f':sha256 {q(hashlib.sha256(open(LAUNCHER, "rb").read()).hexdigest())} :lines {open(LAUNCHER).read().count(chr(10))}}}}}')
w(' :launcher-closure')
w(f' {{:roots ["ArbaceSleighExport"] :ghidra-files {len(lg)} :ghidra-lines {lc["lines"] - facts[ROOT]["lines"]}')
w(f'  :by-module {cmap(collections.Counter(ghidra[f][0] + ("" if ghidra[f][1] == "main" else "/" + ghidra[f][1]) for f in lg))}')
w(f'  :dependency-files {cmap(lc["dep-by"])} :dependency-lines {lc["dep-lines"]}')
w(f'  :dependency-binary-only-types {len(lc["dep-bin"])} :dependency-binary-only-artifacts {cmap(collections.Counter(deps[r] for r in lc["dep-bin"] if r in deps))}')
w(f'  :jdk-classes {len(lc["jdk"])} :jdk-modules {cmap(lc["jdk-modules"])}')
w(f'  :java-desktop-classes {len(desk)} :java-xml-classes {len(xml)}')
w(f'  :flags {cmap(flags_l)}')
w(f'  :against-sleigh-compile {{:sleigh-compile-ghidra-files {len(sg)} :launcher-ghidra-files {len(lg)} :in-both {len(lg & sg)} '
  f':launcher-only {len(added)} :sleigh-compile-only {len(sg - lg)} :launcher-only-by-module {cmap(added_by)}}}')
w('  :launcher-only-files')
w('  [' + '\n   '.join(q(f) for f in added) + ']}')
w(' :languages')
w(f' {{:ldefs-in-tree {len(LDEFS)} :languages-declared {len(langs)} :rxg-schemas {vec(RXG)}')
w('  :note "the provider\'s singleton validates every .ldefs and makes every description (a .sla.lock beside each .sla); only the language asked for is loaded"')
w('  :g3')
w('  [' + '\n   '.join(f'{{:id {q(lid)} :arch {q(arch)} :sla {q(langs[lid]["sla"])} :pspec {q(langs[lid]["pspec"])} '
                       f':compilers [{" ".join("[" + q(s) + " " + q(i) + "]" for s, i in langs[lid]["cspecs"])}] :files {vec(lang_files(lid))}}}'
                       for lid, arch in G3_LANGS.items()) + ']')
w(f'  :others-in-the-same-ldefs {vec(sorted(l for l in langs if langs[l]["ldefs"] in {langs[x]["ldefs"] for x in G3_LANGS} and l not in G3_LANGS))}}}')
w(' :tests')
w(f' {{:classes {len(tests)} :test-lines {sum(t["tests"] for t in tests)} :languages-named {len({l for t in tests for l in t["languages"]})}')
g1t = set(re.findall(r'\{:class "([^"]*)" :set "[^"]*" :tests \d+ :application-base [a-z]* :base :(?:plain|gtest)', open(os.path.join(HERE, '..', 'census', 'g1.edn')).read()))
mine = [t for t in tests if t['class'] not in g1t]
w(f'  :in-g1-tests {vec(sorted(t["class"] for t in tests if t["class"] in g1t))} :g3-classes {len(mine)} :g3-test-lines {sum(t["tests"] for t in mine)}')
w('  :note "the classes G1\'s test program already runs (census/g1.edn :plain and :gtest) are G1\'s; the rest are G3\'s (GH17), G2\'s census :g3"')
w(f'  :processors-named {vec(sorted({l.split(":")[0] for t in tests for l in t["languages"]}))}')
w('  :by-class')
w('  [' + '\n   '.join(f'{{:class {q(t["class"])} :set {q(t["set"])} :tests {t["tests"]} :base {q(t["base"]) if t["base"] else "nil"} :languages {vec(t["languages"])}}}' for t in tests) + ']}')
if rt:
    w(' :run-time')
    w(' [' + '\n  '.join(
        f'{{:run {q(g[0])} :loaded {g[1]} :initialized {g[2]} :clinit-run {g[3]} :ghidra-loaded {len(gcls)} :ghidra-initialized {g[4]} :ghidra-clinit-run {g[5]}\n'
        f'   :by-source {g[6]}\n   :ghidra-by-module {g[7]}\n   :marks {g[8]}\n   :flags-over-loaded-ghidra-classes {cmap(fl)}}}'
        for g, gcls, fl in rt) + ']')
else:
    w(' :run-time nil')
o[-1] += '}'
open(OUT3, 'w').write('\n'.join(o) + '\n')
print(f'census-g3: launcher closure {len(lg)} Ghidra files ({len(added)} beyond SleighCompile\'s {len(sg)}); {len(LDEFS)} .ldefs, '
      f'{len(langs)} languages; {len(tests)} language-loading test classes ({sum(t["tests"] for t in tests)} @Test lines)')
