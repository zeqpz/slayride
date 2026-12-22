"""Put a built scene into the game: frontend/assets/scene/<world>/ gets
  plate.webp            the painting, 2560 x 1440 (FAR soft, MID and STAGE sharp, nothing in it that moves)
  mid.webp  near.webp   the two atlases (one per canvas): what lives behind Santa, what stands in front of him
  far.webp              where the far plane shows (the far snow falls only there)
  scene.json            where everything is, the light list, the plants' meshes, bones and wind clips (base64 int16)
  plate_m.webp  plate_p.webp   a phone's flat picture, lying and upright, with the near plane and the lamps painted in
  python tools/slayride/scene/pack.py base [...]"""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
from worlds import NEAR, PLATE, AIR, DRIPS
import near as N
ART, OUT, KIT, RAW = 'art/slayride/scene/', 'frontend/assets/scene/', 'art/slayride/scene/kit/', 'art/slayride/raw/'
# where snow lies heaviest on a plant (fractions of its picture): what a hard gust may knock off
PERCH = {'pine_long': (.62, .24), 'pine_up': (.58, .24), 'holly_big': (.66, .2), 'bare': (.5, .4)}
RES = 1.12                                  # near atlas px per unit (a window 1920 wide shows it one to one, a touch soft)
b64 = lambda a, t: base64.b64encode(np.asarray(a, t).tobytes()).decode()
soften = lambda a, s: (lambda q: np.dstack([np.where(q[..., 3:] > .003, q[..., :3] / np.maximum(q[..., 3:], .003), 0), q[..., 3]]).clip(0, 1))(cv2.GaussianBlur(np.dstack([a[..., :3] * a[..., 3:], a[..., 3]]), (0, 0), s)) if s else a
tint = lambda a, t: np.dstack([a[..., :3] * np.float32(t), a[..., 3]]).clip(0, 1)


def smear(a, n):
    """Pre-smeared along its length: a box blur n px long, the shape's own colour carried with it"""
    q = np.dstack([a[..., :3] * a[..., 3:], a[..., 3]]); q = cv2.blur(q, (int(n), 1)); q = np.clip(q * 1.25, 0, 1)
    return np.dstack([np.where(q[..., 3:] > .003, q[..., :3] / np.maximum(q[..., 3:], .003), 0), q[..., 3]]).clip(0, 1)


_air = {}
def air():
    """The drawn snow, wisps, powder burst and smoke, cut once"""
    if _air: return _air
    k = key(RAW + 'p5_air.png')
    f = []
    for x in (343, 979, 1640, 2286, 2977, 3488, 4165, 4826):
        c = k[330:780, x - 20:x + 400]; ys, xs = np.nonzero(c[..., 3] > .3); f.append(c[ys.min() - 4:ys.max() + 5, xs.min() - 4:xs.max() + 5])
    _air['flakes'] = f
    _air['wisps'] = [k[1060:1760, a:b] for a, b in ((180, 1430), (1430, 2700), (2700, 3985), (3985, 5250))]
    _air['wisps'] = [w[:, np.nonzero((w[..., 3] > .3).any(0))[0].min():np.nonzero((w[..., 3] > .3).any(0))[0].max() + 1] for w in _air['wisps']]
    P = []
    for cx in (540, 1290, 2185, 3150, 4030, 4830): P.append(k[1960:2790, cx - 470:cx + 470].copy())
    P[1][:, :90, 3] = 0; P[2][:, :60, 3] = 0; P[3][:, 880:, 3] = 0; P[0][:, 800:, 3] = 0
    _air['powder'] = P
    s = key(RAW + 'p5_smoke.png')[2112:4460, 880:2200]; _air['smoke'] = fit(s, 220 / s.shape[1])
    return _air


