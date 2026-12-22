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
| NAUGHTY LIST | 3 (one more came back empty) | 3: A minor moved +2 to B minor, 80.8 BPM, 47.5 s | Clearest key (.84) and the best seam of all: .12 dB, chord 1.00, correlation .65. Takes 1 and 2 were chromatic (E / F, fit .73). The move costs some of the doom: 72 became 81 BPM |
| SANTA'S STASH | 5 | 4: C# major moved +1 to D major, 95.4 BPM, 40.3 s | D like the base game; seam .55 dB, chord .99, correlation .72; twice as much top as take 1. Take 1 was nearly all bass (-22 dB over 2 kHz), take 2 had no key (.49), take 5's seam did not match (.81) |
| NOG BOMB | 3 | 3: A major, 160 BPM, 16 bars, 24.0 s | All three landed in A; 3 has the best seam (.79 dB, chord .96), exactly 160 BPM and the steadiest level |

build.py now refuses a world's loop with a bar inside it more than 6 dB under the rest. Opus 96 kb/s, AAC 128 kb/s: 290-545 KB each.

In the game (`frontend/soundworld.js`): "bonus" and "base" become the world's own cue; world:will fetches and decodes it, world:cover
crosses to it, world:did lets the old one go; if its file will not come, today's bonus loop plays. Checked in Chrome with the events sent
by hand: base -> snowed -> nog -> base, and intro -> naughty.

Found on the way: a cue played a second time was decoded from bytes the first decode had already emptied, so every second bonus
fell over to the AAC copy, a 1.2 MB download in the middle of the game. Fixed (`loadTrack`).

## 3. Air: one bed per world (`tools/slayride/sfx/worldair.py`)

Each is laid on a circle (overlapping pieces of a take, events that wrap, the room by circular convolution), so there is no join. Three
variants each; "seam" is the change across the join against the usual change from one 100 ms to the next, "jumps" how far the loudest
200 ms stands over the middle one - a bed must not draw the ear.

| World | What is in it | Kept | Why (seam / jumps of the three) |
|---|---|---|---|
| base | low yard wind, church bells far left, sleigh bells far off, the cabin's bar piano and glasses through the wall (no voices) | 1 | 1.0/5.9, **1.3/4.3**, 1.4/6.4: the calmest, and the only one with the sleigh and few bells |
| snowed | two storms, left and right, moaning; driven snow | 2 | 1.5/6.8, 1.6/7.0, **1.1/5.5**: best on both, and the snow's own hiss makes it the brightest |
| naughty | candles fluttering, a chain creaking twice, one far crow, night wind | 2 | 1.3/8.1, 1.7/6.6, **1.4/7.3**: 1 is calmer but its candles cover the chain |
| stash | cellar drips with an echo, coins settling, lamp hiss | 2 | 1.8/6.9, 1.8/6.5, **1.8/5.6**: four drips, not seven - over 20 s seven read as a pattern |
| nog | outdoor fire, thick bubbles in the copper, pops | 0 | **1.0/5.9**, 1.3/7.5, 1.1/5.8: tied with 2, fewer pops |

18-20 s, Opus 48 kb/s, 93-158 KB each. -36 to -39 LUFS in the game, about 12 dB under the music, on the effects bar; 2 s cross-fades between
worlds, down under wins, stopped while the page is hidden. First put at -43: inaudible under the music on paper (17 dB below), raised 4 dB.

## 4. Transition kits (`tools/slayride/sfx/packs.py`; names and timings: ../sound_cues.md)

build / hit / settle / exit for each world, two or three takes each, plus candles catching (naughty), fuses catching (nog) and the fast
snow burial (`tr_snow_*`, in the small pack that is always there). Cut from 54 new takes at the moments read off their spectrograms.

- Round 1: every hit was a dark whump (centroid 150-560 Hz) whose blow came 45-122 ms late, and the five were .66-.85 alike.
- Round 2: starts moved to the attack, the 220 Hz box down, the crack of the material up.
- Round 3 (kept): each its own material - a struck plate's partials and a church bell on the iron, breaking ice on the ice, a wall of
  thick liquid on the barrel, and the snow closed down to 3.8 kHz so it is the soft one. The blow is 6-54 ms after the call; the five
  are .55-.80 alike (mean .69, was .78). The builds are .08-.58 alike, the exits under .49.
- Refused: nog_drain take 3 (speech score .12; the only take that read like a voice here), a pouring take at 230 Hz (a rumble).

## 5 and 6. Santa, Brutus, the yard, the menus (same tool, same list)

24 cues for the acts, 10 small ones; two to four takes shipped of each so nothing repeats twice running. No voice in any of them: every
finished take scores under .045 for speech (talk scores .18-.20).

- `santa_whip`: the crack sat anywhere between .43 and .56 s; now always .4 s in, and the dull third take opened up.
- `santa_laugh`: the raw belly rumbles (3 takes) came back as a steady 40-200 Hz roar with no laugh in it, and I cannot hear whether one would
  convince, so none ships. Instead: what a laugh moves - five heaves .21 s apart of belly, coat and gold chains, each softer. Silent mouth.
- Clicks (watch lid, knuckles, coin, tag) hit the ceiling before their loudness, up to 4.7 dB apart; the louder takes come down to the quietest.
- `santa_lighter` is not the Lighter symbol's sound: its own lid, a synthetic flint, a soft catch, 5 dB quieter, so the two never read as one.
- Left out: brutus pull take 1 and shake take 1 (noisy bed).

