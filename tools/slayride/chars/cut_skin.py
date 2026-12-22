"""Santa's and Brutus's outfits per world: the same drawings, dressed again, for the same meshes (rework 2026-12-22).

  <python> tools/slayride/chars/cut_skin.py sheets            the pictures a model edits (art/slayride/raw/_skin_<sheet>.png) and
                                                              the job files art/slayride/jobs/d4_skin_<world>.json
  <python> tools/slayride/orbatch.py art/slayride/jobs/d4_skin_<world>.json
  <python> tools/slayride/chars/cut_skin.py take <world>      the answers into chars/<char>/src/<world>/ (webp)
  <python> tools/slayride/chars/cut_acts.py <world>           cut like the base (each sheet laid on the base's by its linework)
  <python> tools/slayride/chars/cut_skin.py naughty           no model: the base pieces recoloured (oxblood coat, violet glass,
                                                              Brutus's eyes lit)
  <python> tools/slayride/chars/pack_rig.py santa --skin <world>
nog wears the base clothes; what he has there is the mug (santa_acts.py)."""
import json, os, sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_parts as cp  # noqa: E402
import cut_acts as ca  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
JOBS = os.path.join(ROOT, "art", "slayride", "jobs")
SHEETS = {"santa": ["body", "heads", "arms", "arms2", "limbs", "laugh", "rain", "rodeo", "whip", "lean"], "brutus": ["body", "brutus_heads"]}
KEEP = ("Reproduce the attached picture EXACTLY: the same drawings in the same places, the same poses, sizes, proportions, crop and framing, the same outlines and hatching, "
        "every face, hand, ring, watch, chain, cigar and boot unchanged, the fully TRANSPARENT background, nothing added between the drawings, nothing moved - with ONE change, the clothes and weather: ")
WORLDS = {
    "snowed": ("he has been standing in a blizzard for hours. The red coat becomes a heavy frozen burgundy-wine coat crusted with snow lying on its folds and shoulders; every band of black fur (collar, cuffs, hem, hat trim) "
               "becomes thick shaggy grey-white frosted fur with small icicles hanging from it; the hat's red part carries a cap of snow; the white beard and moustache are frozen: pale ice-blue shadows and a fringe of small "
               "icicles along their lower edge; frost on the brows; a dusting of snow on boots and trousers. Bare hands, rings, gold and glasses stay as they are, only a little frost on them. No falling snow, no smoke, no breath in the picture.",
               "he has been standing in a blizzard for hours: snow lies along his back, on his head and all along the antlers, small icicles hang from the antlers, the ears, the collar and the chest fur, his brown coat is frosted and a little darker. "
               "No falling snow in the picture."),
    "stash": ("he has taken his coat off to work: there is NO red coat at all and NO black fur anywhere on his body or arms. He wears only the blue-and-white striped shirt with the sleeves rolled up in thick rolls above the elbow "
              "(every sleeve and every fur cuff in the picture becomes that rolled-up striped shirt sleeve, ending where the fur cuff ended), wide dark-red leather braces with gold clips over his shoulders, the same belt, red trousers, "
              "boots and gold chains; the hat keeps its red but its fur trim is white. Where the coat hung there is empty transparent background.",
              ""),
}


def limbs():
    """h_away, the hanging arm, the raised arm's cuff and Brutus's own head on one sheet (cut_acts.limbs_layout)."""
    S = np.zeros((1024, 1536, 4), np.uint8)
    for name, (x, y, w, h, _, _) in ca.limbs_layout().items():
        char, sub = ("brutus", "parts_act") if name == "b_scowl" else ("santa", "parts_v3" if name == "cuff_r" else "parts_act")
        S[y:y + h, x:x + w] = np.asarray(Image.open(os.path.join(cp.OUT, char, sub, name + ".png")).convert("RGBA").resize((w, h), Image.LANCZOS))
    return S


def base_sheet(char, name):
    if name == "limbs":
        return limbs()
    if name == "body":
        d = os.path.join(cp.OUT, char, "parts_act")
        bx = json.load(open(os.path.join(d, "parts.json")))["parts"]["body"]["box"]
        S = np.zeros((1536, 1024, 4) if char == "santa" else (1024, 1536, 4), np.uint8)
        im = np.asarray(Image.open(os.path.join(d, "body.png")).convert("RGBA"))
        S[bx[1]:bx[1] + bx[3], bx[0]:bx[0] + bx[2]] = im
        return S
    return np.asarray(Image.open(os.path.join(cp.OUT, char, "src", name + ".webp")).convert("RGBA"))


