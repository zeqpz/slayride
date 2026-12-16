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
