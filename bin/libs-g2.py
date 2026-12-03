#!/usr/bin/env python3
# bin/libs-g2.py: see bin/libs-g2. Writes plan/libs/modules.edn: one module a library, :closure :roots the outermost classes
# the JDK's runs loaded (ref/junit-closure-g2-jdk26.edn's union over the 140 runs), sorted; nothing else is decided here.
import re, sys
args = dict(a.split('=', 1) for a in sys.argv[1:])
LIBS = [  # (module name, coordinate, package prefix) in the order the plan reads them; none depends on another
    ('commons-lang3', 'org.apache.commons:commons-lang3:3.20.0', 'org.apache.commons.lang3.'),
    ('commons-collections4', 'org.apache.commons:commons-collections4:4.6.0', 'org.apache.commons.collections4.'),
    ('commons-io', 'commons-io:commons-io:2.19.0', 'org.apache.commons.io.'),
]
# jdom2 is left out: the JDK's runs load one class of it (the interface XMLReaderJDOMFactory), and a cut of it fails: its files
# reach XPathFactory, JaxenXPathFactory and so org.jaxen (jaxen:jaxen:1.2.0, optional in jdom2's POM, not pinned), which takes
# JDOMConstants, Element and Namespace out in turn (A3's report, 2026-12-03). It stays a binary jar outside the world (A8b).
pin = open(args['pin'], encoding='utf-8').read()
for _, c, _ in LIBS:
    assert '{:coord "%s"' % c in pin, 'not pinned: ' + c
loaded = set()
for ld in re.findall(r':loaded \[([^\]]*)\]', open(args['closure'], encoding='utf-8').read()):
    loaded |= set(re.findall(r'"([^"]+)"', ld))
out = [';; Made by bin/libs-g2 from ref/junit-closure-g2-jdk26.edn (the classes the JDK loaded in the 140 runs of R2) and pin/maven.edn:',
       ';; the libraries the G2 program holds as binary jars outside the world (Generic\'s :artifacts) and the runs load classes of, as',
       ';; modules of sources cut by A3 from those classes (:roots: the outermost class of each loaded one). NOT WIRED into plan/tests-g2.edn:',
       ';; to use them, add "libs/modules.edn" to :add-module-files and, in :replace "Generic", the three coordinates to :remove-artifacts and',
       ';; the module names to :add-deps (plan/G2.md §11.4). Not to be edited: change bin/libs-g2.py and run bin/libs-g2.', '[']
for name, coord, pre in LIBS:
    roots = sorted({n.split('$')[0] for n in loaded if n.startswith(pre) and '/' not in n})
    assert roots, name
    out.append(' {:name "%s" :artifact "%s"' % (name, coord))
    out.append('  :closure {:roots [%s]}}' % ('\n                    '.join('"%s"' % r for r in roots)).replace('[', '[', 1))
    print('libs-g2: %s: %d loaded classes -> %d roots' % (name, sum(1 for n in loaded if n.startswith(pre)), len(roots)), file=sys.stderr)
out.append(']')
open(args['out'], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
