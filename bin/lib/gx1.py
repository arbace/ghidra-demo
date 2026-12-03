#!/usr/bin/env python3
# bin/lib/gx1.py: GX1's proof (plan/G3.md §8), the classes javac compiles from the pinned sources (pin/msv-sources.edn) held to
# the binary jars Ghidra 12.2 pins (msv's xsdlib, isorelax and relaxngDatatype 20050913), class by class. The jars were made
# by a javac of 2001-2005 for target 1.1/1.2 (class files 45.3 and 46.0); the JDK's javac makes 52.0 at its oldest release
# (8), so no byte can match: each class is compared as data, after a reading of both class files by this file's own parser.
#
#   members   the class's access (ACC_SUPER aside), super class and interfaces in order; each field's name, descriptor,
#             access and ConstantValue; each method's name, descriptor, access and throws: all equal, with these
#             normalizations, each the work of the old compiler, never of the source:
#               - the synthetic members of class literals before Java 5 (a static method class$(String) and its static
#                 fields class$...), dropped;
#               - accessors' names (access$0 then, access$000 now): the numbers dropped;
#               - the Synthetic attribute of class files before 49 counted as ACC_SYNTHETIC;
#               - the synthetic fields of array class literals (array$B, array$Ljava$lang$Object), dropped as class$'s;
#               - the outer instance and captured locals (this$0, val$x): private final synthetic then, final synthetic now;
#               - the access-tag class of a private constructor ($1, empty): no flag then, ACC_SYNTHETIC now;
#               - an anonymous class's constructor: the old javac copied the super constructor's throws (JLS 2 15.9.5.1);
#               - the visibility bridges javac makes since 6 (ACC_BRIDGE | ACC_SYNTHETIC: a public subclass of a non-public
#                 class re-declares the public methods it inherits, JDK-6342411), dropped from the new side;
#               - an interface's <clinit> that only stores its own constants (the javac of target 1.1 stored each
#                 ConstantValue field again), dropped.
#   refs      each method's code as the multiset of what it names and loads: the members it invokes and accesses
#             (owner.name:descriptor), the classes it makes, casts to and tests, its constants (ldc's strings and numbers,
#             bipush and sipush): equal, with the old code's idioms read as the new code's:
#               - a class literal (the old getstatic class$X / ldc "X" / invokestatic class$ / putstatic) as ldc Class;
#               - string concatenation's StringBuffer (before 5) and StringBuilder (since) as one name;
#               - a member's owner: the class that declares it (the old javac named the declaring class, the new one the
#                 qualifying type, JLS 13.1), each owner resolved up the supers among the classes compared;
#               - accessors' numbers dropped, as above;
#               - the implicit null check (outer.new Inner(), a qualified super call): the old javac's getClass(), the new
#                 one's Objects.requireNonNull (javac 9, JDK-8074306), as one;
#               - an array's clone(): owner Object then, the array type now (JLS 10.7), as Object's;
#               - a finally block: the old javac's one subroutine (jsr/ret), the new one's copy on each exit: in a method
#                 the jar compiles with jsr, the references compared as a set, not a multiset;
#               - an outer instance's accessor (static access$N returning this$K, which the old javac made private): dropped,
#                 its calls read as the field;
#               - an access-tag class (the last parameter of a private constructor's accessor): masked;
#               - anonymous classes renamed by content: their binary names are the compiler's (JLS 13.1: $ and digits; the
#                 old javac numbered a top-level class's anonymous classes in one sequence, Outer$3, the new one each
#                 enclosing class's, Outer$2$1): matched by their members and code with every anonymous name masked;
#               - a call of Object's toString, hashCode, equals or getClass named by an owner outside the compared classes (the old
#                 javac named Object for an interface's receiver, the new one the receiver's type) as Object's;
#               - a call that resolved to another overload of a JDK class because the JDK of 2005 lacked it (the
#                 class's result :equal-api, the pair recorded: BigDecimal(int) is Java 5's, so 1.2's javac chose
#                 BigDecimal(double) for an int argument).
#   lines     each method's LineNumberTable as a set of source lines: recorded, a difference reported (the old javac also
#             numbered fewer lines: a method's lines are mostly a subset of the new javac's), not required; counted by method
#             as :same, :jar-subset, :jar-superset, :other
#
#   compare JAR-DIR SRC-DIR OUT.edn LABEL [--loaded FILE]  one map a class, then the counts; exit 1 on a class whose members or
#                                                          refs differ, or that only one side has, unless listed in
#                                                          :expected-absent (the classes whose sources need what no pin
#                                                          holds; --expected-absent PREFIX)
#   make-jars ARCHIVES REPO                    the three sources jars from the archives (bin/fetch-msv-sources)
#   member ARCHIVES ID NAME                    an archive's member to stdout
#   extract-member ARCHIVES ID NAME DEST       an archive's member to DEST
#   extract-tree ARCHIVES ID PREFIX DEST       msv's tarball's .java files under PREFIX into DEST
import sys, os, struct, collections, re

