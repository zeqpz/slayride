# HUD log (rework, 2026-12-22)

Owner: "Keep the same simple hud we had before just polish the hud up way more and give it some simple shading and more
smoothness optimized and easy flow." Same silhouette, order, places, sizes, plain Fredoka. Sheets are local
(`qa/shots/hud/`, not committed); tools: `tools/slayride/qa/hud_takes.py` (states x takes), `hud_arrow.py` (the arrow frame
by frame), `hud_perf.py` (cost). Scores: reads in a second / fits the inked world / weight and timing / belongs here / no AI
tell, 2 each.

## 1. How it was drawn, and what it cost
- `buildHud()` in index.html: one SVG path for the bar, one per tab, `rgba(0,0,0,.52)` with a white hairline; the spin
  hexagon and every glyph were CSS masks; ~900 lines of stylesheet in eight layers from earlier games, each overriding the last.
- Costs: `backdrop-filter: blur(10px)` on both pop-ups; `drop-shadow` filters on the lit glyphs and the armed hexagon;
  the arrow turned by writing `--arrows` in a rAF loop, repainting its mask every frame (319 paints/s and 106 rasters/s with
  the bar alone on screen); two endless animations on the bonus button at rest; `trackBars()` reading layout every frame
  while a pop-up is open; text-shadow and `filter: brightness` animated on the win. Fredoka has no tabular figures (its 1
  is a third narrower than its 0), so `tabular-nums` did nothing and a count shook sideways.

## 2. The surface - says "same bar, solid and lit"
| Take | Score | Verdict |
|---|---|---|
| A slab: 4.4 outline, soft lit edge, 4-unit lower side | 8 | right idea, thin beside the frame's ink |
| B keyline: the old white line kept all round, inside black | 6 | closest to the old bar but flat, reads as a tech panel |
| **C heavy ink: 6.4 outline that closes the gaps between the keys into black seams, one bright top edge, a deep fall of tone** | **9** | matches the frame's line weight; kept |

Readouts sit in a shallow well that follows the point and the hexagon; dividers are a dark cut with a lit edge.

## 3. The spin key - says "press me"
| Take | Score | Verdict |
|---|---|---|
| A the tabs' own dark key | 6 | calm, but not the hero |
| B white key, black arrow | 6 | loudest, but white already means ON (Rapid, Auto): it read as switched on |
| **C the same steel two tones up, a deeper side, a heavier arrow** | **9** | the hero without a new colour; kept |

Arrow timing (`hud_arrow.py`): **A wind-up 13 deg, whip to 2.6x, settle to one turn in 1.5 s, run down past upright and lean
back - 9, kept**; B even acceleration and stop - 6, mechanical; C a hard flick then a slow coast - 7, the coast looked stuck
in long bonus rounds. One compositor animation of cubic segments joined at equal speed, so it never snaps; the smear is a
drawn copy cross-faded by speed. While a round plays the key stays down and comes up when it ends; in auto play it stands up
with a stop in the arrow, because that is what a press does.

## 4. The small keys - say "clicked"
| Take | Score | Verdict |
|---|---|---|
| A the whole key drops 3 | 7 | good, but its outline slid over its neighbour's |
| B the old shrink to 93 % | 4 | opens gaps all round it |
| **C the outline stays, the key goes down inside it and out of the light** | **9** | kept, for all six (the bet's + and - are the same key now) |

ON is the white key with a black glyph; sound off is a dark key with a crossed speaker. Locked + and - go quiet after 350 ms,
so a quick round never blinks them. Phones: 41 px of screen per key, grown outward (measured 390x844: 42-50 px, was 18-28).

## 5. The bonus button and the mode pill - "open me" / "this is on"
| Take | Score | Verdict |
|---|---|---|
| **A inked rim, a dark edge under it, a hard shadow; the picture drops onto its edge when pressed** | **9** | the bar's weight and light on the same art; kept |
| B only a shadow | 6 | the thin rim still looked pasted on |
| C a white hair inside a thicker rim | 6 | a second ring round the brass one, fussy |

Idle: the endless float + bob (two animations for ever) is gone; it lies still and shoves once every 9-14 s of a quiet game
(0.8 s, wind-up, tip, settle). Still for ever scored 7 (dead beside a living scene), a slow breath 5 (never at rest).
The pill is the bar's slab in small, its mode's own colour only on the name; it opens out of the bar.

## 6. Pop-ups and the notice - "part of the bar"
| Take | Score | Verdict |
|---|---|---|
| A swings up with a fade | 6 | half see-through on the way: a web card |
| B unfolds from its foot, solid | 8 | right material, stops dead |
| C slides up whole with a fade | 5 | passes over the spin key |
| **D B's unfold out of the tab with A's overshoot (0.24 s), and folds back with a small wind-up (0.16 s)** | **9** | kept |

The blur, the glass and the 60-times-a-second layout tracking are gone: `HudBar.place()` puts a pop-up over its tab when it
opens and when the bar's size changes. The notice is the slab too; an error adds a red line inside the ink.
