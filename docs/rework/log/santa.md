# Santa stream log (rework 2026-12-22)

Score: 0-2 each on reads at game size / fits the inked world / weight and timing / belongs to this moment / no AI tell (10).
Sheets: `tools/slayride/chars/sheet.py` (the packed rig in the game's own player), `tools/slayride/qa/capture.py` (real rounds).

## 1. How far the rig could go, and what widened it
- v3, measured on captures: his chest turns at most 5.5 deg, the raised hand never leaves his shoulder, his head is DRAWN looking
  away from the reels; the 4 s "big win" moves the outline a few px. Pushed further the one-piece collar tears.
- Take A, wider weights and more degrees: 4/10, same outline, and a man painted looking away cannot watch a board. Rejected.
- Take B, replacement drawings in slots on one skeleton: 10/10. Kept.
- Take C (first springs): what hangs (cord, list, chain) kept frame 0's angle and stood out sideways; now it hangs from the
  drawing's own angle.

## 2. Acts (frames at 30 a second)
"v3" is what shipped before. Where only one take is listed, one take was made and kept.
| Act | Takes | Score | Verdict |
|---|---|---|---|
| idle (240) | v3: the raised "come here" hand for ever / hand on his gut, weight rolled hip to hip / the same, 1.7x the breath and sway | 4 / 7 / 9 | the raised hand was half of the statue; it is an act now |
| head: board, you, Brutus, over his glasses | v3: one drawing turned / four drawings swapped in a dip with the eyes shut | 3 / 10 | |
| cigar (150) | v3: a pull through the teeth / takes it out, holds it, rolls the smoke at the board | 4 / 9 | |
| watch, ring, scratch, stare, tug | one take each | 8-10 | tug: Brutus roars in his face, he looks at you |
| beckon | arm placed by IK: it dragged the belly hand off his body / keyed at the joints | 4 / 8 | |
| eye (118) | lean and point: the finger went behind the post / shorter forearm, pointing up at the board | 5 / 9 | |
| Brutus: snow, paw, bark, smug, rise | paw 40 px, invisible at game size / 74 px; the rest one take | 6 / 8 | |
| lighter (contact +4 f) | follow-through carried the hand behind the post / stopped short of it | 7 / 10 | |
| cracker (contact +4 f) | fist hauled past his face: a muddle / down to his chest, his whole back in it | 5 / 9 | |
| bong (contact +5 f) | the old exhale sprites: torn paper / thirteen billows rolling over each other | 4 / 8 | |
| toss, no-look toss, handful | toss by IK / keyed at the joints; the others one take | 6 / 8 | |
| lean (anticipation) | v3: rig lean / whole-body drawing | 4 / 10 | |
| BIG laugh | v3 / shaking on the spot / three gusts, folding up between them | 2 / 7 / 9 | |
| MEGA rain | arms held up / "more! more!", three heaves / the same without a whole-figure smear on the heaves | 6 / 7 / 9 | the smear blurred his planted feet |
| EPIC rodeo, bonus whip | one take each (rodeo's bucks made a third bigger) | 10 | |
| lose | v3: slump and shoo / looks at the board, at you, ash falls, "well?" | 5 / 10 | |

## 3. Outfits
snowed 10 (every drawing edited; under 1 px off the base's linework), stash 9 (no coat, braces, rolled sleeves; the edit drew a
chest under the loose heads: cut back to the base's outline), naughty 9 (recolour in code: oxblood, violet glass, lit eyes).

## 4. Measurements
Isolated bench (his rig alone in the game's own player, 1200x675, CPU slowed 4x, five interleaved pairs on a busy machine; ms of
work a second, median): idle 461 before, 266 after; big win 383 / 434; bonus 390 / 297. The first two pairs were made before his smoke stopped holding the
quiet base at full rate. The spread is wide (a pair can swing 2x). Whole page, not slowed, three rounds, median main-thread ms a second:
idle 775 before the rework, 635 on polish at 82e5dc0+, 551 here; big win 784 / 610 / 554.
What does not depend on the machine: vertices skinned at rest 6,680 -> 3,123,
in a whole-body act 1,270-2,100; his canvas is 26 % smaller; at rest he draws every other frame; nothing runs while he is hidden,
under a bonus intro or in a hidden tab. Phones still never load him.

Contacts (measured in the page, his act already out): lighter 311-340 ms (the wait it replaces: 312), cracker 135-138 (213), smoke in
the column 574-695 (inside the bong's 820). Not warned in time: 348 / 173. Under Rapid, Skip, reduced motion or off screen every hook
answers null and the old waits run.

Download at 1200x675: 0.2 MB of atlas with him, then 0.9 MB (his other hands and heads, the whole-body drawings) a moment after;
motion and meshes 1.9 MB (were 0.9). An outfit 1.1-1.3 MB, fetched when its world is announced.

## 4b. Round two (ghosts, second beats)
- Every change of drawing is a CUT on one frame now; the player can show only one drawing of a hand, head or figure. Take A, a hard
  cut where the dissolve had been: 5/10, the resting hand and the raised one pointed 40-160 degrees apart, so the arm jumped. Take B:
  both drawings lined up at the same angle round the elbow on the cut (`arm(via=...)`), smeared one frame before and two after: 9/10.
- Heads turn too slowly to hide a cut: one frame of light smear, the eyes shut, a dip into the turn and past it (`turn()`).
- An act cut short takes its raised hand down the way it always does (`Yeti.idle`), instead of swapping it in the air.
- BIG, second beat: fist over his whole face for a second read as crying (5) / a knuckle in and out at the corner of his eye, still
  laughing, Brutus roaring along, two slaps on the gut (9). MEGA: he plucks a coin out of the air, bites it twice, shows you (9, one take).
- A second look, between the frames: 38 of 109 cuts still showed the old drawing sharp for a moment, because the two drawings smear
  along different axes and the old one's smear had faded before the cut. Whole-frame sheets (sheet.py) cannot show this. The bake
  now holds it up to the cut; `python tools/slayride/chars/check_cuts.py` measures every cut (now 0 of 109) - run it after a build.
- capture.py never tiles an idle finer than 350 ms, whatever --every says: look at an idle's swaps from the raw frames.
- snowed and stash through the real World.to, whole bonus (premium 5, fillup 0), on polish 794d03b: put on 85 and 46 ms after the
  cover, his coat back 66 and 31 ms after the cover on the way out. No page errors.
- Cost against round one (his rig alone, CPU slowed 4x, four interleaved pairs, median ms a second): idle 165 -> 119, big win
  253 -> 188, bonus 246 -> 188; the runs overlap, so read it as "no dearer". Download +0.3 MB (longer acts, new smears).

## 4c. Round three (his hands, the old coin flick)
- Owner: his hands often face the wrong way and are too large; the old flick was better, "u could see him flick the coin in his hand".
- THE PAGE MIRRORS HIM. A hand judged on the sheet or the atlas comes out the wrong way round. Judged on screen, point, light, cigar,
  coin, mug, list and rope were left hands on his right arm; open and fist were right all along and must not be turned. The raised
  fist in the whip painting was a left hand too. Look with `hands_sheet.py`, never at the atlas.
- `hands.py` puts them right by code, no money spent: turned over about the cuff, with the cigar's lit end and the cord laid back
  the right way; a new pointing hand out of the fist and the open hand's finger; a strap where the inside of a wrist shows; a thumb on
  the resting hand. The outfits go through the same functions.
- Size: measured per finger across the row of four, against the fist that holds the leash as the master was painted. The act drawings
  were 1.4 - 1.95 times that; now all within 5 %. The scale runs down the forearm, joints and weights through the same map.
  Open hand 200 art px: .57 of brim to beard's end. Four-finger row of the fist: .48 of the face ear to ear, .62 cheek to cheek.
- Smaller hands no longer reached his mouth or eye: `X.put` brings a point of a hand to a point on him, lifts the arm 140 px at most
  and lets him bow his head for the rest (more than that tore the coat into streaks).
- The flick, why the old one read: the coin lay sharp against the sky for 8 frames; ours was sharp for 5, crossing the beard, and gone
  in a smear. Takes: A one low hop, out on frame 17, 6/10 (over before it is seen); B one hop with sky under the coin, a beat, out on 21,
  9/10 (kept); C two hops, out on 23, 7/10 (the second reads as a shake). The coin is a piece of its own; the one that flies starts as
  the same drawing, size and place (`Yeti.coin`). toss_cool is gone. Idle: `flip` - flicks it, watches it, snatches it, pockets it.
- Found on the way: in rain his thumb was tied to the hat's pom-pom by bone heat and tore (HEAT_ONLY); g_smoke showed two cigars for
  three frames; the ember shone through a hand in front of it; the lean's ember hung under the cigar.
- After any build: `check_cuts.py`, `check_hands.py` (wrists within 60 degrees: the worst is 38; sizes within 5 %).
- Cost (his rig alone, CPU slowed 4x, four interleaved pairs on a quiet machine, ms a second): idle 56 -> 59, big win 77 -> 79, the longer
  toss 64 -> 74. All his files together 27.4 -> 26.1 MB.

## 4d. Round four (his fingers)
- Owner: "his fingers get messed up a lot and twist". Measured with the new `check_bend.py` (how far each triangle of a hand turns and
  stretches against the hand as a whole): up to 47 degrees, triangles turned inside out, worst in the beckon, the flick and the handful.
- Why: finger, thumb, forearm and hand bones all pulled at one flat drawing. A finger drawn in one pose has no other side to show, so
  any bend of more than a few degrees folds the ink. All those bones and their springs are gone. A hand is ONE RIGID DRAWING on a
  wrist bone; a new pose is a new drawing, swapped on one frame under a smear.
- Count the digits of every drawing: the coin fists had a sixth finger, painted by the generator. hold, flick and many are now his old
  fist from the wrist up, set on the lighter arm's watch, forearm and sleeve (`hands.coin_hand`, `five`).
- What moves by itself inside a hand is a piece of its own (`hands.LOOSE`): the bell cord's end, the lighter's flame. Shrunk to
  nothing inside the hand's mesh, the flame left a torn red sliver over the wick.
- The cuff turns with the forearm, stiff; bending through the fur tore it. The whip's fist no longer hangs on the chain's bones.
- "Come here" is now open hand, fist, open hand, fist. The mug tips from the elbow, the wrist adds 15 degrees at most.
- Outfits: a sleeve drawn wider than the coat's (snow) was cut off straight by the piece's box; `cut_acts.within` trims it to the coat's
  round outline and inks the edge again.
- Now: every raised hand turns 2.3 degrees at most against itself. The whip's arm still folds behind the blow (25 degrees, bonus 15,
  under the smear). 117 cuts, none sharp; sizes and wrists ok. Looked at frame by frame in all four outfits with `hand_strip.py`
  (no browser) and `strip.py` (the real player).

## 4e. Round five (his beard)
- Owner: the beard stretches his face and only half of it moves; key the beard against the skin. Both were one fault: beard weights went
  by height on the drawing (and by bone heat in the whole-body drawings), so jaw, lips and cigar had some and the locks up to his ears none.
- `cut_beard.py` keys hair from skin by colour on all twelve drawings, a pixel by its neighbourhood's vote (warm cream hair and pink skin
  overlap pixel by pixel), and writes how far out in the beard each point lies: 0 at the skin, 1 at the farthest tips. The weights read
  that. A middle bone, a bone for the tips, one for the locks up each cheek, each on its own spring; a slow winter-air wave on top.
- `check_beard.py` measures it: skin off its place because of the beard 13.2 art px before (the lean), 0 now; the lower half's swing at
  rest 5.8 -> 30, the upper half's .5 -> 2.6.
- Free tips on one sheet of mesh pulled at whatever lies next to them: the medal went oval, the cuff tore. So the beard bones stay out of
  the bone heat, the beard lies where it touches chest, chain or sleeve (30 % of its swing there), and the rodeo's medal is one piece.
- After a bonus: `SantaPlay.home(covered)`. Under the way out he goes to his first moment at once (`Yeti.rest`): he used to ride the
  reindeer 4.6 s into the base game, and a held act or a stray look could stay. `qa/bonus_end.py MODE:ID --act NAME` puts him in the
  middle of something and reports what is left: nothing, in all three bonuses.

## 5. Notes for the other streams
- Hooks (frontend/santaplay.js): `lighter(cell)`, `cracker(cell, gold)`, `draw()` then `smoke({x, y, w, h})` (window px), `cue(nextEvent)`,
  `at(cell)`, `column(r)`, `spin()`, `tier(0..2)`, `react(kind)`. A promise resolves at the contact; null means "use your own wait".
- His part ends at the contact: the fire, the torn cracker and the bong's own smoke are the board's.
- Two servers must not share a port on Windows: a second one binds silently and answers some of the first one's requests.

## Beard, face and hands, third round (2026-12-22, evening)
The owner: still glitched; different physics for each face angle; do not stretch the face; make the beard a layer of its own.
- **Why the second round did not help.** Hair and skin were one picture on one mesh; weights only chose how much of the pull reached
  the face. The skull bone itself also took the squash of a big move: measured 32 % on the anticipation, 28 % on big wins.
- **Now** (`chars/beards.py` holds the outlines and the springs, `chars/cut_beard.py` cuts): every drawing (7 heads, 5 whole-body) is a
  beard layer, painted on underneath the face, and a face plate over it. The moustache stays with the face. Each drawing has its own beard
  bones and springs: five for a head, three for a figure. An act carries only the beards of the faces it shows; the others follow the skull.
- **His face is bone**: the skull and the figure heads do not take scale from their parents, and a face plate hangs on nothing else. The
  cigar's bone moves the cigar only (the heat had given it half his mouth on the whole-body drawings).
- `chars/check_beard.py`: skull stretched 0.00 % in every act, no point of a face over 1.3 px off it, the cut edge under 3.5 px (40 px of
  hair is painted beneath it), beard tips swing 11-36 px. Before believing it on the figures, note that it skips points held by a hinge.
- Bone numbers are 16 bit in geo.bin now (253 bones are exported, but the numbering while it is built passes 255).
- The stash outfit's shorter beard: his shirt and braces had been cut out with it (`shirtless`), in its smears too.
- **Hands**: `hands.py ACT = 1.25` for every hand that acts; the resting hand and the leash hand keep their size (`REST`).
- **Cigar hand** redrawn: the cigar passes between two fingers that stay whole.
- **No blowing on the bong**: `g_smoke` is gone; `g_bong` points at the column and counts it filling (`qa/bong_act.py` watches a real round).

Order: `cut_acts.py [skin]`, `cut_skin.py naughty`, `cut_beard.py [skins]`, `cut_face.py`, Blender with `--python-exit-code 3` (without it a
failed script still exits 0), `pack_rig.py santa`, then once per `--skin`.