def u1(b, i): return b[i]
def u2(b, i): return struct.unpack_from('>H', b, i)[0]
def u4(b, i): return struct.unpack_from('>I', b, i)[0]

def parse(path):
    b = open(path, 'rb').read()
    assert u4(b, 0) == 0xCAFEBABE, path
    minor, major = u2(b, 4), u2(b, 6)
    n = u2(b, 8); cp = [None] * n; i = 10; k = 1
    while k < n:
        t = b[i]
        if t == 1: L = u2(b, i + 1); cp[k] = ('utf8', b[i + 3:i + 3 + L].decode('utf-8', 'replace')); i += 3 + L
        elif t == 3: cp[k] = ('int', struct.unpack_from('>i', b, i + 1)[0]); i += 5
        elif t == 4: cp[k] = ('float', b[i + 1:i + 5].hex()); i += 5
        elif t == 5: cp[k] = ('long', struct.unpack_from('>q', b, i + 1)[0]); i += 9; k += 1
        elif t == 6: cp[k] = ('double', b[i + 1:i + 9].hex()); i += 9; k += 1
        elif t in (7, 8, 16, 19, 20): cp[k] = ({7: 'class', 8: 'string', 16: 'mtype', 19: 'module', 20: 'package'}[t], u2(b, i + 1)); i += 3
        elif t in (9, 10, 11, 12, 17, 18): cp[k] = ({9: 'field', 10: 'method', 11: 'imethod', 12: 'nat', 17: 'dyn', 18: 'indy'}[t], u2(b, i + 1), u2(b, i + 3)); i += 5
        elif t == 15: cp[k] = ('mhandle', b[i + 1], u2(b, i + 2)); i += 4
        else: raise ValueError(f'{path}: cp tag {t}')
        k += 1
    def utf(j): return cp[j][1]
    def cls(j): return utf(cp[j][1])
    def nat(j): return utf(cp[j][1]), utf(cp[j][2])
    acc = u2(b, i); this = cls(u2(b, i + 2)); sj = u2(b, i + 4); sup = cls(sj) if sj else None
    ni = u2(b, i + 6); i += 8
    ifs = [cls(u2(b, i + 2 * x)) for x in range(ni)]; i += 2 * ni
    def attrs(i):
        n = u2(b, i); i += 2; out = []
        for _ in range(n):
            name = utf(u2(b, i)); L = u4(b, i + 2); out.append((name, i + 6, L)); i += 6 + L
        return out, i
    def members(i):
        n = u2(b, i); i += 2; out = []
        for _ in range(n):
            a = u2(b, i); name = utf(u2(b, i + 2)); desc = utf(u2(b, i + 4)); at, i = attrs(i + 6)
            out.append({'acc': a, 'name': name, 'desc': desc, 'attrs': at})
        return out, i
    fields, i = members(i); methods, i = members(i); cattrs, i = attrs(i)
    def const(j):
        e = cp[j]
        if e[0] == 'string': return ('str', utf(e[1]))
        if e[0] == 'class': return ('class', utf(e[1]))
        if e[0] in ('int', 'float', 'long', 'double'): return e
        if e[0] == 'mtype': return ('mtype', utf(e[1]))
        return (e[0],)
    def ref(j):
        e = cp[j]; n, d = nat(e[2]); return (e[0], cls(e[1]), n, d)
    return {'path': path, 'version': (major, minor), 'acc': acc, 'this': this, 'super': sup, 'interfaces': ifs,
            'fields': fields, 'methods': methods, 'attrs': cattrs, 'b': b, 'const': const, 'ref': ref, 'cls': cls, 'utf': utf}

