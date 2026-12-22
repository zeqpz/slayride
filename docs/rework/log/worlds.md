# Worlds: takes, scores, verdicts

Score 0-2 each on: reads at game size · fits the inked world · weight and timing · belongs to this moment · no AI tell (max 10).
Sheets: `qa/shots/worlds/` (not committed). Art jobs: `art/slayride/jobs/w1_frames_wide.json`, `w1_frames_sq.json`, `w2_tiles_pieces.json`.

## 1. The world contract (`frontend/world.js`)
- `data-world` on `<html>`; `world:will` / `world:cover` / `world:did` on `document` (detail `{from, to, instant, wait}`), always in
  that order. `detail.wait(promise)` in `will` holds a transition's cover for your decoding (1.2 s at most).
- Driven from `Scene.to` (will, cover, did), `enterBonus` (will), `bonusIntro` (did), `freeSpinEnd` (will, did); `World.to(name,
  {instant})` for QA.

## 2. Frames (must say: this is another place, on the very same board)
| Take | Score | Verdict |
|---|---|---|
| snowed a-c, first prompt | 5 | the logs tinted blue: a colour shift, thrown out |
| snowed a-c, "glacier blocks, the wood is gone" | 8 / 8 / 9 | c: clear ice, every bulb the same cyan |
| naughty a-c, no margin | 7 | skulls and horns cut by the picture's edge |
| naughty a-c, frame drawn at 87 % | 9 / 7 / 8 | a: on the base frame to the pixel, dark sockets (their light is live); b moved, c dripped wax where sacks stand |
| stash a-c, no margin | 7 | 3 % off the base opening |
| stash a-c, with margin | 6 / 9 / 7 | b: a bauble for every bulb |
| nog a-c, first prompt | 6 | cinnamon where the sacks stand; read as snow |
| nog a-c, barrels and copper | 7 / 9 / 7 | b: the barrels change the outline. Its gauges and fuses stood above the window: repainted lower by hand (`nog_tops`) |
| squarer set, 2-3 takes each | 9 | naughty and nog redone once: the four sacks need a tall, level beam |
Registered by the opening's own four sides, one scale both ways (about 2 % off square at most, shared out, never stretched).
Signs: the world's name is drawn in the frame; SNOWED IN keeps the game's logo on a slab of ice.

## 3. Lights (`framelights.js`, `tools/slayride/world_lights.py`)
- Take 1, halo discs only: 5 (haze). Take 2, a baked patch per light of the wood / iron round it in the light's colour: 9, kept.
  Take 2 first covered the glass and dulled it: the glass is now left out.
- Snowed: a slow pulse under the ice. Naughty: six drawn flames on twos, a draught along the frame every 7-11 s, they duck when a
  reel slams; the skulls' eyes light in anticipation. Stash: a gleam running round. Nog: lamps breathing, fuses spitting.
- Found on the way: the base frame's unlit bulbs were drawn as dark boxes (a hole-filling bug in install_wood_frames). Fixed.

## 4. Cells (must say: what the reels are made of; must never fight a symbol)
Two takes a world; the calmer middle won (snowed b, naughty a, stash b, nog b, base a). Contrast for all 18 on all 5:
`tools/slayride/qa/cells_contrast.py`, lowest 23 (XFS on nog), nothing under 18. On parchment a faded symbol only turned paler, so
while a win is lit the paper goes dark too. The glass sheen over the reels is gone.

## 5. Sacks
- Take 1, bigger only: 5. Take 2, cleaned cloth + heavier ink + a pale edge outside it: 7, read best but as a sticker. Take 3, the
  same without the edge: 9, kept. Name plates: a blank plate of each world's material with the name as real text.

## 6. Transitions (`worldtrans.js`)
Why the old snow stalled: it was drawn by the page's own thread, the very thread that was busy changing the scene, so it froze on
whatever it had last drawn; the flakes were aimed at the lowest spots and thinned out towards the top, so the top was never buried.
| Take | Score | Verdict |
|---|---|---|
| snow 1: wall of powder clouds on the compositor | 7 | covers, but went still while the scene changed |
| snow 2: + clouds tearing past inside, without end | 8 | their cut edge showed at the wall's joins |
| snow 3: + thinned out toward both joins | 9 | kept |
| gate: doors, slam, two chains, burst, swing open | 9 | first take; edges showed as it shivered: 14 px bigger |
| lid: falls on its hinges, bounces, coins jump | 9 | first came up with a bare green panel: pictures now painted before it moves |
| nog 1: drops over the pour | 6 | only their outlines showed, like holes |
| nog 2: specks inside, drops only ahead of it | 8 | kept |
| turn, ice: shards grow from the feet up | 9 | kept |
| turn, iron / crate: four sides slam on, logs knocked off | 9 | sparks came before the slam on a busy machine: now timed from the animation's real start |
| arrival: title thrown off, board drops in | 6 -> 9 | an empty half second, then the board jumped to a smaller size: laid out and painted ahead under the title; things in flight no longer count in fitToScreen |
Times (1200x675, other work running): covered 0.65-1.2 s after the call (decoding included), clear 1.5-2.2 s; phones 0.6-0.9 / 1.4-1.7 s; reduced
motion a 0.5-0.8 s fade. Title to finished board about 1.9 s. Rapid and Skip swap the frame without the turn.

## Rejected
The naughty list's zoom, the gift wrap, the swipe bands and the flake pile, and their pictures (3.1 MB) are gone. The zoom was the
owner's own ask on 2026-12-16; the brief now bans a zoom of a still.

# Round two (no new pictures: everything cut from what was drawn)
| Element | Take | Score | Verdict |
|---|---|---|---|
| avalanche's inside | 1: each row's own colour drawn out | 3 | lines from edge to edge: blinds |
| | 2: the avalanche's front stacked over itself, wrapped round | 6 | right drawing, a hard cut where it met itself |
| | 3: the same, cut from the middle of four turns, shadows between the fronts, lit drifts cut from it passing faster | 9 | kept |
| passing drifts | old loose clouds / cut lobes with no drawing in them / lobes cut from the wall itself, inked round | 4 / 2 / 8 | third kept |
| the first second | an omen per world, from the symbols' act: gust, blue bulbs, ice at the corners (kept: the board comes back with those corners iced) · lights dying one by one, dark, two blows · three knocks and coins · rising shudder, drips over the edge | 9 | first take showed the wall while it waited |
| NOG BOMB on the board | nog runs down the frame only and leaves the still behind it, .8 s, begun while the screen drains | 9 | its peeping drips jumped once: fixed |
| free-spins sign | ice slab / iron plate (NAUGHTY LIST's sign, its lettering plated over from the gate) / green in brass | 9 | iron first showed a ring of rust twice: recut |
| ram horns, upright phones | tips curled in, thickness kept | 8 | inside the screen at 390 |
- Pictures are fetched and decoded from the round's start (a bought bonus: from the press), the wall is painted during the omen, the
  title ahead under it.
- Measured in the page: the wall starts to leave 70-200 ms after it covers the screen.
