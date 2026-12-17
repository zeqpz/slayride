# Slay Ride - art bible

Skeleton written at Stage 3 (Outline); completed in Stage 6 (Design). References: `art/moodboard/` (owner, style only).

## 1. Palette
Pine green #1E6B4A, sky red #D7263D, deep red #7A0F1E, ice blue #7FD3FF, snow cream #FFF4E0, gold #F2B705 (win accent),
ink #121014, neon violet #8E44FF (XFS / Wild accent). Final hex values and roles: `art/style_lock/palette.json` (6a).

## 2. Light
One key light, upper left 35 deg, warm 2700 K; cold blue fill from the right; red sky rim. From `art/scene_map.yaml`.

## 3. Line
Heavy black ink, varied weight (thick silhouettes, thin hatching inside), at 512 px masters ~6-8 px outer line.
Grit: hatching, stipple, drips, small ink splats. Never a clean vector line.

## 4. Shape language per tier
Lows: letters, chunky and readable, one lettering style each. Highs: objects with attitude, tilted, overlapping their tile.
Scatters: round tokens with big FS / XFS letters. Feature: characters (snowman), loud silhouettes.

## 5. Materials
Fur (Santa's trim, the green fur letters): clumped strokes. Ice: faceted, white crack lines. Snow: cream with blue
shadow notes, heavy rounded caps and drips. Glass: two hard highlights. Gold: flat yellow + orange shadow + white glint.

## 6. Typography
Display: four generated letterings (fur, ice block, snow-cap drip, doodle winter) as image glyphs. UI/HUD: the plain
bundled face (Fredoka, OFL, already in the game). No system fonts.

## 7. Do / don't
Do: ink, grit, saturated reds and greens, attitude. Don't: stock gradients, emoji, glow-border cliches, clean flat
vector cartoon (that is High Peaks), photo-real rendering, third-party characters or marks.

## 8. Characters
Santa: huge, wide, buff; round gold-tinted shades, gold chains with a cross-free medallion, rings, fur-trimmed red coat
open over a striped shirt, cigar, tattoo NAUGHTY on the forearm, black boots. Brutus: brown reindeer, mean scowl,
bloodshot eyes, green-tinted crooked antlers, spiked collar on a chain Santa holds. Snowman: lumpy, mean, jagged
coal-teeth scowl, carrot nose, bowler hat with a red band, green scarf, stick arms, a red electric guitar.
Turnarounds and expressions: Stage 6.
Santa's live rig (v3, 2026-12-16, `tools/slayride/chars/char_rig.py` + `cut_v3.py`): Santa and Brutus are each one
connected mesh deformed by blended bone weights, so joints bend and stretch with no gaps between parts; the beckoning
hand has four three-bone fingers and a two-bone thumb that curl one after another. The toss keeps its drawn coin-hold
and flick hands, dissolved in and out. Toss release frame 11 and shove armfuls 15/31/46 are unchanged.
The raised arm's fur cuff (2026-12-17) is its own rigid layer, `cuff_r`, that moves with the upper arm, drawn over the
body and under the forearm (the forearm and both toss hands hang from it). Under it the coat has a drawn hanging sleeve
and only a light pull from the arm (`arm_r_coat`, at most 0.35), and the elbow rises with the wrist so the upper arm
hardly swings. The coat under the arm used to stretch up to 17x in the toss and turn inside out; it is now at most 1.7x
in every clip (numbers and pictures in `art/slayride/work/santa_armpit/`).
Brutus (2026-12-17) is drawn at Santa's left foot, which the mirror put toward the reels, under the frame. He is shown
turned round at Santa's other side, his collar under the chain hanging from Santa's fist (`BRUTUS` in index.html: the
rig's `move` option shifts his mesh and his paws' shadows in the art, `charrig.js`).

## 9. Technical limits
Masters: symbols 512 (1024 high/scatter/feature), backgrounds 3840x2160 + 2160x3840. Transparent output keyed from flat
magenta when the model gives opaque. Budgets: `contracts/budgets.json`.

## 10. Scenes built around Santa (2026-12-16)
Santa is the foreground: every scene plate is drawn with an open clearing of snow where he stands (right of the reels),
nothing behind his body but distant pines, cabin or sky. The naughty-list scene (midnight) keeps its dead tree and the
scroll on the LEFT. How they were made (`tools/slayride/scene_v3.py`):
- `guide`: Santa's rig rest pose rendered with alpha (qa_rig) and placed on the old plate, with grey boxes for the
  reels and the HUD, is the reference picture for each scene (`art/slayride/work/scene3/`).
- Each scene is drawn twice: `s3_<scene>_a` with Santa painted in (to get the light and ground right), then
  `s3_<scene>_b` at 3840x2160 with Santa taken out. The `_b` plate is what ships (`scene/plate_<k>.webp`,
  `bonus_wall.webp`, `scene/layers/back.webp`). The cabin sits exactly where the old plate had it, so the chimney,
  window and light positions in `layers.json` still hold.
- `install` also makes `scene/layers/drift_<scene>.webp`: one drawn snow drift (`s3_santa_drift.png`) colour-matched
  in Lab to the snow under Santa in each plate. The game lays it over Santa's boots (`YETI_ROCK`, `driftUrl` in
  index.html) so his feet sink into the snow, and swaps it with the scene.
