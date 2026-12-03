#!/usr/bin/env python3
# bin/census-g4.py: G4's census as data (census/g4.edn), from what bin/ref-g4 left in its work directory: the class files javac
# made (compile), the private tree (tree), the launcher's runs (analyze: the class-load logs, the exports' meta, the threads,
# the projects), the real analyzeHeadless's runs (headless) and the trace of one run's files (trace). Run by bin/census-g4
# (python3 -I). Nothing is compiled or run here.
#
# The type closure is class-file level (GH1 (b)'s successor to census/g1.edn's import level): a class reaches every class its
# constant pool names (CONSTANT_Class, the descriptors of NameAndType and MethodType, its own fields' and methods' descriptors),
# from the roots: the demo's launcher G4Headless and its export G4Export, and the reflective roots the runs showed (every
# extension point ClassSearcher loaded by the export's time, every ServiceLoader provider listed in META-INF/services of the program's jars and
# resources whose service the closure names); :discovery-closure-adds counts what every other potential extension point
# ClassSearcher found (not refused as not of interest) would add. It stops at the JDK (its classes counted by module, not followed) and names the
# classes nothing provides. The runtime closure is the JDK's class-load logs of the runs (one JVM an ELF), unioned.
import sys, os, re, zipfile, struct, collections, hashlib

args = dict(a.split('=', 1) for a in sys.argv[1:])
W, TREE, JDKSRC, OUT, REPO = args['work'], args['tree'], args['jdksrc'], args['out'], args['repo']
MODULES = args['modules'].split(',')
JARS = [j for j in args['jars'].split(':') if j]
AREA = dict(a.split('=') for a in args['areas'].split(','))

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

# ------------------------------------------------------------------ class files
def parse(b):
    """(this, super, interfaces, refs, methodrefs, strings) of one class file"""
    if b[:4] != b'\xca\xfe\xba\xbe': return None
    n = struct.unpack('>H', b[8:10])[0]; i = 10; cp = [None] * n; k = 1
    while k < n:
        t = b[i]
        if t == 1:
            ln = struct.unpack('>H', b[i+1:i+3])[0]; cp[k] = (1, b[i+3:i+3+ln].decode('utf-8', 'replace')); i += 3 + ln
        elif t in (3, 4): cp[k] = (t,); i += 5
        elif t in (5, 6): cp[k] = (t,); i += 9; k += 1
        elif t in (7, 8, 16, 19, 20): cp[k] = (t, struct.unpack('>H', b[i+1:i+3])[0]); i += 3
        elif t in (9, 10, 11, 12, 17, 18): cp[k] = (t,) + struct.unpack('>HH', b[i+1:i+5]); i += 5
        elif t == 15: cp[k] = (t, b[i+1], struct.unpack('>H', b[i+2:i+4])[0]); i += 4
        else: raise ValueError('constant tag %d' % t)
        k += 1
    u = lambda x: cp[x][1]
    acc, this, sup = struct.unpack('>HHH', b[i:i+6]); i += 6
    ni = struct.unpack('>H', b[i:i+2])[0]; i += 2
    ifs = [u(cp[struct.unpack('>H', b[i+2*j:i+2*j+2])[0]][1]) for j in range(ni)]; i += 2 * ni
    descs = []
    for _ in range(2):  # fields, methods
        c = struct.unpack('>H', b[i:i+2])[0]; i += 2
        for _ in range(c):
            _, nm, de, ac = struct.unpack('>HHHH', b[i:i+8]); i += 8; descs.append(u(de))
            for _ in range(ac):
                ln = struct.unpack('>I', b[i+2:i+6])[0]; i += 6 + ln
    refs = set(); mrefs = set(); strs = set()
    def addname(s):
        s = s.lstrip('[')
        if s.startswith('L') and s.endswith(';'): s = s[1:-1]
        elif len(s) == 1: return
        refs.add(s)
    for e in cp:
        if e is None: continue
        if e[0] == 7: addname(u(e[1]))
        elif e[0] == 12: descs.append(u(e[2]))
        elif e[0] == 16: descs.append(u(e[1]))
        elif e[0] == 8: strs.add(u(e[1]))
        elif e[0] in (10, 11):
            c = u(cp[e[1]][1]); nt = cp[e[2]]; mrefs.add((c, u(nt[1])))
    for d in descs:
        for m in re.finditer(r'L([^;<]+);', d): refs.add(m.group(1))
    return u(cp[this][1]), (u(cp[sup][1]) if sup else None), ifs, refs, mrefs, strs

