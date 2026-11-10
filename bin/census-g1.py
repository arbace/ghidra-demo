#!/usr/bin/env python3
# bin/census-g1.py: GH1 (a)'s import-level census for G1, as data (census/g1.edn), from the pinned tree alone.
# Run by bin/census-g1 (python3 -I). Reads Ghidra's extracted tree, jdk26u's sources (the JDK's class names and
# their modules) and the pinned Maven artifacts (binary jars' class names; the G1 dependencies' sources jars,
# so that the closure follows into antlr-runtime and log4j). Nothing is compiled or run.
#
# The closure is static and type-name level: a file reaches every type its code names (single and on-demand
# imports, same package, java.lang, qualified names), resolved against the index; names that resolve to nothing
# (type variables, nested types, constants) are dropped. It over-approximates what javac would load (a same-package
# simple name that is also a constant's name is counted) and under-approximates reflection (strings are not
# followed: the reflective sites are listed instead). GH1 (b), javac's attribution and j2g's --analyze-only, is
# the exact successor.
import sys, os, re, zipfile, json, hashlib, collections

args = dict(a.split('=', 1) for a in sys.argv[1:])
TREE, JDK, DEPS, OUT = args['tree'], args['jdk'], args['deps'], args['out']
G = os.path.join(TREE, 'Ghidra')

# ---------------------------------------------------------------- stripping and scanning
def strip(src):
    """Java text without comments, string, text-block and char literals (each replaced by a placeholder)."""
    out = []; i = 0; n = len(src)
    while i < n:
        c = src[i]
        if c == '/' and i + 1 < n and src[i+1] == '/':
            j = src.find('\n', i); i = n if j < 0 else j
        elif c == '/' and i + 1 < n and src[i+1] == '*':
            j = src.find('*/', i + 2); i = n if j < 0 else j + 2; out.append(' ')
        elif src.startswith('"""', i):
            j = src.find('"""', i + 3)
            while j > 0 and src[j-1] == '\\': j = src.find('"""', j + 1)
            i = n if j < 0 else j + 3; out.append('""')
        elif c == '"':
            j = i + 1
            while j < n and src[j] != '"' and src[j] != '\n':
                j += 2 if src[j] == '\\' else 1
            i = j + 1; out.append('""')
        elif c == "'":
            j = i + 1
            while j < n and src[j] != "'" and src[j] != '\n':
                j += 2 if src[j] == '\\' else 1
            i = j + 1; out.append("' '")
        else:
            out.append(c); i += 1
    return ''.join(out)

PKG = re.compile(r'^\s*package\s+([\w.]+)\s*;', re.M)
IMP = re.compile(r'^\s*import\s+(static\s+)?([\w.]+)(\.\*)?\s*;', re.M)
CHAIN = re.compile(r'(?<![\w$.])([A-Za-z_$][\w$]*(?:\s*\.\s*[A-Za-z_$][\w$]*)*)')
CALL = re.compile(r'(?<![\w$.])([A-Z][\w$]*)\s*\.\s*([a-zA-Z_$][\w$]*)\s*(\()?')

# ---------------------------------------------------------------- the index
ghidra = {}      # fqn -> (module, set, path)
dups = []
def module_of(path):
    rel = os.path.relpath(path, G).split(os.sep)
    return rel[1], rel[0]   # (module, area)
for root, dirs, files in os.walk(G):
    dirs.sort()
    m = re.search(r'/src/(main|test|test\.slow|scripts|screen|test\.processors|pcodeTest|cspecTest)/java(/|$)', root + '/')
    if not m: continue
    sset = m.group(1)
    base = root[:m.end() - 1].rstrip('/')
    for f in sorted(files):
        if not f.endswith('.java'): continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, base)
        fqn = rel[:-5].replace(os.sep, '.')
        mod, area = module_of(p)
        if fqn in ghidra:
            dups.append((fqn, ghidra[fqn][2], p)); continue
        ghidra[fqn] = (mod, sset, p, area)

# the ANTLR grammars: the classes ANTLR 3 generates, by its naming (delegates as ROOT_DELEGATE)
GRAMMAR_DIR = os.path.join(G, 'Framework/SoftwareModeling/src/main/antlr/ghidra/sleigh/grammar')
GRAMMARS_BUILT = ['BooleanExpression', 'SleighLexer', 'BaseLexer', 'DisplayLexer', 'SemanticLexer',
                  'SemanticLexerHex', 'SemanticLexerIdHex', 'SleighParser', 'SleighEcho', 'SleighCompiler']
def grammar_info(name):
    t = open(os.path.join(GRAMMAR_DIR, name + '.g'), encoding='utf-8', errors='replace').read()
    kind = re.search(r'^(lexer |parser |tree )?grammar', t, re.M).group(1) or 'combined '
    imps = re.findall(r'^import\s+([\w, ]+);', t, re.M)
    imps = [x.strip() for x in imps[0].split(',')] if imps else []
    return kind.strip(), imps, t
def generated(name, prefix=''):
    kind, imps, t = grammar_info(name)
    full = prefix + name
    out = [(full + 'Lexer', name) , (full + 'Parser', name)] if kind == 'combined' else [(full, name)]
    for d in imps:
        out += generated(d, full + '_')
    return out
