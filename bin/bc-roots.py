#!/usr/bin/env python3
# bin/bc-roots.py: the roots bouncycastle's provider needs that no analysis sees (plan/BC.md; G2's A19 risk, GH16 (a)), as data,
# from the pinned sources jars alone (bcprov, bcutil, bcpkix 1.86, at release 25's multi-release layer) and Ghidra's pinned
# tree. Run by bin/bc-roots (python3 -I). Nothing is compiled or run.
#
# BouncyCastleProvider's constructor loads PACKAGE + NAME + "$Mappings" for each NAME of its tables (ClassUtil.loadClass: a
# class that is absent is skipped), and each $Mappings' configure registers its services as class-name strings, which the
# JDK's Provider.Service.newInstance builds by Class.forName and getConstructor (Arbace's Provider variant: by reflection
# for a provider that is not the JDK's). So:
#   - the tables' names: the $Mappings classes the provider asks for, against the binary jar's $Mappings classes;
#   - each $Mappings' service classes: the string constants of its file that name a class of the jar (PREFIX + "X",
#     a literal org.bouncycastle name, X.class.getName() + "$Y"), checked against the sources (the top-level file, and
#     each nested name declared in it), with the type keys addAlgorithm and addDigestSignature give them;
#   - the tiers: the services ghidra.net's tests reach on "BC" (:tests), with CertTool's own commands (:certtool), and the
#     whole set (:all);
#   - the cut's roots (A3, bin/java-project's :closure): the provider's and the tier's files, the bouncycastle classes
#     Ghidra's sources name (by artifact), and a static type-name closure of them (census-g1.py's kind: imports, same
#     package, qualified names; it over-approximates javac's -implicit:class) for each artifact's :optional and the sizes;
#   - j2g's roots (A6): a native-image reflect-config.json, each class's no-argument constructor once BouncyCastleProvider
#     is reached.
# Arguments: deps=DIR (the store's deps/maven) tree=DIR (Ghidra's pinned tree) out=DIR (plan/bc).
import sys, os, re, zipfile, json, collections

args = dict(a.split('=', 1) for a in sys.argv[1:])
DEPS, TREE, OUT = args['deps'], args['tree'], args['out']
RELEASE = 25
ARTS = [('bcprov', 'org.bouncycastle:bcprov-jdk18on:1.86'), ('bcutil', 'org.bouncycastle:bcutil-jdk18on:1.86'),
        ('bcpkix', 'org.bouncycastle:bcpkix-jdk18on:1.86')]

def jar_of(coord, kind):
    g, a, v = coord.split(':')
    return os.path.join(DEPS, g.replace('.', '/'), a, v, f'{a}-{v}' + ('-sources.jar' if kind == 'sources' else '.jar'))

# ---------------------------------------------------------------- the index: fqn -> (module, text), the release's layer
src = {}
for mod, coord in ARTS:
    with zipfile.ZipFile(jar_of(coord, 'sources')) as z:
        best = {}
        for e in z.namelist():
            if not e.endswith('.java') or e.endswith('-info.java'): continue
            m = re.match(r'META-INF/versions/(\d+)/(.*)$', e)
            ver, rel = (int(m.group(1)), m.group(2)) if m else (0, e)
            if m and ver > RELEASE: continue
            if rel not in best or ver > best[rel][0]: best[rel] = (ver, e)
        for rel, (ver, e) in best.items():
            fqn = rel[:-5].replace('/', '.')
            src.setdefault(fqn, (mod, z.read(e).decode('utf-8', 'replace')))

def strip(s, keep_strings=False):
    """Java text without comments (and, unless keep_strings, string and char literals: each a placeholder)."""
    out = []; i = 0; n = len(s)
    while i < n:
        c = s[i]
        if c == '/' and s.startswith('//', i):
            j = s.find('\n', i); i = n if j < 0 else j
        elif c == '/' and s.startswith('/*', i):
            j = s.find('*/', i + 2); i = n if j < 0 else j + 2; out.append(' ')
        elif c == '"' or c == "'":
            j = i + 1
            while j < n and s[j] != c and s[j] != '\n':
                j += 2 if s[j] == '\\' else 1
            out.append(s[i:j + 1] if keep_strings else ('""' if c == '"' else "' '")); i = j + 1
        else:
            out.append(c); i += 1
    return ''.join(out)

def top_of(dotted):
    parts = dotted.split('.')
    for k in range(len(parts), 0, -1):
        c = '.'.join(parts[:k])
        if c in src: return c, parts[k:]
    return None, None

