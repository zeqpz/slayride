"""Fewer bytes for the first load: the 2026-12-11 effects re-encoded from their masters at the lowest rate that does not
change them - each stem at 64 and 80 kb/s Opus (they shipped at 96), judged by how far its mel picture moves from the master's (dB, over what is
within 45 dB of the loudest) - and sets whose takes are near-twins lose one.
(deliver.py still writes 96 kb/s and every take: run this after it.)
  python trim_bits.py            what it would do          python trim_bits.py --write   does it"""
import glob, json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import audit
import deliver as D

LIMIT = .8            # dB (96 kb/s itself moves it .1-.6): a measure, not an ear
DROP = {'sfx_glint': 3, 'sfx_ice_mult': 3, 'sfx_gauge_refill': 2, 'sfx_pump_regular': 2, 'sfx_pump_plus': 2, 'sfx_gauge_tick': 2}   # takes kept
LOOPS = {'sfx_reels', 'sfx_money_tick', 'sfx_hover_loop'}
ASSETS, MASTERS = D.ASSETS, D.MASTERS


def pic(x):
    n = 1024; m = x.mean(1); m = np.pad(m, (0, max(0, n * 2 - len(m))))
    f = np.fft.rfftfreq(n, 1 / A.SR); e = np.geomspace(80, 18000, 33)
    S = np.stack([np.abs(np.fft.rfft(m[i:i + n] * np.hanning(n))) ** 2 for i in range(0, len(m) - n, 256)])
    return 10 * np.log10(np.stack([S[:, (f >= a) & (f < b)].sum(1) for a, b in zip(e, e[1:])]) + 1e-12)


def moved(a, b):
    k = min(len(a), len(b)); P, Q = pic(a[:k]), pic(b[:k]); w = P > P.max() - 45
    return float(np.abs(P - Q)[w].mean())


def main():
    write = '--write' in sys.argv; tmp = tempfile.mkdtemp(); was = now = 0
    man = json.load(open(D.MAN)); remade = set(json.load(open(os.path.join(A.ROOT, 'art', 'slayride', 'sfx_manifest_rework.json'))))
    for stem in sorted(man):
        if stem in remade: continue
        files = sorted(glob.glob(os.path.join(MASTERS, stem + '.wav')) + glob.glob(os.path.join(MASTERS, stem + '_[0-9].wav')))
        if not files or not os.path.exists(os.path.join(ASSETS, os.path.basename(files[0])[:-4] + '.ogg')): continue
        size = lambda ext: sum(os.path.getsize(os.path.join(ASSETS, os.path.basename(f)[:-4] + ext)) for f in files)
        old, gone = size('.ogg'), files[DROP[stem]:] if stem in DROP else []
        x = A.read_wav(files[0])[0]; best = None
        for q in (64, 80):
            t = os.path.join(tmp, 't.ogg'); D.ff('-i', files[0], '-c:a', 'libopus', '-b:a', f'{q}k', '-ar', '48000', '-vbr', 'on', '-application', 'audio', t)
            d = moved(x, D.decode(t))
            if d <= LIMIT: best = (q, d); break
        was += old
        if write:
            for f in gone:
                for p in [f] + [os.path.join(ASSETS, os.path.basename(f)[:-4] + e) for e in ('.ogg', '.aac')]: os.remove(p)
            files = files[:DROP.get(stem, 9)]
            if best:
                for f in files:
                    b = os.path.join(ASSETS, os.path.basename(f)[:-4])
                    D.encode(f, b + '.ogg', ['-c:a', 'libopus', '-b:a', f'{best[0]}k', '-ar', '48000', '-vbr', 'on', '-application', 'audio'])
                    D.encode(f, b + '.aac', ['-c:a', 'aac', '-b:a', f'{int(best[0] * 1.4)}k', '-ar', '48000', '-f', 'adts'], lead_ok=stem not in LOOPS)
                man[stem]['kbps'] = best[0]
            for k in ('takes', 'ogg', 'aac', 'seconds', 'lufs', 'peak_db', 'peak_db_ogg', 'peak_db_aac', 'tail_floor_db', 'centroid_hz', 'hf_floor_db', 'source_speech_score', 'sources'):
                if gone and k in man[stem]: man[stem][k] = man[stem][k][:len(files)]
            new = size('.ogg')
        else:
            new = old * (best[0] / 96 if best else 1) * (1 - len(gone) / (len(files)))
        now += new
        print(f"{stem:20s} {best[0] if best else 96:3d} kb/s {('moves %.2f dB' % best[1]) if best else 'as it was'}{'  takes -%d' % len(gone) if gone else ''}  {old / 1024:.0f} -> {new / 1024:.0f} KB", flush=True)
    if write: json.dump(man, open(D.MAN, 'w'), indent=1, default=float)
    print(f'{was / 1024:.0f} -> {now / 1024:.0f} KB ogg')


main()