GEN = {}   # generated class -> grammar file it comes from
for g in GRAMMARS_BUILT:
    for cls, src in generated(g):
        GEN.setdefault(cls, src)
GEN_DELETED = [c for c in GEN if c.startswith('SleighLexer')]   # build.gradle deletes SleighLexer*.java
for c in GEN_DELETED: del GEN[c]
for cls, src in GEN.items():
    ghidra['ghidra.sleigh.grammar.' + cls] = ('SoftwareModeling', 'generated', os.path.join(GRAMMAR_DIR, src + '.g'), 'Framework')
ANTLR_GENERATED_USES = {
  'lexer': ['org.antlr.runtime.Lexer', 'org.antlr.runtime.CharStream', 'org.antlr.runtime.RecognizerSharedState',
            'org.antlr.runtime.RecognitionException', 'org.antlr.runtime.NoViableAltException', 'org.antlr.runtime.DFA',
            'org.antlr.runtime.MismatchedSetException', 'org.antlr.runtime.EarlyExitException', 'org.antlr.runtime.BaseRecognizer',
            'org.antlr.runtime.FailedPredicateException', 'org.antlr.runtime.IntStream', 'org.antlr.runtime.Token'],
  'parser': ['org.antlr.runtime.Parser', 'org.antlr.runtime.TokenStream', 'org.antlr.runtime.RecognizerSharedState',
             'org.antlr.runtime.RecognitionException', 'org.antlr.runtime.NoViableAltException', 'org.antlr.runtime.BitSet',
             'org.antlr.runtime.ParserRuleReturnScope', 'org.antlr.runtime.Token', 'org.antlr.runtime.DFA',
             'org.antlr.runtime.EarlyExitException', 'org.antlr.runtime.MismatchedSetException',
             'org.antlr.runtime.FailedPredicateException', 'org.antlr.runtime.IntStream', 'org.antlr.runtime.tree.CommonTree',
             'org.antlr.runtime.tree.CommonTreeAdaptor', 'org.antlr.runtime.tree.TreeAdaptor',
             'org.antlr.runtime.tree.RewriteRuleTokenStream', 'org.antlr.runtime.tree.RewriteRuleSubtreeStream',
             'org.antlr.runtime.tree.RewriteEarlyExitException'],
  'tree': ['org.antlr.runtime.tree.TreeParser', 'org.antlr.runtime.tree.TreeNodeStream', 'org.antlr.runtime.tree.TreeRuleReturnScope',
           'org.antlr.runtime.tree.CommonTree', 'org.antlr.runtime.RecognizerSharedState', 'org.antlr.runtime.RecognitionException',
           'org.antlr.runtime.NoViableAltException', 'org.antlr.runtime.BitSet', 'org.antlr.runtime.DFA',
           'org.antlr.runtime.EarlyExitException', 'org.antlr.runtime.MismatchedSetException', 'org.antlr.runtime.Token'],
}
ANTLR_GENERATED_USES['combined'] = ANTLR_GENERATED_USES['lexer'] + ANTLR_GENERATED_USES['parser']

jdk = {}         # fqn -> module
for mod in sorted(os.listdir(JDK)):
    for os_ in ('share', 'unix', 'linux'):
        d = os.path.join(JDK, mod, os_, 'classes')
        if not os.path.isdir(d): continue
        for root, dirs, files in os.walk(d):
            for f in files:
                if f.endswith('.java') and f != 'module-info.java' and f != 'package-info.java':
                    jdk.setdefault(os.path.relpath(os.path.join(root, f), d)[:-5].replace(os.sep, '.'), mod)
GENSRC = args.get('jdkgen')   # the JDK build's generated sources (java.nio's buffers, charsets, ...)
if GENSRC and os.path.isdir(GENSRC):
    for mod in sorted(os.listdir(GENSRC)):
        d = os.path.join(GENSRC, mod)
        for root, dirs, files in os.walk(d):
            for f in files:
                if f.endswith('.java') and f not in ('module-info.java', 'package-info.java'):
                    jdk.setdefault(os.path.relpath(os.path.join(root, f), d)[:-5].replace(os.sep, '.'), mod)

deps = {}        # fqn -> coord (binary jars)
dep_src = {}     # fqn -> (coord, jar path, entry) (sources jars of the followed artifacts)
FOLLOW = ['org.antlr:antlr-runtime:3.5.2', 'org.apache.logging.log4j:log4j-api:2.26.1',
          'org.apache.logging.log4j:log4j-core:2.26.1', 'junit:junit:4.13.2', 'org.hamcrest:hamcrest:2.2',
          'org.hamcrest:hamcrest-core:1.3']
