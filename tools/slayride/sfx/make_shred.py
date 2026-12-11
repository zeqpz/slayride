"""The SHREDDER snowman's guitar (owner, 2026-12-09: "a mean looking snowman playing the guitar ... as he plays the
guitar it makes the icons dissapear and drops multiplers"): synthesised here, no samples.

  sfx_shred_riff_<1-3>   the strums while his column bursts: palm-muted chugs on a D power chord, ringing out on the
                         last (5 chugs, ~230 ms apart: snowShow bursts a row on each)
  sfx_shred_chord_<1-2>  the windmill power chord the multiplier lands on: a big open D5 that rings and feeds back

Every string is a Karplus-Strong plucked string (a noise burst through a tuned, damped delay line); a power chord is
three of them (root, fifth, octave) strummed a few ms apart, then an amp: a pre-emphasis, a tanh drive, and a
"cabinet" (high-pass 90 Hz, low-pass ~4.5 kHz, a soft mid bump). In D, inside the game's D major pentatonic.
Mastered like the other effects (peak -6.5 dBFS, 4 ms fade-in, a fade-out), encoded as the game's sounds are
(Opus 96 kb/s .ogg + AAC-LC 128 kb/s .aac, 48 kHz stereo) with the venv's ffmpeg; the WAV masters go to
art/slayride/sfx_masters/.

  .venv/Scripts/python.exe tools/slayride/sfx/make_shred.py
"""
import os, subprocess, wave

import imageio_ffmpeg
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ASSETS = os.path.join(ROOT, "frontend", "assets")
MASTERS = os.path.join(ROOT, "art", "slayride", "sfx_masters")
SR = 48000
FF = imageio_ffmpeg.get_ffmpeg_exe()
D2, A2, D3, E2, B1 = 73.416, 110.0, 146.832, 82.407, 61.735


def ks(freq, dur, damp, bright, rng):
    """A plucked string: the delay line holds one period; each pass averages neighbours (a low-pass) times `damp`."""
    n = int(dur * SR)
    N = SR / freq
    L = int(N)
    frac = N - L
    buf = rng.uniform(-1, 1, L + 2)
    # the pick: a brighter or duller attack (a one-pole low-pass over the burst)
    for i in range(1, len(buf)):
        buf[i] = bright * buf[i] + (1 - bright) * buf[i - 1]
    out = np.zeros(n)
    line = np.concatenate([buf, np.zeros(n)])
    for i in range(L + 2, n + L + 2):
        a, b = line[i - L], line[i - L - 1]
        line[i] = damp * .5 * (a + b)
    out[:] = line[L + 2:L + 2 + n] if len(line) >= L + 2 + n else np.pad(line[L + 2:], (0, n))
    out[:L + 2] += buf[:min(n, L + 2)]
    return out


def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s
        y[i] = s
    return y


def onepole_hp(x, fc):
    return x - onepole_lp(x, fc)


def amp(x, drive):
    x = onepole_hp(x, 120)                          # tighten the lows before the drive
    x = x + .6 * onepole_hp(x, 900)                 # a little pre-emphasis: it bites
    y = np.tanh(drive * x) / np.tanh(drive)
    y = onepole_hp(y, 90)                           # the cabinet
    y = onepole_lp(onepole_lp(y, 4600), 5200)
    y = y + .35 * (onepole_lp(y, 1400) - onepole_lp(y, 500))   # a soft mid bump
    return y


def chord(notes, dur, damp, rng, strum=.006, bright=.7):
    out = np.zeros(int(dur * SR))
    for k, f in enumerate(notes):
        s = ks(f, dur - k * strum, damp, bright, rng)
        o = int(k * strum * SR)
        out[o:o + len(s)] += s * (1 - .12 * k)
    return out


def master(x, fade_out=.09):
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (-6.5 / 20)
    fi = int(.004 * SR)
    x[:fi] *= np.linspace(0, 1, fi)
    fo = int(fade_out * SR)
    x[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    # a touch of stereo: the right a hair later and duller
    l = x
    r = np.concatenate([np.zeros(int(.0007 * SR)), onepole_lp(x, 7000)])[:len(x)]
    return np.stack([l, r], 1)


def riff(seed):
    rng = np.random.default_rng(seed)
    gap = .23
    n = 5
    total = gap * (n - 1) + 1.0
    out = np.zeros(int(total * SR))
    for i in range(n):
        last = i == n - 1
        root = D2 if i not in (2,) else (E2 if seed % 2 else D2)
        notes = [root, root * 1.4983, root * 2]
        dur = .9 if last else .2
        s = chord(notes, dur, .9994 if last else .985, rng, strum=.004 + .002 * rng.random(), bright=.55 + .2 * rng.random())
        # the palm mute: a fast fade on the chugs
        if not last:
            s *= np.exp(-np.arange(len(s)) / (SR * .055))
        o = int(i * gap * SR + rng.normal(0, .004) * SR)
        o = max(0, o)
        out[o:o + len(s)] += s * (1.0 if not last else 1.15)
    return master(amp(out, 9.0 + 2 * rng.random()), .25)


def big_chord(seed):
    rng = np.random.default_rng(100 + seed)
    dur = 1.7
    s = chord([D2, A2, D3, D3 * 1.4983], dur, .9997, rng, strum=.012, bright=.75)
    # feedback: a slow-rising tone at the octave-fifth, swelling as the chord decays
    t = np.arange(len(s)) / SR
    fb = np.sin(2 * np.pi * (A2 * 4) * t + .3 * np.sin(2 * np.pi * 5.5 * t)) * np.clip((t - .5) / .9, 0, 1) ** 2 * .22
    return master(amp(s + fb, 12.0), .35)


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def deliver(stem, x):
    os.makedirs(MASTERS, exist_ok=True)
    wav = os.path.join(MASTERS, stem + ".wav")
    write_wav(wav, x)
    run = lambda *a: subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *a], check=True)
    run("-i", wav, "-c:a", "libopus", "-b:a", "96k", "-ar", "48000", os.path.join(ASSETS, stem + ".ogg"))
    run("-i", wav, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-f", "adts", os.path.join(ASSETS, stem + ".aac"))
    print(stem, f"{len(x) / SR:.2f}s")


if __name__ == "__main__":
    for i in range(1, 4):
        deliver(f"sfx_shred_riff_{i}", riff(i))
    for i in range(1, 3):
        deliver(f"sfx_shred_chord_{i}", big_chord(i))
