"""The win screens' ice (owner, 2026-12-22: "make the win background better and the number background better ... more unique shapes
similar to a ice explosion or iceberg kind of not just round and basic").

  icebergs  i1_slab_a / i1_slab_b (jobs/i1_ice.json): a broken iceberg split open into one dark face the figure stands in.
            One for every length of figure, none of them stretched: the band over the face and the band under it are cut
            into their own blocks ALONG THE INK between two blocks (the darkest path from the outline to the face), and
            blocks of the other drawing are set in between -> assets/win/berg_<1-5>.webp, shortest first
  bursts    i1_burst_b (BIG, EPIC, TOTAL), i1_burst_a (MEGA's two lines) -> assets/win/burst_wide.webp, burst_tall.webp
  numbers   where each dark face lies in its picture -> const ICE in frontend/index.html, read by numPlate

  python tools/slayride/install_ice.py [--sheet OUT.jpg]"""
import json, os, sys
import cv2, numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(ROOT, 'tools/slayride/install_win_art.py'), encoding='utf-8').read(); W_ = {'__file__': os.path.join(ROOT, 'tools/slayride/install_win_art.py')}
exec(compile(src[:src.index('def join(')], 'install_win_art', 'exec'), W_)      # its key, trim, even
RAW, OUT = os.path.join(ROOT, 'art/slayride/raw'), os.path.join(ROOT, 'frontend/assets/win')
NAVY = np.float32([21, 38, 82]); SC = .5