def sheets():
    style = open(os.path.join(JOBS, "style.txt"), encoding="utf-8").read().strip()
    for char, L in SHEETS.items():
        for n in L:
            a = base_sheet(char, n)
            Image.fromarray(a).save(os.path.join(RAW, f"_skin_{char}_{n}.png"))
    for w, (man, beast) in WORLDS.items():
        jobs = []
        for char, L in SHEETS.items():
            for n in L:
                if char == "brutus" and not beast:
                    continue
                h, wd = base_sheet(char, n).shape[:2]
                txt = man if char == "santa" else beast
                if n in ("limbs", "rodeo") and beast:
                    txt = man + " His reindeer (or its head): " + beast
                jobs.append(dict(name=f"d4_{w}_{char}_{n}", aspect_ratio="1:1" if h == wd else "2:3" if h > wd else "3:2", background="transparent", quality="high",
                                 refs=[f"art/slayride/raw/_skin_{char}_{n}.png"], prompt=KEEP + txt + "\n\n" + style))
        json.dump(jobs, open(os.path.join(JOBS, f"d4_skin_{w}.json"), "w", encoding="utf-8"), indent=1)
        print(w, len(jobs), "jobs")


def take(world):
    for char, L in SHEETS.items():
        d = os.path.join(cp.OUT, char, "src", world)
        for n in L:
            p = os.path.join(RAW, f"d4_{world}_{char}_{n}.png")
            if os.path.exists(p):
                os.makedirs(d, exist_ok=True)
                Image.open(p).convert("RGBA").save(os.path.join(d, n + ".webp"), "WEBP", quality=92, alpha_quality=100, method=4)
                print(world, char, n)


def naughty():
    """The base pieces recoloured by what each colour is: the red cloth to oxblood, the gold glass of his spectacles to violet
    (inside their rims only), Brutus's eyes lit."""
    for char in ("santa", "brutus"):
        src, dst = os.path.join(cp.OUT, char, "parts_act"), os.path.join(cp.OUT, char, "parts_act", "naughty")
        os.makedirs(dst, exist_ok=True)
        parts = json.load(open(os.path.join(src, "parts.json")))["parts"]
        for f in sorted(os.listdir(src)):
            if not f.endswith(".png") or f[:-4] not in parts:          # (a piece an earlier rig had is no piece)
                continue
            a = np.asarray(Image.open(os.path.join(src, f)).convert("RGBA")).copy()
            rgb = a[..., :3].astype(np.float32)
            hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32)
            H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
            out = rgb.copy()
            name = f[:-4].split("~")[0]
            if char == "santa":
                red = np.clip((S - 165) / 45, 0, 1) * (((H < 5) | (H > 172)) & (V > 60))
                if name.startswith("a_"):                               # (his sleeve, round the elbow: not the rubies out on his hand)
                    x, y, w, h = json.load(open(os.path.join(src, "parts.json")))["parts"][f[:-4]]["box"]
                    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
                    d = np.hypot(x + xx * w / a.shape[1] - ca.ELBOW[0], y + yy * h / a.shape[0] - ca.ELBOW[1])
                    red = red * np.clip((215 - d) / 20, 0, 1) * (name != "a_cord")
                red = cv2.GaussianBlur(red.astype(np.float32), (0, 0), .8)[..., None]
                coat = np.stack([rgb[..., 0] * .72, rgb[..., 1] * .5 + 5, rgb[..., 2] * .75 + 26], -1)      # (his night scene darkens it again)
                out = rgb * (1 - red) + coat * red
                out = lens(out, a, name)
            else:
                out = eyes(out, a, name)
            a[..., :3] = np.clip(out, 0, 255).astype(np.uint8)
            Image.fromarray(a).save(os.path.join(dst, f))
        ca.faces(char, "naughty")
        print("naughty", char, len(os.listdir(dst)))