universe = {}   # internal name -> (origin, bytes-reader)
services = collections.defaultdict(set)   # service -> providers (from META-INF/services)
def add_dir(d, origin):
    for dp, dn, fn in os.walk(d):
        dn.sort()
        for f in sorted(fn):
            p = os.path.join(dp, f); rel = os.path.relpath(p, d)
            if f.endswith('.class'):
                universe.setdefault(rel[:-6].replace(os.sep, '/'), (origin, lambda p=p: open(p, 'rb').read()))
            elif rel.startswith('META-INF/services/'):
                for l in open(p, encoding='utf-8', errors='replace'):
                    l = l.split('#')[0].strip()
                    if l: services[rel[len('META-INF/services/'):]].add(l.replace('.', '/'))
for m in MODULES:
    add_dir(os.path.join(W, 'classes', m), m)
    add_dir(os.path.join(W, 'resources', m), m)
add_dir(os.path.join(W, 'classes', 'g4'), 'g4')
for j in JARS:
    o = 'jar:' + os.path.basename(j)
    z = zipfile.ZipFile(j)
    for n in sorted(z.namelist()):
        if n.endswith('.class') and not n.startswith('META-INF/versions/') and n != 'module-info.class':
            universe.setdefault(n[:-6], (o, lambda z=z, n=n: z.read(n)))
        elif n.startswith('META-INF/services/') and not n.endswith('/'):
            for l in z.read(n).decode('utf-8', 'replace').splitlines():
                l = l.split('#')[0].strip()
                if l: services[n[len('META-INF/services/'):]].add(l.replace('.', '/'))

# the JDK's packages by module (jdk26u's sources)
jdkpkg = {}
for mod in sorted(os.listdir(JDKSRC)):
    for os_ in ('share', 'unix', 'linux'):
        base = os.path.join(JDKSRC, mod, os_, 'classes')
        if not os.path.isdir(base): continue
        for dp, dn, fn in os.walk(base):
            if any(f.endswith('.java') for f in fn):
                jdkpkg.setdefault(os.path.relpath(dp, base), mod)
def jdk_module(c):
    return jdkpkg.get(c.rsplit('/', 1)[0]) if '/' in c else None

parsed = {}
def info(c):
    if c not in parsed:
        o = universe.get(c)
        parsed[c] = parse(o[1]()) if o else None
    return parsed[c]

# ------------------------------------------------------------------ the runs' facts
def read_meta(p):
    t = open(p).read()
    def vec(k):
        m = re.search(r':%s \[(.*?)\]\n' % k, t, re.S)
        return re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1)) if m else []
    found = re.findall(r'^  \["([^"]+)" "([^"]*)" "([^"]*)"\]$', t, re.M)
    loaded = re.findall(r'^  "([^"]+)"$', t[t.index(':extension-points-loaded'):], re.M)
    return {'modules': vec('modules'), 'enabled': vec('analyzers-enabled'), 'disabled': vec('analyzers-disabled'),
            'tasks': vec('tasks-run'), 'found': found, 'loaded': loaded,
            'not-of-interest': re.findall(r'"([^"]+)"', re.search(r':extension-points-not-of-interest \[(.*?)\]', t).group(1))}
