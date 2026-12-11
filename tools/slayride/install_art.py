"""Install the generated Slay Ride art (art/slayride/raw/*.png, from orgen.py) into frontend/assets at the sizes and
paths the game reads (the High Peaks runtime is kept; only the pictures change).

    .venv/Scripts/python.exe tools/slayride/install_art.py [syms] [letters] [titles] [plates] [ui]

syms     the symbols: art/slayride/symbols_static/<ID>.png (edge-cleaned, fitted), then static_symbols.py builds the
         board's clips and the flat icons; the jackpot "?" present
letters  the lettering sheets cut into glyphs: abc_fur -> assets/glacier/A-Z.webp, num_ice -> assets/num/*.webp
titles   the win titles (BIG / MEGA / EPIC / TOTAL WIN), the game logo, the five bonus banners (buy menu + bonus intro)
plates   the scene plates and bonus walls (batch 3)
ui       the menu card scenes, loading cards, jackpot plaques (batch 3)

Every cut-out gets the same edge pass (the generator leaves a faint halo at alpha < 100: Engine reviewers call white
fringes on cut-outs a generic-AI tell): alpha 100..240 is stretched to 0..255.
"""
import os, subprocess, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, 'art', 'slayride', 'raw')
A = os.path.join(ROOT, 'frontend', 'assets')


def raw(name):
    return Image.open(os.path.join(RAW, name + '.png'))


def clean(im):
    im = im.convert('RGBA')
    a = np.asarray(im.getchannel('A')).astype(np.float32)
    a = np.clip((a - 100) * 255 / 140, 0, 255).astype(np.uint8)
    im.putalpha(Image.fromarray(a))
    return im


def save(im, rel, q=88):
    p = os.path.join(A, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, 'WEBP', quality=q, method=6)


def cover(im, w, h):
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def trim(im):
    bb = im.getchannel('A').point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(bb) if bb else im


def fit_alpha(im, w, h):
    """Trimmed and fitted inside w x h (aspect kept, centred)."""
    im = trim(clean(im))
    k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    out = Image.new('RGBA', (w, h))
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    return out


def width_to(im, w):
    """Trimmed and scaled to width w, its own height (titles and banners: the game sizes them by their own aspect)."""
    im = trim(clean(im))
    return im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)


SYM_IDS = 'H1 H2 H3 H4 L1 L2 L3 L4 L5 ZP ST GT GP FDG FDA FDR BS DS'.split()


def syms():
    out = os.path.join(ROOT, 'art', 'slayride', 'symbols_static')
    os.makedirs(out, exist_ok=True)
    for sid in SYM_IDS:
        fit_alpha(raw('sym_' + sid), 1024, 1024).save(os.path.join(out, sid + '.png'))
    fit_alpha(raw('sym_JPQ'), 320, 320).save(os.path.join(A, 'jackpot', 'q.webp'), 'WEBP', quality=90)
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'slayride', 'static_symbols.py'), *SYM_IDS], check=True)


def runs(v, gap):
    """[start, end) spans where v is set, split at gaps of >= gap unset."""
    out, s, last = [], None, None
    for i, on in enumerate(v):
        if on:
            if s is None:
                s = i
            elif i - last > gap:
                out.append((s, last + 1)); s = i
            last = i
    if s is not None:
        out.append((s, last + 1))
    return out


def glyphs(im, expect):
    """Cut a sprite sheet into glyph pictures, row by row, left to right; expect = glyphs per row."""
    im = clean(im)
    m = np.asarray(im.getchannel('A')) > 60
    rows = [r for r in runs(m.any(1), 12) if r[1] - r[0] > 20]
    if len(rows) != len(expect):
        raise SystemExit(f'rows: found {len(rows)}, expected {len(expect)}')
    out = []
    for (y0, y1), n in zip(rows, expect):
        band = m[y0:y1]
        cols = [c for c in runs(band.any(0), 8) if c[1] - c[0] > 12]
        if len(cols) != n:
            raise SystemExit(f'row at y={y0}: found {len(cols)} glyphs, expected {n}')
        for x0, x1 in cols:
            g = im.crop((x0, y0, x1, y1))
            out.append(trim(g))
    return out


