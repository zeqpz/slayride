"""Slay Ride's synthesised voices (2026-12-11): the Christmas instruments under the generated foley, played dirty.

  sleigh / jingle    sleigh bells: each bell a few inharmonic metal partials (2.3-6 kHz) and the rattle of its pellet;
                     a shake is a burst of them. jingle_loop places them round a loop so its end runs on into its start.
  church             a church / tubular bell: hum, prime, a faint tierce, quint, nominal, slowly beating partials
  glock              a glockenspiel bar: bright, quick, a hard mallet tick
  piano              an out-of-tune upright (three detuned strings, a stiff-string stretch, a felt thump) - the bar's piano
  guitar             a fuzz guitar: Karplus-Strong strings strummed into a tanh amp and a cabinet (from make_shred.py)
  grit               the dirt: a tanh drive, tape wow and flutter, and a little bit-crush mixed under
  whistle            a slide whistle (the comedic glide)
  breath             a breath of smoke let out: air through a slowly closing band (no voice in it)

Pitched voices stay in D major pentatonic (D E F# A B) so they sit with the music (D major / B minor) and with
each other. All mono float at 48 kHz unless a name says stereo.
"""
import numpy as np
from scipy import signal
from audio import SR, hz


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def env(n, att, tau):
    t = np.arange(n) / SR
    a = np.where(t < att, .5 - .5 * np.cos(np.pi * np.clip(t / max(att, 1e-6), 0, 1)), 1.0)
    return a * np.exp(-np.maximum(0, t - att) / tau)


def bandnoise(rng, n, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), rng.standard_normal(n))


def endfade(x, t=.02):
    x = np.array(x, dtype=float)
    k = min(len(x) // 3, int(t * SR))
    if k > 2:
        f = .5 + .5 * np.cos(np.linspace(0, np.pi, k))
        x[-k:] *= f[:, None] if x.ndim == 2 else f
    return x


def put(dst, src, at, gain=1.0, pan=None):
    """Add src (mono or stereo) into dst at `at` seconds; a mono src into a stereo dst is panned (-1 .. 1)."""
    i = int(round(at * SR))
    if i < 0:
        src, i = src[-i:], 0
    m = min(len(src), len(dst) - i)
    if m <= 0:
        return dst
    s = src[:m] * gain
    if dst.ndim == 2 and s.ndim == 1:
        p = 0.0 if pan is None else pan
        a = (p + 1) * np.pi / 4
        dst[i:i + m, 0] += s * np.cos(a) * 1.4142
        dst[i:i + m, 1] += s * np.sin(a) * 1.4142
    else:
        dst[i:i + m] += s
    return dst


def stereo(dur):
    return np.zeros((int(dur * SR), 2))


# ------------------------------------------------------------------ sleigh bells
BELL_RATIOS = (1.0, 1.47, 2.09, 2.56, 3.39)


def one_bell(rng, f0=None, dur=.18, tau=None):
    """One small sleigh bell struck by its pellet: inharmonic partials, the upper ones dying first, a pellet tick."""
    f0 = f0 or rng.uniform(2300, 4200)
    tau = tau or rng.uniform(.035, .09)
    t = _t(dur)
    out = np.zeros_like(t)
    for k, r in enumerate(BELL_RATIOS):
        f = f0 * r * (1 + rng.uniform(-.012, .012))
        if f > 15000:
            break
        out += (.9 ** k) * rng.uniform(.5, 1) * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.3)) * np.exp(-t / (tau / (1 + .5 * k)))
    n = int(.004 * SR)
    out[:n] += bandnoise(rng, n, 3000, 9000) * env(n, .0002, .0012) * .8          # the pellet hitting the shell
    return out * env(len(t), .0004, 1e9)


def jingle(rng, n_bells=None, spread=.012, f_lo=2300, f_hi=4200, tau=(.035, .09)):
    """One shake hit: a handful of bells on a strap struck within a few ms of each other (stereo)."""
    nb = n_bells or rng.integers(4, 9)
    out = stereo(.25)
    for b in range(nb):
        put(out, one_bell(rng, rng.uniform(f_lo, f_hi), .22, rng.uniform(*tau)), rng.uniform(0, spread), rng.uniform(.35, 1), rng.uniform(-.7, .7))
    return out


