# Performance (2026-12-22)

Every "before" is the merged build 1c5c617 (or fe6b6e4, where loading says so), served beside the working copy by
`tools/slayride/qa/slowlink.py`; the two are run in turn, a new Chrome profile each time (a first visit), medians. Headless Chrome on
this laptop (AMD iGPU, 120 Hz, D3D11). 4x = Chrome's CPU throttle. The mock RGS plays the same books for both.

## 1. Loading (`loader.js`, `load_perf.py`), 20 Mbps / 60 ms
| | desktop 1600x900 before | after | phone 390x844 @3 before | after |
|---|---|---|---|---|
| first picture | 3.69 s | **0.49 s** | 2.97 s | 0.36 s (the bar), first letter 0.89 s |
| DOMContentLoaded | 2.55 s | 2.03 s | 1.94 s | 1.62 s |
| features screen can be left | 7.51 s | **5.78 s** | 6.63 s | **4.69 s** |
| fetched by then | 16.8 MB, 190 files | **11.1 MB, 117 files** | 15.1 MB, 196 files | **6.6 MB, 102 files** |
| fetched 3 s later | 23.4 MB, 420 files | 19.6 MB, 230 files | 20.2 MB, 422 files | 14.3 MB, 179 files |
| fetched twice | 0.6 MB | 0 | 0.6 MB | 0 |
| longest wait between two drawn pictures of the ident | 1.19 s | 0.32 s | 1.08 s | 0.39 s |

(3 interleaved runs each, a new browser profile every time. Compared with fe6b6e4, before the effects came in, the first round of this work had
the features screen at 5.6 s; painting every kind of paint once under the ident costs 0.3 s of it back and buys section 3.)

What did it: the ident's first picture (its letters are paths, its colours CSS) is in the page's first kilobytes, before Pixi and the
script; scripts are preloaded and none of them blocks the first paint; every picture stands in one ranked queue (FIRST, PLAY, REST:
the order it can be needed in) instead of 250 requests at once; the bar counts bytes; one density, one sound format, nothing twice.
A machine that still has things to load holds the ident, not a black page.

## 2. Nothing arrives late (`late_perf.py`: a player who presses at once, 20 Mbps / 60 ms)
| screen | pictures that arrived after it opened, before | after |
|---|---|---|
| SNOWED IN | title 965 ms after | 0 |
| win screen (a big win at once) | numbers' plate 3.3 s after | 0 |
| the stall | 24 pictures, up to 2.8 s after | 0 |
| the ledger | 13 pictures, up to 1.8 s after | 0 |
| ELVES GONE BAD, THE STASH | 0 | 0 |

A bonus's screen, the stall and the ledger open on finished pictures: the key stays pressed in until they are in (only a player who presses in the
first seconds of a slow link ever sees that; capped at 5-6 s). `Warm.screen(name)` holds a bonus's title, sheet, letters and splash
decoded from the moment its book is known; a phone lets go of them once the bonus stands.

## 3. First-use hitches (`warm.js`, `trace_perf.py --shaders`)
Cause, named by the trace: not decoding, not layout. The first time Chrome paints in a way it has not painted before (a blend, a gradient's
interpolation, a blur's width, a clip) its graphics process builds a program for it (`CompileShaderFXC`, 10-860 ms each on this machine) with
every picture on the screen waiting. A new visitor's first win, first multiplier badge, first title screen each brought 5-40 of them.
Fix: every kind of paint is painted once, early, on top of everything at opacity .004 (what an opaque card covers is never drawn), in slices under
the ident; every effect runs once through its beats the same way; what a round will show is made ready from its book (`Warm.round`):
behind a replay's card, behind the opening screens for a round the wallet still holds open, before the reels for a spin pressed in the
first seconds.

The two replays the coordinator named, START pressed the moment it is offered, 1600x900 at 120 Hz, longest gap without a new picture
in the first 8 s:

| | base 68 before | after | base 28457 before | after |
|---|---|---|---|---|
| longest gap (median of 3) | 1,172 ms | **48 ms** | 1,236 ms | **56 ms** |
| gaps over 100 ms in a run | 4-5 | **0** | 3 | **0** |
| pictures a second | 94 | 122 | 95 | 122 |
| START offered / the round moves after the press | 1.94 s / 13 ms | 3.59 s / 532 ms | 1.97 s / 19 ms | 3.67 s / 574 ms |

The card comes 1.6 s later on a first visit: that is the time the graphics card needs for what the round will show, spent while nothing moves
instead of in the middle of the round. Waiting less there gives part of the freeze back.

| other first times | before | after |
|---|---|---|
| a live spin pressed the moment the features screen can be left (base 68): worst gap from the press on | 177-416 ms | 105-119 ms, all in the opening avalanche; 62 ms once the round plays |
| SNOWED IN, from the press of Spin | 219 ms | 57 ms |
| ELVES GONE BAD | 253 ms (the first held column) | 54 ms |
| THE STASH | 209 ms (the first ornament) | 35 ms |
| base 1875's MAX bong, first time, START to its end (the show itself is 2.8 s) | 3.8-4.3 s | 2.77-2.81 s |

The last line settles the open question from effects.md (3.7 s against 2.9 s): it was the programs being built under the show on a first
visit, not the pictures; it is 2.8 s every time now, on a slow line too.

A held column's light had to be warmed on the board itself (`Warm.rest`): a dozen stand-ins elsewhere, with the same rules at the same size, took other programs.

Tried and dropped: warming at idle only (a replay is over before the page is ever idle); swatches as small slices during a replay's card (2.4 s
to the card but 1.4 s of waiting after START; all at once while nothing moves is faster in total, they compile side by side); chasing the
last 10-20 ms programs (their paints depend on layer sizes; at most three frames).

