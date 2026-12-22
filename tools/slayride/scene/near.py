"""Lay the near plane of a world out and look at it: writes qa/shots/scenes/near_<world>.png (1920 x 1080, clear) and
the same under the game's cut-outs. The numbers live in worlds.py."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
from worlds import NEAR, AIR
KIT = 'art/slayride/scene/kit/'


def root_of(a, hang=False):
    """The stem's cut end: the middle of the lowest (hanging: the highest) sliver of the drawing"""
    m = a[..., 3] > .4; ys = np.nonzero(m.any(1))[0]; h = a.shape[0]
    band = m[ys[0]:ys[0] + max(3, h // 40)] if hang else m[ys[-1] - max(3, h // 40):ys[-1] + 1]
    xs = np.nonzero(band.any(0))[0]
    return float((xs[0] + xs[-1]) / 2), float(ys[0] if hang else ys[-1])


def place(it, group, s=1.0, size=(1920, 1080)):
    """The 2 x 3 matrix that puts a piece's own px on the window (units x s)"""
    name, rig, x, y, h, turn, flip = it[:7]
    a = load(KIT + name + '.webp', None); k = h / a.shape[0] * s
    rx, ry = root_of(a) if rig else ((0, a.shape[0]) if group == 'L' else (a.shape[1], a.shape[0]))
    X = x * s + (size[0] if group == 'R' else 0); Y = size[1] - y * s
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn)); f = -1 if flip else 1
    M = np.array([[k * c * f, -k * n, 0], [k * n * f, k * c, 0]], np.float64)
    M[:, 2] = [X, Y] - M[:, :2] @ [rx, ry]
    return a, M


def compose(world, size=(1920, 1080), s=1.0, narrow=False):
    out = np.zeros((size[1], size[0], 4), np.float32)
    for g in 'LR':
        for it in NEAR[world][g]:
            if narrow and (abs(it[2]) > 300 or it[3] > 160): continue           # (an upright phone: only each corner's own bush)
            a, M = place(it, g, s, size)
            if it[0] in NEAR[world].get('snow', ()): a = recolour(a, *AIR[world]['tone'])
            q = a.copy(); q[..., :3] *= q[..., 3:] * np.array(NEAR[world].get('tone', (1, 1, 1)), np.float32)
            shrink = min(1, 2 * np.hypot(M[0, 0], M[1, 0]))
            if shrink < 1: q = cv2.resize(q, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA); M = M @ np.diag([a.shape[1] / q.shape[1], a.shape[0] / q.shape[0], 1])
            w = np.clip(cv2.warpAffine(q, M, size, flags=cv2.INTER_AREA), 0, 1)
            out = w + out * (1 - w[..., 3:])
    out[..., :3] = np.where(out[..., 3:] > .003, out[..., :3] / np.maximum(out[..., 3:], .003), 0)
    return out


if __name__ == '__main__':
    sys.path.insert(0, 'qa/shots/scenes')
    from comp import comp
    for w in sys.argv[1:]:
        n = compose(w); save(n, f'qa/shots/scenes/near_{w}.png')
        comp(f'art/slayride/scene/{w}/plate.png', near=f'qa/shots/scenes/near_{w}.png', dim=False).save(f'qa/shots/scenes/near_{w}_comp.png')
