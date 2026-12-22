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
