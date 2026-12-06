#!/usr/bin/env python3
# bin/census-g2.py: G2's census (plan/G2.md §6.1, L1) as data (census/g2.edn), from the pinned tree alone: G1's census
# (bin/census-g1.py: its index of the tree, jdk26u's sources and the pinned artifacts, its static type-name closure,
# executed from its own text up to its "G1's roots" marker, so that both censuses read the tree the same way) over G2's
# test sets: Framework DB's and Generic's src/test/java, and SoftwareModeling's :generic-test classes (GH17 (a): those
# that load no language). Run by bin/census-g2 (python3 -I). Nothing is compiled or run.
#
# Per class: its base (as census/g1.edn's :base, plus :local: a test-local base that reaches no Ghidra test base), its
# base chain, @Test lines and JUnit features, abstract or not, its closure (Ghidra files, modules, the artifacts it names
# as binary jars or followed sources, the JDK modules), its own file's reach flags (G1's FLAGS), and the G2 flags:
#   :language-loader  the class or a class of its chain names ProgramBuilder, getLanguageService or SleighLanguageProvider
#                     (GH17: G3's);
#   :hamcrest-22      the hamcrest types the class names that hamcrest 2.2's jar has and hamcrest-core 1.3's lacks (GH14);
#   :xml, :desktop, :security
#                     the JDK classes of java.xml, java.desktop, and java.security / javax.net.ssl / javax.crypto /
#                     javax.security the class itself names, and the bouncycastle classes (A15, GH16);
#   :needs            what a run needs (L1b, 2026-12-03): :app-init (an AbstractGenericTest base: the Application initialized in
#                     the development test layout, with log4j-core's XML configuration), :closure-flags (G1's reach flags counted
#                     over the closure's files: ServiceLoader, class resources, reflection, ...), :rules (JUnit rules and fixtures
#                     of the class and of its Ghidra base chain), :resources (the class's own resource reads), :unresolved-roots
#                     (the closure's imports no pinned artifact and no JDK class resolves, by package root).
import sys, os, re, zipfile, collections

HERE = os.path.dirname(os.path.abspath(__file__))
g1 = open(os.path.join(HERE, 'census-g1.py'), encoding='utf-8').read()
MARK = "# ---------------------------------------------------------------- G1's roots"
assert MARK in g1, 'census-g1.py lacks its roots marker'
exec(compile(g1.split(MARK, 1)[0], 'census-g1.py', 'exec'))   # TREE, G, ghidra, jdk, deps, dep_src, analyze, closure, ...

MODS = [('DB', 'test'), ('Generic', 'test'), ('SoftwareModeling', 'test'), ('SoftwareModeling', 'test.slow')]
LANG = re.compile(r'\bProgramBuilder\b|\bgetLanguageService\b|\bSleighLanguageProvider\b')
SEC_PKG = ('java.security', 'javax.net.ssl', 'javax.crypto', 'javax.security')

def coord_classes(c):
    g, a, v = c.split(':')
    jar = os.path.join(DEPS, g.replace('.', '/'), a, v, f'{a}-{v}.jar')
    with zipfile.ZipFile(jar) as z:
        return {e[:-6].replace('/', '.') for e in z.namelist()
                if e.endswith('.class') and '$' not in e and not e.startswith('META-INF/')}
H22 = coord_classes('org.hamcrest:hamcrest:2.2')
H13 = coord_classes('org.hamcrest:hamcrest-core:1.3')
H22_ONLY = H22 - H13

def coord_of(r):
    if r in dep_src: return dep_src[r][0]
    return deps.get(r)

rows = []
for fqn, (mod, sset, p, area) in sorted(ghidra.items()):
    if (mod, sset) not in MODS: continue
    rows.append((fqn, mod, sset, p, analyze(fqn)))