R1 = os.path.join(W, 'analyze', 'run1')
elfs = sorted(f[:-len('.meta.edn')] for f in os.listdir(os.path.join(R1, 'out')) if f.endswith('.meta.edn'))
metas = {n: read_meta(os.path.join(R1, 'out', n + '.meta.edn')) for n in elfs}
m0 = metas[elfs[0]]
eps = sorted(set().union(*[set(m['loaded']) for m in metas.values()]))
found = sorted(set().union(*[set(m['found']) for m in metas.values()]))
found_by_suffix = collections.Counter(s for _, s, _ in found)
found_by_module = collections.Counter(mo for _, _, mo in found)
nonint = sorted(set().union(*[set(m['not-of-interest']) for m in metas.values()]))

# ------------------------------------------------------------------ the type closure
roots = ['G4Headless', 'G4Export'] + [e.replace('.', '/') for e in eps]
seen = set(); order = []; jdk_refs = collections.Counter(); jdk_classes = set(); missing = collections.defaultdict(set)
work = list(roots); svc_used = set()
while work:
    c = work.pop()
    if c in seen: continue
    seen.add(c)
    i = info(c)
    if i is None:
        if c in universe: continue
        jm = jdk_module(c)
        if jm: jdk_classes.add(c)
        continue
    order.append(c)
    this, sup, ifs, refs, mrefs, strs = i
    for r in refs | ({sup} if sup else set()) | set(ifs):
        if r in seen: continue
        if r in universe: work.append(r)
        elif jdk_module(r): jdk_classes.add(r)
        else: missing[r].add(c)
    for (cls, nm) in mrefs:
        if cls == 'java/util/ServiceLoader' and nm in ('load', 'loadInstalled'): svc_used.add(c)
# ServiceLoader's reflective roots: providers of the services whose interface the closure names
svc_roots = {}
for s, provs in sorted(services.items()):
    if s.replace('.', '/') in seen or jdk_module(s.replace('.', '/')):
        for p in sorted(provs):
            if p in universe and p not in seen: svc_roots.setdefault(s, set()).add(p)
extra = [p for ps in svc_roots.values() for p in ps]
work = list(extra)
while work:
    c = work.pop()
    if c in seen: continue
    seen.add(c)
    i = info(c)
    if i is None:
        if jdk_module(c): jdk_classes.add(c)
        continue
    order.append(c)
    this, sup, ifs, refs, mrefs, strs = i
    for r in refs | ({sup} if sup else set()) | set(ifs):
        if r in seen: continue
        if r in universe: work.append(r)
        elif jdk_module(r): jdk_classes.add(r)
        else: missing[r].add(c)
closure = [c for c in order]
# the discovery closure: every potential extension point ClassSearcher found in the program, beyond the ones the runs loaded
def grow(start, seen0):
    s = set(seen0); w = list(start); n = 0
    while w:
        c = w.pop()
        if c in s: continue
        s.add(c)
        i = info(c)
        if i is None: continue
        n += 1
        this, sup, ifs, refs, mrefs, strs = i
        for r in refs | ({sup} if sup else set()) | set(ifs):
            if r not in s and r in universe: w.append(r)
    return n
disc_extra = grow([x.replace('.', '/') for x, _, _ in found if x not in nonint], seen)
by_origin = collections.Counter(universe[c][0] for c in closure)
uni_origin = collections.Counter(o for o, _ in universe.values())
jdk_by_mod = collections.Counter(jdk_module(c) for c in jdk_classes)

