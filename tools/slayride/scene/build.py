"""Build a scene's pictures from its painting: the plate (FAR softened, moving things taken out, props where the player
sees them), the MID atlas (clouds, hanging lamps, the unlit look of every light and its bloom), the mask the far snow falls
behind, and scene.json. The near plane is near.py + windrig.py; pack.py puts both atlases in frontend/assets/scene.
  python tools/slayride/scene/build.py base [--soft 1.6]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
from worlds import PLATE
RAW, ART = 'art/slayride/raw/', 'art/slayride/scene/'
K = 2                                     # working px per plate unit
smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
blur = lambda a, s: cv2.GaussianBlur(a, (0, 0), s) if s > 0 else a


def sub(a, r, k=K):
    x, y, w, h = (int(round(v * k)) for v in r); return a[max(0, y):y + h, max(0, x):x + w]


def rectmask(r, feather, shape):
    m = np.zeros(shape[:2], np.float32); x, y, w, h = (int(round(v * K)) for v in r)
    m[max(0, y):y + h, max(0, x):x + w] = 1
    return blur(cv2.copyMakeBorder(m, 40, 40, 40, 40, cv2.BORDER_REPLICATE), feather)[40:-40, 40:-40] if feather else m


def fill(m, close=9):
    """A solid matte: close small gaps and fill what is enclosed (snow on a sleigh is as white as the snow behind it)"""
    b = (m > .35).astype(np.uint8); b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close, close)))
    cs, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cs = [c for c in cs if cv2.contourArea(c) > 900]
    o = np.zeros_like(b); cv2.drawContours(o, cs, -1, 1, -1)
    return np.maximum(m * (cv2.dilate(o, np.ones((5, 5), np.uint8)) > 0), blur(cv2.erode(o, np.ones((3, 3), np.uint8)).astype(np.float32), .9))


def whole(m):
    """One solid thing: the biggest connected drawing in a matte, its holes filled, loose scraps of ground dropped"""
    b = cv2.morphologyEx((m > .5).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))); b = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
    cs, hi = cv2.findContours(cv2.dilate(b, np.ones((3, 3), np.uint8)), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); o = np.zeros_like(b)
    cv2.drawContours(o, cs, -1, 1, -1)
    for c, q in zip(cs, hi[0]):
        if q[3] >= 0 and cv2.contourArea(c) > 420: cv2.drawContours(o, [c], -1, 0, -1)          # a real gap (between the runners) stays open
    return blur(cv2.erode(o, np.ones((3, 3), np.uint8)).astype(np.float32), .8)


def parts_of(m, share=.07):
    """A hanging thing's matte: every sizeable drawing in it, solid (a chain stays in two where a garland crosses it)"""
    m = fill(m, 7); n, lab, st, _ = cv2.connectedComponentsWithStats((m > .4).astype(np.uint8)); big = max(st[1:, 4])
    keep = np.isin(lab, [i for i in range(1, n) if st[i, 4] > big * share]).astype(np.uint8); return m * cv2.dilate(keep, np.ones((3, 3), np.uint8))


