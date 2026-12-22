# Sound: what was tried, what was kept, why (rework 2026-12-22)

Nobody listened to anything here. Every pick is by measurement: loudness, brightness, energy over 12 kHz, attack, key and tempo
readout, loop seam, speech score, and how alike two sounds' mel pictures are. What still needs a human ear is at the end.

## 1. Audit (tables: sound_audit.md; `tools/slayride/sfx/audit.py`, `tools/slayride/qa/soundtap.py`)

A base win (book 28457) recorded off the effects bus: in the busiest second, as the seven columns land, 37 % of the energy was under
150 Hz and 36 % in 150-500 Hz, 6 % over 2 kHz; 17 sounds at once. Real problems, and what was done:

| Problem | Evidence | Fix |
|---|---|---|
| The landings were one dull thud: a bottle, a jar, a mug, a stocking, snow and the hoof all alike | likeness .84-.96 between most of them, brightness 240-990 Hz, nothing over 12 kHz (-68 to -83 dB) - each had been low-passed at 4-7 kHz | Nine landings remade from 36 new takes, each asked for the bright part of its material, the boom filtered out of them (the hoof keeps the only low end), their own partials for glass, coin, mug and wood, and the octave the generator cannot make (its takes stop at 12 kHz) put back from the sound's own 5-11 kHz |
| The hoof under every column (`reelStop`) was as alike the bottle as its own takes | .96 | Its boxy 260 Hz down 5 dB, its knock at 1.9 kHz up 5 dB |
| Each column also played `bet` at half speed: a second thud on the first | 7 copies at 1.77 s | Half as loud |
| `bongRip` read as a hum | centroid 337 Hz, .77 alike the fireplace loop | 230 Hz down, bubbles and the draw's hiss over it: 825 Hz, .58 |
| `landBaggie` loaded, played by nothing | no call | Deleted, files and all |

Kept as they are: every other cue. Nothing was too loud (loudest 50 ms of 2-5 kHz: -26 dBFS). The jackpot ticks look unused in
the table because the code builds their names.

Takes: variant A (the raw hit, a 120 Hz high-pass) against B (each material's own high-pass and partials). B kept: on A card, mug and
snow stayed .85-.91 alike. Then card, fur, mug and snow once more (the card's high-pass to 1.3 kHz, the fur closed to 2.6 kHz with a soft
start): the worst pair among the landings went from .96 to .84.

## 2. Music for each world (Lyria 3 Pro, `tools/music/cues.py`, `pick.py`, `build.py`)

Judged by: key readout and the share of notes in a scale that holds the effects' five notes (D E F# A B: D, G or A major and their
minors), tempo, the loop's seam (dB apart either side, chord match), its steadiness bar by bar, brightness. Asked for B minor or D
major each time; Lyria keeps the tempo and ignores the key, so a take is moved by varispeed when a semitone or two buys the key.

| World | Takes | Kept | Why |
|---|---|---|---|
| SNOWED IN | 3 | 3: E minor, 101.3 BPM, 16 bars, 37.9 s | Holds all five notes unshifted; seam 1.8 dB, chord match .95; within 0.5 % of the intro's 100.9 BPM, so it drops in on the intro's beat. Take 2 (+2 to B minor) dropped out for a bar inside its best loop (-21 LUFS) and its next best seam was 2.7 dB. Take 1 had no clear key. Its top was dull (-43 dB over 12 kHz): +3 dB shelf from 3 kHz |
| NAUGHTY LIST | 4 (one more came back empty) | 4: A minor moved +2 to B minor, 80.8 BPM, 47.5 s | Clearest key (.84) and the best seam of all: .12 dB, chord 1.00, correlation .65. Takes 2 and 3 were chromatic (E / F, fit .73). The move costs some of the doom: 72 became 81 BPM |
| SANTA'S STASH | 5 | 4: C# major moved +1 to D major, 95.4 BPM, 40.3 s | D like the base game; seam .55 dB, chord .99, correlation .72; twice as much top as take 1. Take 1 was nearly all bass (-22 dB over 2 kHz), take 2 had no key (.49), take 5's seam did not match (.81) |
| NOG BOMB | 3 | 3: A major, 160 BPM, 16 bars, 24.0 s | All three landed in A; 3 has the best seam (.79 dB, chord .96), exactly 160 BPM and the steadiest level |

build.py now refuses a world's loop with a bar inside it more than 6 dB under the rest. Opus 96 kb/s, AAC 128 kb/s: 290-545 KB each.

In the game (`frontend/soundworld.js`): "bonus" and "base" become the world's own cue; world:will fetches and decodes it, world:cover
crosses to it, world:did lets the old one go; if its file will not come, today's bonus loop plays. Checked in Chrome with the events sent
by hand: base -> snowed -> nog -> base, and intro -> naughty.

Found on the way: a cue played a second time was decoded from bytes the first decode had already emptied, so every second bonus
fell over to the AAC copy, a 1.2 MB download in the middle of the game. Fixed (`loadTrack`).