- Layers: back = the plate, Santa and Brutus = the live rig, front = the drift. There is no separate mid layer cut
  out of the plates.

## 11. Transitions (2026-12-16)
Drawn art, moved by script (`Trans` in index.html, pictures in `assets/trans/`, made by `tools/slayride/trans_v3.py`):
- Snow (SNOWED IN entry, leaving a bonus, scene changes): the drawn snowflakes fall and LAND one at a time; each lands
  on the lowest spot of the heap, with the snow filled under it as a mound, so the heap rises flake by flake until the
  screen is buried. A gust then tears it away from the left with powder clouds and torn lumps.
- Naughty list (NAUGHTY LIST entry): the drawn scroll pops up at a real size over a dimmed board and sways, the camera
  rushes into it (the scroll scaled up with a pre-smeared zoom-blur copy, `scroll_zb.webp`, fading in; the owner asked
  for this zoom), then the paper tears open and the two halves fly off with their own smeared copies, a flash and a
  camera kick.
- Gift wrap (NOG BOMB entry): the wrap sheet drops in with squash and bounce (a vertical smear while it falls), lands,
  and tears open the same way.
- Big wins and bonus intros go widescreen (black bars, `cineBars`), each headline slam sends out a ring of light, and
  the intro's ice letters drop in one at a time.

## 12. The coin's flight and the scene's small lives (2026-12-17)
- Santa's flicked coin (`Sacks` in index.html, `send`/`step`) flies as a real throw: a parabola under constant
  gravity, fitted so it leaves his thumb fast, peaks high over the board (it may pass over the sacks and the title, up
  to the window's top) and drops into its sack. It tumbles through the 8 frames of `sacks/coin.webp` by its spin rate,
  grows as it comes toward the camera at the top of its arc and shrinks into the sack, and the smeared copy
  (`coin_mb.webp`) turns to the direction it flies. A short gold trail and a few sparks follow it on a canvas, a star
  glints at the top of the arc and as it lands. The spray from a sack keeps its own physics.
- The base scene's clouds are the plate's own (`tools/slayride/scene_live.py`): the two banks and the wisp are cut
  off the sky, the rings are drawn on underneath them (unwrapped round the rings' centre and mirrored in), and
  `skyfx.js` draws them back moving. Each bank is drawn in narrow vertical strips that do not move where it goes behind
  its pines and move more toward its free end, so it stretches, rolls back and its tails ripple. The wisp and a smaller
  flipped copy cross the sky behind them. They sit on a canvas masked to the sky (`skymask.webp`), behind the pines and
  the cabin. The bonus skies get the same wisp inked in their own cloud colours (`cloud_wb.webp`, navy ink, lilac and
  cream) in place of the old flat cartoon cloud.
- Lights go OUT as well as up: `scene_cut.py` also cuts each light's unlit look (the bulb's glass dark, the panes and
  lantern glass dimmed, the neon tube dead), and a plain canvas over the glow paints it as the light drops. The bulbs go
  truly dark between chases and twinkles, the panes dim as the fire sinks, a lantern gutters, the neon dies in its
  stutters. Now and then someone inside walks past the big window: a person's soft silhouette in profile (head and
  nose, shoulders, both arms swinging in step), bobbing twice a stride and leaning into the walk, the stride tied to
  the distance walked; sometimes they stop and turn to face the window, then walk on. On the panes only; `?walk=1`
  sends one past every 5 s to check it.
- Meltwater swells on ten icicle tips and falls (inked drops). Now and then a clump of snow slides off a pine bough and
  breaks into powder as it falls. Tips and boughs are listed in `scene_live.py` (`DRIPS`, `BOUGHS`) and saved in
  `layers.json`.
- Phones (MOBILE) keep the flat plate: none of this runs there.
- The board's glows (the spin's warm pulse, the win flash) light the reel window from inside only, on the plank
  backing's own box under the frame. The board's box is much bigger than the sleigh drawn in it, so a glow round the
  box showed as a straight line across the sky.