pin = open(args['pin']).read()
coords = re.findall(r'\{:coord "([^"]+)"', pin)
dep_services = {}  # coord -> {service: [providers]}
dep_resources = {} # coord -> [notable resources]
for c in coords:
    g, a, v = c.split(':')
    jar = os.path.join(DEPS, g.replace('.', '/'), a, v, f'{a}-{v}.jar')
    if not os.path.exists(jar): continue
    with zipfile.ZipFile(jar) as z:
        for e in z.namelist():
            if e.endswith('.class') and not e.startswith('META-INF/') and '$' not in e and not e.endswith('module-info.class'):
                deps.setdefault(e[:-6].replace('/', '.'), c)
            if e.startswith('META-INF/services/') and not e.endswith('/'):
                dep_services.setdefault(c, {})[e[len('META-INF/services/'):]] = [
                    l.strip() for l in z.read(e).decode('utf-8', 'replace').splitlines() if l.strip() and not l.startswith('#')]
            if e.endswith('Log4j2Plugins.dat') or e.endswith('log4j-provider.properties') or e.startswith('META-INF/versions/') and e.endswith('/') and e.count('/') == 3:
                dep_resources.setdefault(c, []).append(e)
    if c in FOLLOW:
        sj = jar[:-4] + '-sources.jar'
        with zipfile.ZipFile(sj) as z:
            for e in z.namelist():
                if e.endswith('.java') and not e.startswith('META-INF/') and not e.endswith('-info.java'):
                    dep_src.setdefault(e[:-5].replace('/', '.'), (c, sj, e))

def kind_of(fqn):
    if fqn in ghidra: return 'ghidra'
    if fqn in dep_src or fqn in deps: return 'dep'
    if fqn in jdk: return 'jdk'
    return None
ALL_PKGS = set()
for d in (ghidra, jdk, deps, dep_src):
    for k in d: ALL_PKGS.add(k.rsplit('.', 1)[0])

def top_of(qual):
    """the longest prefix of a dotted name that is a known type"""
    parts = qual.split('.')
    for k in range(len(parts), 0, -1):
        cand = '.'.join(parts[:k])
        if kind_of(cand): return cand, parts[k:]
    return None, None

# ---------------------------------------------------------------- per-file facts
FLAGS = {
  'reflection':   r'\bClass\s*\.\s*forName\b|\.\s*(getMethods?|getDeclaredMethods?|getFields?|getDeclaredFields?|getConstructors?|getDeclaredConstructors?|newInstance|setAccessible)\s*\(|\bProxy\s*\.\s*newProxyInstance\b|\bMethodHandles\b',
  'class-for-name': r'\bClass\s*\.\s*forName\b|\bforName\s*\(',
  'service-loader': r'\bServiceLoader\b',
  'class-resources': r'\.\s*(getResource|getResourceAsStream|getResources|getSystemResource|getSystemResources|getSystemResourceAsStream)\s*\(',
  'class-loader': r'\bClassLoader\b|\.\s*getClassLoader\s*\(|\bgetContextClassLoader\b',
  'threads': r'\bnew\s+Thread\s*\(|\bExecutorService\b|\bExecutors\s*\.|\bThreadPoolExecutor\b|\bCompletableFuture\b',
  'synchronized': r'\bsynchronized\b',
  'system-exit': r'\bSystem\s*\.\s*exit\s*\(|\bRuntime\s*\.\s*getRuntime\s*\(\s*\)\s*\.\s*(exit|halt)\b',
  'system-properties': r'\bSystem\s*\.\s*(getProperty|setProperty|getProperties)\s*\(|\bInteger\s*\.\s*getInteger\s*\(|\bBoolean\s*\.\s*getBoolean\s*\(',
  'environment': r'\bSystem\s*\.\s*getenv\s*\(',
  'processes': r'\bProcessBuilder\b|\.\s*exec\s*\(',
  'references': r'\b(WeakReference|SoftReference|PhantomReference|ReferenceQueue|Cleaner|WeakHashMap)\b',
  'serialization': r'\bObject(Input|Output)Stream\b|\bSerializable\b',
  'zip': r'\b(Deflater|Inflater|DeflaterOutputStream|InflaterInputStream|ZipFile|ZipInputStream|ZipOutputStream|JarFile|GZIPInputStream|GZIPOutputStream)\b',
  'jmx': r'\bManagementFactory\b|\bMBeanServer\b|\bjavax\s*\.\s*management\b',
  'static-initializer': r'(?<![\w$])static\s*\{',
  'native-methods': r'\bnative\s+[\w<>\[\], ]+\s+\w+\s*\(',
  'annotations-at-runtime': r'\.\s*(getAnnotation|getAnnotations|isAnnotationPresent|getDeclaredAnnotations?)\s*\(',
  'lambdas': r'->|::',
  'records': r'(?<![\w$.])record\s+[A-Z]\w*\s*[(<]',
  'switch-patterns': r'\bcase\s+[A-Z]\w*\s+[a-z]\w*\s*(->|:)',
}
FLAGS_RE = {k: re.compile(v) for k, v in FLAGS.items()}

facts = {}
def file_text(fqn):
    k = kind_of(fqn)
    if k == 'ghidra':
        p = ghidra[fqn][2]
        return open(p, encoding='utf-8', errors='replace').read()
    if fqn in dep_src:
        c, sj, e = dep_src[fqn]
        with zipfile.ZipFile(sj) as z:
            return z.read(e).decode('utf-8', 'replace')
    return None

