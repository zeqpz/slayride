# Slay Ride rework, 2026-12-22: the brief every worker builds from

Owner: "it needs alot of rework ... improve animations, dynamic animations, sounds, transitions, lag, performance and
everything else ... fix everything thats making it sloppy and come off as AI". Work one step at a time, redo it several
times, keep the best result.

## 1. The reviewer's bar (Engine, quoted in short)
- **Character:** not static, not a simple back-and-forth loop. Lively, varied, natural, and tied INTO the gameplay, not
  only reacting beside it.
- **Symbols:** idle, win and drop life with a purpose, inside the theme. More motion is not better.
- **UI and bonus:** polished and detailed everywhere, info pages and menus included. Entering a bonus is a real
  transformation - frame, background, buttons, everything - not a colour shift or a glow.
- **Originality:** its own identity; no UI or assets reused from our earlier games.
- **Polish:** core game and secondary screens at one level of quality.

## 2. What was wrong on 2026-12-22 (captures: tools/slayride/qa/capture.py)
| Where | What reads as sloppy / AI |
|---|---|
| Bonus | only the backdrop changed; same frame, tiles, HUD, Santa |
| HUD | right shape, unfinished surface: flat see-through grey, hairline outline, no depth, abrupt states |
| Info, Bonus Buy, replay, pop-ups | black rounded web panels |
| Santa | one 8 s idle loop; "big win" barely moves him in 4 s |
| Snow transition | flakes clump into pink patches, a still picture holds ~4 s, the top never covered |
| Fire (Lighter) | a blurred orange gradient blob on inked art |
| Win screen | flat yellow discs for coins; frames missing as MEGA WIN lands |
| Loading | 4 s of black before the ident |

## 3. The look: locked concepts (docs/rework/concepts/*.webp) - match these
`snowed` SNOWED IN · `naughty` NAUGHTY LIST (Santa as in `naughty_santa`) · `stash` SANTA'S STASH · `nog` NOG BOMB ·
`book` Game Information · `menu` Bonus menu. Gritty adult underground-comix Christmas: heavy hand-inked outlines of varied
weight, cross-hatching, saturated flat colour with inked shading.

## 3b. The HUD (owner, 2026-12-22, overrides the concepts' bars)
"Keep the same simple hud we had before just polish the hud up way more and give it some simple shading and more
smoothness optimized and easy flow."
- SAME silhouette, layout, order, size and plain Fredoka text. No props, wood, bells, snow or pictures on it.
- Polish: a solid, confident surface with simple shading from one light (upper left): a soft top-to-bottom tone, one crisp
  lit top edge, a darker lower edge, an even inked outline that matches the art's line, a small contact shadow; readouts
  sit slightly inset; the spin button is the clear hero. Restrained, no glow, no glass blur.
- Smoothness: every state (rest, hover, press, disabled, spinning, autoplay, skip) eases on transform/opacity, 80-180 ms, press
  is instant and settles; numbers roll without jumping width (tabular figures); the spin arrow accelerates and settles.
- In a bonus the same bar only takes a quiet matching tone (a token per world), eased over with the world.
- Lighter than before: no backdrop-filter, no box-shadow animation, no repaints at rest.

## 3c. Layered scenes (owner, 2026-12-22)
"Focus on the backgrounds, lay them out better: animated foreground like moving bushes, snow blowing slightly, something
slight / santa and an area that blends with where he is standing / mid ground which is houses and any accessories / and the
background with snow etc. It also needs to be reanimated and optimized way more."
Four planes, in every world: FAR (sky, hills, falling snow) - MID (houses and their props) - STAGE (Santa and the ground he
stands in, one continuous piece of snow with the scene) - NEAR (bushes, branches, drift crest, moving gently in place).
Planes never slide or bounce against each other; life is inside each plane.

## 3d. Santa and symbols are animated in Blender (owner, 2026-12-22)
"Remember how santa is animated and the workflow we must go through in blender to animate him and symbols." Every pose,
act, outfit and symbol clip is authored in the Blender pipeline (tools/slayride/chars, tools/slayride/blender: cut pieces ->
mesh -> armature -> weights -> keys -> baked jiggle -> fit pass -> contact-sheet QA -> pack) and played live by the
runtime. Page code only picks clips, blends them, adds small look-at offsets and times contacts. No CSS wiggles standing in
for a clip.

## 3e. Blur and light (owner, 2026-12-22)
"Add realistic blur / dynamic blur to movement animations in everything, add slight blur in the background and a dynamic
glow blur for realism."
- **Motion blur on everything that moves fast:** falling and dropping symbols, coins, ember, thrown props, whipping chains,
  flying numbers, camera kicks. Directional, along the path, its length from the real speed (about a 180 degree shutter:
  half the distance covered in one 60 fps frame, exaggerated up to 2x), gone the moment the thing lands. A slow thing has none.
- **How:** pre-smeared copies of the picture (box or gaussian along one axis, 2-4 strengths, turned to the direction of
  travel and cross-faded with the sharp one by speed), or 3-5 trailing ghosts, or Blender's own motion blur baked into
  clip frames. Never a live CSS/SVG/Pixi blur filter in motion.
- **Depth of field:** the FAR plane slightly soft (baked, about 2-3 px at 1920 wide), MID sharp or barely soft, STAGE and
  Santa sharp, NEAR corners a touch soft. Baked into the pictures, never a live filter. The ink must still read as ink.
