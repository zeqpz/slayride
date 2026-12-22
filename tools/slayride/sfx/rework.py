"""The 2026-12-22 rework's sounds (docs/rework/log/sound.md): the landings remade so each is what it is made of, the four
worlds' transition kits, Santa's and Brutus's foley, the small things in the yard and the menus. Built like build.py's
(same pieces, same mastering), from the takes spec.py asks for under "the rework".

  python rework.py [name ...]        -> art/slayride/sfx_raw/build/<stem>_<n>.wav + build/rework.json, and a line of measures each
  python deliver_rework.py [name ...]   ships them

SETS: name -> (builder, target LUFS, fade-out s, what it is, where: 'assets' = replaces an old sfx_* file, 'sound' = new,
frontend/assets/sound/<name>_<n>)."""
import json, os, sys
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import synth as S
import xmas as X
import build as B
from audio import SR, hz

OUT = os.path.join(A.RAW, 'build')


def hp(x, f, order=2):
    return A.hp(x, f, SR, order)


def lp(x, f, order=2):
    return A.lp(x, f, SR, order)


def air(x, amount=-26.0, lo=5000, f=11500, seed=0):
    """The top the generator does not make (its takes are 24 kHz: nothing over 12 kHz). The 5-11 kHz band is bent through a
    half-wave curve, which puts harmonics of it an octave up, and only what lands over 11.5 kHz is mixed under, `amount` dB
    against the whole - it follows the sound's own attack, so it reads as a sharper edge, never as hiss."""
    b = signal.sosfiltfilt(signal.butter(4, [lo, 11000], 'bandpass', fs=SR, output='sos'), x, axis=0)
    p = np.abs(b).max() + 1e-12
    h = np.maximum(b / p, 0) ** 1.5
    h = signal.sosfiltfilt(signal.butter(4, [f, 17500], 'bandpass', fs=SR, output='sos'), h, axis=0)
    r = np.sqrt(np.mean(np.square(h))) + 1e-12
    return x + h * (np.sqrt(np.mean(np.square(x))) / r) * 10 ** (amount / 20)


def best(name, maxdur, n, mode='main', **kw):
    return B.pick(name, maxdur, n, mode=mode, **kw)


def pick_keys(name, keys, maxdur, start=None):
    """Named takes, in this order, from the take's loudest hit (or `start` s): when an ear-by-measure pick beats the scorer"""
    out = []
    for k in keys:
        x = B.clean(f'{name}_{k}')
        d = A.envelope_db(x, SR, .002); pk = int(np.argmax(d)); i = pk
        if start is None:
            while i > 0 and d[i] > d[pk] - 24 and pk - i < int(.06 * SR):
                i -= 1
            i = max(0, i - int(.003 * SR))
        else:
            i = int(start * SR)
        out.append((B.tail_fade(x[i:i + int(maxdur * SR)], .12), f'{name}_{k}'))
    return out


# ------------------------------------------------------------------ the landings (index.html LAND_FOLEY)
def tone(freqs, dur, tau, seed=0, gains=None):
    """A material's own ring: a few inharmonic partials, struck"""
    t = np.arange(int(dur * SR)) / SR
    rng = np.random.default_rng(seed)
    o = sum((gains[i] if gains else 1 / (1 + i)) * np.sin(2 * np.pi * f * (1 + rng.uniform(-.006, .006)) * t + rng.uniform(0, 6)) * np.exp(-t / (tau / (1 + .5 * i)))
            for i, f in enumerate(freqs))
    return B.ends(o * X.env(len(t), .0006, 1e9), .02)


