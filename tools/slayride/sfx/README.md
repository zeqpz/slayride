# Slay Ride sound effects pipeline

Makes every sound effect the game plays: `frontend/assets/<stem>_<n>.ogg` (Opus) + `.aac` (AAC-LC, ADTS), 48 kHz
stereo, or `<stem>.ogg/.aac` for the single-file sounds (index.html's `SFX`); the take counts are the ones
index.html's `SFX_SETS` asks for. The list of every sound, when it plays, what it was and what it is now:
[docs/sfx_redo.md](../../../docs/sfx_redo.md).

## The sound (2026-12-11 redo)

Owner: "we need to redo every single sound effect to fit the theme in slay ride". Until then the game played the
sounds of the two games it was forked from: Falcos (a night gas station: cash register, pump, car keys, neon hum,
scratch tickets) and High Peaks (a ski mountain: ice, wood, snow). Now it is a grungy, adult Christmas:

- **Christmas**: sleigh bells and jingles (on spins, wins, triggers, the reels' loop), church bells for the big
  moments, a glockenspiel for the little ones, a crackling fire (the Bonus button's hover loop, the Lighter's burns),
  snow (landings, tumbles).
- **Dirty**: every pitched voice goes through `xmas.grit` - tape wow and flutter, a tanh drive, a bit-crushed copy
  mixed under - so nothing sounds like a clean family Christmas. A fuzz guitar (Karplus-Strong strings into a tanh amp)
  plays the big hits, a beat-up bar piano the runs.
- **Santa's vices and his yard** as the foley: whiskey (cork, glugs, the bottle), spiked nog (mugs, the flask), the
  stash jar, the chrome lighter, the bong, crackers, glass baubles, gold coins and the sack, Brutus's hooves, snort and
  chain, a whip, a record scratch for Skip.
- **In key**: pitched parts stay in D major pentatonic (D E F# A B); the music is D major / B minor. The pitched cues
  the page rates keep their roots: `line` (fuzz D, rated up SND_SCALE), `iceMult` (D5), `glint` (D6 / .92 for
  GLINT_SCALE), the jackpot ticks (D5 F#5 A5 D6), `mediumWin` (rated 1 / 1.22 / 1.5).
- **No voices**: the generator is told "no voice", takes are scored for speech and rejected over 0.08, and the bong's
  exhale is synthesised air. An animal snort (Brutus) is the closest anything comes.

## Run it

The repo venv (`.venv`: numpy, scipy, soundfile, noisereduce, pyloudnorm, matplotlib, imageio-ffmpeg). On this
machine the repo path is too long for scipy's extension modules (Windows MAX_PATH, long paths off): run the scripts
through a short path to the repo (a junction or `subst` drive), or they fail importing `scipy.linalg`.

```
cd tools/slayride/sfx
python measure_assets.py ../../../art/slayride/sfx_raw/assets_before.json   # the shipped files' length / loudness / peak
python gen.py            # generate missing raw takes -> art/slayride/sfx_raw/<name>_<n>.pcm (resumable, budget guard)
python gen.py --cost     # fill in each logged call's real cost (OpenRouter /generation) and print the total
python analyze.py        # clean + measure every take -> sfx_raw/clean/*.wav, sfx_raw/analysis.json (rejections)
python review.py takes   # spectrogram sheets of every take -> sfx_raw/review/ (EXCLUDE bad ones in build.py)
python build.py          # layer, master and measure every set -> sfx_raw/build/*.wav + build/report.json
python review.py build   # spectrogram sheets of every built file
python deliver.py        # encode .ogg/.aac into frontend/assets, WAV masters to art/slayride/sfx_masters, the manifest
python measure_assets.py ../../../art/slayride/sfx_raw/assets_after.json
python sfx_list.py       # docs/sfx_redo.md
```

`build.py <stem> ...`, `analyze.py <name> ...` and `deliver.py <stem> ...` rebuild / deliver only those sets or takes.

## Files

- `orapi.py`: OpenRouter text-to-audio (`bytedance-seed/seed-audio-1-0`). The key is read from
  `%USERPROFILE%\.xmasslot\openrouter-key.txt` and never printed.
- `spec.py`: the prompts (all prefixed "Sound effect only, no voice, no music:"), the number of takes and a kind
  (foley / noisy / whoosh) that sets the cleaning filters.
- `gen.py`: 6 calls in parallel. Every call is logged to `art/slayride/sfx_raw/log.jsonl` (name, take, seconds,
  generation id, cost). It refuses to start a batch that would take the logged total past `SFX_BUDGET` (default $8),
  estimating $0.009 a take (a 3.5 s take cost $0.0088 on 2026-12-11).
- `audio.py`: the DSP: reading the int16 24 kHz PCM and upsampling to 48 kHz, cleaning (DC, high-pass, low-pass,
  noise reduction profiled from the take's own bed, a hard gate to exact digital zero), the measures (LUFS, peak,
  tail floor, centroid, 6-12 kHz floor, speech score) and the mastering chain (trim, air shelf, fades, loudness target,
  look-ahead limiter at -6.5 dBFS).
- `analyze.py`: cleans every take and rejects it for clipping, a noisy bed or speech-like content.
- `synth.py`: the older soft voices (FM bell, glass plink, filtered-saw pad, rising blip, tick, noise poof).
- `xmas.py`: Slay Ride's voices - sleigh bells (and a looping version), church bells, glockenspiel, the bar piano,
  the fuzz guitar (power chords, palm-muted chugs), a slide whistle, a breath of smoke, bubbles, fire crackle, and
  `grit`, the dirt.
- `build.py`: one recipe per sound (`SETS`: builder, target LUFS, fade-out, purpose). Generated takes are excerpted
  (first strong onset, each event, the longest event), scored on completeness, length and speech, and the best and
  its most alike siblings from different takes are used. Layers are balanced by loudness (`mix`), then mastered.
  The targets are the loudness of the shipped files each set replaced (measured 2026-12-11). `SINGLES` are one file,
  `<stem>.wav`; `LOOPS` (reels, money_tick, hover_loop) are mastered by `master_loop` - loudness gain only, no trim,
  fade or limiter, every partial a whole number of cycles - so the last sample runs on into the first. The AAC copies
  of a loop carry 20-40 ms of encoder priming/padding (ADTS has no gapless info); the Opus copies are exact. The game
  loops an AAC copy over the loop's own frames only (`SFX_LOOP_FRAMES` and `sfxLoopPoints` in `frontend/index.html`:
  reels 32640, money_tick 129600, hover_loop 192000 frames at 48 kHz). If a loop's length changes here, change it
  there too.
- `deliver.py`: keeps the 16-bit WAV masters in `art/slayride/sfx_masters` (the game ships only the .ogg/.aac) and
  encodes Opus-in-Ogg (96 kb/s stereo) and AAC-LC ADTS (128 kb/s stereo) with the imageio-ffmpeg binary. If a codec's
  overshoot pushes a decoded peak over -6.2 dBFS, it re-encodes that copy: for an AAC copy of a sound that does not
  loop, first with 1024 silent samples (21 ms) in front, which moves a hard attack out of AAC's first frame where it
  overshoots by up to 5 dB; then, if still over, only as much quieter as it takes (bisected). In the 2026-12-11 set
  12 AAC copies carry that lead-in; every AAC copy is within 0.5 dB of its master. Writes
  `art/slayride/sfx_manifest.json`.
- `review.py`: spectrogram sheets of the takes or the builds.
- `measure_assets.py`: length, loudness and peak of every shipped sound, both formats.
- `sfx_list.py`: writes `docs/sfx_redo.md`.
- `make_shred.py`: the retired SHREDDER snowman's guitar (its files are in `art/slayride/retired`; the game no
  longer plays them).

The old makers (`dynamics.py`, `jackpot.py`, `make_break.py`, `make_lighter.py`) were folded into `build.py` on
2026-12-11 and removed: run, they would have written the old mountain and gas-station sounds back over the new ones.

## Targets and checks

- Loudness: each set's own target, the loudness of the file it replaced (from -17 LUFS for the GRAND jackpot to
  -31.5 for the quietest landing). Sounds under 0.4 s are measured padded to one 0.5 s gating block.
- Peaks: under -6 dBFS in every format.
- Speech: a take over 0.08 is rejected (real speech scores about 0.18-0.20). The manifest's `source_speech_score`
  is the worst raw take a set draws from; synth sets are 0.
- Every file ends in exact digital zero (loops excepted: they run on into their start).

Raw takes, cleaned takes and builds live in `art/slayride/sfx_raw/`, which git ignores. They can be rebuilt with the
scripts above, and `gen.py` only pays for missing takes.

## The rework (2026-12-22)

What was tried and kept: [docs/rework/log/sound.md](../../../docs/rework/log/sound.md); every new cue by name:
[docs/rework/sound_cues.md](../../../docs/rework/sound_cues.md). Python: `%USERPROFILE%\.slayride\venv`, ffmpeg from the PATH.

```
set SLOT_ART_KEY_FILE=...        # for that command only
SFX_TAKES=3 SFX_BUDGET=5 python gen.py <names>     # spec.py's "the rework" block; name them, or it pays for the whole old list again
python analyze.py <names>        # clean and score
python rework.py                 # the landings, the hoof, the bong -> build/   then   python deliver_rework.py
python worldair.py --takes       # the five ambience beds, every variant (KEEP says which one ships)
python packs.py --ship           # transition kits, Santa, Brutus, yard, menus -> frontend/assets/sound/*.ogg/.aac, the cue table in
                                 # frontend/soundworld.js (between its CUES markers) and docs/rework/sound_cues.md
python trim_bits.py --write      # after deliver.py: the older effects at the lowest rate that leaves them alone
python audit.py [OUT.md]         # every cue measured, its nearest twin, where it is called
python cmp.py STEM STEM ...      # how alike sets are
python ../qa/soundtap.py OUT SCENE   # the real mix recorded out of the running game
```
