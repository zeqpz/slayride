# Effects and symbols: the takes (2026-12-22)

Scores: reads in a second / fits the inked world / weight and timing / belongs here / no AI tell, 0-2 each. Pictures of every
take are rebuilt with `tools/slayride/qa/fxsteps.py` (exact milliseconds on the real board) and `capture.py` (real rounds).

## 1. The Christmas Bong (says: "this whole column is now xN")
| Take | Score | Verdict |
|---|---|---|
| Smoke A: Mantaflow column in a tube (`smoke_sim.py tube_a`) | 5 | whipped cream; fills the glass solid, hides that it is glass. Rejected |
| Smoke B: drawn inked column, scrolled as a loop in swaying slices behind its own rolling head | 9 | curls and hatching as in the concept. Kept |
| Number A: rides the smoke up, settles into place | 7 | does what was asked but the last hit is 25 px: no weight |
| Number B: shot out of the water by the smoke into the lip - snow and cloud blown off - and hammered back down into place | 9 | one chain of cause and effect, two hits, the number is the hammer. Kept |
| Number C: flies in from the camera | 6 | biggest, but it leaves the glass; belongs to any slot |

Glass: keyed from flat magenta as real see-through glass (neutral foreground: the key solves alpha exactly), cut into lip /
tube / belly, the tube repeats with cross-faded joins, nothing is stretched. All of it is one canvas per bong, `draw(t)`.

**Redone the same day on the owner's correction** ("the bong shading should be more simplified, the lights should be animated, the
smoke should be dynamic and render"): look = `docs/rework/concepts/bong_simple.webp`.
| Part | Takes | Verdict |
|---|---|---|
| Glass | A keyed inked glass (above) · B flat: see-through mint, one darker side tone, two white highlights, even ink, drawn by the page at the size shown | B, as the owner's drawing; crisp at every size, no atlas |
| Numbers | A carved, textured ice · B flat chunky ice with a white bevel, MAX hot under snow | B, one sheet cut from the new lettering |
| Lights | chase on/off per bulb with halo; the wire itself is slack now: every turn and bulb hangs from it and whips with the landing and the slam | kept |
| Smoke | A one sim, vortex 2.6 and lift 9: grains, then a straight pillar (rejected) · B feed circling the belly, five breaths, lift 5: fills the belly, corkscrews up the bore | B, three seeds, ray-marched in three soft tones |

## 2. The Lighter's fire (says: "these nine cells are burning")
| Take | Score | Verdict |
|---|---|---|
| A: one drawn blaze over the whole area, small fires jumping ahead of it from the contact | 9 | one big shape with small ones in front; the symbols char, burn through with a bright edge, the cells stay scorched until the new tiles have fallen. Kept |
| B: a small fire in each cell, catching one after another | 7 | clear spread, but nine equal campfires in a grid |

## 3. The crackers (says: "it held THIS symbol, and here are all of them")
| Take | Score | Verdict |
|---|---|---|
| A: two tugs - one that gives nothing, one that splits the paper - a held tremble, SNAP | 9 | the refusal sells the bang. Kept |
| B: one long pull | 6 | the split creeps in at 430 ms and gives the snap away |

The halves fly on different arcs, torn paper brakes in the air and flutters, the held symbol is thrown at the player, hangs and
breaks into one for each cell it lights. The gold one is a third bigger, foil and velvet, and sends stars to every cell.

## 5. The win act (says: "these, together, paid")
| Take | Score | Verdict |
|---|---|---|
| Before: a glow box behind each tile, bloom, ring, shine and stars on each, all at once | 4 | web glow; everything lights on one frame |
| A: gold-and-cream sunburst behind each symbol, lights strung round the cluster | 7 | the string is ours; the burst out-shouts the symbols (a hollow Q disappears) |
| B: the tile turns to wrapping paper (red, green under a red symbol) with one quiet darker burst, lit from the middle outward | 9 | every symbol pops off it; the bulbs chase round the cluster until it breaks, in the order it lit. Kept |

The page's own shake and 1.44x punch on a lit tile are gone: the symbol's clip does the acting.

## 6. The win screens (says: "this one is bigger than the last")
| Take | Score | Verdict |
|---|---|---|
| Before: flat yellow discs in one sheet for every tier | 3 | same burst four times; froze 0.6 s at BIG, seconds at MEGA |
| A: Blender coins (Santa's own two faces), 40-62 px, art as it is | 6 | right movement, read as brown buttons against the night |
| B: polished a stop brighter, 54-84 px, three ghosts while quick, bounce on the plate; BIG pops, MEGA goes widescreen with two cannons and paper, EPIC adds a spout, streamers and coins past the lens, TOTAL a slam and two fountains in gold paper | 9 | kept |

The stall was first use and live filters: `blur()`/`brightness()` on the slam, two drop-shadows under 4 stacked 2x pictures,
`hue-rotate` loops on the splash and plate, a masked sheen on each, and a 50-frame 640x360 sheet decoded at the hit. All gone;
the screen is painted once, unseen, under the feature cards.
