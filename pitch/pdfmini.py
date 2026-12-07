# A minimal PDF writer for the pitch (pitch/make_pitch.py): the standard fonts (Helvetica, Courier) with WinAnsi encoding,
# filled shapes, rich-text paragraphs (**bold**), URI links. Python standard library only.
import zlib
HELV = {32:278,33:278,34:355,35:556,36:556,37:889,38:667,39:191,40:333,41:333,42:389,43:584,44:278,45:333,46:278,47:278,
 48:556,49:556,50:556,51:556,52:556,53:556,54:556,55:556,56:556,57:556,58:278,59:278,60:584,61:584,62:584,63:556,64:1015,
 65:667,66:667,67:722,68:722,69:667,70:611,71:778,72:722,73:278,74:500,75:667,76:556,77:833,78:722,79:778,80:667,81:778,
 82:722,83:667,84:611,85:722,86:667,87:944,88:667,89:667,90:611,91:278,92:278,93:278,94:469,95:556,96:333,97:556,98:556,
 99:500,100:556,101:556,102:278,103:556,104:556,105:222,106:222,107:500,108:222,109:833,110:556,111:556,112:556,113:556,
 114:333,115:500,116:278,117:556,118:500,119:722,120:500,121:500,122:500,123:334,124:260,125:334,126:584,
 0x85:1000,0x91:222,0x92:222,0x93:333,0x94:333,0x95:350,0x96:556,0x97:1000,0xA0:278,0xB7:278,0xD7:584}
HELVB = {32:278,33:333,34:474,35:556,36:556,37:889,38:722,39:238,40:333,41:333,42:389,43:584,44:278,45:333,46:278,47:278,
 48:556,49:556,50:556,51:556,52:556,53:556,54:556,55:556,56:556,57:556,58:333,59:333,60:584,61:584,62:584,63:611,64:975,
 65:722,66:722,67:722,68:722,69:667,70:611,71:778,72:722,73:278,74:556,75:722,76:611,77:833,78:722,79:778,80:667,81:778,
 82:722,83:667,84:611,85:722,86:667,87:944,88:667,89:667,90:611,91:333,92:278,93:333,94:584,95:556,96:333,97:556,98:611,
 99:556,100:611,101:556,102:333,103:611,104:611,105:278,106:278,107:556,108:278,109:889,110:611,111:611,112:611,113:611,
 114:389,115:556,116:333,117:611,118:556,119:778,120:556,121:556,122:500,123:389,124:280,125:389,126:584,
 0x85:1000,0x91:278,0x92:278,0x93:500,0x94:500,0x95:350,0x96:556,0x97:1000,0xA0:278,0xB7:278,0xD7:584}
FONTS = {'R': ('Helvetica', HELV), 'B': ('Helvetica-Bold', HELVB), 'I': ('Helvetica-Oblique', HELV),
         'BI': ('Helvetica-BoldOblique', HELVB), 'M': ('Courier', None)}
FKEY = {'R': 'F1', 'B': 'F2', 'I': 'F3', 'BI': 'F4', 'M': 'F5'}

def enc(s): return s.encode('cp1252')
def width(s, f, size):
    tab = FONTS[f][1]
    if tab is None: return 0.6 * size * len(enc(s))
    return sum(tab.get(b, 556) for b in enc(s)) * size / 1000.0
def esc(b): return b.replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)')
def rgb(h): h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))

class Page:
    def __init__(self, doc): self.doc, self.ops, self.links, self.items = doc, [], [], []
    def op(self, s): self.ops.append(s if isinstance(s, bytes) else s.encode('latin-1'))
    def fill(self, c): r, g, b = rgb(c); self.op('%.3f %.3f %.3f rg' % (r, g, b))
    def stroke(self, c): r, g, b = rgb(c); self.op('%.3f %.3f %.3f RG' % (r, g, b))
    def rect(self, x, y, w, h, c, r=0):
        self.items.append(('rect', x, y, w, h, c)); self.fill(c)
        if r <= 0: self.op('%.2f %.2f %.2f %.2f re f' % (x, y, w, h)); return
        k = 0.5523 * r
        self.op('%.2f %.2f m %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c '
                '%.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c f' % (
            x + r, y, x + w - r, y, x + w - r + k, y, x + w, y + r - k, x + w, y + r, x + w, y + h - r,
            x + w, y + h - r + k, x + w - r + k, y + h, x + w - r, y + h, x + r, y + h, x + r - k, y + h, x, y + h - r + k,
            x, y + h - r, x, y + r, x, y + r - k, x + r - k, y, x + r, y))
    def line(self, x1, y1, x2, y2, c, w=0.6):
        self.stroke(c); self.op('%.2f w %.2f %.2f m %.2f %.2f l S' % (w, x1, y1, x2, y2))
    def text(self, x, y, s, f='R', size=10, c='#000000', spacing=0, align='left'):
        if align != 'left':
            w = width(s, f, size) + spacing * max(len(s) - 1, 0)
            x = x - w if align == 'right' else x - w / 2
        self.items.append(('text', x, y, s, f, size, c, spacing))
        r, g, b = rgb(c)
        self.op(b'BT /%s %.2f Tf %.3f %.3f %.3f rg %.2f Tc %.2f %.2f Td (%s) Tj ET' % (
            FKEY[f].encode(), size, r, g, b, spacing, x, y, esc(enc(s))))
    def link(self, x, y, w, h, uri): self.links.append((x, y, w, h, uri))

