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

## 7. The figures - "you won / this is your bet"
- Digits are Fredoka Bold's own, set to one width (`hud_font.py`, a 1.7 KB file): a count no longer shakes.
- WIN holding a win: A type alone 6 (no livelier than the balance); B the key's steel behind it 6 (read as a button);
  C white plate 5 (reads as switched on, flashes at every line); D gold figure 6 (the owner took yellow off the bar on
  2026-11-26); **E a quiet light in its slot, white figure, a 1.1 pop - 9, kept**. A landing win strikes the slot in its own
  line's colour (opacity only; the old one repainted a glow on the figure for 0.9 s).
- Motion blur (brief 3e): a win flying down drags three faint copies 9 ms apart, gone as it lands; digits that change this
  frame are smeared up and down, sharp again when only the last one moves. No live filter.
- Bet: **the old figure rolls out the way the button points, the new one rolls in behind it (0.17 s) - 9, kept**. The whole
  figure nudging (6) and the old scale bump (5) were tried in code first and did not say which way it went.

## 8. The free-spins counter
The red sign and its glacier letters stay (owner, 2026-12-10), so only its motion is reworked. It used to fade in and out
with two short chains hanging from nothing. Now it drops from over the screen on chains that reach it, swings, settles, and
they run back up; at the end they haul it out. The count stamps down (0.34 s) instead of swelling to 1.75x.

## 9. World tones
Twelve tokens a world, `html[data-world]`: ice blue, cold iron with violet, chest green, burnt barrel wood. Full strength 7
(another bar), the spin key alone 6 (half done), **three quarters over the base steel - 9, kept**. Eased over 0.7 s on the bar
only (typed custom properties on `.bottom`, so nothing else on the page is restyled); cut on phones, under the transition.

## 10. What it costs now
`hud_perf.py`, medians of interleaved runs, before (2e27cd3) against after, on the 165 Hz desktop with other jobs running.

| The bar alone on screen (3 runs) | before | after |
|---|---|---|
| at rest: style recalcs / frames drawn a second | 165 / 165 | **0 / 0** |
| at rest: main-thread style + layout + paint | 185 ms/s | **7 ms/s** |
| arrow turning: paints / rasters a second | 495 / 165 | **0 / 0** |
| arrow turning: main-thread style + layout + paint | 352 ms/s | **25 ms/s** |

| The whole game | before | after |
|---|---|---|
| no throttle, at rest (3 runs): frame p50 / p95 / worst | 6.9 / 19.8 / 42 ms | 6.2 / 8.7 / 22 ms |
| no throttle, at rest: main thread, style | 668, 151 ms/s | 517, 61 ms/s |
| no throttle, a spin: p50 / p95 / worst | 24 / 93 / 741 ms | 6.6 / 19 / 81 ms |
| 4x throttle, at rest (5 runs): p50 / p95, style | 36.7 / 74 ms, 151 ms/s | 38.1 / 75 ms, 46 ms/s |
| 4x throttle, a spin: p50 / p95 / worst | 106 / 362 / 782 ms | 56 / 420 / 644 ms |

The bar's own numbers are firm. The whole-game spin rows swing a lot from run to run (3-5 runs beside other workers' jobs),
and at 4x the rest of the game fills the main thread, so the bar cannot show there: read them as "no worse".

## Checked
1600x900, 1200x675, 1024x768, 800x450, 400x225, 390x844 and 844x390 (phone); $10,000,000,000.00 and 10,000,000,000.00 GC with
a 26.7M win and the top bet; a press, Space, a second press during a round, auto play started, stopped on the spin key; Rapid;
both pop-ups, a dragged slider, Escape and focus back on the speaker; a win screen and the bar's return; a finger on the phone
sizes; reduced motion; a replay of base 28457. Console clean in all of them.

## The bonus button, second round (2026-12-22)
- Owner: more aesthetic, on the level of the rest, no word on it. Now the game's own snowed timber (the sign the logo hangs on, its middle
  taken out so its ends meet in a round, inked again) with Santa's sack bursting out in front. Two pictures: the plaque stays nailed, the sack
  swells from its foot under the pointer, is squashed by the press and gives its shove now and then. Its name stays for screen readers.
- Built from drawings already in the game by `tools/slayride/bonus_btn.py`; sizes and states: `qa/bonus_btn_shots.py`.

## Menus step aside, and the sound box (2026-12-22, evening)
- Bonus and information menus: the game behind is blurred, and Santa, the board and the bar fade out while one is open and come back when
  it closes (`qa/menus_aside.py`, `qa/panels_shots.py`). The blur is a small picture made beforehand, not a live filter.
- The sound and music box opens straight above the bar; it may overlap the scene.

## Every amount as it is (2026-12-24)
- Engine's reviewer: the balance always with exactly 2 decimals, every win with up to 4, never rounded or cut, the replay included.
- The landed figures were already exact, but every count on the way ran in whole cents: a bonus paying 1.952 had its WIN jump back to
  1.95 on the next count, and a cluster worth 0.288 stood at 0.14 before its multiplier. A count now runs in the decimals of the win it is
  going to, from its first frame (`winRun`). Yen, won, rupiah, dong and Chilean peso had no decimals at all: they have 2 now.
- In a bonus the bar's WIN stood still while a spin was paying (the event carries the spin's win, not the round's): it climbs with it now.
- `qa/money.py` reads every figure on every frame of a real round and compares it with the book, in exact decimals. Passed: 40,320 amounts in
  24 currencies; replays of the base game, all four bonuses and a jackpot; live spins; phone, social wording and yen. The build before fails it.

## The new name: HOLLY HAZE (2026-12-24)
- "Slay Ride" was already on the platform (Engine's reviewer); the owner picked Holly Haze from four. Folder, repo and code names stay `slayride`.
- Four logo takes (`art/slayride/jobs/h1_logo_holly.json`, $0.29): the one-line one kept, as its letters are as tall as the stacked ones' on the
  sign and the smoke covers none. The wreath O is lifted from near-black green so it reads as a letter (`install_logo.py`).
- Seen on the sign and the opening cards at 1200x675, 400x225 and 390x844; `qa/intro_cards.py` passes at all 18 sizes and in social wording.