def flake_cells(n, tone, lines=1.0):
    """Six flakes, each sharp and smeared twice, every cell 3n x n"""
    out = []
    for i in (0, 1, 3, 5, 6, 7):
        a = air()['flakes'][i]; a = fit(a, (n - 4) / max(a.shape[:2])); c = np.zeros((n, 3 * n, 4), np.float32); over(c, a, (3 * n - a.shape[1]) // 2, (n - a.shape[0]) // 2); c = recolour(c, *tone)
        out += [(f'fl{len(out) // 3}_0', c)]; out += [(out[-1][0][:-1] + '1', smear(c, n * .8))]; out += [(out[-2][0][:-1] + '2', smear(smear(c, n * .9), n * .9))]
    return out


def drop(fill, ink):
    """The old scene's inked drop (skyfx.js bead): a point at the top, a round foot, an ink edge and one glint. 22 x 34, and smeared
    down its fall"""
    K = 16; h, w = 34 * K, 22 * K; r, cx, cy = 7.6 * K, w / 2, 22 * K; t = np.linspace(0, 1, 40)[:, None]
    bez = lambda a, b, c, d: a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t ** 3
    P = lambda x, y: np.float32([x, y]); top = P(cx, 2.6 * K); R = bez(top, P(cx + r * .35, cy - r * 1.1), P(cx + r, cy - r * .5), P(cx + r, cy)); th = np.linspace(0, np.pi, 40)
    out = np.concatenate([R, np.stack([cx + r * np.cos(th), cy + r * np.sin(th)], 1), (R * [-1, 1] + [2 * cx, 0])[::-1]]).astype(np.int32)
    body = np.zeros((h, w), np.uint8); cv2.fillPoly(body, [out], 1); edge = cv2.dilate(body, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * K + 7, 2 * K + 7)))
    c = np.zeros((h, w, 3), np.float32) + np.float32(ink); f = np.float32(fill); yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]; c = np.where(body[..., None] > 0, f * (1.02 - .22 * yy ** 2), c)
    shade = np.zeros_like(body); cv2.ellipse(shade, (int(cx + r * .42), int(cy + r * .3)), (int(r * .62), int(r * .8)), 0, 0, 360, 1, -1); c = np.where((body & shade)[..., None] > 0, c * .86, c)
    g = np.zeros_like(body); cv2.ellipse(g, (int(cx - r * .36), int(cy - r * .1)), (int(r * .2), int(r * .36)), 18, 0, 360, 1, -1); c = np.where(g[..., None] > 0, 1, c)
    a = fit(np.dstack([c, edge.astype(np.float32)]), 1 / K); a = np.pad(a, ((14, 14), (0, 0), (0, 0))); return a, smear(a.transpose(1, 0, 2), 17).transpose(1, 0, 2)


def shelf(items, name, w, q, width):
    A, R = pack([(n, bleed(a, 3)) for n, a in items], width); p = f'{OUT}{w}/{name}.webp'
    Image.fromarray((A * 255 + .5).astype(np.uint8)).save(p, quality=q, method=4, alpha_quality=92); return R, A.shape


