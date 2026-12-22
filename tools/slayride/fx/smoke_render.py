"""Lights the bong's simulated smoke and packs its frames for the page (tools/slayride/blender/bong_sim.py makes the volumes).

  <venv python> tools/slayride/fx/smoke_render.py in_a [in_b ...] | pack

Every frame is the simulation's own density, ray-marched front to back: light comes in from the upper left and is dimmed by
the smoke it has crossed (so billows shade each other), and the grey it leaves is laid on three soft tones - cream, lilac
grey, dusk - to sit with the bong's flat colours. No outline, no texture: it is a body of smoke.
-> art/work/smoke/bong_<take>/lit/####.png, then assets/fx/bongsmoke_<take>.webp/.json"""
import glob, json, os, sys
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas import pack, ROOT
WORK = os.path.join(ROOT, "art", "work", "smoke")
PXU = {"in": 172, "out": 172, "ring": 172}                    # px a unit (the tube's bore is .5 of a unit)
TONES = np.array([(98, 90, 128), (176, 168, 192), (232, 225, 216), (255, 252, 244)], np.float32)
STOPS = np.array([0, .34, .66, 1.0])
LIGHT = np.array([-.52, -.42, .74]); LIGHT /= np.linalg.norm(LIGHT)


def light(d, dx, sig=26.0, reach=.34, n=11):
    T = np.zeros_like(d); st = reach / n / dx
    for i in range(1, n + 1): T += ndi.shift(d, -LIGHT * st * i, order=1, mode="constant")
    return np.exp(-T * (reach / n) * sig)


def frame(d, dx, pxu):
    """Slice by slice from the camera inwards, each slice drawn cubic at the picture's own size (the voxels must not show)."""
    d = ndi.gaussian_filter(d.astype(np.float32), .85); X, Y, Z = d.shape; w, h = int(round(X * dx * pxu)), int(round(Z * dx * pxu))
    if d.max() < .05: return np.zeros((h, w, 4), np.uint8)
    body = lambda d: (lambda m: m * m * (3 - 2 * m) * np.clip(d / .3, .6, 1.6))(np.clip((d - .05) / .42, 0, 1))      # an edge to it, thin wisps kept thin
    L = light(body(d), dx); tr = np.ones((h, w), np.float32); lum = np.zeros((h, w), np.float32); big = lambda q: cv2.resize(q.T[::-1], (w, h), interpolation=cv2.INTER_CUBIC)
    for j in range(Y):
        if d[:, j].max() < .05: continue
        a = 1 - np.exp(-body(np.clip(big(d[:, j]), 0, None)) * dx * 34); q = tr * a; lum += q * big(L[:, j]); tr *= 1 - a
    al = 1 - tr; l = np.clip((lum / np.maximum(al, 1e-4) - .10) / .62, 0, 1) ** .85
    return np.clip(np.dstack([np.interp(l, STOPS, TONES[:, c]) for c in range(3)] + [np.clip(al * 1.06, 0, 1) * 255]), 0, 255).astype(np.uint8)


def render(t):
    d = os.path.join(WORK, "bong_" + t); M = json.load(open(os.path.join(d, "meta.json"))); out = os.path.join(d, "lit"); os.makedirs(out, exist_ok=True); fr = []
    for n in M["frames"]:
        v = np.load(os.path.join(d, f"density_{n:04d}.npy")).astype(np.float32); im = frame(v, M["dx"], PXU[t.split("_")[0]])
        Image.fromarray(im, "RGBA").save(os.path.join(out, f"{n:04d}.png"))
        z = np.where((im[..., 3] > 90).sum(1) > im.shape[1] * .06)[0]; fr.append(None if not len(z) else round(float(M["lo"][2] + (im.shape[0] - z.min()) / PXU[t.split("_")[0]]), 3))
    json.dump(dict(front=fr, lo=M["lo"], size=[im.shape[1], im.shape[0]]), open(os.path.join(d, "lit.json"), "w")); print(t, len(fr), "front", fr[::8])


KEEP = {"in": (lambda n: [*range(2, 40, 1), *range(40, n + 1, 3)]), "out": lambda n: [*range(1, 26, 1), *range(26, n + 1, 3)], "ring": lambda n: range(1, n + 1, 1)}


def packs():
    small = {}; extra = {}
    for d in sorted(glob.glob(os.path.join(WORK, "bong_*", "lit.json"))):
        t = os.path.basename(os.path.dirname(d))[5:]; kind = t.split("_")[0]; M = json.load(open(d)); keep = [n for n in KEEP[kind](len(M["front"])) if n <= len(M["front"])]
        ims = {f"{t}{i}": Image.open(os.path.join(os.path.dirname(d), "lit", f"{n:04d}.png")) for i, n in enumerate(keep)}
        info = dict(at=[(n - 1) / 30 for n in keep], front=[M["front"][n - 1] for n in keep], pxu=PXU[kind], lo=M["lo"], n=len(keep))
        if kind == "in": pack("bongsmoke_" + t, ims, 2048, dict(clip=info), quality=80)
        else: small.update(ims); extra[t] = info
    if small: pack("bongpuffs", small, 2048, dict(clips=extra), quality=80)


if __name__ == "__main__":
    for t in sys.argv[1:]:
        packs() if t == "pack" else render(t)
