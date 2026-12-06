#!/usr/bin/env python3
# bin/libs-g2.py: see bin/libs-g2. Writes plan/libs/modules.edn: one module a library, :closure :roots the outermost classes
# the JDK's runs loaded (ref/junit-closure-g2-jdk26.edn's union over the 140 runs), sorted; nothing else is decided here.
import os, re, sys, zipfile
args = dict(a.split('=', 1) for a in sys.argv[1:])
LIBS = [  # (module name, coordinate, package prefix) in the order the plan reads them; none depends on another
    ('commons-lang3', 'org.apache.commons:commons-lang3:3.20.0', 'org.apache.commons.lang3.'),
    ('commons-collections4', 'org.apache.commons:commons-collections4:4.6.0', 'org.apache.commons.collections4.'),
    ('commons-io', 'commons-io:commons-io:2.19.0', 'org.apache.commons.io.'),
    ('jdom2', 'org.jdom:jdom2:2.0.6.1', 'org.jdom2.'),
]
# jdom2 (GX4: decided, the main session, 2026-12-03: the jaxen cut): the JDK's runs load one class of it (XMLReaderJDOMFactory); its
# XPathFactory names JaxenXPathFactory and so org.jaxen (jaxen:jaxen:1.2.0, optional in jdom2's POM, not pinned), which A3's cascade
# takes JDOMConstants and the roots out with. A3 has no exclusion, only the cascade, so the cut is a dependency patch, the way the
# demo's others are (hamcrest's, bouncycastle's): patches/jdom2-2.0.6.1-jaxen-cut.patch names the default factory by its class name.
# the world's modules (not Ghidra's) that depend on a library, by their pinned coordinates: plan/tests-g2.edn's :replace :add-deps
DEPENDENTS = {'commons-lang3': ['org.apache.logging.log4j:log4j-core:2.26.1']}
PATCHES = {'jdom2': ['$repo/patches/jdom2-2.0.6.1-jaxen-cut.patch']}
pin = open(args['pin'], encoding='utf-8').read()
for _, c, _ in LIBS:
    assert '{:coord "%s"' % c in pin, 'not pinned: ' + c
# the classes the Ghidra sources name: every dotted name under the library's package in the files of Utility, Generic and DB (main and
# test), cut back to the longest prefix that is a class of the library's sources jar; a wildcard import names the package's classes
def sources_classes(coord):
    g, a, v = coord.split(':')
    jar = os.path.join(args['deps'], g.replace('.', '/'), a, v, '%s-%s-sources.jar' % (a, v))
    with zipfile.ZipFile(jar) as z:
        return {e[:-5].replace('/', '.') for e in z.namelist() if e.endswith('.java') and not e.startswith('META-INF/')
                and not e.endswith('package-info.java') and not e.endswith('module-info.java')}
fw = os.path.join(args['tree'], 'Ghidra', 'Framework')
texts = []
for m in ('Utility', 'Generic', 'DB'):
    for sub in ('main', 'test'):
        for dp, _, fs in os.walk(os.path.join(fw, m, 'src', sub, 'java')):
            texts += [open(os.path.join(dp, f), encoding='utf-8', errors='replace').read() for f in fs if f.endswith('.java')]
named = {}
for name, coord, pre in LIBS:
    cls = sources_classes(coord); got = set()
    pat = re.compile(re.escape(pre.rstrip('.')) + r'(?:\.[A-Za-z0-9_]+|\.\*)*')
    for t in texts:
        for tok in pat.findall(t):
            parts = tok.split('.')
            if parts[-1] == '*':
                pk = '.'.join(parts[:-1]); got |= {c for c in cls if c.rsplit('.', 1)[0] == pk and '$' not in c}; continue
            for k in range(len(parts), 0, -1):
                if '.'.join(parts[:k]) in cls: got.add('.'.join(parts[:k])); break
    # the world's modules that depend on the library name its classes too (A3 compiles them against its cut): their pinned
    # sources jars' texts (log4j-core on commons-lang3, the user's dependency of 2026-12-05: DatePatternConverter's import of
    # time.FastDateFormat, FastDatePrinter's of time.DatePrinter, which no JDK run loads; without them A3's cut of log4j-core left
    # DatePatternConverter and RollingFileAppender out, G2's round 2, plan/G2.md section 12)
    for dc in DEPENDENTS.get(name, []):
        g, a, v = dc.split(':')
        with zipfile.ZipFile(os.path.join(args['deps'], g.replace('.', '/'), a, v, '%s-%s-sources.jar' % (a, v))) as z:
            for e in z.namelist():
                if not e.endswith('.java'): continue
                for tok in pat.findall(z.read(e).decode('utf-8', 'replace')):
                    parts = tok.split('.')
                    if parts[-1] == '*':
                        pk = '.'.join(parts[:-1]); got |= {c for c in cls if c.rsplit('.', 1)[0] == pk and '$' not in c}; continue
                    for k in range(len(parts), 0, -1):
                        if '.'.join(parts[:k]) in cls: got.add('.'.join(parts[:k])); break
    named[name] = got
loaded = set()
for ld in re.findall(r':loaded \[([^\]]*)\]', open(args['closure'], encoding='utf-8').read()):
    loaded |= set(re.findall(r'"([^"]+)"', ld))
out = [';; Made by bin/libs-g2 from ref/junit-closure-g2-jdk26.edn (the classes the JDK loaded in the 140 runs of R2) and pin/maven.edn:',
       ';; the libraries the G2 program holds as binary jars outside the world (Generic\'s :artifacts) and the runs load classes of, as',
       ';; modules of sources cut by A3 from those classes (:roots: the outermost class of each loaded one). NOT WIRED into plan/tests-g2.edn:',
       ';; to use them, add "libs/modules.edn" to :add-module-files and, in :replace "Generic", the three coordinates to :remove-artifacts and',
       ';; the module names to :add-deps (plan/G2.md §11.4). Not to be edited: change bin/libs-g2.py and run bin/libs-g2.', '[']
for name, coord, pre in LIBS:
    roots = sorted({n.split('$')[0] for n in loaded if n.startswith(pre) and '/' not in n} | named[name])
    assert roots, name
    out.append(' {:name "%s" :artifact "%s"' % (name, coord))
    if name in PATCHES: out.append('  :patches [%s]' % ' '.join('"%s"' % x for x in PATCHES[name]))
    out.append('  :closure {:roots [%s]}}' % ('\n                    '.join('"%s"' % r for r in roots)).replace('[', '[', 1))
    print('libs-g2: %s: %d loaded classes, %d named by Ghidra -> %d roots' % (name, sum(1 for n in loaded if n.startswith(pre)), len(named[name]), len(roots)), file=sys.stderr)
out.append(']')
open(args['out'], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