## 7. The mix (`frontend/soundworld.js`; index.html only calls it)

- Nine groups (ui, board, win, feature, big, world, santa, yard, air) between each sound and the player's effects bar.
- Big moments pull the music down for as long as they last and let it back over a second: a trigger to 32 %, the four sacks to 45-25 %, a
  transition's hit to 50-60 %, a win mark to 60 %, an ordinary win to 85 %. The board's patter and the yard step back with it, never under 70 %.
  Measured in Chrome: the music goes from -30 to -38 dB under `bonusTrigger`, to about -42 under the GRAND sack, and back.
- No more than 1-6 copies of one cue at once (`MOST`); the oldest fades out in 30 ms. 14 shatters 40 ms apart: 4 heard, plus the ones letting go.
- Every sound a hair different: +-0.8 dB, and the pitch spread it already had.
- Sharpness: the loudest 50 ms of 2-5 kHz in a NAUGHTY LIST replay is -26 dBFS (five shatters in a row); the highest mix peak seen -7.4 dBFS.
- The landing second of book 28457, before -> after: 150-500 Hz 37 -> 18 % of the energy, 500-2000 Hz 20 -> 32 %, over 2 kHz 6 -> 13 %, 17 -> 14
  sounds at once. It also came out 3.4 dB quieter (the boom had carried the level), so the landings went up 2 dB after that.
- With the worlds branch's world.js put in for a test (it applies cleanly): intro -> NAUGHTY LIST's own loop on the press, no console errors.

## 8. Bytes (Opus; AAC in brackets)

| | Before | Now |
|---|---|---|
| Comes by itself in the first seconds | 6,457 KB (7,519): 232 effects, all five music loops | 4,177 KB (4,981): 223 effects 1,753, base + intro music 1,786, yard air + small packs 638 |
| Of that, with the page (the ident) | 214 KB | 146 KB |
| SNOWED IN / NAUGHTY LIST / STASH / NOG BOMB, when it is coming | 0, one loop shared by all, already loaded (and 1,262 KB of AAC again on the second bonus) | 665 / 765 / 766 / 520 KB, let go after |
| Bonus menu loop, total loop | in the first load | 692 KB as the pointer nears the button, 407 KB during a bonus |

(KB = 1,000 bytes.) Where it went: the other three music loops wait until they are wanted (2,126 KB); the older effects went from 96 to
64 or 80 kb/s where the mel picture moved under .8 dB (96 kb/s itself moves it .1-.6), loudness within .4 dB; six sets whose takes were
.95-.98 alike lost one (glint, iceMult, gaugeRefill, gaugeTick, pumpRegular, pumpPlus).

## Money

$3.72: 189 foley takes $2.60, 14 music takes $1.12 (a fifteenth call came back empty). The shared OpenRouter account refused calls for lack of credit
at about 01:54 (402), so the missing takes were made two at a time; $1.59 was left on it at the end.

## What still needs a human ear

1. The four world loops, twice round each: the seam (snowed's is the least sure, correlation -.08), any stray voice, and whether they are what the
   world should feel like. NAUGHTY LIST is 81 BPM after its move to B minor, not the 70 asked.
2. The landings on headphones: is each its own material, and is the board still satisfying with less boom.
3. The air: loud enough to notice, quiet enough to forget; snowed's hiss.
4. Every tr_*_hit against the picture, and the ducking depth.
5. brutus_growl and brutus_bellow: animal, not a man doing one. santa_laugh with the animation: enough without a voice?
6. santa_exhale, santa_draw and santa_lighter: half synthetic.
7. The older effects at 64 kb/s: bells and fuzz chords (`line`, `trophy`, `bonusTrigger`, the jackpots).

## 9. Music and background sounds, turned up (2026-12-22, owner: "we need background sounds and music now")

They played, but nobody heard them: the music bus at -28, the air ten dB under that, and the main screens still had High Peaks' reggae.

- New loops for the base game, bonus menu, intro and total win (tools/music/README.md; 7 Lyria takes, about $0.56). Four base takes were judged
  on key, seam and steadiness; the kept one shares the most notes with the effects (D major pentatonic) and never drops more than 2 dB.
- New air for all five worlds, 32 to 40 s instead of 18 to 20: the yard has gusts crossing, the cabin's fire and bar piano, a sleigh going over,
  church bells; the blizzard hard gusts and a creaking roof; NAUGHTY LIST chains, crows and an iron bell; the cellar drips, coins and a fire behind
  the wall; the still its fire, bubbles and steam. Raw takes are git-ignored: `SFX_RAW` points worldair.py at the checkout that has them.
- Levels: music +6.5 dB, air about +9, the yard's small sounds +8. Recorded off the bus at the default bars (music 70, effects 80):

| Scene | Effects LUFS | Music LUFS | Mix peak dBFS |
|---|---|---|---|
| Nothing happening | -30.7 (the air) | -22.5 | -7.7 |
| Base spins | -28.0 | -22.6 | -6.5 |
| NAUGHTY LIST | -26.3 | -21.7 | -6.2 |
| SANTA'S STASH | -28.7 | -22.9 | -8.6 |
| NOG BOMB | -25.4 | -22.1 | -5.8 |
| Phone, base / SNOWED IN | -28.4 / -27.0 | -22.6 / -21.7 | -8.0 / -7.6 |

No errors in any of them. Judged by measurement only: the takes still want a human ear.
