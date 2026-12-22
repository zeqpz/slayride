"""The Christmas crackers (raw art: art/slayride/jobs/e5_cracker.json) -> frontend/assets/fx/cracker.webp/.json, scraps.webp/.json

red0 red1 redL redR / gold0 ...   whole, pulled taut and splitting, the two torn halves - each pair on one centre line
bang0-5                            the snap, six drawings
s0-23                              torn paper, foil, ribbons and stars (the crackers' and the win screens' confetti)"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keying as K
from atlas import pack, ROOT
raw = lambda n: Image.open(os.path.join(ROOT, "art", "slayride", "raw", n + ".png"))


def cracker(name, tag, w):
    im = K.solid(raw(name), lo=60, hi=150); W, H = im.size; out = {}
    ps = K.parts(im, join=17); big = sorted([p for p in ps if p[1][2] > 500], key=lambda p: -p[1][2] * p[1][3])[:4]
    top = sorted([p for p in big if p[1][1] + p[1][3] / 2 < H / 2], key=lambda p: p[1][0]); low = sorted([p for p in big if p[1][1] + p[1][3] / 2 >= H / 2], key=lambda p: p[1][0])
    k = w / top[0][1][2]                                     # one scale for all four: the whole one is w wide
    for t, (c, b) in zip((f"{tag}0", f"{tag}1", f"{tag}L", f"{tag}R"), top + low): out[t] = K.fit(c, w=round(b[2] * k)); print(t, out[t].size)
    return out


if __name__ == "__main__":
    P = {**cracker("e5_red", "red", 430), **cracker("e5_gold", "gold", 520)}
    b = K.solid(raw("e5_bang"), lo=60, hi=150, holes=False)
    for i in range(6): P[f"bang{i}"] = K.fit(b.crop((i % 3 * 906, i // 3 * 765, i % 3 * 906 + 906, i // 3 * 765 + 765)), w=420)
    pack("cracker", P, 2048)
    s = K.solid(raw("e5_scraps"), lo=60, hi=150); ps = [p for p in K.parts(s, join=9) if p[1][2] * p[1][3] > 6000]; print(len(ps))
    pack("scraps", {f"s{i}": K.fit(c, w=76, h=76) for i, (c, _) in enumerate(ps)}, 512)