- **Dynamic glow:** real light sources only (bulbs, windows, neon, fire, ember, candles, lit numbers): a soft baked halo in
  the light's own colour, additive, whose size and strength follow the source as it flickers, flares and dies, plus a
  little of its colour on what stands next to it. Tight and believable, never a neon haze over the board or a glow outline
  round UI.
- **Phones:** the smears and baked softness yes, extra glow layers no.

**Banned (instant fail):** glow blobs with no light source, or a gradient blob standing in for a drawn thing (fire, smoke, coins); web panels (rounded translucent boxes, backdrop blur, 1 px
borders); flat CSS/canvas circles standing in for drawn things; stretched pictures; a zoom of a still as a transition;
white or magenta fringes on cut-outs; system fonts; emoji; elements that fade in all together; linear motion;
everything starting or stopping on the same frame; words drawn on an effect.

## 4. How the pieces fit: the world contract
`frontend/world.js` (Worlds stream) sets `<html data-world="base|snowed|naughty|stash|nog">` and fires on `document`:
`world:will` {from,to} (start loading and decoding), `world:cover` {to} (the screen is covered: swap now), `world:did` {to}.
Kinds map: premium/zombie -> snowed, midnight -> naughty, fillup/stash -> stash, nitro -> nog, otherwise base.
Everybody else READS it. Assets: `assets/world/<world>/...` (frame, tiles, sign), `assets/hud/<world>/...`,
`assets/santa/skin/<world>/...`. QA hook: `World.to("snowed", {instant:true})`.

| Stream | Owns | Never touches |
|---|---|---|
| Worlds | world.js, frames and their lights, reel cells, name sign, sacks' look, transitions (`Trans`), bonus intro/outro | HUD, Santa's rig, scenery |
| Scenes | layers.js, skyfx.js, scenefx.js, assets/scene: the four planes of the base game and every world, Santa's ground | frames, cells, transitions |
| HUD | the bottom bar, spin, bonus button, FS counter plate, autoplay/volume pop-ups, notice (see 3b) | the board, panels |
| Panels | Game Information book, Bonus menu, replay card, error card | HUD, board |
| Santa | charrig.js, yeti.js, tools/slayride/chars, assets/santa, new santaplay.js | the board's own drawing |
| Effects | symbols' clips and board effects (fire, cracker, burst, win act), win screens | worlds, HUD |
| Sound | every cue, the mix, music layers | visuals |

index.html is shared: put new code in your own file, touch only your own region, keep the diff small, delete code you replace.

## 5. How to work: step, takes, pick
1. One element at a time. Write down in one line what it must say to the player.
2. Make 2-4 real takes (art: `orbatch.py --takes`; motion: different timing or staging, not a tweak).
3. Capture each with `capture.py` (sheets show real frames with times), look at every sheet, score 0-2 on: reads at game
   size in one second · fits the inked world · weight and timing · belongs to this moment of the game · no AI tell.
4. Keep the best, say why in `docs/rework/log/<stream>.md` (take, score, verdict - one line each). Under 8/10: redo.
5. Commit each finished element on your branch.

## 6. Motion rules (docs/rework/craft/*.md in full)
- Every action: anticipation (opposite way, 15-25 %) -> fast main move -> overshoot 5-8 % -> settle. Rise eases out, falls ease in.
- Overlap: body 0, head +2 f, arms +4 f, loose parts +6 f; they stop later than the body. No twins.
- Squash keeps volume and scales from the contact point. Arcs, not lines.
- Effects: anticipation -> contact (brightest) -> dissipation that ERODES in inked steps, never a soft fade. Stagger the layers.
- Holds are timing too; a held pose still breathes. The biggest change lands on the point of the moment.
- Compositor-only properties (transform, opacity) or one canvas; one shared clock; nothing loops off screen.

## 7. Hard rules
- Results come from the book. Nothing visual changes a payout, waits beyond the tempo clock (`tempo()`, Rapid, Skip) or
  hides a result. Cosmetic randomness is seeded in replays.
- Texts stay real DOM text through `T()`, in both real-money and social wording; no BUY/BET/PAY lettering inside art.
- Works at 1600x900, 1200x675, 800x450, 400x225, 1024x768, 390x844, 844x390. Phones (`window.MOBILE`): no filters, one
  full-screen layer at a time, phone-size copies of big art.
- Reduced motion keeps working. Console clean. No external requests.
- Keep the owner's earlier calls (docs/art_bible.md sections 10-14): never stretch art, normal skies, no rings in the sky,
  background plates don't slide or bounce, no text labels on effects, plain poster pictures on the buy cards, the win
  ladder stays one ice family.
- Art: `tools/slayride/orbatch.py`, model `google/gemini-nano-banana-3` (~$0.08 a picture, takes references and holds
  layout) or `openai/gpt-image-2.6-sunburst` (~$0.05, real transparency with `"background":"transparent"`). The key is
  read from the file in `SLOT_ART_KEY_FILE`; never print, copy or commit it. Whole pass capped at $25.
- Do not commit raw generations (`art/slayride/raw`), captures or keys. Commit shipped assets, job files and tools.
- No push, no upload to Engine from a worker.