# operand sizes (bytes after the opcode); None: special
OPS = {}
for o in range(0x00, 0x10): OPS[o] = 0
OPS.update({0x10: 1, 0x11: 2, 0x12: 1, 0x13: 2, 0x14: 2})
for o in range(0x15, 0x1a): OPS[o] = 1
for o in range(0x1a, 0x36): OPS[o] = 0
for o in range(0x36, 0x3b): OPS[o] = 1
for o in range(0x3b, 0x84): OPS[o] = 0
OPS[0x84] = 2
for o in range(0x85, 0x99): OPS[o] = 0
for o in range(0x99, 0xa9): OPS[o] = 2
OPS.update({0xa9: 1, 0xaa: None, 0xab: None})
for o in range(0xac, 0xb2): OPS[o] = 0
for o in range(0xb2, 0xb9): OPS[o] = 2
OPS.update({0xb9: 4, 0xba: 4, 0xbb: 2, 0xbc: 1, 0xbd: 2, 0xbe: 0, 0xbf: 0, 0xc0: 2, 0xc1: 2, 0xc2: 0, 0xc3: 0, 0xc4: None,
            0xc5: 3, 0xc6: 2, 0xc7: 2, 0xc8: 4, 0xc9: 4})
FIELD_OPS = {0xb2: 'getstatic', 0xb3: 'putstatic', 0xb4: 'getfield', 0xb5: 'putfield'}
INVOKE_OPS = {0xb6: 'invokevirtual', 0xb7: 'invokespecial', 0xb8: 'invokestatic', 0xb9: 'invokeinterface'}
CLASS_OPS = {0xbb: 'new', 0xbd: 'anewarray', 0xc0: 'checkcast', 0xc1: 'instanceof', 0xc5: 'multianewarray'}
OBJECT_METHODS = {('toString', '()Ljava/lang/String;'), ('hashCode', '()I'), ('equals', '(Ljava/lang/Object;)Z'), ('getClass', '()Ljava/lang/Class;')}
SB = {'java/lang/StringBuffer': 'SB', 'java/lang/StringBuilder': 'SB'}

def code_of(c, m):
    for name, off, L in m['attrs']:
        if name == 'Code':
            b = c['b']; clen = u4(b, off + 4); return b, off + 8, clen, off
    return None

def lines_of(c, m):
    out = set()
    cc = code_of(c, m)
    if not cc: return out
    b, start, clen, off = cc
    i = start + clen; nex = u2(b, i); i += 2 + 8 * nex
    na = u2(b, i); i += 2
    for _ in range(na):
        name = c['utf'](u2(b, i)); L = u4(b, i + 2)
        if name == 'LineNumberTable':
            n = u2(b, i + 6)
            for x in range(n): out.add(u2(b, i + 8 + 4 * x + 2))
        i += 6 + L
    return out

def refs_of(c, m, owner_of):
    cc = code_of(c, m)
    if not cc: return collections.Counter()
    b, start, clen, _ = cc
    out = []; pc = 0
    def name_norm(n): return re.sub(r'^access\$\d+$', 'access$', n)
    def desc_norm(d): return re.sub(r'L(java/lang/StringBuffer|java/lang/StringBuilder);', 'LSB;', d)
    while pc < clen:
        op = b[start + pc]; p = start + pc + 1
        if op == 0xaa:
            q = (pc + 4) & ~3; lo = struct.unpack_from('>i', b, start + q + 4)[0]; hi = struct.unpack_from('>i', b, start + q + 8)[0]
            out.append(('tableswitch', lo, hi)); pc = q + 12 + 4 * (hi - lo + 1); continue
        if op == 0xab:
            q = (pc + 4) & ~3; n = struct.unpack_from('>i', b, start + q + 4)[0]
            keys = tuple(sorted(struct.unpack_from('>i', b, start + q + 8 + 8 * x)[0] for x in range(n)))
            out.append(('switch-keys', keys)); pc = q + 8 + 8 * n; continue
        if op == 0xc4:
            op2 = b[p]; pc += 6 if op2 == 0x84 else 4; continue
        size = OPS[op]
        if op == 0x10: out.append(('int', struct.unpack_from('>b', b, p)[0]))
        elif op == 0x11: out.append(('int', struct.unpack_from('>h', b, p)[0]))
        elif op in (0x12, 0x13, 0x14):
            j = b[p] if op == 0x12 else u2(b, p); k = c['const'](j)
            out.append(k)
        elif op in FIELD_OPS:
            _, own, n, d = c['ref'](u2(b, p))
            if re.match(r'^(class|array)\$', n): pass
            else: out.append(('field', owner_of(own, n, d, 'field'), n, desc_norm(d)))
        elif op in INVOKE_OPS:
            _, own, n, d = c['ref'](u2(b, p))
            if n == 'class$' and op == 0xb8:
                # the old class literal: its ldc "a.b.C" just before becomes ldc Class a/b/C
                for x in range(len(out) - 1, -1, -1):
                    if out[x][0] == 'str':
                        s = out[x][1]
                        out[x] = ('class', s.replace('.', '/') if not s.startswith('[') else s.replace('.', '/')); break
            elif (own, n, d) in OUTER_ACC:
                fo, fn, fd = OUTER_ACC[(own, n, d)]
                out.append(('field', owner_of(fo, fn, fd, 'field'), fn, desc_norm(fd)))    # the outer instance read directly
            elif own == 'java/util/Objects' and n == 'requireNonNull' and d == '(Ljava/lang/Object;)Ljava/lang/Object;':
                out.append(('call', 'java/lang/Object', 'getClass', '()Ljava/lang/Class;'))    # the implicit null check
            elif own.startswith('[') and n == 'clone':
                out.append(('call', 'java/lang/Object', 'clone', '()Ljava/lang/Object;'))
            else:
                own2 = SB.get(own, own)
                d2 = tag_norm(desc_norm(d)) if n == '<init>' else desc_norm(d)
                out.append(('call', owner_of(own2, name_norm(n), d, 'method') if own2 != 'SB' else 'SB', name_norm(n), d2))
        elif op in CLASS_OPS:
            out.append(('type', SB.get(c['cls'](u2(b, p)), c['cls'](u2(b, p)))))
        pc += 1 + size
    return collections.Counter(out)