## 4. Steady cost
What a spin really cost was the board asking the page where its tiles are: the cells are drawn by one canvas (`boardgl.js`), and it read the
computed style of 35 moving, invisible cells and their streaks every frame, so the page worked out 70 animated styles sixty times a second for
nobody else. Now a falling tile's cell only runs an empty animation (`tileFall`, `tileOut`: the same length, the same events) and the canvas
works the fall out from that animation's clock with the same keyframes. `qa/fallcheck.py` lays the two side by side: 479 tile-frames, 0.18 px
apart at most, opacity equal. Resting tiles that show the same picture are skipped; the safety net reads a quarter of the board at a time.

`frameloop.js`: one real animation frame for all loops, about sixty a second on 120-165 Hz screens, evenly spaced (the loops used to
run at the screen's rate, each with its own cap, and two of them skipped a frame whenever the screen came in a millisecond early).
Smaller ones: the bar's fitter asked for the bar's width at every step of a count (a layout each); Santa's `up()` and his size check measured the
page mid-round; the falling streaks' pictures were decoded and sent to the graphics card during the first drop.

The title screen of a bonus was the next one: five pieces drifting on variables, every letter in them styled anew in each frame. They drift on
the compositor now (`hoverWin` with keyframes), as does the win figure; on a phone, where nothing wanders, the title's pieces stand still.

(`trace_perf.py`, medians of 3 interleaved runs of each build, 1600x900.)

**1x CPU** (before -> after)

| | main thread, ms a second | graphics, ms a second | pictures on the screen: p95 | worst gap | time in animation frames over 24 ms | tasks over 50 ms (longest) |
|---|---|---|---|---|---|---|
| base game at rest | 112 -> 97 | 44 -> 41 | 22.0 -> 25.0 ms | 32 -> 33 ms | 0 -> 0 % | 0 (0) -> 0 (0) |
| base 103: a spin with a bong, 5 s | 385 -> 288 | 125 -> 109 | 9.4 -> 10.3 ms | 28 -> 29 ms | 1 -> 3 % | 0 (0) -> 0 (0) |
| base 28457: a spin with three tumbles, 9 s | 353 -> 268 | 118 -> 99 | 9.1 -> 10.7 ms | 53 -> 48 ms | 1 -> 3 % | 0 (0) -> 0 (0) |
| SNOWED IN: way in, title, free spins, 18 s | 382 -> 301 | 143 -> 96 | 10.7 -> 10.5 ms | 219 -> 57 ms | 9 -> 5 % | 4 (80) -> 2 (79) |
| ELVES GONE BAD, the same | 446 -> 347 | 173 -> 123 | 10.8 -> 11.2 ms | 253 -> 54 ms | 9 -> 5 % | 2 (64) -> 1 (62) |
| THE STASH, the same | 294 -> 231 | 91 -> 58 | 9.6 -> 9.7 ms | 209 -> 35 ms | 5 -> 3 % | 0 (0) -> 0 (0) |
| NOG BOMB, 12 s | 467 -> 397 | 136 -> 125 | 9.7 -> 11.3 ms | 52 -> 49 ms | 2 -> 2 % | 0 (0) -> 0 (0) |

**4x CPU** (before -> after)

| | main thread, ms a second | graphics, ms a second | pictures on the screen: p95 | worst gap | time in animation frames over 24 ms | tasks over 50 ms (longest) |
|---|---|---|---|---|---|---|
| base game at rest | 432 -> 411 | 37 -> 43 | 26.6 -> 20.7 ms | 38 -> 35 ms | 0 -> 0 % | 0 (0) -> 0 (0) |
| base 103: a spin with a bong, 5 s | 913 -> 858 | 75 -> 82 | 12.2 -> 12.1 ms | 30 -> 27 ms | 35 -> 33 % | 6 (63) -> 3 (69) |
| base 28457: a spin with three tumbles, 9 s | 936 -> 884 | 82 -> 85 | 12.6 -> 12.6 ms | 54 -> 50 ms | 23 -> 21 % | 8 (85) -> 3 (60) |
| SNOWED IN: way in, title, free spins, 18 s | 929 -> 910 | 90 -> 79 | 12.7 -> 12.7 ms | 223 -> 54 ms | 46 -> 26 % | 16 (357) -> 11 (397) |
| ELVES GONE BAD, the same | 932 -> 944 | 114 -> 92 | 12.7 -> 12.6 ms | 254 -> 53 ms | 54 -> 32 % | 10 (320) -> 11 (265) |
| THE STASH, the same | 854 -> 828 | 65 -> 56 | 12.4 -> 12.8 ms | 215 -> 49 ms | 22 -> 14 % | 8 (186) -> 10 (249) |
| NOG BOMB, 12 s | 966 -> 964 | 83 -> 91 | 12.3 -> 12.4 ms | 55 -> 50 ms | 46 -> 43 % | 5 (61) -> 2 (60) |

The pictures on the screen come from the compositor, so their p95 stays near the screen's own rate at either speed. The page's own animation
frames (tiles, Santa, the bong) are the harder measure, and there the targets are only partly met:

| p95 between two animation frames | target | normal spins (base 103 / 28457) | SNOWED IN / ELVES / STASH / NOG |
|---|---|---|---|
| 1x | under 20 ms | **16.2 / 16.2 ms** | 21.5 / 21.9 / 16.2 / 16.5 ms |
| 4x | 24 ms | **45 / 37 ms: not met** | 31 / 37 / 24 / 45 ms: not met but for the STASH |

No task over 50 ms in a normal spin at 1x; at 4x three are left (60-69 ms; six to eight before). World changes at 4x still hold tasks of 250-400 ms, for SNOWED IN and
THE STASH no shorter than before (357 -> 397, 186 -> 249 ms); the pictures on the screen no longer stop for them (worst gap 49-54 ms, 215-254 before).
(The old build's p95 is not set beside these: it ran its loops at the screen's 120 a second, most of them doing nothing, so its percentile counts
other frames: 40 / 31 ms in the two spins at 4x, lower than now in number. The share of the time spent in late frames is what compares, and it is
in the tables. At 1x that share went from 1 to 3 % in the two spins: a loop that runs 60 times a second and misses once shows 33 ms, not 17.)
Without tracing, at 4x, medians of 3 runs each; the first 1.1 s of a spin is where 70 tiles fall:

| 4x CPU, no trace | time in gaps over 24 ms, whole spin | first 1.1 s | frames a second in the first 1.1 s | longest gap |
|---|---|---|---|---|
| base 103 | 33 -> 23 % | 88 -> 45 % | 24 -> 43 | 72 -> 66 ms |
| base 68 | 33 -> 32 % | 86 -> 58 % | 29 -> 38 | 69 -> 70 ms |
| base 28457 | 30 -> 24 % | 92 -> 42 % | 24 -> 40 | 78 -> 67 ms |

What is left there, of the main thread at 4x in base 68: about 43 % scripts, 25 % painting and layers, 10 % styling. By part: the board's canvas 14 %, the bong 9 %,
Santa 8 %, the scenery 5 %, the tiles' clocks 5 %, the frame's lights 3 %. No single large piece remains; to reach 24 ms at 4x the board, the bong and
Santa would have to draw less on slow machines, which would show.

Tried and dropped: Santa at half rate on a machine that falls behind (no change in late frames, so out).

## 5. Phones (`phone_mem.py`: WebKit's rules applied to the running page, at 3 px per px)
Peak of the model in MB at each step (canvases, WebGL buffers and textures, bitmaps, pictures on show, layers; sound is 27-40 MB more):

| step | budget | 390x844 before | 390x844 | 390x664 (Safari's bars) | 844x390 |
|---|---|---|---|---|---|
| loading, features screen | 300 | 205 | 163 | 155 | 150 |
| first touch: the snow wall and the board's arrival | 300 | **540** | **259** | 237 | 246 |
| board at rest | 300 | 137 | 131-149 | 139 | 140 |
| spins: a win / a big win / a 167x round | 300 | - | 152 / 167 / 281 | - | - |
| the stall (buy panel), opened five times | 310 | 183 | 191 | 166 | 168 |
| the ledger, every page turned | 310 | - | 296 | 222 | 219 |
| THE STASH, to its end | 400 | 269 | 284 | - | - |
| SNOWED IN, to its end | 400 | **587** | **334** (290 after a fresh start) | 278 | 273 |
| NOG BOMB | 400 | - | 349 | - | - |
| ELVES GONE BAD | 400 | - | 308 | - | - |

(- = not measured on the old build or at that size.) No page error, no console line in any of them; `phone_play.py` plays every mode by touch to its end
(its two failing checks ask for High Peaks' old scene and corner pieces, which this game does not have). Chrome's own count of the same page is far
higher (renderer and GPU process together 610-1,060 MB, the same for both builds): it keeps caches a phone does not.

The peak was the snow wall: its inside was a moving strip of three pictures inside the moving wall, four layers of 56-108 MB each at their
layout size (WebKit never scales a layer down). On a phone it lies still in the wall's one layer; the wall crosses in 0.64 s.

## 6. A long session
`qa/soak.py`: 60 rounds in one page, SNOWED IN, ELVES GONE BAD, NOG BOMB and THE STASH among them, counted after a forced collection:

| | after round 10 | 20 | 30 | 40 | 50 | 60 |
|---|---|---|---|---|---|---|
| desktop: script heap, MB | 11.3 | 12.0 | 11.9 | 12.3 | 12.3 | 12.6 |
| canvases, MB | 46.1 | 45.7 | 45.2 | 46.4 | 46.5 | 45.4 |
| effects' bitmaps, MB | 73.4 | 73.4 | 73.4 | 73.4 | 73.4 | 73.4 |
| pictures the page holds, MB if all were decoded | 379 | 413 | 428 | 413 | 408 | 427 |
| listeners / elements | 475 / 706 | 486 / 707 | 497 / 708 | 500 / 707 | 499 / 707 | 511 / 732 |
| phone 390x844: script heap, MB | 8.1 | 8.6 | 8.8 | 8.7 | 8.7 | 8.9 |
| canvases, MB | 13.3 | 12.4 | 11.4 | 13.4 | 13.4 | 11.4 |
| effects' bitmaps / pictures, MB | 45.3 / 41.4 | same | same | same | same | same |
| listeners / elements | 203 / 665 | 203 / 666 | 203 / 667 | 203 / 666 | 203 / 666 | 203 / 691 |

No timer left running, no page error, no console line, every round ended and the bar was free at the end, on both. Nothing on the phone grows with play. On the
desktop the listeners rise slowly (36 in 50 rounds; not traced to their owner) and the heap by 1.3 MB. The sound was not switched on in these runs; `phone_mem.py` has it at 26-30 MB, flat.

## A round the wallet still holds open
Its warming ran behind the opening screens, where nothing of the board is drawn, so a held column's light was still a first time: ELVES GONE BAD
resumed stopped for 277 ms at its first near miss. The column now waits for the features screen to go; that stop is gone (one run each way). The way in
keeps two of 250-300 ms while the features screen leaves, before the round moves. **Not measured** on a quiet machine after this change: resumed
rounds' exact gaps (Blender was building beside it; base 28457 resumed showed 120-420 ms in both builds then, none over 120 ms on a quiet machine before it).

## Files on disk
`qa/orphans.py` looks for every file under `assets/` in the scripts and style sheets (comments and the loading bar's own size table do not
count); the server's log says which files real play fetched. 25 files (1.2 MB) that neither knows are gone: the ident's letter pictures (paths since
section 1), the jackpot board, names and plaques of an earlier design, `feature_box.webp`, two smoke clips. Afterwards a jackpot, LAST CHANCE and all
four bonuses on desktop, phone, reduced motion and social mode asked for 624 files and missed none. `win/berg_4` and `berg_5` stay: only figures of
eleven characters and more reach them. The flat symbol pictures are not held twice in the sense that costs memory: the effects hold their own
bitmaps (256 px on a phone: 4.7 MB for 18), the page's `Image`s hold files that the browser decodes and drops as it likes.

## A real WebKit (`memprobe/wkprobe.py`, Playwright 1.66.1's WebKit for Windows, iPhone 12 profile, a throwaway environment)
| replay, played to its end | crashed / reloaded | console | web + graphics process, peak MB before | after |
|---|---|---|---|---|
| base 28457 | no / no | empty | 885 | 889 |
| SNOWED IN, premium 5 | no / no | empty | 1,076 | 1,078 |
| ELVES GONE BAD, midnight 0 | no / no | empty | - | 1,020 |

It confirms that the game runs clean there, not the memory: this WebKit draws in software and has none of the phone's layer rules, so the wall's 280 MB do not
show in it either way. In both builds its web process grows by about 250 MB over a bonus of two minutes and is not asked to give it back.
