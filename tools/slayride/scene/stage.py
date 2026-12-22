"""The ground Santa stands in. Two things, both held to his box (scenery.js):
  stage_back.png   his tracks and the flat shadow in front of him, taken from the drawing of him standing in each scene (art
                   jobs p9_stage): what the artist changed against the photograph of him pasted on (stage_ref.py), nothing else.
                   In the cellar it is the spill of coins he stands in
  bank.png         the snow (the coins) the artist pushed up in front of a boot, laid over the soles of whichever feet are down. His acts
                   change his stance (he laughs back on his heels, stands wide, rides the reindeer), so the banks go where the
                   rig says his feet are (rig.json contact.spots) and rise as they land
  python tools/slayride/scene/stage.py base snowed naughty stash nog"""
import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); blur = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
J = json.load(open('art/slayride/scene/stage.json')); bx, by, bw, bh = J['box']; X, Y, W0, H0 = J['crop']; KIT = 'art/slayride/scene/kit/'
SRC = {'base': 'p9_stage_base2_b'}      # the take kept, where it is not the first
SINK = 634                               # the line his soles stand on, px of the 3x crop


def lump(name, w, rnd):
    a = load(KIT + name + '.webp', None); a = a[:, ::-1].copy() if rnd.random() < .5 else a
    return fit(a, w / a.shape[1])


def heap(art, w):
    """The snow the artist pushed up in front of his left boot, without the boot: what is the colour of ground under the heap's
    own top line, with the thin ink inside and round it; its foot runs out into the snow it lies on"""
    c = art[SINK - 118:SINK + 46, 430:660]; lum = c @ np.float32([.3, .59, .11]); warm = c[..., 0] - c[..., 2]; h, ww = c.shape[:2]; yy, xx = np.mgrid[:h, :ww].astype(np.float32)
    top = np.interp(xx[0], np.float32([0, 28, 55, 84, 112, 140, 168, 200, 230]), np.float32([88, 76, 62, 58, 62, 68, 73, 86, 100]))
    g = ((lum > {'naughty': .27, 'nog': .3}.get(w, .33)) & (warm < {'nog': .42}.get(w, .2)) & (yy > top)).astype(np.uint8)
    g = cv2.morphologyEx(cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    g = cv2.morphologyEx(cv2.copyMakeBorder(g, 0, 20, 0, 0, cv2.BORDER_REPLICATE), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))[:h]      # (the glint on the boot, the rim of a hoof)
    n, lab, st, _ = cv2.connectedComponentsWithStats(g); g = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
    a = blur(cv2.dilate(g, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(np.float32), 1.)
    a = np.dstack([c, a * (1 - smooth(yy, 116, 146)) * smooth(xx, 4, 44) * (1 - smooth(xx, ww - 26, ww - 2))])[48:]
    return a


def coins():
    """The same in the cellar: two rows of loose coins"""
    rnd = random.Random(4); out = np.zeros((104, 230, 4), np.float32)
    for n, y, k in ((6, 40, .85), (7, 58, 1.)):
        for i in sorted(range(n), key=lambda i: rnd.random()):
            u = (i + .5) / n; a = lump(rnd.choice(['near_stash_01', 'near_stash_02']), rnd.uniform(44, 54) * k, rnd); over(out, a, round(8 + u * 214 - a.shape[1] / 2 + rnd.uniform(-5, 5)), round(y - a.shape[0] / 2 + 9 * abs(2 * u - 1) ** 1.5 + rnd.uniform(-4, 4)))
    return out


for w in sys.argv[1:]:
    ref = load(f'qa/shots/scenes/stage_{w}.png', None)[..., :3]; bare = load(f'qa/shots/scenes/stage_{w}_bare.png', None)[..., :3]; h, ww = ref.shape[:2]
    art = load(f'art/slayride/raw/{SRC.get(w, "p9_stage_" + w)}.png', (ww, h))[..., :3]; low = int(h * .922)
    m = np.ones((h, ww), np.float32); m[low:] = 0; art, fit_ = register(art, ref, m); print(w, fit_)
    him = smooth(blur(np.abs(ref - bare).max(2), 1), .06, .14); solid = cv2.dilate(cv2.morphologyEx((him > .4).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), np.ones((7, 7), np.uint8))
    a = smooth(blur(np.abs(art - ref).max(2), 1.3), .085, .19) * (1 - solid)
    yy, xx = np.mgrid[:h, :ww]; tracks = smooth(xx, 600, 552); under = smooth(yy, SINK - 8, SINK + 16)
    a = a * np.maximum(tracks, under if w != 'stash' else smooth(yy, SINK - 70, SINK - 50)); a[:int(h * .24)] = 0; a[low - 4:] = 0
    a[:, :44] *= np.linspace(0, 1, 44, dtype=np.float32)[None]; a[:, -30:] *= np.linspace(1, 0, 30, dtype=np.float32)[None]
    b = cv2.morphologyEx((a > .3).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    keep = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 160]).astype(np.uint8); a = np.maximum(a, blur(keep.astype(np.float32), 1) * (1 - solid)) * blur(cv2.dilate(keep, np.ones((3, 3), np.uint8)).astype(np.float32), .8)
    back = np.dstack([art, a])
    if w == 'stash':                                                      # coins under the gaps his feet left in the spill
        rnd = random.Random(5); fillc = np.zeros_like(back)
        for i in range(150):
            u = rnd.random(); y = SINK - 44 + 74 * rnd.random(); c = lump(rnd.choice(['near_stash_01', 'near_stash_02']), rnd.uniform(66, 84), rnd); over(fillc, c, round(470 + 860 * u - 40), round(y - 20 - 14 * abs(2 * u - 1)))
        fillc[..., :3] *= .82; over(fillc, back, 0, 0); back = fillc
    s = 576 / ww; os.makedirs(f'art/slayride/scene/{w}', exist_ok=True); y0, y1 = int(h * .22), low
    save(fit(back[y0:y1], s), f'art/slayride/scene/{w}/stage_back.png')
    save(fit(coins() if w == 'stash' else heap(art, w), .72), f'art/slayride/scene/{w}/bank.png')
    if os.path.exists(f'art/slayride/scene/{w}/stage_front.png'): os.remove(f'art/slayride/scene/{w}/stage_front.png')
    json.dump(dict(back=[round(v, 4) for v in ((X - bx) / bw, (Y + H0 * y0 / h - by - bh) / bw, W0 / bw, H0 * (y1 - y0) / h / bw)]), open(f'art/slayride/scene/{w}/stage.json', 'w'))
