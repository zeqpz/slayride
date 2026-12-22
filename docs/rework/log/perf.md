# Performance (2026-12-22)

Every "before" is the merged build 1c5c617 (or fe6b6e4, where loading says so), served beside the working copy by
`tools/slayride/qa/slowlink.py`; the two are run in turn, a new Chrome profile each time (a first visit), medians. Headless Chrome on
this laptop (AMD iGPU, 120 Hz, D3D11). 4x = Chrome's CPU throttle. The mock RGS plays the same books for both.

## 1. Loading (`loader.js`, `load_perf.py`), 20 Mbps / 60 ms
| | desktop 1600x900 before | after | phone 390x844 @3 before | after |
|---|---|---|---|---|
LOADTABLE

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

REPLAYTABLE

| other first times | before | after |
|---|---|---|
| a live spin pressed the moment the features screen can be left (base 68), worst gap in the round | 324 ms | 47 ms |
| SNOWED IN's way in, first time: programs built / worst gap | 657 ms / 228 ms | 110 ms / 58 ms |
| base 1875's MAX bong, first time, START to its end | 3.85-4.3 s | 2.77-2.80 s |

The last line settles the open question from effects.md (3.7 s against 2.9 s): it was the programs being built under the show on a first
visit, not the pictures; it is 2.8 s every time now, on a slow line too.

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

STEADYTABLE

Tried and dropped: Santa at half rate on a machine that falls behind (no change in late frames, so out).

## 5. Phones (`phone_mem.py`: WebKit's rules applied to the running page, at 3 px per px)
MEMTABLE

The peak was the snow wall: its inside was a moving strip of three pictures inside the moving wall, four layers of 56-108 MB each at their
layout size (WebKit never scales a layer down). On a phone it lies still in the wall's one layer; the wall crosses in 0.64 s.

## 6. A long session
SOAKTABLE

## Files on disk
`qa/orphans.py` reads every script, style sheet and manifest for each of the 1,158 files under `assets/`: the names the code builds are
matched too. Nothing is left over: the only file nobody names is the font's licence. Nothing was deleted.
