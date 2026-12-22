"""The ground Santa stands in, taken from the drawing of him standing in it (art jobs p9_stage): what the artist changed
against the photograph of him pasted on (stage_ref.py) is the snow over his boots, his shadow and his tracks - nothing
else. What lies over him goes in front of him (stage_front.png), the rest under him (stage_back.png), both held to his box.
  python tools/slayride/scene/stage.py base snowed naughty stash nog"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cutlib import *
smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); blur = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
J = json.load(open('art/slayride/scene/stage.json')); bx, by, bw, bh = J['box']; X, Y, W0, H0 = J['crop']
SRC = {'base': 'p9_stage_base2_b'}      # the take kept, where it is not the first
for w in sys.argv[1:]:
    ref = load(f'qa/shots/scenes/stage_{w}.png', None)[..., :3]; bare = load(f'qa/shots/scenes/stage_{w}_bare.png', None)[..., :3]; h, ww = ref.shape[:2]
    art = load(f'art/slayride/raw/{SRC.get(w, "p9_stage_" + w)}.png', (ww, h))[..., :3]; low = int(h * .922)
    m = np.ones((h, ww), np.float32); m[low:] = 0; art, fit_ = register(art, ref, m); print(w, fit_)
    d = blur(np.abs(art - ref).max(2), 1.3); a = smooth(d, .085, .19)
    a[:int(h * .24)] = 0; a[low - 4:] = 0; a[:, :44] *= np.linspace(0, 1, 44, dtype=np.float32)[None]; a[:, -30:] *= np.linspace(1, 0, 30, dtype=np.float32)[None]
    him = smooth(blur(np.abs(ref - bare).max(2), 1), .06, .14)
    solid = cv2.morphologyEx((him > .4).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    b = cv2.morphologyEx((a > .3).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    keep = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 160]).astype(np.uint8); a = np.maximum(a, blur(keep.astype(np.float32), 1)) * blur(cv2.dilate(keep, np.ones((3, 3), np.uint8)).astype(np.float32), .8)
    foot = np.zeros_like(a); foot[int(h * .5):] = 1                             # (above his ankles he is only redrawn, not covered)
    over_him = ((a > .4) & (solid > 0) & (foot > 0)).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(over_him)
    over_him = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 90]).astype(np.uint8)
    reach = blur(cv2.dilate(over_him, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23))).astype(np.float32), 3)
    front = a * np.clip(reach * 1.6, 0, 1) * foot; back = a * (1 - solid * (1 - np.clip(front * 2, 0, 1)))
    s = 576 / ww; os.makedirs(f'art/slayride/scene/{w}', exist_ok=True); y0, y1 = int(h * .22), low
    for name, al in (('front', front), ('back', back)): save(fit(np.dstack([art, al])[y0:y1], s), f'art/slayride/scene/{w}/stage_{name}.png')
    rel = [round(v, 4) for v in ((X - bx) / bw, (Y + H0 * y0 / h - by - bh) / bw, W0 / bw, H0 * (y1 - y0) / h / bw)]
    json.dump(dict(front=rel, back=rel), open(f'art/slayride/scene/{w}/stage.json', 'w'))
    t = bare.copy(); over(t, np.dstack([art, back]), 0, 0); over(t, np.dstack([ref, him]), 0, 0); over(t, np.dstack([art, front]), 0, 0); save(t, f'qa/shots/scenes/stage_{w}_new.png')