# the glasses' lenses and Brutus's eyes, as ellipses (sheet px; the piece's own placing puts them on it): x, y, rx, ry
LENSES = {"h_look": [(307, 197, 21, 18), (391, 197, 17, 18)], "h_front": [(720, 203, 29, 21), (828, 201, 28, 21)], "h_peer": [(1349, 215, 22, 20), (1438, 212, 17, 18)],
          "h_blow": [(830, 683, 21, 19), (905, 680, 17, 17)], "h_roar": [(1337, 692, 22, 19), (1426, 692, 19, 18)],
          "p_lean": [(863, 220, 24, 20), (947, 218, 21, 19)], "p_laugh": [(318, 152, 27, 20), (384, 112, 22, 18)], "p_rain": [(486, 168, 14, 12), (536, 172, 15, 12)],
          "p_rodeo": [(290, 188, 12, 10), (332, 170, 11, 9)], "p_whip": [(610, 218, 15, 15), (654, 210, 12, 14)]}
EYES = {"b_scowl": [(430, 345, 48, 24), (316, 356, 20, 12)], "b_bellow": [(415, 262, 32, 24), (346, 210, 13, 12)], "b_glance": [(1050, 290, 34, 20), (1132, 250, 18, 20)], "b_smug": [(1066, 780, 40, 16), (975, 782, 20, 12)]}


def ellipses(shape, meta, name, spec, soft=1.2):
    m = np.zeros(shape[:2], np.float32)
    bx, M = meta[name]["box"], meta[name].get("m")
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
    for x, y, rx, ry in spec:
        if M:
            k = np.hypot(M[0][0], M[1][0])
            x, y, rx, ry = M[0][0] * x + M[0][1] * y + M[0][2], M[1][0] * x + M[1][1] * y + M[1][2], rx * k, ry * k
        d = ((xx + bx[0] - x) / rx) ** 2 + ((yy + bx[1] - y) / ry) ** 2
        m = np.maximum(m, np.clip((1.06 - d) * 6, 0, 1))
    return cv2.GaussianBlur(m, (0, 0), soft)


def lens(out, a, name):
    meta = json.load(open(os.path.join(cp.OUT, "santa", "parts_act", "parts.json")))["parts"]
    if name == "h_away":
        g = json.load(open(os.path.join(cp.OUT, "santa", "parts_face", "parts.json")))["geo"]
        spec = [(*g["lens_" + k]["c"], g["lens_" + k]["r"], g["lens_" + k]["r"]) for k in ("n", "f")]
    elif name in LENSES:
        spec = LENSES[name]
    else:
        return out
    if a.shape[1] != meta[name]["box"][2] and a.shape[1] != meta[name]["box"][2] + 0:
        return out                                             # (a smear: its lens is a streak already)
    m = ellipses(a.shape, meta, name, spec)
    gold = np.clip((out[..., 0] - out[..., 2] - 40) / 50, 0, 1)      # the tinted glass, not the white of an eye behind it
    lum = out.mean(-1, keepdims=True) / 255
    vio = np.concatenate([70 + 190 * lum ** 1.1, 20 + 150 * lum ** 1.8, 140 + 150 * lum], -1)
    w = (m * gold)[..., None]
    return out * (1 - w) + vio * w


def eyes(out, a, name):
    meta = json.load(open(os.path.join(cp.OUT, "brutus", "parts_act", "parts.json")))["parts"]
    if name not in EYES or a.shape[1] != meta[name]["box"][2]:
        return out
    m = ellipses(a.shape, meta, name, EYES[name])
    lum = out.mean(-1, keepdims=True) / 255
    lit = np.concatenate([150 + 140 * lum, 40 + 200 * lum ** 1.6, 235 + 40 * lum], -1)
    white = np.clip((lum[..., 0] - .32) / .25, 0, 1)
    halo = ellipses(a.shape, meta, name, [(x, y, rx * 1.6, ry * 1.9) for x, y, rx, ry in EYES[name]], 9) * .42
    out = out * (1 - halo[..., None]) + np.array((176, 70, 255)) * halo[..., None] * np.clip(lum + .35, 0, 1) + out * halo[..., None] * .35
    w = (m * white)[..., None]
    return out * (1 - w) + lit * w


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "sheets":
        sheets()
    elif a[0] == "take":
        take(a[1])
    elif a[0] == "naughty":
        naughty()