def cut(name):
    a = np.asarray(Image.open(f'{RAW}/{name}.png').convert('RGB')).astype(np.float32); a = W_['trim'](W_['key'](a)); a[..., :3] = np.where(a[..., 3:] > 0, a[..., :3], 0)
    rim = cv2.dilate((a[..., 3] < 250).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0                     # the key's pink left in the outline's edge -> ink
    pink = rim & (np.minimum(a[..., 0], a[..., 2]) - a[..., 1] > 14); a[pink, :3] = a[pink, 1:2] * np.float32([.9, 1, 1.25]); return a


def face(a):
    """the dark opening (its ink edge left to the ice)"""
    d = ((a[..., :3].max(2) < 112) & (a[..., 3] > 250)).astype(np.uint8); d = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((31, 31), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(d); m = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(m, cs, -1, 1, -1); return cv2.erode(m, np.ones((15, 15), np.uint8))


class Slab:
    def __init__(s, name):
        s.name = name; s.a = cut(name); s.m = face(s.a); ys, xs = np.nonzero(s.m); s.box = [xs.min(), ys.min(), xs.max() + 1, ys.max() + 1]; s.mid = (s.box[1] + s.box[3]) // 2
        s.ice = s.a.copy(); s.ice[..., 3] *= 1 - cv2.GaussianBlur(s.m.astype(np.float32), (0, 0), 1)
        s.lum = np.where(s.a[..., 3] > 200, s.a[..., :3].mean(2), 60.)

    def seam(s, x, top, r=70):
        """the darkest path between the outline and the face near x: one x a row, over the whole band"""
        y0, y1 = (0, s.mid) if top else (s.mid, s.a.shape[0]); L = cv2.GaussianBlur(s.lum[y0:y1, x - r:x + r].astype(np.float32), (0, 0), 1.2) + np.abs(np.arange(-r, r)) * .25
        C = L.copy(); 
        for y in range(1, len(C)):
            p = np.pad(C[y - 1], 2, constant_values=1e9); C[y] += np.min([p[i:i + 2 * r] + abs(i - 2) * 6 for i in range(5)], 0)
        j = int(np.argmin(C[-1])); path = [j]
        for y in range(len(C) - 1, 0, -1):
            lo = max(0, j - 2); hi = min(2 * r, j + 3); j = lo + int(np.argmin(C[y - 1, lo:hi] + np.abs(np.arange(lo, hi) - j) * 6)); path.append(j)
        path = np.array(path[::-1]) + x - r; col = s.m[y0:y1, :]
        rows = [i for i in range(len(path)) if col[i, min(max(path[i], 0), col.shape[1] - 1)]]; edge = (rows[0] if top else rows[-1]) + y0 if rows else s.mid
        return path, edge


LEVEL = {'i1_slab_a': {True: (1246, 1758, 2048), False: (1159, 1584, 1729)}, 'i1_slab_b': {True: (950, 1186, 1402, 1788), False: (969, 1242, 1534, 1835)}}      # joints, for the height of the inner edge


def band(top, parts, total, H, mid):
    """one band: parts [(slab, x left or None, x right or None)], laid left to right so that they fill `total` px; the
    slack is taken up by letting each block slide a little under the next. The other drawing's blocks are set level with these."""
    q = []
    for s, x0, x1 in parts:
        a = s.seam(x0, top) if x0 is not None else None; b = s.seam(x1, top) if x1 is not None else None; W = s.a.shape[1]
        q.append((s, a, b, float(np.mean(a[0])) if a else 0, float(np.mean(b[0])) if b else W))
    raw = sum(r - l for *_, l, r in q); lap = (raw - total) / max(1, len(q) - 1); assert -34 <= lap < 95, f'{"top" if top else "foot"}: {raw:.0f} for {total}: lap {lap:.0f}'
    out = np.zeros((H, total, 4), np.float32); x = 0.; ext = None; home = parts[0][0]; lvl = lambda s: np.median([s.seam(v, top)[1] for v in LEVEL[s.name][top]])
    for i, (s, a, b, l, r) in enumerate(q):
        h, w = s.a.shape[:2]; y0, y1 = (0, s.mid) if top else (s.mid, h); im = s.ice[y0:y1].copy(); X = np.arange(w)[None]
        if a is not None:
            pa = a[0][:, None]; im[..., 3] *= np.clip(X - pa + 3, 0, 1); ink = np.clip(1 - np.abs(X - pa - 2) / 5.5, 0, 1)[..., None] * (im[..., 3:] > 0)     # its own edge, inked where it lies on the block before it
            im[..., :3] = im[..., :3] * (1 - ink * .92)
        if b is not None: im[..., 3] *= np.clip(b[0][:, None] + 60 - X, 0, 1)      # it goes on a little under the next one
        dy = 0 if s is home else int(round(lvl(home) - lvl(s)))
        dx = int(round(x - l)); yy = y0 + dy
        ys0, ys1 = max(0, yy), min(H, yy + im.shape[0]); xs0, xs1 = max(0, dx), min(total, dx + w); p = im[ys0 - yy:ys1 - yy, xs0 - dx:xs1 - dx]; t = out[ys0:ys1, xs0:xs1]; al = p[..., 3:] / 255
        if ext is not None:                                                        # what went on under this one shows only where this one covers it
            cov = np.zeros((H, total), np.uint8); cov[ys0:ys1, xs0:xs1] = p[..., 3] > 128; out[..., 3] *= 1 - ext * (1 - cv2.dilate(cov, np.ones((7, 7), np.uint8)))
        A0 = t[..., 3:] / 255; A1 = al + A0 * (1 - al); t[..., :3] = np.where(A1 > 0, (p[..., :3] * al + t[..., :3] * A0 * (1 - al)) / np.maximum(A1, 1e-4), 0); t[..., 3:] = A1 * 255
        if b is not None: ext = np.zeros((H, total), np.float32); ext[ys0:ys1, xs0:xs1] = (X > b[0][:, None] + 2)[ys0 - yy:ys1 - yy, xs0 - dx:xs1 - dx]
        x += r - l - lap
    return out


def berg(top, foot, extra, A):
    H, W = A.a.shape[0], A.a.shape[1] + extra; t, f = band(True, top, W, H, A.mid), band(False, foot, W, H, A.mid)
    ice = np.zeros((H, W, 4), np.float32); ice[:] = t; al = f[..., 3:] / 255; A0 = ice[..., 3:] / 255; A1 = al + A0 * (1 - al)
    ice[..., :3] = np.where(A1 > 0, (f[..., :3] * al + ice[..., :3] * A0 * (1 - al)) / np.maximum(A1, 1e-4), 0); ice[..., 3:] = A1 * 255
    x0, y0, x1, y1 = A.box; x1 += extra
    if extra:                                                                       # hairs of ink left standing in the air where a block was cut away
        el = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n)); o = cv2.dilate(cv2.morphologyEx((ice[..., 3] > 128).astype(np.uint8), cv2.MORPH_OPEN, el(13)), el(13)); o[:, :x0] = 1; o[:, x1:] = 1; ice[..., 3] *= o
    # the face: everything the ice closes round, navy, darker under the ice's edge, a little lighter across the middle
    free = (ice[..., 3] < 128).astype(np.uint8); near = cv2.dilate(1 - free, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45)))       # (a chink between two blocks does not let it out)
    ff = 1 - near; cv2.floodFill(ff, np.zeros((H + 2, W + 2), np.uint8), (W // 2, A.mid), 2); g = (ff == 2).astype(np.uint8); assert not g[0].any() and not g[-1].any() and not g[:, 0].any(), 'the ice does not close'
    g = cv2.dilate(g, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61))) & free; g = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    k = cv2.dilate(g, np.ones((9, 9), np.uint8)); d = cv2.distanceTransform(g, cv2.DIST_L2, 5); lit = np.clip(d / 90, 0, 1); lit = lit * lit * (3 - 2 * lit); yy = np.linspace(0, 1, H)[:, None]
    col = NAVY * (.40 + .66 * lit * (1.08 - .3 * np.clip((yy - y0 / H) / ((y1 - y0) / H), 0, 1)))[..., None]
    al = ice[..., 3:] / 255; out = np.dstack([ice[..., :3] * al + col * (1 - al), np.maximum(ice[..., 3], k * 255)]); ys, xs = np.nonzero(cv2.erode(g, np.ones((9, 9), np.uint8)))
    rows = [y for y in range(ys.min(), ys.max()) if g[y, x0 + 90:x1 - 90].mean() > .97]                    # the straight part of the face, clear of every point of ice
    return out, [int(x0 + 20), rows[0], int(x1 - 20), rows[-1] + 1]


