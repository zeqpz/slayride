"""Santa's hands in every act: how far each wrist bends against its forearm while that drawing is on show, and how big each hand is.

  <python> tools/slayride/chars/check_hands.py
A right drawing turned further than a wrist turns reads as a wrong one (owner, 2026-12-22): LIMIT degrees either way. All the
drawings of a hand have to be one size, or it swells on a cut: SAME. Sizes are the drawings' own, by hands.py's scale, against
the master's face (h_front, art px). Exit code 1 if anything is over."""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hands as HN  # noqa: E402
import santa_acts as SA  # noqa: E402
import santa_rig as SR  # noqa: E402

LIMIT, SAME = 60, .05
CA_SCALE = {n: math.hypot(p["m"][0][0], p["m"][1][0]) for n, p in SR.ACT.items() if "m" in p}      # each sheet's own placing
FACE = dict(brim_to_moustache=142, brim_to_beard_end=350, cheek_to_cheek=185, ear_to_ear=242)      # measured on h_front
MASTER = ("own", "hold", "flick", "many")
OPEN_LEN = 269                                       # the open hand, wrist crease to its longest finger's tip (sheet px)


def main():
    bad = 0
    print("wrist against forearm, degrees, while on show")
    for name, C in SA.CLIPS.items():
        K = C["att"].get("hand")
        if not K:
            continue
        fig, seen = C["att"].get("fig", [(0, "main")]), {}
        for f in range(C["n"]):
            if [k[1] for k in fig if k[0] <= f][-1] != "main":
                continue
            a = [k[1] for k in K if k[0] <= f][-1]
            b = "hand_r" if a in MASTER else a + "_h"
            w = SA.pose(name, f, C["n"]).get(b, (0,))[0]
            lo, hi = seen.get(a, (w, w)); seen[a] = (min(lo, w), max(hi, w))
        over = [a for a, (lo, hi) in seen.items() if max(-lo, hi) > LIMIT]
        bad += len(over)
        print(f"  {name:12s} " + "   ".join(f"{a} {lo:+.0f}..{hi:+.0f}" + (" OVER" if a in over else "") for a, (lo, hi) in seen.items()))
    print(f"hand sizes: art px to a finger, across the row of them (hands.py ROW); the leash hand, as painted: {HN.FINGER:.1f}")
    for a in HN.ROW:
        if a == "arm_l":
            continue
        t = (SR.ACT.get("own_fore_r") if a == "own" else SR.ACT[a])["taper"]      # what the cut pieces really have
        k = t[6] * (1 if a in ("own", "a_hold", "a_flick", "a_many") else CA_SCALE[a])
        v = HN.row(a) * k; off = v / HN.FINGER - 1
        bad += abs(off) > SAME + .005
        print(f"  {a:9s} {HN.row(a):5.1f} drawn  x {k:.3f} = {v:4.1f}  {off * 100:+5.1f} %{'  OVER' if abs(off) > SAME + .005 else ''}")
    n, w = OPEN_LEN * SR.ACT["a_open"]["taper"][6] * CA_SCALE["a_open"], math.dist(*HN.ROW["a_fist"][:2]) * SR.ACT["a_fist"]["taper"][6] * CA_SCALE["a_fist"]
    print(f"  open hand {n:.0f} long: {n / FACE['brim_to_beard_end']:.2f} of brim to beard's end ({n / FACE['brim_to_moustache']:.2f} of brim to moustache);"
          f" fist {w:.0f} across: {w / FACE['ear_to_ear']:.2f} of the face ear to ear ({w / FACE['cheek_to_cheek']:.2f} cheek to cheek)")
    print("ok" if not bad else f"{bad} over")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
