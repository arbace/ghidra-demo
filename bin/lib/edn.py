# bin/lib/edn.py: a small reader of the Clojure reader's data forms (maps, vectors, lists, sets, strings, characters,
# keywords, symbols, numbers, nil, true, false; ; comments, #_ discards, commas as whitespace), enough for j2g's
# report.edn and the demo's plans. Keywords read as ':name' strings, symbols as Sym, sets as frozensets when hashable.
import re

class Sym(str):
    pass

_tok = re.compile(r'[^\s,\[\]{}()"\\;]+')
_num = re.compile(r'^[+-]?\d+(\.\d+)?([eE][+-]?\d+)?[MN]?$')

def loads(t):
    i = 0; n = len(t)
    def ws():
        nonlocal i
        while i < n:
            c = t[i]
            if c in ' \t\r\n,': i += 1
            elif c == ';':
                j = t.find('\n', i); i = n if j < 0 else j + 1
            else: break
    def coll(end):
        nonlocal i
        out = []
        while True:
            ws()
            if i >= n: raise ValueError('eof in collection')
            if t[i] == end: i += 1; return out
            v = form()
            if v is not _discard: out.append(v)
    def string():
        nonlocal i
        i += 1; b = []
        while True:
            c = t[i]
            if c == '"': i += 1; return ''.join(b)
            if c == '\\':
                d = t[i+1]
                if d == 'u': b.append(chr(int(t[i+2:i+6], 16))); i += 6; continue
                b.append({'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f'}.get(d, d)); i += 2; continue
            j = i
            while t[j] not in '"\\': j += 1
            b.append(t[i:j]); i = j
    def form():
        nonlocal i
        ws(); c = t[i]
        if c == '{':
            i += 1; xs = coll('}')
            return {_key(xs[k]): xs[k+1] for k in range(0, len(xs), 2)}
        if c == '[': i += 1; return coll(']')
        if c == '(': i += 1; return coll(')')
        if c == '"': return string()
        if c == '#':
            d = t[i+1]
            if d == '{': i += 2; return coll('}')
            if d == '_': i += 2; form(); return _discard
            if d == '"': i += 1; return string()
            i += 1; _ = form(); return form()   # a tagged literal: its value
        if c == '\\':
            m = _tok.match(t, i + 1)
            s = m.group(0) if m and m.end() > i + 1 else t[i+1]
            i += 1 + len(s); return s
        if c == '^': i += 1; form(); return form()
        if c == "'": i += 1; return form()
        m = _tok.match(t, i); s = m.group(0); i = m.end()
        if s == 'nil': return None
        if s == 'true': return True
        if s == 'false': return False
        if _num.match(s):
            s2 = s.rstrip('MN')
            return float(s2) if ('.' in s2 or 'e' in s2 or 'E' in s2) else int(s2)
        if s.startswith(':'): return s
        return Sym(s)
    v = form()
    return v

class _D: pass
_discard = _D()

def _key(k):
    if isinstance(k, list): return tuple(_key(x) for x in k)
    if isinstance(k, dict): return tuple(sorted((a, _key(b)) for a, b in k.items()))
    return k

def load(path):
    with open(path, encoding='utf-8') as f:
        return loads(f.read())