def synth_attr(m): return any(a[0] == 'Synthetic' for a in m['attrs'])
def is_synth(m): return bool(m['acc'] & 0x1000) or synth_attr(m)
def tag_norm(d):
    # a private constructor's accessor takes an access-tag class as its last parameter: an anonymous class's name, the
    # compiler's choice (the old javac took one of the class's anonymous classes, the new one makes an empty one)
    return re.sub(r'L[\w/$]+\$\d+(\?jar)?;\)V$', 'L#tag;)V', d)
def has_jsr(c, m):
    cc = code_of(c, m)
    if not cc: return False
    b, start, clen, _ = cc; pc = 0
    while pc < clen:
        op = b[start + pc]
        if op in (0xa8, 0xc9): return True
        if op == 0xaa: q = (pc + 4) & ~3; lo = struct.unpack_from('>i', b, start + q + 4)[0]; hi = struct.unpack_from('>i', b, start + q + 8)[0]; pc = q + 12 + 4 * (hi - lo + 1); continue
        if op == 0xab: q = (pc + 4) & ~3; n = struct.unpack_from('>i', b, start + q + 4)[0]; pc = q + 8 + 8 * n; continue
        if op == 0xc4: pc += 6 if b[start + pc + 1] == 0x84 else 4; continue
        pc += 1 + OPS[op]
    return False
PRIM_WIDEN = {('I', 'D'), ('I', 'J'), ('I', 'F'), ('J', 'D'), ('J', 'F'), ('F', 'D')}
def api_overload(ja, sb):
    # every unmatched call of the jar's pairs with one of the source's: one JDK owner and name, the same arity, each parameter
    # equal or the source's a primitive the jar's widens (the old JDK had only the wider overload)
    def params(d): return re.findall(r'\[*(?:L[^;]+;|[ZBCSIJFD])', d[1:d.index(')')])
    xa = sorted(ja.elements()); xb = sorted(sb.elements())
    if not xa or len(xa) != len(xb): return False
    for a, b in zip(xa, xb):
        if a[0] != 'call' or b[0] != 'call' or a[1] != b[1] or a[2] != b[2] or not a[1].startswith('java/'): return False
        pa, pb = params(a[3]), params(b[3])
        if len(pa) != len(pb) or not all(x == y or (y, x) in PRIM_WIDEN for x, y in zip(pa, pb)): return False
    return True

def norm_members(c):
    def flags(m, kind):
        a = m['acc'] | (0x1000 if synth_attr(m) else 0)
        if kind == 'f' and re.match(r'^(this|val)\$', m['name']) and a & 0x1000: a &= ~0x0002
        return a
    def cv(m):
        for name, off, L in m['attrs']:
            if name == 'ConstantValue': return c['const'](u2(c['b'], off))
        return None
    def exc(m):
        for name, off, L in m['attrs']:
            if name == 'Exceptions':
                n = u2(c['b'], off); return tuple(c['cls'](u2(c['b'], off + 2 + 2 * x)) for x in range(n))
        return ()
    anon = re.search(r'\$\d+$', c['this']) is not None
    fs = sorted((f['name'], f['desc'], flags(f, 'f'), cv(f)) for f in c['fields'] if not re.match(r'^(class|array)\$', f['name']))
    ms = sorted((re.sub(r'^access\$\d+$', 'access$', m['name']), tag_norm(m['desc']) if m['name'] == '<init>' and is_synth(m) else m['desc'], flags(m, 'm'), () if (anon and m['name'] == '<init>') else exc(m))
                for m in c['methods'] if not skip_method(c, m))
    return {'acc': c['acc'] & ~0x1020, 'super': c['super'], 'interfaces': c['interfaces'], 'fields': fs, 'methods': ms}

