#!/usr/bin/env python3
# bin/lib/prove_sources.py STORE REPO [--only ARTIFACT,...]: the demo's sources proof (bin/fetch-deps --prove; plan/G3.md §8):
# each library of plan/sources-proof.edn (every module G1-G4's plans build from a sources jar) compiled from its sources jar
# by jdk26u's javac and each class held to the binary jar's by bin/lib/gx1.py's rules. Writes ref/sources-proof.edn, and
# each library's whole comparison into the store's work/sources-proof/NAME/compare.edn (with compare.edn.diff).
#
# Per library:
#   - the binary jar's base classes are compared (a multi-release jar's META-INF/versions classes are counted, not compared;
#     module-info.class likewise); the sources jar's .java files are compiled but module-info.java and META-INF/;
#   - javac: --release R, R the binary jar's class-file version (at least 8, the JDK's oldest), -g (-g:source,lines when no
#     class of the binary jar has a local variable table: the build's own debug flags), -proc:none
#     -Xpkginfo:always, UTF-8 (else ISO-8859-1 when UTF-8 cannot read a file); the class path the library's own binary jar
#     first (a left-out file's types are then its own classes; -implicit:none, so nothing of the class path is written),
#     then every other binary jar of the store (deps/maven) but the artifact's other versions;
#   - compile what compiles (as Arbace's A3): a file javac rejects is left out with its first error and javac runs again over
#     the rest, until a run has no error; the left-out files' classes are :left-out with that error;
#   - the classes the JDK runs of G1-G4 load from the jar (ref/sources-loaded-jdk26.txt, from their class logs) marked;
#   - a negative control: one string literal of an equal class's source changed and that file compiled again must make its
#     classes differ (that file's classes compared alone, unchanged equal first).
# One javac at a time, -J-Xmx3g, each started only when MemAvailable >= 16 GiB.
import sys, os, re, zipfile, subprocess, shutil, collections, time
sys.dont_write_bytecode = True    # no __pycache__ in the checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gx1

JDK = (os.environ.get('JDK') or os.environ['GHIDRA_DEMO_JDK']) + '/build/linux-x86_64-server-release/images/jdk'
JAVAC = JDK + '/bin/javac'
MEM_GIB = 16

def log(*a): print('prove-sources:', *a, file=sys.stderr, flush=True)

def mem_available_gib():
    for l in open('/proc/meminfo'):
        if l.startswith('MemAvailable:'): return int(l.split()[1]) / 1048576
    return 0

def wait_mem():
    t0 = time.time()
    while mem_available_gib() < MEM_GIB:
        if time.time() - t0 > 7200: sys.exit('prove-sources: MemAvailable stayed under %d GiB for 2 h' % MEM_GIB)
        time.sleep(30)

def libraries(repo):
    out = []
    for l in open(os.path.join(repo, 'plan/sources-proof.edn')):
        m = re.search(r'\{:coord "([^"]+)"', l)
        if not m: continue
        e = {'coord': m.group(1)}
        for k in ('jar', 'note'):
            mm = re.search(r':%s "([^"]*)"' % k, l)
            if mm: e[k] = mm.group(1)
        mm = re.search(r':plans \[([^\]]*)\]', l)
        e['plans'] = re.findall(r'"([^"]*)"', mm.group(1)) if mm else []
        e['patched'] = ':patched true' in l
        e['record-only'] = ':record-only true' in l
        out.append(e)
    return out

def coord_dir(store, c):
    g, a, v = c.split(':')
    return os.path.join(store, 'deps/maven', g.replace('.', '/'), a, v), a, v

LOG_DIRS = ['work/g1/sleigh/run1/log', 'work/g2a/g1/junit-log', 'work/g2a/junit-log', 'work/g3/ref/run1', 'work/g4/analyze/run1/classlog']

