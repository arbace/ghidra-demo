#!/usr/bin/env python3
# bin/preflight-g4.py: G4's preflight census (plan/G4-preflight.md): which classes the JDK's release-mode runs load
# (bin/ref-g4 releaselog's class logs, all six ELFs) a built program lacks, read from that build's j2g report.edn, with the
# roots the build's --roots-by rules would add simulated over the release jars' class files (A28's ExtensionPoint rule
# over the tree's ExtensionPoint.manifest files, Arbace's 73499fc3e; the :names-in rule over the tree's *.serial.filter
# files, Arbace's f914ecaf4), so that a report made before those rules predicts the next build. Nothing is built or run.
#
#   python3 -I bin/preflight-g4.py report=REPORT.edn classlogs=DIR release=TREE g4classes=DIR ghidra=SRC manifest=JRT.edn
#           out=OUT.edn [world=FORMS-LIST] [initlogs=DIR] [tsv=OUT.tsv] [reflective=, nonew=, named=, supers= TSV] [simulate=1]
#
# REPORT the build's j2g report.edn; DIR the class logs (NAME.classlog, -Xlog:class+load); TREE the release tree whose
# Ghidra/*/*/lib/*.jar the runs loaded; g4classes the demo's class directory; SRC the pinned Ghidra source tree (the rules'
# data files); JRT Arbace's go/arbace/jrt/manifest.edn (jrt's hand-written classes); FORMS-LIST the java-project's forms.all
# files (the world's own and :jdk-extra top-level classes); initlogs bin/ref-g4 init's -Xlog:class+init logs.
#
# The simulation, as j2g's prune does it (arbace/j2g/prune.ae, meta.ae rule-roots), at class-file level: a rule's classes
# that the report pruned become roots, and from their nests every pruned nest their class files name (CONSTANT_Class,
# every descriptor or signature in a Utf8, the qualified tokens of the string constants) is kept too, transitively.
# Class files are a close approximation of the Java forms' names: they lack the inlined constants' classes and add
# nothing the forms lack, so the simulated keep is a slight under-approximation of j2g's.
import sys, os, re, zipfile, struct, collections

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
import edn

args = dict(a.split('=', 1) for a in sys.argv[1:])
REPORT, LOGS, REL, G4C, SRC, JRT, OUT = (args[k] for k in ('report', 'classlogs', 'release', 'g4classes', 'ghidra', 'manifest', 'out'))
SIMULATE = args.get('simulate', '1') == '1'

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'
def top(n): return n.split('$', 1)[0]

# ------------------------------------------------------------------ the JDK's runs
loads = {}   # internal name -> [first time, first elf, index in that run, source, set of elfs]
hidden = re.compile(r'(\$\$Lambda|/0x|\$Proxy\d|^jdk/proxy\d|\$\$InjectedInvoker|LambdaForm\$|\$\$StringConcat)')
for f in sorted(os.listdir(LOGS)):
    if not f.endswith('.classlog'): continue
    elf = f[:-len('.classlog')]
    for k, line in enumerate(open(os.path.join(LOGS, f), encoding='utf-8', errors='replace')):
        m = re.match(r'\[([\d.]+)s\]\[class,load\] (\S+) source: (.*)$', line.rstrip('\n'))
        if not m: continue
        t, name, src = float(m.group(1)), m.group(2).replace('.', '/'), m.group(3)
        if hidden.search(name) or src.startswith('__'): continue
        e = loads.get(name)
        if e is None: loads[name] = [t, elf, k, src, {elf}]
        else:
            e[4].add(elf)
            if t < e[0]: e[0], e[1], e[2] = t, elf, k
def origin(src):
    if src.startswith('jrt:/'): return src[5:]
    if src.startswith('file:'):
        b = src.rstrip('/').rsplit('/', 1)[-1]
        return 'g4demo' if b == 'g4' else b
    return src

# the classes initialized (bin/ref-g4 init's -Xlog:class+init logs, the launcher's development mode): a class loaded but
# never initialized ran no code of its own (a type check, a class literal, the verifier's loads)
inited = None
if 'initlogs' in args:
    inited = set()
    for f in sorted(os.listdir(args['initlogs'])):
        if f.endswith('.initlog'):
            for l in open(os.path.join(args['initlogs'], f), encoding='utf-8', errors='replace'):
                m = re.search(r"Initializing '([^']+)'", l)
                if m: inited.add(m.group(1))

