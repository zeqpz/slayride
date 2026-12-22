"""Judge the takes of a cue without ears: key, share of its notes inside D major / B minor (the effects' scale), tempo, the
best loop's seam (how far apart in dB the spectrum either side of it is, the chord match, the sample correlation), how
steady it is, how bright, and how busy.

  python tools/music/pick.py snowed [take.mp3 ...]     every take in %TEMP%/music_gen/<cue>/ when none is named"""
import glob, os, sys, tempfile
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build
from cues import CUES
from keyof import key_of

SCALE = [2, 4, 6, 7, 9, 11, 1]          # D major = B minor: D E F# G A B C#


def main():
    cue = sys.argv[1]
    files = sys.argv[2:] or sorted(glob.glob(os.path.join(tempfile.gettempdir(), 'music_gen', cue, '*.mp3')))
    for f in files:
        x = build.load(f)
        name, r, ch = key_of(x.mean(1), build.SR)
        ch = ch / ch.sum()
        fam = max(((sum(np.roll(ch, -s)[k] for k in SCALE)), s) for s in range(-5, 7))
        d = build.lufs(x)
        w = build.SR * 4
        st = [build.lufs(x[i:i + w]) for i in range(0, len(x) - w, w)]
        m = x.mean(1); P = np.abs(np.fft.rfft(m[len(m) // 4:len(m) // 4 + build.SR * 30])) ** 2; q = np.fft.rfftfreq(build.SR * 30, 1 / build.SR)
        band = lambda a, b: 10 * np.log10(P[(q >= a) & (q < b)].sum() / P.sum() + 1e-12)
        print(f"{os.path.basename(f)}  {len(x) / build.SR:.0f}s  {name} {r:.2f}  in D/Bm {100 * sum(ch[k] for k in SCALE):.0f}% (best shift {-fam[1]:+d}: {100 * fam[0]:.0f}%)  "
              f"{d:.1f} LUFS, 4 s windows {np.percentile(st, 10):.1f}..{np.percentile(st, 90):.1f}  low<150 {band(20, 150):.0f} mud {band(150, 500):.0f} mid {band(500, 2000):.0f} high {band(2000, 8000):.0f} air>12k {band(12000, 24000):.0f} dB")
        try:
            build.cut(cue, x)
        except Exception as e:
            print('   no loop:', e)


main()