def loaded_by_jar(store, repo):
    """{jar-name: set(class)}: from the runs' class logs when the store has them (and written to ref/), else from ref/"""
    f = os.path.join(repo, 'ref/sources-loaded-jdk26.txt')
    rx = re.compile(r'\[class,load\] (\S+) source: \S*/([^/\s]+\.jar)$')
    found = collections.defaultdict(set); runs = collections.Counter()
    for d in LOG_DIRS:
        p = os.path.join(store, d)
        if not os.path.isdir(p): continue
        for n in sorted(os.listdir(p)):
            if not (n.endswith('.classlog') or n.endswith('.classload') or n.endswith('.log')): continue
            hit = False
            for line in open(os.path.join(p, n), errors='replace'):
                m = rx.search(line.rstrip())
                if m: found[m.group(2)].add(m.group(1)); hit = True
            if hit: runs[d] += 1
    if found:
        with open(f, 'w') as o:
            o.write('# the classes the JDK runs of G1-G4 loaded from a library jar, one "JAR CLASS" a line: the class logs (-Xlog:class+load)\n')
            o.write('# of ' + ', '.join(f'{d} ({n} runs)' for d, n in sorted(runs.items())) + ' in the store; written by bin/fetch-deps --prove\n')
            for j in sorted(found):
                for c in sorted(found[j]): o.write(f'{j} {c}\n')
    out = collections.defaultdict(set)
    for l in open(f):
        if l.startswith('#') or not l.strip(): continue
        j, c = l.split(); out[j].add(c)
    return out

def safe_extract(z, n, dst):
    if n.startswith('/') or '..' in n.split('/'): return False
    p = os.path.join(dst, n); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as o: o.write(z.read(n))
    return True

def run_javac(args, cwd):
    wait_mem()
    r = subprocess.run([JAVAC, '-J-Xmx3g', '-J-XX:-UsePerfData'] + args, cwd=cwd, capture_output=True, text=True, errors='replace')
    return r.returncode, r.stdout + r.stderr

ERR = re.compile(r'^(\S.*?\.java):(\d+): error: (.*)$')

def compile_what_compiles(src, files, classes, cp, release, w, g='-g'):
    enc = 'UTF-8'; left = {}; rnd = 0; files = list(files)
    while True:
        rnd += 1
        if os.path.isdir(classes): shutil.rmtree(classes)
        os.makedirs(classes)
        argf = os.path.join(w, 'javac.args')
        with open(argf, 'w') as o:
            o.write('-cp\n' + cp + '\n')
            for f in files: o.write(f + '\n')
        rc, out = run_javac(['--release', str(release), g, '-nowarn', '-Xlint:none', '-proc:none', '-implicit:none', '-Xpkginfo:always',
                             '-encoding', enc, '-Xmaxerrs', '1000000', '-d', classes, '@' + argf], src)
        with open(os.path.join(w, f'javac-{rnd}.log'), 'w') as o: o.write(out)
        if rc == 0: return enc, left, rnd
        errs = collections.OrderedDict()
        for line in out.splitlines():
            m = ERR.match(line)
            if m:
                f = os.path.normpath(m.group(1))
                errs.setdefault(f, m.group(3))
        if enc == 'UTF-8' and any('unmappable character' in e for e in errs.values()):
            enc = 'ISO-8859-1'; continue
        bad = [f for f in errs if f in set(files)]
        if not bad or rnd > 40:
            raise RuntimeError(f'javac failed with no file to leave out (round {rnd}): ' + out[-1500:])
        for f in bad: left[f] = (rnd, errs[f])
        files = [f for f in files if f not in errs]

NUM = re.compile(r'(?<![\w.$])([0-9]|[1-9][0-9]{1,3})(?![\w.])')
LIT = re.compile(r'"([A-Za-z0-9 _.:/=,()-]{1,40})"')