def sleigh(dur, hits, seed=0, swell=None, rate=None, f_lo=2300, f_hi=4200, tau=(.035, .09), jitter=.012):
    """A strap of sleigh bells shaken: `hits` shake hits over `dur` s (evenly, a hair loose, or at `rate` per s),
    each a cluster of bells; `swell(t)` (0..1) shapes the level across it. Stereo."""
    rng = np.random.default_rng(seed)
    out = stereo(dur + .25)
    times = np.linspace(0, dur, hits, endpoint=False) if rate is None else np.arange(0, dur, 1 / rate)
    for k, at in enumerate(times):
        at = max(0.0, at + rng.normal(0, jitter))
        g = (swell(at / max(dur, 1e-6)) if swell else 1.0) * rng.uniform(.75, 1) * (1.0 if k % 2 == 0 else .8)
        put(out, jingle(rng, f_lo=f_lo, f_hi=f_hi, tau=tau), at, g)
    return out


def jingle_loop(n, times, seed=0, gains=None, f_lo=2300, f_hi=4200, tau=(.03, .07)):
    """Sleigh-bell hits at `times` (s) round a loop of n samples: what runs past the end wraps to the start."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, 2))
    for k, at in enumerate(times):
        h = jingle(rng, f_lo=f_lo, f_hi=f_hi, tau=tau)
        idx = (int(at * SR) + np.arange(len(h))) % n
        np.add.at(out, idx, h * (gains[k] if gains is not None else 1.0))
    return out


def tiny_bell(f, dur=.06, tau=.012, seed=0):
    """A very small bell tick for the HUD: two inharmonic partials and a pellet click."""
    rng = np.random.default_rng(seed)
    t = _t(dur)
    s = np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 1.47 * t + 1) * np.exp(-t / (tau * .6)) + .25 * np.sin(2 * np.pi * f * 2.09 * t + 2) * np.exp(-t / (tau * .4))
    n = int(.003 * SR)
    s[:n] += bandnoise(rng, n, 2500, 8000) * env(n, .0002, .0008) * .6
    return endfade(s * env(len(t), .0005, tau), .008)


# ------------------------------------------------------------------ bells and bars (in key)
def church(f, dur=2.0, tau=.9, bright=.6, seed=0):
    """A church / tubular bell on f: hum (f/2), prime, a faint tierce, quint, nominal (2f), upper partials; each
    partial a pair a hair apart so the bell beats as it rings."""
    rng = np.random.default_rng(seed)
    t = _t(dur)
    parts = ((.5, .55, 1.6), (1.0, 1.0, 1.0), (1.19, .12 * bright, .5), (1.5, .3, .7), (2.0, .55 * bright, .55),
             (2.51, .3 * bright, .3), (3.0, .2 * bright, .22), (4.07, .12 * bright, .12))
    out = np.zeros_like(t)
    for r, g, k in parts:
        for d in (-.0012, .0012):
            out += .5 * g * np.sin(2 * np.pi * f * r * (1 + d) * t + rng.uniform(0, 6.3)) * np.exp(-t / (tau * k))
    n = int(.006 * SR)
    out[:n] += bandnoise(rng, n, 1200, 6000) * env(n, .0003, .0015) * .4             # the clapper
    return endfade(out * env(len(t), .002, 1e9), .05)


def glock(f, dur=.6, tau=.22, seed=0):
    """A glockenspiel bar: fundamental, the bar's 2.76 and 5.4 overtones dying fast, a hard mallet tick."""
    rng = np.random.default_rng(seed)
    t = _t(dur)
    s = np.sin(2 * np.pi * f * t) + .35 * np.sin(2 * np.pi * f * 2.76 * t + 1) * np.exp(-t / (tau * .25)) \
        + .15 * np.sin(2 * np.pi * f * 5.4 * t + 2) * np.exp(-t / (tau * .1))
    n = int(.002 * SR)
    s[:n] += bandnoise(rng, n, 3000, 10000) * .5
    return endfade(s * env(len(t), .0008, tau), .03)


def piano(f, dur=1.2, tau=.6, detune=.007, seed=0, thump=.25):
    """An old upright, out of tune: three strings detuned up to `detune`, harmonics stretched (stiff strings), the
    upper ones dying first, a felt hammer thump."""
    rng = np.random.default_rng(seed)
    t = _t(dur)
    out = np.zeros_like(t)
    B = .0004
    for s_ in (-1, 0, 1):
        fs = f * (1 + s_ * detune * rng.uniform(.6, 1))
        for k in range(1, 9):
            fk = fs * k * np.sqrt(1 + B * k * k)
            if fk > 9000:
                break
            out += (1 / k ** 1.1) * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.3)) * np.exp(-t / (tau / (1 + .35 * (k - 1))))
    out /= 3
    n = int(.03 * SR)
    out[:n] += signal.sosfilt(signal.butter(2, 600, 'lowpass', fs=SR, output='sos'), rng.standard_normal(n)) * env(n, .001, .006) * thump
    return endfade(out * env(len(t), .002, 1e9), .05)