def stand(base, a, x, foot, P):
    """Set a cut thing down on the snow, its foot at (x, foot): its shadow first - one flat, hard-edged pool thrown a little
    to the right and toward us, in the scene's own shadow colour - then the thing"""
    ys, xs = np.nonzero(a[..., 3] > .5); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; h, w = a.shape[:2]; X, Y = round(x * K - w / 2), round(foot * K - h)
    sh = cv2.warpAffine(a[..., 3], np.float32([[1, -.34, .34 * h + 4], [0, .15, h * .86]]), (w + h // 2 + 20, h + 24)); sh = blur(cv2.morphologyEx((sh > .4).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))).astype(np.float32), 11)
    over(base, np.dstack([np.full(sh.shape + (3,), P.get('shadow', (.26, .22, .46)), np.float32), smooth(sh, .44, .56) * .4]), X, Y); over(base, a, X, Y)


def farmask(P, img):
    """Where the far plane shows (sky, hills): everything above the ground line that is not the near pines, cabin, post"""
    h, w = 540, 960; small = (cv2.resize(img[..., :3], (w, h), interpolation=cv2.INTER_AREA) * 255).astype(np.uint8)
    mid = np.zeros((h, w), np.uint8)
    for poly in P['far']: cv2.fillPoly(mid, [np.int32(np.float32(poly) / 2)], 1)
    mid[P['ground'] // 2:] = 1
    k = np.ones((13, 13), np.uint8)
    g = np.where(cv2.erode(mid, k), cv2.GC_FGD, np.where(cv2.dilate(mid, k), cv2.GC_PR_FGD, cv2.GC_BGD)).astype(np.uint8)
    g[(cv2.dilate(mid, k) == 1) & (mid == 0)] = cv2.GC_PR_BGD
    cv2.grabCut(small[..., ::-1].copy(), g, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
    m = np.isin(g, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m); m = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 500]).astype(np.uint8)
    return 1 - cv2.resize(m.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)      # 1 = far


def main(w, soft):
    P = PLATE[w]; out = f'{ART}{w}/'; os.makedirs(out, exist_ok=True)
    lit = load(f'{RAW}{P["lit"]}.png')[..., :3]
    clean = load(f'{RAW}{P["clean"]}.png')[..., :3]; unlit = load(f'{RAW}{P["unlit"]}.png')[..., :3]
    J = dict(size=[1920, 1080]); sprites = []
    d_clean, d_unlit = np.abs(lit - clean).max(2), np.abs(lit - unlit).max(2)
    # ---- the plate: the painting, with the clean edit where something is taken out
    m = np.zeros(lit.shape[:2], np.float32)
    for r in P['out']: m = np.maximum(m, rectmask(r, 6, lit.shape))
    take = m * np.maximum(smooth(blur(d_clean, 5), .012, .05), 0)
    take = np.clip(blur(cv2.dilate(take, np.ones((15, 15), np.uint8)), 4), 0, 1) * m
    base = lit * (1 - take[..., None]) + clean * take[..., None]
    for r in P.get('heal', []):                                       # a painted wisp of smoke that would hang there frozen
        x, y, ww, hh = (int(v * K) for v in r); a = (base[y:y + hh, x:x + ww].clip(0, 1) * 255).astype(np.uint8); d = a.max(2).astype(int) - cv2.medianBlur(a, 41).max(2)
        base[y:y + hh, x:x + ww] = cv2.inpaint(a, cv2.dilate((np.abs(d) > 9).astype(np.uint8), np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA).astype(np.float32) / 255
    for extra in P.get('patch', []):                                  # a thing from another take of the same scene, cut along its own outline
        a = load(f'{RAW}{extra["from"]}.png')[..., :3]; poly = np.int32(extra['poly']); x0, y0 = poly.min(0) - 40; x1, y1 = poly.max(0) + 40; c = a[y0:y1, x0:x1]
        m0 = np.zeros(c.shape[:2], np.uint8); cv2.fillPoly(m0, [poly - [x0, y0]], 1); k = np.ones((17, 17), np.uint8)
        g = np.where(cv2.erode(m0, k), cv2.GC_FGD, np.where(m0, cv2.GC_PR_FGD, np.where(cv2.dilate(m0, k), cv2.GC_PR_BGD, cv2.GC_BGD))).astype(np.uint8)
        cv2.grabCut((c[..., ::-1] * 255).astype(np.uint8).copy(), g, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        stand(base, fit(np.dstack([c, whole(np.isin(g, (1, 3)).astype(np.float32))]), extra['scale']), extra['x'], extra['foot'], P)
    for r, x, foot, sc, *outline in P.get('move', []):
        m = whole(smooth(d_clean, .1, .24) * rectmask(r, 2, lit.shape)) * rectmask((r[0] + 8, r[1], r[2] - 16, r[3] - 6), 9, lit.shape)
        if outline: q = np.zeros(m.shape, np.uint8); cv2.fillPoly(q, [np.int32(outline[0])], 1); m = m * blur(q.astype(np.float32), 3)
        stand(base, fit(sub(np.dstack([lit, m]), r), sc), x, foot, P)
    # ---- far: a touch out of focus (baked), so the middle and the stage are where the eye goes
    far = farmask(P, clean) if P.get('far') else np.zeros(lit.shape[:2], np.float32)
    if P.get('farmap'): far = P['farmap'](lit)
    f = blur(far, 2)[..., None]
    if soft: base = base * (1 - f) + (blur(base * f, soft * K) / np.maximum(blur(f[..., 0], soft * K)[..., None], .02)) * f
    # the page's old dim (a layer of its own over the plate) is baked in: a little night at the top, more at the foot
    g = np.linspace(P.get('dim', (.05, .16))[0], P.get('dim', (.05, .16))[1], H, dtype=np.float32)[:, None, None]
    grade = lambda a, y0=0, k=K: a * (1 - g[int(y0 * K):int(y0 * K) + a.shape[0]]) + np.float32([7, 11, 24]) / 255 * g[int(y0 * K):int(y0 * K) + a.shape[0]]
    save(grade(base), out + 'plate.png'); cv2.imwrite(out + 'far.png', (far * 255).astype(np.uint8))
    # a fire that sinks goes to embers, not to cold glass (yellow over navy reads as olive): where the light itself is drawn,
    # its unlit look is its own drawing burnt down to a deep amber
    hot = (smooth(lit[..., 0], .62, .8) * smooth(lit[..., 1], .42, .6) * smooth(lit[..., 0] - lit[..., 2], .25, .45))[..., None] * (1 if P.get('embers', 1) else 0)
    lit_g, un_g = grade(lit), grade(unlit * (1 - hot) + lit * np.float32([.5, .27, .14]) * hot)
    # ---- clouds: cut off the sky; the end hidden behind the pines stays put, the other ripples (the shader's job)
    J['clouds'] = []
    for i, (r, free) in enumerate(P.get('clouds', [])):
        d = d_clean
        if P.get('cloud_not'): q = np.zeros(d.shape, np.uint8); cv2.fillPoly(q, [np.int32(np.float32(P['cloud_not']) * K)], 1); d = d * (1 - blur(q.astype(np.float32), 1.5))
        a = np.dstack([lit_g, parts_of(smooth(d, .05, .14) * rectmask(r, 0, lit.shape), .03)]); a = sub(a, r)
        a[..., :3] = blur(a[..., :3], soft * K * .6); sprites.append((f'cloud{i}', fit(a, .5 * P.get('cloud_res', 1)))); J['clouds'].append(dict(s=f'cloud{i}', at=r, free=free))
    # ---- what hangs: cut from the unlit edit against the clean one, so the glow is not in the matte
    J['swing'] = []; hang = np.zeros(lit.shape[:2], np.float32)
    for name, r, px, py, deg, light in P.get('swing', []):
        mm = parts_of(smooth(np.abs(unlit - clean).max(2), .06, .16) * rectmask(r, 0, lit.shape)); hang = np.maximum(hang, rectmask(r, 0, lit.shape))
        sprites.append((name, fit(sub(np.dstack([lit_g, mm]), r), .5)))
        if light: sprites.append((name + '_off', fit(sub(np.dstack([un_g, mm]), r), .5)))
        J['swing'].append(dict(s=name, at=r, pivot=[px, py], deg=deg, light=light))
    for name, kit, px, py, size, deg in P.get('kit', []):              # and what is hung there from the kit (drawn in the same world)
        a = load(f'{ART}kit/{kit}.webp', None); k = size / a.shape[0]; xs = np.nonzero(a[:12, :, 3].max(0) > .4)[0]; cx = (xs[0] + xs[-1]) / 2 * k
        sprites.append((name, fit(a, k))); J['swing'].append(dict(s=name, at=[round(px - cx, 1), py, round(a.shape[1] * k, 1), size], pivot=[px, py], deg=deg, light=None))
    # ---- the lights: each one's unlit look (laid over the plate as it sinks) and its bloom (added as it burns)
    left = smooth(blur(d_unlit, 1.2), .05, .17) * (1 - cv2.dilate(hang, np.ones((9, 9), np.uint8))) * (1 - take); J['lights'] = []
    glow = np.clip(lit_g - un_g, 0, 1)
    red = smooth(blur(cv2.dilate((np.clip(lit[..., 0] - np.maximum(lit[..., 1], lit[..., 2] * .9), 0, 1) * (lit[..., 0] > .5)).astype(np.float32), np.ones((9, 9), np.uint8)), 2), .25, .45)
    for lid, kind, rects, res, only_red in P.get('lights', []):
        for q, r in enumerate(rects):
            rm = rectmask(r, 7 if res == 1 else 30, lit.shape)
            if res >= .5:
                if kind != 'far': rm = rm * (1 - far)
                a = left * rm * (red if only_red else 1); left = left * (1 - rm * (red if only_red else 1))
                spr = fit(sub(np.dstack([un_g, a]), r), res / K)
            else:                                                     # soft spill: darken by a, add c, line work untouched
                L, U = (cv2.resize(blur(v, 14), None, fx=res / K, fy=res / K, interpolation=cv2.INTER_AREA) for v in (lit_g, un_g))
                rr = cv2.resize(rm, (L.shape[1], L.shape[0]), interpolation=cv2.INTER_AREA)
                al = np.clip(1 - (U / np.maximum(L, .02)).min(2), 0, 1) * rr; c = np.clip(U - L * (1 - np.clip(1 - (U / np.maximum(L, .02)).min(2), 0, 1)[..., None]), 0, 1) * rr[..., None]
                spr = np.dstack([np.where(al[..., None] > .004, c / np.maximum(al[..., None], .004), 0).clip(0, 1), al]); spr = sub(spr, r, res)
            n = f'{lid}{q or ""}'; sprites.append((n + '_dim', spr)); e = dict(id=lid, kind=kind, at=list(r), dim=n + '_dim')
            if res >= .5:                                             # its bloom: the light's own colour, spread
                pad = 34 if kind != 'far' else 12; R = (r[0] - pad, r[1] - pad, r[2] + 2 * pad, r[3] + 2 * pad)
                src = cv2.copyMakeBorder(glow * rectmask(r, 4, lit.shape)[..., None] * (red[..., None] if only_red else 1), pad * K, pad * K, pad * K, pad * K, cv2.BORDER_CONSTANT)
                bl = blur(src, 11 * K if kind != 'far' else 4 * K) * 1.5; x, y, ww, hh = (int(round(v * K)) for v in (R[0] + pad, R[1] + pad, R[2], R[3]))
                bl = cv2.resize(bl[y:y + hh, x:x + ww], (max(2, round(R[2] / 6)), max(2, round(R[3] / 6))), interpolation=cv2.INTER_AREA); a = bl.max(2)
                sprites.append((n + '_glow', np.dstack([np.where(a[..., None] > .002, bl / np.maximum(a[..., None], .002), 0), np.clip(a, 0, 1)]))); e['glow'] = n + '_glow'; e['gat'] = list(R)
            J['lights'].append(e)
    # ---- the string's bulbs: each one's own glass, brighter when it is lit, dark when it is not
    J['bulbs'] = []; cells = []
    for i, (x, y) in enumerate(P.get('bulbs', [])):
        r = (x - 11, y - 14, 22, 28); a = sub(lit_g, r); u = sub(un_g, r); hh, ww = a.shape[:2]
        yy, xx = np.mgrid[:hh, :ww]; e = smooth(1 - np.hypot((xx - ww / 2) / (ww * .42), (yy - hh / 2) / (hh * .46)), 0, .25).astype(np.float32)
        c = (a * e[..., None]).sum((0, 1)) / e.sum(); hue = ['g', 'b', 'r', 'y'][int(np.argmax([c[1] * .98, c[2], c[0] * .97, min(c[0], c[1]) * 1.03]))]
        J['bulbs'].append(dict(at=[x, y], hue=hue)); sprites.append((f'bulb{i}_off', fit(np.dstack([u * .72, e]), .5)))
    # the lamp's own bloom, for what swings
    for name, r, px, py, deg, light in P.get('swing', []):
        if not light: continue
        pad = 46; R = (r[0] - pad, r[1] - pad, r[2] + 2 * pad, r[3] + 2 * pad); g0 = np.clip(lit_g - np.where(hang[..., None] > 0, un_g, un_g), 0, 1) * rectmask((r[0] - 6, r[1] + r[3] * .2, r[2] + 12, r[3] * .8), 6, lit.shape)[..., None]
        bl = sub(blur(g0, 13 * K) * 1.3, R); bl = cv2.resize(bl, (max(2, round(R[2] / 5)), max(2, round(R[3] / 5))), interpolation=cv2.INTER_AREA); a = bl.max(2)
        sprites.append((name + '_glow', np.dstack([np.where(a[..., None] > .002, bl / np.maximum(a[..., None], .002), 0), np.clip(a, 0, 1)])))
        next(s for s in J['swing'] if s['s'] == name).update(glow=name + '_glow', gat=list(R))
    if P.get('chimney'): J['chimney'] = P['chimney']
    if P.get('sun'): J['sun'] = P['sun']
    # stars worth twinkling: small bright specks alone in the far sky
    sky = (base.min(2) - blur(base, 9).min(2)) * (blur(far, 3) > .97); n, lab, st, ce = cv2.connectedComponentsWithStats((sky > .16).astype(np.uint8)); S = []
    for i in range(1, n):
        if 3 <= st[i, 4] <= 260 and ce[i][1] < H * .42: S.append([round(ce[i][0] / K, 1), round(ce[i][1] / K, 1), round(float(np.sqrt(st[i, 4])) / K, 1)])
    J['stars'] = sorted(S, key=lambda s: -s[2])[:26]
    x, y, ww, hh = P.get('stage', (1400, 850, 480, 90)); J['ground'] = [round(float(v), 3) for v in np.median(grade(base)[y * K:(y + hh) * K, x * K:(x + ww) * K].reshape(-1, 3), 0)]
    os.makedirs(out + 'mid', exist_ok=True)
    for f0 in os.listdir(out + 'mid'): os.remove(out + 'mid/' + f0)
    for n, a in sprites: save(a, f'{out}mid/{n}.png')
    json.dump(J, open(out + 'mid.json', 'w'), indent=0)
    print(w, 'sprites', len(sprites), 'area', sum(a.shape[0] * a.shape[1] for _, a in sprites), 'stars', len(J['stars']), 'ground', J['ground'])


if __name__ == '__main__':
    a = sys.argv[1:]; soft = float(a[a.index('--soft') + 1]) if '--soft' in a else 1.6
    main(a[0], soft)
