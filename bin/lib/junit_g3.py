#!/usr/bin/env python3
# bin/lib/junit_g3.py: G3's tests' reference record and judge (plan/G3.md §8 step 6; plan/tests-g3.edn), run with python3 -I by
# bin/ref-g3 junit and bin/test-g3. Nothing here runs Ghidra.
#   record REPO P1 P2 IDENT   bin/ref-g3 junit's two JDK passes (P1/junit.lines, P2/junit.lines, each pass's junit-log/ and
#                             junit-tree.written) into REPO/ref/junit-g3-jdk26.edn (P1's rows, a row that differs in P2 marked
#                             :result :flaky-jdk), ref/controls-g3-jdk26.edn and ref/junit-closure-g3-jdk26.edn (P1's class
#                             logs by origin); IDENT the identity block (bin/ref-g3's ident_g3)
#   judge GOT CLASSES REF     G2's judge (repo-g2's bin/test-g2, 7a7ab70) over one reference: every method's row against the
#                             reference's (its result, and its stdout's size and SHA-256), each class's modules line; a reference
#                             row :flaky-jdk judged by its class row in CLASSES (test/g3/divergences.edn's shape: by result, and
#                             failure class, alone; :result :any, by nothing but its presence, for a row whose result varied on
#                             the JDK too), a :flaky-jdk row in no class or a class row on an unmarked row failing. Then the
#                             negative controls, which must fail: the reference with one row tampered (its result changed), the
#                             crossed pairs (each method's row against the next row that differs, and each class's modules line likewise), and a classed :flaky-jdk row's
#                             result changed on the judged side. Exit 0 when the judgment passes and every control fails
import collections, os, re, sys

LINE = re.compile(r'\{:class "((?:\\.|[^"\\])*)" (:modules|:method (?:"((?:\\.|[^"\\])*)"|nil)) ')

def keyed(f):
    """every row of a junit.lines (or a reference, or a results file) by (class, method), the modules line by (class, ':modules')"""
    out = {}
    for l in open(f, encoding='utf-8'):
        m = LINE.search(l)
        if not m: continue
        k = (m.group(1), ':modules' if m.group(2) == ':modules' else m.group(3))
        if k in out: sys.exit('junit_g3: a row twice in %s: %s' % (f, k))
        out[k] = l.strip()
    return out

def result(l): return (re.search(r':result (:[a-z-]+)', l) or [None, None])[1] if l else None

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

def origin(s):
    m = re.search(r'/Ghidra/Framework/([^/]+)/lib/[^/]+\.jar', s)
    if m: return 'ghidra:' + m.group(1)
    m = re.search(r'/build/classes/java/(test|integrationTest)/', s)
    if m: return 'ghidra:SoftwareModeling.' + m.group(1)
    if '/helpers/' in s: return 'helpers'
    m = re.search(r'/([^/]+)\.jar', s)
    if m: return 'jar:' + m.group(1)
    if s.startswith('jrt:/'): return 'jdk:' + s[5:].split()[0]
    if s.startswith('shared objects file'): return 'jdk:cds'
    return 'jdk:hidden' if s.startswith('__') or ('/' not in s and ':' not in s) else 'other'

