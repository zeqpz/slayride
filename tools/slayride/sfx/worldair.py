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
def gusts(n, times, seed=0, lo=140, hi=6500):
    """Gusts crossing the yard, each from one side to the other"""
    out = np.zeros((n, 2)); rng = np.random.default_rng(seed)
    for i, (at, rel) in enumerate(times):
        x = B.clean(f'gust_{1 + i % 3}'); m = len(x); t = np.linspace(0, 1, m); w = np.sin(np.pi * t) ** .8
        side = 1 if rng.random() < .5 else -1; th = (side * (2 * t - 1) * .75 + 1) * np.pi / 4
        x = x.mean(1); x = x / (np.sqrt(np.square(x).mean()) + 1e-12) * 10 ** (rel / 20) * w
        np.add.at(out, (int(at * SR) + np.arange(m)) % n, np.stack([x * np.cos(th), x * np.sin(th)], 1) * 1.414)
    return filt(out, lo, hi)


def base(v):
    """Christmas Eve in the yard: wind and gusts, the cabin's fire and party on the left (a bar piano and glasses through the wall, no
    voices), sleigh bells going over far away, church bells down in the valley, the lantern on its hook, snow letting go of a branch"""
    n = 40 * SR; sh = (0, 1.7, -1.3)[v]
    out = norm(filt(ring(B.clean('a_wind_2'), n, seed=1 + v), 90, 5200)) * slow(n, 3 + v, .4)
    out += gusts(n, ((5 + sh, 1), (17.5, 2), (31 - sh, 1)), 5 + v)
    fire = norm(filt(ring(B.clean('a_fire_1'), n, seed=61 + v, piece=8), 260, 7500)) * np.array([1.25, .55]) * .5
    out += fire
    far = np.zeros((n, 2))
    for at, note, g in ((3.0, 'D4', 1), (4.4, 'A4', 0), (5.8, 'F#4', 0), (7.2, 'D4', 1), (25.5, 'D4', 0), (27.1, 'A4', -1), (28.7, 'D4', 0)):
        drop(far, X.church(hz(note), 3.6, tau=1.5, bright=.4, seed=int(at * 10)), at + sh, g, -.45)
    out += room(filt(far, 200, 2300), 2.8, .7, 5) * 1.15
    for at, k, g in ((12.5, 1, -1), (34.5, -1, -2)):              # a sleigh goes over, from one side to the other
        d = 4.6; x = X.sleigh(d, int(d * 5), seed=int(at), f_lo=2200, f_hi=4000); t = np.linspace(0, 1, len(x)); w = np.sin(np.pi * t) ** 1.4
        th = (k * (2 * t - 1) * .85 + 1) * np.pi / 4; m = x.mean(1); m = m / (np.sqrt(np.square(m).mean()) + 1e-12) * w * 10 ** (g / 20)
        y = np.zeros((n, 2)); np.add.at(y, (int((at + sh) * SR) + np.arange(len(m))) % n, np.stack([m * np.cos(th), m * np.sin(th)], 1) * 1.414)
        out += room(filt(y, 900, 6500), 1.6, .4, 7)
    party = np.zeros((n, 2))
    for b in range(4):                                             # four slow bars of a bar piano, a wall between
        for k, chord in enumerate(('B2 F#3 D4', 'A3 D4', 'G3 B3 F#4', 'A3 E4')):
            for q in chord.split(): drop(party, X.piano(hz(q), 1.1, tau=.55, seed=ord(q[0]) + k), 9.0 + b * 7.9 + k * .68 + sh, -5, -.5)
    for at, key, a, d, p in ((14.2, 'l_mug_2', .95, .25, -.55), (21.8, 'l_bottle_1', .5, .3, -.4), (29.9, 'l_bottle_2', .5, .3, -.6), (38.1, 'l_mug_2', .95, .25, -.45)):
        drop(party, cut(key, a, d), at, 1, p)
    out += room(filt(party, 110, 850), .5, .4, 9) * .5
    ev = np.zeros((n, 2))
    drop(ev, B.clean('lantern_1')[:int(.6 * SR)], 10.7, -4, .6); drop(ev, B.clean('lantern_2')[:int(.6 * SR)], 24.0, -5, .6)
    drop(ev, B.clean('snow_clump_1')[:int(.8 * SR)], 19.6, -2, .7); drop(ev, B.clean('snow_clump_2')[:int(.8 * SR)], 36.8, -3, -.75)
    return out + room(ev, .8, .25, 11) * .8