PKG = re.compile(r'^\s*package\s+([\w.]+)\s*;', re.M)
IMP = re.compile(r'^\s*import\s+(static\s+)?([\w.]+)(\.\*)?\s*;', re.M)
CHAIN = re.compile(r'(?<![\w$.])([A-Za-z_$][\w$]*(?:\s*\.\s*[A-Za-z_$][\w$]*)*)')

def scan(text, own=None):
    """The bouncycastle classes a Java text names (its own file `own` aside)."""
    t = strip(text)
    m = PKG.search(t); pkg = m.group(1) if m else ''
    single, star, refs = {}, [], set()
    for static, name, isstar in IMP.findall(t):
        if static or not isstar:
            c, _ = top_of(name)
            if c: refs.add(c)
            if not static and not isstar: single[name.rsplit('.', 1)[1]] = name
        else:
            star.append(name)
    body = re.sub(r'^\s*(package|import)\s[^;]*;', ' ', t, flags=re.M)
    def simple(s):
        if s in single: return top_of(single[s])[0]
        if pkg + '.' + s in src: return pkg + '.' + s
        for p in star:
            if p + '.' + s in src: return p + '.' + s
            c, rest = top_of(p + '.' + s)
            if c and c != p and rest: return c
        return None
    for m in CHAIN.finditer(body):
        ch = re.sub(r'\s+', '', m.group(1)); first = ch.split('.')[0]
        c = simple(first) if first[:1].isupper() else (top_of(ch)[0] if '.' in ch else None)
        if c: refs.add(c)
    refs.discard(own)
    return refs

refs_cache = {}
def refs_of(fqn):
    if fqn not in refs_cache: refs_cache[fqn] = scan(src[fqn][1], fqn)
    return refs_cache[fqn]

def closure(roots):
    seen, todo = set(), [r for r in roots if r in src]
    while todo:
        f = todo.pop()
        if f in seen: continue
        seen.add(f); todo.extend(r for r in refs_of(f) if r not in seen)
    return seen

def by_mod(fqns):
    c = collections.Counter(src[f][0] for f in fqns)
    return {m: c.get(m, 0) for m, _ in ARTS}

# ---------------------------------------------------------------- the provider's tables
PROV = 'org.bouncycastle.jce.provider.BouncyCastleProvider'
ptext = strip(src[PROV][1], keep_strings=True)
consts = dict(re.findall(r'static final String (\w+_PACKAGE)\s*=\s*"([^"]+)"', ptext))
tables = {}
for name, body in re.findall(r'static final (?:String|CryptoServiceProperties)\[\] (\w+)\s*=\s*\{(.*?)\};', ptext, re.S):
    tables[name] = re.findall(r'"([^"]+)"', body) if 'service(' not in body else re.findall(r'service\("([^"]+)"', body)
calls = re.findall(r'loadAlgorithms\((\w+), (\w+)\);', ptext)
asked = []   # [(table, binary name)] in the constructor's order
for pk, tb in calls:
    for n in tables[tb]:
        asked.append((tb, consts[pk] + n + '$Mappings'))
direct = re.findall(r'put\("([^"]+)",\s*"(org\.bouncycastle\.[\w.$]+)"\)', ptext)   # setup()'s own services

with zipfile.ZipFile(jar_of(ARTS[0][1], 'jar')) as z:
    jar_mappings = sorted({re.sub(r'^META-INF/versions/\d+/', '', e)[:-6].replace('/', '.')
                           for e in z.namelist() if e.endswith('$Mappings.class')})

def declares(fqn, nested):
    t = strip(src[fqn][1])
    return all(re.search(r'\b(class|interface|enum|record)\s+' + re.escape(n) + r'\b', t) for n in nested)

def exists(binary):
    top, *nested = binary.split('$')
    return top in src and declares(top, nested)

