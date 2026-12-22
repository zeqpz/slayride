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
| Smoke | A strong vortex: the sim broke into grains · B strong lift: a straight white pillar · C feed circling the belly in five breaths, in a bore open below so air is drawn through it: fills the belly, corkscrews up, thins | C, three seeds, ray-marched with self-shadow in three soft tones; the breath out of the lip is a sim of its own (two takes; a piped jet and a still ball were rejected) |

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

## 4. Symbols (all 18, four clips each; `tools/slayride/qa/symsheet.py` lays every clip on one page)
Judged before: every landing the same squash with the same two grey discs; every exit the same freeze-and-shatter in ice, whatever
the thing was; wins a shared pop under clip-art stars; idles still but for a star. K and the stash jar grey out at 60 px.

| Symbol | Win act | Made of (landing, exit) |
|---|---|---|
| Brutus | head down, trembles, tosses his antlers, snorts | fur: sinks and springs; goes in tufts |
| Whiskey | leans back, tips right over and pours, swings upright, a burp of a drop | glass: rings; shards and whiskey |
| Stash jar | rattles, squeezes, the heap pops, smoke rolls off it | glass; shards and buds |
| Eggnog | sloshes left, right, swells, burps cream and bubbles | china; mug pieces and nog |
| A | left foot, right foot, both: a stamp dance that jolts its snow off | gold: thuds and is still; heavy pieces |
| K | pulled out long, trembles, let go: snaps back, the pom-pom whips | knitting; pieces and loose yarn |
| Q | gathers, shakes like a wet dog, stands puffed up | fur; tufts |
| J | strains, cracks in pieces, hangs, freezes shut again | ice, the only one that still ices over |
| 10 | shivers, jumps out from under its snow, lands clean | candy and snow |
| Lighter / crackers / bong | flick / a strain that will not give, a gold spin / a rip with smoke out of the lip | steel / paper / glass and water |
| FS / XFS | tossed and flipped twice / wound back and spun, blurred | gold / steel |

Scored per symbol on the sheets, the shipped clip against the new one: the shared pops and wobbles 3-5, the new acts 8-9; the exits
4 (everything ice) against 9 (by material). Second pass after looking at the first: the whiskey poured out of the wrong side and
the snort came off Brutus's antlers (moved to the neck and the nose), the jar's smoke and the A's snow were squashed flat against
the clip's box (the act made smaller, the snow thrown sideways), half the clip-art stars on the coins and the gold cracker cut.
Shutter: Blender's motion blur at 180 degrees on the win and the exit, shut on the frames where the whole symbol swaps for its
pieces (the first pass showed both, half there) and on the last two (a spin's 360-to-0 wrap smeared the rest pose).
Scatters: FS rocks round to its edge and back, XFS winds, slips a tooth and rattles; they rest about 1-2 s where the others rest
4-11 s and do not count against the "few at a time" cap. The falling smears were judged good and kept; phones now have them too.

## 7. Santa's hands on it (measured in real replays, `performance.now()`)
| Moment | Before the change | Now |
|---|---|---|
| Cracker: the cord lets go -> SNAP | 390 ms apart (the cord flew home before the bang) | 12 ms: he hauls on the second tug; if he is late the cracker trembles, held (`FX.show().gate`) |
| Lighter: the ember lands -> the fire starts | the fire started ~100-230 ms BEFORE the ember flew (his 0.9 s limit ran out while he was still getting the lighter out) | 2-3 ms after it lands, and 0.6 s sooner: he gets it out 260 ms earlier and the limit is the act's own length |
| Bong: his smoke -> the pull | 226 ms late, in the old popcorn smoke | he blows at 215, it arrives as the belly fills, in the bong's own simulated smoke |

`createRadialGradient ... r1 less than 0` in base 28457: Sacks' `star()` was given a frame time a hair before its own start. Guarded.

## 8. What it costs (`tools/slayride/qa/fxcost.py`, `fxperf.py`, `fxcheck.py`; 1200x675, 165 Hz, quiet machine)
Against polish/2026-12-22-rework (fe6b6e4), three interleaved runs, medians:
| | Main thread ms/s, before -> now | Frames/s |
|---|---|---|
| At rest | 138 -> 137 (16 compositor layers, 13 MB of canvas, both) | 165 -> 165 |
| Live spins, back to back | 444 -> 394 | 145 -> 163 |
| Base 68: two bongs, a win, a fire | 536 -> 344 | 146 -> 165 |

Longest frame: base 68 55 ms; win of 60x 36 ms (it froze 0.6 s as BIG landed); the first multiplier 24 ms (0.4-1 s before).
A bong on a phone at 4x CPU throttle: p95 12 ms, worst 42 ms. Round times within 1 % (base 68 10.36 -> 10.46 s; 1875 26.7 -> 26.2 s).
Pictures: 2.4 MB to download, 59 MB decoded (38 MB on phones, which hold one smoke take). The old 1.3 MB coin sheet is gone.
Checked in real rounds (base 68, 1875, 28457, fillup 13) normal, Rapid, Skip, reduced motion and phone: nothing left on the board,
no errors, and two plays of one book build the very same effects. A picture that fails never stops a round: the event plays on.

## Rejected on the way
Mantaflow pillar and grains, popcorn smoke in front of the glass, carved-ice numerals and inked glass (owner: simpler), number
from the camera, nine camp fires, one long pull, gold sunbursts behind the symbols, frost on every exit, brown 40 px coins.
