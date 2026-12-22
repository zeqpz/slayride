"""His hands large, drawn straight from the packed rig without a browser (the weights and the frames the player has; no springs, no
smears): a quick look while a rig is being changed.

  <python> tools/slayride/chars/hand_strip.py OUT.jpg CLIP:from-to[:every] [CLIP:...] [--rig DIR] [--zoom 1.6] [--cols 12] [--pad 40]
The page mirrors him, so does this."""
import os, sys

import cv2
import numpy as np

from check_bend import ROOT, Rig, shown

D = "0750"


class Draw(Rig):
    def __init__(s, d):
        super().__init__(d); s.d = d; s.pages = {}
        s.at = {}
        for g, L in s.r["atlas"].items():
            a = max(L, key=lambda a: a["d"])
            for k, fr in a["frames"].items(): s.at[k] = (os.path.join(d, a["pages"][fr[0]]), fr[1:], a["d"])

    def tex(s, name):
        f, (x, y, w, h), d = s.at[name]
        if f not in s.pages: s.pages[f] = cv2.imread(f, cv2.IMREAD_UNCHANGED).astype(np.float32) / 255; s.pages[f][..., :3] *= s.pages[f][..., 3:]
        return s.pages[f][y:y + h, x:x + w], d

    def part(s, out, p, M, org, z):
        """one drawing onto `out` (BGR float), art px -> (x - org) * z"""
        t, d = s.tex(p["tex"]); P = (s.skin(p, M) - org) * z; bx, by, bw, bh = p["box"]
        U = (p["rest"] - [bx, by]) * [t.shape[1] / bw, t.shape[0] / bh]
        H, W = out.shape[:2]
        for tri in p["tri"]:
            q = P[tri].astype(np.float32); x0, y0 = np.floor(q.min(0)).astype(int) - 1; x1, y1 = np.ceil(q.max(0)).astype(int) + 2
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            if x1 <= x0 or y1 <= y0: continue
            A = cv2.getAffineTransform(U[tri].astype(np.float32) - .5, q - np.float32([x0, y0]) - .5)
            im = cv2.warpAffine(t, A, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            m = np.zeros((y1 - y0, x1 - x0), np.uint8); cv2.fillConvexPoly(m, np.round((q - [x0, y0] - .5) * 16).astype(np.int32), 255, cv2.LINE_8, 4)
            v = out[y0:y1, x0:x1]; k = (m[..., None] > 0) & (im[..., 3:] > 0) & (s.done[y0:y1, x0:x1, None] < im[..., 3:])      # (a shared edge is drawn once; a piece folded over itself, the last on top)
            v[:] = np.where(k, im[..., :3] + v * (1 - im[..., 3:]), v); s.done[y0:y1, x0:x1] = np.where(m > 0, np.where(im[..., 3] < 1, im[..., 3], 0), s.done[y0:y1, x0:x1])

    def frame(s, clip, f, win, z, back=(200, 134, 143), whole=False):
        C = s.r["clips"][clip]; M = s.pose(clip, f); x, y, w, h = win; out = np.full((round(h * z), round(w * z), 3), np.float32(back) / 255, np.float32)
        fig = shown(C, "fig", f, "main"); now = {"hand": shown(C, "hand", f, "belly"), "arml": shown(C, "arml", f, "hang"), "fig": fig}
        for p in s.r["parts"]:
            sl = p.get("slot")
            if p.get("sm") or p.get("who") or p.get("fv") is not None or sl in ("head", "bhead"): continue
            if sl == "fig" and fig not in p["att"] or sl != "fig" and fig != "main": continue
            if sl and now[sl] not in p["att"]: continue
            if not sl and not whole: continue
            s.done = np.zeros(out.shape[:2], np.float32); s.part(out, s.p[p["name"]], M, np.float32([x, y]), z)
        return (np.clip(out, 0, 1) * 255).astype(np.uint8)[:, ::-1]


def hand_box(R, clip, fs):
    """the window (art px) that holds the raised hand on every one of these frames"""
    C = R.r["clips"][clip]; P = []
    for f in fs:
        fig = shown(C, "fig", f, "main"); att = shown(C, "hand", f, "belly"); M = R.pose(clip, f)
        for p in R.p.values():
            if p.get("sm") or p["name"] == "cuff_r": continue
            if fig == "main" and p.get("slot") == "hand" and att in p["att"] or fig != "main" and p.get("slot") == "fig" and fig in p["att"]:
                v = R.skin(p, M)
                if fig != "main":
                    H = np.array([n.endswith("_h") or n.endswith("_f") and "hn" in n for n in R.names]); v = v[(p["bw"] * H[p["bi"]]).sum(1) > .5]
                if len(v): P.append(v)
    P = np.concatenate(P); a, b = P.min(0), P.max(0); return [*a, *(b - a)]


def main():
    A = sys.argv[1:]
    def opt(k, d):
        if k not in A: return d
        i = A.index(k); A.pop(i); return A.pop(i)
    rig, z, cols, pad = opt("--rig", os.path.join(ROOT, "frontend", "assets", "santa", "rig")), float(opt("--zoom", 1)), int(opt("--cols", 12)), float(opt("--pad", 20)); crop = opt("--crop", None); whole = "--whole" in A
    A = [a for a in A if a != "--whole"]; R = Draw(rig); rows = []
    for q in A[1:]:
        c, r, *e = q.split(":"); a, b = map(int, r.split("-")); fs = list(range(a, b + 1, int(e[0]) if e else 1))
        w = [float(v) for v in crop.split(",")] if crop else hand_box(R, c, fs); w = [w[0] - pad, w[1] - pad, w[2] + 2 * pad, w[3] + 2 * pad]; row = []
        for f in fs:
            im = R.frame(c, f, w, z, whole=whole).copy(); cv2.putText(im, f"{c} {f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 255, 255), 1, cv2.LINE_AA); row.append(im)
        for i in range(0, len(row), cols): k = row[i:i + cols]; rows.append(np.hstack(k))
    W = max(r.shape[1] for r in rows); cv2.imwrite(A[0], np.vstack([cv2.copyMakeBorder(r, 0, 4, 0, W - r.shape[1], cv2.BORDER_CONSTANT) for r in rows]), [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__": main()
