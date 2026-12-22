"""Audit of every cue the game can play (rework 2026-12-22): what is muffled, too alike, too loud, unused.
Reads the names, files and levels out of frontend/index.html (SFX, SFX_VOL, SFX_SETS) and, when it exists, the world
cues of frontend/assets/sound/cues.json, decodes the shipped Opus copies and measures each cue.

  python audit.py [OUT.md]        the table (default: printed), and art/slayride/sfx_raw/audit.json

Columns: takes; length (s, to 40 dB under the peak); LUFS of the file; in-game LUFS (the file through its level, the
effects bar at 100); peak (dBFS in game); attack (ms from 20 dB under the peak to the peak); bright (centroid, Hz);
air (energy over 12 kHz, dB against the whole); bite (loudest 50 ms of 2-5 kHz in game, dBFS: what hurts on
headphones); body (150-500 Hz share, dB: what stacks into mud); twin (the most similar OTHER cue and how similar,
0..1); takes alike (how alike the set's own takes are); calls (places in the code that name it)."""
import os, re, sys, json, glob
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import av

SR = 48000
FRONT = os.path.join(A.ROOT, 'frontend')
HTML = open(os.path.join(FRONT, 'index.html'), encoding='utf-8', newline='').read()


def decode(path):
    c = av.open(path); r = av.AudioResampler(format='fltp', layout='stereo', rate=SR)
    x = np.concatenate([f.to_ndarray() for p in c.decode(audio=0) for f in r.resample(p)], axis=1).T.astype(float)
    c.close()
    return x


def table():
    """{cue: (files, level)} as index.html builds it"""
    def block(name):
        a = HTML.index(f'const {name} = {{'); d, i = 0, HTML.index('{', a)
        j = i
        while True:
            d += {'{': 1, '}': -1}.get(HTML[j], 0)
            j += 1
            if d == 0:
                return re.sub(r'//[^\n]*', '', HTML[i:j])
    sfx = dict(re.findall(r'(\w+):\s*"assets/([\w/]+)\.wav"', block('SFX')))
    vol = {k: float(v) for k, v in re.findall(r'(\w+):\s*([\d.]+)', block('SFX_VOL'))}
    out = {k: ([f'assets/{f}.ogg'], vol.get(k, .4)) for k, f in sfx.items()}
    for k, stem, n, lv in re.findall(r'(\w+):\s*\["([\w/]+)",\s*(\d+),\s*([\d.]+)', block('SFX_SETS')):
        out[k] = ([f'assets/{stem}_{i}.ogg' for i in range(1, int(n) + 1)], float(lv))
    return out


MEL = None
def mel(x):
    """log-mel picture of the first .6 s: 32 bands x 60 steps, standardised (what a cue sounds like, at a glance)"""
    global MEL
    n = 2048
    if MEL is None:
        f = np.fft.rfftfreq(n, 1 / SR); m = lambda h: 2595 * np.log10(1 + h / 700)
        c = 700 * (10 ** (np.linspace(m(60), m(15000), 34) / 2595) - 1)
        MEL = np.stack([np.clip(np.minimum((f - c[i]) / (c[i + 1] - c[i]), (c[i + 2] - f) / (c[i + 2] - c[i + 1])), 0, 1) for i in range(32)])
    y = np.zeros(int(.6 * SR) + n); m1 = x.mean(1)
    e = np.abs(m1); on = int(np.argmax(e > e.max() * .1))       # from its own attack
    seg = m1[max(0, on - 240):][:len(y)]; y[:len(seg)] = seg
    S = np.stack([np.abs(np.fft.rfft(y[i:i + n] * np.hanning(n))) ** 2 for i in range(0, len(y) - n, 480)], 1)
    M = 10 * np.log10(MEL @ S + 1e-12)
    M = np.maximum(M, M.max() - 50)
    M = M - M.mean()
    return M.ravel() / (np.linalg.norm(M) + 1e-9)


def band_db(x, lo, hi):
    m = x.mean(1); P = np.abs(np.fft.rfft(m)) ** 2; f = np.fft.rfftfreq(len(m), 1 / SR)
    return 10 * np.log10(P[(f >= lo) & (f < hi)].sum() / (P.sum() + 1e-30) + 1e-9)