def analyze(fqn):
    if fqn in facts: return facts[fqn]
    raw = file_text(fqn)
    if raw is None:
        facts[fqn] = None; return None
    is_gen = kind_of(fqn) == 'ghidra' and ghidra[fqn][1] == 'generated'
    pkg = fqn.rsplit('.', 1)[0]
    if is_gen:
        # a generated class: its grammar's code (actions, @header imports, @members) and ANTLR's runtime
        cls = fqn.rsplit('.', 1)[1]
        kind, _, gtext = grammar_info(GEN[cls])
        sup = re.search(r'superClass\s*=\s*(\w+)', gtext)
        text = strip(gtext)
        extra = ANTLR_GENERATED_USES[kind] + ([pkg + '.' + sup.group(1)] if sup else [])
        extra += [pkg + '.' + d for d in GEN if d.startswith(cls + '_') and '_' not in d[len(cls) + 1:]]
        if kind == 'combined': extra += [pkg + '.' + GEN[cls] + 'Lexer', pkg + '.' + GEN[cls] + 'Parser']
        hdr = re.findall(r'import\s+([\w.]+)(\.\*)?\s*;', ' '.join(re.findall(r'@header\s*\{([^}]*)\}', gtext)))
        imports = [(False, a, bool(b)) for a, b in hdr]
    else:
        text = strip(raw)
        m = PKG.search(text); pkg = m.group(1) if m else pkg
        imports = [(bool(s), n, bool(st)) for s, n, st in IMP.findall(text)]
        extra = []
    single = {}; star = []
    for static, name, isstar in imports:
        if static:
            t, rest = top_of(name)
            if t: single.setdefault(name.rsplit('.', 1)[1] if not isstar else '', t); extra.append(t)
        elif isstar:
            star.append(name)
        else:
            single[name.rsplit('.', 1)[1]] = name
    body = re.sub(r'^\s*(package|import)\s[^;]*;', ' ', text, flags=re.M)
    refs = set(extra)
    unresolved_imports = []
    for s, n in single.items():
        if not s: continue
        t, rest = top_of(n)
        if t: refs.add(t)
        else: unresolved_imports.append(n)
    def resolve_simple(s):
        if s in single:
            t, _ = top_of(single[s]); return t
        c = pkg + '.' + s
        if kind_of(c): return c
        for p in star:
            c = p + '.' + s
            if kind_of(c): return c
            t, _ = top_of(c)   # a nested type of a star-imported class
            if t and t != p: return t
        c = 'java.lang.' + s
        if c in jdk: return c
        return None
    members = collections.Counter()
    for m in CHAIN.finditer(body):
        chain = re.sub(r'\s+', '', m.group(1))
        first = chain.split('.')[0]
        if first[0].isupper():
            t = resolve_simple(first)
            if t: refs.add(t)
        elif '.' in chain and any(x[:1].isupper() for x in chain.split('.')[1:]):
            t, _ = top_of(chain)
            if t: refs.add(t)
    for m in CALL.finditer(body):
        t = resolve_simple(m.group(1))
        if t and kind_of(t) == 'jdk':
            members[f'{t}#{m.group(2)}' + ('()' if m.group(3) else '')] += 1
    refs.discard(fqn)
    flags = sorted(k for k, r in FLAGS_RE.items() if r.search(body))
    facts[fqn] = {'refs': refs, 'flags': flags, 'members': members, 'lines': raw.count('\n'),
                  'bytes': len(raw.encode('utf-8')), 'unresolved-imports': unresolved_imports,
                  'extends': (re.search(r'\bclass\s+\w+(?:<[^{]*?>)?\s+extends\s+([\w.]+)', body) or [None, None])[1],
                  'pkg': pkg, 'body': body}
    return facts[fqn]

def closure(roots, follow_deps=True):
    seen = set(); todo = list(roots); edges = {}
    while todo:
        f = todo.pop()
        if f in seen: continue
        seen.add(f)
        a = analyze(f)
        if a is None: continue
        for r in sorted(a['refs'], reverse=True):
            k = kind_of(r)
            if k == 'ghidra' or (k == 'dep' and follow_deps and r in dep_src):
                if r not in seen:
                    edges.setdefault(r, f); todo.append(r)
            else:
                edges.setdefault(r, f)
    return seen, edges

def path_to(edges, target, roots):
    p = [target]
    while p[-1] not in roots and p[-1] in edges and len(p) < 40:
        p.append(edges[p[-1]])
    return list(reversed(p))