# ------------------------------------------------------------------ run-time sites in the closure
SITES = {
    'class-forname': [('java/lang/Class', 'forName')],
    'reflective-new': [('java/lang/Class', 'newInstance'), ('java/lang/reflect/Constructor', 'newInstance'), ('java/lang/Class', 'getConstructor'), ('java/lang/Class', 'getDeclaredConstructor'), ('java/lang/Class', 'getDeclaredConstructors'), ('java/lang/Class', 'getConstructors')],
    'reflective-member': [('java/lang/Class', 'getMethod'), ('java/lang/Class', 'getDeclaredMethod'), ('java/lang/Class', 'getMethods'), ('java/lang/Class', 'getDeclaredMethods'), ('java/lang/Class', 'getField'), ('java/lang/Class', 'getDeclaredField'), ('java/lang/Class', 'getDeclaredFields'), ('java/lang/reflect/Method', 'invoke'), ('java/lang/reflect/Field', 'get'), ('java/lang/reflect/Field', 'set'), ('java/lang/reflect/AccessibleObject', 'setAccessible'), ('java/lang/reflect/Field', 'setAccessible'), ('java/lang/reflect/Method', 'setAccessible')],
    'service-loader': [('java/util/ServiceLoader', 'load'), ('java/util/ServiceLoader', 'loadInstalled')],
    'class-resource': [('java/lang/Class', 'getResource'), ('java/lang/Class', 'getResourceAsStream'), ('java/lang/ClassLoader', 'getResource'), ('java/lang/ClassLoader', 'getResources'), ('java/lang/ClassLoader', 'getResourceAsStream'), ('java/lang/ClassLoader', 'getSystemResource'), ('java/lang/ClassLoader', 'getSystemResources'), ('java/lang/ClassLoader', 'getSystemResourceAsStream')],
    'class-define': [('java/lang/ClassLoader', 'defineClass'), ('java/lang/invoke/MethodHandles$Lookup', 'defineClass'), ('java/lang/invoke/MethodHandles$Lookup', 'defineHiddenClass'), ('java/net/URLClassLoader', '<init>')],
    'proxy': [('java/lang/reflect/Proxy', 'newProxyInstance')],
    'thread': [('java/lang/Thread', 'start'), ('java/util/concurrent/Executors', 'newFixedThreadPool'), ('java/util/concurrent/Executors', 'newCachedThreadPool'), ('java/util/concurrent/Executors', 'newSingleThreadExecutor'), ('java/util/concurrent/Executors', 'newScheduledThreadPool'), ('java/util/concurrent/ThreadPoolExecutor', '<init>'), ('java/util/concurrent/CompletableFuture', 'supplyAsync'), ('java/util/concurrent/CompletableFuture', 'runAsync'), ('java/util/Timer', '<init>')],
    'process': [('java/lang/ProcessBuilder', 'start'), ('java/lang/Runtime', 'exec')],
    'javax-tools': [('javax/tools/ToolProvider', 'getSystemJavaCompiler')],
    'swing-awt': [('javax/swing/SwingUtilities', 'invokeLater'), ('javax/swing/SwingUtilities', 'invokeAndWait'), ('java/awt/EventQueue', 'invokeLater'), ('java/awt/EventQueue', 'invokeAndWait'), ('java/awt/EventQueue', 'isDispatchThread'), ('javax/swing/SwingUtilities', 'isEventDispatchThread')],
    'serialization': [('java/io/ObjectInputStream', 'readObject'), ('java/io/ObjectOutputStream', 'writeObject')],
}
site_classes = {k: [] for k in SITES}
def is_ghidra(c): return not universe[c][0].startswith('jar:')
for c in closure:
    i = info(c)
    for k, ms in SITES.items():
        if any(m in i[4] for m in ms): site_classes[k].append(c)

# ------------------------------------------------------------------ the classes initialized (bin/ref-g4 init's class+init logs)
inited = None
if os.path.isdir(os.path.join(W, 'init', 'initlog')):
    inited = set()
    for n in elfs:
        p = os.path.join(W, 'init', 'initlog', n + '.initlog')
        if not os.path.exists(p): continue
        for l in open(p, encoding='utf-8', errors='replace'):
            mm = re.search(r"Initializing '([^']+)'", l)
            if mm: inited.add(re.sub(r'([/+])0x[0-9a-f]+', r'\g<1>0x*', mm.group(1).replace('/', '.')))