# G1's JUnit features and bases (defined after its marker): the same definitions, repeated here
JUNIT = {
  'test-methods': r'@Test\b', 'before': r'@Before\b', 'after': r'@After\b', 'before-class': r'@BeforeClass\b',
  'after-class': r'@AfterClass\b', 'ignore': r'@Ignore\b', 'rule': r'@Rule\b', 'class-rule': r'@ClassRule\b',
  'rule-chain': r'\bRuleChain\b', 'test-name': r'\bTestName\b', 'test-watcher': r'\bTestWatcher\b',
  'temporary-folder': r'\bTemporaryFolder\b', 'timeout-rule': r'\bTimeout\b', 'expected-exception-rule': r'\bExpectedException\b',
  'test-expected-attr': r'@Test\s*\(\s*expected', 'test-timeout-attr': r'@Test\s*\(\s*timeout', 'assume': r'\bAssume\b|\bassume(True|False|NotNull|That|NoException)\s*\(',
  'run-with': r'@RunWith\b', 'parameterized': r'\bParameterized\b', 'suite': r'\bSuite\b', 'category': r'@Category\b',
  'hamcrest': r'\borg\s*\.\s*hamcrest\b|\bassertThat\s*\(|\bMatchers\s*\.|\bCoreMatchers\b|\bis\s*\(|\bhasItem',
  'assert-that': r'\bassertThat\s*\(', 'assert-throws': r'\bassertThrows\s*\(', 'fix-method-order': r'@FixMethodOrder\b',
  'junit5': r'\borg\s*\.\s*junit\s*\.\s*jupiter\b',
}
JUNIT_RE = {k: re.compile(v) for k, v in JUNIT.items()}
NEED_FLAGS = ('service-loader', 'class-resources', 'reflection', 'class-for-name', 'class-loader', 'annotations-at-runtime',
              'system-properties', 'environment', 'processes', 'system-exit', 'threads', 'zip', 'jmx', 'serialization', 'references',
              'native-methods')
RULE_FEATS = ('rule', 'class-rule', 'rule-chain', 'test-name', 'test-watcher', 'temporary-folder', 'timeout-rule',
              'expected-exception-rule', 'run-with', 'parameterized', 'category', 'before-class', 'after-class')
RES_RE = re.compile(r'\b(getResourceAsStream|getResources?|getTestDataFile|getModuleFile|getModuleDataFile|ResourceManager|getTestDirectoryPath|TemporaryFolder|createTempFile|createTempDirectory|createTempDir)\b')
APP_BASES = {'generic.test.AbstractGenericTest', 'ghidra.test.AbstractGhidraHeadlessIntegrationTest',
             'ghidra.test.AbstractGhidraHeadedIntegrationTest', 'generic.test.AbstractGuiTest'}
TEST_SETS = ('test', 'test.slow', 'test.processors', 'pcodeTest', 'cspecTest')
def resolve_in(fqn, simple):
    a = analyze(fqn)
    if not a or not simple: return None
    simple = simple.split('.')[-1] if '.' not in simple or simple[0].isupper() else simple
    for r in a['refs']:
        if r.rsplit('.', 1)[-1] == simple: return r
    return None
def base_chain(fqn):
    chain = []; cur = fqn
    while cur and len(chain) < 20:
        a = analyze(cur)
        if not a: break
        sup = resolve_in(cur, a['extends'])
        if not sup: break
        chain.append(sup); cur = sup
    return chain
def base_of(chain):
    if any(c in APP_BASES for c in chain): return 'generic-test'
    if 'generic.test.AbstractGTest' in chain: return 'gtest'
    if chain and chain[0] in ghidra and ghidra[chain[0]][1] in TEST_SETS: return 'local'
    return 'plain'

classes = []
for fqn, mod, sset, p, a in rows:
    body = a['body']
    feats = {k: len(r.findall(body)) for k, r in JUNIT_RE.items()}
    chain = base_chain(fqn)
    seen, edges = closure([fqn])
    lang = sorted({m.group(0) for x in [fqn] + [c for c in chain if c in ghidra] for m in LANG.finditer(analyze(x)['body'])})
    jdk_refs = sorted(r for r in a['refs'] if kind_of(r) == 'jdk')
    arts = collections.Counter()
    jdk_mods = collections.Counter()
    for f in seen:
        fa = facts.get(f)
        if not fa: continue
        for r in fa['refs']:
            k = kind_of(r)
            if k == 'dep':
                c = coord_of(r)
                if c: arts[c] += 1
            elif k == 'jdk': jdk_mods[jdk[r]] += 1
    for f in seen:
        if kind_of(f) == 'dep' and f in dep_src: arts[dep_src[f][0]] += 1
    # what the class needs at run time (plan/G2.md §6.1, L1b): G1's reach flags counted over the closure's files (the Ghidra
    # files and the sources modules the closure follows), the JUnit rules of the class and of its base chain, the resources
    # the test class itself reads, and the closure's imports that resolve to no pinned artifact and no JDK class
    cf = collections.Counter(); unres = collections.Counter()
    for f in seen:
        fa = facts.get(f)
        if not fa: continue
        for fl in fa['flags']:
            if fl in NEED_FLAGS: cf[fl] += 1
        for u in fa['unresolved-imports']: unres['.'.join(u.split('.')[:2])] += 1
    rule_feats = collections.Counter()
    for x in [fqn] + [c for c in chain if c in ghidra]:
        xb = analyze(x)['body']
        for k in RULE_FEATS:
            if JUNIT_RE[k].search(xb): rule_feats[k] += 1
    classes.append({
        'needs': {'app-init': base_of(chain) in ('generic-test',), 'gtest': 'generic.test.AbstractGTest' in chain,
                  'closure-flags': dict(sorted(cf.items())), 'rules': sorted(rule_feats),
                  'resources': sorted(set(RES_RE.findall(body))), 'unresolved-roots': dict(sorted(unres.items()))},
        'class': fqn, 'module': mod, 'set': sset, 'tests': feats['test-methods'],
        'abstract': bool(re.search(r'\babstract\s+class\s+' + re.escape(fqn.rsplit('.', 1)[1]) + r'\b', body)),
        'base': base_of(chain), 'chain': chain,
        'features': sorted(k for k, v in feats.items() if v and k != 'test-methods'),
        'closure-ghidra': sum(1 for f in seen if kind_of(f) == 'ghidra'),
        'closure-modules': sorted({ghidra[f][0] + ('' if ghidra[f][1] == 'main' else '/' + ghidra[f][1]) for f in seen if kind_of(f) == 'ghidra'}),
        'artifacts': sorted(arts), 'jdk-modules': sorted(jdk_mods),
        'flags': a['flags'],
        'language-loader': lang,
        'hamcrest-22': sorted(r for r in a['refs'] if r in H22_ONLY),
        'xml': [r for r in jdk_refs if jdk[r] == 'java.xml'],
        'desktop': [r for r in jdk_refs if jdk[r] == 'java.desktop'],
        'security': [r for r in jdk_refs if r.startswith(SEC_PKG)] + sorted(r for r in a['refs'] if r.startswith('org.bouncycastle.')),
    })

