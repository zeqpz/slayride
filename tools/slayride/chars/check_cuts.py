"""Every change of drawing in every clip of the packed rig, looked at between the frames as the player draws them:
is the drawing on show smeared all the way through the cut?     check_cuts.py [frontend/assets/santa/rig/rig.json]
A hand, an arm or the whole figure must stay smeared from the frame before the cut to the frame after it (LEAST); a head
only has a touch on the cut itself. Exit code 1 if one shows sharp in the middle."""
import json, os, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
SNAP = {("hold", "flick")}                         # two drawings of one hand in one place: smeared on the cut only
LEAST = {"hand": .6, "arml": .6, "fig": .6, "head": .3, "bhead": .3}


def key_at(K, f):                                   # charrig.js keyAt
    if not K: return 0
    if f <= K[0][0]: return K[0][1]
    if f >= K[-1][0]: return K[-1][1]
    for a, b in zip(K, K[1:]):
        if a[0] <= f < b[0]: return a[1] + (b[1] - a[1]) * (f - a[0]) / (b[0] - a[0])


def main():
    rig = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "frontend", "assets", "santa", "rig", "rig.json"), encoding="utf-8"))
    axes = {}
    for p in rig["parts"]:
        if p.get("sm"):
            for a in p["att"]: axes.setdefault((p["slot"], a), set()).add(p["sm"])
    bad = n = 0
    for name, C in rig["clips"].items():
        fig = C["att"].get("fig", [])
        for slot, K in C["att"].items():
            for (_, old), (c, new) in zip(K, K[1:]):
                whole = next((a for t, a in reversed(fig) if t <= c - 1), "main")
                if old == new or (slot in ("hand", "arml", "head") and whole != "main"): continue       # (inside a whole-body drawing: not on show)
                n += 1
                low = 9
                a, b = (c - 1, c + 1) if slot in ("hand", "arml", "fig") and (old, new) not in SNAP else (c, c + .1)
                for i in range(int((b - a) * 32) + 1):
                    f = a + i / 32
                    d = old if f < c else new
                    low = min(low, max([key_at(C.get("sm", {}).get(slot, {}).get(x), f) for x in axes.get((slot, d), ())] or [0]))
                if low < LEAST[slot]:
                    bad += 1; print(f"  {name:10s} {slot:5s} {old:>7s} -> {new:7s} frame {c:3d}: smear falls to {low:.2f}")
    print(f"{n} cuts, {bad} go sharp")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
