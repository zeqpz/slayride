"""How alike are the built sounds?  python cmp.py STEM STEM ...  (mean mel-picture likeness between sets, build/ first, else the shipped master)"""
import glob, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A, audit
def files(stem):
    for d in (os.path.join(A.RAW, 'build'), os.path.join(A.ROOT, 'art', 'slayride', 'sfx_masters')):
        f = [p for p in sorted(glob.glob(os.path.join(d, stem + '*.wav'))) if os.path.basename(p)[len(stem):-4].strip('_').isdigit() or os.path.basename(p) == stem + '.wav']
        if f: return f
    return []
st = sys.argv[1:]; M = {s: [audit.mel(A.read_wav(f)[0]) for f in files(s)] for s in st}
print(' ' * 18 + ' '.join(f'{s[-8:]:>8}' for s in st))
for a in st:
    print(f'{a[-17:]:18}' + ' '.join(f"{(np.mean([x @ y for i, x in enumerate(M[a]) for j, y in enumerate(M[b]) if a != b or i != j]) if len(M[a]) > 1 or a != b else 1):8.2f}" for b in st))
