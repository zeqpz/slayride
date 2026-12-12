"""Review sheets: a spectrogram of every cleaned take (art/slayride/sfx_raw/review/takes_<n>.png, a few sets per sheet)
or of every built file (review/build_<n>.png), so a bad take or a bad build can be seen before it ships. Rejected takes
(analysis.json) are titled REJ; build.py EXCLUDE takes them out by hand.
  python review.py [takes|build] [name ...]"""
import glob, json, os, re, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio as A

OUT = os.path.join(A.RAW, 'review')


def spec_ax(ax, x, title, dur=None):
    m = x.mean(1) if x.ndim == 2 else x
    if len(m) < 512:
        m = np.pad(m, (0, 512 - len(m)))
    f, t, P = signal.spectrogram(m, A.SR, nperseg=512, noverlap=384)
    ax.pcolormesh(t, f / 1000, 10 * np.log10(P + 1e-14), vmin=-130, vmax=-40, shading='auto', cmap='magma')
    ax.set_ylim(0, 12)
    if dur:
        ax.set_xlim(0, dur)
    ax.set_title(title, fontsize=7)
    ax.tick_params(labelsize=5)
    env = A.envelope_db(x if x.ndim == 2 else x[:, None], A.SR, .01)
    tt = np.arange(len(env)) / A.SR
    ax2 = ax.twinx()
    ax2.plot(tt, np.maximum(env, -60), color='cyan', lw=.5)
    ax2.set_ylim(-60, 0)
    ax2.tick_params(labelsize=5)


def sheets(groups, prefix, per=6, cols=8):
    os.makedirs(OUT, exist_ok=True)
    names = list(groups)
    for s in range(0, len(names), per):
        chunk = names[s:s + per]
        fig, axs = plt.subplots(len(chunk), cols, figsize=(cols * 2.2, len(chunk) * 1.5), squeeze=False)
        for r, nm in enumerate(chunk):
            items = groups[nm]
            dur = max(len(x) for x, _ in items) / A.SR if items else 1
            for c in range(cols):
                ax = axs[r][c]
                if c < len(items):
                    x, title = items[c]
                    spec_ax(ax, x, title, dur)
                else:
                    ax.axis('off')
        fig.tight_layout()
        p = os.path.join(OUT, f'{prefix}_{s // per + 1}.png')
        fig.savefig(p, dpi=80)
        plt.close(fig)
        print(p)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else 'takes'
    want = sys.argv[2:]
    groups = {}
    if what == 'takes':
        rep = json.load(open(os.path.join(A.RAW, 'analysis.json')))
        for k in sorted(rep, key=lambda k: (rep[k]['name'], rep[k]['take'])):
            r = rep[k]
            if want and r['name'] not in want:
                continue
            x = A.read_wav(os.path.join(A.RAW, 'clean', k + '.wav'))[0]
            groups.setdefault(r['name'], []).append((x, f"{k} sp{r['speech']:.2f}{' REJ ' + ','.join(r['reject']) if r['reject'] else ''}"))
        sheets(groups, 'takes')
    else:
        for p in sorted(glob.glob(os.path.join(A.RAW, 'build', 'sfx_*.wav'))):
            b = os.path.basename(p)[:-4]
            stem = re.sub(r'_\d+$', '', b)
            if want and stem not in want:
                continue
            x = A.read_wav(p)[0]
            groups.setdefault(stem, []).append((x, f'{b} {A.lufs(x):.1f}LUFS'))
        sheets(groups, 'build', per=8, cols=6)


if __name__ == '__main__':
    main()
