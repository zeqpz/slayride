"""His face and his beard, over every frame of every act (owner, 2026-12-22: "make sure it doesnt stretch the face", "different physics for the
beard depending on the face angle").

  <python> tools/slayride/chars/check_beard.py [RIG_DIR]
FACE   how far the skull's own matrix is from a plain turn (stretch), and how far any point of a face plate leaves it (the hat, its pom-pom and
       the cigar are hinged: not counted), art px. Fails over .5 % or 1.5 px
BEARD  that no part of the page a beard was cut from still hangs on its bones, how far each beard swings, and what shows at the cut: the farthest
       its painted-under edge is carried from the face, against the UNDER px of hair painted there. Fails when it could show"""
import json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RIG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "frontend", "assets", "santa", "rig")
man = json.load(open(os.path.join(RIG, "rig.json"), encoding="utf-8")); geo = open(os.path.join(RIG, "geo.bin"), "rb").read()
raw = np.fromfile(os.path.join(RIG, "clips.bin"), np.int16); QA, QT = man["clips_q"]; NAMES = man["bones"]; NB = len(NAMES); UNDER = 40
PARTS = {p["name"]: p for p in man["parts"]}


def mats(C, on):
    """[frames, bones, 6]; a bone the clip does not have stands as its skull does, as in charrig.js"""
    W = len(C["b"]) * 6; a = raw[C["o"] // 2:C["o"] // 2 + C["frames"] * W].reshape(C["frames"], -1, 6)[on] * np.array([QA] * 4 + [QT] * 2)
    M = np.tile(np.array([1, 0, 0, 1, 0, 0], float), (len(on), NB, 1))
    if man["skull"] in C["b"]: M[:, man["beards"]] = a[:, [C["b"].index(man["skull"])]]
    M[:, C["b"]] = a; return M


def mesh(p):
    n = p["verts"]; f = lambda k, t, m: np.frombuffer(geo, t, n * m, p[k]).reshape(-1, m)
    return f("o_pos", "<i2", 2) / 8., f("o_bi", "<u2", 4).astype(int), np.frombuffer(geo, np.uint8, n * 4, p["o_bw"]).reshape(-1, 4) / 255.


ap = lambda m, P: np.stack([m[..., 0] * P[:, 0] + m[..., 2] * P[:, 1] + m[..., 4], m[..., 1] * P[:, 0] + m[..., 3] * P[:, 1] + m[..., 5]], -1)


def main():
    bad = 0
    sets = [("h_" + a, "k_" + a, None, "head", a, "head", ("hat", "pompom", "hat2", "pom2", "cig2")) for a in man["slots"]["head"]]
    sets += [("p_" + a, "pk_" + a, "pm_" + a, "fig", a, a + "_head", (a + "_hat", a + "_pom", a + "_cig")) for a in man["slots"]["fig"] if a != "main"]
    for plate, beard, over, slot, att, skull, hinge in sets:
        H = NAMES.index(skull); hair = np.array([n.startswith("k_") or "_k" in n and n[-1] in "123" for n in NAMES]); free = np.array([n in hinge for n in NAMES])
        Pf, bi, bw = mesh(PARTS[over or plate]); mine = (bw * free[bi]).sum(1) < .02
        assert not (bw * hair[mesh(PARTS[plate])[1]] if over is None else np.zeros(1)).any(), (plate, "still hangs on a beard's bones")
        Pb, ki, kw = mesh(PARTS[beard]); root = (kw * (ki == H)).sum(1); edge = root > .9; tips = root < .15
        st, off, gap, sw, n = (0, ""), (0, ""), (0, ""), [], 0
        for name, C in man["clips"].items():
            ks = C["att"].get(slot)
            if not ks or H not in C["b"]: continue
            on = [f for f in range(C["frames"]) if ([a for fr, a in ks if fr <= f] or [None])[-1] == att]
            if not on: continue
            M = mats(C, on); n += len(on); h = M[:, H]; J = h[:, :4].reshape(-1, 2, 2); s = np.linalg.svd(J, compute_uv=False); st = max(st, (float(np.abs(s - 1).max()) * 100, name))
            at = lambda P, bi, bw: sum(bw[None, :, e:e + 1] * ap(M[:, bi[:, e]], P) for e in range(4))
            if mine.any():
                d = np.hypot(*np.moveaxis(at(Pf, bi, bw)[:, mine] - ap(h[:, None], Pf[mine]), -1, 0)); off = max(off, (float(d.max()), name))
            d = np.hypot(*np.moveaxis(at(Pb, ki, kw) - ap(h[:, None], Pb), -1, 0)); gap = max(gap, (float(d[:, edge].max()), name)); sw.append(np.ptp(d[:, tips], 0).mean() if tips.any() else 0)
        over_ = st[0] > .5 or off[0] > 1.5 or gap[0] > UNDER * .5; bad += over_
        print(f"{slot}:{att:6s} {n:5d} frames | skull stretched {st[0]:.2f} % ({st[1]})  face off it {off[0]:.2f} px ({off[1]}) | beard: at the cut {gap[0]:4.1f} px ({gap[1]})  its tips swing {np.mean(sw):4.1f} on average, {np.max(sw):4.1f} at most{'   OVER' if over_ else ''}")
    print("ok" if not bad else f"{bad} over"); return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