def main(w):
    os.makedirs(OUT + w, exist_ok=True); src = f'{ART}{w}/'; J = json.load(open(src + 'mid.json')); AIRW = AIR[w]; tone = AIRW['tone']
    # ---- the mid atlas
    items = [(f[:-4], load(f'{src}mid/{f}', None)) for f in sorted(os.listdir(src + 'mid'))]
    items += [(n, a) for n, a in flake_cells(20, tone)]
    if os.path.exists(src + 'stage.json'):                               # his shadow, tracks and the snow over his boots (stage.py)
        J['stage'] = json.load(open(src + 'stage.json')); items.append(('st_back', load(src + 'stage_back.png', None)))
    if J.get('chimney'): items.append(('smoke', recolour(air()['smoke'], *AIRW['smoke'])))
    if AIRW.get('wisps', 1):
        for i, a in enumerate(air()['wisps']):
            a = fit(a, 150 / a.shape[1]); a = recolour(np.pad(a, ((4, 4), (20, 20), (0, 0))), *tone); items += [(f'wisp{i}', a), (f'wisp{i}_s', smear(smear(a, 11), 11))]
    if AIRW.get('elf'):
        E = json.load(open(f'{ART}elf.json')); e = load(f'{ART}elf.png', None); J['elf'] = []
        for i, (x, y, ww, h, cx) in enumerate(E['frames'][:9]): items.append((f'elf{i}', fit(e[y:y + h, x:x + ww], .5))); J['elf'].append(round(cx / 2, 1))
    if w in DRIPS:
        d, ds = drop(*{'base': ((.84, .91, 1.), (.1, .16, .3)), 'naughty': ((.8, .76, 1.), (.1, .06, .22)), 'nog': ((1., .9, .7), (.3, .14, .1))}[w])
        items += [('drop', d), ('drop_s', ds)]; J['drips'] = [list(q) for q in DRIPS[w]]
    for n, f, sc, t in AIRW.get('mid', []): items.append((n, tint(fit(load(KIT + f + '.webp', None), sc), t)))
    g = np.mgrid[-1:1:64j, -1:1:64j]; halo = np.clip(1 - np.hypot(*g), 0, 1) ** 2.2; items.append(('halo', np.dstack([np.ones((64, 64, 3)), halo]).astype(np.float32)))
    J['mid'], s1 = shelf(items, 'mid', w, 88, 1024)
    J['midSize'] = [s1[1], s1[0]]
    # ---- the near atlas
    rig = json.load(open(src + 'rig.json')); near = NEAR[w]; items, J['pieces'], J['near'] = [], {}, dict(L=[], R=[]); done = {}
    for g in ('L', 'R', 'hang'):
        for it in near.get(g, []):
            name, r, x, y, size, turn, flip, sway = it[:8]; a, M = N.place(it, 'R' if g == 'R' else 'L', 1., (0, 0) if g != 'hang' else (0, 0))
            k = size / a.shape[0]
            if name not in done or done[name] < k: done[name] = k
            if g == 'hang': continue
            o = dict(p=name, m=[round(float(v), 5) for v in M.ravel()], sway=sway, x=x, y=y)
            if AIRW.get('clumps') and r in PERCH: o['perch'] = [round(float(v), 1) for v in M @ [PERCH[r][0] * a.shape[1], PERCH[r][1] * a.shape[0], 1]]
            J['near'][g].append(o)
    for name, k in done.items():
        a = load(KIT + name + '.webp', None); size = [a.shape[1], a.shape[0]]
        if name in (near.get('snow') or ()) : a = recolour(a, *tone)
        items.append((name, soften(tint(fit(a, k * RES), near.get('tone', (1, 1, 1))), near.get('soft', .7)))); q = rig['pieces'].get(name); o = dict(size=size)
        if q:
            o.update(bones=[[b['p']] + b['h'] for b in q['bones']], nv=len(q['v']) // 2, v=b64(np.array(q['v']) * 10, '<i2'), t=b64(q['t'], '<u2'),
                     w=b64(np.array(q['w']).reshape(-1, 3) * [1, 1, 255], '<u1'), calm=b64(np.array(q['calm'])[:, ::3] * 100, '<i2'), gust=b64(np.array(q['gust']) * 100, '<i2'), nc=len(q['calm'][0][::3]), ng=len(q['gust'][0]))
        J['pieces'][name] = o
    items += flake_cells(40, tone)
    if AIRW.get('wisps', 1):
        for i, a in enumerate(air()['wisps']):
            a = fit(a, 300 / a.shape[1]); a = recolour(np.pad(a, ((6, 6), (40, 40), (0, 0))), *tone); items += [(f'wisp{i}', a), (f'wisp{i}_s', smear(smear(a, 22), 22))]
        for i, a in enumerate(air()['powder']): items.append((f'puff{i}', recolour(fit(a, 190 / a.shape[1]), *tone)))
    for n, f, sc, t in AIRW.get('near', []): items.append((n, tint(fit(load(KIT + f + '.webp', None), sc), t)))
    for i, f in enumerate(AIRW.get('clumps', [])): c = fit(load(KIT + f + '.webp', None), .26); c = np.pad(c, ((10, 10), (34, 34), (0, 0))); items += [(f'clump{i}', c), (f'clump{i}_s', smear(c, 26))]
    if os.path.exists(src + 'bank.png'): items += [('bank', load(src + 'bank.png', None))]
    J['nearAtlas'], s2 = shelf(items, 'near', w, 86, 2048 if sum(a.shape[0] * a.shape[1] for _, a in items) > 9e5 else 1024); J['nearSize'] = [s2[1], s2[0]]
    J['air'] = AIRW['air']; J['res'] = RES; J['fps'] = rig['fps']
    json.dump(J, open(f'{OUT}{w}/scene.json', 'w'), separators=(',', ':'))
    # ---- the plate and the far mask
    pl = Image.open(src + 'plate.png').convert('RGB'); pl.resize((2560, 1440), Image.LANCZOS).save(f'{OUT}{w}/plate.webp', quality=86, method=5)
    Image.open(src + 'far.png').convert('L').resize((480, 270), Image.BOX).convert('RGB').save(f'{OUT}{w}/far.webp', lossless=True)
    print(w, 'mid', s1[:2], 'near', s2[:2], {f: f'{os.path.getsize(f"{OUT}{w}/{f}") / 1024:.0f} KB' for f in sorted(os.listdir(OUT + w))})


if __name__ == '__main__':
    for w in sys.argv[1:]: main(w)