def lettering(gl, names, folder, H=240, small=()):
    med = sorted(g.height for g in gl)[len(gl) // 2]
    k = (H * .94) / med
    for g, name in zip(gl, names):
        g = g.resize((max(1, round(g.width * k)), max(1, round(g.height * k))), Image.LANCZOS)
        if g.height > H:
            g = g.resize((max(1, round(g.width * H / g.height)), H), Image.LANCZOS)
        c = Image.new('RGBA', (g.width + 8, H))
        y = H - g.height - 6 if name in small else (H - g.height) // 2
        c.alpha_composite(g, (4, max(0, y)))
        save(c, f'{folder}/{name}.webp', 90)


def letters():
    abc = glyphs(raw('abc_fur'), [7, 7, 7, 5])
    lettering(abc, list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'glacier')
    num = glyphs(raw('num_ice'), [6, 6, 2])
    lettering(num, list('012345') + list('6789') + ['x', 'dollar', 'comma', 'dot'], 'num', small=('comma', 'dot'))


TITLES = {   # raw: (asset, width)
    'title_big': ('big_win.webp', 1400), 'title_mega': ('mega_win.webp', 1400),
    'title_epic': ('xtreme_win.webp', 1400), 'title_total': ('total_win.webp', 1400),
    'banner_chance': ('menu/logo_chance.webp', 640), 'banner_fillup': ('menu/logo_fillup.webp', 640),
    'banner_premium': ('menu/logo_premium_zombie.webp', 640), 'banner_nitro': ('menu/logo_nitro.webp', 640),
    'banner_midnight': ('menu/logo_midnight.webp', 640),
    'title_lastchance': ('last_chance.webp', 1000),   # SANTA'S STASH's LAST CHANCE (2026-12-10)
}


def titles():
    for name, (dst, w) in TITLES.items():
        save(width_to(raw(name), w), dst, 90)
    save(fit_alpha(raw('logo'), 1200, 400), 'logo.webp', 90)



def tiny_blank(rel):
    """A High Peaks overlay with nothing to show in Slay Ride (sign patches, neon letters, the snow-cloud strip): a
    16x9 transparent picture - the page still lays it, scaled, and it costs nothing to decode."""
    Image.new('RGBA', (16, 9)).save(os.path.join(A, rel), 'WEBP', lossless=True)


# the North Pole lounge: one flat picture (bg_base_nosmoke) is the base scene; the High Peaks depth layers (pines, lift,
# flag, drifts, bough) go - they were cut from the mountain plate. What lives in it: the chimney's simulated smoke
# (smokefx.js, billow clips), the lounge's windows breathing (skyfx.js), glints on the snow, falling snow.
LAYERS = {
    "provisional": False, "size": [3840, 2160],
    "back": {"src": "back.webp", "drift": [0, 0]}, "mid": {"src": "mid.webp"},
    "pines": [], "front": [],
    "chimney": {"x": 786, "y": 622, "k": 1.25, "clips": ["billow_a", "billow_b"], "every": [1900, 2900]},
    "windows": [[525, 830, 120, 110], [395, 1150, 240, 150], [135, 1140, 90, 120]],
    "sparkle": {"box": [900, 1500, 3000, 2100], "n": 10},
}


def plates():
    import json
    bg = raw('bg_base_nosmoke').convert('RGB')
    for dst in ('bonus_wall', 'scene/layers/back'):
        save(bg, dst + '.webp', 84)
        save(cover(bg, 1600, 900), dst + '_m.webp', 82)
    for f in ('mid', 'mid_m'):
        tiny_blank(f'scene/layers/{f}.webp')
    for src, dst in (('plate_premium', 'scene/plate_zombie'), ('plate_midnight', 'scene/plate_midnight'),
                     ('plate_nitro', 'scene/plate_nitro'), ('plate_stash', 'scene/plate_stash')):
        if os.path.exists(os.path.join(RAW, src + '.png')):
            im = raw(src).convert('RGB')
            save(cover(im, 2560, 1440), dst + '.webp', 84)
            save(cover(im, 1600, 900), dst + '_m.webp', 82)
        else:
            print('missing', src)
    for f in os.listdir(os.path.join(A, 'scene')):
        if f.startswith(('signpatch_', 'sign_off', 'zsign_off', 'clouds_zombie')):
            tiny_blank(os.path.join('scene', f))
    lp = os.path.join(A, 'scene', 'layers', 'layers.json')
    old = json.load(open(lp))
    cfg = dict(LAYERS, moods=old.get('moods'))
    json.dump(cfg, open(lp, 'w'), indent=1)



def exact(im, w, h):
    """Trimmed to its ink and stretched to exactly w x h (art the page lays at 100% 100%, often as a mask too)."""
    return trim(clean(im)).resize((w, h), Image.LANCZOS)


UI = {   # raw: (asset, w, h, kind)   cover: a full-bleed picture; exact: stretched cut-out; alpha: fitted cut-out
    'menu_chance': ('menu/chance.webp', 960, 540, 'cover'),
    'menu_fillup': ('menu/fillup.webp', 640, 960, 'cover'), 'menu_premium': ('menu/premium.webp', 640, 960, 'cover'),
    'menu_midnight': ('menu/midnight.webp', 640, 960, 'cover'), 'menu_nitro': ('menu/nitro.webp', 640, 960, 'cover'),
    'feature_card': ('feature_card.webp', 720, 970, 'exact'),
    'feature_box': ('feature_box.webp', 840, 1074, 'exact'),
    'jp_board': ('jackpot/board.webp', 600, 900, 'exact'),
    'jp_plaque_mini': ('jackpot/plaque_mini.webp', 640, 242, 'exact'), 'jp_plaque_minor': ('jackpot/plaque_minor.webp', 640, 242, 'exact'),
    'jp_plaque_major': ('jackpot/plaque_major.webp', 640, 242, 'exact'), 'jp_plaque_grand': ('jackpot/plaque_grand.webp', 640, 240, 'exact'),
    'jp_label_mini': ('jackpot/mini.webp', 480, 160, 'alpha'), 'jp_label_minor': ('jackpot/minor.webp', 480, 160, 'alpha'),
    'jp_label_major': ('jackpot/major.webp', 480, 160, 'alpha'), 'jp_label_grand': ('jackpot/grand.webp', 480, 160, 'alpha'),
    'bonus_btn': ('bonus_btn.webp', 400, 400, 'alpha'),
    'banner_box': ('banner_box.webp', 1440, 293, 'exact'),
    'tier_bg': ('tier_bg.webp', 1600, 890, 'exact'),
    'total_bg': ('total_bg.webp', 1400, 585, 'exact'),
}
ALIAS = {'feature_box': 'feature_card', 'total_bg': 'tier_bg'}


def window(im):
    """A board drawn with a solid enamel face (the image model paints the inside) made see-through: the face is the run of
    similar colour flooded from the picture's centre (its ink outline stops the flood), cleared with a 2 px soft edge.
    Returns the picture and the opening as fractions (left, top, right, bottom insets) for the CSS."""
    from PIL import ImageDraw, ImageFilter
    a = np.asarray(im.convert('RGBA')).astype(np.int32)
    H, W = a.shape[:2]
    c = np.median(a[H // 2 - 20:H // 2 + 20, W // 2 - 20:W // 2 + 20, :3].reshape(-1, 3), 0)
    near = (np.abs(a[..., :3] - c).max(-1) < 70) & (a[..., 3] > 200)
    m = Image.fromarray(np.where(near, 255, 0).astype(np.uint8)).copy()
    ImageDraw.floodfill(m, (W // 2, H // 2), 128)
    face = (np.asarray(m) == 128)
    face = np.asarray(Image.fromarray((face * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))) / 255
    out = a.copy()
    out[..., 3] = (a[..., 3] * (1 - face)).astype(np.int32)
    ys, xs = np.nonzero(face > .5)
    ins = (np.percentile(xs, 1) / W, np.percentile(ys, 1) / H, 1 - np.percentile(xs, 99) / W, 1 - np.percentile(ys, 99) / H)
    return Image.fromarray(out.astype(np.uint8)), [round(float(v), 3) for v in ins]


WINDOWS = {'jp_board'}


def ui():
    for name, (dst, w, h, kind) in UI.items():
        src = ALIAS.get(name, name)
        if not os.path.exists(os.path.join(RAW, src + '.png')):
            print('missing', src); continue
        im = raw(src)
        out = cover(im.convert('RGB'), w, h) if kind == 'cover' else exact(im, w, h) if kind == 'exact' else fit_alpha(im, w, h)
        if name in WINDOWS:
            out, ins = window(out)
            print(name, 'window insets l t r b', ins)
        save(out, dst, 88)
    lob = os.path.join(ROOT, 'art', 'slayride', 'lobby')
    os.makedirs(lob, exist_ok=True)
    for src, dst, (w, h) in (('lobby_tile', 'tile_3x4.png', (1200, 1600)), ('lobby_cover', 'cover_16x9.png', (1920, 1080))):
        if os.path.exists(os.path.join(RAW, src + '.png')):
            cover(raw(src).convert('RGB'), w, h).save(os.path.join(lob, dst))


if __name__ == '__main__':
    what = sys.argv[1:] or ['syms', 'letters', 'titles']
    for w in what:
        globals()[w]()
        print('installed', w)
