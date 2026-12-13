"""Assemble every Slay Ride sound effect from the cleaned generated takes (art/slayride/sfx_raw/clean) and the synth
layers (synth.py, xmas.py), master them and write art/slayride/sfx_raw/build/<stem>_<n>.wav + build/report.json.
  python build.py [stem ...]"""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import synth as S
from audio import SR, hz

CLEAN = os.path.join(A.RAW, 'clean')
BUILD = os.path.join(A.RAW, 'build')
REP = json.load(open(os.path.join(A.RAW, 'analysis.json')))
_cache = {}


# ------------------------------------------------------------------ foley pieces
def clean(key):
    if key not in _cache:
        _cache[key] = A.read_wav(os.path.join(CLEAN, key + '.wav'))[0]
    return _cache[key]


EXCLUDE = set()     # takes rejected by eye on the review sheet (review.py)


def takes(name):
    return sorted([k for k, r in REP.items() if r['name'] == name and not r['reject'] and k not in EXCLUDE],
                  key=lambda k: REP[k]['take'])


def _onset(x, a, b):
    """Precise onset inside event [a, b): first point within 30 dB of the event's peak, minus 4 ms."""
    d = A.envelope_db(x[a:b], SR, .002)
    i = int(np.argmax(d > d.max() - 30))
    return max(0, a + i - int(.004 * SR))


def _end_trim(seg, rel=-45):
    d = A.envelope_db(seg, SR, .005)
    on = np.nonzero(d > d.max() + rel)[0]
    return seg[:on[-1] + 1] if len(on) else seg