def control(name, rows, src, files, classes, jar_dir, cp, release, enc, w, g='-g'):
    """change one string literal of an equal class's source file: its classes must then differ"""
    eq = [r['class'] for r in rows if r['result'] in (':equal', ':equal-api') and '$' not in r['class']]
    eq.sort(key=lambda c: (not any(rr['loaded'] for rr in rows if rr['class'] == c), c))
    fset = set(files)
    for kind in ('str', 'int'):    # a string literal first; failing every one, an integer literal (0-9999)
      for c in eq[:200]:
        f = c + '.java'
        if f not in fset: continue
        text = open(os.path.join(src, f), encoding=enc, errors='replace').read().split('\n')
        inc = False
        for i, line in enumerate(text):
            s = line.strip()
            was = inc
            if '/*' in s and '*/' not in s.split('/*', 1)[1]: inc = True
            if inc and '*/' in s: inc = False
            if was or '/*' in s or '*/' in s: continue
            if s.startswith(('*', '@', 'import', 'package', '//')) or '@' in s: continue
            m = LIT.search(line) if kind == 'str' else (NUM.search(line) if '"' not in line else None)
            if not m or '//' in line[:m.start()]: continue
            lit = m.group(0)
            new = lit[:-1] + '#gx"' if kind == 'str' else str(int(lit) + 1)
            # a literal the compiled classes hold (not one in code javac drops, such as under if (false))
            top = c.split('/')[-1]; pkg = os.path.dirname(c)
            held = b''.join(open(os.path.join(classes, pkg, n), 'rb').read() for n in os.listdir(os.path.join(classes, pkg))
                            if n.endswith('.class') and (n == top + '.class' or n.startswith(top + '$')))
            if kind == 'str' and m.group(1).encode() not in held: continue
            cdir = os.path.join(w, 'control'); shutil.rmtree(cdir, ignore_errors=True)
            for d in ('src', 'jar', 'base', 'mut'): os.makedirs(os.path.join(cdir, d))
            mutated = text[:]; mutated[i] = line[:m.start()] + new + line[m.end():]
            os.makedirs(os.path.dirname(os.path.join(cdir, 'src', f)), exist_ok=True)
            with open(os.path.join(cdir, 'src', f), 'w', encoding=enc) as o: o.write('\n'.join(mutated))
            rc, out = run_javac(['--release', str(release), g, '-nowarn', '-Xlint:none', '-proc:none', '-implicit:none', '-Xpkginfo:always',
                                 '-encoding', enc, '-cp', classes + ':' + cp, '-d', os.path.join(cdir, 'mut'), f], os.path.join(cdir, 'src'))
            if rc != 0: continue
            top = c.split('/')[-1]; pkg = os.path.dirname(c)
            names = [n[:-6] for n in os.listdir(os.path.join(cdir, 'mut', pkg)) if n.endswith('.class')]
            for n in names:
                for side, base in (('jar', jar_dir), ('base', classes)):
                    p = os.path.join(base, pkg, n + '.class')
                    if not os.path.exists(p): break
                    os.makedirs(os.path.join(cdir, side, pkg), exist_ok=True); shutil.copy(p, os.path.join(cdir, side, pkg, n + '.class'))
            gx1.reset()
            b0 = gx1.compare(os.path.join(cdir, 'jar'), os.path.join(cdir, 'base'), os.path.join(cdir, 'base.edn'), name + ' control base')
            gx1.reset()
            b1 = gx1.compare(os.path.join(cdir, 'jar'), os.path.join(cdir, 'mut'), os.path.join(cdir, 'mut.edn'), name + ' control')
            if b0 != 0: continue
            return {'class': c.replace('/', '.'), 'literal': lit, 'changed-to': new, 'fails': b1 != 0}
    return {'none': 'no equal class with a usable string or integer literal'}