def runnable(c): return c['tests'] > 0 and not c['abstract']
def in_g2(c):
    if c['module'] in ('DB', 'Generic'): return runnable(c)
    return runnable(c) and c['base'] == 'generic-test' and not c['language-loader']

# ---------------------------------------------------------------- write EDN
def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'
def vec(xs): return '[' + ' '.join(q(x) for x in xs) + ']'
def kws(xs): return '#{' + ' '.join(':' + x for x in xs) + '}'
L = []; w = L.append
w(";; G2's census (plan/G2.md §6.1, L1), written by bin/census-g2 from the pinned tree (pin/ghidra.edn), jdk26u's sources and")
w(";; the pinned Maven artifacts (pin/maven.edn), with G1's index and static closure (bin/census-g1.py). See bin/census-g2.py's header.")
w(";; :g2 is the classes G2 runs: DB's and Generic's test classes with tests (not abstract), and SoftwareModeling's :generic-test")
w(";; classes that load no language (GH17 (a): on G1's test program); :g3 SoftwareModeling's :generic-test classes that load one.")
w('{:subject {:tag "Ghidra_12.2_build" :commit "8ca9077040cc43cd790babcfccf19475622a3e9a"}')
w(' :hamcrest-22-only-classes ' + str(len(H22_ONLY)))
w(' :sets')
w(' [')
for mod, sets in (('DB', ('test',)), ('Generic', ('test',)), ('SoftwareModeling', ('test', 'test.slow'))):
    cs = [c for c in classes if c['module'] == mod and c['set'] in sets]
    if mod == 'SoftwareModeling': cs = [c for c in cs if c['base'] == 'generic-test']
    by = collections.Counter(c['base'] for c in cs if runnable(c))
    tby = collections.Counter()
    for c in cs:
        if runnable(c): tby[c['base']] += c['tests']
    g2 = [c for c in cs if in_g2(c)]
    w('  {:module %s :sets %s%s :files %d :with-tests %d :abstract-with-tests %d :test-lines %d' % (
        q(mod), vec(sets), ' :base :generic-test' if mod == 'SoftwareModeling' else '', len(cs),
        sum(1 for c in cs if c['tests']), sum(1 for c in cs if c['tests'] and c['abstract']), sum(c['tests'] for c in cs if runnable(c))))
    w('   :runnable-by-base {%s} :test-lines-by-base {%s}' % (
        ' '.join(':%s %d' % kv for kv in sorted(by.items())), ' '.join(':%s %d' % kv for kv in sorted(tby.items()))))
    w('   :g2-classes %d :g2-test-lines %d :language-loaders %d :language-loader-test-lines %d' % (
        len(g2), sum(c['tests'] for c in g2), sum(1 for c in cs if runnable(c) and c['language-loader']),
        sum(c['tests'] for c in cs if runnable(c) and c['language-loader'])))
    for k in ('hamcrest-22', 'xml', 'desktop', 'security'):
        w('   :%s-users %s' % (k, vec([c['class'] for c in cs if c[k]])))
    arts = collections.Counter(a for c in cs if runnable(c) for a in c['artifacts'])
    w('   :artifacts-named {%s}' % ' '.join('%s %d' % (q(a), n) for a, n in sorted(arts.items())))
    jm = collections.Counter(m for c in cs if runnable(c) for m in c['jdk-modules'])
    w('   :jdk-modules {%s}' % ' '.join('%s %d' % (q(a), n) for a, n in sorted(jm.items())))
    # the runnable G2 classes' needs, counted a class: app-init (an AbstractGenericTest: Application.initializeApplication in the
    # development test layout, log4j-core's XML configuration), the closure flags (classes with at least one closure file that
    # carries it), the rules, the own resource reads
    rn = [c for c in cs if in_g2(c)]
    nf = collections.Counter(f for c in rn for f in c['needs']['closure-flags'])
    nr = collections.Counter(r for c in rn for r in c['needs']['rules'])
    ns = collections.Counter(r for c in rn for r in c['needs']['resources'])
    nu = collections.Counter(r for c in rn for r in c['needs']['unresolved-roots'])
    w('   :needs-summary {:classes %d :app-init %d :closure-flags {%s} :rules {%s} :resources {%s} :unresolved-roots {%s}}}' % (
        len(rn), sum(1 for c in rn if c['needs']['app-init']), ' '.join(':%s %d' % kv for kv in sorted(nf.items())),
        ' '.join(':%s %d' % kv for kv in sorted(nr.items())), ' '.join('%s %d' % (q(k), v) for k, v in sorted(ns.items())),
        ' '.join('%s %d' % (q(k), v) for k, v in sorted(nu.items()))))
