"""Is any hand bent out of its drawing? Every triangle of every hand, on every frame it is on show, as the player skins it: how far it is
turned against its own hand and how much it is pulled or squashed. A hand that only turns and moves is the drawing the artist made; one that
bends inside is twisted fingers (owner, 2026-12-22).

  <python> tools/slayride/chars/check_bend.py [RIG_DIR] [--worst N] [--part NAME]"""
import json, os, sys

import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


class Rig:
    def __init__(s, d):
        s.r = json.load(open(os.path.join(d, "rig.json"), encoding="utf-8")); s.names = s.r["bones"]
        g = open(os.path.join(d, s.r["geo"]), "rb").read(); s.raw = np.fromfile(os.path.join(d, s.r["clips_bin"]), "<i2"); s.p = {}
        for p in s.r["parts"]:
            n = p["verts"]; f = lambda k, t, c: np.frombuffer(g, t, c, p[k])
            s.p[p["name"]] = dict(p, rest=f("o_pos", "<i2", n * 2).reshape(-1, 2) / 8, tri=f("o_idx", "<u2", p["tris"] * 3).reshape(-1, 3).astype(int),
                                  bi=f("o_bi", "<u2", n * 4).reshape(-1, 4).astype(int), bw=f("o_bw", "u1", n * 4).reshape(-1, 4) / 255)

    def pose(s, clip, f):
        C = s.r["clips"][clip]; n, W = C["frames"], len(C["b"]) * 6; qa, qt = s.r["clips_q"]
        v = s.raw[C["o"] // 2 + f * W: C["o"] // 2 + f * W + W].reshape(-1, 6) * np.array([qa] * 4 + [qt] * 2)
        M = np.tile(np.array([1., 0, 0, 1, 0, 0]), (len(s.names), 1)); M[C["b"]] = v; return M

    def skin(s, p, M):
        x, y = p["rest"].T; m = M[p["bi"]]                                    # v, 4, 6
        X = m[..., 0] * x[:, None] + m[..., 2] * y[:, None] + m[..., 4]; Y = m[..., 1] * x[:, None] + m[..., 3] * y[:, None] + m[..., 5]
        return np.stack([(X * p["bw"]).sum(1), (Y * p["bw"]).sum(1)], 1)


def shown(C, slot, f, first=None):
    a = first
    for k, v in (C["att"].get(slot) or []):
        if k <= f: a = v
    return a


def bend(rest, now, tri):
    e = lambda P: np.stack([P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]], -1)
    F = e(now) @ np.linalg.inv(e(rest)); a, b, c, d = F[:, 0, 0], F[:, 0, 1], F[:, 1, 0], F[:, 1, 1]
    th = np.degrees(np.arctan2(c - b, a + d)); S = np.linalg.svd(F, compute_uv=False); return th, S[:, 0], S[:, 1], a * d - b * c


def main():
    A = sys.argv[1:]; N = int(A.pop(A.index("--worst") + 1)) if "--worst" in A else 40; A = [a for a in A if a != "--worst"]
    only = A.pop(A.index("--part") + 1) if "--part" in A else None; A = [a for a in A if a != "--part"]
    R = Rig(A[0] if A else os.path.join(ROOT, "frontend", "assets", "santa", "rig")); rows = []
    hb = lambda n: n.endswith("_h") and n != "b_h" or n in ("hand_l", "grip_l", "rodeo_hn_f", "rodeo_hf_f")
    H = np.array([hb(n) for n in R.names])
    for p in R.p.values():
        if p.get("sm") or p.get("slot") not in ("hand", "arml", "fig") or p["name"] in ("tcoin", "ting", "whipchain", "chain_l") or only and p["name"] != only: continue
        # (a whole figure has two hands, each measured against itself)
        T = [(n, p["tri"][((p["bw"] * np.isin(p["bi"], b)).sum(1)[p["tri"]] > .5).all(1)]) for n, b in ([(R.names[i], [i]) for i in np.nonzero(H)[0]] if p["slot"] == "fig" else [("", np.nonzero(H)[0])])]
        T = [(n, t) for n, t in T if len(t)]
        if not T: print("no hand in", p["name"]); continue
        for c, C in R.r["clips"].items():
            if "santa" not in C["tracks"]: continue
            best = {}
            for f in range(C["frames"]):
                fig = shown(C, "fig", f, "main")
                if p["slot"] == "fig" and fig not in p["att"] or p["slot"] != "fig" and (fig != "main" or shown(C, p["slot"], f) not in p["att"]): continue
                now = R.skin(p, R.pose(c, f))
                for n, t in T:
                    th, a, b, det = bend(p["rest"], now, t); m = np.degrees(np.angle(np.exp(1j * np.radians(th)).mean()))
                    off = np.abs((th - m + 180) % 360 - 180); q = (np.percentile(off, 95), off.max(), a.max(), b.min(), int((det <= 0).sum()), f)
                    if n not in best or q[0] > best[n][0]: best[n] = q
            for n, q in best.items(): rows.append((q[0], (p["name"] + " " + n).strip(), c) + q[1:])
    rows.sort(reverse=True)
    print("p95 deg | worst deg | pulled to | squashed to | turned over | drawing, clip, frame")
    for r in rows[:N]: print(f"{r[0]:7.1f} | {r[3]:9.1f} | {r[4]:9.2f} | {r[5]:11.2f} | {r[6]:11d} | {r[1]} {r[2]} {r[7]}")


if __name__ == "__main__": main()