# ---------------------------------------------------------------- each $Mappings' services
STR = r'(?:[A-Za-z_][\w.]*\.class\.getName\(\)|[A-Z_][A-Z0-9_]*|"[^"\n]*")'
EXPR = STR + r'(?:\s*\+\s*' + STR + r')*'
def resolver(fqn):
    t = strip(src[fqn][1], keep_strings=True)
    pkg = PKG.search(t).group(1)
    imports = {n.rsplit('.', 1)[1]: n for s, n, st in IMP.findall(t) if not s and not st}
    env = {}
    def ev(expr):
        out = []
        for part in re.findall(STR, expr):
            if part.startswith('"'): out.append(part[1:-1])
            elif part.endswith('.class.getName()'):
                x = part[:-len('.class.getName()')]
                c = imports.get(x) or (pkg + '.' + x if pkg + '.' + x in src else x if x in src else None)
                if not c: return None
                out.append(c)
            elif part in env: out.append(env[part])
            else: return None
        return ''.join(out)
    for name, expr in re.findall(r'String\s+([A-Z_][A-Z0-9_]*)\s*=\s*(' + EXPR + r')\s*;', t):
        v = ev(expr)
        if v is not None: env[name] = v
    return t, ev

def services(mapping):
    """(classes, absent, keys): the class names a $Mappings' file registers (checked), the org.bouncycastle names that
    name no class, and {type key: class} for addAlgorithm and addDigestSignature."""
    fqn = mapping.split('$')[0]
    t, ev = resolver(fqn)
    names, keys = set(), {}
    for expr in re.findall(r'(?<![\w$])(' + EXPR + r')', t):
        v = ev(expr)
        if v and re.fullmatch(r'org\.bouncycastle\.[\w.$]+', v): names.add(v)
    for k, expr in re.findall(r'addAlgorithm\(\s*"([^"]+)"\s*,\s*(' + EXPR + r')\s*[,)]', t):
        v = ev(expr)
        if v and v.startswith('org.bouncycastle.'): keys[k] = v
    for d, expr in re.findall(r'addDigestSignature\(\s*provider\s*,\s*"([^"]+)"\s*,\s*(' + EXPR + r')\s*[,)]', t):
        v = ev(expr)
        if v and v.startswith('org.bouncycastle.') and mapping.endswith('RSA$Mappings'): keys['Signature.' + d + 'WITHRSA'] = v
    names.discard(mapping)
    ok = sorted(n for n in names if exists(n) and n.endswith('$Mappings') is False)
    absent = sorted(n for n in names if not exists(n))
    return ok, absent, keys

per = {}
for tb, mp in asked:
    if exists(mp): per[mp] = services(mp)

# ---------------------------------------------------------------- the tiers
# what ghidra.net reaches on "BC" (plan/BC.md §2): the tests' (CertToolTest's loadCertificates and loadPkcs7Certificates,
# JcaX509CertificateConverter.setProvider("BC"); a BC certificate's getPublicKey through RSA's key info converter, its
# verify(PublicKey) through BC's own Signature) and CertTool's commands' (request: KeyPairGenerator RSA and
# SHA512withRSA on "BC"; pkcs12: the PEM key decrypted by "BC", PBKDF-OpenSSL and AES/CBC, converted by KeyFactory RSA)
TIER_KEYS = {
  'tests': [('org.bouncycastle.jcajce.provider.asymmetric.X509$Mappings', 'CertificateFactory.X.509'),
            ('org.bouncycastle.jcajce.provider.asymmetric.RSA$Mappings', 'KeyFactory.RSA'),
            ('org.bouncycastle.jcajce.provider.asymmetric.RSA$Mappings', 'Signature.SHA256WITHRSA')],
  'certtool': [('org.bouncycastle.jcajce.provider.asymmetric.RSA$Mappings', 'KeyPairGenerator.RSA'),
               ('org.bouncycastle.jcajce.provider.asymmetric.RSA$Mappings', 'Signature.SHA512WITHRSA'),
               ('org.bouncycastle.jcajce.provider.symmetric.AES$Mappings', 'Cipher.AES'),
               ('org.bouncycastle.jcajce.provider.symmetric.OpenSSLPBKDF$Mappings', 'SecretKeyFactory.PBKDF-OPENSSL')],
}
tiers = {}
acc_m, acc_s = [], []
for tier in ('tests', 'certtool'):
    for mp, key in TIER_KEYS[tier]:
        assert mp in per, mp
        cls = per[mp][2].get(key)
        assert cls and exists(cls), (mp, key, cls)
        if mp not in acc_m: acc_m.append(mp)
        if cls not in acc_s: acc_s.append(cls)
    tiers[tier] = {'mappings': list(acc_m), 'services': list(acc_s),
                   'keys': [[mp, k, per[mp][2][k]] for t in ('tests', 'certtool')[:('tests', 'certtool').index(tier) + 1]
                            for mp, k in TIER_KEYS[t]]}