def runs(markup, base='R'):
    # **bold** and _italic_ markers (no nesting): a list of (text, font)
    out, f, buf, i = [], base, '', 0
    bold = {'R': 'B', 'I': 'BI', 'B': 'B', 'BI': 'BI'}
    while i < len(markup):
        if markup.startswith('**', i):
            if buf: out.append((buf, f)); buf = ''
            f = bold[base] if f == base else base; i += 2; continue
        buf += markup[i]; i += 1
    if buf: out.append((buf, f))
    return out

def wrap(markup, wmax, size, base='R'):
    # words keep their fonts (a word may span runs: "**6 of 6**,"); greedy lines of (text, font) pieces
    words, cur_word = [], []
    for t, f in runs(markup, base):
        for j, p in enumerate(t.split(' ')):
            if j > 0: words.append(cur_word); cur_word = []
            if p: cur_word.append((p, f))
    words.append(cur_word)
    lines, cur, curw = [], [], 0.0
    sp = width(' ', 'R', size)
    for w in (w for w in words if w):
        ww = sum(width(t, f, size) for t, f in w)
        if cur and curw + sp + ww > wmax: lines.append(cur); cur, curw = [], 0.0
        if cur: cur.append((' ', w[0][1])); curw += sp
        cur.extend(w); curw += ww
    if cur: lines.append(cur)
    return lines

def para(pg, x, y, markup, wmax, size=10, lead=None, c='#222222', base='R', bold_c=None):
    lead = lead or size * 1.42
    for ln in wrap(markup, wmax, size, base):
        cx = x
        for t, f in ln:
            pg.text(cx, y, t, f, size, bold_c if (bold_c and f in ('B', 'BI')) else c); cx += width(t, f, size)
        y -= lead
    return y

class Doc:
    def __init__(self, w=595.28, h=841.89, title='', author='', date=None):
        # date: the PDF's CreationDate, 'YYYYMMDD', fixed so that the same source gives the same bytes; None: no date
        self.w, self.h, self.pages, self.title, self.author, self.date = w, h, [], title, author, date
    def page(self): p = Page(self); self.pages.append(p); return p
    def save(self, path):
        objs = []
        def add(b): objs.append(b); return len(objs)
        cat = add(None); pages = add(None)
        fonts = {k: add(b'<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>' % FONTS[k][0].encode())
                 for k in ('R', 'B', 'I', 'BI', 'M')}
        res = b'<< /Font << ' + b' '.join(b'/%s %d 0 R' % (FKEY[k].encode(), n) for k, n in fonts.items()) + b' >> >>'
        kids = []
        for p in self.pages:
            data = zlib.compress(b'\n'.join(p.ops), 9)
            cs = add(b'<< /Length %d /Filter /FlateDecode >>\nstream\n' % len(data) + data + b'\nendstream')
            annots = [add(b'<< /Type /Annot /Subtype /Link /Rect [%.2f %.2f %.2f %.2f] /Border [0 0 0] /A << /S /URI /URI (%s) >> >>'
                          % (x, y, x + w, y + h, esc(enc(u)))) for x, y, w, h, u in p.links]
            ann = (b' /Annots [' + b' '.join(b'%d 0 R' % a for a in annots) + b']') if annots else b''
            kids.append(add(b'<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %.2f %.2f] /Resources %s /Contents %d 0 R%s >>'
                            % (pages, self.w, self.h, res, cs, ann)))
        objs[cat - 1] = b'<< /Type /Catalog /Pages %d 0 R >>' % pages
        objs[pages - 1] = b'<< /Type /Pages /Kids [' + b' '.join(b'%d 0 R' % k for k in kids) + b'] /Count %d >>' % len(kids)
        date = (b' /CreationDate (D:%s000000Z)' % self.date.encode()) if self.date else b''
        info = add(b'<< /Title (%s) /Author (%s) /Creator (pdfmini)%s >>' % (esc(enc(self.title)), esc(enc(self.author)), date))
        out = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'); offs = []
        for i, b in enumerate(objs, 1):
            offs.append(len(out)); out += b'%d 0 obj\n' % i + b + b'\nendobj\n'
        x = len(out)
        out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + b''.join(b'%010d 00000 n \n' % o for o in offs)
        out += b'trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, cat, info, x)
        open(path, 'wb').write(out)
