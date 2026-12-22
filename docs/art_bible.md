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
Santa's live rig (v4, 2026-12-22, `tools/slayride/chars`): one skeleton, and SLOTS that swap drawings on it the way a
cut-out animator does - seven heads (away, look, front, peer, laugh, blow, roar), fifteen hands, five Brutus heads and five
whole-body key drawings (lean, laugh, rain, rodeo, whip), every one an edit of his own master so he stays the same man. He
faces the reels now; the master's head (drawn looking the other way) is how he looks down at Brutus.
- Pipeline: `cut_acts.py` (drawings -> pieces) -> `char_rig.py` in Blender with `santa_rig.py` (bones, weights, slots, springs)
  and `santa_acts.py` (every act, pose to pose) -> `pack_rig.py` -> `assets/santa/rig`. Look at any clip with `sheet.py`.
- Hands: the page mirrors him, so judge them on screen. Raised arm = his right: palm to us, thumb on the viewer's right and the strap
  on his wrist; back to us, thumb on the viewer's left and the watch's face. Every hand is the size of the one that holds the leash
  (28 art px to a finger); a new drawing is measured in `hands.py` ROW and checked with `check_hands.py`.
- A single coin is always flicked off his thumb: it lies there against open sky for half a second, hops, the thumb goes under it, one
  frame of snap - and what flies off is the same coin.
- Never two drawings of one thing at once: a drawing is CUT for another on the fastest frame of a move, both at the same angle, under a smear of itself (`~h` / `~v` pieces: the picture dragged along one
  axis); how much smear shows is measured in Blender from how fast the piece moves. Standing still he is always sharp.
- Three tracks play at once: his body, his head, Brutus. `frontend/santaplay.js` decides what and when: small acts while the game
  waits, his eyes on the columns and on what pays, and the board's features out of his hands (lighter, cord, smoke, coins).
- The big moments are shapes with one-word names: LEAN (two scatters down), LAUGH (BIG), Y (MEGA), RODEO (EPIC: he is on the
  reindeer), WHIP (a bonus is won). A teased bonus that does not come: he looks at the board, at you, and his ash falls off.
- Outfits are the same pieces drawn again (`cut_skin.py`: snowed, stash; naughty is a recolour), packed to the same places, so a
  change of clothes is a change of atlas (`assets/santa/skin/<world>`). nog keeps his clothes and gets the mug.
- Brutus stands at Santa's far side facing out, on the chain from his fist; he turns his head to the reels and to Santa.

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

## 13. Wood-and-ice frame, Christmas lights, the elf (2026-12-17)
- Never stretch a picture. Generate art at the shape and size it is shown at (Gemini 3 Pro Image at 4K through
  `tools/slayride/orgen.py`, on a flat `#FF00FF` key where the model has no transparency), then only key it, crop it
  and scale it DOWN by one factor for both axes. Padding (transparent rows) is fine; pulling one axis is not. The old
  sleigh frames were 1536 x 1024 pulled out to 1978 x 1855 and then pulled ~11 % wider again by the board's box.
- The board's frame is rough-cut wood under snow and icicles: two posts, a top beam with the logo's sign board, pine
  sprigs and pinecones, a bottom beam with holly, and a string of 42 C9 bulbs (red, green, gold, blue, warm white) all
  round it (`frame_wood_wide_4k.png`, `frame_wood_sq_4k.png`; `tools/slayride/install_wood_frames.py`). Its opening is
  drawn to the board's glass shape (1.631:1 wide, 1.201:1 squarer), so the board's box is the picture's own shape.
  Santa's sacks stand in the snow on the top beam.
- The bulbs are lit in the drawing. Each bulb's glass is also cut out as a dark silhouette (`frame_*_bulbs.webp`), and
  `framelights.js` draws those over the bulbs to switch them off, plus a soft glow of each bulb's colour (additive) and
  a white-hot core when a bulb is driven past full. At rest they twinkle, and now and then a loose one stutters. They
  chase round while the reels fall, flash over and under each column as it lands, blink for a win (faster for more
  wins), send waves round the ring for a multiplier, run a fast chase for a feature, strobe through the colours for a
  big win, beat like a heart in anticipation, sag dim on a loss, chase slowly through a bonus, and light up round a
  sack as coins drop into it.
- The cabin's long diagonal neon tube on the upper roof is gone; the roof there was repainted from the plate's own
  crop (`roof_neon_off.py`).
- The figure passing the cabin's big window is an elf seen as a shadow (`elf_shadow.py`): pointed hat, ears and a
  round belly, eight walking frames and two still ones (turning to the window, raising a bottle). It is a soft dark
  silhouette on the lit panes, never a drawn cartoon.