def snowed(v):
    """The blizzard: two storms a little apart, left and right, moaning; hard gusts; snow driven past; the buried roof creaking"""
    n = 32 * SR
    a, b = norm(filt(ring(B.clean('a_howl_2'), n, seed=11 + v, piece=8), 70, 7000)), norm(filt(ring(B.clean('a_howl_3'), n, seed=21 + v, piece=8), 160, 9000))
    p = np.sin(2 * np.pi * np.arange(n) / n)[:, None]
    out = a * (1 + .25 * p) * np.array([1.0, .75]) + b * (1 - .25 * p) * np.array([.5, .8]) * (.55 if v != 1 else .85)
    out += norm(filt(ring(B.clean('blizzard_2'), n, seed=27 + v, piece=5), 200, 9500)) * .5
    out += gusts(n, ((4, 3), (13.5, 4), (23, 3)), 29 + v, hi=8500)
    grains = noise(n, 3500, 9500, 31 + v, -4) * np.maximum(0, slow(n, 33 + v, .9, 5) - .75) ** 1.5
    out += norm(grains) * (.16 if v != 2 else .28)
    ev = np.zeros((n, 2)); drop(ev, filt(np.pad(cut('crate_creak_2', 0, 1.2), ((0, SR), (0, 0))), 120, 2500), 9.2, 0, -.55); drop(ev, filt(np.pad(cut('crate_creak_3', 0, 1.2), ((0, SR), (0, 0))), 120, 2500), 26.4, 0, -.5)
    return out * slow(n, 35 + v, .25, 3) + room(ev, 1.0, .3, 37) * .9


def naughty(v):
    """Candles in the draught, chains swaying, crows, an iron bell a long way off; the night wind under it"""
    n = 36 * SR
    out = norm(filt(ring(B.clean('a_wind_2'), n, seed=41 + v), 60, 900)) * .9
    out += norm(filt(ring(B.clean('a_howl_3'), n, seed=45 + v, piece=8), 120, 1600)) * .45
    out += norm(filt(ring(B.clean('a_candles_2'), n, seed=43 + v, piece=5, lo=3.2), 220, 8500)) * (.55 if v != 1 else .8)
    ev = np.zeros((n, 2))
    for at, a, g, p in ((2.2, 2.3, 1, -.6), (13.0, 7.8, 1, -.45), (24.5, 2.3, 0, .55)): drop(ev, cut('chain_sway_3', a, 1.6, lo=250), at, g, p)
    drop(ev, cut('a_chain_3', 2.4, 1.2, lo=300), 31.0, -2, .6)
    for at, g, p in ((7.6, 0, .7), (20.3, -2, -.7), (21.6, -4, -.65)): drop(ev, cut('a_crow_3', .6, 1.5, lo=500), at, g, p)
    for at in (10.2, 28.0): drop(ev, filt(np.pad(X.church(hz('B2') if v != 1 else hz('D3'), 4.5, tau=2.2, bright=.3, seed=3), ((0, SR), (0, 0)) if X.church(220, .1).ndim == 2 else (0, SR)), 60, 1500), at, 3, .1)
    return out + room(ev, 2.2, .45, 47) * .9


def stash(v):
    """The cellar: drips with the stone's echo, coins settling, a crate creaking, the lamp's hiss, a fire somewhere behind the wall"""
    n = 36 * SR
    out = noise(n, 60, 260, 51, -5); out = norm(out) * .5
    hiss = noise(n, 2800, 8500, 53, -4) * (1 + .12 * np.sin(2 * np.pi * 40 * np.arange(n) / n * 7))[:, None]
    out += norm(hiss) * (.15 if v != 1 else .25)
    out += norm(filt(ring(B.clean('a_fire_1'), n, seed=71 + v, piece=8), 120, 2600)) * np.array([.4, .9]) * .4
    ev = np.zeros((n, 2)); rng = np.random.default_rng(55 + v)
    d = [cut('a_drip_1', a, .45, lo=300) for a in (7.7, 9.3, 1.1, 4.2)]
    for i, at in enumerate((1.3, 3.9, 8.2, 12.1, 13.0, 18.6, 21.4, 25.7, 30.2, 34.0) if v != 2 else (2.0, 6.5, 11.7, 17.9, 24.0, 28.6, 33.8)):
        drop(ev, A.pitch_shift_resample(d[i % 4], rng.uniform(-2, 2)), at, -3 - rng.uniform(0, 4), rng.uniform(-.7, .7))
    for at, key, a, dd, g, p in ((7.2, 'a_coins_1', 1.2, .55, -5, .5), (15.1, 'a_coins_1', 4.6, .7, -5, .3), (20.0, 'a_coins_3', .25, .55, -6, .6), (27.3, 'a_coins_1', 1.2, .55, -6, -.5), (31.9, 'a_coins_3', .25, .55, -6, .2)):
        drop(ev, cut(key, a, dd, lo=700), at, g, p)
    drop(ev, filt(np.pad(cut('crate_creak_1', 0, 1.1), ((0, SR), (0, 0))), 120, 3000), 10.0, -9, -.6)
    return out + room(ev, 1.6, .5, 57, hi=5000) * .9