def tail_fade(seg, t=.09):
    """Every excerpt ends on a raised-cosine fade (over 90 ms or the last quarter): a sound still going
    where the window cuts it fades away instead of stopping dead."""
    seg = seg.copy()
    n = min(len(seg) // 4, int(t * SR))
    if n > 2:
        seg[-n:] *= (.5 + .5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    return seg


def _score(seg, full_after, ideal):
    """Higher is better: complete (decays inside the window), not speech-like, near the ideal length."""
    d = A.envelope_db(seg, SR, .01)
    end_lvl = d[-int(.01 * SR):].mean() - d.max() if len(seg) > SR // 50 else 0
    e_in = np.square(seg).sum(); e_all = np.square(full_after).sum() + 1e-20
    sp = A.speech_score(seg, SR)[0]
    s = 2.0 * (e_in / e_all) - abs(len(seg) / SR - ideal) / ideal - 8 * sp
    if end_lvl > -20:
        s -= .5
    return float(s)


def excerpts(name, maxdur, ideal=None, mode='main', min_peak_rel=-6, min_event=0.0):
    """Candidate excerpts from every good take of `name`.
    mode 'main': from the first event within min_peak_rel dB of the take's loudest, maxdur long.
    mode 'end':  the last maxdur seconds of the longest event (ends on its natural stop).
    mode 'each': every event on its own (trimmed to maxdur).
    mode 'longest': from the onset of the longest continuous event."""
    ideal = ideal or maxdur * .8
    out = []
    for k in takes(name):
        x = clean(k)
        ev = A.events(x, SR, -36, gap=.05, min_len=.02)
        if not ev:
            continue
        top = max(p for _, _, p in ev)
        if mode == 'each':
            for a, b, p in ev:
                if p < top - 12:
                    continue
                s = _onset(x, a, b)
                seg = _end_trim(x[s:min(b + int(.03 * SR), s + int(maxdur * SR))])
                out.append(dict(key=k, at=s / SR, seg=seg, score=_score(seg, x[s:b + int(.05 * SR)], ideal), peak=p))
            continue
        if mode == 'end':
            a, b, p = max(ev, key=lambda e: e[1] - e[0])
            s = max(a, b - int(maxdur * SR))
            seg = _end_trim(x[s:b + int(.03 * SR)])
            out.append(dict(key=k, at=s / SR, seg=seg, score=(b - a) / SR, peak=p))
            continue
        if mode == 'longest':          # the longest continuous event (a whoosh, not the click before it)
            a, b, p = max(ev, key=lambda e: e[1] - e[0])
            if (b - a) / SR < min_event:
                continue
        else:
            a, b, p = next(e for e in ev if e[2] >= top + min_peak_rel)
        s = _onset(x, a, b)
        seg = _end_trim(x[s:s + int(maxdur * SR)])
        out.append(dict(key=k, at=s / SR, seg=seg, score=_score(seg, x[s:s + int(2.5 * SR)], ideal), peak=p))
    for c in out:
        c['sp'] = A.speech_score(c['seg'], SR)[0]
        c['seg'] = tail_fade(c['seg'])
    return sorted([c for c in out if c['sp'] <= .08], key=lambda c: -c['score'])


def choose(cands, n=3, distinct=True):
    """Best candidate, then the most alike of the next best (duration and brightness), distinct takes."""
    if not cands:
        raise RuntimeError('no candidates')
    best = cands[0]
    cands_all = list(cands)
    feat = lambda c: (np.log(len(c['seg']) / SR + .02), np.log(A.centroid(c['seg'], SR) + 1))
    fb = feat(best)
    dmin = .6 * len(best['seg'])
    cands = [c for c in cands if len(c['seg']) >= dmin] or cands
    pool = [c for c in cands[1:10] if c['score'] > best['score'] - 1.2]
    pool.sort(key=lambda c: abs(feat(c)[0] - fb[0]) + .7 * abs(feat(c)[1] - fb[1]) - .15 * c['score'])
    pick, used = [best], {best['key']}
    for rnd in (0, 1, 2):          # 0: alike + distinct takes; 1: any length, distinct; 2: any
        src = pool + cands if rnd == 0 else (cands_all if rnd == 1 else cands_all)
        for c in src:
            if len(pick) == n:
                break
            if any(c is p for p in pick) or (rnd < 2 and c['key'] in used):
                continue
            pick.append(c); used.add(c['key'])
    return pick


def tune(seg, min_peaky=18, max_shift=1.6):
    """If the excerpt has a clear pitch, nudge it (by resampling) onto D major pentatonic."""
    f, pk = A.dominant_pitch(seg, SR)
    if pk < min_peaky:
        return seg, 0.0
    _, sh = A.penta_snap(f)
    if abs(sh) > max_shift:
        return seg, 0.0
    return A.pitch_shift_resample(seg, sh), float(sh)


# ------------------------------------------------------------------ mixing
def st(m, width=.35):
    return A.to_stereo(m, width) if m.ndim == 1 else m


def lvl(x, rel_db, ref=-24.0):
    """Scale a layer so its loudness is ref + rel_db LUFS (relative balance between layers)."""
    if np.abs(x).max() == 0:
        return x
    return x * 10 ** ((ref + rel_db - A.lufs(st(x), SR)) / 20)


def mix(layers, cap=None):
    """layers: [(signal, at_seconds, rel_db)] -> stereo sum, cut at cap seconds (with a fade)."""
    n = max(int(at * SR) + len(x) for x, at, _ in layers)
    out = np.zeros((n, 2))
    for x, at, rel in layers:
        y = lvl(st(x), rel)
        i = int(at * SR)
        out[i:i + len(y)] += y
    if cap and len(out) > cap * SR:
        out = out[:int(cap * SR)]
        nf = int(.08 * SR)
        out[-nf:] *= (.5 + .5 * np.cos(np.linspace(0, np.pi, nf)))[:, None]
    return out


def fade_in(x, t):
    n = int(t * SR); x = x.copy()
    x[:n] *= np.linspace(0, 1, n)[:, None] if x.ndim == 2 else np.linspace(0, 1, n)
    return x


def soft(x, f=6500):
    # (2026-11-13) a gentle roll-off far above where it was: every call's own cutoff is raised to at least 11 kHz
    return A.lp(x, max(f, 11000), SR, 2)



# ------------------------------------------------------------------ shared helpers
def ends(x, t=.025):
    """A raised-cosine fade over a synth piece's last t s, so a layer that stops inside a file never clicks."""
    x = np.array(x, dtype=float)
    n = min(len(x) // 3, int(t * SR))
    if n > 2:
        f = .5 + .5 * np.cos(np.linspace(0, np.pi, n))
        x[-n:] *= f[:, None] if x.ndim == 2 else f
    return x


def gl(f, dur=.35, **kw):
    return ends(S.glass(f, dur, **kw))


def bl(f, dur=1.2, **kw):
    return ends(S.bell(f, dur, **kw), .04)


def chime_(notes, gap=.045, dur=1.1, tau=.4, bright=.45, gains=None, warm=True, seed=0):
    """S.chime, with every bell faded out at its own end (S.chime's bells stop dead after `dur`)."""
    out = np.zeros(int((dur + gap * len(notes)) * SR))
    for i, n in enumerate(notes):
        g = gains[i] if gains else 1.0 / (1 + .15 * i)
        S.place(out, bl(hz(n), dur, tau=tau, bright=bright, warm=warm, seed=seed + i), i * gap, g)
    return out


def svf_band(x, fc, q=.8):
    """Band-pass x (mono) through a TPT state-variable filter whose centre follows fc (Hz, one per sample)."""
    g = np.tan(np.pi * np.clip(fc, 20, SR * .45) / SR)
    k = 1.0 / q
    a1 = 1 / (1 + g * (g + k)); a2 = g * a1; a3 = g * a2
    out = np.empty_like(x)
    ic1 = ic2 = 0.0
    for i in range(len(x)):
        v3 = x[i] - ic2
        v1 = a1[i] * ic1 + a2[i] * v3
        v2 = ic2 + a2[i] * ic1 + a3[i] * v3
        ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2
        out[i] = v1
    return out


def whoosh(dur, f0, f1, peak=.5, q=.9, lp=3500, seed=0, curve=1.5):
    """Soft air whoosh: noise through a band-pass sweeping f0 -> f1 (exponentially), swelling to its
    loudest at `peak` (fraction of dur) and away again; low-passed so it never hisses."""
    n = int(dur * SR)
    t = np.arange(n) / n
    rng = np.random.default_rng(seed)
    y = svf_band(rng.standard_normal(n), f0 * (f1 / f0) ** t, q)
    pk = max(.02, min(.98, peak))
    e = np.where(t < pk, .5 - .5 * np.cos(np.pi * t / pk), .5 + .5 * np.cos(np.pi * (t - pk) / (1 - pk))) ** curve
    return A.lp(y * e, lp, SR, 4)


def pan(m, p0=0.0, p1=None):
    """Mono -> stereo, equal-power pan moving from p0 to p1 (-1 left .. 1 right)."""
    p1 = p0 if p1 is None else p1
    p = np.linspace(p0, p1, len(m))
    a = (p + 1) * np.pi / 4
    return np.stack([m * np.cos(a), m * np.sin(a)], 1)


def thump(f0, f1, dur, tau=.12, glide=.05, att=.003):
    """Soft low thump: a sine falling from f0 to f1 (time constant glide) under a soft attack."""
    t = np.arange(int(dur * SR)) / SR
    f = f1 + (f0 - f1) * np.exp(-t / glide)
    return ends(np.sin(2 * np.pi * np.cumsum(f) / SR) * S.adsr(len(t), att, tau), min(.03, dur / 4))


def sparkles(dur, notes, n, t0=0.0, t1=None, tau=(.07, .11), gain=(.4, 1.0), width=.6, seed=0):
    """A scatter of soft glass plinks (stereo, each at its own place across the field)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((int(dur * SR), 2))
    t1 = dur - .25 if t1 is None else t1
    times = np.sort(rng.uniform(t0, t1, n))
    for j, tt in enumerate(times):
        g = gl(hz(notes[rng.integers(len(notes))]), .4, tau=rng.uniform(*tau), seed=seed * 31 + j)
        y = pan(g * rng.uniform(*gain), rng.uniform(-width, width))
        i = int(tt * SR); m = min(len(y), len(out) - i)
        out[i:i + m] += y[:m]
    return out


def notes_at(seq, dur, tau=.3, bright=.35, warm=True, seed=0, gains=None):
    """Bells at given times: seq = [(note, seconds, gain)]."""
    out = np.zeros(int(dur * SR))
    for j, (n, at, g) in enumerate(seq):
        S.place(out, bl(hz(n), dur - at, tau=tau, bright=bright, warm=warm, seed=seed + j), at, g)
    return out


def loop_freq(f, n):
    """The frequency nearest f that fits a whole number of cycles into n samples (a seamless loop)."""
    return max(1, round(f * n / SR)) * SR / n


def circ_noise(n, lo, hi, seed=0, tilt=-3.0):
    """Exactly periodic band-limited noise (n samples): shaped in the FFT domain, so its end runs on into its start."""
    rng = np.random.default_rng(seed)
    F = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    w = np.clip((f - lo * .7) / (lo * .3), 0, 1) * np.clip((hi * 1.3 - f) / (hi * .3), 0, 1)
    w = w * (np.maximum(f, lo) / lo) ** (tilt / 6.02)          # tilt dB/oct: darker as it goes up
    y = np.fft.irfft(F * w, n)
    return y / (np.abs(y).max() + 1e-12)


def master_loop(x, sr, target, ceil_db=-6.5):
    """A loop: the warm shelf applied around the loop (three copies, the middle kept), gain to the target
    loudness, and if that peaks over the ceiling a plain gain down - no trim, no fades, no limiter, so the
    last sample still runs on into the first."""
    n = len(x)
    y = A.shelf_soften(np.concatenate([x, x, x]), sr, 6000, -3)[n:2 * n]
    y = y * 10 ** ((target - A.lufs(np.concatenate([y, y, y]), sr)) / 20)
    pk = np.abs(y).max()
    if pk > 10 ** (ceil_db / 20):
        y *= 10 ** (ceil_db / 20) / pk
    return y


def foley(name, maxdur, n, ideal=None, mode='each', lpf=6500, tune_it=False, min_s=0.0, max_s=None):
    """n alike excerpts of a generated take set (cleaned), low-passed, optionally nudged onto the scale."""
    cands = [c for c in excerpts(name, maxdur, ideal, mode=mode) if len(c['seg']) >= min_s * SR
             and (max_s is None or len(c['seg']) <= max_s * SR)] or excerpts(name, maxdur, ideal, mode=mode)
    out = []
    for c in choose(cands, n):
        seg, sh = tune(c['seg']) if tune_it else (c['seg'], 0.0)
        out.append((soft(seg, lpf), dict(src=c['key'], at=round(c['at'], 3), tuned_st=round(sh, 2))))
    return out


def around_peak(name, pre, post, n):
    """The loudest moment of each take's longest event, from `pre` s before it to `post` s after (a pass-by)."""
    out = []
    for k in takes(name):
        x = clean(k)
        ev = A.events(x, SR, -36, gap=.1, min_len=.1)
        if not ev:
            continue
        a, b, _ = max(ev, key=lambda e: e[1] - e[0])
        d = A.envelope_db(x[a:b], SR, .03)
        pk = a + int(np.argmax(d))
        s0, s1 = max(0, pk - int(pre * SR)), min(len(x), pk + int(post * SR))
        seg = x[s0:s1]
        out.append(dict(key=k, at=s0 / SR, seg=seg, pk=(pk - s0) / SR, score=(b - a) / SR - abs(pk - s0 - pre * SR) / SR,
                        sp=A.speech_score(seg, SR)[0]))
    out = sorted([c for c in out if c['sp'] <= .08], key=lambda c: -c['score'])
    return out[:n]



def loudest_hit(name, dur, n, rise_db=20):
    """Each take's loudest transient: from where its attack rises within rise_db of the peak (less 4 ms), dur s
    long - so the hit sits 4 ms in, never after a stretch of lead-in."""
    out = []
    for k in takes(name):
        x = clean(k)
        d = A.envelope_db(x, SR, .002)
        pk = int(np.argmax(d))
        i = pk
        while i > 0 and d[i] > d[pk] - rise_db and pk - i < int(.05 * SR):
            i -= 1
        s0 = max(0, i - int(.004 * SR))
        seg = tail_fade(x[s0:s0 + int(dur * SR)], .15)
        crest = d[pk] - np.median(d[s0:s0 + int(dur * SR)])
        out.append(dict(key=k, at=s0 / SR, seg=seg, score=crest, sp=A.speech_score(seg, SR)[0]))
    return sorted([c for c in out if c['sp'] <= .08], key=lambda c: -c['score'])[:n]




# ================================================================== Slay Ride (2026-12-11)
# Owner: "we need to redo every single sound effect to fit the theme in slay ride". Every sound the game plays was a
# gas station's (Falcos: cash register, pump, car keys, neon) or a ski mountain's (High Peaks: ice, wood, snow). Each is
# remade here under the same file name and take count, at the loudness of the file it replaces (the targets below
# were measured off the shipped files, measure_assets.py), so frontend/index.html plays them where it always did.
#
# The sound of the game: Christmas - sleigh bells, jingles, church bells, a crackling fire, snow - played dirty (tape
# wow, a tanh drive, a crushed copy under: xmas.grit), with Santa's vices and his yard as the foley (whiskey, a stash
# jar, spiked nog, a lighter, a bong, crackers, baubles, Brutus's chain and hooves), a fuzz guitar for the big hits and
# a beat-up bar piano for the runs. Pitched parts stay in D major pentatonic (the music is D major / B minor).
import xmas as X

PENTA = ['D', 'E', 'F#', 'A', 'B']


def dark(x, f):
    """A real low-pass (soft() never goes under 11 kHz)."""
    return A.lp(x, f, SR, 2)


def gr(x, seed=0, drive=1.6, **kw):
    return X.grit(x, drive=drive, seed=seed, **kw)


def add(*xs):
    """Sum signals of different lengths (padded to the longest)."""
    n = max(len(x) for x in xs)
    out = np.zeros((n,) + xs[0].shape[1:])
    for x in xs:
        out[:len(x)] += x
    return out


def rev(x):
    return np.array(x[::-1], dtype=float)


def pick(name, maxdur, n=3, mode='main', ideal=None, tune_it=False, min_s=0.0, max_s=None, lpf=None, **kw):
    """n alike excerpts of a generated set (cleaned), nudged onto the scale if asked, darkened if asked.
    Returns [(stereo segment, take key)] - fewer than n when the set has fewer good takes (callers cycle)."""
    allc = excerpts(name, maxdur, ideal, mode=mode, **kw)
    cands = [c for c in allc if len(c['seg']) >= min_s * SR and (max_s is None or len(c['seg']) <= max_s * SR)] or allc
    if not cands:
        raise RuntimeError(f'{name}: no usable take')
    out = []
    for c in choose(cands, n):
        seg, sh = tune(c['seg']) if tune_it else (c['seg'], 0.0)
        if lpf:
            seg = dark(seg, lpf)
        out.append((seg, c['key']))
    return out


def hit(name, dur, n=3, lpf=None):
    """Each take's loudest transient, `dur` s from just before its attack: [(stereo segment, take key)], the
    sharpest first."""
    hs = loudest_hit(name, dur, n)
    if not hs:
        raise RuntimeError(f'{name}: no usable take')
    return [(dark(h['seg'], lpf) if lpf else h['seg'], h['key']) for h in hs]


def gchime(notes, gap=.05, dur=.7, tau=.22, seed=0, voice=None, gains=None):
    """Notes rolled upward `gap` s apart on a glockenspiel (or another xmas voice)."""
    voice = voice or X.glock
    out = np.zeros(int((dur + gap * len(notes)) * SR))
    for i, n in enumerate(notes):
        X.put(out, voice(hz(n), dur, tau=tau, seed=seed + i), i * gap, gains[i] if gains else 1.0 / (1 + .12 * i))
    return out


def bells(notes, dur, tau=.7, seed=0, bright=.6):
    """A chord of church bells struck together."""
    out = np.zeros(int(dur * SR))
    for i, n in enumerate(notes):
        X.put(out, X.church(hz(n), dur, tau=tau, bright=bright, seed=seed + i), .004 * i, 1.0 / (1 + .25 * i))
    return out


def shake(dur, hits, seed=0, fall=True, **kw):
    """A sleigh-bell shake that dies away (fall) or builds up."""
    return X.sleigh(dur, hits, seed=seed, swell=(lambda u: (1 - u) ** 1.3) if fall else (lambda u: .25 + .75 * u), **kw)


def land2(name, maxdur, n, lpf=None, tune_it=False, body=None, body_rel=-8, min_s=0.0, mode='main', extra=None):
    """A symbol landing: n excerpts of a set, a body under each if given, cut at maxdur."""
    out = []
    ps = pick(name, maxdur, n, mode=mode, tune_it=tune_it, min_s=min_s, lpf=lpf)
    for i in range(n):
        seg, key = ps[i % len(ps)]
        L = [(seg, 0, 0)]
        if body:
            L.append((body(i), .002, body_rel))
        if extra:
            L += extra(i)
        out.append((mix(L, maxdur + .03), dict(src=key)))
    return out


# ------------------------------------------------------------------ the symbols' own wins (winFxSound, under `line`)
def _glock1(n, cap):
    return lambda i: [(gr(X.glock(hz(n), cap, tau=.2 + .02 * i, seed=10 * i), seed=i, drive=1.4), .006, -2),
                      (X.jingle(np.random.default_rng(50 + i), n_bells=4, tau=(.03, .06)), 0, -11)]


WIN = {   # foley: [(set, excerpt s, mode, tune, level dB, at s)], the tonal part per take, length s
    'h1': dict(foley=[('snort', .55, 'main', False, 0, 0), ('chain_rattle', .5, 'main', False, -4, .05)], cap=.95,
               tone=lambda i: [(gr(bells(['D4', 'A4'], .95, tau=.45, seed=10 * i), seed=i, drive=2.2), .03, -3),
                               (X.power(hz('D2'), .9, seed=i, damp=.9992, drive=8), .02, -5),
                               (shake(.3, 3, seed=60 + i), 0, -9)],
               purpose='H1 Brutus cluster win: his angry snort and his collar chain, a fuzz D stab and low church bells D4/A4'),
    'h2': dict(foley=[('cork_pop', .3, 'each', False, 0, 0), ('glug', .5, 'main', False, -5, .12)], cap=.85,
               tone=lambda i: [(gr(X.gliss(['A4', 'D5', 'F#5'], .05 * (1 + .1 * (i - 1)), .75, voice=X.piano, tau=.4), seed=i), .03, -2),
                               (shake(.25, 3, seed=70 + i), .02, -10)],
               purpose='H2 Hooch cluster win: the cork yanked, whiskey glugging, a bar-piano roll A4 D5 F#5'),
    'h3': dict(foley=[('jar_lid', .45, 'main', False, 0, 0)], cap=.75,
               tone=lambda i: [(gr(gchime(['F#5', 'B5'], .05, .7, .22, seed=20 * i), seed=i), .03, -1),
                               (gr(X.piano(hz('B3'), .7, tau=.35, seed=i)), .03, -9),
                               (X.jingle(np.random.default_rng(80 + i)), .02, -10)],
               purpose='H3 Stash Jar cluster win: the lid twisted off with its seal popping, glock F#5 B5 over a low B'),
    'h4': dict(foley=[('mug_clink', .4, 'main', False, 0, 0), ('flask_pour', .45, 'main', False, -7, .1)], cap=.75,
               tone=lambda i: [(gr(X.gliss(['D5', 'A5'], .05, .7, voice=X.piano, tau=.35), seed=i), .02, -2),
                               (shake(.25, 3, seed=90 + i), .02, -10)],
               purpose='H4 Spiked Nog cluster win: two mugs clinked in a toast, the flask splashing in, piano D5 A5'),
    'l1': dict(foley=[('coin_drop', .4, 'main', True, 0, 0)], cap=.62, tone=_glock1('A5', .6),
               purpose='L1 A (gold foil) cluster win: a gold coin ringing down + glock A5 + a jingle'),
    'l2': dict(foley=[('gift_rip', .3, 'main', False, -1, 0)], cap=.62, tone=_glock1('B5', .6),
               purpose='L2 K (doodle) cluster win: a quick rip of wrapping paper + glock B5 + a jingle'),
    'l3': dict(foley=[('sleigh_shake', .35, 'main', False, -2, 0)], cap=.62, tone=_glock1('E5', .6),
               purpose='L3 Q (green fur) cluster win: a rusty sleigh-bell shake + glock E5'),
    'l4': dict(foley=[('ice_crack', .3, 'main', False, -1, 0)], cap=.62, tone=_glock1('F#5', .6),
               purpose='L4 J (cracked ice) cluster win: ice splitting + glock F#5 + a jingle'),
    'l5': dict(foley=[('snow_crunch', .3, 'main', False, -1, 0)], cap=.62, tone=_glock1('D6', .6),
               purpose='L5 10 (snow cap) cluster win: a boot crunching into snow + glock D6 + a jingle'),
}


def win_sym(sym):
    w = WIN[sym]
    fol = [pick(nm, mx, 3, mode=md, tune_it=tn) for nm, mx, md, tn, _, _ in w['foley']]
    out = []
    for i in range(3):
        L, src = [], []
        for (nm, mx, md, tn, rel, at), ps in zip(w['foley'], fol):
            seg, key = ps[i % len(ps)]
            L.append((seg, at, rel)); src.append(key)
        L += w['tone'](i)
        out.append((mix(L, w['cap']), dict(src=src)))
    return out


# ------------------------------------------------------------------ the win presentation
def line():
    # the shared note under every cluster (rated up SND_SCALE as a chain climbs): a fuzz guitar's D, ringing a little,
    # a jingle on top and a faint glock D5
    ch = X.power(hz('D2'), .9, seed=3, damp=.9985, drive=7)
    return [(mix([(ch, 0, 0), (shake(.15, 2, seed=81), 0, -11), (gr(X.glock(hz('D5'), .8, tau=.25)), .005, -10)], .9), dict(src='synth'))]


def ice_mult():
    # a multiplier ringing on a real win (rated by its value up SND_SCALE from D5): a bauble's glassy tap, a glock D5
    # and its octave, a jingle
    tk = pick('bauble_tink', .2, 4, mode='each')
    out = []
    for i in range(4):
        seg, key = tk[i % len(tk)]
        att = tail_fade(A.hp(seg[:int(.03 * SR)], 1500, SR), .01)
        b = gr(add(X.glock(hz('D5'), .5, tau=.16 + .02 * i, seed=i), .35 * X.glock(hz('D6'), .3, tau=.08, seed=i + 9)), seed=i, drive=1.4)
        out.append((mix([(b, .002, 0), (att, 0, -9), (shake(.1, 1, seed=130 + i), 0, -12)], .5), dict(src=key)))
    return out


def mult_double():
    out = []
    for i, (a, b) in enumerate([('A5', 'D6'), ('B5', 'E6'), ('D6', 'F#6')]):
        x = gr(S.blip_up(a, b, dur=.15, glide=.03, tau=.045, seed=i), seed=i, drive=1.3)
        out.append((mix([(x, 0, 0), (X.tiny_bell(hz(b) * 2, .08, tau=.018, seed=i), .02, -8)], .15), dict(src='synth')))
    return out


GLINT_HZ = hz('D6') / .92   # winFxSound plays it at GLINT_SCALE * .92: the run climbs D6 E6 F#6 G6 A6 B6


def glint():
    tk = pick('bauble_tink', .2, 4, mode='each')
    out = []
    for i in range(4):
        seg, key = tk[i % len(tk)]
        att = tail_fade(A.hp(seg[:int(.025 * SR)], 2000, SR), .008)
        g = gl(GLINT_HZ, .8, att=.002 + .001 * i, tau=.17 + .015 * i, seed=120 + i)
        k = X.glock(GLINT_HZ, .8, tau=.2, seed=124 + i)
        out.append((soft(mix([(g, 0, 0), (k, 0, -5), (att, 0, -11)], .8)), dict(src=key)))
    return out


def sparkle():
    out = []
    for i, d in enumerate([.75, .84, .9]):
        sp = sparkles(d, ['D6', 'E6', 'F#6', 'A6', 'B6', 'D7'], 6 + i, 0, d - .3, seed=110 + i)
        jg = X.sleigh(d - .35, 5 + i, seed=210 + i, swell=lambda u: 1 - .7 * u, tau=(.03, .06))
        out.append((mix([(sp, 0, -2), (jg, 0, 0)], d), dict(src='synth')))
    return out


def shine():
    out = []
    for i, (n1, n2) in enumerate([('F#6', 'A6'), ('A6', 'D7')]):
        w = whoosh(.42, 900, 3200, peak=.75, q=1.1, lp=4500, seed=100 + i)
        tg = X.stereo(.55)
        X.put(tg, X.glock(hz(n1), .25, tau=.07, seed=i), .36, 1, .3)
        X.put(tg, X.jingle(np.random.default_rng(i), n_bells=3, tau=(.03, .05)), .4, .5)
        X.put(tg, X.glock(hz(n2), .2, tau=.06, seed=i + 5), .44, .8, .45)
        out.append((mix([(pan(w, -.5, .5), 0, 0), (tg, 0, -3)], .55), dict(src='synth')))
    return out


def glow_pulse():
    # a symbol lighting up (and LAST CHANCE opening): sleigh bells swelling in, a dirty warm pad, a few embers
    out = []
    for i, (a, b) in enumerate([('D4', 'A4'), ('A3', 'F#4')]):
        sw = X.sleigh(.6, 9, seed=300 + i, swell=lambda u: u ** 2)
        pd = gr(S.pad([hz(a), hz(b), 2 * hz(a)], .95, att=.26, rel=.6, cutoff=1300, saw=.45, seed=90 + i), seed=i, drive=2)
        out.append((mix([(pd, 0, 0), (sw, 0, -6), (X.crackle(.8, 25, seed=i), .1, -16)], .95), dict(src='synth')))
    return out


def win_text():
    # the win figure popping up: a cracker's snap, a slide whistle up D5-A5, a glock D6, a jingle
    (sn, key), = hit('cracker_snap', .12, 1)
    return [(mix([(sn, 0, -4), (X.whistle(hz('D5'), hz('A5'), .28), .01, -3), (gr(X.glock(hz('D6'), .6, tau=.2)), .24, -3),
                  (shake(.3, 4, seed=180), .05, -9)], .87), dict(src=key))]


def count_tick():
    out = []
    for i, f in enumerate([2350, 2640, 2960]):
        out.append((mix([(X.tiny_bell(f, .05, tau=.008, seed=130 + i), 0, 0), (thump(700, 520, .05, tau=.008, glide=.01, att=.0008), 0, -8)], .05),
                    dict(src='synth')))
    return out


def count_end():
    # the figure lands: a sack of coins thumped down, church bells A4/D5, a last shake of bells
    (sk, key), = pick('sack_drop', .45, 1, mode='main', lpf=5000)
    b = gr(bells(['A4', 'D5'], 1.6, tau=.6, seed=140), seed=3, drive=1.5)
    return [(mix([(sk, 0, 0), (b, .03, -1), (shake(.35, 5, seed=142), .02, -8)], 1.65), dict(src=key))]


def mult_slam():
    # x<N> slamming onto the figure: a whip crack and a boot stamping down, a low D boom
    wh = pick('whip', .3, 3, mode='main')
    bt = pick('boot_heel', .3, 3, mode='main', lpf=3500)
    out = []
    for i in range(3):
        (w, kw), (b, kb) = wh[i % len(wh)], bt[i % len(bt)]
        out.append((mix([(w, 0, -2), (b, .004, 0), (thump(hz('A2') * 2, hz('D2'), .38, tau=.1, glide=.03), .004, -3)], .38),
                    dict(src=[kw, kb])))
    return out


def count_whoosh():
    # the figure climbing again after the slam: a bar-piano glissando up D pentatonic, wind and bells building
    out = []
    run = ['D4', 'E4', 'F#4', 'A4', 'B4', 'D5', 'E5', 'F#5', 'A5', 'B5', 'D6']
    for i in range(2):
        w = whoosh(1.4, 240 + 30 * i, 1600, peak=.82, q=.9, lp=3400, seed=160 + i)
        gs = gr(X.gliss(run, .1, .5, voice=X.piano, tau=.35), seed=i, drive=1.6)
        out.append((mix([(pan(w, -.2, .2), 0, -2), (gs, .05, 0), (shake(1.1, 13, seed=170 + i, fall=False), 0, -8)], 1.35), dict(src='synth')))
    return out


def float_away():
    # the figure floating down into the bar: a falling wind, a slide whistle drooping (quietly), three glock notes down
    out = []
    for i in range(2):
        w = whoosh(1.6, 1300, 420, peak=.42 + .08 * i, q=.8, lp=3200, seed=170 + i)
        tr = X.stereo(1.7)
        for j, (n, at) in enumerate([('A6', .18), ('F#6', .4), ('D6', .64)] if i == 0 else [('B6', .2), ('A6', .44), ('E6', .7)]):
            X.put(tr, X.glock(hz(n), .5, tau=.16, seed=j + 3 * i), at, .9 ** j, -.2 + .2 * j)
        out.append((mix([(pan(w, .25, -.1), 0, 0), (tr, 0, -8), (X.whistle(hz('A5'), hz('D5'), .9), .15, -15),
                         (shake(.9, 6, seed=175 + i), .05, -13)], 1.55), dict(src='synth')))
    return out


def medium_win():
    # the win screen's ring at each mark (rated 1, 1.22, 1.5): a charity collector's hand bell, ding-ding, a sleigh
    # shake ringing off and a dirty D major glow
    (hb, key), = pick('hand_bell', 1.3, 1, mode='main', tune_it=True, lpf=7000)
    d = 3.0
    pd = gr(S.pad([hz('D4'), hz('F#4'), hz('A4')], 2.7, att=.3, rel=2.0, cutoff=1500, saw=.35, seed=20), seed=2, drive=1.8)
    sp = sparkles(d, ['D6', 'E6', 'F#6', 'A6', 'B6'], 8, .35, 2.2, tau=(.1, .16), gain=(.3, .7), seed=20)
    sp = sp * np.exp(-np.arange(len(sp)) / SR / 1.0)[:, None]
    return [(mix([(hb, 0, 0), (shake(2.2, 22, seed=200), 0, -6), (pd, .1, -11), (sp, 0, -15)], d), dict(src=key))]


def trophy():
    # the TOTAL WIN arriving: a fuzz D power chord ringing out and feeding back, church bells D4/A4, the bells shaken
    d = 2.42
    ch = X.power(hz('D2'), 2.3, seed=210, damp=.99975, drive=11)
    t = np.arange(len(ch)) / SR
    fb = np.tanh(3 * np.sin(2 * np.pi * hz('A4') * t + .3 * np.sin(2 * np.pi * 5.5 * t))) * np.clip((t - .5) / .9, 0, 1) ** 2 * .12
    b = gr(bells(['D4', 'A4'], 2.3, tau=.9, seed=211), seed=4, drive=1.4)
    return [(mix([(X.endfade(ch + fb, .2), 0, 0), (b, .01, -4), (shake(1.8, 20, seed=213), 0, -7)], d), dict(src='synth'))]


def coins_rain():
    # ... and with it: gold coins pouring out of Santa's sack, sleigh bells, a few glints
    cs = excerpts('coins_pour', 4.6, 4.0, mode='longest', min_event=1.0) or excerpts('coins_pour', 4.6, 4.0, mode='longest')
    c = cs[0]
    seg = c['seg']
    t = np.arange(len(seg)) / SR
    seg = fade_in(seg, .05) * np.minimum(1, np.exp(-(t - 2.6) / 1.2))[:, None]
    d = max(3.6, min(4.9, len(seg) / SR + .3))
    sp = sparkles(d, ['A5', 'B5', 'D6', 'E6', 'F#6', 'A6'], 9, .05, d - .8, tau=(.08, .13), gain=(.4, .9), seed=22)
    return [(mix([(seg, 0, 0), (shake(d - 1.0, int((d - 1) * 8), seed=220), 0, -9), (sp, 0, -14)], d), dict(src=c['key'], at=round(c['at'], 3)))]


def money_tick():
    # the counting figure's ticker loop (rated .7 - 1.95): little coin-and-bell clinks, two pitches turn about, a
    # jingle every tenth; 30 in 2.7 s, evenly spaced, so it runs on into its start
    n = int(2.7 * SR)
    N = 30
    x = np.zeros((n, 2))
    rng = np.random.default_rng(21)
    for j in range(N):
        at = j * n // N
        c = X.one_bell(rng, 2600 if j % 2 else 2950, .09, tau=.018) * .5
        y = st(c)
        b = thump(900, 700, .03, tau=.006, glide=.01, att=.0005) * .15
        y[:len(b)] += st(b)
        if j % 10 == 0:
            jg = X.jingle(rng, n_bells=5, tau=(.03, .06)) * .35
            y2 = np.zeros((max(len(y), len(jg)), 2)); y2[:len(y)] += y; y2[:len(jg)] += jg; y = y2
        np.add.at(x, (at + np.arange(len(y))) % n, y)
    return [(x, dict(src='synth'))]


# ------------------------------------------------------------------ the board
def reels():
    # under the whole reveal, its pitch following the reels' speed (rated .55 - 1.5): sleigh runners hissing over
    # snow, the bells on the harness trotting four to the loop, a low D3/A3 hum; exactly periodic (0.68 s)
    n = int(.68 * SR)
    t = np.arange(n) / SR
    f = lambda v: loop_freq(v, n)
    run = circ_noise(n, 250, 2600, seed=11, tilt=-4)
    pulse = .7 + .3 * np.sin(2 * np.pi * f(5.88) * t) ** 2
    hum = np.sin(2 * np.pi * f(hz('D3')) * t) + .35 * np.sin(2 * np.pi * f(hz('A3')) * t + .7) + .2 * np.sin(2 * np.pi * f(hz('D4')) * t + 2)
    m = run * pulse * .9 + hum * .16
    jg = X.jingle_loop(n, [0, .17, .34, .51], seed=12, gains=[1, .65, .85, .65], f_lo=2000, f_hi=3600)
    x = np.stack([m, .8 * m + .2 * np.roll(run, 2400) * pulse], 1) + jg * .5 * np.abs(m).max() / (np.abs(jg).max() + 1e-9)
    return [(x, dict(src='synth'))]


def reel_stop():
    # a column's last tile down (with landSnow on top): a reindeer hoof stamping, a low body
    return land2('hoof_stomp', .22, 3, lpf=4500, body=lambda i: thump(150 + 12 * i, 75, .18, tau=.05, glide=.025), body_rel=-6)


def cascade():
    # a tumble's refill falling (turn about with snowWhoosh): soot rushing down the chimney, a falling glide, bells
    cs = pick('chimney', .8, 2, mode='longest', lpf=4000)
    out = []
    for i in range(2):
        seg, key = cs[i % len(cs)]
        w = pan(whoosh(.85, 1400, 360, peak=.3, q=.85, lp=3000, seed=260 + i), .2 - .4 * i, -.2 + .4 * i)
        g = ends(S.sweep(hz('A4'), hz('D4'), .7, att=.05, tau=.3), .1)
        out.append((mix([(fade_in(seg, .03), 0, 0), (w, 0, -4), (g, .02, -16), (shake(.5, 5, seed=265 + i, f_lo=1800, f_hi=3200), .02, -12)], .8),
                    dict(src=key)))
    return out


def powder(seed):
    """Air and powder sliding down: three bands cross-faded from the highest to the lowest."""
    rng = np.random.default_rng(3300 + seed)
    dur = rng.uniform(.38, .46)
    n = int(dur * SR); t = np.arange(n) / SR
    raw = rng.standard_normal((n, 2))
    u = t / dur
    gains = [np.clip(1 - u * 2.2, 0, 1), np.clip(1 - np.abs(u - .45) * 2.6, 0, 1), np.clip((u - .35) * 2.0, 0, 1)]
    o = sum(A.lp(A.hp(raw, lo, SR, 2), hi, SR, 2) * g[:, None] for (lo, hi), g in zip([(1300, 4800), (700, 2600), (350, 1300)], gains))
    return o * (np.sin(np.pi * np.clip(u, 0, 1)) ** 1.4 * np.exp(-t / (dur * .9)))[:, None]


def snow_whoosh():
    sd = pick('snow_dump', .45, 3, mode='main', lpf=6000)
    out = []
    for i in range(3):
        seg, key = sd[i % len(sd)]
        out.append((mix([(fade_in(seg, .02), 0, 0), (powder(i), 0, -3)], .45), dict(src=key)))
    return out


def pop():
    # a symbol popping off / the bonus intro's count landing: a cork pop, a puff, a jingle, a faint glint
    (seg, key), = pick('cork_pop', .25, 1, mode='each', tune_it=True)
    return [(mix([(seg, 0, 0), (S.soft_noise(.5, 180, 1100, att=.02, tau=.14, seed=3), .01, -10), (shake(.1, 1, seed=31), .02, -12),
                  (gl(hz('D6'), .5, att=.02, tau=.12, seed=3), .04, -18)], .66), dict(src=key))]


def sym_break():
    # a winning symbol breaking away: a glass bauble cracking apart, a knock under it
    sm = pick('bauble_smash', .42, 3, mode='main', lpf=7000)
    out = []
    for i in range(3):
        seg, key = sm[i % len(sm)]
        # a take whose crack is far peakier than its body cannot reach the set's loudness under the -6.5 dB ceiling
        # (it came out 2.3 dB under the other two): its peaks are rounded off first, the glass breaking up a little
        pk = np.abs(seg).max() + 1e-9
        crest = 20 * np.log10(pk / (np.sqrt(np.mean(seg ** 2)) + 1e-9))
        if crest > 20:
            seg = np.tanh(3.0 * seg / pk) / np.tanh(3.0) * pk
        out.append((mix([(seg, 0, 0), (thump(190, 110, .14, tau=.045, glide=.03), 0, -7)], .44), dict(src=key)))
    return out


def shards(seed, dur=.55, n=(9, 15)):
    rng = np.random.default_rng(900 + seed)
    out = X.stereo(dur)
    for k in range(rng.integers(*n)):
        at = .04 + .42 * rng.random() ** 1.7
        f = rng.uniform(1700, 4300)
        tt = np.arange(int(.09 * SR)) / SR
        p = (np.sin(2 * np.pi * f * tt) + .25 * np.sin(2 * np.pi * f * 2.3 * tt)) * X.env(len(tt), .0008, rng.uniform(.012, .035))
        X.put(out, p, at, .3 * (1 - at) ** 1.5 * rng.uniform(.5, 1), rng.uniform(-.9, .9))
    return out


def ice_break():
    # the glass transition shattering (6 takes): a bauble bursting, ice splitting under it, the shards tinkling off
    sm = pick('bauble_smash', .55, 6, mode='main')
    ic = pick('ice_crack', .3, 6, mode='main', lpf=6000)
    out = []
    for i in range(6):
        (a, ka), (b, kb) = sm[i % len(sm)], ic[i % len(ic)]
        out.append((mix([(a, 0, 0), (b, 0, -5), (shards(i), .02, -9), (thump(200, 100, .14, tau=.04, glide=.03), 0, -8)], .55),
                    dict(src=[ka, kb])))
    return out


def thunder_body(seed):
    rng = np.random.default_rng(4500 + seed)
    dur = rng.uniform(1.7, 2.0)
    n = int(dur * SR); t = np.arange(n) / SR
    m = X.stereo(dur)
    X.put(m, X.bandnoise(rng, int(.12 * SR), 250, 1800) * X.env(int(.12 * SR), .002, .03), 0, .5, rng.uniform(-.4, .4))
    rum = A.lp(A.hp(rng.standard_normal(n), 32, SR, 3), 150, SR, 3)
    roll = 1 + .6 * np.sin(2 * np.pi * rng.uniform(2.2, 3.4) * t + rng.uniform(0, 6)) + .4 * np.sin(2 * np.pi * rng.uniform(5, 8) * t)
    X.put(m, rum * roll * np.clip(t / .05, 0, 1) * np.exp(-t / (dur * .42)), .02, 1.0)
    X.put(m, thump(rng.uniform(70, 90), 40, .5, tau=.2, glide=.2), .03, .6)
    return m


def thunder():
    # NOG BOMB's storm and the big landings: a whip crack splitting the sky, the rumble rolling off, the bells rattling
    wh = pick('whip', .3, 3, mode='main')
    out = []
    for i in range(3):
        w, key = wh[i % len(wh)]
        b = thunder_body(i)
        out.append((mix([(w, 0, -5), (b, .01, 0), (shake(.4, 4, seed=450 + i, f_lo=1800, f_hi=3000), .04, -16)], len(b) / SR), dict(src=key)))
    return out


# ---- what each symbol is made of, as it lands (landFoley; LAND_FOLEY in index.html says which symbol plays which)
def land_snow():
    return land2('snow_crunch', .18, 4, lpf=6000, body=lambda i: thump(130 + 8 * i, 65, .14, tau=.04, glide=.02), body_rel=-5)


def land_chain():   # H1 Brutus: a hoof down, his collar chain clanking
    hs = pick('hoof_stomp', .2, 3, mode='main', lpf=4000)
    return land2('chain_rattle', .45, 3, lpf=7000, extra=lambda i: [(hs[i % len(hs)][0], 0, -3)])


# ---- the HUD
def ui_click():
    return [(mix([(s, 0, 0)], .1), dict(src=k)) for s, k in pick('lighter_shut', .075, 3, mode='each', max_s=.09, lpf=8000)]


def ui_hover():
    return [(mix([(X.tiny_bell(hz(n), .04, tau=.008, seed=i), 0, 0)], .04), dict(src='synth')) for i, n in enumerate(['A6', 'F#6'])]


def slider_tick():
    return [(mix([(X.tiny_bell(hz(n), .05, tau=.01, seed=10 + i), 0, 0), (S.tick(f=1500 + 180 * i, dur=.05, tau=.005, seed=i), 0, -8)], .05),
             dict(src='synth')) for i, n in enumerate(['D6', 'E6'])]


def swish2(rising, durs):
    out = []
    for i, d in enumerate(durs):
        f0, f1, pk = (260, 1500, .72) if rising else (1500, 240, .28)
        w = whoosh(d, f0 * (1 + .08 * i), f1, peak=pk, q=.85, lp=3000, seed=40 + i + 10 * rising)
        jg = shake(d * .8, 4, seed=45 + i + 10 * rising, fall=not rising, f_lo=2400, f_hi=4000)
        out.append((mix([(pan(w, -.25, .2) if rising else pan(w, .2, -.25), 0, 0), (jg, d * .1 if rising else 0, -9)], d), dict(src='synth')))
    return out


def fs_tick():
    out = []
    for i, ((seg, key), n) in enumerate(zip(pick('jingle_tap', .1, 2, mode='each'), ['A5', 'B5'])):
        out.append((mix([(seg, 0, -2), (gr(X.glock(hz(n), .12, tau=.03, seed=i)), .004, 0)], .13), dict(src=key)))
    return out


def buy_confirm():
    # a bonus bought: a cork pulled to celebrate, a fuzz D chord, the glock running up D F# A D, the bells shaken
    (cp, key), = pick('cork_pop', .3, 1, mode='each')
    ch = X.power(hz('D2'), 1.2, seed=500, damp=.9994, drive=9)
    arp = gr(gchime(['D5', 'F#5', 'A5', 'D6'], .075, .9, .3, seed=500, gains=[1, 1, 1, 1.05]), seed=5)
    return [(mix([(cp, 0, -2), (ch, .04, -3), (arp, .06, 0), (shake(.9, 10, seed=501), .05, -8)], 1.4), dict(src=key))]


def bet():
    # the bet buttons, the bonus shop's arm, the bonus intro's count - and at half speed every reel's landing thud:
    # a knuckle on a wooden block, a tiny bell, a little body
    (k, key), = pick('wood_knock', .085, 1, mode='each', min_s=.04)
    return [(mix([(k, 0, 0), (thump(260, 140, .3, tau=.07, glide=.02), .002, -8), (X.tiny_bell(hz('A6'), .08, tau=.015), .003, -12)], .3),
             dict(src=key))]


def toggle():
    (k, key), = pick('tin_lid', .14, 1, mode='each')
    return [(mix([(k, 0, 0), (X.tiny_bell(hz('E6'), .25, tau=.05), .006, -9)], .3), dict(src=key))]


def menu2(opening):
    (k, key), = pick('jingle_tap', .12, 1, mode='each')
    seq = [('A5', .02, 1.0), ('D6', .11, .9)] if opening else [('D6', .02, 1.0), ('A5', .13, .9)]
    tone = np.zeros(int(.9 * SR))
    for j, (n, at, g) in enumerate(seq):
        X.put(tone, X.glock(hz(n), .7 - at, tau=.17 if opening else .22, seed=60 + j), at, g)
    return [(mix([(k, 0, -2), (gr(tone, seed=6), 0, 0)], .66 if opening else .8), dict(src=key))]


def skip():
    # skip: a record scratch
    (s, key), = pick('record_scratch', .3, 1, mode='main', lpf=7000)
    return [(mix([(s, 0, 0)], .32), dict(src=key))]


def auto2(starting):
    # autoplay on: two hooves trotting off, D5 then A5; off: Brutus snorting to a stop, A5 falling to D5
    if starting:
        hs = pick('hoof_stomp', .12, 2, mode='each', lpf=4500)
        L = [(hs[0][0], 0, -3), (hs[1 % len(hs)][0], .24, -4)]
        src = [h[1] for h in hs]
        seq = [('D5', .0), ('A5', .24)]
    else:
        (sn, k), = pick('snort', .45, 1, mode='main')
        L, src, seq = [(sn, 0, -2)], [k], [('A5', .05), ('D5', .25)]
    tone = np.zeros(int(.8 * SR))
    for j, (n, at) in enumerate(seq):
        X.put(tone, X.glock(hz(n), .78 - at, tau=.2, seed=70 + j + 5 * starting), at, 1.0)
    L += [(gr(tone, seed=7), .01, 0), (shake(.3, 3, seed=72 + starting), .02, -10)]
    return [(mix(L, .79 if starting else .74), dict(src=src))]


def hover_loop():
    # the Bonus button's hum while a mouse rests on it: a fireplace - a low warm roar breathing, embers crackling -
    # with a faint high shimmer of bells; every part fits the 4 s loop exactly
    n = 4 * SR
    t = np.arange(n) / SR
    f = lambda v: loop_freq(v, n)
    roar = circ_noise(n, 70, 700, seed=3, tilt=-5) * (.75 + .25 * np.sin(2 * np.pi * f(.5) * t)) * (1 + .15 * np.sin(2 * np.pi * f(7.25) * t))
    hum = np.sin(2 * np.pi * f(hz('D3')) * t) * .15 + np.sin(2 * np.pi * f(hz('A3')) * t + 1) * .07
    cr = X.crackle(4, 18, seed=5, loop_n=n)
    sh = X.jingle_loop(n, [.3, 1.55, 2.4, 3.3], seed=6, gains=[.5, .35, .45, .3], tau=(.05, .1))
    m = roar + hum
    x = np.stack([m, np.roll(m, 4800)], 1)
    x = x + cr * 1.2 * np.abs(m).max() / (np.abs(cr).max() + 1e-9) + sh * .12 * np.abs(m).max() / (np.abs(sh).max() + 1e-9)
    return [(x, dict(src='synth'))]


# ---- features
def zippo_flick():
    # the Lighter lands / opens: the lid clicked open, the wheel struck, the flame catching.
    # The generated lighter takes are mostly the click, so the flame is drawn under it: a soft low
    # 'fff' of gas catching, a few sparks, and a dark lick of a real fire whoomp.
    cl = hit('lighter', .16, 3, lpf=9000)
    fw = pick('fire_whoomp', .45, 3, mode='main', lpf=2500)
    out = []
    for i in range(3):
        seg, key = cl[i % len(cl)]
        w, wk = fw[i % len(fw)]
        flame = ends(S.soft_noise(.42, 160, 1500, att=.035, tau=.14, seed=40 + i))
        seg = seg / (np.abs(seg).max() + 1e-9)          # the click leads: full scale, the flame under it
        out.append((mix([(seg, 0, 0), (flame, .07, -12), (fade_in(w, .04), .08, -16),
                         (X.crackle(.35, 22, seed=70 + i), .1, -20)], .58), dict(src=[key, wk])))
    return out


def zippo_burn():
    # its 3x3 burn: liquor on the fire going up with a whoomp, crackling, a low body
    fw = pick('fire_whoomp', 1.0, 3, mode='main')
    out = []
    for i in range(3):
        seg, key = fw[i % len(fw)]
        out.append((mix([(seg, 0, 0), (thump(70, 40, .3, tau=.09, glide=.04), 0, -6), (X.crackle(.9, 35, seed=10 + i), .08, -10)], 1.0),
                    dict(src=key)))
    return out


def burn_clear():
    fc = pick('fire_crackle', .55, 3, mode='main')
    out = []
    for i in range(3):
        seg, key = fc[i % len(fc)]
        out.append((mix([(fade_in(seg, .01), 0, 0), (S.soft_noise(.3, 150, 800, att=.015, tau=.07, seed=i), 0, -6)], .58), dict(src=key)))
    return out


def scratch():
    # a Cracker being pulled: three quick rips of paper
    rp = [(s, k) for s, k in pick('gift_rip', .25, 6, mode='each')]
    out = []
    for i in range(3):
        L = [(fade_in(rp[(i + j * 2) % len(rp)][0][:int(.22 * SR)], .01), t, g) for j, (t, g) in enumerate(((0, 0), (.19, -1.5), (.38, -1)))]
        out.append((mix(L, .62), dict(src=[rp[(i + j * 2) % len(rp)][1] for j in range(3)])))
    return out


def scratch_reveal():
    # ... and it goes: the cracker's bang, the prize tumbling out in glock notes, a jingle
    sn = hit('cracker_snap', .2, 3)
    starts = [['A5', 'B5', 'D6', 'E6', 'F#6', 'A6'], ['B5', 'D6', 'E6', 'F#6', 'A6', 'B6'], ['A5', 'D6', 'E6', 'F#6', 'A6', 'D7']]
    out = []
    for i, notes in enumerate(starts):
        seg, key = sn[i % len(sn)]
        sp = np.zeros(int(.9 * SR))
        for j, n in enumerate(notes):
            X.put(sp, X.glock(hz(n), .45, tau=.14, seed=i * 10 + j), .05 + j * .045, .9 ** j)
        out.append((mix([(seg, 0, 0), (gr(sp, seed=i), 0, -2), (shake(.4, 5, seed=600 + i), .04, -9)], .75), dict(src=key)))
    return out


def gold_scratch():
    # a Gold Cracker: gold foil crumpling, a rip, then a ringing gold shimmer over a church bell D5
    fo = pick('foil_crinkle', .3, 3, mode='main')
    rp = pick('gift_rip', .25, 3, mode='each')
    out = []
    for i in range(3):
        rng = np.random.default_rng(40 + i)
        sh = np.zeros(int(1.2 * SR))
        pool = ['D6', 'E6', 'F#6', 'A6', 'B6', 'D7']
        for j in range(9):
            X.put(sh, X.glock(hz(pool[rng.integers(len(pool))]), .35, tau=.1, seed=j), .2 + j * .085 + rng.uniform(-.015, .015), .55 + .45 * rng.random())
        b = gr(X.church(hz('D5'), 1.0, tau=.45, seed=i), seed=i, drive=1.5)
        out.append((mix([(fo[i % len(fo)][0], 0, 0), (rp[i % len(rp)][0][:int(.22 * SR)], .17, -1.5), (sh, 0, -3), (b, .2, -6),
                         (shake(.8, 9, seed=610 + i), .2, -9)], 1.15), dict(src=[fo[i % len(fo)][1], rp[i % len(rp)][1]])))
    return out


def pump_roll():
    # the Christmas Bong landing at the foot of its column: the glass set down hard, the lighter at the bowl, the
    # bowl crackling up to the rip, a low rise under it
    gl_ = pick('bottle_set', .3, 3, mode='main', lpf=5000)
    lt = pick('lighter', .5, 3, mode='main', lpf=8000)
    fc = pick('fire_crackle', .7, 3, mode='main', lpf=6000)
    out = []
    for i in range(3):
        rise = ends(S.sweep(hz('D4'), hz('A4'), 1.0, att=.3, tau=3), .1)
        cr = fade_in(fc[i % len(fc)][0], .3)
        out.append((mix([(gl_[i % len(gl_)][0], 0, 0), (lt[i % len(lt)][0], .22, -3), (cr, .45, -4), (rise, .15, -13)], 1.22),
                    dict(src=[gl_[i % len(gl_)][1], lt[i % len(lt)][1], fc[i % len(fc)][1]])))
    return out


def bong_rip():
    # the Bong being hit: the water bubbling hard under a long draw, the chamber rumbling
    bb = pick('bong_bubble', 1.3, 3, mode='longest', lpf=7000)
    out = []
    for i in range(3):
        seg, key = bb[i % len(bb)]
        rng = np.random.default_rng(3700 + i)
        n = int(1.3 * SR); t = np.arange(n) / SR
        low = A.lp(A.hp(rng.standard_normal(n), 70, SR, 2), 190, SR, 2) * np.clip(t / .3, 0, 1) * np.clip((1.3 - t) / .15, 0, 1)
        out.append((mix([(fade_in(seg, .08), 0, 0), (X.bubbles(1.3, seed=i), 0, -9), (low, 0, -10)], 1.3), dict(src=key)))
    return out


def bong_out():
    # the hit let out: a long breath of smoke, the water settling (no voice: air only)
    return [(mix([(X.breath(.85, seed=4100 + i), 0, 0), (X.bubbles(.4, seed=4200 + i, rate=(.04, .09), deep=False), .03, -8)], .85), dict(src='synth'))
            for i in range(2)]


def grade(kind):
    """The Bong's grade landing: TOKE (x2/x4), RIP (x8/x16), CLOUD (x32/x64), HOT BOX - each bigger and dirtier."""
    out = []
    for i in range(3):
        if kind == 'regular':
            L = [(gr(gchime(['A4', 'D5'], .09, .6, .24, seed=100 + i), seed=i), 0, 0), (shake(.25, 3, seed=700 + i), 0, -8),
                 (X.power(hz('D3'), .4, seed=i, palm=True, drive=6), 0, -8)]
            cap = .75
        elif kind == 'plus':
            L = [(gr(gchime(['D5', 'F#5', 'A5'], .08, .65, .26, seed=110 + i), seed=i), .02, 0), (shake(.4, 5, seed=710 + i), 0, -8),
                 (X.chugs(hz('D2'), [0, .14], last_dur=.55, seed=20 + i), 0, -4)]
            cap = .85
        elif kind == 'premium':
            L = [(gr(gchime(['D5', 'F#5', 'A5', 'D6'], .075, .75, .3, seed=120 + i), seed=i), .05, 0), (shake(.7, 8, seed=720 + i), 0, -7),
                 (X.power(hz('D2'), 1.0, seed=30 + i, damp=.9994, drive=10), 0, -2), (gr(X.church(hz('D3'), 1.0, tau=.5, seed=i), drive=2), 0, -9)]
            cap = 1.05
        else:
            wh = pick('whip', .3, 3, mode='main')
            L = [(wh[i % len(wh)][0], 0, -5), (X.chugs(hz('D2'), [.02, .16, .3], last_dur=1.1, seed=40 + i, drive=11), .02, 0),
                 (gr(bells(['D4', 'A4', 'D5'], 1.1, tau=.6, seed=130 + i), seed=i, drive=1.6), .32, -3),
                 (gr(gchime(['A5', 'D6', 'F#6', 'A6'], .06, .6, .2, seed=140 + i), seed=i), .34, -6), (shake(1.3, 15, seed=730 + i), 0, -7)]
            cap = 1.5
        out.append((mix(L, cap), dict(src='synth' if kind != 'fulltank' else wh[i % len(wh)][1])))
    return out


def drop_land():
    # an Ornament landing: a bauble's glassy ting nudged into key, a glass note F#6 / A6 / B6 on it
    tk = pick('bauble_tink', .25, 3, mode='each', tune_it=True)
    out = []
    for i, n in enumerate(['F#6', 'A6', 'B6']):
        seg, key = tk[i % len(tk)]
        out.append((mix([(seg, 0, -2), (gl(hz(n), .3, tau=.075, seed=i), .004, 0), (X.tiny_bell(hz(n) * 2, .08, tau=.02, seed=i), 0, -12)], .32),
                    dict(src=key)))
    return out


def drop_collect():
    # the Ornaments collected: swept up into Santa's sack - a rising whoosh and bells, the sack thumping shut
    sk = pick('sack_drop', .3, 3, mode='main', lpf=4000)
    out = []
    for i in range(3):
        w = whoosh(.55, 300, 2200, peak=.85, q=.9, lp=4000, seed=280 + i)
        out.append((mix([(pan(w, -.3, .3), 0, 0), (shake(.5, 7, seed=740 + i, fall=False), 0, -6), (sk[i % len(sk)][0], .46, -2)], .68),
                    dict(src=sk[i % len(sk)][1])))
    return out


def gauge_refill():
    # the stash meter back to 3: three jingles stepping up D5 F#5 A5
    out = []
    for i in range(3):
        rng = np.random.default_rng(750 + i)
        L = []
        for j, n in enumerate(['D5', 'F#5', 'A5']):
            L.append((X.jingle(rng, tau=(.03, .06)), j * .13, -5))
            L.append((gr(X.glock(hz(n), .4, tau=.13, seed=i * 3 + j), seed=j), j * .13 + .004, -1))
        out.append((mix(L, .7), dict(src='synth')))
    return out


def gauge_tick():
    # the stash meter losing a bar (and, slowed, LAST CHANCE's heartbeat): a boot stamping, a low dark A3 bell
    bt = pick('boot_heel', .25, 3, mode='main', lpf=3000)
    out = []
    for i in range(3):
        seg, key = bt[i % len(bt)]
        b = gr(X.church(hz('A3'), .35, tau=.12, seed=i), seed=i, drive=2)
        out.append((mix([(seg, 0, -2), (b, .004, 0), (thump(120, 60, .25, tau=.06), 0, -4)], .36), dict(src=key)))
    return out


def token_land():
    # an FS Token lands: a heavy gold coin ringing down, glock A5 D6, a shake of bells
    cs = pick('coin_drop', .6, 3, mode='main', tune_it=True)
    out = []
    for i in range(3):
        seg, key = cs[i % len(cs)]
        out.append((mix([(seg, 0, 0), (gr(gchime(['A5', 'D6'], .03, .7, .26, seed=i)), .01, -1), (shake(.3, 4, seed=760 + i), 0, -7)], .72),
                    dict(src=key)))
    return out


def midnight_land():
    # an XFS Token lands (black iron, spikes, a chain): the chain clanking, a low dark B minor bell, a thud
    cr = pick('chain_rattle', .6, 3, mode='main', lpf=6000)
    out = []
    for i in range(3):
        seg, key = cr[i % len(cr)]
        b = gr(X.church(hz('B2'), 1.0, tau=.5, seed=i) + .5 * X.church(hz('F#3'), 1.0, tau=.45, seed=i + 1), seed=i, drive=2.2)
        out.append((mix([(seg, 0, 0), (b, .01, -2), (thump(110, 50, .5, tau=.15, glide=.05), 0, -5)], 1.02), dict(src=key)))
    return out


def bonus_trigger():
    # a bonus triggered: the whip, three fuzz chugs ringing out on D, church bells D4 A4 F#5, the sleigh bells going
    wh = pick('whip', .3, 3, mode='main')
    out = []
    for i in range(3):
        riff = X.chugs(hz('D2'), [0, .16, .32], last_dur=1.1, seed=400 + 10 * i)
        b = gr(bells(['D4', 'A4', 'F#5'], 1.15, tau=.6, seed=410 + i), seed=i, drive=1.5)
        out.append((mix([(wh[i % len(wh)][0], 0, -4), (riff, .02, 0), (b, .34, -3), (shake(1.2, 14, seed=420 + i), 0, -7)], 1.5),
                    dict(src=wh[i % len(wh)][1])))
    return out


def bonus_end():
    # SANTA'S STASH summary: the bar piano walking down A5 F#5 D5 A4 onto a low D bell, the bells shaken out
    pn = gr(X.gliss(['A5', 'F#5', 'D5', 'A4'], .1, 1.3, voice=X.piano, tau=.55), seed=19)
    return [(mix([(pn, 0, 0), (X.church(hz('D3'), 1.3, tau=.6, seed=191), .3, -7), (shake(.8, 8, seed=192), 0, -10)], 1.58), dict(src='synth'))]


# ---- jackpots (the "?" coin, the wheel's ticks per level D5 F#5 A5 D6, the stop, the fanfares)
JP_NOTE = {'mini': 'D5', 'minor': 'F#5', 'major': 'A5', 'grand': 'D6'}


def jp_drop():
    (c, key), = pick('coin_drop', .5, 1, mode='main', tune_it=True)
    fall = np.zeros(int(.5 * SR))
    for j, n in enumerate(['B6', 'A6', 'F#6', 'D6']):
        X.put(fall, X.glock(hz(n), .3, tau=.08, seed=j), .02 + j * .055, .6)
    ch = gr(gchime(['D5', 'A5', 'D6'], .03, .8, .3, seed=7), seed=7)
    return [(mix([(c, 0, -2), (fall, .02, -4), (ch, .25, 0), (shake(.6, 7, seed=800), .2, -8)], 1.1), dict(src=key))]


def jp_tick(level):
    n = JP_NOTE[level]
    x = gr(add(X.glock(hz(n), .3, tau=.09, seed=1), .3 * X.glock(hz(n) * 2, .2, tau=.04, seed=2)), seed=3, drive=1.5)
    return [(mix([(x, 0, 0), (shake(.08, 1, seed=810), 0, -10)], .31), dict(src='synth'))]


def jp_land():
    (w, key), = pick('whip', .3, 1, mode='main')
    b = gr(bells(['D4', 'A4'], 1.3, tau=.55, seed=820), seed=8, drive=1.5)
    sp = np.zeros(int(.5 * SR))
    for j, n in enumerate(['D6', 'F#6', 'A6', 'D7']):
        X.put(sp, X.glock(hz(n), .35, tau=.1, seed=10 + j), .04 + j * .04, .5)
    return [(mix([(w, 0, -5), (b, .01, 0), (sp, 0, -8), (shake(.9, 9, seed=821), 0, -8)], 1.3), dict(src=key))]


JP_WIN = {   # level: (glock arpeggio, chugs at, last chord rings s, church bells, length s, arpeggio repeats)
    'mini': (['D5', 'F#5', 'A5'], None, None, ['D4', 'A4'], 1.9, 1),
    'minor': (['D5', 'F#5', 'A5', 'D6'], [0], .9, ['D4', 'A4'], 2.3, 1),
    'major': (['A4', 'D5', 'F#5', 'A5', 'D6'], [0, .16, .32], 1.6, ['D4', 'A4', 'D5'], 3.0, 2),
    'grand': (['D5', 'E5', 'F#5', 'A5', 'B5', 'D6', 'F#6', 'A6'], [0, .16, .32, .48, .64], 2.4, ['D3', 'D4', 'A4', 'D5'], 4.0, 3),
}


def jp_win(level):
    arp, chug, ring, chord, dur, reps = JP_WIN[level]
    L = []
    for k in range(reps):
        L.append((gr(gchime(arp, .07, .9, .3, seed=20 + k), seed=k), .05 + k * .55, -1))
    L.append((gr(bells(chord, dur - .3, tau=.8, seed=830), seed=9, drive=1.6), .05 + (reps - 1) * .55, -4))
    L.append((shake(dur - .6, int((dur - .6) * 10), seed=840), 0, -7))
    if chug is not None:
        L.append((X.chugs(hz('D2'), chug, last_dur=ring, seed=850, drive=10 + reps), 0, -1))
    else:
        L.append((gr(X.gliss(['D4', 'F#4', 'A4'], .02, 1.2, voice=X.piano, tau=.5), seed=1), .02, -4))
    if level in ('major', 'grand'):
        (w, _), = pick('whip', .3, 1, mode='main')
        L.append((w, 0, -6))
    return [(mix(L, dur), dict(src='synth'))]


# ---- the SMUKIEZ ident (runIntro: the swash, the hit, the shimmer, out; the letters landing)
# ---- Santa's Sacks (2026-12-13: the jackpot bar is four sacks Santa flips coins into, docs/santa_sacks_DESIGN.md)
def sack_toss():
    # Santa's flick: a coin pinged off his thumb, a quick swish of air as it leaves, a speck of glock A6
    cs = pick('coin_flick', .42, 3, mode='main', tune_it=True)
    out = []
    for i in range(3):
        seg, key = cs[i % len(cs)]
        w = whoosh(.3, 500, 2600, peak=.6, q=.9, lp=4500, seed=900 + i)
        g = gr(X.glock(hz('A6'), .25, tau=.07, seed=i), seed=i, drive=1.3)
        out.append((mix([(seg, 0, 0), (pan(w, .25, -.25), .01, -7), (g, .004, -9)], .48), dict(src=key)))
    return out


def sack_coin():
    # the coin lands in a sack: a muffled clink into cloth and coins, the sack's soft thump, one small glock D5
    # (the game rates it up by sack - D E F# A - SACK_RATE in index.html)
    cs = pick('coin_sack', .38, 3, mode='main', lpf=6000)
    out = []
    for i in range(3):
        seg, key = cs[i % len(cs)]
        g = gr(X.glock(hz('D5'), .3, tau=.09, seed=20 + i), seed=i, drive=1.4)
        out.append((mix([(seg, 0, 0), (thump(150, 70, .18, tau=.05), 0, -6), (g, .006, -5)], .42), dict(src=key)))
    return out


def sack_swell():
    # a sack steps up a look: cloth and rope stretching round the coins, two glock notes stepping up A5 D6, bells
    ss = pick('sack_stretch', .7, 2, mode='main', lpf=5000)
    out = []
    for i in range(2):
        seg, key = ss[i % len(ss)]
        out.append((mix([(seg, 0, 0), (gr(gchime(['A5', 'D6'], .09, .5, .18, seed=30 + i), seed=i), .12, -3),
                         (shake(.35, 4, seed=910 + i, fall=False), .05, -9)], .8), dict(src=key)))
    return out


def sack_stuff():
    # the top-up before a sack bursts: one armful of coins dumped into it (the game plays one per armful, each a
    # little higher), a low thump under it, the bells building
    cs = pick('coins_stuff', .75, 2, mode='each', ideal=.55, min_s=.3)
    out = []
    for i in range(2):
        seg, key = cs[i % len(cs)]
        out.append((mix([(seg, 0, 0), (thump(140, 60, .22, tau=.07), 0, -5), (shake(.45, 6, seed=920 + i, fall=False), .02, -7)], .8),
                    dict(src=key)))
    return out


def intro_whoosh():
    out = []
    wins = [(.42, .3), (.46, .4), (.34, .24)]
    cs = around_peak('sleigh_pass', .46, .4, 3)
    for i in range(3):
        c = cs[i % len(cs)]
        pre, post = wins[i]
        pk = int(c['pk'] * SR)
        seg = tail_fade(fade_in(c['seg'][max(0, pk - int(pre * SR)):pk + int(post * SR)], .18), .12)
        m = seg.mean(1)
        out.append((mix([(pan(m, -.6, .6), 0, 0)], len(m) / SR), dict(src=c['key'], at=round(c['at'], 3))))
    return out


def intro_hit():
    # the wordmark landing: a sack of toys thumped down, a low D boom, a church-bell D chord and the sleigh bells ringing
    # off, all decaying to zero by ~2.6 s
    sk = pick('sack_drop', .3, 2, mode='main', lpf=4000)
    out = []
    for i in range(2):
        boom = thump(hz('D2') * 2, hz('D2'), 2.6, tau=.55, glide=.06, att=.004)
        ch = gr(bells(['D4', 'A4', 'D5', 'F#5'] if i == 0 else ['D4', 'F#4', 'A4', 'D5'], 2.6, tau=.8, seed=230 + i), seed=i, drive=1.4)
        out.append((mix([(sk[i % len(sk)][0], 0, -2), (boom, .004, -3), (ch, .006, -2), (shake(2.0, 18, seed=235 + i), .01, -9)], 2.62),
                    dict(src=sk[i % len(sk)][1])))
    return out


def intro_shimmer():
    out = []
    seqs = [['A5', 'B5', 'D6', 'E6', 'F#6', 'A6', 'B6', 'D7'], ['B5', 'D6', 'E6', 'F#6', 'A6', 'B6', 'D7', 'E7'],
            ['A5', 'D6', 'E6', 'F#6', 'A6', 'D7', 'E7', 'F#7']]
    for i, notes in enumerate(seqs):
        rng = np.random.default_rng(240 + i)
        sp = X.stereo(1.35)
        for j, n in enumerate(notes):
            X.put(sp, X.glock(hz(n), .5, tau=.17, seed=j + 9 * i) * .85 ** (j * .5), .02 + j * .085 + rng.uniform(-.01, .01), 1, -.6 + 1.2 * j / (len(notes) - 1))
        out.append((mix([(gr(sp, seed=i, drive=1.3), 0, 0), (X.sleigh(.9, 8, seed=245 + i, swell=lambda u: 1 - .6 * u, tau=(.03, .06)), .05, -6)], 1.25),
                    dict(src='synth')))
    return out


def intro_out():
    out = []
    for i, notes in enumerate([['D5', 'A5', 'D6'], ['A4', 'D5', 'F#5', 'A5']]):
        ch = rev(bells(notes, .9, tau=.35, seed=250 + i)[:int(.86 * SR)])
        jg = rev(shake(.6, 6, seed=255 + i))
        w = whoosh(.86, 300, 1800, peak=.93, q=.8, lp=3500, seed=25 + i)
        out.append((mix([(gr(ch, seed=i), 0, 0), (pan(w, .3 * (1 - 2 * i), -.3 * (1 - 2 * i)), 0, -4), (jg, .86 - len(jg) / SR, -9)], .9),
                    dict(src='synth')))
    return out


def land_brick():
    # each SMUKIEZ letter landing (rated .82 - 1.17), and the board dropping in: a boot stamping on the porch, a low D,
    # a tiny jingle
    return land2('boot_heel', .3, 3, lpf=4500, min_s=.06,
                 body=lambda i: X.church(hz('D3'), .32, tau=.09, seed=i) + .6 * thump(140, 70, .32, tau=.07, glide=.03), body_rel=-4,
                 extra=lambda i: [(X.jingle(np.random.default_rng(260 + i), n_bells=3, tau=(.03, .05)), .005, -12)])


# stem -> (builder, target LUFS (the shipped file's, measured 2026-12-11), fade-out s, purpose)
SETS = {f'sfx_win_{s}': (lambda s=s: win_sym(s), -26, .07, WIN[s]['purpose']) for s in WIN}
SETS.update({
    # the win presentation
    'sfx_line': (line, -27, .08, 'Shared cluster note under each symbol (rated up the scale): a fuzz guitar D, a jingle, a faint glock D5'),
    'sfx_ice_mult': (ice_mult, -24.5, .06, 'A real win ringing (rated by value from D5): a bauble tap, glock D5 + octave, a jingle'),
    'sfx_mult_double': (mult_double, -28, .03, 'Cell multiplier doubles: a tiny dirty blip up and a tiny bell (many overlap)'),
    'sfx_glint': (glint, -28, .08, 'One ting per lit symbol, tuned so GLINT_SCALE x .92 lands on D6 E6 F#6 G6 A6 B6: glass + glock + a bauble tap'),
    'sfx_sparkle': (sparkle, -27, .06, 'Glitter: little sleigh bells and glass plinks in D pentatonic'),
    'sfx_shine': (shine, -26, .06, 'A shine across a symbol: an airy sweep, two glock tings and a jingle'),
    'sfx_glow_pulse': (glow_pulse, -27, .08, 'A symbol lighting up / LAST CHANCE: sleigh bells swelling in, a dirty warm D pad, embers'),
    'sfx_win_text': (win_text, -25, .07, 'The win figure popping up: a cracker snap, a slide whistle D5-A5, glock D6, a jingle'),
    'sfx_count_tick': (count_tick, -28.5, .01, 'The win figure counting: one tiny bell tick'),
    'sfx_count_end': (count_end, -25, .08, 'The figure lands: a sack of coins thumped down, church bells A4/D5, a shake of bells'),
    'sfx_mult_slam': (mult_slam, -23.5, .04, 'x<N> slamming onto the figure: a whip crack, a boot stamp, a low D boom'),
    'sfx_count_whoosh': (count_whoosh, -26, .06, 'The figure climbing after the slam: a bar-piano glissando up D pentatonic, wind, bells building'),
    'sfx_float_away': (float_away, -27, .08, 'The figure floating into the bar: falling wind, a quiet drooping slide whistle, three glock notes down'),
    'sfx_medium_win': (medium_win, -24, .2, 'Win screen mark ring (rated 1/1.22/1.5): a charity hand bell ding-ding, sleigh bells, a dirty D major glow'),
    'sfx_trophy': (trophy, -25, .2, 'TOTAL WIN arrival: a fuzz D power chord ringing and feeding back, church bells D4/A4, sleigh bells'),
    'sfx_coins_rain': (coins_rain, -25, .25, 'TOTAL WIN arrival: gold coins pouring out of the sack, sleigh bells, glints'),
    'sfx_money_tick': (money_tick, -24, 0, 'Counter ticker loop: little coin-and-bell clinks, a jingle every 10th (seamless 2.7 s)'),
    # the board
    'sfx_reels': (reels, -31, 0, 'Reveal loop under the falling reels: sleigh runners on snow, harness bells trotting, a low D3/A3 hum (seamless 0.68 s)'),
    'sfx_reel_stop': (reel_stop, -25, .03, 'A column landing: a reindeer hoof stamping, a low body'),
    'sfx_cascade': (cascade, -28, .08, 'A tumble refill falling: soot rushing down the chimney, an A4-D4 glide, bells'),
    'sfx_snow_whoosh': (snow_whoosh, -25, .05, 'A tumble refill / the snow transition: wet snow sliding off the roof, air and powder'),
    'sfx_pop': (pop, -25, .06, 'A symbol popping off / the bonus intro count landing: a cork pop, a puff, a jingle'),
    'sfx_break': (sym_break, -22, .06, 'A winning symbol breaking away: a glass bauble cracking apart, a knock'),
    'sfx_ice_break': (ice_break, -21.5, .06, 'The glass transition shattering (6 takes): a bauble bursting, ice splitting, shards tinkling off'),
    'sfx_thunder': (thunder, -23.5, .15, 'NOG BOMB storm / big landings: a whip crack splitting the sky, the rumble rolling off, bells rattling'),
    'sfx_land_snow': (land_snow, -29.5, .02, 'L5 10 (snow cap) lands, and every column: a boot into snow, a soft body'),
    'sfx_land_wood': (lambda: land2('wood_knock', .12, 3, lpf=6000, mode='each'), -31, .02, 'L2 K (doodle) lands: a knuckle on a wooden toy block'),
    'sfx_land_glass': (lambda: land2('bottle_set', .22, 3, lpf=6000), -29, .03, 'H2 Hooch, L4 J (ice) and the Bong land: a heavy glass bottle set down'),
    'sfx_land_cloth': (lambda: land2('stocking', .14, 3, lpf=4000), -31.5, .02, 'L3 Q (green fur) lands: a stuffed stocking flopping down'),
    'sfx_land_metal': (lambda: land2('lighter_shut', .25, 3, lpf=7000, mode='each'), -26, .03, 'The Lighter lands: its chrome lid snapping shut'),
    'sfx_land_card': (lambda: land2('paper_drop', .2, 2, lpf=6000), -26, .03, 'Crackers land: a paper cracker tossed on the table'),
    'sfx_land_soft': (lambda: land2('mug_set', .14, 3, lpf=5000), -25.5, .02, 'H4 Spiked Nog lands: a full ceramic mug thunked down'),
    'sfx_land_can': (lambda: land2('jar_set', .3, 3, lpf=6000), -25, .03, 'H3 Stash Jar lands: a heavy glass jar set down, its lid rattling'),
    'sfx_land_chain': (land_chain, -27, .06, 'H1 Brutus lands: a hoof down and his collar chain clanking'),
    'sfx_land_coin': (lambda: land2('coin_drop', .38, 2, lpf=7000, tune_it=True, min_s=.15), -26, .05, 'L1 A (gold foil) lands: a gold coin ringing on the table'),
    'sfx_land_baggie': (lambda: land2('baggie', .23, 3, lpf=6000), -27, .03, 'A little zip baggie tossed down (loaded, no symbol plays it now)'),
    # the HUD
    'sfx_spin': (lambda: spin2(), -27, .08, 'Spin: a whip snapping, the sleigh bells shaken off, air, a soft D4-A4 rise'),
    'sfx_skip': (skip, -28, .05, 'Skip: a record scratch'),
    'sfx_bet': (bet, -26, .03, 'Bet +/- and (at half speed) each reel landing: a knuckle on a wooden block, a tiny bell'),
    'sfx_toggle': (toggle, -26, .04, 'Rapid / sound switches: a tin lid popping shut and a tiny E6 bell'),
    'sfx_ui_click': (ui_click, -27, .01, 'Any button: Santa\'s chrome lighter lid clacking shut'),
    'sfx_ui_hover': (ui_hover, -30.5, .005, 'Pointer arriving on a button: a faint tiny bell'),
    'sfx_slider_tick': (slider_tick, -28.5, .008, 'Volume bar notch: a tiny bell tick'),
    'sfx_swish_in': (lambda: swish2(True, [.38, .46]), -27, .04, 'Under every menu opening: a rising whoosh, bells building'),
    'sfx_swish_out': (lambda: swish2(False, [.5, .44]), -27, .05, 'Under every menu closing: a falling whoosh, bells dying away'),
    'sfx_menu_open': (lambda: menu2(True), -26, .06, 'Menu opens: a jingle bell flicked, glock A5-D6 up'),
    'sfx_menu_close': (lambda: menu2(False), -27, .07, 'Menu closes: a jingle bell flicked, glock D6-A5 down'),
    'sfx_auto_start': (lambda: auto2(True), -25, .06, 'Autoplay on: two hooves trotting off, glock D5-A5, a jingle'),
    'sfx_auto_stop': (lambda: auto2(False), -25, .06, 'Autoplay off: Brutus snorting to a stop, glock A5-D5'),
    'sfx_hover_loop': (hover_loop, -26, 0, 'Bonus button hover: a fireplace - low roar, embers, a faint bell shimmer (seamless 4 s)'),
    'sfx_buy_confirm': (buy_confirm, -24, .1, 'Bonus bought: a cork pulled, a fuzz D chord, glock D F# A D up, bells'),
    'sfx_fs_tick': (fs_tick, -26.5, .02, 'Free spins counter turning over: a jingle bell flicked, glock A5/B5'),
    # features
    'sfx_zippo_flick': (zippo_flick, -22, .07, 'The Lighter lands / opens: lid clicked open, wheel struck, flame catching'),
    'sfx_zippo_burn': (zippo_burn, -21, .08, 'The Lighter\'s 3x3 burn: liquor on the fire going up with a whoomp, crackling'),
    'sfx_burn_clear': (burn_clear, -24, .06, 'Symbols burning away: a fire crackling and a soft poof'),
    'sfx_scratch': (scratch, -24, .05, 'A Cracker being pulled: three quick rips of paper (~0.6 s)'),
    'sfx_scratch_reveal': (scratch_reveal, -24, .08, 'The Cracker going off: its bang, the prize tumbling out in glock notes, a jingle'),
    'sfx_gold_scratch': (gold_scratch, -24, .08, 'A Gold Cracker: gold foil crumpling, a rip, a gold glock shimmer over a church bell D5'),
    'sfx_pump_roll': (pump_roll, -24, .06, 'The Bong landing at the foot of its column: glass set down, the lighter at the bowl, the bowl crackling up'),
    'sfx_bong_rip': (bong_rip, -21.5, .1, 'The Bong being hit: water bubbling hard under a long draw, the chamber rumbling'),
    'sfx_bong_out': (bong_out, -24, .1, 'The hit let out: a long breath of smoke (air only), the water settling'),
    'sfx_pump_regular': (lambda: grade('regular'), -25, .07, 'Bong grade TOKE (x2/x4): glock A4 D5, a palm-muted D, a jingle'),
    'sfx_pump_plus': (lambda: grade('plus'), -24.5, .07, 'Bong grade RIP (x8/x16): two fuzz chugs, glock D5 F#5 A5, bells'),
    'sfx_pump_premium': (lambda: grade('premium'), -24, .08, 'Bong grade CLOUD (x32/x64): a ringing fuzz D chord, glock D F# A D, a low church bell'),
    'sfx_pump_fulltank': (lambda: grade('fulltank'), -23, .08, 'Bong HOT BOX: a whip, three fuzz chugs ringing out, church bells D4 A4 D5, glock, sleigh bells'),
    'sfx_drop_land': (drop_land, -24, .04, 'An Ornament lands: a glass bauble ting in key + a glass note'),
    'sfx_drop_collect': (drop_collect, -24, .05, 'Ornaments collected: swept up into Santa\'s sack, a rising whoosh and bells, the sack thumping'),
    'sfx_gauge_refill': (gauge_refill, -24, .06, 'Stash meter back to 3: three jingles stepping up D5 F#5 A5'),
    'sfx_gauge_tick': (gauge_tick, -25.5, .04, 'Stash meter loses a bar / LAST CHANCE heartbeat: a boot stamp, a low dark A3 bell'),
    'sfx_token_land': (token_land, -24, .07, 'An FS Token lands: a heavy gold coin ringing down, glock A5 D6, bells'),
    'sfx_midnight_land': (midnight_land, -25, .08, 'An XFS Token lands: its chain clanking, a low dark B minor church bell, a thud'),
    'sfx_bonus_trigger': (bonus_trigger, -22, .08, 'A bonus triggered: a whip, three fuzz chugs ringing on D, church bells, sleigh bells'),
    'sfx_bonus_end': (bonus_end, -24, .1, 'SANTA\'S STASH summary: the bar piano walking down onto a low D bell, the bells shaken out'),
    # jackpots
    'sfx_jp_drop': (jp_drop, -20, .1, 'Jackpot "?" coin dropping: a gold coin, glock notes tumbling, a chime D5 A5 D6, bells'),
    'sfx_jp_land': (jp_land, -19, .15, 'Jackpot wheel stopping: a whip, church bells D4/A4, a glock sparkle, bells'),
    **{f'sfx_jp_tick_{lv}': ((lambda lv=lv: jp_tick(lv)), -24, .03, f'Jackpot wheel passing {lv.upper()}: one dirty glock {n} and a jingle') for lv, n in JP_NOTE.items()},
    'sfx_jp_win_mini': (lambda: jp_win('mini'), -18, .2, 'MINI jackpot: glock arpeggio, church bells, bar-piano chord, sleigh bells'),
    'sfx_jp_win_minor': (lambda: jp_win('minor'), -18, .2, 'MINOR jackpot: glock arpeggio, a fuzz D chord, church bells, sleigh bells'),
    'sfx_jp_win_major': (lambda: jp_win('major'), -18, .25, 'MAJOR jackpot: a whip, a fuzz riff, two glock runs, church bells, sleigh bells'),
    'sfx_jp_win_grand': (lambda: jp_win('grand'), -17, .3, 'GRAND jackpot: a whip, five fuzz chugs ringing out, three glock runs, church bells, sleigh bells'),
    # Santa's Sacks
    'sfx_sack_toss': (sack_toss, -27, .05, "Santa flips a coin at the sacks: the coin pinged off his thumb, a swish of air, a speck of glock"),
    'sfx_sack_coin': (sack_coin, -27, .05, 'A coin lands in a sack: a muffled clink into cloth and coins, a soft thump, glock D5 (rated up by sack)'),
    'sfx_sack_swell': (sack_swell, -25, .08, 'A sack fills a step: cloth and rope stretching, glock A5 D6 stepping up, bells'),
    'sfx_sack_stuff': (sack_stuff, -23, .08, 'The top-up before a sack bursts: an armful of coins dumped in, a low thump, bells building'),
    # the SMUKIEZ ident
    'sfx_intro_whoosh': (intro_whoosh, -24, .1, 'Ident: a sleigh rushing past with its bells, panned left to right'),
    'sfx_intro_hit': (intro_hit, -22.5, .25, 'Ident: the wordmark landing - a sack thumped down, a low D boom, church bells, sleigh bells ringing off'),
    'sfx_intro_shimmer': (intro_shimmer, -26, .1, 'Ident: a dirty glock run in D pentatonic over the letters, little bells'),
    'sfx_intro_out': (intro_out, -25, .05, 'Ident: reversed church bells and bells swelling with a rising whoosh, out to the game'),
    'sfx_land_brick': (land_brick, -24, .03, 'Ident letters landing / the board dropping in: a boot on the porch, a low D, a tiny jingle'),
})


def spin2():
    # every spin's start: the whip snapping (soft), the sleigh bells shaken as it sets off, air, a soft D4-A4 rise
    (w, key), = pick('whip', .25, 1, mode='main')
    jg = X.sleigh(.6, 8, seed=31, swell=lambda u: .5 + .5 * np.sin(np.pi * min(1.0, u * 1.2)))
    air = whoosh(.85, 300, 900, peak=.4, q=.9, lp=2000, seed=31)
    sw = ends(S.sweep(hz('D4'), hz('A4'), .7, att=.08, tau=.5), .1)
    return [(mix([(w, 0, -5), (jg, .03, -1), (air, .02, -8), (gr(sw), .06, -11)], .92), dict(src=key))]


SINGLES = {'sfx_spin', 'sfx_bet', 'sfx_reels', 'sfx_skip', 'sfx_line', 'sfx_bonus_end', 'sfx_money_tick', 'sfx_medium_win',
           'sfx_trophy', 'sfx_coins_rain', 'sfx_pop', 'sfx_win_text', 'sfx_hover_loop', 'sfx_auto_start',
           'sfx_auto_stop', 'sfx_menu_open', 'sfx_menu_close', 'sfx_toggle'}
LOOPS = {'sfx_reels', 'sfx_money_tick', 'sfx_hover_loop'}


def main():
    os.makedirs(BUILD, exist_ok=True)
    rp = os.path.join(BUILD, 'report.json')
    rep = json.load(open(rp)) if os.path.exists(rp) else {}
    want = sys.argv[1:]
    for stem, (fn, tgt, fout, purpose) in SETS.items():
        if want and stem not in want:
            continue
        res = fn()
        files = []
        if stem in SINGLES and len(res) != 1:
            raise SystemExit(f'{stem}: a single file, but {len(res)} takes')
        for i, (x, info) in enumerate(res, 1):
            y = master_loop(x, SR, tgt) if stem in LOOPS else A.master(x, SR, tgt, ceil_db=-6.5, fout=fout)
            p = os.path.join(BUILD, f'{stem}.wav' if stem in SINGLES else f'{stem}_{i}.wav')
            A.write_wav(p, y)
            m = A.measure(A.read_wav(p)[0])
            src = info.get('src')
            src = [src] if isinstance(src, str) else (src or [])
            sp = [REP[k]['speech'] for k in src if k in REP]
            m['speech'] = round(max(sp), 3) if sp else 0.0      # speech score of the generated source takes (synth: 0)
            files.append(dict(file=os.path.basename(p), **m, info=info))
            print(f"{stem}_{i:<2d} {m['seconds']:5.2f}s  {m['lufs']:6.1f} LUFS  pk {m['peak_db']:6.1f}  tail {m['tail_floor_db']:6.1f}  "
                  f"cen {m['centroid_hz']:5d}  hf {m['hf_floor_db']:6.1f}  sp {m['speech']:.3f}  {info}", flush=True)
        rep[stem] = dict(target=tgt, purpose=purpose, files=files, replaces_original=True, loop=stem in LOOPS)
    json.dump(rep, open(rp, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