def summarize(name, roots):
    seen, edges = closure(roots)
    gh = sorted(f for f in seen if kind_of(f) == 'ghidra')
    dp = sorted(f for f in seen if kind_of(f) == 'dep' and f in dep_src)
    ext = set()
    for f in seen:
        a = facts.get(f)
        if a: ext |= {r for r in a['refs'] if kind_of(r) in ('jdk',) or (kind_of(r) == 'dep' and r not in dep_src)}
    jdk_used = sorted(r for r in ext if kind_of(r) == 'jdk')
    dep_bin = sorted(r for r in ext if kind_of(r) == 'dep')
    by_mod = collections.Counter(); by_pkg = collections.Counter()
    for f in gh:
        by_mod[ghidra[f][0] + ('' if ghidra[f][1] == 'main' else '/' + ghidra[f][1])] += 1
        by_pkg[f.rsplit('.', 1)[0]] += 1
    dep_by = collections.Counter(dep_src[f][0] for f in dp)
    jdk_mod = collections.Counter(jdk[r] for r in jdk_used)
    jdk_pkg = collections.Counter(r.rsplit('.', 1)[0] for r in jdk_used)
    users = collections.defaultdict(set)
    for f in seen:
        a = facts.get(f)
        if a:
            for r in a['refs']:
                if kind_of(r) == 'jdk': users[r].add(f)
    members = collections.Counter()
    for f in seen:
        a = facts.get(f)
        if a: members.update(a['members'])
    flags = collections.defaultdict(list)
    for f in sorted(seen):
        a = facts.get(f)
        if a:
            for fl in a['flags']: flags[fl].append(f)
    return {'seen': seen, 'edges': edges, 'ghidra': gh, 'deps': dp, 'dep-bin': dep_bin, 'jdk': jdk_used,
            'by-module': by_mod, 'by-package': by_pkg, 'dep-by': dep_by, 'jdk-modules': jdk_mod, 'jdk-packages': jdk_pkg,
            'jdk-users': users, 'members': members, 'flags': flags,
            'lines': sum(facts[f]['lines'] for f in gh if facts.get(f)),
            'dep-lines': sum(facts[f]['lines'] for f in dp if facts.get(f))}

# ---------------------------------------------------------------- G1's roots
SLEIGH = ['ghidra.pcodeCPort.slgh_compile.SleighCompile']
sc = summarize('sleigh-compile', SLEIGH)
sc_nodeps = closure(SLEIGH, follow_deps=False)[0]

# the tests of SoftwareModeling: each test file's base chain, JUnit features, its own closure's reach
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
APP_BASES = {'generic.test.AbstractGenericTest', 'ghidra.test.AbstractGhidraHeadlessIntegrationTest',
             'ghidra.test.AbstractGhidraHeadedIntegrationTest', 'generic.test.AbstractGuiTest'}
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

tests = []
for fqn, (mod, sset, p, area) in sorted(ghidra.items()):
    if mod != 'SoftwareModeling' or sset not in ('test', 'test.slow'): continue
    a = analyze(fqn)
    body = a['body']
    feats = {k: len(r.findall(body)) for k, r in JUNIT_RE.items()}
    chain = base_chain(fqn)
    seen, edges = closure([fqn])
    base = ('generic-test' if any(c in APP_BASES for c in chain) else
            'gtest' if 'generic.test.AbstractGTest' in chain else 'plain')
    tests.append({'class': fqn, 'set': sset, 'chain': chain, 'feats': feats, 'base': base,
                  'app-base': base == 'generic-test',
                  'closure-ghidra': sum(1 for f in seen if kind_of(f) == 'ghidra'),
                  'closure-modules': sorted({ghidra[f][0] for f in seen if kind_of(f) == 'ghidra'}),
                  'resources': [r for r in re.findall(r'"([^"]*\.(?:slaspec|sla|xml|sinc|ldefs|pspec|cspec|txt|bin|gzf))"', open(p, encoding='utf-8', errors='replace').read())]})

# JUnit features over every test source set of the repository (the survey's counts that the rate limit stopped)
allj = collections.Counter(); allj_files = collections.Counter(); ntest_files = 0
for fqn, (mod, sset, p, area) in ghidra.items():
    if sset not in ('test', 'test.slow', 'pcodeTest', 'test.processors', 'cspecTest'): continue
    body = strip(open(p, encoding='utf-8', errors='replace').read())
    if not re.search(r'@Test\b', body): continue
    ntest_files += 1
    for k, r in JUNIT_RE.items():
        n = len(r.findall(body))
        if n: allj[k] += n; allj_files[k] += 1

# ---------------------------------------------------------------- the Sleigh specs
specs = []
for root, dirs, files in os.walk(TREE):
    dirs.sort()
    for f in sorted(files):
        if f.endswith('.slaspec'):
            specs.append(os.path.join(root, f))
INC = re.compile(r'^\s*@include\s+"([^"]*)"', re.M)
def includes(path, seen):
    try: t = open(path, encoding='utf-8', errors='replace').read()
    except OSError: return ['MISSING ' + path]
    out = []
    for inc in INC.findall(t):
        q = os.path.normpath(os.path.join(os.path.dirname(path), inc)) if not inc.startswith('/') and '$(' not in inc else inc
        if '$(' in inc: out.append('VARIABLE ' + inc); continue
        if q in seen: continue
        seen.add(q); out.append(q); out += includes(q, seen)
    return out
spec_rows = []
for s in specs:
    rel = os.path.relpath(s, TREE)
    m = re.match(r'Ghidra/Processors/([^/]+)/', rel)
    inc = includes(s, set())
    allf = [s] + [i for i in inc if not i.startswith(('MISSING', 'VARIABLE'))]
    size = sum(os.path.getsize(x) for x in allf)
    h = hashlib.sha256()
    for x in allf: h.update(open(x, 'rb').read())
    spec_rows.append({'spec': rel, 'processor': m.group(1) if m else None,
                      'compiled-by-build': bool(m) and '/data/languages/' in rel,
                      'includes': [os.path.relpath(i, TREE) if not i.startswith(('MISSING', 'VARIABLE')) else i for i in inc],
                      'bytes': size, 'inputs-sha256': h.hexdigest()})
