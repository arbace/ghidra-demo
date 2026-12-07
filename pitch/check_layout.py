# The pitch's layout check (bin/pitch): no text overlaps other text or leaves the margins; each page drawn as a wireframe PNG
# (rectangles, and words as bars of their colour) into DIR, to look at without a PDF renderer. python3 -I pitch/check_layout.py DIR
import os, sys, zlib, struct
HERE = os.path.dirname(os.path.abspath(__file__)); OUTD = sys.argv[1] if len(sys.argv) > 1 else '.tmp/pitch'
os.makedirs(OUTD, exist_ok=True); sys.path.insert(0, HERE); sys.argv = [sys.argv[0], '/dev/null']
import pdfmini
saved = {}
orig = pdfmini.Doc.save
def save(self, path): saved['doc'] = self
pdfmini.Doc.save = save
exec(open(HERE + '/make_pitch.py').read())
d = saved['doc']; S = 1.4; bad = 0
from pdfmini import width, rgb
for pn, pg in enumerate(d.pages, 1):
    boxes = []
    for it in pg.items:
        if it[0] == 'text':
            _, x, y, s, f, size, c, sp = it
            w = width(s, f, size) + sp * max(len(s) - 1, 0)
            if s.strip(): boxes.append((x, y - size * 0.21, x + w, y + size * 0.72, s))
            if x + w > 545.6 or x < 49.5: bad += 1; print('page %d: OUTSIDE the margins: %.1f..%.1f %r' % (pn, x, x + w, s[:40]))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5:
                bad += 1; print('page %d: OVERLAP %r / %r' % (pn, a[4][:30], b[4][:30]))
    # the wireframe: rects filled, words as bars of their colour
    Wp, Hp = int(595.28 * S), int(841.89 * S)
    px = bytearray(b'\xff' * (Wp * Hp * 3))
    def fill(x0, y0, x1, y1, col):
        r, g, b = (int(v * 255) for v in rgb(col))
        X0, X1 = max(0, int(x0 * S)), min(Wp, int(x1 * S)); Y0, Y1 = max(0, int(Hp - y1 * S)), min(Hp, int(Hp - y0 * S))
        row = bytes([r, g, b]) * max(0, X1 - X0)
        for yy in range(Y0, Y1): px[(yy * Wp + X0) * 3:(yy * Wp + X1) * 3] = row
    for it in pg.items:
        if it[0] == 'rect': _, x, y, w, h, c = it; fill(x, y, x + w, y + h, c)
        else:
            _, x, y, s, f, size, c, sp = it
            cx = x
            for k, word in enumerate(s.split(' ')):
                ww = width(word, f, size) + sp * max(len(word) - 1, 0)
                if word: fill(cx, y, cx + ww, y + size * (0.72 if f in ('B', 'BI') else 0.55), c)
                cx += ww + width(' ', f, size) + sp
    raw = b''.join(b'\x00' + bytes(px[r * Wp * 3:(r + 1) * Wp * 3]) for r in range(Hp))
    def chunk(t, data): return struct.pack('>I', len(data)) + t + data + struct.pack('>I', zlib.crc32(t + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', Wp, Hp, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    open('%s/wire-%d.png' % (OUTD, pn), 'wb').write(png)
print('pitch: %d pages checked; %s' % (len(d.pages), 'OVERLAPS OR OVERRUNS above' if bad else 'no overlap, nothing outside the margins'))
sys.exit(1 if bad else 0)
