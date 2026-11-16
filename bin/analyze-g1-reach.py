#!/usr/bin/env python3
# bin/analyze-g1-reach.py REPORT CLOSURE: j2g --analyze-only's report.edn (bin/run-g1 analyze) against the JDK's runtime closure
# (ref/sleigh-closure-jdk26.edn): the failing classes, those the JDK loaded (what A7 would stub though the run reaches them)
# with their first failure, and the failing classes by cause and by package. Light; python3 -I.
import re, sys, collections
rep, ref = sys.argv[1], sys.argv[2]
t = open(rep).read()
fails = re.findall(r'\["([^"]+)" "((?:[^"\\]|\\.)*)"\]', t[t.index(':analysis-failures'):t.index(']]', t.index(':analysis-failures'))+2])
classes = collections.OrderedDict()
for c, m in fails: classes.setdefault(c, []).append(m)
r = open(ref).read()
lo = r[r.index(':loaded'):]
loaded = set(n.replace('.', '/') for n in re.findall(r'"([A-Za-z_$][\w$.]*)" "(?:cds|jrt|jar|dir|generated)', lo))
print('failure lines', len(fails), 'classes', len(classes), 'jdk-loaded classes (ref)', len(loaded))
reached = [c for c in classes if c in loaded]
print('failing classes the JDK loaded in SleighCompile runs:', len(reached))
for c in reached: print('  ', c, '|', classes[c][0][:200])
def cause(m):
    mm = re.search(r'\(the import ([\w.]+)\)', m) or re.search(r'Unknown (?:class|type): ([\w.$]+)', m) or re.search(r'of class ([\w.$]+)', m)
    if 'because' in m: return 'cascade'
    if mm:
        n = mm.group(1)
        parts = n.split('.')
        return '.'.join(parts[:2]) if len(parts) > 2 else n
    return 'other:' + m[:60]
cc = collections.Counter()
for c, ms in classes.items(): cc[cause(ms[0])] += 1
for k, v in cc.most_common(40): print(v, k)
pk = collections.Counter(c.split('/')[0] for c in classes)
print('by top package:', pk.most_common(15))