proc_opts = {}
for d in sorted(os.listdir(os.path.join(G, 'Processors'))):
    bg = os.path.join(G, 'Processors', d, 'build.gradle')
    if not os.path.exists(bg): continue
    t = open(bg).read()
    applies = 'processorProject.gradle' in t
    m = re.search(r'sleighCompileOptions\s*=\s*\[(.*?)\]', t, re.S)
    opts = []
    if m:
        body = re.sub(r'//[^\n]*', '', m.group(1))
        opts = re.findall(r'["\']([^"\']+)["\']', body)
    proc_opts[d] = {'applies-processorProject': applies, 'sleighCompileOptions': opts}

# ---------------------------------------------------------------- notable class initializers in the closure
def static_inits(fqn):
    """What a class's static initialization does, as names (no code is copied): the types it constructs (new T)
    and the Type.member calls in static blocks and in static final fields' initializers."""
    a = facts.get(fqn)
    if not a: return []
    body = a['body']; parts = []
    for m in re.finditer(r'(?<![\w$])static\s*\{', body):
        i = m.end(); depth = 1
        while i < len(body) and depth:
            depth += {'{': 1, '}': -1}.get(body[i], 0); i += 1
        parts.append(body[m.end():i])
    for m in re.finditer(r'(?<![\w$])(?:private|public|protected)?\s*static\s+final\s+[\w<>\[\], .?]+\s+\w+\s*=\s*([^;]{0,400});', body):
        parts.append(m.group(1))
    names = set()
    for p in parts:
        names |= {'new ' + t for t in re.findall(r'\bnew\s+([A-Z][\w$]*)', p)}
        names |= {f'{t}.{mm}' for t, mm in re.findall(r'(?<![\w$.])([A-Z][\w$]*)\s*\.\s*([a-z][\w$]*)\s*\(', p)}
        names |= {f'{mm}()' for mm in re.findall(r'(?<![\w$.])([a-z][\w$]*)\s*\(', p)
                  if mm not in ('if', 'for', 'while', 'switch', 'catch', 'synchronized', 'return', 'new', 'super', 'this', 'try')}
    return sorted(names)

# the core: SleighCompile's closure restricted to ghidra.pcodeCPort and ghidra.sleigh.grammar; the Ghidra types
# outside it that core files name are its boundary (where the type closure leaves the compiler)
CORE = ('ghidra.pcodeCPort.', 'ghidra.sleigh.grammar.')
core = sorted(f for f in sc['ghidra'] if f.startswith(CORE))
boundary = collections.defaultdict(set)
for f in core:
    for r in facts[f]['refs']:
        if kind_of(r) == 'ghidra' and not r.startswith(CORE): boundary[r].add(f)
core_lines = sum(facts[f]['lines'] for f in core)

# ---------------------------------------------------------------- write EDN
def q(s): return json.dumps(s)
def kw(s): return ':' + re.sub(r'[^\w.\-/?*+!]', '-', s)
L = []
w = L.append
w(';; G1\'s census (GH1 (a)), written by bin/census-g1 from the pinned tree (pin/ghidra.edn), jdk26u\'s sources and')
w(';; the pinned Maven artifacts (pin/maven.edn). Static and type-name level: see bin/census-g1.py\'s header.')
w('{:subject {:tag "Ghidra_12.2_build" :commit "8ca9077040cc43cd790babcfccf19475622a3e9a"}')
nmain = sum(1 for v in ghidra.values() if v[1] == 'main')
cnt = collections.Counter(v[1] for v in ghidra.values())
w(f' :tree {{:java-files {sum(v for k, v in cnt.items() if k != "generated")} :by-source-set {{{" ".join(f"{q(k)} {v}" for k, v in sorted(cnt.items()) if k != "generated")}}}')
w(f'        :duplicate-fqns {len(dups)} :antlr-generated-classes [{" ".join(q(c) for c in sorted(GEN))}]')
w(f'        :antlr-generated-deleted [{" ".join(q(c) for c in sorted(GEN_DELETED))}]}}')
w(' :sleigh-compile')
w(f' {{:roots [{" ".join(q(r) for r in SLEIGH)}]')
w(f'  :ghidra-files {len(sc["ghidra"])} :ghidra-lines {sc["lines"]} :ghidra-files-without-following-deps {sum(1 for f in sc_nodeps if kind_of(f) == "ghidra")}')
w(f'  :by-module {{{" ".join(f"{q(k)} {v}" for k, v in sorted(sc["by-module"].items()))}}}')
w(f'  :by-package {{{" ".join(f"{q(k)} {v}" for k, v in sorted(sc["by-package"].items()))}}}')
w(f'  :pcodeCPort-files {sum(1 for f in sc["ghidra"] if f.startswith("ghidra.pcodeCPort."))} :pcodeCPort-files-in-tree {sum(1 for f, v in ghidra.items() if f.startswith("ghidra.pcodeCPort.") and v[1] == "main")}')
w(f'  :generated {sum(1 for f in sc["ghidra"] if ghidra[f][1] == "generated")}')
w(f'  :dependency-sources-followed [{" ".join(q(c) for c in FOLLOW)}]')
w(f'  :dependency-files {{{" ".join(f"{q(k)} {v}" for k, v in sorted(sc["dep-by"].items()))}}} :dependency-lines {sc["dep-lines"]}')
w(f'  :dependency-binary-only [{" ".join(q(c) for c in sc["dep-bin"])}]')
unres = {f: facts[f]['unresolved-imports'] for f in sc['deps'] + sc['ghidra'] if facts.get(f) and facts[f]['unresolved-imports']}
roots = collections.Counter()
for f, us in unres.items():
    for u in {'.'.join(x.split('.')[:2]) for x in us}: roots[u] += 1
