"""Pack a Slay Ride live rig for the game: art/slayride/chars/<rig>/rig_build/rig + parts_rig -> frontend/assets/<rig>/rig/.

  <python> tools/slayride/chars/pack_rig.py [santa] [--fast] [--skin naughty|snowed|stash|nog ...]

  rig.json   bones, parts (offsets into geo.bin), slots, clips (offsets into clips.bin) and "atlas": for every GROUP of pieces
             its densities (texels per art px), each with its pages and where every picture sits on them
  geo.bin, clips.bin (int16), <group>_<density>_<page>.webp
Groups: core (him standing there, and the sprites his effects use), acts (the other hands and heads), figs (the whole-body
drawings, at .62 at most: they are only ever seen moving). A smear is packed at a third of the density: nothing in it is sharp.
--skin: the same pages drawn again from that outfit's pieces (parts_act/<skin>, cut_skin.py; a piece it does not have is the
base one) -> frontend/assets/santa/skin/<skin>/ - every picture in the same place, so a change of clothes is a change of pages.
--clips: only the motion (rig.json, clips.bin, geo.bin); the pages and their layout stay as they are.
--fast: one density, quick compression (a look at the motion, not for shipping)."""
import json, os, shutil, sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "slayride", "yeti"))
import yeti_pack  # noqa: E402  (pages_for)

DENS = {"core": [.375, .5, .75], "acts": [.375, .5, .75], "figs": [.375, .5, .62]}


def radial(n, stops):
    y, x = np.mgrid[0:n, 0:n] + .5
    r = np.hypot(x - n / 2, y - n / 2) / (n / 2)
    xs = [s[0] for s in stops]
    return Image.fromarray(np.dstack([np.interp(r, xs, [s[1][c] for s in stops]) for c in range(4)]).clip(0, 255).astype(np.uint8), "RGBA")


def lump(n, seed):
    """A clump of thrown snow, inked like the scene's: a lumpy white shape, lilac in its shade, a dark outline of uneven weight."""
    k, r = 4, np.random.default_rng(seed)
    N = n * k
    m = Image.new("L", (N, N), 0); d = ImageDraw.Draw(m)
    blobs = [(N * .5 + N * .2 * np.cos(a), N * .52 + N * .15 * np.sin(a), N * (.17 + .08 * r.random())) for a in np.linspace(0, 6.28, 6)[:-1] + r.random()] + [(N * .5, N * .5, N * .24)]
    for x, y, q in blobs:
        d.ellipse((x - q, y - q, x + q, y + q), fill=255)
    out = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ink = Image.new("L", (N, N), 0); e = ImageDraw.Draw(ink)
    for x, y, q in blobs:
        g = q + N * .035
        e.ellipse((x - g, y - g, x + g, y + g * 1.05), fill=255)
    out.paste((26, 22, 48, 255), (0, 0), ink)
    out.paste((172, 170, 226, 255), (0, 0), m)
    hi = Image.new("L", (N, N), 0); e = ImageDraw.Draw(hi)
    for x, y, q in blobs:
        e.ellipse((x - q * .95, y - q * 1.12, x + q * .8, y + q * .62), fill=255)
    out.paste((246, 248, 255, 255), (0, 0), Image.fromarray(np.minimum(np.asarray(hi), np.asarray(m))))
    return out.resize((n, n), Image.LANCZOS)


def sprites():
    out = {"ember": radial(96, [(0, (255, 240, 210, 255)), (.3, (255, 170, 80, 210)), (.65, (255, 120, 40, 60)), (1, (255, 110, 30, 0))]),
           "halo": radial(96, [(0, (255, 176, 96, 150)), (.18, (255, 150, 70, 96)), (.45, (255, 122, 44, 36)), (.75, (255, 106, 30, 8)), (1, (255, 100, 24, 0))]),
           "snowa": lump(64, 3), "snowb": lump(64, 11)}
    a = Image.new("RGBA", (104, 104), (0, 0, 0, 0)); d = ImageDraw.Draw(a)
    d.polygon([(18, 40), (46, 14), (84, 26), (92, 62), (62, 90), (26, 78)], fill=(26, 22, 30, 255))
    d.polygon([(28, 44), (48, 26), (76, 34), (80, 58), (60, 78), (36, 68)], fill=(150, 146, 156, 255))
    d.polygon([(34, 44), (50, 32), (66, 38), (52, 50)], fill=(214, 210, 218, 255))
    out["ash"] = a.resize((52, 52), Image.LANCZOS)
    c = Image.open(os.path.join(ROOT, "frontend", "assets", "sacks", "coin.webp")).convert("RGBA")
    for i in range(8):
        out[f"coin{i}"] = c.crop((i * 96, 0, i * 96 + 96, 96))
    return out


def picture(rig, tex, part_src, skin):
    base = os.path.join(ROOT, "art", "slayride", "chars", rig, "parts_rig", tex + ".png")
    if skin:
        char, _, piece = part_src[tex]
        p = os.path.join(ROOT, "art", "slayride", "chars", char, "parts_act", skin, piece + ".png")
        if os.path.exists(p):
            return Image.open(p).convert("RGBA")
    return Image.open(base).convert("RGBA")