w(' ]')
w(' :g2 ' + vec([c['class'] for c in classes if in_g2(c)]))
w(' :g3 ' + vec([c['class'] for c in classes if c['module'] == 'SoftwareModeling' and runnable(c) and c['base'] == 'generic-test' and c['language-loader']]))
w(' :classes')
w(' [')
for c in classes:
    w('  {:class %s :module %s :set %s :tests %d :abstract %s :base :%s :chain %s :features %s' % (
        q(c['class']), q(c['module']), q(c['set']), c['tests'], str(c['abstract']).lower(), c['base'], vec(c['chain']), kws(c['features'])))
    w('   :closure-ghidra %d :closure-modules %s :artifacts %s :jdk-modules %s :flags %s' % (
        c['closure-ghidra'], vec(c['closure-modules']), vec(c['artifacts']), vec(c['jdk-modules']), kws(c['flags'])))
    nd = c['needs']
    w('   :needs {:app-init %s :gtest %s :rules %s :resources %s :closure-flags {%s} :unresolved-roots {%s}}' % (
        str(nd['app-init']).lower(), str(nd['gtest']).lower(), kws(nd['rules']), vec(nd['resources']),
        ' '.join(':%s %d' % kv for kv in nd['closure-flags'].items()), ' '.join('%s %d' % (q(k), v) for k, v in nd['unresolved-roots'].items())))
    w('   :language-loader %s :hamcrest-22 %s :xml %s :desktop %s :security %s :g2 %s}' % (
        vec(c['language-loader']), vec(c['hamcrest-22']), vec(c['xml']), vec(c['desktop']), vec(c['security']), str(in_g2(c)).lower()))
w(' ]}')
open(OUT, 'w').write('\n'.join(L) + '\n')
# the class lists (one a line): plan/tests-g2.classes, DB's and Generic's G2 classes (the G2 program's, bin/test-g2 and
# bin/ref-g2); plan/tests-g2-softwaremodeling.classes, SoftwareModeling's (G1's test program's, GH17 (a))
if 'classes' in args:
    for name, mods in (('tests-g2.classes', ('DB', 'Generic')), ('tests-g2-softwaremodeling.classes', ('SoftwareModeling',))):
        open(os.path.join(args['classes'], name), 'w').write(''.join(c['class'] + '\n' for c in classes if in_g2(c) and c['module'] in mods))

for mod in ('DB', 'Generic', 'SoftwareModeling'):
    cs = [c for c in classes if c['module'] == mod and (mod != 'SoftwareModeling' or c['base'] == 'generic-test')]
    g2 = [c for c in cs if in_g2(c)]
    print(f'{mod}: {len(cs)} files, {sum(1 for c in cs if c["tests"])} with tests, {sum(c["tests"] for c in cs if runnable(c))} test lines runnable; '
          f'G2 {len(g2)} classes {sum(c["tests"] for c in g2)} lines; bases {dict(collections.Counter(c["base"] for c in cs if runnable(c)))}')