def measure(x, level):
    g = 20 * np.log10(level)
    d = A.envelope_db(x, SR, .005); pk = d.max(); ip = int(np.argmax(d > pk - 1.5))
    on = int(np.argmax(d > pk - 20)); act = np.nonzero(d > pk - 40)[0]
    bp = signal.sosfiltfilt(signal.butter(4, [2000, 5000], 'bandpass', fs=SR, output='sos'), x, axis=0) if len(x) > 400 else x
    w = max(1, int(.05 * SR)); e = np.convolve(np.square(bp).mean(1), np.ones(w) / w, 'full').max()
    return dict(len=round((act[-1] - act[0]) / SR, 2) if len(act) else 0, file_s=round(len(x) / SR, 2), lufs=round(A.lufs(x), 1),
                game=round(A.lufs(x) + g, 1), peak=round(A.peak_db(x) + g, 1), attack=round((ip - on) / SR * 1000, 1),
                bright=round(A.centroid(x, SR)), air=round(band_db(x, 12000, 24000), 1), bite=round(10 * np.log10(e + 1e-12) + g, 1),
                body=round(band_db(x, 150, 500), 1))


def main():
    js = {os.path.basename(p): open(p, encoding='utf-8').read() for p in glob.glob(os.path.join(FRONT, '*.js'))}
    code = re.sub(r'const SFX_SETS = \{.*?\n\};', '', HTML, flags=re.S)
    code = re.sub(r'const SFX(_VOL)? = \{.*?\n\};', '', code, flags=re.S) + '\n'.join(js.values())
    T, rows, mels = table(), {}, {}
    for k, (files, lv) in T.items():
        xs = [decode(os.path.join(FRONT, f)) for f in files if os.path.exists(os.path.join(FRONT, f))]
        ms = [measure(x, lv) for x in xs]
        r = {q: float(np.median([m[q] for m in ms])) for q in ms[0]}
        mels[k] = [mel(x) for x in xs]
        r['takes'] = len(xs); r['level'] = lv
        r['spread'] = round(max(m['lufs'] for m in ms) - min(m['lufs'] for m in ms), 1)
        own = [float(a @ b) for i, a in enumerate(mels[k]) for b in mels[k][i + 1:]]
        r['alike'] = round(float(np.mean(own)), 2) if own else None
        r['kb'] = round(sum(os.path.getsize(os.path.join(FRONT, f)) for f in files) / 1024, 1)
        r['calls'] = len(re.findall(r'["\']%s["\']' % k, code))
        rows[k] = r
    ks = list(rows)
    for k in ks:                                              # the nearest other cue: the mean over their takes
        s, o = max((float(np.mean([a @ b for a in mels[k] for b in mels[o]])), o) for o in ks if o != k)
        rows[k]['twin'], rows[k]['twin_s'] = o, round(s, 2)
    os.makedirs(A.RAW, exist_ok=True)
    json.dump(rows, open(os.path.join(A.RAW, 'audit.json'), 'w'), indent=1)
    L = ['| Cue | Takes | Length | LUFS | In game | Peak | Attack ms | Bright | Air | Bite | Body | Twin | Takes alike | Calls | KB |', '|' + '---|' * 15]
    for k, r in sorted(rows.items(), key=lambda t: -t[1]['game']):
        L.append(f"| `{k}` | {r['takes']} | {r['len']:.2f} | {r['lufs']:.1f} | {r['game']:.1f} | {r['peak']:.1f} | {r['attack']:.0f} | {r['bright']:.0f} | "
                 f"{r['air']:.0f} | {r['bite']:.0f} | {r['body']:.0f} | {r['twin']} {r['twin_s']} | {r['alike'] if r['alike'] is not None else '-'} | {r['calls']} | {r['kb']:.0f} |")
    s = '\n'.join(L)
    if len(sys.argv) > 1:
        open(sys.argv[1], 'w', encoding='utf-8').write(s + '\n'); print(len(rows), 'cues ->', sys.argv[1])
    else:
        print(s)


if __name__ == '__main__':
    main()