w('  ;; closure files (dependencies\' sources, Ghidra) importing types that no pinned artifact, Ghidra or the JDK has:')
w('  ;; the dependencies\' optional and annotation-only compile dependencies, by package root (files importing)')
w(f'  :unresolvable-import-files {len(unres)} :unresolvable-import-roots {{{" ".join(f"{q(k)} {v}" for k, v in roots.most_common())}}}')
w('  :unresolvable-imports {' + '\n   '.join(f'{q(f)} [{" ".join(q(u) for u in sorted(set(us)))}]' for f, us in sorted(unres.items())) + '}')
w('  :dependency-closure [' + '\n   '.join(q(f) for f in sc['deps']) + ']')
w(f'  :jdk-classes {len(sc["jdk"])} :jdk-modules {{{" ".join(f"{q(k)} {v}" for k, v in sorted(sc["jdk-modules"].items()))}}}')
w(f'  :jdk-packages {{{" ".join(f"{q(k)} {v}" for k, v in sorted(sc["jdk-packages"].items()))}}}')
w('  ;; each JDK class: the number of closure files (Ghidra and followed dependencies) that name it')
w('  :jdk-class-users {' + ' '.join(f'{q(k)} {len(sc["jdk-users"][k])}' for k in sc['jdk']) + '}')
w('  ;; static members called or read through a JDK class name (Class.member), with counts')
w('  :jdk-static-members {' + ' '.join(f'{q(k)} {v}' for k, v in sorted(sc['members'].items())) + '}')
w('  :reach')
w('  {' + '\n   '.join(f'{kw(k)} {{:files {len(v)} :ghidra [{" ".join(q(x) for x in v if kind_of(x) == "ghidra")}] :deps {len([x for x in v if kind_of(x) == "dep"])}}}' for k, v in sorted(sc['flags'].items())) + '}')
desk = sorted(r for r in sc['jdk'] if jdk[r] == 'java.desktop')
w('  :java-desktop-classes [' + ' '.join(q(r) for r in desk) + ']')
w('  :java-desktop-users {' + ' '.join(f'{q(r)} [{" ".join(q(u) for u in sorted(sc["jdk-users"][r]))}]' for r in desk) + '}')
xml = sorted(r for r in sc['jdk'] if jdk[r] in ('java.xml',))
w('  :java-xml-classes [' + ' '.join(q(r) for r in xml) + ']')
w('  :java-xml-users {' + ' '.join(f'{q(r)} [{" ".join(q(u) for u in sorted(sc["jdk-users"][r]))}]' for r in xml) + '}')
w('  :paths {' + ' '.join(f'{q(t)} [{" ".join(q(x) for x in path_to(sc["edges"], t, set(SLEIGH)))}]'
      for t in ['ghidra.util.SystemUtilities', 'org.apache.logging.log4j.core.config.Configurator', 'org.apache.logging.log4j.LogManager',
                'ghidra.framework.Application', 'java.awt.Font', 'javax.swing.SwingUtilities', 'ghidra.util.Swing',
                'java.util.ServiceLoader', 'org.apache.logging.log4j.core.config.plugins.util.PluginManager', 'javax.xml.parsers.SAXParserFactory',
                'org.apache.logging.log4j.core.config.xml.XmlConfiguration']
      if t in sc['seen'] or t in sc['edges']) + '}')
w('  :class-initializers {' + '\n   '.join(f'{q(f)} [{" ".join(q(s) for s in static_inits(f))}]' for f in sc['ghidra'] if static_inits(f)) + '}')
w(f'  :core {{:prefixes [{" ".join(q(c) for c in CORE)}] :files {len(core)} :lines {core_lines} :generated {sum(1 for f in core if ghidra[f][1] == "generated")}')
w('   :boundary {' + '\n    '.join(f'{q(r)} [{" ".join(q(u) for u in sorted(us))}]' for r, us in sorted(boundary.items())) + '}}')
w('  :ghidra-closure [' + '\n   '.join(q(f) for f in sc['ghidra']) + ']}')
w(' :dependencies')
w(' {:service-files {' + '\n   '.join(f'{q(c)} {{{" ".join(f"{q(s)} [{" ".join(q(p) for p in ps)}]" for s, ps in sorted(sv.items()))}}}' for c, sv in sorted(dep_services.items())) + '}')
w('  :notable-resources {' + ' '.join(f'{q(c)} [{" ".join(q(r) for r in rs)}]' for c, rs in sorted(dep_resources.items())) + '}}')
w(' :software-modeling-tests')
w(f' {{:files {len(tests)} :by-set {{{" ".join(f"{q(k)} {v}" for k, v in collections.Counter(t["set"] for t in tests).items())}}}')
w(f'  :test-methods {sum(t["feats"]["test-methods"] for t in tests)}')
w('  ;; :plain no Ghidra base class; :gtest generic.test.AbstractGTest (JUnit rules TestName, RepeatedTestRule,')
w('  ;; IgnoreUnfinishedRule; SystemUtilities and UniversalIdGenerator in its class initializer; no Application);')
w('  ;; :generic-test generic.test.AbstractGenericTest (the Application initialized, log4j-core XML, RuleChain, TestWatcher)')
for b in ('plain', 'gtest', 'generic-test'):
    tb = [t for t in tests if t['base'] == b]
    w(f'  :base-{b} {{:files {len(tb)} :with-tests {sum(1 for t in tb if t["feats"]["test-methods"])} :test-methods {sum(t["feats"]["test-methods"] for t in tb)} :small-closure-files {sum(1 for t in tb if t["closure-ghidra"] < 300 and t["feats"]["test-methods"])}}}')
