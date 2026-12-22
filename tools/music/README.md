# Music (Slay Ride, 2026-12-22)

Every cue is generated with Google's Lyria 3 Pro through OpenRouter and cut into seamless loops: the base game, the bonus buy menu,
the bonus's intro and TOTAL WIN screens, and one loop for each world. Instrumental, original melodies, no carols: smoked-out Christmas
boom-bap - sleigh bells, celesta and tubular bells over fat, dusty drums.

| cue   | take (art/music-src/) | key       | tempo | in the game                                          |
|-------|-----------------------|-----------|-------|------------------------------------------------------|
| base  | base.mp3 (+2)         | G major   | 101   | 24-bar loop, resumes where it left off                |
| menu  | menu.mp3 (+2)         | D major   | 89.8  | 8-bar loop while the buy menu is open                 |
| intro | intro.mp3             | D major   | 102   | impact and swell (6.5 s, once), then an 8-bar loop; the free spins drop in on its beat |
| total | total.mp3             | D major   | 105   | celebration hit (8.6 s, once), then an 8-bar loop     |

(+2: two semitones up by varispeed, `semis` in cues.py.) A world whose own loop will not load falls back to SNOWED IN's.

## Regenerate

```
python tools/music/lyria.py base --takes 3     # takes -> %TEMP%/music_gen/base/ (~$0.08 each)
copy %TEMP%\music_gen\base\<take>.mp3 art\music-src\base.mp3   (and its .json)
python tools/music/build.py base --wav         # cut + encode -> frontend/assets/music_base.ogg/.aac
```

`build.py` prints the cue's `MUSIC` entry; paste it over the old one in `frontend/index.html`.
`--wav` also writes `%TEMP%/music_build/<cue>.wav` (the head, then the loop twice) to listen to.
Runs on `.venv312` (numpy, scipy, PyAV). The key is read from
`~/.falcos/openrouter-key.txt`, as `tools/falcos/orgen.py` does.

## Things the first round taught

- Lyria follows the tempo it is asked for (within ~4%) but **not the key**: of 15 takes, the keys
  were all over. Takes were picked for their key so the cues crossfade without clashing; check
  with a chroma readout before keeping one. A prompt can come back `PROHIBITED_CONTENT` once and
  pass the next time.
- OpenRouter returns MP3 (44.1 kHz, 192 kbps) whatever format is asked for; `build.py` resamples to
  48 kHz.
- The beat grid can lock onto house's off-beat open hats: `beat_grid` moves half a beat when the
  kick lines up there clearly better. Downbeats come from the claps on 2 and 4 plus where the
  arrangement changes (not chord changes alone: house piano pushes its chords a beat early).
- Seams are chosen by the spectrum in dB and the chroma either side of the junction, then lined up
  on the drum transients. A cue with a head keeps the head's beat of the bar, so the loop carries
  on its meter.
- Opus decodes to the exact frame count in Chrome; FFmpeg's AAC puts 1024 frames of encoder delay
  in front, which `aacStart` covers (checked in Chrome: offset error 0 for every cue).

## Slay Ride's worlds (2026-12-22)

| cue     | take (art/music-src/) | key              | tempo | in the game |
|---------|-----------------------|------------------|-------|-------------|
| snowed  | snowed.mp3            | E minor          | 101.3 | SNOWED IN, 16 bars |
| naughty | naughty.mp3 (+2)      | B minor          | 80.8  | NAUGHTY LIST, 16 bars |
| stash   | stash.mp3 (+1)        | D major          | 95.4  | SANTA'S STASH, 16 bars |
| nog     | nog.mp3               | A major          | 160   | NOG BOMB, 16 bars |

They ship to `frontend/assets/sound/` and are loaded only when their world is coming; their MUSIC entries go in `frontend/soundworld.js`
(WORLD_MUSIC). `pick.py <cue>` judges every take in %TEMP%/music_gen/<cue> (key, notes inside D major, tempo, best seam); `semis` and
`tilt` in cues.py move and brighten the keeper. The key is read from the file named in SLOT_ART_KEY_FILE. The takes of the five older cues are
not in this repo.