LAND = {   # raw takes, excerpt s, high-pass, tone (partials, tau, level), air dB, n
    'bottle': dict(raw='l_bottle', dur=.24, hp=480, tone=([1865, 4230, 6940], .06, -4), air=-24, n=3),
    'coin':   dict(raw='l_coin', dur=.36, hp=700, tone=([2349, 5320, 8100], .11, -7), air=-20, n=2),
    'chain':  dict(raw='l_chain', dur=.4, hp=500, tone=None, air=-20, n=3),
    'jar':    dict(raw='l_jar', dur=.3, hp=300, tone=([1174, 2960], .035, -10), air=-26, n=3),
    'card':   dict(raw='l_card', dur=.15, hp=1300, tone=None, air=-18, n=2),
    'fur':    dict(raw='l_fur', dur=.17, hp=170, lp=2600, soft=.012, tone=None, air=None, n=3),
    'mug':    dict(raw='l_mug', dur=.14, hp=520, tone=([1318, 3310], .026, -3), air=-26, n=3),
    'block':  dict(raw='l_block', dur=.12, hp=380, tone=([988, 2480], .016, -8), air=-28, n=3),
    'snow':   dict(raw='l_snow', dur=.2, hp=900, soft=.02, tone=None, air=-20, n=4),
}


def land(kind, variant='b'):
    L = LAND[kind]
    segs = B.hit(L['raw'], L['dur'], 6)
    segs = segs[:max(L['n'], 1)]
    out = []
    for i in range(L['n']):
        seg, key = segs[i % len(segs)]
        if i >= len(segs):
            seg = A.pitch_shift_resample(seg, (-1) ** i * .8)
        y = hp(seg, L['hp'] if variant == 'b' else 120)
        if L.get('lp'):
            y = lp(y, L['lp'])
        if L.get('soft'):
            y = B.fade_in(y, L['soft'])
        layers = [(y, 0, 0)]
        if L['tone'] and variant == 'b':
            f, tau, rel = L['tone']
            layers.append((tone([q * (1 + .012 * (i - 1)) for q in f], min(L['dur'], .3), tau, seed=i), .003, rel))
        m = B.mix(layers, L['dur'] + .02)
        out.append((air(m, L['air'], seed=i) if L['air'] else m, dict(src=key)))
    return out


def reel_stop():
    """The one low sound of a landing: the old master with its boxy 150-500 Hz turned down, so seven of them do not pile up"""
    out = []
    for i in range(1, 4):
        x, _ = A.read_wav(OLD(f'sfx_reel_stop_{i}'))
        out.append((eq(eq(x, 260, -5, .9), 1900, 5, .8), dict(src='sfx_reel_stop')))
    return out


def bong_rip():
    """The old masters read as a hum (centroid 340 Hz, as alike the fireplace loop as its own takes): the boom under the bubbles
    down, small quick bubbles high in the water and the hiss of the draw over them"""
    out = []
    for i in range(1, 4):
        x, _ = A.read_wav(OLD(f'sfx_bong_rip_{i}'))
        d = len(x) / SR
        y = eq(eq(eq(x, 230, -7, .8), 900, 5, .7), 2600, 7, .7)
        hi = X.bubbles(d, seed=900 + i, rate=(.012, .034), f=(700, 1700), deep=False)
        t = np.arange(len(x)) / len(x)
        draw = lp(hp(np.random.default_rng(910 + i).standard_normal((len(x), 2)), 2200), 9000) * (np.sin(np.pi * np.clip(t * 1.05, 0, 1)) ** .6 * (.75 + .25 * np.sin(2 * np.pi * 9 * t * d)))[:, None]
        n = min(len(hi), len(x))
        out.append((B.mix([(y, 0, 0), (hi[:n], 0, -7), (draw, 0, -15)], d), dict(src='sfx_bong_rip')))
    return out


def OLD(base):
    """The 2026-12-11 master a remake starts from, kept aside the first time it is replaced (so a rebuild never works on its own output)"""
    keep = os.path.join(A.RAW, 'old_masters'); os.makedirs(keep, exist_ok=True)
    p = os.path.join(keep, base + '.wav')
    if not os.path.exists(p):
        import subprocess
        b = subprocess.run(['git', '-C', A.ROOT, 'show', f'bbe89f6:art/slayride/sfx_masters/{base}.wav'], capture_output=True, check=True).stdout
        open(p, 'wb').write(b)
    return p


def eq(x, f0, db, q=1.0):
    """One bell filter (RBJ), zero phase (half the gain each way)"""
    a_ = 10 ** (db / 80); w = 2 * np.pi * f0 / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    b = np.array([1 + al * a_, -2 * c, 1 - al * a_]); a = np.array([1 + al / a_, -2 * c, 1 - al / a_])
    return signal.filtfilt(b / a[0], a / a[0], x, axis=0)