w('  :features-total {' + ' '.join(f'{kw(k)} {sum(t["feats"][k] for t in tests)}' for k in JUNIT) + '}')
w('  :features-files {' + ' '.join(f'{kw(k)} {sum(1 for t in tests if t["feats"][k])}' for k in JUNIT) + '}')
w('  :classes')
w('  [' + '\n   '.join('{' + f':class {q(t["class"])} :set {q(t["set"])} :tests {t["feats"]["test-methods"]} :application-base {str(t["app-base"]).lower()} '
                  f':base :{t["base"]} :chain [{" ".join(q(c) for c in t["chain"])}] '
                  f':features #{{{" ".join(kw(k) for k, v in t["feats"].items() if v and k != "test-methods")}}} '
                  f':closure-ghidra {t["closure-ghidra"]} :closure-modules [{" ".join(q(m) for m in t["closure-modules"])}] '
                  f':resources [{" ".join(q(r) for r in t["resources"])}]' + '}' for t in tests) + ']}')
w(' :junit-features-all-tests')
w(f' {{:test-files {ntest_files} :occurrences {{{" ".join(f"{kw(k)} {allj[k]}" for k in JUNIT)}}}')
w(f'  :files {{{" ".join(f"{kw(k)} {allj_files[k]}" for k in JUNIT)}}}}}')
w(' :sleigh-specs')
nb = sum(1 for s in spec_rows if s['compiled-by-build'])
w(f' {{:slaspec-files {len(spec_rows)} :compiled-by-processor-builds {nb} :processor-modules {len({s["processor"] for s in spec_rows if s["processor"]})}')
w(f'  :bytes-with-includes {sum(s["bytes"] for s in spec_rows if s["compiled-by-build"])}')
w(f'  :include-files {len({i for s in spec_rows for i in s["includes"]})} :variable-includes {sum(1 for s in spec_rows for i in s["includes"] if i.startswith("VARIABLE"))} :missing-includes {sum(1 for s in spec_rows for i in s["includes"] if i.startswith("MISSING"))}')
w('  :processor-options {' + '\n   '.join(f'{q(d)} {{:applies-processorProject {str(v["applies-processorProject"]).lower()} :options [{" ".join(q(o) for o in v["sleighCompileOptions"])}]}}' for d, v in proc_opts.items()) + '}')
w('  :specs')
w('  [' + '\n   '.join('{' + f':spec {q(s["spec"])} :processor {q(s["processor"]) if s["processor"] else "nil"} :compiled-by-build {str(s["compiled-by-build"]).lower()} '
                  f':bytes {s["bytes"]} :inputs-sha256 {q(s["inputs-sha256"])} :includes [{" ".join(q(i) for i in s["includes"])}]' + '}' for s in spec_rows) + ']}}')
open(OUT, 'w').write('\n'.join(L) + '\n')

# a short summary on stdout
print(f'tree: {sum(v for k, v in cnt.items() if k != "generated")} java files {dict(cnt)} dups {len(dups)}')
print(f'SleighCompile closure: {len(sc["ghidra"])} ghidra files ({sc["lines"]} lines), without following deps {sum(1 for f in sc_nodeps if kind_of(f) == "ghidra")}')
print('  by module', dict(sc['by-module']))
print('  deps followed', dict(sc['dep-by']), 'lines', sc['dep-lines'], 'binary-only', len(sc['dep-bin']))
print('  jdk classes', len(sc['jdk']), dict(sc['jdk-modules']))
print('  reach', {k: (len(v), sum(1 for x in v if kind_of(x) == 'ghidra')) for k, v in sc['flags'].items()})
print('  desktop', desk)
print('  xml', xml)
print('unresolvable imports', len(unres), roots.most_common())
print(f'core: {len(core)} files {core_lines} lines, boundary {len(boundary)} types')
print('  boundary', sorted(boundary))
for b in ('plain', 'gtest', 'generic-test'):
    tb = [t for t in tests if t['base'] == b]
    print(f'  tests base {b}: {len(tb)} files, {sum(1 for t in tb if t["feats"]["test-methods"])} with tests, {sum(t["feats"]["test-methods"] for t in tb)} methods')
print(f'tests: {len(tests)} files')
print(f'all tests: {ntest_files} files', dict(allj_files))
print(f'specs: {len(spec_rows)} ({nb} by processor builds)')