# ------------------------------------------------------------------ the runtime closure (class-load logs)
loaded = {}; per_elf = {}
for n in elfs:
    p = os.path.join(R1, 'classlog', n + '.classlog'); cnt = 0
    for l in open(p, encoding='utf-8', errors='replace'):
        mm = re.search(r'\[class,load\s*\] (\S+) source: (.*)$', l)
        if not mm: continue
        cnt += 1
        c, s = mm.group(1), mm.group(2).strip()
        if s.startswith('jrt:/'): o = 'jrt:' + s[5:].split('/')[0]
        elif s.startswith('shared objects file'): o = 'cds'
        elif s.startswith('file:'):
            pth = s[5:]
            if pth.endswith('.jar'): o = 'jar:' + os.path.basename(pth)
            else:
                mm2 = re.search(r'/Ghidra/[^/]+/([^/]+)/bin/main/?$', pth)
                o = mm2.group(1) if mm2 else ('g4' if pth.rstrip('/').endswith('classes/g4') else 'dir:' + pth)
        else: o = 'generated'
        c = re.sub(r'([/+])0x[0-9a-f]+', r'\g<1>0x*', c)
        loaded.setdefault(c, o)
    per_elf[n] = cnt
rt_by_origin = collections.Counter(loaded.values())
rt_prog = {c for c, o in loaded.items() if not o.startswith('jrt:') and o not in ('generated', 'cds')}
rt_not_in_type = sorted(c for c in rt_prog if c.replace('.', '/') not in seen)
svc_loaded = {s: sorted(p.replace('/', '.') for p in ps if p.replace('/', '.') in loaded) for s, ps in services.items()}
svc_loaded = {s: v for s, v in svc_loaded.items() if v}

# ------------------------------------------------------------------ the layout and the files a run read
trace = os.path.join(W, 'trace', 'files.txt')
traced = [l.rstrip('\n') for l in open(trace)] if os.path.exists(trace) else []
def rel_tree(p):
    return p[len(TREE) + 1:] if p.startswith(TREE + '/') else None
tree_read = sorted({r for r in (rel_tree(p) for p in traced) if r and '/bin/main/' not in r})
tree_read_kinds = collections.Counter()
for r in tree_read:
    b = r.split('/')[-1]
    if os.path.isdir(os.path.join(TREE, r)): k = 'directory'
    elif r.endswith('/Module.manifest'): k = 'Module.manifest'
    elif '.' in b: k = b.rsplit('.', 1)[-1]
    else: k = 'no extension'
    tree_read_kinds[k] += 1
tree_read = [r for r in tree_read if not os.path.isdir(os.path.join(TREE, r))]

# the projects the launcher's runs left (run1), structure only
proj = collections.Counter()
for n in elfs:
    d = os.path.join(R1, n, 'project')
    for dp, dn, fn in os.walk(d):
        for f in fn:
            proj[re.sub(r'[0-9a-f]{8,}', 'H', os.path.relpath(os.path.join(dp, f), d).replace(n, 'NAME'))] += 1
threads = collections.Counter()
for n in elfs:
    for l in open(os.path.join(R1, 'out', n + '.threads.txt')):
        threads[re.sub(r'\d+', 'N', l.strip())] += 1

# analyzers of the modules G4 leaves out (static: classes named *Analyzer under their src/main/java)
SRC = args['ghidra']
left = {}
for area in ('Features', 'Processors'):
    for m in sorted(os.listdir(os.path.join(SRC, 'Ghidra', area))):
        if m in MODULES: continue
        d = os.path.join(SRC, 'Ghidra', area, m, 'src/main/java')
        if not os.path.isdir(d): continue
        for dp, dn, fn in os.walk(d):
            for f in sorted(fn):
                if f.endswith('Analyzer.java'):
                    t = open(os.path.join(dp, f), encoding='utf-8', errors='replace').read()
                    if re.search(r'^public\s+(final\s+)?class\s+\w+\s+extends\s+\w*Analyzer', t, re.M):
                        left.setdefault(area + '/' + m, []).append(f[:-5])

