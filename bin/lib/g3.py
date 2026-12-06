#!/usr/bin/env python3
# bin/lib/g3.py: G3's light helpers (plan/G3.md), run by bin/ref-g3 and bin/run-g3 with python3 -I. Nothing here runs Ghidra.
#   verify-classes REF W [SET...]   the class files of ref/classes-jdk26.edn's ten main modules (and SETs) found in
#                                   W/classes/MODULE with their recorded SHA-256 (the reference's compile, reused): "N of N"
#   plan-merge BASE ADD OUT TREE RUN    bin/run-g3 plan: plan/softwaremodeling.edn with plan/g3.edn's additions
#   tests-merge BASE ADD TESTS OUT TREE TMP  bin/test-g3 plan: G3's program with plan/tests-g3.edn's (see tests_merge)
#   mutate MANIFEST CORPUS OUT ARCH each object of the architecture with its first code byte's low bit flipped (a seeded
#                                   mutant of the input) into OUT/NAME.o; prints the count
#   decode3 EXPORTS AX4C MANIFEST OUT  the three-way decode check's JDK side: Ghidra's x86-64 exports against AX4c's
#                                   listings, instruction boundaries (section, offset, length, bytes) as the judge, the
#                                   mnemonics compared beside it (not judged); OUT the EDN
#   closure LOAD INIT OUT TAG       the run's class closure from -Xlog:class+load and class+init, by source; OUT the EDN
#   record W PIN OUT ...            ref/disasm-jdk26.edn from the work tree W (see bin/ref-g3)
#   judge REF RESULTS-DIR [OUT]     an export directory (ARCH/NAME.export) against ref/disasm-jdk26.edn: each file :pass
#                                   (its export's SHA-256 the reference's) or :differs with its first differing line;
#                                   prints the rows and the counts; exit 1 on any non-pass unless classed (--classes FILE)
#   control-crossed REF RESULTS-DIR the judge's negative control: each export judged against the next file's reference row
#                                   (same architecture) must fail; exit 1 if any passes
import sys, os, re, hashlib, collections, json

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def q(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

def manifest(p):
    rows = []
    for l in open(p):
        a, k, n, b, s, src, mc = l.rstrip('\n').split('\t')
        rows.append({'arch': a, 'kind': k, 'name': n, 'bytes': int(b), 'sha256': s, 'source': src, 'llvm-mc': mc})
    return rows

def fname(r): return r['name'] + ('.o' if r['kind'] == 'obj' else '')

# ------------------------------------------------------------------------------------------------ verify-classes
def verify_classes(ref, w, *extra):
    t = open(ref).read()
    # EXTRA: more sets of the record held too (bin/ref-g3 junit: SoftwareModeling.test and SoftwareModeling.test-slow)
    mods = ['Utility', 'Generic', 'DB', 'Gui', 'Help', 'Docking', 'FileSystem', 'Project', 'Graph', 'SoftwareModeling'] + list(extra)
    ok = n = 0; bad = []
    for m in re.finditer(r'\{:set "([^"]+)".*?:class-files\s*\[(.*?)\]\s*\}', t, re.S):
        s = m.group(1)
        if s not in mods: continue
        for p, h in re.findall(r'\{:path "([^"]+)" :sha256 "([0-9a-f]+)"\}', m.group(2)):
            n += 1
            f = os.path.join(w, 'classes', s, p)
            if os.path.exists(f) and sha(f) == h: ok += 1
            elif len(bad) < 5: bad.append(s + '/' + p)
    print(f'{ok} of {n}' + ('' if ok == n else ' (differ: ' + ' '.join(bad) + ')'))
    return 0 if ok == n and n > 0 else 1

# ------------------------------------------------------------------------------------------------ ELF
def u(b, o, n): return int.from_bytes(b[o:o + n], 'little')
def code_sections(b):
    shoff, shent, shnum, shstr = u(b, 0x28, 8), u(b, 0x3a, 2), u(b, 0x3c, 2), u(b, 0x3e, 2)
    stroff = u(b, shoff + shstr * shent + 0x18, 8)
    out = []
    for i in range(shnum):
        h = shoff + i * shent
        typ, flags, addr, off, size = u(b, h + 4, 4), u(b, h + 8, 8), u(b, h + 0x10, 8), u(b, h + 0x18, 8), u(b, h + 0x20, 8)
        if typ == 1 and flags & 4 and size:
            nm = b[stroff + u(b, h, 4):].split(b'\0', 1)[0].decode('latin-1')
            out.append((i, nm, addr, off, size))
    return out

def mutate(man, corpus, out, arch):
    os.makedirs(out, exist_ok=True); n = 0
    for r in manifest(man):
        if r['arch'] != arch or r['kind'] != 'obj': continue
        b = bytearray(open(os.path.join(corpus, arch, 'obj', fname(r)), 'rb').read())
        cs = code_sections(bytes(b))
        if not cs: continue
        b[cs[0][3]] ^= 1
        open(os.path.join(out, fname(r)), 'wb').write(bytes(b)); n += 1
    print(n)

# ------------------------------------------------------------------------------------------------ exports
KV = re.compile(r':([a-z-]+) ("(?:[^"\\]|\\.)*"|\[[^\]]*\]|[^ }]+)')
def parse_line(l):
    d = {}
    for k, v in KV.findall(l):
        if v.startswith('"'): v = v[1:-1].replace('\\"', '"').replace('\\\\', '\\')
        d[k] = v
    return d

def read_export(p):
    """the export's records: sections with their instructions and bad records in order"""
    secs = []; cur = None
    for l in open(p, encoding='utf-8'):
        if l.startswith('{:section '):
            d = parse_line(l); cur = {'name': d['section'], 'addr': int(d['addr'], 16), 'items': []}; secs.append(cur)
        elif l.startswith('{:at '):
            d = parse_line(l); cur['items'].append(('i', int(d['at'], 16) - cur['addr'], int(d['len']), d['bytes'], d['insn']))
        elif l.startswith('{:bad '):
            d = parse_line(l); cur['items'].append(('b', int(d['bad'], 16) - cur['addr'], int(d['len']), d['bytes'], '<bad ' + d['error'] + '>'))
    return secs

def read_ax4c(p):
    secs = collections.OrderedDict()
    for l in open(p, encoding='utf-8'):
        s, off, size, hx, text = l.rstrip('\n').split('\t', 4)
        secs.setdefault(s, []).append(('b' if text == '<invalid>' else 'i', int(off, 16), int(size), hx, text.strip()))
    return secs

ALIAS = {'movabs': 'mov', 'jc': 'jb', 'jnc': 'jae', 'jz': 'je', 'jnz': 'jne', 'cmovc': 'cmovb', 'cmovnc': 'cmovae', 'cmovz': 'cmove',
         'cmovnz': 'cmovne', 'setc': 'setb', 'setnc': 'setae', 'setz': 'sete', 'setnz': 'setne', 'movsd_a': 'movsl',
         'cwde': 'cwtl', 'cdqe': 'cltq', 'cdq': 'cltd', 'cqo': 'cqto', 'movsx': 'movs', 'movzx': 'movz', 'movsxd': 'movslq',
         'iretq': 'iretq', 'fucomip': 'fucompi', 'fcomip': 'fcompi'}
PREFIXES = ('rep', 'repe', 'repne', 'repz', 'repnz', 'lock', 'notrack', 'data16', 'addr32', 'bnd', 'xacquire', 'xrelease')
def g_mn(t):
    m = t.split(' ', 1)[0].lower()
    m = m.split('.')[0]                              # MOVSQ.REP, ... the prefix as Ghidra suffixes it
    return ALIAS.get(m, m)
def l_mn(t):
    ws = t.split()
    while ws and ws[0] in PREFIXES: ws = ws[1:]
    return ws[0] if ws else ''
def mn_agree(g, l):
    if g == l: return True
    if l[:-1] == g and l[-1] in 'bwlq': return True   # AT&T's size suffix
    if g.startswith('f') and l.startswith('f'): return l.rstrip('lsq') == g.rstrip('lsq') or l[:-1] == g
    if g.startswith(('movs', 'movz')) and l.startswith(('movs', 'movz')): return g[:4] == l[:4]
    return False

SYNTAX_RULES = [  # mnemonic pairs that name the same instruction in the two syntaxes: (ghidra, llvm, reason)
    ('mov', 'movabsq', 'AT&T names a MOV with a 64-bit immediate or moffs movabs'),
    ('fsubr', 'fsub', "AT&T's fsub/fsubr swap for a st(i) destination (the SysV assembler's historical reversal, kept by GNU as and LLVM)"),
    ('fsub', 'fsubr', "AT&T's fsub/fsubr swap"), ('fsubp', 'fsubrp', "AT&T's fsubp/fsubrp swap"), ('fsubrp', 'fsubp', "AT&T's fsubp/fsubrp swap"),
    ('fdivr', 'fdiv', "AT&T's fdiv/fdivr swap"), ('fdiv', 'fdivr', "AT&T's fdiv/fdivr swap"), ('fdivp', 'fdivrp', "AT&T's fdivp/fdivrp swap"),
    ('fdivrp', 'fdivp', "AT&T's fdivp/fdivrp swap")]
CLASSES = {  # the disagreements' root causes, each with its rule (decode3_class)
    ':apx-not-in-ghidra': "Ghidra 12.2's x86 SLEIGH has no APX (the REX2 prefix 0xd5, EVEX map 4's promoted and NDD/NF forms); "
                          "AX4c (LLVM 23.1.5) decodes them: Ghidra's sweep meets a bad byte and resynchronizes elsewhere",
    ':fwait-merged': "Ghidra's FSTCW/FSTSW/FSTENV/FSAVE/FCLEX/FINIT constructors take the FWAIT byte 0x9b as part of the "
                     "instruction; LLVM decodes 0x9b as its own `wait` and the FN* form after it",
    ':both-invalid': 'not a disagreement: both decoders refuse the same byte',
}
def is_apx(hx):
    return hx.startswith('d5') or (hx.startswith('62') and len(hx) >= 4 and int(hx[2:4], 16) & 7 == 4)
def covering(items, off):
    for it in items:
        if it[1] <= off < it[1] + it[2]: return it
    return None
def decode3_class(kind, s, off, gi_list, ai_list):
    a = covering(ai_list, off); g = covering(gi_list, off)
    if (a and is_apx(a[3])) or (kind == 'ghidra-only-start' and a and any(is_apx(x[3]) for x in ai_list if x[1] < off <= x[1] + x[2] + 15)):
        return ':apx-not-in-ghidra'
    if g and covering(ai_list, g[1]) and is_apx(covering(ai_list, g[1])[3]):
        return ':apx-not-in-ghidra'  # a Ghidra instruction that starts inside an APX one (the sweep's resynchronization)
    if g and g[3].startswith('9b') and g[2] > 1:
        w = [x for x in ai_list if x[1] == g[1]]
        if w and w[0][4] == 'wait': return ':fwait-merged'
    return None

def decode3(exports, ax4c, man, out):
    rows = []; tot = collections.Counter(); pairs = collections.Counter(); rule_pairs = collections.Counter(); classed = collections.Counter()
    unclassed = []
    for r in manifest(man):
        if r['arch'] != 'amd64': continue
        n = fname(r)
        g = read_export(os.path.join(exports, n + '.export'))
        a = read_ax4c(os.path.join(ax4c, (n if r['kind'] == 'obj' else n + '.exe') + '.tsv'))
        c = collections.Counter(); first = None; fcls = collections.Counter()
        gs = {s['name']: s['items'] for s in g}
        for s in sorted(set(gs) | set(a)):
            gl, al = gs.get(s, []), a.get(s, [])
            gi = {x[1]: x for x in gl}; ai = {x[1]: x for x in al}
            for off in sorted(set(gi) | set(ai)):
                x, y = gi.get(off), ai.get(off); kind = None
                if x and y and x[2] == y[2] and x[3] == y[3]:
                    if x[0] == 'b' and y[0] == 'b': c['both-invalid'] += 1
                    elif x[0] == 'b': kind = 'ghidra-only-invalid'
                    elif y[0] == 'b': kind = 'ax4c-only-invalid'
                    else:
                        c['equal'] += 1
                        gm, lm = g_mn(x[4]), l_mn(y[4])
                        if mn_agree(gm, lm): c['mnemonic-agrees'] += 1
                        else:
                            rule = [z for z in SYNTAX_RULES if z[0] == gm and z[1] == lm]
                            if rule: c['mnemonic-by-syntax-rule'] += 1; rule_pairs[(gm, lm)] += 1
                            else: pairs[(gm, lm)] += 1
                elif x and y: kind = 'length-differs'
                elif x: kind = 'ghidra-only-start'
                else: kind = 'ax4c-only-start'
                if kind:
                    c[kind] += 1
                    k = decode3_class(kind, s, off, gl, al)
                    if k: fcls[k] += 1
                    else: unclassed.append((r['name'], s, hex(off)))
                    first = first or [s, hex(off), (x[3] if x else '') + '/' + (y[3] if y else ''), x[4] if x else '', y[4] if y else '']
        tot.update(c); classed.update(fcls)
        rows.append((r['kind'], r['name'], c, first, fcls))
    judged = sum(tot[k] for k in ('equal', 'both-invalid', 'ghidra-only-invalid', 'ax4c-only-invalid', 'length-differs', 'ghidra-only-start', 'ax4c-only-start'))
    agree = tot['equal'] + tot['both-invalid']
    # the negative control: each file's export against the next file's AX4c listing (crossed pairs) must disagree somewhere
    am = [r for r in manifest(man) if r['arch'] == 'amd64']; cross_fail = 0
    for i, r in enumerate(am):
        r2 = am[(i + 1) % len(am)]
        g = read_export(os.path.join(exports, fname(r) + '.export'))
        a = read_ax4c(os.path.join(ax4c, (fname(r2) if r2['kind'] == 'obj' else fname(r2) + '.exe') + '.tsv'))
        gk = {(s['name'], x[1], x[2], x[3]) for s in g for x in s['items']}
        ak = {(s, x[1], x[2], x[3]) for s, xs in a.items() for x in xs}
        if gk != ak: cross_fail += 1
    with open(out, 'w') as f:
        f.write(';; G3\'s three-way decode check, its JDK side (plan/G3.md §4.3; the case study §3.4): Ghidra 12.2\'s x86:LE:64:default on\n')
        f.write(';; the JDK (ref/disasm-jdk26.edn\'s exports) against AX4c, Arbace\'s own decoder (LLVM 23.1.5\'s X86 disassembler rebuilt\n')
        f.write(';; from the table; bin/g3-corpus\'s ax4c/ listings), over the amd64 corpus (pin/g3-corpus.edn): each code section swept\n')
        f.write(';; linearly by both from its first byte. The judge: the instruction boundaries (section, offset, length, bytes) equal,\n')
        f.write(';; an invalid encoding on both sides agreeing; every disagreement in a class of :classes by its rule (bin/lib/g3.py\n')
        f.write(';; decode3_class), none unclassed. The mnemonics are compared beside it (Ghidra\'s Intel-like names against LLVM\'s AT&T\n')
        f.write(';; ones, prefixes, size suffixes and aliases normalized; the syntaxes\' known renamings counted apart): reported, not\n')
        f.write(';; judged. The third side, Ghidra on Arbace, is held to the JDK\'s exports byte for byte (bin/run-g3 judge), so it meets\n')
        f.write(';; AX4c exactly where the JDK does. Written by bin/ref-g3 decode3. Read with the Clojure reader.\n')
        f.write('{:language "x86:LE:64:default" :decoder "AX4c (Arbace arbace.asm.amd64.decode)"\n')
        f.write(f' :positions {judged} :agree {agree} :disagree {judged - agree} :classed {sum(classed.values())} :unclassed {len(unclassed)}\n')
        f.write(' :counts {' + ' '.join(f':{k} {tot[k]}' for k in sorted(tot)) + '}\n')
        f.write(f' :control-crossed {{:pairs {len(am)} :disagree {cross_fail}}}\n')
        f.write(' :classes {' + '\n           '.join(f'{k} {{:positions {classed[k]} :why {q(v)}}}' for k, v in CLASSES.items() if k != ':both-invalid') + '}\n')
        f.write(f' :mnemonics {{:compared {tot["equal"]} :agree {tot["mnemonic-agrees"]} :by-syntax-rule {tot["mnemonic-by-syntax-rule"]} '
                f':differ {tot["equal"] - tot["mnemonic-agrees"] - tot["mnemonic-by-syntax-rule"]}}}\n')
        f.write(' :mnemonic-syntax-rules [' + ' '.join(f'[{q(a)} {q(b)} {n}]' for (a, b), n in sorted(rule_pairs.items())) + ']\n')
        f.write(' :mnemonic-pairs-differing [' + ' '.join(f'[{q(a)} {q(b)} {n}]' for (a, b), n in pairs.most_common()) + ']\n')
        f.write(' :unclassed-positions [' + ' '.join('[' + ' '.join(q(v) for v in u) + ']' for u in unclassed) + ']\n')
        f.write(' :files\n [')
        for i, (k, n, c, first, fcls) in enumerate(rows):
            f.write(('' if i == 0 else '\n  ') + f'{{:file {q(k + "/" + n)} ' + ' '.join(f':{x} {c[x]}' for x in sorted(c)) +
                    ('' if not fcls else ' :classes {' + ' '.join(f'{x} {v}' for x, v in sorted(fcls.items())) + '}') +
                    ('' if not first else ' :first-disagreement [' + ' '.join(q(str(v)) for v in first) + ']') + '}')
        f.write(']}\n')
    print(f'decode3: {judged} positions, {agree} agree, {judged - agree} disagree ({sum(classed.values())} classed, {len(unclassed)} unclassed); '
          f'mnemonics {tot["mnemonic-agrees"]} + {tot["mnemonic-by-syntax-rule"]} by rule of {tot["equal"]}')
    print(f'decode3 control: {cross_fail} of {len(am)} crossed pairs disagree')
    return 1 if unclassed or cross_fail != len(am) else 0

# ------------------------------------------------------------------------------------------------ closure
SRC = re.compile(r'\] (\S+) source: (.*)$')
def source_of(s):
    m = re.search(r'/work/[^/]+/classes/([^/]+)/', s)
    if m: return 'ghidra:' + m.group(1)
    m = re.search(r'/([^/]+)\.jar', s)
    if m: return 'jar:' + m.group(1)
    if s.startswith('jrt:/'): return 'jdk:' + s[5:].split()[0]
    if s.startswith('shared objects file'): return 'jdk:cds'
    if '/launcher' in s: return 'launcher'
    if s == '__JVM_LookupDefineClass__' or ('/' not in s and ':' not in s): return 'jdk:hidden'   # lambda forms, lambdas' classes
    return 'other'

def closure(load, init, out, tag):
    loaded = collections.OrderedDict()
    for l in open(load):
        m = SRC.search(l.rstrip('\n'))
        if m: loaded.setdefault(m.group(1), source_of(m.group(2)))
    inits = set(); clinit = set()
    for l in open(init):
        m2 = re.search(r"class,init\]\s+\d+\s+Initializing '([^']+)'(\(no method\))?", l)
        if m2:
            inits.add(m2.group(1).replace('/', '.'))
            if not m2.group(2): clinit.add(m2.group(1).replace('/', '.'))
    by = collections.Counter(loaded.values())
    ghidra = sorted(c for c, s in loaded.items() if s.startswith('ghidra:'))
    gmods = collections.Counter(loaded[c] for c in ghidra)
    marks = {'application-init': 'ghidra.framework.Application', 'dev-layout': 'ghidra.GhidraApplicationLayout',
             'log4j-xml-config': 'org.apache.logging.log4j.core.config.xml.XmlConfiguration',
             'relax-ng-validation': 'com.sun.msv.verifier.jarv.TheFactoryImpl',
             'threaded-xml-pull-parser': 'ghidra.xml.ThreadedXmlPullParserImpl', 'sax': 'javax.xml.parsers.SAXParserFactory',
             'dom': 'javax.xml.parsers.DocumentBuilderFactory', 'class-searcher-loaded': 'ghidra.util.classfinder.ClassSearcher',
             'sla-inflater': 'java.util.zip.InflaterInputStream', 'file-lock': 'sun.nio.ch.FileLockImpl',
             'process-handle': 'java.lang.ProcessHandleImpl', 'sleigh-compile': 'ghidra.pcodeCPort.slgh_compile.SleighCompile',
             'sleigh-preprocessor': 'ghidra.sleigh.grammar.SleighPreprocessor', 'antlr-runtime': 'org.antlr.runtime.ANTLRStringStream',
             'compiler-spec': 'ghidra.program.model.lang.BasicCompilerSpec', 'thread-pool': 'generic.concurrent.GThreadPool',
             'service-loader': 'java.util.ServiceLoader', 'program-database': 'ghidra.program.database.ProgramDB',
             'java-desktop': 'java.awt.Color', 'swing': 'javax.swing.JComponent', 'disassembler': 'ghidra.program.disassemble.Disassembler',
             'pseudo-instruction': 'ghidra.app.util.PseudoInstruction', 'jdom2': 'org.jdom2.Element'}
    with open(out, 'w') as f:
        f.write(f';; G3\'s run-time closure on the JDK ({tag}): the classes the reference\'s run loaded (-Xlog:class+load), by source, and\n')
        f.write(';; those whose initializer ran (-Xlog:class+init); :marks, the presence of the classes that witness each run-time need.\n')
        f.write(';; Written by bin/ref-g3 export. Read with the Clojure reader.\n')
        f.write(f'{{:run {q(tag)} :loaded {len(loaded)} :initialized {len(inits)} :clinit-run {len(clinit)}\n')
        f.write(f' :ghidra-initialized {sum(1 for c in ghidra if c in inits)} :ghidra-clinit-run {sum(1 for c in ghidra if c in clinit)}\n')
        f.write(' :by-source {' + ' '.join(f'{q(k)} {v}' for k, v in sorted(by.items())) + '}\n')
        f.write(' :ghidra-by-module {' + ' '.join(f'{q(k[7:])} {v}' for k, v in sorted(gmods.items())) + '}\n')
        f.write(' :marks {' + ' '.join(f':{k} {"true" if c in loaded else "false"}' for k, c in marks.items()) + '}\n')
        f.write(' :ghidra-classes\n [' + '\n  '.join(q(c) for c in ghidra) + ']}\n')
    print(f'closure {tag}: {len(loaded)} loaded, {len(ghidra)} Ghidra, {len(inits)} initialized')

# ------------------------------------------------------------------------------------------------ the judge
def ref_rows(ref):
    rows = collections.OrderedDict()
    for m in re.finditer(r'\{:file "([^"]+)" :export-sha256 "([0-9a-f]+)"', open(ref).read()):
        rows[m.group(1)] = m.group(2)
    return rows

def first_diff(a, b):
    try:
        la = open(a, encoding='utf-8').read().splitlines(); lb = open(b, encoding='utf-8').read().splitlines()
    except OSError: return 'missing'
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y: return f'line {i + 1}: {x[:120]}'
    return f'lines {len(la)} against {len(lb)}'

def judge(ref, res, refdir=None, classes=None):
    rows = ref_rows(ref); cls = {}
    if classes and os.path.exists(classes):
        for m in re.finditer(r'\{:file "([^"]+)" :class (:[\w-]+)', open(classes).read()): cls[m.group(1)] = m.group(2)
    n = collections.Counter(); bad = 0
    for k, h in rows.items():
        arch, name = k.split('/', 1)
        p = os.path.join(res, arch, name + '.export')
        if not os.path.exists(p): r = ':missing'; d = ''
        elif sha(p) == h: r = ':pass'; d = ''
        else:
            r = ':differs'; d = first_diff(os.path.join(refdir, arch, name + '.export'), p) if refdir else ''
        if r != ':pass' and k in cls: r = cls[k]
        elif r != ':pass': bad += 1
        n[r] += 1
        print(f'[{q(k)} {r} {q(d)}]')
    print(';; ' + ' '.join(f'{k} {v}' for k, v in sorted(n.items())) + f' of {len(rows)}')
    return 1 if bad else 0

def judge_record(ref, rec, classes=None):
    """The judge over the committed record alone (no outputs, no build): each reference row's export digest against the
    record's (results/disasm-go.edn, bin/run-g3 run's); then its two controls over the record: each file held to the next
    file's reference must fail (crossed pairs), and the first row held to a changed digest must fail (tampered)."""
    rows = ref_rows(ref); got = ref_rows(rec); cls = {}
    if classes and os.path.exists(classes):
        for m in re.finditer(r'\{:file "([^"]+)" :class (:[\w-]+)', open(classes).read()): cls[m.group(1)] = m.group(2)
    n = collections.Counter(); bad = 0
    for k, h in rows.items():
        r = ':pass' if got.get(k) == h else (':missing' if k not in got else ':differs')
        if r != ':pass' and k in cls: r = cls[k]
        elif r != ':pass': bad += 1
        n[r] += 1
    extra = [k for k in got if k not in rows]
    bad += len(extra)
    print(f'run-g3 judge-record: {n[":pass"]} of {len(rows)} exports equal to the JDK\'s byte for byte (by the record\'s '
          f'digests); ' + ', '.join(f'{v} {k[1:]}' for k, v in sorted(n.items()) if k != ':pass') + (', ' if len(n) > 1 else '')
          + f'{len(extra)} extra')
    by = collections.defaultdict(list)
    for k, h in rows.items(): by[k.split('/', 1)[0]].append((k, h))
    crossed = sum(1 for rs in by.values() for i, (k, h) in enumerate(rs) if got.get(k) == rs[(i + 1) % len(rs)][1] and k != rs[(i + 1) % len(rs)][0])
    total = sum(len(rs) for rs in by.values())
    print(f'run-g3 judge-record: control-crossed: {total - crossed} of {total} fail as they must')
    k = sorted(rows)[0]; tampered = ('0' if rows[k][0] != '0' else '1') + rows[k][1:]
    tok = got.get(k) != tampered
    print(f'run-g3 judge-record: control-tampered: {k} held to a changed digest {"fails, as it must" if tok else "PASSED: the judge is broken"}')
    return 1 if bad or crossed or not tok else 0

def control_crossed(ref, res):
    rows = list(ref_rows(ref).items()); passed = 0; n = 0
    by = collections.defaultdict(list)
    for k, h in rows: by[k.split('/', 1)[0]].append((k, h))
    for arch, rs in by.items():
        for i, (k, h) in enumerate(rs):
            k2, h2 = rs[(i + 1) % len(rs)]
            p = os.path.join(res, arch, k.split('/', 1)[1] + '.export')
            n += 1
            if os.path.exists(p) and sha(p) == h2: passed += 1; print(f'control: {k} judged against {k2} passed')
    print(f'control-crossed: {n - passed} of {n} fail as they must')
    return 1 if passed else 0

def control_tampered(ref, res):
    """The judge's own negative control: the reference with its first row's digest changed must not judge :pass there."""
    rows = ref_rows(ref); k = sorted(rows)[0]
    arch, name = k.split('/', 1)
    p = os.path.join(res, arch, name + '.export')
    got = sha(p) if os.path.exists(p) else None
    tampered = ('0' if rows[k][0] != '0' else '1') + rows[k][1:]
    ok = got != tampered
    print(f'control-tampered: {k} held to a changed digest {"fails, as it must" if ok else "PASSED: the judge is broken"}')
    return 0 if ok else 1

# ---------------------------------------------------------------- plan-merge: plan/softwaremodeling.edn + plan/g3.edn -> program.edn
_tok = re.compile(r'\s+|,|;[^\n]*|"(?:\\.|[^"\\])*"|[{}\[\]()]|[^\s,{}\[\]()";]+')
def _read(text):
    ts = [t for t in _tok.findall(text) if t.strip() and t != ',' and not t.startswith(';')]
    pos = 0
    def form():
        nonlocal pos
        t = ts[pos]; pos += 1
        if t == '{':
            m = {}
            while ts[pos] != '}':
                k = form(); m[k] = form()
            pos += 1; return m
        if t == '[':
            v = []
            while ts[pos] != ']': v.append(form())
            pos += 1; return v
        if t.startswith('"'): return ('str', bytes(t[1:-1], 'utf-8').decode('unicode_escape'))
        return ('sym', t)
    return form()
def _write(x, ind=0):
    if isinstance(x, dict):
        return '{' + ('\n' + ' ' * (ind + 1)).join(_write(k) + ' ' + _write(v, ind + 1) for k, v in x.items()) + '}'
    if isinstance(x, list):
        return '[' + ('\n' + ' ' * (ind + 1)).join(_write(v, ind + 1) for v in x) + ']'
    if x[0] == 'str': return '"' + x[1].replace('\\', '\\\\').replace('"', '\\"') + '"'
    return x[1]
def merged(base, add, tree=None, run=None):
    """plan/softwaremodeling.edn with plan/g3.edn's additions, as a form (plan_merge writes it; tests_merge adds the tests')"""
    K = lambda k: ('sym', ':' + k)
    b = _read(open(base).read()); a = _read(open(add).read())
    # the path properties absolute as the reference's (bin/ref-g3's -Duser.home and -Djava.io.tmpdir; Ghidra's
    # ApplicationUtilities refuses a relative java.io.tmpdir: G1's round 2, G3's first run 2026-12-05): $run the run's
    # working directory (RUN, absolute: bin/run-g3 plan's WORK/tmp, where bin/run-g3 run starts each language's process)
    props = a[K('properties')]
    if any(isinstance(v, tuple) and v[0] == 'str' and '$run' in v[1] for v in props.values()) and not run:
        sys.exit('plan-merge: :properties need RUN')
    props = {k: (('str', v[1].replace('$run', run)) if isinstance(v, tuple) and v[0] == 'str' else v) for k, v in props.items()}
    o = {K('name'): a[K('name')], K('main-class'): a[K('main-class')], K('properties'): props}
    j = b[K('java')]; mods = j[K('modules')]
    for name, rep in a.get(K('replace'), {}).items():
        md = next(m for m in mods if m[K('name')] == name)
        rm = {x[1] for x in rep.get(K('remove-artifacts'), [])}
        md[K('artifacts')] = [x for x in md.get(K('artifacts'), []) if x[1] not in rm]
        md[K('deps')] = md.get(K('deps'), []) + rep.get(K('add-deps'), [])
    j[K('modules')] = mods + a.get(K('add-modules'), [])
    if K('jdk-extra') in a: j[K('jdk-extra')] = a[K('jdk-extra')]
    if K('resource-shadow') in a: j[K('resource-shadow')] = a[K('resource-shadow')]
    # :locations (Arbace's module :location, ghidra-job4-1203): each named module's class-path entry as release mode's
    # class path names it, $tree the run's private tree (TREE, absolute: bin/run-g3 plan's WORK/tree/TOP)
    for name, loc in a.get(K('locations'), {}).items():
        md = next((m for m in j[K('modules')] if m[K('name')] == name), None)
        if md is None: sys.exit(f'plan-merge: :locations names no module {name[1]}')
        if '$tree' in loc[1] and not tree: sys.exit('plan-merge: :locations needs TREE')
        md[K('location')] = ('str', loc[1].replace('$tree', tree or ''))
    o[K('java')] = j
    return o, len(a.get(K('locations'), {}))

def plan_merge(base, add, out, tree=None, run=None):
    K = lambda k: ('sym', ':' + k)
    o, nloc = merged(base, add, tree, run)
    j = o[K('java')]
    open(out, 'w').write(';; Made by bin/run-g3 plan from plan/softwaremodeling.edn and plan/g3.edn: not to be edited.\n' + _write(o) + '\n')
    print(f'plan-merge: {out}: {len(j[K("modules")])} modules, {nloc} located')

def tests_merge(base, add, tests, out, tree, tmp):
    """G3's tests (plan/tests-g3.edn, bin/test-g3 plan): G3's program (merged) with the tests' :drop-modules taken out, their
    :replace applied, :add-modules appended, :locations set; :name, :main-class and :properties the tests' ($tree TREE, $tmp
    TMP, both absolute). Every module's :deps must name a module of the plan."""
    K = lambda k: ('sym', ':' + k)
    o, _ = merged(base, add, tree, tmp)
    t = _read(open(tests).read())
    j = o[K('java')]
    drop = {x[1] for x in t.get(K('drop-modules'), [])}
    j[K('modules')] = [m for m in j[K('modules')] if m[K('name')][1] not in drop]
    for name, rep in t.get(K('replace'), {}).items():
        md = next((m for m in j[K('modules')] if m[K('name')] == name), None)
        if md is None: sys.exit(f'tests-merge: :replace names no module {name[1]}')
        rm = {x[1] for x in rep.get(K('remove-artifacts'), [])}
        missing = rm - {x[1] for x in md.get(K('artifacts'), [])}
        if missing: sys.exit(f'tests-merge: {name[1]} has no artifacts {sorted(missing)}')
        md[K('artifacts')] = [x for x in md.get(K('artifacts'), []) if x[1] not in rm]
        md[K('deps')] = md.get(K('deps'), []) + rep.get(K('add-deps'), [])
    j[K('modules')] = j[K('modules')] + t.get(K('add-modules'), [])
    sub = lambda s: s.replace('$tree', tree).replace('$tmp', tmp)
    for name, loc in t.get(K('locations'), {}).items():
        md = next((m for m in j[K('modules')] if m[K('name')] == name), None)
        if md is None: sys.exit(f'tests-merge: :locations names no module {name[1]}')
        md[K('location')] = ('str', sub(loc[1]))
    names = [m[K('name')][1] for m in j[K('modules')]]
    if len(set(names)) != len(names): sys.exit(f'tests-merge: a module twice: {names}')
    for m in j[K('modules')]:
        bad = [d[1] for d in m.get(K('deps'), []) if d[1] not in names]
        if bad: sys.exit(f'tests-merge: {m[K("name")][1]} depends on modules not in the plan: {bad}')
    o[K('name')] = t[K('name')]; o[K('main-class')] = t[K('main-class')]
    o[K('properties')] = {k: (('str', sub(v[1])) if isinstance(v, tuple) and v[0] == 'str' else v) for k, v in t[K('properties')].items()}
    open(out, 'w').write(';; Made by bin/test-g3 plan from plan/softwaremodeling.edn, plan/g3.edn and plan/tests-g3.edn: not to be edited.\n'
                         + _write(o) + '\n')
    loc = sum(1 for m in j[K('modules')] if K('location') in m)
    print(f'tests-merge: {out}: {len(names)} modules, {loc} located: {" ".join(names)}')

if __name__ == '__main__':
    v, a = sys.argv[1], sys.argv[2:]
    if v == 'verify-classes': sys.exit(verify_classes(*a))
    if v == 'mutate': mutate(*a)
    elif v == 'decode3': sys.exit(decode3(*a))
    elif v == 'closure': closure(*a)
    elif v == 'judge':
        cl = None
        if '--classes' in a: i = a.index('--classes'); cl = a[i + 1]; a = a[:i] + a[i + 2:]
        sys.exit(judge(a[0], a[1], a[2] if len(a) > 2 else None, cl))
    elif v == 'judge-record':
        cl = None
        if '--classes' in a: i = a.index('--classes'); cl = a[i + 1]; a = a[:i] + a[i + 2:]
        sys.exit(judge_record(a[0], a[1], cl))
    elif v == 'control-crossed': sys.exit(control_crossed(*a))
    elif v == 'control-tampered': sys.exit(control_tampered(*a))
    elif v == 'plan-merge': plan_merge(*a)
    elif v == 'tests-merge': tests_merge(*a)
    else: sys.exit('g3.py: unknown verb ' + v)
