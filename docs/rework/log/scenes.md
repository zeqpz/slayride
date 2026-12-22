# Scenes log (rework, 2026-12-22)

Owner: "focus on the backgrounds, lay them out better: animated foreground like moving bushes, snow blowing slightly, something
slight / santa and an area that blends with where he is standing / mid ground which is houses and any accessories / and the
background with snow etc. It also needs to be reanimated and optimized way more", and "realistic blur / dynamic blur to movement
... slight blur in the background and a dynamic glow blur". Sheets are local (`qa/shots/scenes/`, not committed). Scores: reads
in a second / fits the inked world / weight and timing / belongs here / no AI tell, 2 each.

How it is built: `tools/slayride/scene/` - `worlds.py` (every place and number), `build.py` (plate, lights, clouds, lamps from the
painting and its two edits), `kit.py` (plants cut off magenta), `windrig.py` (Blender: rigs, gust and calm clips), `stage_ref.py`
+ `stage.py` (Santa's ground), `pack.py` (atlases, scene.json), `phone.py` (flat pictures). Played by `frontend/scenery.js`.

## 1. What was wrong
- Three scripts (skyfx, layers, scenefx: 1,700 lines, most of it left from earlier games), five canvases, two 3840 x 2160 copies of
  the base picture held at once, a masked sky, invisible 16 x 9 "sign patches" and a dead neon sign still being timed.
- The sleigh, signpost and village stood behind the reels; the left third had an empty yard; nothing was near us; Santa stood on
  a strip of snow that did not belong to the picture. Flakes were blurred round dots, the smoke a stack of cotton balls.

## 2. The base stage - says "Santa's yard at dusk, and you are standing in the bushes"
| Take | Score | Verdict |
|---|---|---|
| p1 a: the locked layout, near plants out, props told where to stand | 6 | sleigh half behind the frame |
| p1 b | 7 | the same, lantern under Santa's hat |
| **p2 a: taller post, lantern over his head against open sky, village moved into the gap** | **9** | kept; the sleigh is then cut and set in the visible yard |
| p2 b | 7 | cloud behind the lantern |

Two edits of the kept picture (moving things taken out; every light out) line up on it to 0.01 px, so the clouds, the lantern
and every light are cut from what actually differs - no hand masks, no glow stuck in a cut-out.

## 3. The near kit - says "right in front of my nose"
Complete plants on magenta (whole stem, nothing hidden), then planted: cutting them out of a painting would leave holes behind them.
| Take | Score | Verdict |
|---|---|---|
| plants a | 8 | thinner snow; used for variety |
| **plants b** | **9** | heavier snow, better holly |
| drifts a, b (curling crest) | 4 | read as ocean surf: thrown out |
| **drifts c (rounded shoulders)** | **9** | kept, recoloured into each world's light |

First layout covered the door, Brutus and the sleigh (5); the kept one stays under the sleigh and Santa's boots and climbs only
the far left edge (9). On a window squarer than 1.55:1 the tall plants beside Santa step out.

## 4. The wind - says "a gust just went by"
Blender rigs: a branch chain from stem to tip, a loose chain per twig, leaf and berry bunch, bone-heat weights; the main chain is a
driven spring (stiff root, loose tip), the rest Jiggle Physics, baked. Two clips a plant: `calm` (8 s loop) and `gust` (3.5 s: gives
into the wind, bends hard, holds and shivers, swings back past rest, rings down). The page starts each plant's gust when the front
reaches it, so nothing repeats and nothing moves together. 32 plants rigged, about 2.5 s each.

## 5. Air
- **Snow:** three sizes, drawn flecks with an ink edge. Far snow falls only where the far plane shows and lands on the far field.
  Each flake is worked out on the graphics card; a gust pushes it column by column as it crosses.
- **Ground powder:** four drawn wisps, drawn on from the tail and off again like a brush, running with the front.
- **Clump:** now and then a hard gust knocks one off a bough: it slides with the dipping branch, falls, bursts in six drawn frames,
  and the bough springs up.
- **Blur:** every flake, wisp and clump has smeared copies turned along its path, cross-faded by its real speed.
- **Smoke:** one drawn ribbon running up a strip that the wind lies over from the foot up; its end tears open in inked holes.

## 6. Depth of field
| FAR softness (sigma at 1920) | Verdict |
|---|---|
| 0.8 | hardly seen |
| **1.3** | the ridge steps back, every ink line still reads: kept |
| 1.9 | the village turns to mush |

NEAR has 0.7; MID, STAGE and Santa are sharp.

## 7. Light
Each light's own unlit look is laid over the plate as it sinks, and its own spread colour is added as it burns: windows with the
yard they light, two porch lanterns, the neon with its stutter, 18 bulbs (chase, twinkle, breathe), the village, the hanging lantern
(a real pendulum; its pool on the snow slides with it, gusts make it gutter). First version sank to cold glass: yellow over navy
came out olive (6). Now a fire sinks to embers (9).

## 8. Santa's ground
He was photographed on each bare plate, the artist redrew only the ground, and only what changed is used: snow (coins in the cellar)
over his boots in front of him, his shadow and tracks under him.
| Take (base) | Score | Verdict |
|---|---|---|
| 1 | 6 | red soles still showing, the shadow ran over the next drift |
| 2 a | 8 | boots under, little shadow |
| **2 b** | **9** | boots under, a pool of shadow hugging his feet: kept |

The other worlds kept their first take.

## 9. The bonus worlds (two takes a stage; b kept in all four)
| World | FAR | MID | STAGE | NEAR | Its own life |
|---|---|---|---|---|---|
| snowed | storm sky, lost hills | cabin buried to the eaves, iced signpost and lantern | sunk boots, steel-blue shadow | iced boughs, frozen holly, high drifts | 1,800 flakes on a hard wind, gusts every 2-4 s, smoke lying flat |
| naughty | the huge moon, dark rags crossing it | boarded cabin, violet windows, dead trees, a bucket of coal on a chain | black-violet shadow | brambles, thorn bush, black holly, coal | violet ground mist, haunted windows, the bucket creaking round |
| stash | (inside) the brick tunnel | shelves, crates, trapdoor | coins over his boots | coin heaps, jars, presents, a tied sprig | two lanterns and four baubles swaying, dust in the light, a coin slipping down the heap, glints |
| nog | burning sky, sinking sun | the distillery, leaking barrels | plum shadow | frosted reeds, thistle, cattail, a keg | embers instead of snow, black smoke, furnace windows |

The barrels are from take a, cut along their outline; the sleigh is one cut that fits all three snow worlds.

## 10. Cost, before and after (`tools/slayride/qa/scene_perf.py`: headless Chrome, 1600 x 900, the game at rest; 5 runs before, 4 after, in turn)
The machine was shared with other workers, so single runs swing by a third and one pair on each side came out negative; medians. "Its own share" is the same build with and
without its scenery scripts, run by run.
| | Before | After |
|---|---|---|
| Whole page, main thread | 726 ms a second | 321 (the HUD's rework, merged in, is part of this) |
| **The scenery's own share, main thread** | **about 270-340 ms a second** | **about 60** (its script: 20) |
| The scenery's own share, page process / GPU process | about 540 / 650 ms a second | about 80 / 155 |
| SNOWED IN, whole page, main thread (1-2 runs only) | 536 | 297, on 1,800 flakes |
| Canvases for scenery | 7, 23.2 MB | 2, 13.4 MB |
| Pictures held for the base scene | 84.5 MB | 29.8 MB |
| Fetched for the base scene | 5.9-7.5 MB (4K plate twice) | 1.1 MB (2.3 MB with Santa's smoke clips) |
| All scenes on disk | 11.0 MB | 8.8 MB, phones' own pictures included |

A world is fetched and on the card in 80-150 ms from the cache (`world:will`), swapped on `world:cover`, and its textures are
deleted on `world:did`. One 30 fps clock sleeps between ticks; nothing is drawn behind the reels, under Game Information or the
Bonus menu, or in a hidden tab. A lost graphics context comes back by itself.
The canvases keep their last frame, so nothing shows empty when Chrome rebuilds its layers.

## 11. Checked
1600x900, 1200x675, 1024x768, 1920x800, 800x450, 400x225; phones 390x844 and 844x390; replays premium 5, midnight 0, fillup 0,
nitro 0 played to the end: in and back out, no console line. Reduced motion: one still frame.

## 12. Left out, and why
- Crows for NAUGHTY LIST: no art (the picture budget closed); the chain and bucket carry that corner.
- The bonus worlds' stage ground is a first take each; redo only if a second look asks for it.
- An image-based near plane cut from the painting: rejected, every cut leaves a hole behind a moving branch.

## 13. On the finished game (merged with the worlds, panels and the new Santa)
- **The contract:** scenery.js follows `world:will / cover / did` only; the plate, the planes and the weather swap in one step on
  `cover`, and loading starts already at `WorldTrans.early` (a round that holds a bonus, a bought one). Nothing of the old plates is left.
- **Santa's feet:** his big acts are drawings with a stance of their own, and the old drift, cut round one stance, showed scraps of
  hooves when he rode off. Now the snow (the coins) the artist pushed against a boot is one piece, laid over whichever feet are down,
  pushed up as they land. Procedural heaps of lumps instead: 4, read as cauliflower; thrown out.
- **The free-spins sign** hangs over his head, its foot on his hat's top, in every world and at every size.
- **The board shrank and grew as every win screen left:** the page's fit read the bar's return slide as page height. It counts what is
  laid out now. Santa was resized with it eight times and blinked out; he is seated once, to the board at rest.
- **NOG BOMB in a replay** went home before its win was counted, the nog running down over the figure; it leaves after it now.
- **Drips:** water off the warm eaves (base, NAUGHTY LIST), cream off the still's (NOG BOMB); SNOWED IN is frozen hard. Embers are
  orange now, they read as snow.
- **Proof:** `tools/slayride/qa/world_proof.py` plays a real book and writes down every state of the page (world, plate, scenery, frame,
  outfit) with the frames of each change. premium 5, midnight 0, fillup 0, nitro 0 at 1200 x 675 and midnight 0 on a phone: never a
  mixed state but the frame's own turn on the board; console clean; only the base world held at the end.

## 14. Details pass (looked at still, at full size)
- **A bonus's title:** the board steps aside there, but the scenery still left the reels' place empty: a cloud ended on a straight edge and no snow
  fell in the middle. The hole is only there while the board is (`aside()`).
- **SNOWED IN's sky** had two more box edges, both in the pictures: painted clouds cut by the rect that takes the moving ones out (the whole
  sky is the clean edit now), and a corner of hatched sky carried along by the drifting cloud (`cloud_not`).
- **The title's list:** both sheets carry the same inked holly and an ink outline (`ink_papers.py`; the wide one's was glossy, the tall one had a purple
  hair round it), and every item starts on one straight edge, right of the leaf.
- The gold hairline along the widescreen bars is gone.
- **The pop-out (400 x 225):** the list came out as 5 px writing. It is left out under 300 px of height and the title takes its room.
- **NAUGHTY LIST's logo** was a fifth smaller than the other bonuses' (a leftover rule).
- **A replay's end:** the card covered the last board half a second after it had fallen into place; it waits a second now (0.4 s in Rapid, not at
  all once Skip was pressed).
- `install_win_art.py` writes the bare sheets to `art/slayride/papers/` and has `ink_papers.py` finish them, so a rerun keeps the inked paper.
- `phone_play.py`: two checks still described the first build (corner pieces loose over the picture, no snow layer); they hold the phone to what
  it has now: one snow layer at 1x, everything else painted in.
- **"Tap to continue"** on a win screen stands in the middle of the widescreen bar at every size (it lay across the edge of a phone's thinner bar), and
  in the pop-out the iceberg is a little smaller, clear of it.

### Full test of the merged build (2026-12-22)
Replays base 28457 and 68, premium 5, midnight 0, fillup 0, nitro 0 to their end; book 68 also in reduced motion, Rapid and with Skip; seven window
sizes; every bonus title; GC wallet; the social wording in 2,864 texts; 30 checks of the panels; `phone_play.py` by touch; `soak.py` 30 rounds with
all four bonuses (heap 9.4 -> 11.9 MB); `phone_mem.py` at 390x664: at rest 139 MB, highest 312 MB (NOG BOMB, budget 400). No page error and no console line
in any of them. `phone_play.py`'s two outdated checks pass since they were brought up to date (run up to NOG BOMB; the modes after it passed before).
