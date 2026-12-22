"""The flat pictures of a scene:
  plate_s.webp  1600 x 900, the plate alone, for a small desktop window (the 400 x 225 pop-out)
  plate_m.webp  1600 x 900, a phone on its side: everything painted in - clouds, lamps, bushes (raised, the crop eats the foot)
  plate_p.webp  1080 x 2340, a phone upright: composed for it - the scene's sky and cabin (or its moon) in the quarter over the
                board, and under the board near snowbanks and the bushes, drawn at their full size. The join between the
                two lies behind the board
  python tools/slayride/scene/phone.py base snowed naughty stash nog"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
from worlds import NEAR, AIR
import near as N
OUT, ART = 'frontend/assets/scene/', os.environ.get('SCENE_ART', 'art/slayride/scene/')     # (SCENE_ART: a build kept elsewhere)
ONLY_M = '--only-m' in sys.argv
# the window of the plate an upright phone sees over its board (its left edge, plate units), and the ground it stands on
UP = {'base': 40, 'snowed': 30, 'naughty': 894, 'stash': 0, 'nog': 20}


def lived(w):
    """The plate with what lives in it at rest: 3840 x 2160"""
    a = load(f'{ART}{w}/plate.png')[..., :3].copy(); J = json.load(open(f'{ART}{w}/mid.json'))
    for it in [dict(s=c['s'], at=c['at']) for c in J['clouds']] + J['swing']:
        s = load(f'{ART}{w}/mid/{it["s"]}.png', None)
        if it.get('glow'):
            g = load(f'{ART}{w}/mid/{it["glow"]}.png', None); x, y, ww, h = (int(round(v * 2)) for v in it['gat']); g = cv2.resize(g, (ww, h), interpolation=cv2.INTER_CUBIC).clip(0, 1)
            x0, y0 = max(0, x), max(0, y); q = g[y0 - y:, x0 - x:]; d = a[y0:y0 + q.shape[0], x0:x0 + q.shape[1]]; q = q[:d.shape[0], :d.shape[1]]; d[...] = np.clip(d + q[..., :3] * q[..., 3:], 0, 1)
        x, y, ww, h = it['at']; over(a, cv2.resize(s, (round(ww * 2), round(h * 2)), interpolation=cv2.INTER_CUBIC).clip(0, 1), round(x * 2), round(y * 2))
    return a


def put(a, n): return over(a, n, 0, 0)


def raised(n, up, foot=78):
    """The near plane lifted `up` px: the lowest `foot` px of its snowbanks are drawn out to reach the frame again, so their
    outlines go on curving down the way they were drawn (it used to be the last row repeated: stripes)"""
    H, W = n.shape[:2]; o = np.zeros_like(n); o[:H - up - foot] = n[up:H - foot]
    q = n[H - foot:].copy(); q[..., :3] *= q[..., 3:]; q = cv2.resize(q, (W, up + foot), interpolation=cv2.INTER_CUBIC).clip(0, 1); q[..., :3] = np.where(q[..., 3:] > .004, q[..., :3] / np.maximum(q[..., 3:], .004), 0).clip(0, 1)
    o[H - up - foot:] = q; return o


smooth = lambda t: t * t * (3 - 2 * t)


def upright(w, a):
    W0, H0 = 1080, 2340; s = 1080 / 1026 / 2; out = np.zeros((H0, W0, 3), np.float32); tone = AIR[w]['tone']
    top = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); x = round(UP[w] * s * 2); top = top[:, x:x + W0]; out[:top.shape[0]] = top; y = top.shape[0]
    if w == 'stash':                                                      # the cellar's own flagstones, at their drawn size
        f = a[1530:2160, 760:1840]; h = f.shape[0]
        gain = top[-200:].mean((0, 1)) / np.maximum(f[:200].mean((0, 1)), .02)            # (it starts in the light the picture ends in)
        y1, k = y - 220, 0
        while y1 < H0:                                                     # tile under tile, each melted 90 px into the one before (the first: 220)
            q = (f if k % 2 == 0 else f[::-1]).copy(); n = 220 if k == 0 else 90
            if k == 0: q *= gain + (1 - gain) * np.linspace(0, 1, h, dtype=np.float32)[:, None, None] ** .7
            m = np.ones((h, 1, 1), np.float32); m[:n, 0, 0] = smooth(np.arange(n, dtype=np.float32) / n); d = out[y1:y1 + h]; d[...] = (q * m)[:d.shape[0]] + d * (1 - m[:d.shape[0]]); y1 += h - 90; k += 1
        g = np.linspace(1, .72, H0 - y, dtype=np.float32)[:, None, None]; out[y:] *= g
    else:
        last = top[-60:].mean((0, 1)); lo = np.float32(tone[1]) * NEAR[w].get('tone', (1, 1, 1)); g = np.linspace(0, 1, H0 - y, dtype=np.float32)[:, None, None] ** .8; out[y:] = last * (1 - g) + lo * .8 * g
        banks = [('02', 1052, .5, .84, 0), ('01', 1230, .52, .82, 1), ('00', 1420, .56, .84, 1), ('01', 1620, .6, .88, 0), ('02', 1790, .62, .92, 1), ('00', 1905, .72, .96, 0), ('01', 2060, .78, 1., 0)]
        for name, yy, k, v, flip in banks:
            d = recolour(load(f'{N.KIT}drift_{name}.webp', None), *tone); d = fit(d, k * 1.0); d = d[:, ::-1].copy() if flip else d; d[..., :3] *= np.float32(NEAR[w].get('tone', (1, 1, 1))) * v
            xx = 0 if (name == '00') != bool(flip) else W0 - d.shape[1]
            if name == '02': xx = (W0 - d.shape[1]) // 2
            over(out, d, xx, yy); foot = yy + d.shape[0]
            low = np.nonzero(d[..., 3].min(1) > .97)[0]; low = low[-1] if len(low) else d.shape[0] - 8; foot = yy + low
            if foot < H0:                                                 # the bank goes on down, plain, to the next one
                flat = np.median(d[low - 40:low, :, :3].reshape(-1, 3), 0); n = min(96, low); r = smooth(np.arange(n, dtype=np.float32) / n)[:, None, None]
                z = out[foot - n:foot]; z[...] = z * (1 - r) + flat * r; out[foot:] = flat                 # (melted into the plain, no line where the drawing stops)
    return out


for w in [v for v in sys.argv[1:] if v[0] != '-']:
    if not ONLY_M: Image.open(f'{ART}{w}/plate.png').convert('RGB').resize((1600, 900), Image.LANCZOS).save(f'{OUT}{w}/plate_s.webp', quality=84, method=4)
    a = lived(w); m = cv2.resize(a, (1920, 1080), interpolation=cv2.INTER_AREA); n = N.compose(w); n = n if w == 'stash' else raised(n, 92); put(m, n)        # (coins cannot be drawn out: they stay at the foot)
    save(cv2.resize(m, (1600, 900), interpolation=cv2.INTER_AREA), f'{OUT}{w}/plate_m.webp', quality=80, method=4)
    if ONLY_M: continue
    p = upright(w, a); n = N.compose(w, size=(1080, 2340), s=1.18, narrow=True); put(p, n); save(p, f'{OUT}{w}/plate_p.webp', quality=78, method=4); save(cv2.resize(p, (540, 1170), interpolation=cv2.INTER_AREA), f'qa/shots/scenes/up_{w}.png')
    print(w, {f: f'{os.path.getsize(f"{OUT}{w}/{f}") / 1024:.0f} KB' for f in ('plate_s.webp', 'plate_m.webp', 'plate_p.webp')}, flush=True)