def skip_method(c, m):
    if m['name'] == 'class$' and m['desc'] == '(Ljava/lang/String;)Ljava/lang/Class;': return True
    if m['acc'] & 0x1040 == 0x1040: return True                       # a bridge
    if outer_accessor(c, m): return True                              # an outer instance's accessor
    if m['name'] == '<clinit>' and c['acc'] & 0x0200:                 # an interface's constant stores
        consts = {}
        for f in c['fields']:
            for name, off, L in f['attrs']:
                if name == 'ConstantValue': consts[f['name']] = c['const'](u2(c['b'], off))
        r = refs_of(c, m, lambda o, n, d, k: o)
        ok = all((e[0] == 'field' and e[1] == c['this'] and e[2] in consts) or e in consts.values() for e in r)
        if ok and r: return True
    return False

OUTER_ACC = {}
def outer_accessor(c, m):
    """(owner, field, desc) when m is the old javac's accessor of an outer instance: static synthetic access$N whose code is
    aload_0; getfield this$K; areturn (this$K was private then; javac 1.4.2 and later make it package-private, no accessor)"""
    if not (m['acc'] & 0x0008 and is_synth(m) and re.match(r'^access\$\d+$', m['name'])): return None
    cc = code_of(c, m)
    if not cc: return None
    b, start, clen, _ = cc
    if clen != 5 or b[start] != 0x2a or b[start + 1] != 0xb4 or b[start + 4] != 0xb0: return None
    _, own, n, d = c['ref'](u2(b, start + 2))
    return (own, n, d) if n.startswith('this$') else None
def load_dir(d):
    out = {}
    for root, ds, fs in os.walk(d):
        for f in fs:
            if f.endswith('.class'):
                c = parse(os.path.join(root, f)); out[c['this']] = c
                for m in c['methods']:
                    fr = outer_accessor(c, m)
                    if fr: OUTER_ACC[(c['this'], m['name'], m['desc'])] = fr
    return out

def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'

ANON = re.compile(r'\$\d+(?![\w])')
def is_anon(n): return re.search(r'\$\d+(\$|$)', n) is not None
def deep(x, f):
    if isinstance(x, str): return f(x)
    if isinstance(x, collections.Counter): return collections.Counter({deep(k, f): v for k, v in x.items()})
    if isinstance(x, dict): return {deep(k, f): deep(v, f) for k, v in x.items()}
    if isinstance(x, tuple): return tuple(deep(e, f) for e in x)
    if isinstance(x, list): return [deep(e, f) for e in x]
    return x
def class_digest(c, owner_of, f):
    """members and refs, every method's, each string through f (then sorted), for matching anonymous classes"""
    rs = []
    for m in c['methods']:
        if skip_method(c, m): continue
        rs.append((f(re.sub(r'^access\$\d+$', 'access$', m['name'])), f(m['desc']),
                   tuple(sorted(repr(deep(k, f)) + '*' + str(v) for k, v in refs_of(c, m, owner_of).items()))))
    return repr(sorted(repr(x) for x in deep(norm_members(c), f).items())) + repr(sorted(rs))
def anon_mapping(A, B, oa, ob):
    """The anonymous classes' binary names are the compiler's (JLS 13.1: $ and digits; javac before 1.5 numbered a top-level
    class's anonymous classes in one sequence, Outer$3, the new one each enclosing class's, Outer$2$1): each jar class
    whose name has a $digits segment matched to the source's class of the same top-level class with the same members and
    code once every anonymous name is masked; returns the renaming jar -> source (by the masked digest, in order)"""
    def mask(s):
        # a class name with an anonymous segment anywhere (Outer$3, Outer$2$1, Outer$Inner$1) becomes its top-level class's
        # name and $#: the old javac numbered the top-level class's anonymous classes in one sequence
        return re.sub(r'[\w/]+(?:\$\w+)+', lambda mm: mm.group(0).split('$')[0] + '$#' if re.search(r'\$\d+(\$|$)', mm.group(0)) else mm.group(0), s)
    da = collections.defaultdict(list); db = collections.defaultdict(list)
    for n, c in A.items():
        if is_anon(n): da[(n.split('$')[0], class_digest(c, oa, mask))].append(n)
    for n, c in B.items():
        if is_anon(n): db[(n.split('$')[0], class_digest(c, ob, mask))].append(n)
    m = {}; used = set()
    for k, ns in da.items():
        for x, y in zip(sorted(ns), sorted(db.get(k, []))):
            m[x] = y; used.add(y)
    # a bijection: an unmatched jar class keeps its name unless a matched one took it, then it is marked
    for n in A:
        if is_anon(n) and n not in m:
            m[n] = n if n not in used else n + '?jar'
    return {k: v for k, v in m.items() if k != v}

