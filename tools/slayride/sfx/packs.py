"""The rework's new cues, shipped as packs: one mono file per pack with every take end to end (60 ms apart), and a cue sheet
written into frontend/soundworld.js between its CUES markers. One request and one decode for a whole family of small
sounds, and mono foley halves what they hold in memory (the page pans them).

  python packs.py [cue ...]         build and measure: art/slayride/sfx_raw/build/<cue>_<n>.wav, build/packs.json
  python packs.py --ship [cue ...]  the same, then every pack and the worlds' air into frontend/assets/sound + soundworld.js

CUES: name -> dict(pack, group, game = LUFS wanted in the game with the effects bar at 100, takes = [function -> signal],
wob = pitch spread, most = copies at once, what). A take is cut from the cleaned generated takes at the moments seen on the
review sheets (review.py), layered with the synth voices and mastered; the level that puts it at `game` is worked out here."""
import json, os, re, subprocess, sys
import numpy as np
import soundfile as sf
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import xmas as X
import build as B
import rework as R
import worldair as W
from audio import SR, hz

OUT = os.path.join(A.RAW, 'build')
FILE, CEIL = -23.0, -5.0
CUES = {}


# ------------------------------------------------------------------ cutting
def env(x, w=.004):
    return A.envelope_db(x if x.ndim == 2 else x[:, None], SR, w)


def hit(key, near, d, back=.25, fade=.35, rise=12):
    """From just before the attack of the loudest moment within `back` s of `near`, d s long, faded over its last part"""
    x = B.clean(key); a, b = max(0, int((near - back) * SR)), min(len(x), int((near + back) * SR))
    e = env(x); pk = a + int(np.argmax(e[a:b])); i = pk
    while i > 0 and e[i] > e[pk] - rise and pk - i < int(.12 * SR):
        i -= 1
    i = max(0, i - int(.003 * SR))
    return tail(x[i:i + int(d * SR)].copy(), fade * d)