def record(repo, p1, p2, ident):
    ref = os.path.join(repo, 'ref')
    r1, r2 = keyed(p1 + '/junit.lines'), keyed(p2 + '/junit.lines')
    keys = sorted(set(r1) | set(r2), key=str)
    flaky = [k for k in keys if k[1] != ':modules' and k in r1 and k in r2 and r1[k] != r2[k]]
    varied = [k for k in flaky if result(r1[k]) != result(r2[k])]
    only = [k for k in keys if (k in r1) != (k in r2)]
    mods = [k for k in keys if k[1] == ':modules' and r1.get(k) != r2.get(k)]
    classes = [l.strip() for l in open(os.path.join(repo, 'plan/tests-g3.classes')) if l.strip()]
    lines = []
    for c in classes:
        for k in sorted((k for k in r1 if k[0] == c), key=lambda k: (k[1] == ':modules', str(k[1]))):
            l = r1[k]
            if k in flaky: l = re.sub(r':result :[a-z-]+', ':result :flaky-jdk', l, count=1)
            lines.append(l)
    meth = [k for k in r1 if k[1] not in (':modules', None)]
    counts = collections.Counter(result(r1[k]) for k in r1 if k[1] != ':modules')
    wall = dict(l.split() for l in open(p1 + '/junit-log/wall-ms'))
    w1 = [l.strip() for l in open(p1 + '/junit-tree.written')]
    w2 = [l.strip() for l in open(p2 + '/junit-tree.written')]
    with open(os.path.join(ref, 'junit-g3-jdk26.edn'), 'w') as f:
        f.write(';; G3\'s tests\' reference (plan/G3.md §8 step 6): JUnit 4.13.2 on the JDK over SoftwareModeling\'s 23 classes that load a\n'
                ';; language (plan/tests-g3.classes, G2\'s census :g3), one JVM a class (Gradle\'s forkEvery = 1), G2\'s JVM options (machine.name\n'
                ';; ref-g3), G1\'s reference classes in release mode\'s layout (each Ghidra module a jar MODULE/lib/MODULE.jar in a private tree\n'
                ';; with plan/tests-g3.edn\'s 17 .sla files from G1\'s reference; the class path the helpers, plan/tests-g3.edn\'s java.class.path,\n'
                ';; the api jars, hamcrest 2.2, junit 4.13.2, hamcrest-core 1.3); the listener bin/ref-g3.d/junit/RefJUnitG3 (G1\'s RefJUnit, and\n'
                ';; a line a class naming the modules the Application found). One map a method: its result and what it wrote to System.out\n'
                ';; (size, SHA-256); a row :flaky-jdk differed between the two passes (the second over a tree at another path;\n'
                ';; ref/controls-g3-jdk26.edn; its class in test/g3/divergences.edn). :tree-written: the first pass\'s private tree\'s files\n'
                ';; written by the runs. Written by bin/ref-g3 junit, by hand.\n{:step :junit-g3\n')
        f.write(open(ident).read())
        f.write(' :classes %d\n :methods %d :results {%s}\n' % (len(classes), len(meth),
                ' '.join('%s %d' % kv for kv in sorted(counts.items(), key=str))))
        f.write(' :tree-written [%s]\n' % ' '.join(q(w) for w in w1))
        f.write(' :class-wall-ms {%s}\n' % ' '.join('%s %s' % (q(c), wall.get(c, 'nil')) for c in classes))
        f.write(' :methods-run\n [\n' + ''.join('  %s\n' % l for l in lines) + ' ]}\n')
    name = lambda k: q('%s.%s' % k)
    with open(os.path.join(ref, 'controls-g3-jdk26.edn'), 'w') as f:
        f.write(';; G3\'s tests\' reference controls (plan/G3.md §8 step 6): bin/ref-g3 junit\'s two passes on the JDK, the second over a\n'
                ';; second tree at another, deeper path. :flaky-jdk the methods whose row differs (marked so in ref/junit-g3-jdk26.edn,\n'
                ';; classed in test/g3/divergences.edn), :result-varied those of them whose result differs too, :only-one-pass rows one pass\n'
                ';; lacks, :modules-differ classes whose Application found other modules; the trees\' written files compared. The judge\'s\n'
                ';; controls over the second pass: bin/test-g3 judge-ref. Written by bin/ref-g3 junit, by hand.\n')
        f.write('{:step :controls-g3 :passes 2 :methods %d\n :flaky-jdk [%s]\n :result-varied [%s]\n :only-one-pass [%s]\n'
                ' :modules-differ [%s]\n :tree-written-same %s}\n' % (len(meth), ' '.join(map(name, flaky)), ' '.join(map(name, varied)),
                ' '.join(map(name, only)), ' '.join(q(k[0]) for k in mods), 'true' if w1 == w2 else 'false'))
    with open(os.path.join(ref, 'junit-closure-g3-jdk26.edn'), 'w') as f:
        f.write(';; G3\'s tests\' reference, the first pass\'s class logs (-Xlog:class+load, -Xshare:off): each class\'s run, the classes it\n'
                ';; loaded by origin (a Ghidra module\'s jar, a test set, a library jar, a JDK module, hidden classes). Written by bin/ref-g3\n'
                ';; junit, by hand.\n{:step :junit-closure-g3\n :runs\n [\n')
        for c in classes:
            p = os.path.join(p1, 'junit-log', c + '.classlog'); n = collections.Counter()
            if os.path.exists(p):
                for l in open(p, encoding='utf-8', errors='replace'):
                    m = re.search(r'\[class,load\s*\] \S+ source: (.*)$', l)
                    if m: n[origin(m.group(1).strip())] += 1
            f.write('  {:class %s :loaded %d :by-origin {%s}}\n' % (q(c), sum(n.values()),
                    ' '.join('%s %d' % (q(k), v) for k, v in sorted(n.items()))))
        f.write(' ]}\n')
    print('ref-g3 junit: %d classes, %d methods %s; %d :flaky-jdk (%d with the result varied), %d rows in one pass only, '
          '%d classes\' modules differ; the trees written the same: %s' % (len(classes), len(meth),
          ' '.join('%s %d' % kv for kv in sorted(counts.items(), key=str)), len(flaky), len(varied), len(only), len(mods), w1 == w2))
    return 0