def compare(jar_dir, src_dir, out, label, loaded=None, expected_absent=(), verbose=False):
    A = load_dir(jar_dir); B = load_dir(src_dir)
    world = {}
    world.update(A)
    def owner_in(side):
        def owner_of(own, n, d, kind):
            # the declaring class among the compared ones: up the supers (and interfaces for methods)
            seen = set(); stack = [own]
            while stack:
                x = stack.pop(0)
                if x in seen or x not in side: continue
                seen.add(x); c = side[x]
                mem = c['fields'] if kind == 'field' else c['methods']
                if any(m['name'] == n and (kind == 'field' or (m['desc'] == d and m['acc'] & 0x1040 != 0x1040)) for m in mem): return x
                if c['super']: stack.append(c['super'])
                stack.extend(c['interfaces'])
            if kind == 'method' and (n, d) in OBJECT_METHODS: return 'java/lang/Object'
            return own
        return owner_of
    oa, ob = owner_in(A), owner_in(B)
    rows = []; cnt = collections.Counter(); bad = []; lcnt = collections.Counter()
    load = set()
    if loaded and os.path.exists(loaded):
        load = {l.strip().replace('.', '/') for l in open(loaded) if l.strip()}
    amap = anon_mapping(A, B, oa, ob)
    if amap:
        rx = re.compile('|'.join(re.escape(k) for k in sorted(amap, key=len, reverse=True)) + r'(?![\w$])')
        tr = lambda s: rx.sub(lambda mm: amap[mm.group(0)], s)
    else: tr = lambda s: s
    An = {amap.get(n, n): c for n, c in A.items()}
    renamed = {v: k for k, v in amap.items()}
    for name in sorted(set(An) | set(B)):
        r = {'class': name}
        if name in renamed: r['jar-name'] = renamed[name]
        A = An
        if name not in B:
            r['result'] = ':expected-absent' if any(name.startswith(p) for p in expected_absent) else ':absent-from-sources'
        elif name not in A: r['result'] = ':absent-from-jar'
        else:
            a, b = A[name], B[name]
            ma, mb = deep(norm_members(a), tr), norm_members(b)
            r['members'] = ma == mb
            if not r['members']:
                r['members-diff'] = {k: (ma[k], mb[k]) for k in ma if ma[k] != mb[k]}
            ra = {}; rb = {}; la = {}; lb = {}; jsr = set()
            mkey = lambda m, t: (re.sub(r'^access\$\d+$', 'access$', m['name']), tag_norm(t(m['desc'])) if m['name'] == '<init>' and is_synth(m) else t(m['desc']))
            for m in a['methods']:
                if skip_method(a, m): continue
                k = mkey(m, tr); ra[k] = ra.get(k, collections.Counter()) + deep(refs_of(a, m, oa), tr); la[k] = lines_of(a, m)
                if has_jsr(a, m): jsr.add(k)
            for m in b['methods']:
                if skip_method(b, m): continue
                k = mkey(m, lambda x: x); rb[k] = rb.get(k, collections.Counter()) + refs_of(b, m, ob); lb[k] = lines_of(b, m)
            ra.pop(('class$', '(Ljava/lang/String;)Ljava/lang/Class;'), None)
            rdiff = {k: (ra.get(k, collections.Counter()) - rb.get(k, collections.Counter()), rb.get(k, collections.Counter()) - ra.get(k, collections.Counter()))
                     for k in set(ra) | set(rb) if ra.get(k) != rb.get(k) and not (k in jsr and set(ra.get(k, {})) == set(rb.get(k, {})))}
            api = []
            for k in list(rdiff):
                ja, sb = rdiff[k]
                if api_overload(ja, sb): api.append((k, sorted(ja), sorted(sb))); del rdiff[k]
            r['refs'] = not rdiff
            if rdiff: r['refs-diff'] = rdiff
            if api: r['api'] = api
            ldiff = [k for k in set(la) & set(lb) if la[k] != lb[k]]
            for k in set(la) & set(lb):
                lcnt[':same' if la[k] == lb[k] else ':jar-subset' if la[k] <= lb[k] else ':jar-superset' if lb[k] <= la[k] else ':other'] += 1
            r['lines'] = not ldiff
            r['lines-differ-in'] = len(ldiff)
            r['methods'] = len(a['methods'])
            r['result'] = (':equal-api' if api else ':equal') if r['members'] and r['refs'] else ':differs'
            r['jar-version'] = '%d.%d' % a['version']
        r['loaded'] = r.get('jar-name', name).replace('/', '.') in {x.replace('/', '.') for x in load}
        cnt[r['result']] += 1
        if r['result'] in (':differs', ':absent-from-sources', ':absent-from-jar'): bad.append(name)
        if r.get('api'): r['api-note'] = '; '.join(f'{k[0]}{k[1]}: jar {[x[3] for x in a]} source {[x[3] for x in b]}' for k, a, b in r['api'])
        rows.append(r)
    lines_eq = sum(1 for r in rows if r.get('lines'))
    loaded_rows = [r for r in rows if r['loaded']]
    with open(out, 'w') as f:
        f.write(f';; GX1\'s proof for {label} (bin/lib/gx1.py compare): the jar\'s classes against javac\'s from the pinned sources, as data\n')
        f.write(f'{{:library {q(label)} :jar-classes {len(A)} :source-classes {len(B)} :anonymous-renamed {len(amap)}\n')
        f.write(' :results {' + ' '.join(f'{k} {v}' for k, v in sorted(cnt.items())) + '}\n')
        f.write(f' :lines-equal {lines_eq} :loaded-by-the-runs {len(loaded_rows)} :loaded-equal {sum(1 for r in loaded_rows if r["result"] in (":equal", ":equal-api"))}\n')
        f.write(' :method-lines {' + ' '.join(f'{k} {v}' for k, v in sorted(lcnt.items())) + '}\n')
        f.write(' :classes\n [')
        f.write('\n  '.join('{:class ' + q(r['class'].replace('/', '.')) + ' :result ' + r['result'] + ' :loaded ' + ('true' if r['loaded'] else 'false')
                            + (f' :members {str(r["members"]).lower()} :refs {str(r["refs"]).lower()} :lines {str(r["lines"]).lower()} :methods {r["methods"]} :jar-version {q(r["jar-version"])}' if 'members' in r else '')
                            + (' :jar-name ' + q(r['jar-name'].replace('/', '.')) if r.get('jar-name') else '')
                            + (' :api-overload ' + q(r['api-note']) if r.get('api-note') else '')
                            + (' :diff ' + q(repr({**r.get('members-diff', {}), **{str(k): v for k, v in r.get('refs-diff', {}).items()}})[:2000]) if r['result'] == ':differs' else '')
                            + '}' for r in rows))
        f.write(']}\n')
    print(f'gx1 {label}: {len(A)} jar classes, {len(B)} compiled; ' + ' '.join(f'{k} {v}' for k, v in sorted(cnt.items()))
          + f'; lines equal {lines_eq}; loaded by the runs {len(loaded_rows)}, equal {sum(1 for r in loaded_rows if r["result"] in (":equal", ":equal-api"))}')
    with open(out + '.diff', 'w') as f:
        for r in rows:
            if r['result'] == ':differs':
                f.write('== ' + r['class'] + '\n')
                for k, v in {**r.get('members-diff', {}), **{str(k): v for k, v in r.get('refs-diff', {}).items()}}.items():
                    f.write(f'  {k}\n    jar: {v[0]}\n    src: {v[1]}\n')
    for n in bad[:20]:
        r = next(x for x in rows if x['class'] == n)
        if verbose: print(f'  {n}: {r["result"]} ' + (repr({**r.get("members-diff", {}), **{str(k): v for k, v in r.get("refs-diff", {}).items()}})[:600] if r['result'] == ':differs' else ''))
    return 1 if bad else 0