def resize(im, w, h):
    a = np.asarray(im).astype(np.float32)                    # premultiplied: no colour leaks in from under the edge
    a[..., :3] *= a[..., 3:4] / 255
    ch = [np.asarray(Image.fromarray(a[..., c]).resize((w, h), Image.LANCZOS)) for c in range(4)]
    al = np.clip(ch[3], 0, 255)
    rgb = [np.where(al > .5, c * 255 / np.maximum(al, .5), 0).clip(0, 255) for c in ch[:3]]
    return Image.fromarray(np.dstack(rgb + [al]).astype(np.uint8), "RGBA")


def pages(rig, man, group, d, src, spr, out, prefix, fast, layout=None):
    """Draw a group's pages at density d into `out`; the layout is worked out once and reused for every skin."""
    rects = {}
    for p in man["parts"]:
        if p["group"] == group:
            k = d / 3 if p.get("sm") else d
            rects[p["tex"]] = (max(2, round(p["box"][2] * k)), max(2, round(p["box"][3] * k)))
    if group == "core":
        for k in spr:
            q = max(8, round(man["fx_px"][k] * max(d, .5) * 1.4))
            rects["fx_" + k] = (min(q, spr[k].width),) * 2
    if layout is None:
        layout = yeti_pack.pages_for([(k, w, h) for k, (w, h) in rects.items()])
    frames, files, total = {}, [], 0
    for i, (pw, ph, pos) in enumerate(layout):
        page = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        for k, (x, y) in pos.items():
            w, h = rects[k]
            page.paste(resize(spr[k[3:]] if k.startswith("fx_") else src(k), w, h), (x, y))
            frames[k] = [i, x, y, w, h]
        name = f"{group}_{int(round(d * 1000)):04d}_{i}.webp"
        page.save(os.path.join(out, name), "WEBP", quality=70 if fast else 86, alpha_quality=100, method=1 if fast else 4)
        files.append(name)
        total += os.path.getsize(os.path.join(out, name))
    return dict(d=d, pages=files, frames=frames), layout, total


def main():
    a = sys.argv[1:]
    fast = "--fast" in a
    skins = []
    while "--skin" in a:
        i = a.index("--skin"); a.pop(i); skins.append(a.pop(i))
    rig = next((x for x in a if not x.startswith("--")), "santa")
    base = os.path.join(ROOT, "art", "slayride", "chars", rig)
    SRC, DST = os.path.join(base, "rig_build", "rig"), os.path.join(ROOT, "frontend", "assets", rig, "rig")
    man = json.load(open(os.path.join(SRC, "rig.json")))
    sys.path.insert(0, HERE)
    import santa_rig as SR
    part_src = {p["tex"]: p["src"] for p in SR.parts()}
    spr = sprites()
    only_skins = bool(skins)
    keep = None
    if "--clips" in a:
        old = json.load(open(os.path.join(DST, "rig.json")))
        assert [(p["tex"], p["box"]) for p in old["parts"]] == [(p["tex"], p["box"]) for p in man["parts"]], "the pieces changed: pack in full"
        keep = old["atlas"]
    if not only_skins:
        if os.path.isdir(DST) and not keep:
            shutil.rmtree(DST)
        os.makedirs(DST, exist_ok=True)
        shutil.copyfile(os.path.join(SRC, "geo.bin"), os.path.join(DST, "geo.bin"))
        blob = bytearray()
        for c, C in man["clips"].items():
            C["o"] = len(blob)
            blob.extend(open(os.path.join(SRC, f"{c}.bin"), "rb").read())
            assert len(blob) - C["o"] == C["frames"] * len(C["b"]) * 12, c
        open(os.path.join(DST, "clips.bin"), "wb").write(bytes(blob))
        man["geo"], man["clips_bin"], man["atlas"] = "geo.bin", "clips.bin", {}
    if keep:
        man["atlas"] = keep
    for skin in skins if only_skins else [] if keep else [None]:
        out = DST if not skin else os.path.join(ROOT, "frontend", "assets", rig, "skin", skin)
        if skin:
            shutil.rmtree(out, ignore_errors=True)
            os.makedirs(out)
        cache = {}
        src = lambda t: cache.get(t) or cache.setdefault(t, picture(rig, t, part_src, skin))
        for g, ds in DENS.items():
            row = []
            for d in ([.5] if fast else ds):
                entry, _, total = pages(rig, man, g, d, src, spr, out, "", fast)
                row.append(entry)
                sizes = [Image.open(os.path.join(out, p)).size for p in entry["pages"]]
                print(f"  {skin or 'base'} {g} d{d}: {sizes} {total // 1024} KB")
            if not skin:
                man["atlas"][g] = row
    if not only_skins:
        man["coin"] = SR.HN.COIN if rig == "santa" else 0          # how wide the coin on his thumb is (art px): the one that flies takes over from it
        json.dump(man, open(os.path.join(DST, "rig.json"), "w"), separators=(",", ":"))
        sz = lambda f: os.path.getsize(os.path.join(DST, f)) // 1024
        print(f"rig.json {sz('rig.json')} KB  geo.bin {sz('geo.bin')} KB  clips.bin {sz('clips.bin')} KB; verts {sum(p['verts'] for p in man['parts'])}  bones {len(man['bones'])}")


if __name__ == "__main__":
    main()