ROW = re.compile(r'\{:class "((?:\\.|[^"\\])*)" :method (?:"((?:\\.|[^"\\])*)"|nil) :result (:[a-z-]+)(?: :failure "([^"]*)")?'
                 r'(?: :message "(?:\\.|[^"\\])*")?(?: :stdout-bytes (\d+) :stdout-sha256 "([0-9a-f]+)")?')

def rows(f):
    out, flaky, fail = {}, set(), {}
    for l in open(f, encoding='utf-8'):
        m = ROW.search(l)
        if not m: continue
        k = (m.group(1), m.group(2))
        if m.group(3) == ':flaky-jdk': flaky.add(k)
        out[k] = (m.group(3), m.group(5), m.group(6)); fail[k] = m.group(4)
    return out, flaky, fail

MODS = re.compile(r'^\s*\{:class "([^"]*)" :modules (nil|\[[^\]]*\])\}')
def modules(f): return {m.group(1): m.group(2) for m in (MODS.match(l) for l in open(f, encoding='utf-8')) if m}

def judge(gotf, classesf, reff):
    P = 'test-g3 judge: '
    got, _, gotfail = rows(gotf)
    ref, flaky, reffail = rows(reff)
    refname = os.path.basename(reff)
    cpat = re.compile(r'\{:test "([^"]*)" :ref "([^"]*)" :result (:[a-z-]+)(?: :failure "([^"]*)")?')
    cls, cbad = {}, []
    for l in open(classesf, encoding='utf-8'):
        m = cpat.search(l)
        if not m or m.group(2) != refname: continue
        c, _, meth = m.group(1).rpartition('.')
        k = (c, meth)
        if k not in flaky: cbad.append('%s.%s: a :flaky-jdk class row, but %s does not mark it :flaky-jdk' % (c, meth, refname))
        elif m.group(3) != ':any' and reffail.get(k) != m.group(4):
            cbad.append('%s.%s: the class row\'s failure %s, the reference\'s %s' % (c, meth, m.group(4), reffail.get(k)))
        cls[k] = (m.group(3), m.group(4))
    unclassed = sorted((k for k in flaky if k not in cls), key=str)
    for k in unclassed: cbad.append('%s.%s: marked :flaky-jdk in %s, in no class' % (k[0], k[1], refname))
    def by_class(k, g, gf):  # a classed :flaky-jdk row: by result (and failure class), or by presence alone (:any)
        return k in g and (cls[k][0] == ':any' or (g[k][0], gf.get(k)) == cls[k])
    def run(ref, got, gotfail, quiet=False):
        keys = [k for k in sorted(ref, key=str) if k not in flaky]
        eq = [k for k in keys if got.get(k) == ref[k]]
        bad = [k for k in keys if got.get(k) != ref[k]]
        fkeys = [k for k in sorted(flaky, key=str) if k in cls]
        feq = [k for k in fkeys if by_class(k, got, gotfail)]
        fbad = [k for k in fkeys if k not in feq]
        extra = [k for k in got if k not in ref]
        if not quiet:
            for k in bad[:30]: print(P + '%s.%s: want %s, got %s' % (k[0], k[1], ref[k], got.get(k)))
            for k in fbad[:30]: print(P + '%s.%s (class :flaky-jdk, by result): want %s, got %s' % (k[0], k[1], cls[k], (got.get(k, (None,))[0], gotfail.get(k))))
            for k in extra[:10]: print(P + 'not in the reference: %s.%s %s' % (k[0], k[1], got[k]))
        return len(eq), len(bad), len(feq), len(fbad), len(extra)
    for s in cbad[:30]: print(P + 'classes: %s' % s)
    gm, rm = modules(gotf), modules(reff)
    mbad = [c for c in sorted(rm) if gm.get(c) != rm[c]]
    for c in mbad[:10]: print(P + '%s: the Application found %s, the reference %s' % (c, gm.get(c), rm[c]))
    print(P + 'the Application\'s modules: %d of %d classes as on the JDK' % (len(rm) - len(mbad), len(rm)))
    e, b, fe, fb, x = run(ref, got, gotfail)
    gp = sum(1 for k in ref if got.get(k, (None,))[0] == ':pass')
    print(P + '%d of %d methods as on the JDK: %d by result and stdout, %d by their class in %s; %d differ unclassed, '
          '%d :flaky-jdk rows in no class, %d bad class rows, %d extra; %d of %d pass by JUnit on the judged side' % (
          e + fe, len(ref), e, fe, os.path.basename(classesf), b + fb, len(unclassed), len(cbad) - len(unclassed), x, gp, len(ref)))
    keys = [k for k in sorted(ref, key=str) if k not in flaky and k[1] is not None]
    ok = True
    # control 1: one row tampered (the first method's result made :fail, or :pass when it was a failure)
    k0 = keys[0]
    t = dict(ref); t[k0] = ((':pass' if ref[k0][0] != ':pass' else ':fail'),) + ref[k0][1:]
    cb = run(t, got, gotfail, True)[1]
    print(P + 'control (%s.%s tampered in the reference): %s' % (k0[0], k0[1], 'fails, as it must' if cb else 'PASSED: the judge is broken'))
    ok &= cb > 0
    # control 2: the crossed pairs, each method's row against the next row (cyclically, in the reference's order) that differs
    # from its own: every pair must be judged unequal; the classes' modules lines crossed the same way
    def crossed(keys, val):
        out = []
        for i, a in enumerate(keys):
            c = next((keys[(i + j) % len(keys)] for j in range(1, len(keys)) if val[keys[(i + j) % len(keys)]] != val[a]), None)
            if c is not None: out.append((a, c))
        return out
    pairs = crossed(keys, ref)
    same = sum(1 for a, c in pairs if got.get(a) == ref[c])
    if pairs:
        print(P + 'control (crossed pairs, each method against the next differing row): %d of %d pairs judged equal%s' % (
            same, len(pairs), ', as they must not' if same == 0 else ': the judge is broken'))
    else:
        print(P + 'control (crossed pairs): vacuous, every row the same; the tampered row stands alone')
    ok &= same == 0
    mk = sorted(rm)
    mpairs = crossed(mk, rm)
    msame = sum(1 for a, c in mpairs if gm.get(a) == rm[c])
    if mpairs:
        print(P + 'control (crossed modules lines, each class against the next differing one): %d of %d pairs judged equal%s' % (
            msame, len(mpairs), ', as they must not' if msame == 0 else ': the judge is broken'))
    elif mk:
        print(P + 'control (crossed modules lines): vacuous, every class\'s modules line the same')
    ok &= msame == 0
    # control 3: a classed :flaky-jdk row's result changed on the judged side (a class by result must then fail)
    fk = [k for k in sorted(flaky, key=str) if k in cls and k in got and cls[k][0] != ':any']
    if fk:
        k1 = next((k for k in fk if cls[k][0] != ':pass'), fk[0])
        g3 = dict(got); f3 = dict(gotfail)
        g3[k1] = ((':pass' if got[k1][0] != ':pass' else ':fail'),) + got[k1][1:]
        f3[k1] = None if g3[k1][0] == ':pass' else 'java.lang.AssertionError'
        c3 = run(ref, g3, f3, True)[3]
        print(P + 'control (%s.%s, class :flaky-jdk, its result made %s on the judged side): %s' % (
            k1[0], k1[1], g3[k1][0], 'fails, as it must' if c3 else 'PASSED: the judge is broken'))
        ok &= c3 > 0
    else:
        print(P + 'control (a :flaky-jdk row\'s result changed): vacuous, no classed :flaky-jdk row judged by result on the judged side')
    print(P + ('the controls fail, as they must' if ok else 'a control PASSED: the judge is broken'))
    return 0 if (b == 0 and fb == 0 and not cbad and x == 0 and not mbad and ok) else 1

if __name__ == '__main__':
    v, a = sys.argv[1], sys.argv[2:]
    if v == 'record': sys.exit(record(*a))
    if v == 'judge': sys.exit(judge(*a))
    sys.exit('junit_g3.py: unknown verb ' + v)
