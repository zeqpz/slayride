"""Slay Ride: the lobby art for engine.io - a 16:9 cover (3840x2160) and a 3:4 tile (3072x4096), each built from a
BACKGROUND and a FOREGROUND, as the studio's Media Editor builds them (forked from High Peaks' gen_covers.py, 2026-11-23):
a bright background with no text, and one transparent "key item" - a single main character - in the key focus area.

  background   the North Pole yard with nobody in it, loud and bright: the game's red-and-cream candy swirl sky, snowy
               pines, the cabin with its lights, gifts, gold coins, candy canes and snowflakes round the edges, the
               middle left calm for the character. One painted for each shape. NO text (owner rule from Power Outage,
               2026-11-18: the lobby shows the name itself).
  foreground   the game's pimp Santa, waist up, big enough to fill the focus box (a reviewer rejected a tile with two
               characters - Brutus the reindeer stays out - and a small pre-shrunk foreground). Painted on a
               transparent background.

usage:  python tools/slayride/gen_covers.py gen [bg_16x9|bg_3x4|fg_santa ...]   paint (art/slayride/raw/cover_<name>[.vN].png)
        python tools/slayride/gen_covers.py build     -> art/slayride/lobby/media/bg_16x9.png, bg_3x4.png, fg_santa.png
                                                         (the Media Editor's layers) and cover_16x9.png, cover_3x4.png
                                                         (+ .jpg): the two put together, to check
"""
import concurrent.futures as cf, glob, json, os, sys
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orgen

ROOT = orgen.ROOT
RAW = orgen.RAW
MEDIA = os.path.join(ROOT, "art", "slayride", "lobby", "media")
SCENE_REF = os.path.join(RAW, "lobby_cover.png")                     # the earlier one-picture cover: the scene and its style
SANTA_REF = os.path.join(RAW, "santa_master_nosmoke.png")            # the game's Santa
POSE_REF = os.path.join(RAW, "lobby_tile.png")                       # his waist-up pose from the earlier tile
STYLE = open(os.path.join(ROOT, "art", "slayride", "jobs", "style.txt"), encoding="utf-8").read().strip()
NOTEXT = ("ABSOLUTELY NO text, NO letters, NO numbers, NO logos, NO words, NO signs with writing anywhere (any sign "
          "board is blank wood). ")
BG = ("The BACKGROUND plate of an online slot game's lobby art - scenery only: NO characters, NO people, NO animals, NO "
      "reindeer, nobody in it. " + NOTEXT +
      "Scene: the North Pole yard of the attached picture - the same inked style and the same place - on its brightest, "
      "most festive day. The whole sky is a huge bold sunburst SWIRL of alternating bright cherry red and warm cream "
      "stripes, like a candy-cane spiral, fanning out from behind the middle, with a warm golden glow at its centre and a "
      "few fat white clouds. Deep snow in bright white with lilac-blue shadow shapes; snowy pine trees in fresh green; "
      "the snowy log cabin with its glowing warm yellow windows and strings of coloured Christmas lights at one side; an "
      "empty red sleigh. Scattered round the EDGES of the picture, big and bold: shiny gold coins, wrapped gift boxes "
      "with gold bows, candy canes, holly with red berries, bright green cannabis leaves, a frosty bottle of hooch, white "
      "snowflakes. The MIDDLE of the picture is kept calm and open - just the sky swirl and clean snow - because a "
      "character will be placed over it. Very saturated, very bright, festive colours: cherry red, cream, snow white, "
      "pine green, gold, ice blue. Bright right out to every edge and corner: NO dark edges, NO vignette, NO night, NO "
      "black or navy areas, NO heavy shadow. Full-bleed, the picture runs off all four sides.\n\n" + STYLE)
FG = ("One character on a fully TRANSPARENT background with nothing else in the picture: no scenery, no ground, no "
      "shadow, no text, no border. The character is the big buff pimp Santa of the first attached picture, the SAME "
      "character exactly - round gold-tinted sunglasses, a fat lit cigar, the huge white beard, the red Santa hat, the "
      "long red fur-trimmed coat with black fur over a blue-and-white striped shirt stretched over his big belly, heavy "
      "gold chains with a big gold snowflake medallion, gold rings and a gold watch. Shown from the WAIST UP as in the "
      "second attached picture, but SMALLER in the frame so his WHOLE outline is inside the picture: clear empty "
      "transparent space on the LEFT, the RIGHT and above his hat - his coat's outer edges, both shoulders, both elbows "
      "and the hat's pom-pom all stay well inside the frame and never touch the left, right or top edge. ONLY the "
      "bottom is cut: his body runs off the BOTTOM edge of the picture at the waist (no legs, no ground). He takes "
      "about 80% of the picture's width. A cocky hero pose, leaning a little toward "
      "the viewer with a mean grin round his cigar: one gloved hand tipping his sunglasses down, the other fist with its "
      "rings held up by his chest. Bold, bright, saturated colours; a thick black ink outline all the way round him. "
      "NO smoke from the cigar (smoke is added separately). No text anywhere.\n\n" + STYLE)