all_m = [mp for _, mp in asked if mp in per]
all_s = sorted({s for mp in all_m for s in per[mp][0]} | {c for _, c in direct if exists(c)})
tiers['all'] = {'mappings': all_m, 'services': all_s}

# ---------------------------------------------------------------- Ghidra's names, by artifact
GH_FILES = []
for root, dirs, files in os.walk(os.path.join(TREE, 'Ghidra/Framework')):
    if not re.search(r'/Framework/(Utility|Generic|DB)/src/(main|test)/java', root): continue
    for f in files:
        if f.endswith('.java'):
            p = os.path.join(root, f)
            t = open(p, encoding='utf-8', errors='replace').read()
            if 'org.bouncycastle' in t: GH_FILES.append((os.path.relpath(p, TREE), t))
GH_FILES.sort()
ghidra_names = sorted(set().union(*(scan(t) for _, t in GH_FILES)))
named = {m: [c for c in ghidra_names if src[c][0] == m] for m, _ in ARTS}

def dotted(binary): return binary.replace('$', '.')   # bin/java-project's root syntax: a nested class by its file

def roots_for(tier):
    t = tiers[tier]
    return [PROV] + [dotted(x) for x in t['mappings'] + t['services']]

# the cut's :optional: the static closure of the other artifacts' roots (bcpkix's and bcutil's Ghidra names), by artifact
pkix_closure = closure(named['bcpkix'] + named['bcutil'])
optional = {m: sorted(c for c in pkix_closure if src[c][0] == m and c not in named[m]) for m, _ in ARTS}

sizes = {}
for tier in ('tests', 'certtool', 'all'):
    rs = [x.split('$')[0] for x in [PROV] + tiers[tier]['mappings'] + tiers[tier]['services']]
    sizes[tier] = by_mod(closure(rs))
sizes['ghidra-names'] = by_mod(closure(ghidra_names))
sizes['program-certtool'] = by_mod(closure([x.split('$')[0] for x in roots_for('certtool')] + ghidra_names + optional['bcprov']))
sizes['jar-files'] = by_mod(src.keys())

# ---------------------------------------------------------------- out
def edn(x, ind=0):
    sp = ' ' * ind
    if isinstance(x, dict):
        return '{' + ('\n' + sp + ' ').join(edn(k) + ' ' + edn(v, ind + 1 + len(edn(k)) + 1) for k, v in x.items()) + '}'
    if isinstance(x, (list, tuple)):
        if all(isinstance(e, str) for e in x) and len(x) > 4:
            return '[' + ('\n' + sp + ' ').join(edn(e) for e in x) + ']'
        return '[' + ' '.join(edn(e, ind + 1) for e in x) + ']'
    if isinstance(x, bool): return 'true' if x else 'false'
    if isinstance(x, int): return str(x)
    if isinstance(x, str) and x.startswith(':'): return x
    return json.dumps(x)

os.makedirs(OUT, exist_ok=True)
absent_names = [mp for _, mp in asked if mp not in per]
unlisted = [m for m in jar_mappings if m not in {mp for _, mp in asked}]
data = {
  ':provider': PROV,
  ':release': RELEASE,
  ':tables': {':asked': len(asked), ':present': len(per), ':absent': absent_names,
              ':jar-mappings': len(jar_mappings), ':unlisted-count': len(unlisted), ':unlisted': unlisted},
  ':setup-services': [[k, c] for k, c in direct],
  ':tiers': {':' + k: {':mappings': v['mappings'], ':services': v['services'], **({':keys': v['keys']} if 'keys' in v else {}),
                        ':mappings-count': len(v['mappings']), ':services-count': len(v['services'])}
             for k, v in tiers.items() if k != 'all'},
  ':all': {':mappings-count': len(all_m), ':services-count': len(all_s),
           ':mappings-with-services': sum(1 for mp in all_m if per[mp][0])},
  ':ghidra-files': [p for p, _ in GH_FILES],
  ':ghidra-names': {':' + m: named[m] for m, _ in ARTS},
  ':static-closure-files': {':' + k: {':' + m: n for m, n in v.items()} for k, v in sizes.items()},
}
with open(os.path.join(OUT, 'roots.edn'), 'w') as f:
    f.write(';; Made by bin/bc-roots (bin/bc-roots.py) from bcprov, bcutil and bcpkix 1.86\'s sources jars at release 25\'s layer and\n'
            ';; Ghidra\'s pinned tree: not to be edited (plan/BC.md). :tiers the $Mappings and service classes ghidra.net reaches on "BC"\n'
            ';; (:tests, then :certtool with CertTool\'s commands), :all the whole set\'s counts (all-services.edn lists it),\n'
            ';; :static-closure-files the static type-name closure\'s files by artifact (an over-approximation of A3\'s cut).\n')
    f.write(edn(data) + '\n')