- Santa's handful: when two coins or more go at once, and for the mystery box's top-up, Santa hefts a fistful of coins
  and lobs it underhand (`toss_many`, `fore_r_many`). The coins leave his palm together, in a little spray, each on its
  own arc into its sack. A lone coin is still flicked off his thumb.

## 14. Normal skies, live backgrounds, win art, the handwritten list (2026-12-17)
- No rings or spirals in any sky (owner: "the spinning circles are weird and obnixious just make the backgrounds all have
  a normal sky"). Each plate's sky was redrawn as a Gemini 4K edit of the plate (`sky_normal.py`): the base scene a dusk
  (night blue over a rose and amber afterglow, a few stars), SNOWED IN an overcast storm, NAUGHTY LIST a starry
  midnight under its moon, NITRO a winter sunset, SANTA'S STASH a teal night. The base plate keeps every pixel that is
  not sky (its layers are cut from it); the bonus plates are the new drawings whole. The drifting clouds lost the old
  red sky's rim (`dusk()`).
- Every background moves. SNOWED IN really snows: its painted streaks are gone and the snow falls live - thicker,
  bigger flakes on a hard slanting wind, and driven snow drawn as pre-smeared dashes (`skyfx.js`, BLIZZ). The bonus's
  "you won" screen stands on the bonus's own live scene (`.bonusintro.live`, `html.biwall`), never a still picture.
- Every win headline (BIG, MEGA, EPIC, TOTAL) stands on the same ice splash in TOTAL WIN's colours - a deep navy middle
  ringed with pale ice shards, snow and icicles (`assets/win/splash_ice.webp`; MEGA's two-line lettering on a rounder
  copy of the same ice, `splash_ice_round.webp`). One colour for every tier (owner: "get rid of the color idea make them
  all have the same color / background as the total win"); the lettering itself is unchanged. Each is shown whole at its
  own shape, wholly above the figure. The figure stands on an ice plate picked from four lengths for the figure's own
  shape (`plate_1-4`, made by repeating a run of its own middle, `install_win_art.py`), never pulled to fit.
- The bonus's how-it-works is a handwritten list: a sheet of old paper with a holly sprig (`assets/list/`), the rules
  numbered in blue ink in Slay Hand, a font traced from a hand-lettered sheet (`hand_font.py`), the numbers and
  figures in red, sized to fill the sheet.
- The buy menu's pictures are plain: flat colours, bold even outlines, one subject on a flat ground with a few
  snowflakes, like a screen print - no glossy, over-detailed rendering (owner: "simplify them more and make them less
  like AI"). The titles (`logo_*.webp`) are unchanged.
- Re-running `install_art.py` would put back the old menu pictures and plates: these installers (`install_win_art.py`,
  `install_boxes.py`, `sky_normal.py`) are the source now.

## 15. The bonus worlds on the board (2026-12-22)
(Replaces section 11's snow, list and gift-wrap transitions.) Each bonus rebuilds the board in its own material: SNOWED IN glacier
ice, NAUGHTY LIST Krampus's iron with chains, skulls and candles, SANTA'S STASH a green and brass treasure crate, NOG BOMB an oak and
copper still running over. Frame, sign, reel cells, the sacks' name plates and the lights all change; the opening, the sacks' places
and the board's size never do.
- **A world's frame is an edit of the base frame** and is laid over it by its opening (`install_world_frames.py`). It may stand out
  sideways a little; above the base frame there is no room in the window.
- **Light falls on things:** every light has a baked patch of what stands round it, lit in its colour, the ink still black
  (`world_lights.py`), as strong as the light is at that moment. No free-floating haze.
- **Cells are drawn things** with a calm, even middle. Check all 18 symbols with `qa/cells_contrast.py` after touching one.
- **A transition is the world's material moving with weight** (avalanche, iron doors, crate lid, pouring nog), never a zoom, never a
  cross-fade. Pictures move on the compositor only, painted before they move; smears are baked and gone on landing.
- Takes and reasons: `docs/rework/log/worlds.md`.

## 16. Scenes in four planes (2026-12-22)
Sections 10, 12 and 14 describe the scenes before this pass; the pictures and scripts they name (layers.js, skyfx.js, scenefx.js,
`bonus_wall*`, `scene/layers`, `plate_<k>`) are gone. Every world is now FAR (soft), MID, STAGE and NEAR, painted at 4K, built by
`tools/slayride/scene/` and played by `frontend/scenery.js`; places and numbers live in `tools/slayride/scene/worlds.py`, the takes
and measurements in `docs/rework/log/scenes.md`. What still holds: nothing stretched, normal skies, planes never slide or bounce,
every background alive.