SETS = {
    'sfx_land_glass': (lambda: land('bottle'), -29, .03, 'H2 Hooch, L4 J (ice) and the Bong land: a thick bottle on stone, a glassy ring', 'assets'),
    'sfx_land_coin': (lambda: land('coin'), -27, .06, 'L1 A (gold foil) lands: a big gold coin slapped down, ringing', 'assets'),
    'sfx_land_chain': (lambda: land('chain'), -28, .06, 'H1 Brutus lands: his collar chain dropped in a heap', 'assets'),
    'sfx_land_can': (lambda: land('jar'), -26.5, .04, 'H3 Stash Jar lands: a glass knock, its tin lid rattling', 'assets'),
    'sfx_land_card': (lambda: land('card'), -27.5, .03, 'Crackers land: a dry papery smack', 'assets'),
    'sfx_land_cloth': (lambda: land('fur'), -30, .03, 'L3 Q (green fur) lands: a fur collar patted', 'assets'),
    'sfx_land_soft': (lambda: land('mug'), -26.5, .02, 'H4 Spiked Nog lands: a ceramic mug knocked down on the bar', 'assets'),
    'sfx_land_wood': (lambda: land('block'), -30, .02, 'L2 K (doodle) lands: two wooden toy blocks, one tok', 'assets'),
    'sfx_land_snow': (lambda: land('snow'), -30, .03, 'L5 10 (snow cap) lands, and every column: a squeaky crunch', 'assets'),
    'sfx_reel_stop': (reel_stop, -25.5, .03, 'A column landing: the hoof, its boxy middle turned down', 'assets'),
    'sfx_bong_rip': (bong_rip, -22, .1, 'The Bong being hit: the bubbles climb out of the boom, the draw hissing over them', 'assets'),
}


# Opus kb/s where 64 is not the right number (deliver_rework.py): what rings gets more, soft noise less
RATE = {'sfx_land_coin': 80, 'sfx_land_glass': 80}


def main():
    rp = os.path.join(OUT, 'rework.json')
    os.makedirs(OUT, exist_ok=True)
    rep = json.load(open(rp)) if os.path.exists(rp) else {}
    want = sys.argv[1:]
    for stem, (fn, tgt, fout, purpose, where) in SETS.items():
        if want and stem not in want:
            continue
        for old in [f for f in os.listdir(OUT) if f.startswith(stem + '_') and f[len(stem) + 1:-4].isdigit()]:
            os.remove(os.path.join(OUT, old))
        files = []
        for i, (x, info) in enumerate(fn(), 1):
            loop = info.get('loop')
            y = x if loop else A.master(x, SR, tgt, ceil_db=-6.5, fout=fout, soften=False)
            if loop:
                y = y * 10 ** ((tgt - A.lufs(np.concatenate([y, y]), SR)) / 20)
                y *= min(1, 10 ** (-6.5 / 20) / np.abs(y).max())
            p = os.path.join(OUT, f'{stem}_{i}.wav'); A.write_wav(p, y)
            m = A.measure(A.read_wav(p)[0])
            src = info.get('src'); src = [src] if isinstance(src, str) else (src or [])
            sp = [B.REP[k]['speech'] for k in src if k in B.REP]
            m['speech'] = round(max(sp), 3) if sp else 0.0
            m['air'] = round(10 * np.log10(A.band_ratio(y, SR, 12000, 24000) + 1e-9), 1)
            files.append(dict(file=os.path.basename(p), **m, info={k: v for k, v in info.items() if k != 'loop'}))
            print(f"{stem}_{i:<2d} {m['seconds']:5.2f}s {m['lufs']:6.1f} LUFS pk {m['peak_db']:6.1f} cen {m['centroid_hz']:5d} air {m['air']:6.1f} tail {m['tail_floor_db']:6.1f} sp {m['speech']:.3f} {info.get('src')}", flush=True)
        rep[stem] = dict(target=tgt, purpose=purpose, files=files, where=where, loop=bool(files and loop))
    json.dump(rep, open(rp, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