with open(os.path.join(OUT, 'all-services.edn'), 'w') as f:
    f.write(';; Made by bin/bc-roots: every $Mappings class BouncyCastleProvider\'s tables name (present in the sources) with the\n'
            ';; service classes its file registers by name; :absent the org.bouncycastle names of its file that name no class.\n[\n')
    for mp in all_m:
        ok, absent, _ = per[mp]
        f.write(' ' + edn({':mappings': mp, ':services': ok, **({':absent': absent} if absent else {})}, 1) + '\n')
    f.write(']\n')
# the plan's pieces: the cut's roots (bin/java-project :closure), one class a line, and j2g's roots (native-image metadata)
# G2's three modules (plan/tests-g2.edn's :add-module-files): bcprov cut from the provider, the tier's $Mappings and
# services (the recommended tier, :certtool) and Ghidra's names, the static closure of bcpkix's and bcutil's needs taken when
# they resolve; bcutil and bcpkix likewise; bcprov's resources the reflect-config below (j2g's roots, A6); each with the
# demo's patch removing its module-info.java (BC-5)
def strs(xs, ind):
    return '[' + ('\n' + ' ' * (ind + 1)).join(json.dumps(x) for x in xs) + ']'
mods = [('bcprov', ARTS[0][1], [], list(dict.fromkeys(roots_for('certtool') + named['bcprov'])), optional['bcprov'], ['$repo/plan/bc/resources']),
        ('bcutil', ARTS[1][1], ['bcprov'], named['bcutil'], optional['bcutil'], None),
        ('bcpkix', ARTS[2][1], ['bcprov', 'bcutil'], named['bcpkix'], optional['bcpkix'], None)]
with open(os.path.join(OUT, 'modules.edn'), 'w') as f:
    f.write(';; Made by bin/bc-roots (plan/BC.md): G2\'s bouncycastle modules, read by bin/test-g2 plan (plan/tests-g2.edn\'s\n'
            ';; :add-module-files). Not to be edited: change bin/bc-roots.py\'s tiers and run bin/bc-roots.\n[\n')
    for name, coord, deps, roots, opt, res in mods:
        f.write(' {:name %s :artifact %s' % (json.dumps(name), json.dumps(coord)))
        if deps: f.write(' :deps [%s]' % ' '.join(json.dumps(d) for d in deps))
        if res: f.write('\n  :resources [%s]' % ' '.join(json.dumps(r) for r in res))
        # BC-5 (queue 404): the sources jar's module-info.java removed, so javac reads the module on the class path
        f.write('\n  :patches [%s]' % json.dumps('$repo/patches/%s-1.86-module-info.patch' % name))
        f.write('\n  :closure {')
        parts = []
        if roots: parts.append(':roots ' + strs(roots, 20))
        if opt: parts.append(':optional ' + strs(opt, 23))
        f.write('\n            '.join(parts) + '}}\n')
    f.write(']\n')
meta = os.path.join(OUT, 'resources/META-INF/native-image/org.bouncycastle/bcprov-jdk18on')
os.makedirs(meta, exist_ok=True)
t = tiers['certtool']
with open(os.path.join(meta, 'reflect-config.json'), 'w') as f:
    f.write('[\n' + ',\n'.join(
        '  {"condition": {"typeReachable": "%s"}, "name": "%s", "methods": [{"name": "<init>", "parameterTypes": []}]}' % (PROV, c)
        for c in t['mappings'] + t['services']) + '\n]\n')
print('bc-roots: %d $Mappings asked (%d present, %d absent), %d in the jar (%d unlisted); services: tests %d+%d, certtool %d+%d, all %d+%d; '
      'Ghidra names %s; static closure files: tests %s, certtool %s, all %s, the program %s'
      % (len(asked), len(per), len(absent_names), len(jar_mappings), len(unlisted),
         len(tiers['tests']['mappings']), len(tiers['tests']['services']), len(t['mappings']), len(t['services']),
         len(all_m), len(all_s), {m: len(v) for m, v in named.items()}, sizes['tests'], sizes['certtool'], sizes['all'],
         sizes['program-certtool']))