def prove(store, repo, lib, loaded, wroot):
    d, a, v = coord_dir(store, lib['coord'])
    name = f'{a}-{v}'
    jar = os.path.join(d, f'{a}-{v}.jar'); srcj = os.path.join(d, f'{a}-{v}-sources.jar')
    jarname = lib.get('jar', f'{a}-{v}.jar')
    w = os.path.join(wroot, name); shutil.rmtree(w, ignore_errors=True)
    src, jdir, classes = os.path.join(w, 'src'), os.path.join(w, 'jar'), os.path.join(w, 'classes')
    os.makedirs(src); os.makedirs(jdir)
    res = {'coord': lib['coord'], 'plans': lib['plans'], 'patched': lib['patched'], 'record-only': lib['record-only'], 'note': lib.get('note')}
    versioned = 0; module_info = False; majors = collections.Counter(); lvt = False
    with zipfile.ZipFile(jar) as z:
        for n in z.namelist():
            if not n.endswith('.class'): continue
            if n.startswith('META-INF/versions/'): versioned += 1; continue
            if n.endswith('module-info.class'): module_info = True; continue
            if safe_extract(z, n, jdir):
                b = z.read(n); majors[int.from_bytes(b[6:8], 'big')] += 1
                lvt = lvt or b'LocalVariableTable' in b
    files = []; src_versioned = 0
    with zipfile.ZipFile(srcj) as z:
        for n in z.namelist():
            if not n.endswith('.java'): continue
            if n.startswith('META-INF/'): src_versioned += 1; continue
            if n.endswith('module-info.java'): continue
            if safe_extract(z, n, src): files.append(n)
    files.sort()
    major = majors.most_common(1)[0][0] if majors else 52
    release = max(8, major - 44)
    own = os.path.dirname(d)
    cp = [jar]   # the library's own binary jar first: a left-out file's types resolve to its own classes, not another library's
    for root, ds, fs in os.walk(os.path.join(store, 'deps/maven')):
        ds.sort()
        if root == own or root.startswith(own + '/'): continue
        if a == 'msv' and '/msv/msv/' in root + '/': continue
        for f in sorted(fs):
            if f.endswith('.jar') and not f.endswith('-sources.jar'): cp.append(os.path.join(root, f))
    t0 = time.time()
    # the build's debug information as the binary shows it: no local variable table in any class, -g:source,lines (with -g
    # javac stores a constant local's value for the debugger, without it not: Gen.visitVarDef)
    g = '-g' if lvt else '-g:source,lines'
    enc, left, rounds = compile_what_compiles(src, files, classes, ':'.join(cp), release, w, g)
    res.update({'release': release, 'debug': g, 'encoding': enc, 'javac-rounds': rounds, 'seconds': round(time.time() - t0)})
    absent = [f[:-5] for f in left]
    rows = []
    loadf = os.path.join(w, 'loaded.txt')
    with open(loadf, 'w') as o:
        for c in sorted(loaded.get(jarname, ())): o.write(c + '\n')
    gx1.reset()
    gx1.compare(jdir, classes, os.path.join(w, 'compare.edn'), name, loadf, absent, collect=rows)
    allsrc = {f[:-5] for f in files}
    cnt = collections.Counter()
    out_rows = []
    for r in rows:
        k = r['result']; top = r['class'].split('$')[0]
        if k == ':expected-absent':
            f = top + '.java'; rnd, err = left.get(f, (None, None))
            r['why'] = err; k = ':left-out'
        elif k == ':absent-from-sources' and top not in allsrc:
            k = ':not-in-sources-jar'
        r['kind'] = k; cnt[k] += 1
        out_rows.append(r)
    ld = [r for r in out_rows if r['loaded']]
    res.update({'jar-classes': sum(majors.values()), 'class-versions': dict(sorted(majors.items())), 'versioned-not-compared': versioned,
                'module-info': module_info, 'source-files': len(files), 'source-files-left-out': len(left),
                'counts': dict(sorted(cnt.items())),
                'loaded': len(ld), 'loaded-equal': sum(1 for r in ld if r['kind'] in (':equal', ':equal-api')),
                'rows': out_rows, 'left': left})
    res['control'] = control(name, out_rows, src, [f for f in files if f not in left], classes, jdir, ':'.join(cp), release, enc, w, g)
    return res

def q(s): return gx1.q(s)

