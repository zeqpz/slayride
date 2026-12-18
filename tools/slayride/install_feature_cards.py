"""The three intro cards (owner, 2026-12-17: "make the 3 intro boxes slightly different"): one wood-and-ice notice
board drawn three ways - bells and a purple bow (Santa's Sacks), a pine garland with bulbs (the bonus), frozen with a
chain (the extreme bonus) - from art/slayride/raw/card_wood_*.png (gemini-3-pro-image 2K on flat magenta).

Never stretched: each card is keyed off its magenta, cropped to the drawing, scaled UNIFORMLY to one width and padded
(transparent, at the top, where the decorations differ) to one common height, so the three share one box and one
aspect. The text box (.fin) of each is fitted inside the clear part of its own parchment panel.

  .venv/Scripts/python.exe tools/slayride/install_feature_cards.py [--debug DIR]

Writes frontend/assets/cards/card_{sacks,bonus,extreme}.webp and sets the cards' CSS variables in index.html.
"""
import argparse, os, re, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_wood_frames import key_alpha, fill_holes  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets", "cards")
INDEX = os.path.join(ROOT, "frontend", "index.html")
CARDS = (("sacks", "card_wood_sacks"), ("bonus", "card_wood_bonus.v2"), ("extreme", "card_wood_extreme.v2"))
OUT_W = 800          # a card is at most 340 CSS px wide: 680 px at DPR 2
PAD = 8              # transparent px round the drawing (the drop shadow's room is CSS's)
INSET = .02          # the text keeps this share of the card's width clear of the panel's frosted edge


def panel(fg, al):
    """The parchment: pale, warm, unsaturated, inside the frame. Its clear core = the rows and columns where nearly
    every pixel is parchment, so the frosted edge and anything laid over the panel stay outside the text box."""
    f = fg.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    m = (al > .98) & (r > 200) & (g > 185) & (b > 150) & (r - b < 75) & (r >= b)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    comp = fill_holes(lab == k)
    x, y, w, h = st[k, :4]
    box = comp[y:y + h, x:x + w]
    # the rows first (a garland dipping over the panel's top takes those rows out), then the columns over those rows
    ys = np.where(box.mean(1) > .9)[0]
    ys = ys[(ys >= ys[0]) & (ys <= ys[-1])]
    xs = np.where(box[ys[0]:ys[-1] + 1].mean(0) > .94)[0]
    return x + xs[0], y + ys[0], x + xs[-1] + 1, y + ys[-1] + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    cut = []
    for name, src in CARDS:
        im = np.asarray(Image.open(os.path.join(RAW, src + ".png")).convert("RGB"))
        fg, al = key_alpha(im)
        ys, xs = np.where(al > .5)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        p = panel(fg, al)
        s = (OUT_W - 2 * PAD) / (x1 - x0)                     # uniform: one scale for both axes
        rgba = np.dstack([fg, al * 255]).astype(np.uint8)[y0:y1, x0:x1]
        h = round((y1 - y0) * s)
        pic = Image.fromarray(rgba, "RGBA").resize((OUT_W - 2 * PAD, h), Image.LANCZOS)
        cut.append(dict(name=name, pic=pic, h=h, panel=[(p[0] - x0) * s + PAD, (p[1] - y0) * s, (p[2] - x0) * s + PAD, (p[3] - y0) * s]))
        print(name, "src", im.shape[1], "x", im.shape[0], "drawing", x1 - x0, "x", y1 - y0, "scale %.4f" % s)
    H = max(c["h"] for c in cut) + 2 * PAD
    css = {}
    for c in cut:
        top = H - PAD - c["h"]                                # the bottoms line up; the room left is at the top
        out = Image.new("RGBA", (OUT_W, H), (0, 0, 0, 0))
        out.alpha_composite(c["pic"], (PAD, top))
        f = os.path.join(OUT, f"card_{c['name']}.webp")
        out.save(f, "WEBP", quality=86, method=6)
        l, t, r, b = c["panel"]; t += top; b += top
        ins = INSET * OUT_W
        css[c["name"]] = dict(l=(l + ins) / OUT_W, r=1 - (r - ins) / OUT_W, t=(t + ins * .6) / H, b=1 - (b - ins) / H)
        print(c["name"], f"{OUT_W}x{H}", "%d KB" % (os.path.getsize(f) // 1024), "panel", [round(v) for v in (l, t, r, b)],
              {k: round(v, 4) for k, v in css[c["name"]].items()})
        if a.debug:
            os.makedirs(a.debug, exist_ok=True)
            d = Image.new("RGBA", out.size, (40, 60, 110, 255)); d.alpha_composite(out)
            d = np.asarray(d.convert("RGB")).copy(); v = css[c["name"]]
            cv2.rectangle(d, (round(v["l"] * OUT_W), round(v["t"] * H)), (round((1 - v["r"]) * OUT_W), round((1 - v["b"]) * H)), (0, 200, 255), 3)
            Image.fromarray(d).save(os.path.join(a.debug, f"card_{c['name']}.png"))
    ar = OUT_W / H
    block = ("  /* (install_feature_cards.py) the three intro cards: one box, one aspect, each its own picture and text box */\n"
             f"  .fboxes {{ --card-ar: {ar:.5f}; }}\n")
    for i, (name, _) in enumerate(CARDS):
        v = css[name]
        block += (f"  .fbox:nth-child({i + 1}) {{ --cimg: url(\"assets/cards/card_{name}.webp\"); "
                  f"--fin-l: {v['l'] * 100:.2f}%; --fin-r: {v['r'] * 100:.2f}%; --fin-t: {v['t'] * 100:.2f}%; --fin-b: {v['b'] * 100:.2f}%; }}\n")
    text = open(INDEX, encoding="utf-8").read()
    a0, a1 = "  /* CARDS-BEGIN */\n", "  /* CARDS-END */\n"
    if a0 not in text:
        sys.exit("index.html has no CARDS-BEGIN/CARDS-END block")
    text = re.sub(re.escape(a0) + ".*?" + re.escape(a1), lambda _: a0 + block + a1, text, count=1, flags=re.S)
    with open(INDEX, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("aspect %.5f, index.html updated" % ar)


if __name__ == "__main__":
    main()