# ---------------------------------------------------------------- the archives (pin/msv-sources.edn) and the sources jars
import tarfile, zipfile, io, hashlib
MSV_TOP = 'msv-3393cdde4fc24eef573e23310a62d150106ca577/'
def archive(adir, aid):
    d = os.path.join(adir, aid); fs = os.listdir(d); assert len(fs) == 1, d
    return os.path.join(d, fs[0])
def member(adir, aid, name):
    p = archive(adir, aid)
    if p.endswith('.tar.gz'):
        with tarfile.open(p) as t: return t.extractfile(MSV_TOP + name).read()
    with zipfile.ZipFile(p) as z: return z.read(name)
def java_entries(adir):
    """{jar-path: {entry: bytes}}: the three sources jars' .java files, from the pinned archives alone."""
    out = {}
    x = {}
    with tarfile.open(archive(adir, 'msv-r1680')) as t:
        for m in t.getmembers():
            n = m.name[len(MSV_TOP):]
            if m.isfile() and n.startswith('xsdlib/src/') and n.endswith('.java'):
                x[n[len('xsdlib/src/'):]] = t.extractfile(m).read()
    dt = 'com/sun/msv/datatype/xsd/DateType.java'
    assert dt not in x
    x[dt] = open(archive(adir, 'msv-r1721-datetype'), 'rb').read()
    out['msv/xsdlib/20050913/xsdlib-20050913-sources.jar'] = x
    i = {}
    with zipfile.ZipFile(io.BytesIO(member(adir, 'isorelax-20030108', 'src.zip'))) as z:
        for n in z.namelist():
            if n.endswith('.java'): i[n] = z.read(n)
    out['msv/isorelax/20050913/isorelax-20050913-sources.jar'] = i
    r = {}
    with zipfile.ZipFile(archive(adir, 'relaxngDatatype-20011011')) as z:
        for n in z.namelist():
            if n.startswith('src/') and n.endswith('.java'): r[n[len('src/'):]] = z.read(n)
    out['msv/relaxngDatatype/20050913/relaxngDatatype-20050913-sources.jar'] = r
    # GX2 (the main session, 2026-12-03): msv itself from r1680, msv-20050913.jar's source (Maven Central's sources jar is
    # not: 9 classes differ), under its own coordinate msv:msv:20050913-r1680 beside a copy of the binary jar
    m = {}
    with tarfile.open(archive(adir, 'msv-r1680')) as t:
        for mm in t.getmembers():
            n = mm.name[len(MSV_TOP):]
            if mm.isfile() and n.startswith('msv/src/') and n.endswith('.java'):
                m[n[len('msv/src/'):]] = t.extractfile(mm).read()
    out['msv/msv/20050913-r1680/msv-20050913-r1680-sources.jar'] = m
    return out