def gliss(notes, step, dur_each=.5, voice=piano, **kw):
    """A run of notes `step` s apart on one voice (a piano glissando, a glock run)."""
    out = np.zeros(int((step * len(notes) + dur_each) * SR))
    for i, n in enumerate(notes):
        put(out, voice(hz(n) if isinstance(n, str) else n, dur_each, seed=i, **kw), i * step, 1.0)
    return out


# ------------------------------------------------------------------ the fuzz guitar
def ks(freq, dur, damp, bright, rng):
    """A plucked string (Karplus-Strong): a noise burst through a tuned, damped delay line."""
    n = int(dur * SR)
    L = max(2, int(SR / freq))
    buf = signal.lfilter([bright], [1, -(1 - bright)], rng.uniform(-1, 1, L + 2))
    line = np.concatenate([buf, np.zeros(n)])
    for i in range(L + 2, n + L + 2):
        line[i] = damp * .5 * (line[i - L] + line[i - L - 1])
    out = line[L + 2:L + 2 + n].copy()
    out[:L + 2] += buf[:min(n, L + 2)]
    return out


def _lp1(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    return signal.lfilter([1 - a], [1, -a], x)


def _hp1(x, fc):
    return x - _lp1(x, fc)


def amp(x, drive=9.0):
    x = _hp1(x, 120)
    x = x + .6 * _hp1(x, 900)
    y = np.tanh(drive * x / (np.abs(x).max() + 1e-9)) / np.tanh(drive)
    y = _hp1(y, 90)
    y = _lp1(_lp1(y, 4600), 5200)
    return y + .35 * (_lp1(y, 1400) - _lp1(y, 500))


def power(root, dur, seed=0, damp=.9995, strum=.008, bright=.7, palm=False, drive=9.0, octave=True):
    """A power chord (root, fifth, octave) strummed down into the amp; palm-muted if asked."""
    rng = np.random.default_rng(seed)
    notes = [root, root * 1.4983] + ([root * 2] if octave else [])
    out = np.zeros(int(dur * SR))
    for k, f in enumerate(notes):
        s = ks(f, dur - k * strum, .985 if palm else damp, bright, rng)
        put(out, s * (1 - .12 * k), k * strum)
    if palm:
        out *= np.exp(-np.arange(len(out)) / (SR * .055))
    # the amp holds a ringing chord near full level to the end, so it is let go over its last third
    # (up to .4 s): a short fade there reads as the chord being cut off
    return endfade(amp(out, drive), .04 if palm else min(.4, dur / 3))


def chugs(root, times, last_dur=.9, seed=0, drive=9.5):
    """Palm-muted chugs at `times` (s), the last one ringing open for `last_dur` s - a riff's stab."""
    out = np.zeros(int((times[-1] + last_dur + .1) * SR))
    for i, at in enumerate(times):
        last = i == len(times) - 1
        put(out, power(root, last_dur if last else .22, seed=seed + i, palm=not last, drive=drive), at, 1.15 if last else 1.0)
    return out


# ------------------------------------------------------------------ comedy and air
def whistle(f0, f1, dur, vib=5.5, depth=.012):
    """A slide whistle gliding f0 -> f1 (an easing curve), a little wobble, breathy."""
    t = _t(dur)
    u = t / dur
    f = f0 + (f1 - f0) * (3 * u * u - 2 * u ** 3)
    f = f * (1 + depth * np.sin(2 * np.pi * vib * t) * np.clip(t / .1, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR
    rng = np.random.default_rng(7)
    air = signal.sosfilt(signal.butter(2, [1500, 5000], 'bandpass', fs=SR, output='sos'), rng.standard_normal(len(t))) * .05
    s = np.sin(ph) + .12 * np.sin(2 * ph) + air
    return endfade(s * env(len(t), .015, 1e9) * np.clip((dur - t) / .06, 0, 1), .02)


def breath(dur, seed=0, lo=(900, 300), hi=(4200, 1400)):
    """Air let out: band-passed noise whose band slides down as the breath runs out (no voice in it)."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / n
    raw = rng.standard_normal(n)
    a = signal.sosfilt(signal.butter(2, [hi[0] * .4, hi[0]], 'bandpass', fs=SR, output='sos'), raw) * np.clip(1 - t * 1.6, 0, 1)
    b = signal.sosfilt(signal.butter(2, [lo[1], hi[1]], 'bandpass', fs=SR, output='sos'), raw) * np.clip(t * 2.5, 0, 1)
    e = np.sin(np.pi * np.clip(t, 0, 1)) ** .7 * np.exp(-t * 1.6)
    return (a + b) * e


def bubbles(dur, seed=0, rate=(.014, .042), f=(220, 520), deep=True):
    """Water bubbling: small quick bubbles (rising sines) over slower deep glugs."""
    rng = np.random.default_rng(seed)
    out = stereo(dur)

    def bubble(f0, d):
        t = _t(d)
        ff = f0 * (1 + .7 * (t / d) ** .8)
        return np.sin(2 * np.pi * np.cumsum(ff) / SR) * env(len(t), .002, d * .45)
    at = .01
    while at < dur - .08:
        put(out, bubble(rng.uniform(*f), rng.uniform(.026, .056)), at, rng.uniform(.35, .7), rng.uniform(-.5, .5))
        at += rng.uniform(*rate)
    at = 0.0
    while deep and at < dur - .15:
        put(out, bubble(rng.uniform(120, 210), rng.uniform(.06, .1)), at, rng.uniform(.5, .85), rng.uniform(-.25, .25))
        at += rng.uniform(.07, .13)
    return out


def crackle(dur, rate, seed=0, lo=900, hi=5000, loop_n=None):
    """Fire crackle: sparse sharp pops (band-passed clicks), stereo; wrapped round a loop of loop_n samples if given."""
    rng = np.random.default_rng(seed)
    n = loop_n or int(dur * SR)
    out = np.zeros((n, 2))
    k = int(rate * dur)
    for _ in range(k):
        m = int(rng.uniform(.002, .009) * SR)
        c = bandnoise(rng, m, lo * rng.uniform(.7, 1.3), hi) * env(m, .0002, rng.uniform(.0008, .003)) * rng.uniform(.2, 1) ** 2
        p = rng.uniform(-.8, .8); a = (p + 1) * np.pi / 4
        i0 = int(rng.uniform(0, dur) * SR)
        idx = (i0 + np.arange(m)) % n if loop_n else np.arange(i0, min(n, i0 + m))
        out[idx, 0] += c[:len(idx)] * np.cos(a) * 1.4142
        out[idx, 1] += c[:len(idx)] * np.sin(a) * 1.4142
    return out


def thump(f0, f1, dur, tau=.12, glide=.05, att=.003):
    """A low thump: a sine falling f0 -> f1."""
    t = _t(dur)
    f = f1 + (f0 - f1) * np.exp(-t / glide)
    return endfade(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), att, tau), min(.03, dur / 4))


# ------------------------------------------------------------------ the dirt
def grit(x, drive=1.6, wow=.0008, flutter=.00012, crush=10, crush_mix=.12, seed=0):
    """Make a clean voice dirty: tape wow (a slow wander, `wow` s deep) and flutter, a tanh drive, and a bit-crushed
    copy mixed under. Mono or stereo; same length."""
    x = np.asarray(x, dtype=float)
    stereo_in = x.ndim == 2
    X = x if stereo_in else x[:, None]
    n = len(X)
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    if wow or flutter:
        d = (wow * (1 + np.sin(2 * np.pi * rng.uniform(.5, 1.1) * t + rng.uniform(0, 6))) / 2
             + flutter * (1 + np.sin(2 * np.pi * rng.uniform(6, 9) * t)) / 2) * SR
        src = np.clip(np.arange(n) - d, 0, n - 1)
        X = np.stack([np.interp(src, np.arange(n), X[:, c]) for c in range(X.shape[1])], 1)
    pk = np.abs(X).max() + 1e-12
    Y = np.tanh(drive * X / pk) / np.tanh(drive) * pk
    if crush and crush_mix:
        q = 2 ** (crush - 1)
        C = np.round(Y / pk * q) / q * pk
        C = C[::2].repeat(2, 0)[:n]                                                   # and half the sample rate
        C = signal.sosfilt(signal.butter(2, 9000, 'lowpass', fs=SR, output='sos'), C, axis=0)
        Y = Y * (1 - crush_mix) + C * crush_mix
    return Y if stereo_in else Y[:, 0]