def cut(key, a, d, fin=.01, fout=.15):
    x = B.clean(key)[int(a * SR):int((a + d) * SR)].copy()
    n = min(len(x) // 2, int(fin * SR)); x[:n] *= (.5 - .5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    return tail(x, fout)


def tail(x, t):
    n = min(len(x) - 1, max(2, int(t * SR))); x[-n:] *= (.5 + .5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    return x


def swell(x, p=1.6, lo=.08):
    """Grows from almost nothing to full at its end (a build)"""
    u = np.linspace(0, 1, len(x)); return x * (lo + (1 - lo) * u ** p)[:, None]


def die(x, p=1.4):
    u = np.linspace(0, 1, len(x)); return x * ((1 - u) ** p)[:, None]


def flat(x, w=.12, amount=.7):
    """Levels out a texture's own ups and downs, so a build is shaped by its swell alone"""
    e = 10 ** (env(x, w) / 20); return x * ((e.max() / np.maximum(e, e.max() * .05)) ** amount)[:, None]


def clear(x, up=6.0, down=-4.0):
    """Opens a boomy hit: the 220 Hz box down, the crack of the material (2.6 kHz) up"""
    return R.eq(R.eq(x, 220, down, .8), 2600, up, .6)


mix = B.mix
IRON = [311, 786, 1322, 2087, 3240, 4710]          # a big plate's partials: none of them a whole multiple of another
def iron(d, seed):
    return R.tone([f * (1 + .02 * (seed % 3)) for f in IRON], d, .55, seed=seed, gains=[.7, 1, .9, .8, .6, .45])


def low(f0, f1, d, tau=.16):
    return X.thump(f0, f1, d, tau=tau, glide=.05)


def cue(name, pack, group, game, what, takes, wob=.04, most=3, fout=.05, kb=None):
    CUES[name] = dict(pack=pack, group=group, game=game, what=what, takes=takes, wob=wob, most=most, fout=fout)


# ------------------------------------------------------------------ the transition kits: build -> hit -> settle, and the way out
# SNOWED IN: ice creeping over the board, slamming solid, ticking as it sets; the way out is icicles letting go
cue('tr_snowed_build', 'tr_snowed', 'world', -29, 'Ice creeping across the frame, denser and closer, a gust rising under it (1.3 s, full at its end)', [
    lambda: mix([(swell(flat(cut('ice_creep_3', 8.3, 1.3)), 1.3), 0, 0), (swell(cut('blizzard_3', 3.2, 1.3), 1.8), 0, -5)]),
    lambda: mix([(swell(flat(cut('ice_creep_1', 9.9, 1.3)), 1.3), 0, 0), (swell(cut('blizzard_3', 3.6, 1.3), 1.8), 0, -5)])], most=1)
cue('tr_snowed_hit', 'tr_snowed', 'world', -24.5, 'The ice slamming solid and cracking once', [
    lambda: mix([(clear(hit('ice_slam_2', 2.4, 1.2)), 0, 0), (low(95, 37, .5), .004, -7), (hit('icicles_2', .15, .6), .012, -4)]),
    lambda: mix([(clear(hit('ice_slam_3', .15, 1.1)), 0, 0), (low(95, 37, .5), .004, -7), (hit('icicles_1', 4.4, .6), .012, -4)]),
    lambda: mix([(clear(hit('ice_slam_1', 1.7, 1.2)), 0, 0), (low(95, 37, .5), .004, -7), (hit('icicles_1', 6.1, .6), .012, -4)])], most=1)
cue('tr_snowed_settle', 'tr_snowed', 'world', -33, 'The ice setting: last ticks and splits, powder sifting down', [
    lambda: mix([(die(flat(cut('ice_creep_2', 1.0, 1.5)), 1.1), 0, 0), (die(cut('snow_slide_3', 5.0, 1.4)), 0, -7)]),
    lambda: mix([(die(flat(cut('ice_creep_2', 4.4, 1.5)), 1.1), 0, 0), (die(cut('snow_slide_1', 3.2, 1.4)), 0, -7)])], most=1)
cue('tr_snowed_exit', 'tr_snowed', 'world', -27, 'The ice letting go: icicles snapping off one after another', [
    lambda: mix([(hit('icicles_2', 2.9, .8), 0, 0), (hit('icicles_1', 8.0, .7), .24, -2), (hit('icicles_1', 9.3, .8), .5, -4), (cut('snow_slide_2', 3.6, 1.2), .1, -9)]),
    lambda: mix([(hit('icicles_1', 2.9, .8), 0, 0), (hit('icicles_2', 5.0, .7), .2, -2), (hit('icicles_2', 6.9, .8), .46, -4), (cut('snow_slide_1', 4.2, 1.2), .1, -9)])], most=1)
# the fast snow burial (any world to any other): in the yard's pack, it is needed from the start
cue('tr_snow_build', 'yard', 'world', -30, 'Snow coming in fast from everywhere (.8 s, full at its end)', [
    lambda: mix([(swell(flat(cut('snow_slide_3', .3, .8)), 1.5), 0, 0), (swell(cut('blizzard_3', 4.4, .8), 1.6), 0, -4)]),
    lambda: mix([(swell(flat(cut('snow_slide_1', 1.2, .8)), 1.5), 0, 0), (swell(cut('blizzard_1', 5.6, .8), 1.6), 0, -4)])], most=1)
cue('tr_snow_hit', 'yard', 'world', -26, 'The screen buried: one huge soft whump', [
    lambda: mix([(B.dark(hit('snow_bury_2', 1.65, .95), 3800), 0, 0), (low(80, 34, .5, .2), .006, -7)]),
    lambda: mix([(B.dark(hit('snow_bury_1', 1.6, .95), 3800), 0, 0), (low(80, 34, .5, .2), .006, -7)])], most=1)
cue('tr_snow_exit', 'yard', 'world', -31, 'The snow sliding off again, the last clumps falling', [
    lambda: die(cut('snow_slide_1', 4.3, 1.5, fout=.4), .6), lambda: die(cut('snow_slide_3', 4.3, 1.6, fout=.4), .6)], most=1)
# NAUGHTY LIST: chains whipping round the frame, iron slamming, candles catching; the way out drops the chains
cue('tr_naughty_build', 'tr_naughty', 'world', -28, 'Chains whipping through iron, faster and closer (1.1 s, full at its end)', [
    lambda: swell(flat(cut('chain_whip_1', 4.0, 1.1)), 1.4), lambda: swell(flat(cut('chain_whip_3', 1.0, 1.1), amount=.35), 1.4)], most=1)
cue('tr_naughty_hit', 'tr_naughty', 'world', -24, 'The iron slamming home, a church bell far down and a fuzz D under it', [
    lambda: mix([(clear(hit('iron_slam_3', .45, 1.3), 9, -6), 0, 0), (iron(1.3, 3), .002, -5), (B.gr(X.church(hz('D3'), 1.3, tau=.7, bright=.4, seed=3), drive=2), .004, -8), (X.power(hz('D2'), 1.0, seed=3, drive=8), .004, -9)]),
    lambda: mix([(clear(hit('iron_slam_2', .85, 1.3), 9, -6), 0, 0), (iron(1.3, 4), .002, -5), (B.gr(X.church(hz('D3'), 1.3, tau=.7, bright=.4, seed=4), drive=2), .004, -8), (X.power(hz('D2'), 1.0, seed=4, drive=8), .004, -9)]),
    lambda: mix([(clear(hit('iron_slam_1', 1.25, 1.3), 9, -6), 0, 0), (iron(1.3, 5), .002, -5), (B.gr(X.church(hz('D3'), 1.3, tau=.7, bright=.4, seed=5), drive=2), .004, -8), (X.power(hz('D2'), 1.0, seed=5, drive=8), .004, -9)])], most=1, wob=.01)
cue('tr_naughty_settle', 'tr_naughty', 'world', -33, 'The chains swinging to rest', [
    lambda: die(clear(cut('chain_sway_1', 6.8, 1.7, fout=.5)), .7), lambda: die(clear(cut('chain_sway_1', 1.0, 1.7, fout=.5)), .9)], most=1)
cue('tr_naughty_candles', 'tr_naughty', 'world', -33, 'Candles catching, one after another (four in .6 s)', [
    lambda: mix([(hit('ember_catch_1', .15, .4), 0, 0), (hit('ember_catch_3', .3, .35), .17, -2), (hit('ember_catch_2', .2, .4), .36, -1), (hit('ember_catch_1', .15, .45), .58, -3)]),
    lambda: mix([(hit('ember_catch_2', .2, .4), 0, 0), (hit('ember_catch_1', .15, .4), .14, -2), (hit('ember_catch_3', .3, .35), .38, 0), (hit('ember_catch_2', .2, .45), .55, -3)])], most=1)
cue('tr_naughty_exit', 'tr_naughty', 'world', -27, 'The chains let go, crashing down in a heap', [
    lambda: mix([(hit('chains_drop_2', 2.2, 1.4), 0, 0), (low(110, 48, .4), .01, -8)]),
    lambda: mix([(hit('chains_drop_3', 2.9, 1.4), 0, 0), (low(110, 48, .4), .01, -8)])], most=1)
# SANTA'S STASH: the lid creaks open, bangs back, the gold spills; the way out shuts and locks it
cue('tr_stash_build', 'tr_stash', 'world', -30, 'The crate lid creaking open (1.3 s)', [
    lambda: R.eq(cut('crate_creak_2', .15, 1.3, fin=.04), 1800, 5, .7), lambda: R.eq(swell(cut('crate_creak_1', 2.9, 1.3), .7, .3), 1800, 6, .7)], most=1)
cue('tr_stash_hit', 'tr_stash', 'world', -25, 'The lid banging back, the coins jumping', [
    lambda: mix([(clear(hit('lid_slam_1', 1.25, .75)), 0, 0), (hit('l_coin_3', 1.95, .6), .03, -9), (low(120, 52, .35), .003, -6)]),
    lambda: mix([(clear(hit('lid_slam_3', 2.25, .75)), 0, 0), (hit('l_coin_1', 1.45, .6), .03, -9), (low(120, 52, .35), .003, -6)]),
    lambda: mix([(clear(hit('lid_slam_2', 1.6, .75)), 0, 0), (hit('l_coin_4', .2, .6), .03, -9), (low(120, 52, .35), .003, -6)])], most=1)
cue('tr_stash_settle', 'tr_stash', 'world', -30, 'The gold spilling out over the stone and settling (1.9 s)', [
    lambda: die(cut('coin_spill_3', 2.4, 1.9, fin=.05, fout=.5), .5), lambda: die(cut('coin_spill_1', 3.2, 1.9, fin=.05, fout=.5), .5)], most=1)
cue('tr_stash_exit', 'tr_stash', 'world', -27, 'The lid shut, and the padlock snapped (.42 s later)', [
    lambda: mix([(hit('padlock_1', .55, .6), 0, 0), (hit('padlock_1', 3.65, .35), .42, -4), (low(105, 46, .35), .003, -6)]),
    lambda: mix([(hit('padlock_3', 1.65, .6), 0, 0), (hit('padlock_3', 2.45, .35), .42, -4), (low(105, 46, .35), .003, -6)])], most=1)
# NOG BOMB: hoops hammered on, the barrel bursting, thick nog; the way out drains it
cue('tr_nog_build', 'tr_nog', 'world', -28, 'Barrel hoops hammered on: three clangs, quicker each time (0, .30, .52 s)', [
    lambda: mix([(hit('hoops_1', .12, .4), 0, -3), (hit('hoops_1', .9, .4), .30, -1.5), (hit('hoops_1', 1.65, .5), .52, 0)]),
    lambda: mix([(hit('hoops_3', .35, .4), 0, -3), (hit('hoops_3', 1.1, .4), .30, -1.5), (hit('hoops_3', 1.7, .5), .52, 0)])], most=1)
cue('tr_nog_hit', 'tr_nog', 'world', -24.5, 'The barrel bursting: wood, and a wall of thick nog', [
    lambda: mix([(clear(hit('barrel_burst_2', .95, 1.2), 9, -6), 0, 0), (low(100, 40, .5), .004, -8), (B.fade_in(cut('nog_pour_2', .15, 1.0, fout=.3), .03), .05, -4)]),
    lambda: mix([(clear(hit('barrel_burst_3', .9, 1.2), 9, -6), 0, 0), (low(100, 40, .5), .004, -8), (B.fade_in(cut('nog_pour_2', 1.2, 1.0, fout=.3), .03), .05, -4)]),
    lambda: mix([(clear(hit('barrel_burst_1', 1.55, 1.2), 9, -6), 0, 0), (low(100, 40, .5), .004, -8), (B.fade_in(cut('nog_pour_1', 1.0, 1.0, fout=.3), .03), .05, -4)])], most=1)
cue('tr_nog_settle', 'tr_nog', 'world', -31, 'Thick nog pouring down the wood, slowing to drips (2 s)', [
    lambda: die(cut('nog_pour_2', .7, 2.0, fin=.06, fout=.5), .6), lambda: die(clear(cut('nog_pour_3', 8.6, 2.0, fin=.06, fout=.5)), .6)], most=1)
cue('tr_nog_fuse', 'tr_nog', 'world', -34, 'The fuses catching round the frame: a spit and a fizzing run (1 s)', [
    lambda: mix([(hit('ember_catch_1', .15, .25), 0, -2), (die(W.norm(X.crackle(1.0, 90, seed=5, lo=2500, hi=10000)), .5), .02, 0), (die(X.stereo(1.0) + B.whoosh(1.0, 3000, 6500, peak=.2, lp=9000, seed=5)[:, None], .4), .02, -8)]),
    lambda: mix([(hit('ember_catch_2', .2, .25), 0, -2), (die(W.norm(X.crackle(1.0, 90, seed=6, lo=2500, hi=10000)), .5), .02, 0), (die(X.stereo(1.0) + B.whoosh(1.0, 3400, 6900, peak=.25, lp=9000, seed=6)[:, None], .4), .02, -8)])], most=2)
cue('tr_nog_exit', 'tr_nog', 'world', -28, 'The nog sucked away down the drain, one last glug', [
    lambda: clear(cut('nog_drain_2', 4.45, 1.4, fin=.1, fout=.12)), lambda: clear(swell(cut('nog_drain_1', 5.0, 1.3, fin=.1, fout=.12), .8, .3))], most=1)


# ------------------------------------------------------------------ building
def mono(x):
    return x if x.ndim == 1 else x.mean(1)


def build(names):
    rp = os.path.join(OUT, 'packs.json'); rep = json.load(open(rp)) if os.path.exists(rp) else {}
    for n in names:
        c = CUES[n]; files = []
        for i, f in enumerate(c['takes'], 1):
            x = mono(f()); x = np.stack([x, x], 1)
            x = A.hp(x, 35, SR, 2)
            y = A.master(R.air(x, -27), SR, FILE, ceil_db=CEIL, fout=c['fout'], fin=.002, soften=False)
            p = os.path.join(OUT, f'{n}_{i}.wav'); sf.write(p, y[:, 0], SR, subtype='PCM_16')
            e = env(y); pk = int(np.argmax(e > e.max() - 1.5))
            files.append(dict(ms=round(len(y) / SR * 1000), lufs=round(A.lufs(y), 1), peak=round(A.peak_db(y), 1), peak_at=round(pk / SR * 1000), bright=round(A.centroid(y, SR)),
                              air=round(float(10 * np.log10(A.band_ratio(y, SR, 12000, 24000) + 1e-9)), 1), speech=round(A.speech_score(y, SR)[0], 3)))
        import audit
        M = [audit.mel(sf.read(os.path.join(OUT, f'{n}_{i + 1}.wav'), always_2d=True)[0]) for i in range(len(files))]
        alike = np.mean([a @ b for i, a in enumerate(M) for b in M[i + 1:]]) if len(M) > 1 else 1
        L = float(np.mean([f['lufs'] for f in files]))
        rep[n] = dict(pack=c['pack'], group=c['group'], what=c['what'], game=c['game'], level=round(10 ** ((c['game'] - L) / 20), 3), wob=c['wob'], most=c['most'], alike=round(float(alike), 2), files=files)
        print(f"{n:20s} lvl {rep[n]['level']:.2f} alike {alike:.2f} " + ' | '.join(f"{f['ms']}ms {f['lufs']} pk {f['peak']}@{f['peak_at']} br {f['bright']} air {f['air']} sp {f['speech']}" for f in files), flush=True)
    rep = {n: rep[n] for n in CUES if n in rep}
    json.dump(rep, open(rp, 'w'), indent=1)
    return rep


# ------------------------------------------------------------------ shipping
KBPS = {'yard': 48, 'santa': 48}     # mono Opus (the rest: 56)
GAP = .06


def ship(rep):
    import deliver as D
    dst = os.path.join(A.ROOT, 'frontend', 'assets', 'sound'); keep = os.path.join(A.ROOT, 'art', 'slayride', 'sfx_masters', 'sound')
    os.makedirs(dst, exist_ok=True); os.makedirs(keep, exist_ok=True)
    enc = lambda src, base, q, ch: [D.ff('-i', src, '-c:a', 'libopus', '-b:a', f'{q}k', '-ar', '48000', '-vbr', 'on', '-application', 'audio', '-ac', str(ch), os.path.join(dst, base + '.ogg')),
                                    D.ff('-i', src, '-c:a', 'aac', '-b:a', f'{int(q * 1.35)}k', '-ar', '48000', '-ac', str(ch), '-f', 'adts', os.path.join(dst, base + '.aac'))]
    packs, cues, airs = {}, {}, {}
    for p in dict.fromkeys(r['pack'] for r in rep.values()):
        out, at = [np.zeros(int(GAP * SR))], int(GAP * SR)
        for n, r in rep.items():
            if r['pack'] != p: continue
            spots = []
            for i in range(len(r['files'])):
                x, _ = sf.read(os.path.join(OUT, f'{n}_{i + 1}.wav')); spots.append([round(at / SR * 1000, 1), r['files'][i]['ms']])
                pad = int(np.ceil((len(x) + GAP * SR) / 480) * 480) - len(x)      # every take starts on a whole 10 ms
                out += [x, np.zeros(pad)]; at += len(x) + pad
            cues[n] = [p, r['group'], r['level'], r['wob'], r['most'], spots]
        y = np.concatenate(out); src = os.path.join(keep, p + '.flac'); sf.write(src, y, SR, subtype='PCM_16')
        enc(src, p, KBPS.get(p, 56), 1); packs[p] = round(len(y) / SR * 1000, 1)
    for w in W.BEDS:
        s = os.path.join(OUT, f'air_{w}.wav')
        if not os.path.exists(s): continue
        x, _ = sf.read(s); src = os.path.join(keep, f'air_{w}.flac'); sf.write(src, x, SR, subtype='PCM_16')
        enc(src, f'air_{w}', 48, 2)
        airs[w] = dict(frames=len(x), level=round(10 ** ((W.GAME[w] - A.lufs(x)) / 20), 3))
    num = lambda v: ('%g' % v).replace('0.', '.', 1) if isinstance(v, float) and 0 < v < 1 else '%g' % v
    lines = ['  const PACKS = { ' + ', '.join(f'{k}: {num(v)}' for k, v in packs.items()) + ' };   // ms', '  const CUES = {']
    for n, (p, g, lv, wb, mo, sp) in cues.items():
        lines.append(f'    {n}: ["{p}", "{g}", {num(lv)}, {num(wb)}, {mo}, [' + ', '.join(f'[{num(a)}, {b}]' for a, b in sp) + ']],')
    lines += ['  };', '  const AIR = { ' + ', '.join(f'{w}: {{ frames: {a["frames"]}, level: {num(a["level"])} }}' for w, a in airs.items()) + ' };']
    js = os.path.join(A.ROOT, 'frontend', 'soundworld.js'); s = open(js, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    a, b = s.index('/*CUES*/') + len('/*CUES*/'), s.index('/*END*/')
    open(js, 'w', encoding='utf-8', newline='').write(s[:a] + nl + nl.join(lines) + nl + '  ' + s[b:])
    for f in sorted(os.listdir(dst)):
        if f.endswith('.ogg'): print(f'{f:24s} {os.path.getsize(os.path.join(dst, f)) / 1024:7.1f} KB   aac {os.path.getsize(os.path.join(dst, f[:-4] + ".aac")) / 1024:7.1f} KB')


DOC = """# Sound cues for the rework (written by tools/slayride/sfx/packs.py - edit it there)

```js
SoundWorld.cue("tr_naughty_hit");                              // from any file; window.SoundWorld is there before the game script runs
SoundWorld.cue("santa_coin", { vol: .8, rate: 1.1, pan: -.4, delay: 120 });   // vol 0..1.8, rate = speed and pitch, pan -1..1, delay ms
const s = SoundWorld.cue("brutus_growl"); s && s.stop(.2);     // a handle, or null; .stop(seconds of fade)
SoundWorld.duck(.4, 1.5);                                      // the music to 40 % for 1.5 s, then back by itself
```

- A name nobody knows, a pack not in yet, the effects bar at 0, a hidden page: nothing happens, nothing is thrown. The old names
  (`thunder`, `bonusTrigger`, ...) work through `cue` too.
- Takes, small pitch and level differences and the cap on copies are done for you. Call once per moment.
- "Peak" is when the hit lands after the call, in ms. Put the contact frame there, or call that much earlier.
- Worlds: the air, the music and the kit follow `world:will` / `world:cover` / `world:did` by themselves. Do not start music.
- A world's kit is loaded from `world:will` and let go 4 s after the next `world:did`, so its `_exit` still plays as you leave.
  `tr_snow_*`, `env_*`, `ui_*` come a few seconds after the first touch, `santa_*` and `brutus_*` right after them (on phones: at
  the first call).

## A transition

`build` (full at its end) -> `hit` on the frame the thing lands -> `settle` under what is still moving. `exit` as the world leaves.

"""


def doc(rep):
    G = [('tr_', 'Transition kits'), ('santa_', 'Santa'), ('brutus_', 'Brutus'), ('env_', 'The yard'), ('ui_', 'Menus and books')]
    L = []
    for pre, title in G:
        ks = [k for k in rep if k.startswith(pre)]
        if not ks: continue
        L += [f'## {title}', '', '| Cue | What it is | Takes | Length ms | Peak ms | Level in game, LUFS |', '|---|---|---|---|---|---|']
        for k in ks:
            f = rep[k]['files']; rng = lambda q: (lambda a: f'{min(a)}' if max(a) - min(a) < 6 else f'{min(a)}-{max(a)}')([v[q] for v in f])
            L.append(f"| `{k}` | {rep[k]['what']} | {len(f)} | {rng('ms')} | {'end' if k.endswith('_build') and 'full at its end' in rep[k]['what'] else rng('peak_at')} | {rep[k]['game']:g} |")
        L.append('')
    open(os.path.join(A.ROOT, 'docs', 'rework', 'sound_cues.md'), 'w', encoding='utf-8', newline='\n').write(DOC + '\n'.join(L))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    rep = build([n for n in CUES if not args or n in args or any(n.startswith(a) for a in args)]) if '--only-ship' not in sys.argv else json.load(open(os.path.join(OUT, 'packs.json')))
    if '--ship' in sys.argv or '--only-ship' in sys.argv: ship(rep); doc(rep)