JOBS = {
    "bg_16x9": dict(prompt=BG + " Wide landscape composition: the cabin at the left, the sleigh at the right, the pines "
                    "along both sides, the open calm middle.", aspect_ratio="16:9", size="3840x2160", refs=[SCENE_REF]),
    "bg_3x4": dict(prompt=BG + " Tall portrait composition: the swirl filling the top half, the cabin small at one side, "
                   "snow rolling down the bottom half, the open calm middle.", aspect_ratio="3:4",
                   size="2448x3264", refs=[SCENE_REF]),
    "fg_santa": dict(prompt=FG, aspect_ratio="3:4", size="2448x3264", background="transparent", refs=[SANTA_REF, POSE_REF]),
}
SIZES = {"16x9": (3840, 2160), "3x4": (3072, 4096)}
# Santa on each cover: his height as a share of the cover's, and where his middle and his bottom edge sit
PLACE = {"16x9": dict(h=.94, cx=.5, bottom=1.0), "3x4": dict(h=.74, cx=.5, bottom=1.0)}


def gen(name):
    j = dict(JOBS[name], name="cover_" + name)
    rec = orgen.generate(j)
    if rec.get("error") and j.get("size"):      # the model refused that size: let it pick one for the aspect
        j.pop("size")
        rec = orgen.generate(j)
    return rec


def latest(name):
    files = sorted(glob.glob(os.path.join(RAW, f"cover_{name}*.png")), key=os.path.getmtime)
    if not files:
        raise SystemExit(f"no art/slayride/raw/cover_{name}*.png - run `gen {name}` first")
    return files[-1]


def cover_fit(im, size):
    """Scale to cover `size` and crop the overhang off evenly (the model's frame is near the aspect, not always on it)."""
    W, H = size
    k = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def key_figure(im):
    """The painted figure (transparent background) -> RGBA with a clean edge: the generator leaves a faint halo at
    alpha < 100 (Engine reviewers call white fringes on cut-outs a generic-AI tell), so alpha 100..240 -> 0..255."""
    im = im.convert("RGBA")
    a = np.asarray(im.getchannel("A")).astype(np.float32)
    im.putalpha(Image.fromarray(np.clip((a - 100) * 255 / 140, 0, 255).astype(np.uint8)))
    return im


def trim(im, pad=6):
    bb = im.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox()
    return im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), bb[3]))   # the bottom: his own cut edge


def vivid(im, sat=1.12):
    """A touch more colour on a background (kept gentle: the paint is already loud)."""
    from PIL import ImageEnhance
    return ImageEnhance.Color(im).enhance(sat)


def compose(bg, fg, name):
    W, H = bg.size
    p = PLACE[name]
    h = round(H * p["h"])
    f = fg.resize((round(fg.width * h / fg.height), h), Image.LANCZOS)
    x, y = round(W * p["cx"] - f.width / 2), round(H * p["bottom"]) - h
    out = bg.convert("RGBA")
    # he is lifted off the scenery by a soft bright halo and a soft shadow under it - both from his own outline
    a = Image.new("L", (W, H), 0)
    a.paste(f.getchannel("A"), (x, y))
    glow = a.filter(ImageFilter.GaussianBlur(H * .022)).point(lambda v: min(255, int(v * 1.5)))
    out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (W, H), (255, 255, 255)).split(), glow.point(lambda v: int(v * .7)))))
    shade = Image.new("L", (W, H), 0)
    shade.paste(f.getchannel("A"), (x + round(H * .008), y + round(H * .012)))
    shade = shade.filter(ImageFilter.GaussianBlur(H * .008))
    out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (W, H), (20, 40, 110)).split(), shade.point(lambda v: int(v * .32)))))
    out.alpha_composite(f, (x, y))
    return out.convert("RGB")


def edge_report(im, name):
    """Reviewers reject dark edges: the mean brightness of the outer 4% frame, and of its darkest side."""
    g = np.asarray(im.convert("L")).astype(np.float32) / 255
    k = max(8, round(min(g.shape) * .04))
    sides = dict(top=g[:k].mean(), bottom=g[-k:].mean(), left=g[:, :k].mean(), right=g[:, -k:].mean())
    hsv = np.asarray(im.convert("HSV")).astype(np.float32) / 255
    return (f"{name}: {im.size[0]}x{im.size[1]} | mean brightness {g.mean():.2f}, saturation {hsv[..., 1].mean():.2f} | "
            f"edges " + ", ".join(f"{s} {v:.2f}" for s, v in sides.items()))


def build():
    os.makedirs(MEDIA, exist_ok=True)
    fg = trim(key_figure(Image.open(latest("fg_santa"))))
    fg.save(os.path.join(MEDIA, "fg_santa.png"), optimize=True)
    a = np.asarray(fg.getchannel("A"))
    print(f"fg_santa: {fg.size[0]}x{fg.size[1]} | {100 * (a > 250).mean():.0f}% solid, {100 * (a < 5).mean():.0f}% clear, "
          f"{100 * ((a >= 5) & (a <= 250)).mean():.1f}% edge")
    for name, size in SIZES.items():
        bg = vivid(cover_fit(Image.open(latest("bg_" + name)).convert("RGB"), size))
        bg.save(os.path.join(MEDIA, f"bg_{name}.png"), optimize=True)
        print(edge_report(bg, "bg_" + name))
        im = compose(bg, fg, name)
        png = os.path.join(MEDIA, f"cover_{name}.png")
        im.save(png, optimize=True)
        im.save(png[:-4] + ".jpg", quality=92, optimize=True)
        print(edge_report(im, "cover_" + name), f"| {os.path.getsize(png) // 1024} KB")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "gen":
        names = args or list(JOBS)
        with cf.ThreadPoolExecutor(max_workers=len(names)) as ex:
            for rec in ex.map(gen, names):
                print(json.dumps(rec), flush=True)
    elif cmd == "build":
        build()
