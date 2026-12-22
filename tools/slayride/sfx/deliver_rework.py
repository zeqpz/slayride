"""Ship what rework.py built: Opus-in-Ogg and AAC (ADTS), peaks checked after decoding as deliver.py does.
  'assets'  replaces an old effect: frontend/assets/<stem>_<n>.ogg/.aac (WAV master in art/slayride/sfx_masters)
  'sound'   new: frontend/assets/sound/<name>_<n>.ogg/.aac (FLAC master in art/slayride/sfx_masters/sound)
Noise-like foley needs far fewer bits than a bell: the rate is each set's own (rework.py RATE), 64 kb/s Opus unless it rings.
  python deliver_rework.py [name ...]"""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soundfile as sf
import audio as A
import deliver as D
import rework as R

NEW = os.path.join(A.ROOT, 'frontend', 'assets', 'sound')
MNEW = os.path.join(A.ROOT, 'art', 'slayride', 'sfx_masters', 'sound')
MAN = os.path.join(A.ROOT, 'art', 'slayride', 'sfx_manifest_rework.json')


def main():
    rep = json.load(open(os.path.join(R.OUT, 'rework.json')))
    man = json.load(open(MAN)) if os.path.exists(MAN) else {}
    os.makedirs(NEW, exist_ok=True); os.makedirs(MNEW, exist_ok=True)
    total = 0
    for stem in (sys.argv[1:] or rep):
        r = rep[stem]; new = r['where'] == 'sound'
        d = NEW if new else D.ASSETS
        for f in os.listdir(d):                                   # an earlier build with more takes
            if f.startswith(stem + '_') and f[len(stem) + 1:-4].isdigit():
                os.remove(os.path.join(d, f))
        q = R.RATE.get(stem, 64); kb = []
        for f in r['files']:
            src = os.path.join(R.OUT, f['file']); base = f['file'][:-4]
            if new:
                x, sr = sf.read(src); sf.write(os.path.join(MNEW, base + '.flac'), x, sr, subtype='PCM_16')
            else:
                shutil.copyfile(src, os.path.join(D.MASTERS, base + '.wav'))
            o, a = os.path.join(d, base + '.ogg'), os.path.join(d, base + '.aac')
            f['peak_ogg'] = round(D.encode(src, o, ['-c:a', 'libopus', '-b:a', f'{q}k', '-ar', '48000', '-vbr', 'on', '-application', 'audio']), 2)
            f['peak_aac'] = round(D.encode(src, a, ['-c:a', 'aac', '-b:a', f'{max(64, int(q * 1.4))}k', '-ar', '48000', '-f', 'adts'], lead_ok=not r.get('loop')), 2)
            kb.append((os.path.getsize(o), os.path.getsize(a)))
        man[stem] = dict(purpose=r['purpose'], where=r['where'], target_lufs=r['target'], loop=r['loop'], kbps=q, files=r['files'],
                         bytes_ogg=sum(k[0] for k in kb), bytes_aac=sum(k[1] for k in kb))
        total += man[stem]['bytes_ogg']
        print(f"{stem:22s} {len(kb)} takes  {man[stem]['bytes_ogg'] / 1024:6.1f} KB ogg  {man[stem]['bytes_aac'] / 1024:6.1f} KB aac", flush=True)
    json.dump(man, open(MAN, 'w'), indent=1, default=float)
    print(f'{total / 1024:.0f} KB ogg')


if __name__ == '__main__':
    main()
