"""Measure every sound effect the game ships (frontend/assets/sfx_*.ogg and .aac): length, loudness and peak of
each decoded file, so a remade set can be held to the level of the one it replaces.

    python measure_assets.py [out.json]        (default: art/slayride/sfx_raw/assets_now.json)

Prints one line per file and writes {file: {seconds, lufs, peak_db, peak_db_aac, ok_aac}}. Loudness is the same
BS.1770 measure the pipeline masters to (audio.lufs: sounds under 0.4 s are padded to one 0.5 s gating block).
"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A
import deliver as D

ASSETS = os.path.join(A.ROOT, 'frontend', 'assets')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(A.RAW, 'assets_now.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rep = {}
    for p in sorted(glob.glob(os.path.join(ASSETS, 'sfx_*.ogg'))):
        base = os.path.basename(p)[:-4]
        x = D.decode(p)
        r = dict(seconds=round(len(x) / A.SR, 3), lufs=round(A.lufs(x), 2), peak_db=round(A.peak_db(x), 2))
        aac = p[:-4] + '.aac'
        if os.path.exists(aac):
            y = D.decode(aac)
            r['peak_db_aac'] = round(A.peak_db(y), 2)
            r['seconds_aac'] = round(len(y) / A.SR, 3)
        rep[base] = r
        print(f"{base:28s} {r['seconds']:6.2f}s {r['lufs']:7.2f} LUFS  pk {r['peak_db']:6.2f}  aac pk {r.get('peak_db_aac', 0):6.2f}", flush=True)
    json.dump(rep, open(out, 'w'), indent=1)
    print(out)


if __name__ == '__main__':
    main()
