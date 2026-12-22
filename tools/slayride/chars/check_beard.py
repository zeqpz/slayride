"""Does his beard pull his face? For every clip and frame: how far the beard's bones carry each point off where his head alone would
have it - skin (cut_beard.py's key says 0) and hair apart, art px. Hair swing = the spread over a clip.
  <python> tools/slayride/chars/check_beard.py [RIG_DIR]        fails when a point of skin away from the hair's edge moves"""
import json, os, sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RIG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "frontend", "assets", "santa", "rig")
man = json.load(open(os.path.join(RIG, "rig.json"), encoding="utf-8")); geo = open(os.path.join(RIG, "geo.bin"), "rb").read()
raw = np.fromfile(os.path.join(RIG, "clips.bin"), np.int16); QA, QT = man["clips_q"]; NB = len(man["bones"])
KEY = np.load(os.path.join(ROOT, "art", "slayride", "chars", "santa", "parts_act", "beard.npz"))
HEADS = [(p, p["att"][0], "head", "head") for p in man["parts"] if p["name"].startswith("h_") and "~" not in p["name"]]
HEADS += [(p, p["att"][0], "fig", p["att"][0] + "_head") for p in man["parts"] if p["name"].startswith("p_") and "~" not in p["name"] and p["name"] in KEY]


def mats(clip, f):
    C = man["clips"][clip]; M = np.tile(np.array([1, 0, 0, 1, 0, 0], float), (NB, 1)); W = len(C["b"]) * 6
    M[C["b"]] = raw[C["o"] // 2 + f * W:C["o"] // 2 + (f + 1) * W].reshape(-1, 6) * np.array([QA] * 4 + [QT] * 2)
    return M


TUG = {}                    # the skin, chains and clothes within 130 px of the beard: how far out of shape the worst frame pulls them


def main():
    worst = 0; rows = {}
    for p, att, slot, hb in HEADS:
        if p["name"] not in KEY: continue
        n = p["verts"]; P = np.frombuffer(geo, np.int16, n * 2, p["o_pos"]).reshape(-1, 2) / 8.; bi = np.frombuffer(geo, np.uint8, n * 4, p["o_bi"]).reshape(-1, 4); bw = np.frombuffer(geo, np.uint8, n * 4, p["o_bw"]).reshape(-1, 4) / 255.
        k = KEY[p["name"]].astype(np.uint8); x0, y0 = BOX(p); q = ((P - [x0, y0]) / 2).round().astype(int); ok = (q >= 0).all(1) & (q[:, 0] < k.shape[1]) & (q[:, 1] < k.shape[0])
        T = np.frombuffer(geo, np.uint16, p["tris"] * 3, p["o_idx"]).reshape(-1, 3); E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [0, 2]]]), 1), axis=0)
        far = cv2.distanceTransform((k == 0).astype(np.uint8), cv2.DIST_L2, 5) * 2; at = lambda A: np.where(ok, A[np.clip(q[:, 1], 0, k.shape[0] - 1), np.clip(q[:, 0], 0, k.shape[1] - 1)], 0)
        key, away = at(k), at(far); H = man["bones"].index(hb); BD = np.array(["beard" in b for b in man["bones"]])
        skin = (key == 0) & (away > 14); up, low = (key > 0) & (key < 90), key >= 90
        E = E[(key[E] < 20).all(1) & (away[E].min(1) < 130)]; E0 = np.hypot(*(P[E[:, 0]] - P[E[:, 1]]).T); E, E0 = E[E0 > 10], E0[E0 > 10]; tug = []
        for name, C in man["clips"].items():
            ks = C["att"].get(slot)
            if not ks: continue
            cur, on = None, []
            for f in range(C["frames"]):
                for fr, a in ks:
                    if fr <= f: cur = a
                if cur == att: on.append(f)
            on = [f for f in on if H in C["b"]]
            if not on: continue
            r = []
            for f in on:
                M = mats(name, f); D = np.zeros((n, 2)); h = M[H]; V = np.zeros((n, 2))
                for e in range(4):
                    m = M[bi[:, e]]; V += bw[:, e:e + 1] * np.stack([m[:, 0] * P[:, 0] + m[:, 2] * P[:, 1] + m[:, 4], m[:, 1] * P[:, 0] + m[:, 3] * P[:, 1] + m[:, 5]], 1)
                q1 = np.hypot(*(V[E[:, 0]] - V[E[:, 1]]).T) / E0; tug.append((np.percentile(np.maximum(q1, 1 / np.maximum(q1, .05)), 98), name, f))
                for e in range(4):
                    m = M[bi[:, e]] - h; D += (bw[:, e] * BD[bi[:, e]])[:, None] * np.stack([m[:, 0] * P[:, 0] + m[:, 2] * P[:, 1] + m[:, 4], m[:, 1] * P[:, 0] + m[:, 3] * P[:, 1] + m[:, 5]], 1)
                r.append(D)
            r = np.array(r); s = np.hypot(*np.moveaxis(r[:, skin], 2, 0)).max() if skin.any() else 0; sw = np.hypot(*np.ptp(r, 0).T); u, l = (sw[m].mean() if m.any() else 0 for m in (up, low))
            rows.setdefault(p["name"], []).append((name, s, u, l)); TUG[p["name"]] = max(tug); worst = max(worst, s)
    for n, R in rows.items():
        R.sort(key=lambda t: -t[1]); print(f"{n:9s} skin moves {R[0][1]:5.1f} at most ({R[0][0]}) | beard swings, upper half {np.mean([t[2] for t in R]):4.1f}  lower half {np.mean([t[3] for t in R]):4.1f} on average | round it pulled x{TUG[n][0]:.2f} ({TUG[n][1]} {TUG[n][2]})")
    return worst


def BOX(p): return p["box"][:2]


if __name__ == "__main__":
    w = main(); print("worst", round(w, 2)); sys.exit(w > 1.5)