def shade(im, dy, soft, a):
    """its shadow, baked: what stands behind it is a step darker along its edge (the light is upper left)"""
    p = np.asarray(im).astype(np.float32); al = p[..., 3] / 255; s = np.roll(np.roll(al, dy, 0), dy // 3, 1); s[:dy] = 0
    s = np.maximum(cv2.GaussianBlur(s, (0, 0), soft) * a, cv2.GaussianBlur(cv2.dilate(al, np.ones((5, 5), np.uint8)), (0, 0), 1.5) * .8 * (al > .02)); o = al + s * (1 - al)
    c = (p[..., :3] * al[..., None] + np.float32([9, 13, 34]) * (s * (1 - al))[..., None]) / np.maximum(o, 1e-3)[..., None]
    return Image.fromarray(np.dstack([c, o * 255]).round().clip(0, 255).astype(np.uint8), 'RGBA')


def main():
    A, B = Slab('i1_slab_a'), Slab('i1_slab_b'); pics, info = [], []
    PLAN = [([(A, None, 1246), (A, 1758, None)], [(A, None, 1159), (A, 1729, None)], -540),
            ([(A, None, None)], [(A, None, None)], 0),
            ([(A, None, 1246), (B, 1186, 1788), (A, 1246, None)], [(A, None, 1159), (B, 1242, 1835), (A, 1159, None)], 540),
            ([(A, None, 1246), (B, 950, 1788), (A, 1758, 2048), (A, 1246, None)], [(A, None, 1159), (B, 1242, 1835), (A, 1159, 1729), (A, 1159, None)], 1080),
            ([(A, None, 1246), (B, 950, 1788), (A, 1246, 2048), (B, 1402, 1788), (A, 1246, None)], [(A, None, 985), (B, 969, 1835), (A, 985, 1729), (B, 1534, 1835), (A, 985, None)], 1860)]
    os.makedirs(OUT, exist_ok=True)
    for i, (t, f, e) in enumerate(PLAN):
        p, q = berg(t, f, e, A); H, W = p.shape[:2]; im = Image.fromarray(p.round().clip(0, 255).astype(np.uint8), 'RGBA').resize((round(W * SC), round(H * SC)), Image.LANCZOS)
        im = shade(im, 9, 7, .62); im.save(f'{OUT}/berg_{i + 1}.webp', quality=88, method=6); pics.append(im); info.append(dict(ar=round(W / H, 4), face=[round(q[0] / W, 4), round(q[1] / H, 4), round(q[2] / W, 4), round(q[3] / H, 4)], shape=round((q[2] - q[0]) / (q[3] - q[1]), 3)))
    bursts = {}
    for n, o in (('i1_burst_b', 'burst_wide'), ('i1_burst_a', 'burst_tall')):
        a = cut(n); m = face(a); ys, xs = np.nonzero(m); H, W = m.shape; im = Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA').resize((1400, round(H * 1400 / W)), Image.LANCZOS)
        im = shade(im, 12, 9, .78); im.save(f'{OUT}/{o}.webp', quality=87, method=6); pics.append(im); bursts[o] = dict(ar=round(W / H, 4), face=[round(xs.min() / W, 4), round(ys.min() / H, 4), round((xs.max() + 1) / W, 4), round((ys.max() + 1) / H, 4)])
    H_ = os.path.join(ROOT, 'frontend/index.html'); h = open(H_, encoding='utf-8', newline='').read(); a, b = h.index('/* ICE-BEGIN */') + 15, h.index('/* ICE-END */')
    open(H_, 'w', encoding='utf-8', newline='').write(h[:a] + '\r\nconst ICE = ' + json.dumps(info) + ';\r\n' + h[b:])
    print(json.dumps(dict(bergs=info, bursts=bursts), indent=0)); print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in sorted(os.listdir(OUT))})
    if '--sheet' in sys.argv:
        s = Image.new('RGB', (1900, 2100), (84, 74, 110)); y = 0
        for im in pics[:5]: c = im.copy(); c.thumbnail((1500, 300)); s.paste(c, (10, y), c); y += c.height + 8
        for i, im in enumerate(pics[5:]): c = im.copy(); c.thumbnail((900, 600)); s.paste(c, (10 + i * 940, y), c)
        s.crop((0, 0, 1900, min(2100, y + 540))).save(sys.argv[sys.argv.index('--sheet') + 1], quality=88)


main()