# ------------------------------------------------------------------ the build's report
r = edn.load(REPORT)
translated = set(r[':translated'])
pruned_tops = set(r[':prune'][':pruned'])
stubbed = {x[0]: x[1] for x in r[':refused'][':stubbed']}
dropped = {x[0]: x[1] for x in r[':refused'][':dropped']}
missing = dict(r[':missing'])
outside = set(r[':outside'][':classes'])
failures = {x[0]: x[1] for x in r[':analysis-failures']}
jrt = set(str(k).replace('.', '/') for k in edn.load(JRT).keys())

# ------------------------------------------------------------------ class files (the release jars and the demo's)
def parse(b):
    """(this, super, interfaces, access, names) of one class file: names every class it may name"""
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
    ifs = [u(cp[struct.unpack('>H', b[i+2*j:i+2*j+2])[0]][1]) for j in range(ni)]
    names = set(); strs = []; code_names = None; inits = set()
    for e in cp:
        if e is None: continue
        if e[0] == 7:
            s = u(e[1]).lstrip('[')
            if s.startswith('L') and s.endswith(';'): s = s[1:-1]
            if len(s) > 1: names.add(s)
        elif e[0] == 1:
            for m in re.finditer(r'L([A-Za-z_$][\w$/]*)[;<]', e[1]): names.add(m.group(1))
        elif e[0] == 8: strs.append(u(e[1]))
        elif e[0] in (9, 10, 11):
            nt = cp[e[2]]
            inits.add((u(cp[e[1]][1]), u(nt[1])))
    code_names = set(names)
    for s in strs:   # meta/text-names: qualified tokens, dots as slashes, also without a leading L
        for t in re.findall(r'[A-Za-z_$][\w$]*(?:[./][A-Za-z_$][\w$]*)+', s):
            t = t.replace('.', '/'); names.add(t)
            if t.startswith('L') and len(t) > 1: names.add(t[1:])
    exact = set(x.replace('.', '/') for x in strs if re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+', x))
    return u(cp[this][1]), (u(cp[sup][1]) if sup else None), ifs, acc, names, code_names, exact, inits

info = {}   # internal name -> parse
jar_of = {}
def add(name, b, o):
    if name in info: return
    p = parse(b)
    if p: info[name] = p; jar_of[name] = o
for dp, dn, fn in os.walk(G4C):
    for f in fn:
        if f.endswith('.class'):
            p = os.path.join(dp, f)
            add(os.path.relpath(p, G4C)[:-6], open(p, 'rb').read(), 'g4demo')
jars = sorted(os.path.join(dp, f) for dp, dn, fn in os.walk(os.path.join(REL, 'Ghidra')) for f in fn
              if f.endswith('.jar') and os.sep + 'lib' + os.sep in os.path.join(dp, f))
for j in jars:
    z = zipfile.ZipFile(j)
    for n in z.namelist():
        if n.endswith('.class') and not n.startswith('META-INF/') and n != 'module-info.class':
            add(n[:-6], z.read(n), os.path.basename(j))

def supers(n, seen=None):
    seen = set() if seen is None else seen
    if n in seen: return seen
    seen.add(n)
    p = info.get(n)
    if p:
        if p[1]: supers(p[1], seen)
        for i in p[2]: supers(i, seen)
    return seen

# ------------------------------------------------------------------ the rules, simulated
def glob_files(g):
    rx = re.compile(''.join('.*' if t == '**' else '[^/]*' if t == '*' else '[^/]' if t == '?' else re.escape(t)
                            for t in re.findall(r'\*\*|\*|\?|[^*?]', g)) + '$')
    segs = g.split('/'); fixed = []
    for s in segs[:-1]:
        if re.search(r'[*?]', s): break
        fixed.append(s)
    base = '/'.join(fixed) or '/'
    return sorted(os.path.join(dp, f) for dp, dn, fn in os.walk(base) for f in fn if rx.match(os.path.join(dp, f)))

own_tops = set(top(n) for n in translated) | pruned_tops
rules = []
newly = {}   # pruned top -> why
if SIMULATE:
    mf = glob_files(SRC + '/Ghidra/*/*/data/ExtensionPoint.manifest')
    sfx = []
    for p in mf:
        for l in open(p, encoding='latin-1').read().splitlines():
            l = l.strip()
            if l and not l.startswith('#') and l not in sfx: sfx.append(l)
    ep = 'ghidra/util/classfinder/ExtensionPoint'
    ep_classes = sorted(n for n, p in info.items()
                        if any(n.rsplit('/', 1)[-1].endswith(s) for s in sfx) and not (p[3] & 0x0600) and ep in supers(n))
    rules.append({'rule': 'ExtensionPoint', 'files': len(mf), 'suffixes': len(sfx), 'classes': len(ep_classes),
                  'pruned': sorted(set(c for c in ep_classes if top(c) in pruned_tops))})
    sf = glob_files(SRC + '/Ghidra/*/*/data/*.serial.filter')
    toks = set()
    for p in sf:
        for t in re.findall(r'[A-Za-z_$][\w$]*(?:[./][A-Za-z_$][\w$]*)+', open(p, encoding='latin-1').read()):
            t = t.replace('.', '/'); toks.add(t)
            if t.startswith('L') and len(t) > 1: toks.add(t[1:])
    ni_classes = sorted(n for n in info if n in toks)
    rules.append({'rule': 'names-in serial.filter', 'files': len(sf), 'classes': len(ni_classes),
                  'pruned': sorted(set(c for c in ni_classes if top(c) in pruned_tops))})
    nests = collections.defaultdict(set)
    for n in info: nests[top(n)].add(n)
    work = []
    for row in rules:
        for c in row['pruned']:
            t = top(c)
            if t not in newly: newly[t] = row['rule'] + ' root ' + c; work.append(t)
    while work:
        t = work.pop()
        for c in nests.get(t, ()):
            for n in info[c][4]:
                tn = top(n)
                if tn in pruned_tops and tn not in newly:
                    newly[tn] = 'reached from ' + t; work.append(tn)


# ------------------------------------------------------------------ the reach (j2g's RTA roots, at class level)
# What j2g translates is what its reachability reaches (report :translated), from the entry, the rules' specs, the
# metadata's roots, the constant reflective sites and the services' providers once their service is reached; a class only
# kept by the prune (named by a resource or a string) is analyzed but not translated. Here the same roots over the class
# files, every class a reached class names in its code (CONSTANT_Class and descriptors; a string only when it is a whole
# binary name, a constant Class.forName's argument): an over-approximation of the reachability. A class the JDK's runs
# load outside this reach is loaded by something j2g does not model (a name built at run time, a data file).
WORLD = args.get('world')   # the java-project's forms.all list: the world's own top-level classes (one .ae a top)
world_tops = None
if WORLD:
    world_tops = set(l.strip()[:-3] for l in open(WORLD) if l.strip().endswith('.ae'))
rmeta = r[':metadata']
reach_roots = {'G4Headless': 'entry'}
for row in rules:
    for c in (ep_classes if row['rule'] == 'ExtensionPoint' else ni_classes) if SIMULATE else []:
        reach_roots.setdefault(c, row['rule'])
for x in rmeta[':roots-by']:
    for c in x.get(':classes', []): reach_roots.setdefault(c, 'roots-by')
cond_roots = collections.defaultdict(list)
for cnd, specs in rmeta[':metadata-roots']:
    for sp in specs:
        c = sp.split('#', 1)[0].replace('.', '/')
        if cnd: cond_roots[cnd.replace('.', '/')].append((c, 'metadata'))
        else: reach_roots.setdefault(c, 'metadata')
for c, sp in rmeta[':reflective-sites'][':rooted']:
    reach_roots.setdefault(sp.split('#', 1)[0].replace('.', '/'), 'constant site in ' + c)
for svc, provs in rmeta[':services'].items():
    for pv in provs:
        kind, c = pv.split(' ', 1)
        if kind == 'classpath':
            sv = svc.replace('.', '/')
            if sv in info: cond_roots[sv].append((c.replace('.', '/'), 'service ' + svc))
            else: reach_roots.setdefault(c.replace('.', '/'), 'service ' + svc)
reached = {}
work = []
for c, why in reach_roots.items():
    if c not in reached: reached[c] = why; work.append(c)
while work:
    c = work.pop()
    p = info.get(c)
    for n, why in cond_roots.get(c, ()):
        if n not in reached: reached[n] = why; work.append(n)
    if not p: continue
    for n in p[5] | p[6]:
        if n not in reached and n in info:
            reached[n] = 'from ' + c; work.append(n)


# ------------------------------------------------------------------ the reflective constructions
# A concrete own class the JDK's runs load that no other class constructs, calls or reads a member of (no Methodref,
# Fieldref or InterfaceMethodref to it from a class that is not it or its direct subclass) is loaded by its name or Class
# object alone: a reflective construction (Class.forName(...).newInstance(), getConstructor(...).newInstance(...)), or a
# type check. j2g translates it only when a root reaches it (the rules, the services, the metadata, a constant site).
members_from_others = collections.defaultdict(set)
for x, p in info.items():
    for c, m in p[7]:
        if c == x: continue
        pc = info.get(x)
        if pc and pc[1] == c and m == '<init>': continue   # a subclass's super(...)
        members_from_others[c].add(m)
subclassed = set(p[1] for p in info.values() if p[1])
loaded_names = set(loads)
no_new = []   # concrete, initialized, never constructed by name (no other class's Methodref to its <init>), no root
for n in loads:
    p = info.get(n)
    if not p or (p[3] & 0x0600) or n in reach_roots: continue
    if any(m == '<init>' for m in members_from_others.get(n, ())): continue
    if inited is not None and n not in inited: continue
    no_new.append(n)
# the JDK classes the code the runs ran names (an own class the runs initialized; its code's class names) that the world
# lacks: neither translated, jrt's, nor in the world's forms (a :jdk-extra cut); the code's uses of them are stubs (outside
# the world, A8b) or J2g_Missing, which throw when reached
def jdk_name(c): return c.split('/')[0] in ('java', 'javax', 'sun', 'jdk', 'com', 'org') and c not in info
named_lacking = collections.defaultdict(list)   # jdk class -> [(time, own class)]
for n in loads:
    p = info.get(n)
    if not p or (inited is not None and n not in inited): continue
    for c in p[5]:
        if not jdk_name(c): continue
        t_ = top(c)
        if c in translated or c in jrt or (world_tops is not None and t_ in world_tops): continue
        if c.startswith('java/lang/invoke/') or c.startswith('jdk/internal/'): pass
        named_lacking[c].append((loads[n][0], n))
# the own classes the runs load whose supertypes (through own classes) include a JDK class the world lacks: j2g refuses
# them (report :refused, "superclass ... unavailable"), and their uses are stubs that throw
def lacking_jdk(c):
    return c != 'java/lang/Object' and jdk_name(c) and not (c in translated or c in jrt or (world_tops is not None and top(c) in world_tops))
bad_super = {}
for n in loads:
    if n not in info: continue
    for sp in supers(n):
        if sp != n and lacking_jdk(sp):
            bad_super[n] = sp; break
reflective = []
for n in loads:
    p = info.get(n)
    if not p or (p[3] & 0x0600) or n in members_from_others or n in subclassed: continue
    reflective.append(n)

# ------------------------------------------------------------------ the classification
MODULE_JARS = {'g4demo'} | set(m + '.jar' for m in ('Utility', 'Generic', 'DB', 'Gui', 'Help', 'Docking', 'FileSystem', 'Project',
                                                      'Graph', 'SoftwareModeling', 'Emulation', 'Base', 'x86'))
def classify(n):
    t = top(n)
    if n in info and n not in reached:
        if t in pruned_tops and t not in newly: return 'unreached-pruned', None
        return 'unreached', ('pruned in the report, kept by the rules' if t in newly else None)
    if n in failures or t in failures: return 'analysis-failure', failures.get(n) or failures.get(t)
    if n in translated: return 'ok', None
    if n in jrt: return 'ok-jrt', None
    if n in stubbed: return 'refused-stubbed', stubbed[n]
    if n in dropped: return 'refused-dropped', dropped[n]
    if t in pruned_tops:
        return ('pruned-rooted-now', newly[t]) if t in newly else ('pruned', None)
    # in the world: its top's forms, or a Ghidra module's class (whole modules: a second top-level class of a file has no
    # forms file of its own)
    if n in info and ((world_tops is not None and t in world_tops) or jar_of.get(n) in MODULE_JARS): return 'reached-kept', None
    if n in outside: return 'outside', None
    if n in missing: return 'missing', 'named %d times' % missing[n]
    return 'absent', None

rows = []
for n, (t, elf, k, src, elfs) in loads.items():
    c, why = classify(n)
    o = origin(src)
    if c == 'absent' and src.startswith('jrt:/'): c = 'absent-jdk'
    ini = '?' if inited is None else ('init' if n in inited else '-')
    rows.append((t, k, elf, n, o, c, why, len(elfs), ini))
rows.sort()
counts = collections.Counter(r_[5] for r_ in rows)
lack = [x for x in rows if x[5] not in ('ok', 'ok-jrt', 'pruned-rooted-now', 'reached-kept')]
by_origin = collections.defaultdict(collections.Counter)
for x in rows: by_origin[x[4]][x[5]] += 1

with open(OUT, 'w') as f:
    f.write(';; bin/preflight-g4.py: the classes the JDK\'s release-mode runs load, against one build\'s j2g report (plan/G4-preflight.md)\n')
    import hashlib
    f.write('{:report-sha256 %s\n :world-list-sha256 %s\n :loaded %d\n :counts {%s}\n' % (q(hashlib.sha256(open(REPORT, 'rb').read()).hexdigest()), q(hashlib.sha256(open(WORLD, 'rb').read()).hexdigest()) if WORLD else 'nil', len(rows), ' '.join(':%s %d' % (k, v) for k, v in sorted(counts.items()))))
    f.write(' :rules [%s]\n' % '\n         '.join('{:rule %s :files %d :classes %d :pruned-now-rooted %d}' % (q(x['rule']), x['files'], x['classes'], len(x['pruned'])) for x in rules))
    f.write(' :rooted-nests %d\n' % len(newly))
    f.write(' :by-origin {%s}\n' % '\n             '.join('%s {%s}' % (q(o), ' '.join(':%s %d' % (k, v) for k, v in sorted(c.items()))) for o, c in sorted(by_origin.items())))
    f.write(' :lacking [;; [time-s elf index class origin class-of-cause cause elfs-loading initialized-in-the-init-runs]\n')
    for t, k, elf, n, o, c, why, ne, ini in lack:
        f.write('  [%.3f %s %d %s %s :%s %s %d %s]\n' % (t, q(elf), k, q(n), q(o), c, q(why) if why else 'nil', ne, {'init': ':initialized', '-': ':loaded', '?': 'nil'}[ini]))
    f.write(' ]}\n')
if 'tsv' in args:
    with open(args['tsv'], 'w') as f:
        for t, k, elf, n, o, c, why, ne, ini in rows:
            f.write('%.3f\t%s\t%d\t%s\t%s\t%s\t%s\t%d\t%s\n' % (t, elf, k, n, o, c, why or '', ne, ini))
print('loaded %d; %s' % (len(rows), dict(sorted(counts.items()))))
for x in rules: print('rule %s: %d files, %d classes, %d pruned now rooted' % (x['rule'], x['files'], x['classes'], len(x['pruned'])))
print('nests the rules keep beyond the report: %d' % len(newly))
print('reach: %d roots, %d classes' % (len(reach_roots), len(reached)))
if 'named' in args:
    with open(args['named'], 'w') as f:
        for c, xs in sorted(named_lacking.items(), key=lambda kv: min(kv[1])):
            xs.sort()
            st = 'outside' if c in outside else 'missing' if c in missing else 'refused' if (c in stubbed or c in dropped) else 'absent'
            f.write('%.3f\t%s\t%s\t%s\t%d\t%s\n' % (xs[0][0], c, st, 'loaded' if c in loads else '-', len(xs), ' '.join(x[1] for x in xs[:4])))
if 'supers' in args:
    with open(args['supers'], 'w') as f:
        for n in sorted(bad_super, key=lambda n: loads[n][0]):
            c, why = classify(n)
            f.write('%.3f\t%s\t%s\t%s\t%s\n' % (loads[n][0], n, bad_super[n], c, '?' if inited is None else ('init' if n in inited else '-')))
if 'nonew' in args:
    with open(args['nonew'], 'w') as f:
        for n in sorted(no_new, key=lambda n: loads[n][0]):
            c, why = classify(n)
            f.write('%.3f\t%s\t%s\t%s\t%s\t%s\n' % (loads[n][0], n, origin(loads[n][3]), c, n in translated, ' '.join(sorted(members_from_others.get(n, ())))[:200]))
if 'reflective' in args:
    with open(args['reflective'], 'w') as f:
        for n in sorted(reflective, key=lambda n: loads[n][0]):
            c, why = classify(n)
            f.write('%.3f\t%s\t%s\t%s\t%s\t%s\t%s\n' % (loads[n][0], n, origin(loads[n][3]), reach_roots.get(n, '-'), c, n in translated, '?' if inited is None else ('init' if n in inited else '-')))