def write(repo, results, jdk):
    p = os.path.join(repo, 'ref/sources-proof.edn')
    with open(p, 'w') as o:
        o.write(""";; The demo's sources proof (bin/fetch-deps --prove; bin/lib/prove_sources.py; plan/G3.md §8): every library G1-G4's plans
;; build from a sources jar (plan/sources-proof.edn) compiled by jdk26u's javac and each class of the binary jar held to the
;; compiled one's by bin/lib/gx1.py's rules (members; each method's references, constants and invokedynamics; lines counted).
;; Per library: :release and :debug, javac's flags (the jar's class-file version; -g unless no class of the jar has a local
;; variable table); :counts by kind (:equal; :equal-api, a JDK overload the jar's compiler lacked; :equal-casts, references equal
;; but for where a checkcast falls; :switch-map, the compiler's class of enum switch maps; :package-info, a package-info the
;; build did not keep; :differs; :left-out, a source file jdk26u's javac rejects, with its first error; :not-in-sources-jar, a
;; class whose source file the sources jar lacks; :absent-from-sources and :absent-from-jar, a class one side alone has);
;; :loaded / :loaded-equal (:equal and :equal-api), the classes the JDK runs of G1-G4 load from the jar
;; (ref/sources-loaded-jdk26.txt); :differs, :equal-casts, the absent and :left-out list the classes, loaded ones marked;
;; :control, one literal changed must make its classes differ. The proof fails (exit 1) on a loaded class that differs or that
;; one side lacks, outside a :record-only library, and on a control that does not fail.
""")
        o.write('{:jdk ' + q(jdk) + '\n :libraries\n [')
        first = True
        for r in results:
            o.write(('' if first else '\n  ') + '{:coord ' + q(r['coord']) + ' :plans [' + ' '.join(q(x) for x in r['plans']) + ']'
                    + (' :patched true' if r['patched'] else '') + (' :record-only true' if r.get('record-only') else '') + (' :note ' + q(r['note']) if r.get('note') else ''))
            first = False
            if 'error' in r:
                o.write('\n   :error ' + q(r['error'][:3000]) + '}'); continue
            o.write(f"\n   :release {r['release']} :debug {q(r['debug'])} :encoding {q(r['encoding'])} :javac-rounds {r['javac-rounds']} :class-versions {{{' '.join(f'{k} {v}' for k, v in r['class-versions'].items())}}}"
                    f" :versioned-not-compared {r['versioned-not-compared']} :module-info {str(r['module-info']).lower()}")
            o.write(f"\n   :jar-classes {r['jar-classes']} :source-files {r['source-files']} :source-files-left-out {r['source-files-left-out']}")
            o.write('\n   :counts {' + ' '.join(f'{k} {v}' for k, v in r['counts'].items()) + '}')
            lk = collections.Counter(x['kind'] for x in r['rows'] if x['loaded'])
            o.write(f"\n   :loaded {r['loaded']} :loaded-equal {r['loaded-equal']} :loaded-by-kind {{{' '.join(f'{k} {v}' for k, v in sorted(lk.items()))}}}")
            for kind in (':differs', ':equal-api', ':equal-casts', ':absent-from-sources', ':absent-from-jar', ':not-in-sources-jar', ':left-out'):
                rs = [x for x in r['rows'] if x['kind'] == kind]
                if not rs: continue
                if kind in (':not-in-sources-jar', ':left-out') and len(rs) > 60 and not any(x['loaded'] for x in rs):
                    o.write(f'\n   {kind}-sample [' + ' '.join(q(x['class'].replace('/', '.')) for x in rs[:20]) + ']'); continue
                o.write(f'\n   {kind} [')
                o.write('\n    '.join('{:class ' + q(x['class'].replace('/', '.')) + (' :loaded true' if x['loaded'] else '')
                                      + (' :why ' + q(x['why']) if x.get('why') else '')
                                      + (' :api ' + q(x['api-note']) if x.get('api-note') else '') + '}' for x in rs))
                o.write(']')
            c = r['control']
            o.write('\n   :control {' + ' '.join(f':{k} ' + (q(v) if isinstance(v, str) else str(v).lower()) for k, v in c.items()) + '}}')
        o.write(']}\n')
    return p

def main():
    store, repo = sys.argv[1], sys.argv[2]
    only = None
    if '--only' in sys.argv: only = set(sys.argv[sys.argv.index('--only') + 1].split(','))
    jdk = subprocess.run([JDK + '/bin/java', '-XX:-UsePerfData', '-version'], capture_output=True, text=True).stderr.splitlines()[0]
    loaded = loaded_by_jar(store, repo)
    wroot = os.path.join(store, 'work/sources-proof'); os.makedirs(wroot, exist_ok=True)
    results = []; rc = 0
    for lib in libraries(repo):
        if only and lib['coord'].split(':')[1] not in only and lib['coord'] not in only: continue
        log('proving', lib['coord'], '(MemAvailable %.1f GiB)' % mem_available_gib())
        try:
            r = prove(store, repo, lib, loaded, wroot)
        except Exception as e:
            r = {'coord': lib['coord'], 'plans': lib['plans'], 'patched': lib['patched'], 'note': lib.get('note'), 'error': str(e)}
            rc = 1; log(lib['coord'], 'ERROR', str(e)[:500]); results.append(r); continue
        results.append(r)
        c = r['counts']
        # a loaded class that differs or that one side lacks fails the proof; one left out (its source needs a library no pin
        # holds), equal but for casts, or a switch-map class is recorded (:loaded-by-kind); a :record-only library is recorded
        dl = [x for x in r['rows'] if x['loaded'] and x['kind'] in (':differs', ':absent-from-sources', ':absent-from-jar', ':not-in-sources-jar')]
        if lib['record-only']: dl = []
        log(f"{lib['coord']}: release {r['release']}, {r['jar-classes']} classes: " + ' '.join(f'{k} {v}' for k, v in c.items())
            + f"; loaded {r['loaded']}, equal {r['loaded-equal']}; control {r['control']}; {r['seconds']} s")
        if dl or not r['control'].get('fails'): rc = 1
    p = write(repo, results, jdk)
    log('wrote', p)
    sys.exit(rc)

if __name__ == '__main__':
    main()
