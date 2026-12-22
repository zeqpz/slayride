"""The worlds' air (rework 2026-12-22): one quiet bed each that goes round without a seam. Everything is laid on a circle of N
samples - textures as overlapping pieces of a take, single events placed at times that wrap, the room by circular
convolution - so there is no join to hide.

  python worldair.py [world ...] [--takes]   build (every variant with --takes: a line of measures each) -> sfx_raw/build/air_<world>.wav
Seam: the spectrum change across the join against the usual change from one 100 ms to the next (1.0 = no different from any
other moment). Jumps: how far the loudest 200 ms stands over the median one (dB): a bed must not draw the ear."""
import json, os, sys
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import xmas as X
import build as B
from audio import SR, hz

OUT = os.path.join(A.RAW, 'build')


def ring(x, n, seed=0, piece=6.0, xf=1.5, lo=0.0, hi=None):
    """n samples of texture on a circle: pieces of the take (random places, `piece` s, crossfaded over xf s, equal power)"""
    rng = np.random.default_rng(seed)
    x = x[int(lo * SR):int(hi * SR) if hi else None]
    L, F = min(int(piece * SR), len(x)), int(xf * SR)
    k = max(1, round(n / (L - F))); step = n / k; L = int(np.ceil(step)) + F
    if L > len(x):
        k += 1; step = n / k; L = int(np.ceil(step)) + F
    w = np.ones(L); r = np.sin(np.linspace(0, np.pi / 2, F)); w[:F] = r; w[-F:] = r[::-1]
    out = np.zeros((n, 2)); at = -1
    for i in range(k):
        s = int(rng.uniform(0, max(1, len(x) - L)))
        if at >= 0 and abs(s - at) < SR and len(x) - L > 3 * SR:
            s = int((s + 2 * SR) % (len(x) - L))
        at = s
        idx = (int(i * step) + np.arange(L)) % n
        np.add.at(out, idx, x[s:s + L] * w[:, None])
    return out


def drop(out, x, at, rel, pan=0.0):
    """One event at `at` s on the circle, `rel` dB against the bed's own level (1.0 rms)"""
    n = len(out)
    x = x if x.ndim == 2 else np.stack([x, x], 1)
    x = x / (np.sqrt(np.square(x).mean()) + 1e-12) * 10 ** (rel / 20)
    a = (pan + 1) * np.pi / 4
    x = x * np.array([np.cos(a), np.sin(a)]) * 1.414
    np.add.at(out, (int(at * SR) + np.arange(len(x))) % n, x)


def norm(x):
    return x / (np.sqrt(np.square(x).mean()) + 1e-12)


def room(x, t60, wet, seed=0, lo=250, hi=3500):
    """Circular reverb: the circle convolved with a decaying, darkening noise"""
    n = len(x); m = min(n, int(t60 * 1.3 * SR)); rng = np.random.default_rng(seed)
    h = rng.standard_normal((m, 2)) * np.exp(-6.9 * np.arange(m) / (t60 * SR))[:, None]
    h = signal.sosfilt(signal.butter(2, [lo, hi], 'bandpass', fs=SR, output='sos'), h, axis=0)
    h /= np.sqrt(np.square(h).sum(0))
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * np.fft.rfft(h, n, axis=0), n, axis=0)
    return x * (1 - wet) + y * wet


def filt(x, lo=None, hi=None):
    """Zero-phase band on the circle"""
    f = np.fft.rfftfreq(len(x), 1 / SR); g = np.ones(len(f))
    if lo: g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 6)
    if hi: g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g[:, None] if x.ndim == 2 else g), len(x), axis=0)


def noise(n, lo, hi, seed, tilt=-3.0):
    return np.stack([B.circ_noise(n, lo, hi, seed, tilt), B.circ_noise(n, lo, hi, seed + 1, tilt)], 1)


def slow(n, seed, depth=.35, k=4):
    """A slow wander round the circle, 1 +- depth"""
    rng = np.random.default_rng(seed); t = np.arange(n) / n
    return (1 + depth * sum(np.sin(2 * np.pi * (j + 1) * t + rng.uniform(0, 6.3)) / (j + 1) for j in range(k)) / 1.6)[:, None]