def nog(v):
    """The still: a fire outdoors, thick bubbles in the copper, steam, a chain knocking on the kettle"""
    n = 32 * SR
    out = norm(filt(ring(B.clean('a_fire_1'), n, seed=61 + v, piece=8), 60, 10000)) * .9
    st = filt(ring(B.clean('a_still_2'), n, seed=63 + v, piece=6, xf=1.0), 110, 2600)
    out += room(norm(st), .35, .35, 65, 200, 1500) * (.75 if v != 1 else 1.0)
    out += norm(X.crackle(32, 7 if v != 2 else 14, seed=67 + v, lo=1500, hi=9000, loop_n=n)) * .22
    steam = noise(n, 2500, 9000, 69, -4) * np.maximum(0, slow(n, 73 + v, .9, 6) - 1.0) ** 1.3
    out += norm(steam) * .22
    ev = np.zeros((n, 2)); drop(ev, cut('chain_sway_3', 2.3, 1.4, lo=300), 9.0, -3, -.5); drop(ev, cut('chain_sway_3', 7.8, 1.4, lo=300), 24.0, -4, -.5)
    return out + room(ev, .7, .3, 75) * .7


BEDS = {'base': base, 'snowed': snowed, 'naughty': naughty, 'stash': stash, 'nog': nog}
KEEP = {'base': 0, 'snowed': 1, 'naughty': 2, 'stash': 2, 'nog': 1}     # the variant shipped (docs/rework/log/sound.md says why)
GAME = {'base': -29, 'snowed': -27, 'naughty': -28.5, 'stash': -29, 'nog': -28}   # LUFS in the game, effects bar at 100. (Owner, 2026-12-22: "we need
#   background sounds": at -36 to -39 they were there and nobody heard them. Now about 9 dB under the music, which came up as well)
FILE = -24.0                                                            # what the file itself is mastered to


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


def ship(ws):
    """Only the beds: encoded, and their line in soundworld.js (packs.py ships the rest)"""
    import re
    import deliver as D
    dst = os.path.join(A.ROOT, 'frontend', 'assets', 'sound'); js = os.path.join(A.ROOT, 'frontend', 'soundworld.js'); s = open(js, encoding='utf-8', newline='').read()
    for w in ws:
        src = os.path.join(OUT, f'air_{w}.wav'); x, _ = A.read_wav(src)
        D.ff('-i', src, '-c:a', 'libopus', '-b:a', '56k', '-ar', '48000', '-vbr', 'on', '-application', 'audio', '-ac', '2', os.path.join(dst, f'air_{w}.ogg'))
        D.ff('-i', src, '-c:a', 'aac', '-b:a', '76k', '-ar', '48000', '-ac', '2', '-f', 'adts', os.path.join(dst, f'air_{w}.aac'))
        lv = 10 ** ((GAME[w] - A.lufs(x, SR)) / 20)
        s, k = re.subn(r'(const AIR = \{.*?\b%s: )\{ frames: \d+, level: [\d.]+ \}' % w, lambda m: m.group(1) + '{ frames: %d, level: %s }' % (len(x), ('%.3f' % lv).lstrip('0')), s, count=1); assert k == 1, w
        print(w, 'shipped', len(x), 'frames, level %.3f,' % lv, os.path.getsize(os.path.join(dst, f'air_{w}.ogg')) // 1024, 'KB')
    open(js, 'w', encoding='utf-8', newline='').write(s)


def main():
    want = [a for a in sys.argv[1:] if a in BEDS] or list(BEDS)
    os.makedirs(OUT, exist_ok=True)
    for w in want:
        for v in ((0, 1, 2) if '--takes' in sys.argv else (KEEP[w],)):
            x = finish(BEDS[w](v))
            A.write_wav(os.path.join(OUT, f'air_{w}.wav' if v == KEEP[w] else f'air_{w}_take{v}.wav'), x)
            print(w, v, f'{len(x) / SR:.0f} s', measure(x), flush=True)
    if '--ship' in sys.argv: ship(want)


if __name__ == '__main__':
    main()