# ------------------------------------------------------------------ write
def cnt(c): return '{' + ' '.join('%s %d' % (q(k), v) for k, v in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))) + '}'
def vec(xs, ind='   '):
    return '[' + ('\n' + ind).join(q(x) for x in xs) + ']'
with open(OUT, 'w') as o:
    o.write(';; G4\'s census (plan/G4.md §1): analyzeHeadless\'s program for one ELF import, auto-analysis and an export, made by\n')
    o.write(';; bin/census-g4 from bin/ref-g4\'s work (class files, the private tree, the runs\' logs; nothing compiled or run here).\n')
    o.write(';; Class names are internal (a/b/C). See bin/census-g4.py\'s header for what each part means.\n')
    o.write('{:milestone "G4"\n')
    o.write(' :program {:modules [%s]\n' % ' '.join(q(AREA[m] + '/' + m) for m in MODULES))
    o.write('           :launcher "G4Headless" :export "G4Export" :jars %d\n' % len(JARS))
    o.write('           :classes-by-origin %s\n' % cnt(uni_origin))
    o.write('           :classes %d}\n' % len(universe))
    o.write(' :layout {:application-root "Ghidra (application.properties: application.name, .version 12.2, .release.name DEV, .layout.version 3)"\n')
    o.write('          :mode "development (SystemUtilities: Utility\'s classes from a file: URL), Eclipse layout MODULE/bin/main"\n')
    o.write('          :modules-found [%s]\n' % ' '.join(q(m) for m in m0['modules']))
    o.write('          :library-dependencies "build/libraryDependencies.txt beside the root (GhidraLauncher\'s dev mode only; the launcher\'s class path is given)"\n')
    o.write('          :user-dirs "user.home/.ghidra/.ghidra_12.2_DEV (settings, osgi for scripts), java.io.tmpdir/ghidra_HOME (temp, cache)"\n')
    o.write('          :tree-files-read %d\n          :tree-files-read-by-kind %s\n' % (len(tree_read), cnt(tree_read_kinds)))
    o.write('          :tree-files-read-list\n          %s}\n' % vec(tree_read, '           '))
    o.write(' :analyzers {:enabled %d :disabled %d :tasks-run %d\n' % (len(m0['enabled']), len(m0['disabled']), len(m0['tasks'])))
    o.write('             :same-on-every-elf %s\n' % str(all(m['enabled'] == m0['enabled'] for m in metas.values())).lower())
    o.write('             :enabled-list %s\n' % vec(m0['enabled'], '              '))
    o.write('             :disabled-list %s\n' % vec(m0['disabled'], '              '))
    for n in elfs:
        o.write('             :tasks-run-%s %s\n' % (n, vec(metas[n]['tasks'], '              ')))
    o.write('             :left-out-modules {%s}}\n' % '\n                                '.join('%s [%s]' % (q(k), ' '.join(q(x) for x in v)) for k, v in sorted(left.items())))
    o.write(' :type-closure {:roots-named 2 :extension-point-roots %d :service-provider-roots %d\n' % (len(eps), len(extra)))
    o.write('                :classes %d :by-origin %s\n' % (len(closure), cnt(by_origin)))
    o.write('                :discovery-closure-adds %d\n' % disc_extra)
    o.write('                :jdk-classes-named %d :jdk-by-module %s\n' % (len(jdk_classes), cnt(jdk_by_mod)))
    o.write('                :unresolved %d\n                :unresolved-list {%s}}\n' % (len(missing), '\n                                  '.join('%s [%s]' % (q(k), ' '.join(q(x) for x in sorted(v)[:3])) for k, v in sorted(missing.items()))))
    o.write(' :runtime-closure {:classes %d :by-origin %s\n' % (len(loaded), cnt(rt_by_origin)))
    o.write('                   :per-elf {%s}\n' % ' '.join('%s %d' % (q(n), per_elf[n]) for n in elfs))
    o.write('                   :program-classes-loaded %d :loaded-outside-type-closure %d\n' % (len(rt_prog), len(rt_not_in_type)))
    o.write('                   :loaded-outside-type-closure-by-origin %s\n' % cnt(collections.Counter(loaded[c] for c in rt_not_in_type)))
    o.write('                   :loaded-outside-type-closure-list %s\n' % vec(rt_not_in_type, '                    '))
    for jm in ('java.desktop', 'java.xml', 'java.management', 'java.rmi', 'java.compiler', 'java.naming', 'java.sql', 'java.logging', 'java.prefs', 'java.scripting', 'jdk.charsets', 'jdk.xml.dom', 'java.net.http'):
        cs = sorted(c for c, o_ in loaded.items() if o_ == 'jrt:' + jm)
        if cs and jm == 'java.desktop':
            o.write('                   :jdk-%s-loaded %s\n' % (jm, vec(cs, '                    ')))
        elif cs:
            pk = collections.Counter(c.rsplit('.', 1)[0] for c in cs)
            o.write('                   :jdk-%s-loaded-by-package %s\n' % (jm, cnt(pk)))
    if inited is not None:
        io = collections.Counter(loaded.get(c, 'unknown') for c in inited)
        o.write('                   :initialized %d :initialized-by-origin %s\n' % (len(inited), cnt(io)))
        o.write('                   :jdk-java.desktop-initialized %s\n' % vec(sorted(c for c in inited if loaded.get(c) == 'jrt:java.desktop'), '                    '))
        o.write('                   :jdk-java.desktop-loaded-not-initialized %d\n' % sum(1 for c, o_ in loaded.items() if o_ == 'jrt:java.desktop' and c not in inited))
    o.write('                   }\n')
    o.write(' :runtime {:extension-points-found %d :extension-points-not-of-interest %d :extension-points-loaded %d\n' % (len(found), len(nonint), len(eps)))
    o.write('           :found-by-suffix %s\n           :found-by-module %s\n' % (cnt(found_by_suffix), cnt(found_by_module)))
    o.write('           :extension-points-loaded-list %s\n' % vec(eps, '            '))
    o.write('           :service-loader {:services-listed %d :providers-loaded %s}\n' % (len(services), '{' + '\n                                                           '.join('%s [%s]' % (q(s), ' '.join(q(p) for p in ps)) for s, ps in sorted(svc_loaded.items())) + '}'))
    o.write('           :sites-in-type-closure {%s}\n' % '\n                                   '.join('%s {:ghidra %d :jars %d}' % (q(k), sum(1 for c in v if is_ghidra(c)), sum(1 for c in v if not is_ghidra(c))) for k, v in site_classes.items()))
    for k in ('service-loader', 'class-define', 'process', 'javax-tools', 'proxy', 'class-forname', 'reflective-new'):
        o.write('           :ghidra-sites-%s %s\n' % (k, vec(sorted(c for c in site_classes[k] if is_ghidra(c)), '            ')))
    o.write('           :osgi-classes-loaded-by-launcher %s\n' % vec(sorted(c for c in loaded if c.startswith('org.apache.felix') or c.startswith('org.osgi')), '            '))
    o.write('           :threads-seen-at-export %s\n' % cnt(threads))
    o.write('           :project-files %s}}\n' % cnt(proj))
print('census-g4: %d classes in the program, %d in the type closure (+%d by discovery), %d loaded at run time; %d extension points loaded of %d found; %d analyzers enabled' % (
    len(universe), len(closure), disc_extra, len(loaded), len(eps), len(found), len(m0['enabled'])))