def cut(key, a, d, fade=.12, lo=None, hi=None):
    x = B.clean(key)[int(a * SR):int((a + d) * SR)].copy()
    n = min(len(x) // 3, int(fade * SR)); r = .5 - .5 * np.cos(np.linspace(0, np.pi, n))
    x[:n // 4] *= np.linspace(0, 1, n // 4)[:, None]; x[-n:] *= r[::-1][:, None]
    if lo: x = A.hp(x, lo, SR, 2)
    if hi: x = A.lp(x, hi, SR, 2)
    return x


# ------------------------------------------------------------------ the five beds. v: the variant
def base(v):
    """The yard at night: low wind, church bells far off, the cabin's party through its walls (a piano and glasses, no voices)"""
    n = 18 * SR
    out = norm(filt(ring(B.clean('a_wind_2'), n, seed=1 + v), 90, 5200)) * slow(n, 3 + v, .3)
    far = np.zeros((n, 2))
    for at, note, g in ((3.1, 'A4', -5), (4.5, 'D4', -4), (12.2, 'D4', -5)) if v != 1 else ((2.5, 'D4', -4), (9.5, 'A4', -6), (10.9, 'D4', -5)):
        drop(far, X.church(hz(note), 3.2, tau=1.3, bright=.35, seed=int(at)), at, g, -.5)
    out += room(filt(far, 200, 1700), 2.6, .75, 5) * .8
    party = np.zeros((n, 2))
    for at, chord in ((6.4, 'D3 A3 F#4'), (7.05, 'B3 D4'), (7.7, 'A3 E4'), (8.6, 'D3 D4'), (15.2, 'B2 F#3 D4'), (15.9, 'A3 D4')):
        for q in chord.split():
            drop(party, X.piano(hz(q), 1.0, tau=.5, seed=ord(q[0])), at, -4, .45)
    drop(party, cut('l_mug_2', .95, .25), 9.7, -2, .5); drop(party, cut('l_bottle_1', .5, .3), 16.8, -3, .4)
    out += room(filt(party, 110, 620 if v != 2 else 900), .5, .4, 9) * .62
    if v != 0:
        drop(out, filt(np.pad(X.sleigh(.9, 5, seed=4, f_lo=2000, f_hi=3000), ((0, SR), (0, 0))), 500, 3200), 13.6, -12, -.7)
    return out


def snowed(v):
    """The blizzard: two storms a little apart, left and right, moaning; snow driven past"""
    n = 18 * SR
    a, b = norm(filt(ring(B.clean('a_howl_2'), n, seed=11 + v, piece=8), 70, 7000)), norm(filt(ring(B.clean('a_howl_3'), n, seed=21 + v, piece=8), 160, 9000))
    p = np.sin(2 * np.pi * np.arange(n) / n)[:, None]
    out = a * (1 + .25 * p) * np.array([1.0, .75]) + b * (1 - .25 * p) * np.array([.5, .8]) * (.55 if v != 1 else .85)
    grains = noise(n, 3500, 9500, 31 + v, -4) * np.maximum(0, slow(n, 33 + v, .9, 5) - .75) ** 1.5
    out += norm(grains) * (.16 if v != 2 else .28)
    return out * slow(n, 35 + v, .25, 3)


def naughty(v):
    """Candles in the draught, a chain creaking, one crow a long way off; the night under it"""
    n = 20 * SR
    out = norm(filt(ring(B.clean('a_wind_2'), n, seed=41 + v), 60, 700)) * .8
    out += norm(filt(ring(B.clean('a_candles_2'), n, seed=43 + v, piece=5, lo=3.2), 220, 8500)) * (.55 if v != 1 else .8)
    ev = np.zeros((n, 2))
    drop(ev, cut('chain_sway_3', 2.3, 1.6, lo=250), 2.2, -1, -.6); drop(ev, cut('chain_sway_3', 7.8, 1.7, lo=250), 11.4, -1, -.45)
    if v == 2: drop(ev, cut('a_chain_3', 2.4, 1.2, lo=300), 16.6, -5, .6)
    drop(ev, cut('a_crow_3', .6, 1.5, lo=500), 7.6 if v != 1 else 15.8, -2, .7)
    return out + room(ev, 1.8, .45, 47) * .85


def stash(v):
    """The cellar: drips with the stone's echo, coins settling, the lamp's hiss, a low room"""
    n = 20 * SR
    out = noise(n, 60, 260, 51, -5); out = norm(out) * .5
    hiss = noise(n, 2800, 8500, 53, -4) * (1 + .12 * np.sin(2 * np.pi * 40 * np.arange(n) / n * 7))[:, None]
    out += norm(hiss) * (.17 if v != 1 else .3)
    ev = np.zeros((n, 2)); rng = np.random.default_rng(55 + v)
    d = [cut('a_drip_1', a, .45, lo=300) for a in (7.7, 9.3, 1.1, 4.2)]
    for i, at in enumerate((1.3, 3.9, 5.2, 9.1, 12.6, 13.4, 17.7) if v != 2 else (2.0, 6.5, 11.0, 16.4)):
        drop(ev, A.pitch_shift_resample(d[i % 4], rng.uniform(-2, 2)), at, -1 - rng.uniform(0, 4), rng.uniform(-.7, .7))
    drop(ev, cut('a_coins_1', 1.2, .55, lo=700), 7.2, -5, .5); drop(ev, cut('a_coins_1', 4.6, .7, lo=700), 15.1, -6, .3)
    drop(ev, cut('a_coins_3', .25, .55, lo=700), 10.8, -6, .6)
    return out + room(ev, 1.4, .5, 57, hi=5000) * .8


def nog(v):
    """The still: a fire outdoors, thick bubbles in the copper"""
    n = 18 * SR
    out = norm(filt(ring(B.clean('a_fire_1'), n, seed=61 + v, piece=8), 60, 10000)) * .9
    st = filt(ring(B.clean('a_still_2'), n, seed=63 + v, piece=6, xf=1.0), 110, 2600)
    out += room(norm(st), .35, .35, 65, 200, 1500) * (.6 if v != 1 else .85)
    out += norm(X.crackle(18, 7 if v != 2 else 14, seed=67 + v, lo=1500, hi=9000, loop_n=n)) * .22
    return out


BEDS = {'base': base, 'snowed': snowed, 'naughty': naughty, 'stash': stash, 'nog': nog}
KEEP = {'base': 1, 'snowed': 2, 'naughty': 2, 'stash': 2, 'nog': 0}     # the variant shipped (docs/rework/log/sound.md says why)
GAME = {'base': -39, 'snowed': -36, 'naughty': -38, 'stash': -39, 'nog': -37}   # LUFS in the game, effects bar at 100 (the music sits about 12 dB over it)
FILE = -28.0                                                            # what the file itself is mastered to


def finish(x):
    x = x - x.mean(0)
    x = x * 10 ** ((FILE - A.lufs(np.concatenate([x, x[:SR * 4]]), SR)) / 20)
    c = 10 ** (-6.5 / 20)
    pk = np.abs(x).max()
    return np.tanh(x / c) * c if pk > c else x            # (a lone pop over the ceiling is rounded, nothing else touched)


def measure(x):
    m = np.concatenate([x[-SR:], x[:SR]]).mean(1); w = SR // 10
    f = lambda i: 10 * np.log10(np.add.reduceat(np.abs(np.fft.rfft(m[i:i + w] * np.hanning(w))) ** 2, [2, 10, 30, 80, 200, 500, 1100]) + 1e-12)
    F = np.array([f(i) for i in range(0, len(m) - w, w)]); d = np.abs(np.diff(F, axis=0)).mean(1)
    step = np.abs(np.diff(np.concatenate([x[-3:], x[:3]]), axis=0)).max() / (np.abs(np.diff(x, axis=0)).max() + 1e-12)
    r, _, _ = A.win_rms(x, SR, .2)
    return dict(seam=round(float(d[len(d) // 2 - 1:len(d) // 2 + 1].max() / np.median(d)), 2), sample_step=round(float(step), 2), jumps=round(float(r.max() - np.median(r)), 1),
                peak=round(A.peak_db(x), 1), bright=round(A.centroid(x, SR)), top=round(10 * np.log10(A.band_ratio(x, SR, 5000, 24000) + 1e-9), 1), speech=round(A.speech_score(x[:8 * SR], SR)[0], 3))


def main():
    want = [a for a in sys.argv[1:] if a in BEDS] or list(BEDS)
    os.makedirs(OUT, exist_ok=True)
    for w in want:
        for v in ((0, 1, 2) if '--takes' in sys.argv else (KEEP[w],)):
            x = finish(BEDS[w](v))
            A.write_wav(os.path.join(OUT, f'air_{w}.wav' if v == KEEP[w] else f'air_{w}_take{v}.wav'), x)
            print(w, v, f'{len(x) / SR:.0f} s', measure(x), flush=True)


if __name__ == '__main__':
    main()