def make_jars(adir, repo):
    for path, ents in java_entries(adir).items():
        dst = os.path.join(repo, path); os.makedirs(os.path.dirname(dst), exist_ok=True)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:
            for n in sorted(ents):
                zi = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0)); zi.external_attr = 0o644 << 16; zi.create_system = 3
                z.writestr(zi, ents[n])
        open(dst + '.part', 'wb').write(buf.getvalue()); os.replace(dst + '.part', dst)
        print(f'{path} {len(buf.getvalue())} {hashlib.sha256(buf.getvalue()).hexdigest()} {len(ents)} files')
def extract_tree(adir, aid, prefix, dst):
    """the archive's files under prefix (a .java file each) into dst"""
    n = 0
    with tarfile.open(archive(adir, aid)) as t:
        for m in t.getmembers():
            nm = m.name[len(MSV_TOP):]
            if m.isfile() and nm.startswith(prefix) and nm.endswith('.java') and '..' not in nm:
                out = os.path.join(dst, nm[len(prefix):]); os.makedirs(os.path.dirname(out), exist_ok=True)
                open(out, 'wb').write(t.extractfile(m).read()); n += 1
    print(n)
def extract_member(adir, aid, name, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, 'wb').write(member(adir, aid, name))

if __name__ == '__main__':
    v, a = sys.argv[1], sys.argv[2:]
    if v == 'compare':
        loaded = None; absent = []
        if '--loaded' in a: i = a.index('--loaded'); loaded = a[i + 1]; a = a[:i] + a[i + 2:]
        while '--expected-absent' in a: i = a.index('--expected-absent'); absent.append(a[i + 1]); a = a[:i] + a[i + 2:]
        sys.exit(compare(a[0], a[1], a[2], a[3], loaded, absent))
    if v == 'make-jars': make_jars(*a); sys.exit(0)
    if v == 'member': sys.stdout.buffer.write(member(*a)); sys.exit(0)
    if v == 'extract-member': extract_member(*a); sys.exit(0)
    if v == 'extract-tree': extract_tree(*a); sys.exit(0)
    sys.exit('gx1.py: unknown verb ' + v)
