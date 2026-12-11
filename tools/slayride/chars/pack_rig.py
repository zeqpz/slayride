"""Pack a Slay Ride live rig for the game (the layout of tools/highpeaks/yeti/yeti_pack.py: atlases at 4 densities,
geo.bin, clips.bin) with this character's paths, and the cigar ember's glow drawn here (a light, not smoke).

  .venv/Scripts/python.exe tools/slayride/chars/pack_rig.py <rig>   -> frontend/assets/<rig>/rig/

Clips may be int16 (rig.json clips_q from char_rig.py: 12 bytes a bone a frame instead of 24); each clip's "o" is its
byte offset in clips.bin either way, and charrig.js decodes by clips_q. Prints the folder's size per file."""
import json, os, shutil, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "slayride", "yeti"))
import yeti_pack  # noqa: E402  (shelf_pack, pages_for, DENSITIES, FX_GROW)


def ember(path, n=96):
    y, x = np.mgrid[0:n, 0:n] + .5
    r = np.hypot(x - n / 2, y - n / 2) / (n / 2)
    a = np.clip(1 - r, 0, 1) ** 1.8
    core = np.clip(1 - r / .35, 0, 1)
    rgb = np.stack([255 * np.ones_like(r), 120 + 120 * core, 40 + 170 * core], -1)
    Image.fromarray(np.dstack([rgb, 255 * a]).astype(np.uint8)).save(path)


def pack(SRC, PARTS, FX, DST):
    rig = json.load(open(os.path.join(SRC, "rig.json")))
    if os.path.isdir(DST):
        shutil.rmtree(DST)
    os.makedirs(DST)
    shutil.copyfile(os.path.join(SRC, "geo.bin"), os.path.join(DST, "geo.bin"))
    per = 12 if rig.get("clips_q") else 24
    blob = bytearray()
    for c, C in rig["clips"].items():
        C["o"] = len(blob)
        blob.extend(open(os.path.join(SRC, f"{c}.bin"), "rb").read())
        assert len(blob) - C["o"] == C["frames"] * len(rig["bones"]) * per, c
    open(os.path.join(DST, "clips.bin"), "wb").write(bytes(blob))
    rig["geo"], rig["clips_bin"] = "geo.bin", "clips.bin"
    srcs = {}
    for p in rig["parts"]:
        srcs[p["tex"]] = (os.path.join(PARTS, p["tex"] + ".png"), p["box"][2], p["box"][3])
    for k in rig["fx"] + rig.get("live_fx", []):
        s = rig["fx_px"][k] * yeti_pack.FX_GROW
        srcs["fx_" + k] = (os.path.join(FX, k + ".png"), s, s)
    ims = {k: Image.open(path).convert("RGBA") for k, (path, _, _) in srcs.items()}
    rig["densities"] = []
    sizes = {}
    for d in yeti_pack.DENSITIES:
        tag = f"d{int(round(d * 1000)):04d}"
        os.makedirs(os.path.join(DST, tag))
        sized = {}
        for k, (path, w, h) in srcs.items():
            im = ims[k]
            tw, th = max(2, round(w * d)), max(2, round(h * d))
            if k.startswith("fx_"):
                s = min(tw / im.width, th / im.height, 1.0)
                tw, th = max(2, round(im.width * s)), max(2, round(im.height * s))
            sized[k] = im.resize((tw, th), Image.LANCZOS)
        pages = yeti_pack.pages_for([(k, im.width, im.height) for k, im in sized.items()])
        frames, files, total = {}, [], 0
        for pi, (pw, ph, pos) in enumerate(pages):
            page = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            for k, (x, y) in pos.items():
                page.paste(sized[k], (x, y))
                frames[k] = [pi, x, y, sized[k].width, sized[k].height]
            name = f"{tag}/p{pi}.webp"
            page.save(os.path.join(DST, name), "WEBP", quality=88, alpha_quality=100, method=6)
            files.append(name)
            total += os.path.getsize(os.path.join(DST, name))
        rig["densities"].append({"d": d, "pages": files, "frames": frames})
        sizes[tag] = (total, [f"{pw}x{ph}" for pw, ph, _ in pages])
    json.dump(rig, open(os.path.join(DST, "rig.json"), "w"), separators=(",", ":"))
    sz = lambda f: os.path.getsize(os.path.join(DST, f))
    core = sz("rig.json") + sz("geo.bin") + sz("clips.bin")
    print(f"rig.json {sz('rig.json')}  geo.bin {sz('geo.bin')}  clips.bin {sz('clips.bin')}  = {core / 1024:.0f} KB core; "
          f"verts {sum(p['verts'] for p in rig['parts'])}  bones {len(rig['bones'])}")
    for tag, (t, pg) in sizes.items():
        print(f"  {tag} {pg} {t / 1024:.0f} KB")


def main(rig):
    base = os.path.join(ROOT, "art", "slayride", "chars", rig)
    fx = os.path.join(base, "fx")
    os.makedirs(fx, exist_ok=True)
    ember(os.path.join(fx, "ember.png"))
    pack(os.path.join(base, "rig_build", "rig"), os.path.join(base, "parts_rig"), fx,
         os.path.join(ROOT, "frontend", "assets", rig, "rig"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "santa")
