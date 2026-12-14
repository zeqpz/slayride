# Santa's Sacks: design (2026-12-12)

Status (2026-12-13): built and checked, game and math. The game side (art, sound, Santa's clips, game code) is
in section 10. On "Rebuild now" the math was rebuilt as math v2: hidden prizes, all six modes at 96.50%, every
Engine check passing. Its results and the measured odds are in `docs/math_feasibility.md`. Game Info gives the
prize ranges and the measured odds. Committed as `e0d0c38`. On the owner's "Commit, push, publish" it was
published on Engine (2026-12-13) as math v2 and front v3. Neither is approved in any jurisdiction yet. The owner
chose this version on 2026-12-12 ("Show sacks, hidden prize") and said "Yes, build it".

Since then (2026-12-14): the sacks ride in Santa's sleigh on top of the board on every screen, on a redrawn frame,
and Santa flicks each coin straight up off his thumb with hands drawn for it (section 11). On the owner's "Commit,
push, publish" it was committed as `e250b66` and published on Engine as front v4 (math stays v2). Not approved yet.

Santa's Sacks replace the MINI / MINOR / MAJOR / GRAND jackpot bar. Four sacks sit where the bar is. Santa flips a
coin into a sack whenever a win or a stray scatter lands, and the sacks swell. When a mystery box lands, it spins
across the sacks, stops on one, and that sack bursts and pays a hidden prize.

## 1. The one rule that shapes everything

Engine draws every spin on its own from a fixed set of pre-made results. Nothing is saved between spins, and each
mode's return is fixed. So a sack cannot hold money from earlier spins.

- **The fill is for show.** It does not change the chance of a mystery box or what a sack pays.
- **The prize is real and hidden.** The spin's result decides which sack opens and how much it pays. The amount is
  shown only when the sack bursts.
- **Game Info says both things**, with each sack's prize range (section 7).

## 2. How it plays

1. Four sacks: **MINI, MINOR, MAJOR, MAX** (MAX replaces GRAND). No amounts on screen.
2. Santa flips a coin into a sack each time one of these lands on a spin that does not start a bonus:

   | What lands | Sack | Measured rate in the base game |
   |---|---|---|
   | A paying cascade step (any win) | MINI | 0.39 coins per spin; a win 1 spin in 3.0 |
   | An FS scatter | MINOR | 0.29 coins per spin; 1 spin in 3.8 |
   | An XFS scatter | MAJOR | 0.17 coins per spin; 1 spin in 6.2 |
   | Two scatters of one kind on the first drop, or a spin that wins 10x or more | MAX | about 1 spin in 31 |
   | Any sack bursting | MAX | one coin bounces over |

   A coin of some kind lands on 59% of base spins. The game pays clusters, so "line win" means any win.
3. Each sack has five looks: empty, a few coins, half, full, stuffed. A stuffed sack stays stuffed, coins spilling.
4. The mystery box (today's "?") lands on a cell. When the spin's cascade ends, a highlight runs across the sacks,
   speeds up, and stops on one. This is today's bar spin with sacks in place of plaques.
5. Santa shoves a last armful into the chosen sack (the top-up, section 5), the sack bursts, the coins are counted
   out as the prize, and the sack starts empty again.
6. Inside a bonus, wins still toss coins into MINI. In SANTA'S STASH each collect tosses one. Scatters there belong
   to the bonus (extra spins) and toss nothing.

## 3. Prizes and odds

Settings for the math. Each prize is a multiple of the bet, in whole numbers, so every payout stays on the 0.1x
grid. The maximum win stays 50,000x.

**Mystery box, per spin:** base game, NAUGHTY CHANCE and NOG BOMB spins 1 in 300 (today 1 in 400); free spins
1 in 15 (today 1 in 20); SANTA'S STASH spins 1 in 45 (today 1 in 60).

**Which sack, per 1,000 boxes:** MINI 820, MINOR 150, MAJOR 27, MAX 3 (today 860 / 115 / 22 / 3).

**Hidden prize, by sack** (chance out of 100 that the sack pays each amount):

| Sack | Range | Amounts (chance) | Average | Today |
|---|---|---|---|---|
| MINI | 5x to 20x | 5 (35), 6 (25), 8 (20), 10 (12), 12 (5), 15 (2), 20 (1) | 7.15x | 10x |
| MINOR | 25x to 100x | 25 (35), 30 (25), 40 (20), 50 (12), 60 (5), 75 (2), 100 (1) | 35.75x | 50x |
| MAJOR | 125x to 500x | 125 (35), 150 (25), 200 (20), 250 (12), 300 (5), 400 (2), 500 (1) | 179.25x | 250x |
| MAX | 1,000x to 5,000x | 1,000 (50), 1,500 (25), 2,000 (15), 2,500 (6), 3,500 (3), 5,000 (1) | 1,480x | 2,500x |

**Why these numbers.** The average box pays 20.5x (today 27.35x), and boxes come a third more often, so the sacks
return the same as today in every kind of spin:

| Spin | Today | New |
|---|---|---|
| Base spin | 27.35 / 400 = 0.0684 per bet | 20.50 / 300 = 0.0683 |
| Free spin | 27.35 / 20 = 1.37 | 20.50 / 15 = 1.37 |
| Stash spin | 27.35 / 60 = 0.456 | 20.50 / 45 = 0.456 |

The rest of the math (clusters, bong, bonuses) therefore needs no retuning for this feature.

**Box pace.** Three times as often was the first idea. It would cut MINI to about 2x to 6x, too small for a
bursting sack. A third more often keeps every prize worth a sack.

**As played, the odds will differ from the settings.** The optimiser weights results by payout. Today's settings
say 1 box in 400 base spins; measured as played it is 1 in 686, split MINI 81.8% / MINOR 12.7% / MAJOR 5.5% /
GRAND 0%. Sacks return 0.0722 per bet in all (7.5% of the return): 0.0412 from base spins and 0.0309 from
triggered bonuses. Measure the new odds after the rebuild, and never quote the settings as odds on the rules
screen.

**Every sack must be able to burst on a base spin.** Today no base-spin GRAND result exists in the 100,000 base
results, so GRAND only pays inside a bonus. With sacks on screen in the base game that would be misleading. The
base and NAUGHTY CHANCE modes get their own quota of base-spin MAX and MAJOR results (a `Distribution` criteria
beside `wincap` and `basegame` in `base_dists`), sized to the settings above.

## 4. Math changes (math-sdk/games/slayride)

- `game_config.py`: replace `JACKPOT_VALUES` with the four prize tables; `JACKPOT_LEVELS` 820 / 150 / 27 / 3;
  `jackpot_drop` `{"base": 1/300, "free": 1/15, "fillup": 1/45}`; rename level `grand` to `max`; add the base-spin
  MAX / MAJOR quota.
- `game_executables.py` `pay_jackpot`: draw the level, then draw the prize from that level's table.
- Events: no new event and no new field. `jackpotWin {level, mult, amount}` already carries what is paid; `mult`
  now varies and `level` can be `max`. Coins need no events: the front reads them from the wins and scatters
  already in the round.
- `verify_books.py` `on_jackpotWin`: `mult` must be one of the level's amounts.
- `EVENTS.md`, `jackpot_stats.py`: the new levels and tables.
- Regenerate, optimise and verify all six modes; update `docs/math_feasibility.md`; publish as math v2.

**Done when:** RTP is 96.50% in every mode and every Engine check passes. As played, the sacks return 7% to 8% of
the base mode's return. As played, every sack can burst on a base spin. The as-played odds of each sack are
measured and written into `docs/math_feasibility.md`.

**Batch it.** Any other gameplay change to the math (ideas floated on 2026-12-12: wrapped presents, a Brutus wild,
a new bonus) also means regenerating all six modes. Rebuild once, after those are chosen, not once per feature. The game
side of the sacks (section 5) works on today's results, because the event format does not change.

## 5. Game changes (frontend/index.html)

- **Bar:** `#jpBar` shows four sacks, no amount labels (`jpPaint` and the `.jpv` labels go). `JP_LEVELS` becomes
  mini, minor, major, max. The prize shown is always the round's `amount`; the game works nothing out.
- **Fill:** one count of coins per sack, kept in memory only. It is never saved (no localStorage), is the same at
  every bet, and starts empty on every load and in Bet Replay. A round resumed after a dropped connection shows
  its result in the notice as today and changes no sack.
- **Coins to reach "stuffed":** MINI 25, MINOR 35, MAJOR 40, MAX 20. At the measured rates that is about 65, 120,
  240 and 600 base spins. The looks change at 1 coin, 35%, 70% and 100%. These are display settings, free to tune.
- **Where they stand (2026-12-14):** in Santa's sleigh on top of the board, on every screen (section 11).
- **Toss:** Santa's toss plays beside the win, never after it, and adds no time to a spin. He flicks the coin
  straight up off his thumb; it crosses over at the top of its arc and drops straight down into the sack. At most
  three coins fly at once; more land as one handful. In turbo, rapid spins and skip, coins land at once with no
  flight. Where Santa is not drawn, the coin goes up from the win or the scatter itself.
- **Top-up before a burst.** The chosen sack is raised to at least: half for its two lowest amounts, full for the
  next two, stuffed for the rest. It never goes down. So a sack never pays from empty, and a fat prize bursts from
  a fat sack, also in Bet Replay.
- **Burst:** the sack splits, coins spill, the prize counts up, and the round ends on the ordinary win screen as a
  jackpot does today. The sack returns as empty.
- **Words:** the feature is SANTA'S SACKS in the ticker, Game Info and the social-mode strings. Sack names are read
  out with their look ("Mini sack, half full").

## 6. Art and sound

All art is drawn frames, not scaled pictures or CSS shapes.

| Art | Count |
|---|---|
| Sacks, each with its name tag in the game's lettering | 4 sacks x 5 looks |
| Sack settle (a coin lands) | 2 in-between frames per sack |
| Sack burst: seam splits, coins spill | about 8 frames per sack |
| Coin: spin and blurred flight | about 8 frames |
| Highlight that hops from sack to sack | 1 set |
| Santa rig clips (Blender, tools/slayride/chars): one-hand toss, two-hand shove | 2 clips |

| Sound (through tools/slayride/sfx) | Takes |
|---|---|
| `sackToss`: Santa's flick | 3 |
| `sackCoin`: coin into cloth, pitched by sack | 3 |
| `sackSwell`: the sack steps up a look | 2 |
| `sackStuff`: the top-up flurry | 2 |

The box and burst keep today's sounds: `jpDrop`, `jpLand`, the four `jpTick` notes and the four `jpWin` stingers
(`jp_win_grand` becomes the MAX burst).

## 7. Game Info text

> **Santa's Sacks.** A mystery box can land on any spin. It spins across the four sacks and bursts one. Each sack
> pays a hidden prize: MINI 5x to 20x, MINOR 25x to 100x, MAJOR 125x to 500x, MAX 1,000x to 5,000x your bet.
> Santa tosses coins into the sacks as wins and scatters land. How full a sack looks is for show: it does not
> change the chance of a mystery box or what a sack pays.

## 8. Known limits

- A sack cannot hold real money from past spins (section 1). A real pile-up is possible only inside one bonus round
  and is not part of this design.
- The sacks start empty on every load.
- Engine's rule text says games cannot include jackpots. The owner chose to keep them. A bar that visibly grows
  looks more like a jackpot than fixed plaques do, so a reviewer may raise it.

## 9. Where the numbers come from

- Today's settings: `math-sdk/games/slayride/game_config.py` (`JACKPOT_VALUES`, `JACKPOT_LEVELS`, `jackpot_drop`).
- As-played jackpot odds and bonus rates: `docs/math_feasibility.md`.
- Coin rates: a weighted scan of the published base results on 2026-12-12 (each result counted by its weight):
  wins, scatters that land on spins with no bonus, and jackpots in base spins and in bonuses.
- The new prize averages and returns in section 3 are arithmetic on the settings. Nothing has been simulated yet.

## 10. What is built (2026-12-13)

The game side was built first on math v1's results, then moved to math v2. Both are committed (`e0d0c38`) and
published on Engine (math v2, front v3).

- **Art** (`art/slayride/jobs/b12_sacks.json`, `b12b_sack_rack.json` -> `tools/slayride/cut_sacks.py` ->
  `frontend/assets/sacks/`): four sacks x five looks, two settle frames each, a nine-frame burst each, the coin
  (eight frames and a blurred streak), the highlight and the MAX lettering. (The two stands built first, a rack
  beside the board and a plank above it, were replaced on 2026-12-14 by the sleigh on the frame: section 11.)
- **Santa** (`tools/slayride/chars/char_rig.py`): a one-hand `toss` and a two-hand `shove` clip. He is drawn on
  landscape windows with room beside the board; everywhere else the coin flies from the win or the scatter itself.
  (The toss was redone on 2026-12-14: section 11.)
- **Sound** (`tools/slayride/sfx`): `sackToss`, `sackCoin`, `sackSwell`, `sackStuff`, ten files, listed in
  `docs/sfx_redo.md`. The pick and the burst use the jackpot cues.
- **Game** (`frontend/index.html`, the `Sacks` module; `frontend/rules.js`): as sections 2 and 5 describe. The
  code accepts `grand` and `max` as the top level, so it works before and after the math rebuild.
- **Game Info** gives each sack's range (MINI x5 to x20 ... MAX x1000 to x5000) and the odds as measured in math
  v2, and says the fill is for show. The intro card cycles the four ranges.
- **Math v2** (2026-12-13, `math-sdk/games/slayride`, section 4): rebuilt, optimised and verified. See
  `docs/math_feasibility.md`, "Math v2". The sacks return 9.0% of the base return, above the 7-8% aimed for
  in section 4, because MAX can now burst on a base spin. Lowering the MAJOR base-spin quota would bring it near
  8% with a re-optimisation only.

Checked with `tools/slayride/qa/sacks_shots.py` (a headless browser on the local test server):

| Check | Result |
|---|---|
| Wide desktop (1600x900), squarer window (1024x768), phone upright (390x844) and sideways (844x390): sacks at rest and at four fills | Pass |
| A coin into each sack: from Santa's hand, and from a cell where he is not drawn | Pass |
| The pick, top-up, burst and fresh sack, on all four layouts | Pass |
| 57 real spins (normal and rapid, desktop and phone): one MINI coin per paying step; MINOR and MAJOR coins equal the scatters left on the board (checked exactly on 25 spins) | Pass |
| Bet Replay, base round 38 (two FS scatters on the first drop): MINOR 2, MAX 1 | Pass |
| Bet Replay, base round 36 (an 18x spin): one coin per win and scatter, MAX 1 | Pass |
| Bet Replay, base rounds 140, 1606, 1005 (a "?" on MINI, MINOR, MAJOR): top-up, burst, prize paid, sack back to empty, MAX 2 | Pass |
| Bet Replay, base round 154 (SANTA'S STASH): no coin on the spin that starts it, one for the Cracker that collects, none for the one with nothing to collect | Pass |
| Bet Replay, base round 19 (a "?" inside SANTA'S STASH): three collects, MINI topped up and burst, one coin over to MAX | Pass |
| A winning round left open and resumed after a reload: no coin; the spins after it toss again | Pass |
| Reduced motion: 14 real spins and a MINOR burst; coins land at once and match exactly | Pass |
| Game Info text, in both wordings; every sack string against the social restricted-word list | Pass |
| Console errors | None |
| Math v2, Bet Replay: base 54571 (MAX x1000 on a base spin), 37713 (MAJOR x125), 31020 (MINI x5), fillup 10391 (MAX x1000 inside SANTA'S STASH): the pick lands on the book's sack, Santa tops it up to "half full" (the smallest prize in its table), it bursts, the round pays the book's win ($1,021.60 / $125.80 / $5.60 / $1,127.80), and the sack is empty again | Pass |
| Math v2 intro card: the four ranges cycle; MAX's "x1,000-x5,000" is set a size down and fits within the gift (phone upright, 428 wide) | Pass |

Not checked: the sounds by ear (levels are measured, nobody has listened), a real iPhone (a headless desktop
browser stood in for the phone), and a top-of-table prize (5,000x MAX, 500x MAJOR) from a real round: it would
fill the sack to "stuffed". The rule is the same code path, but no such book was replayed.

One change from section 5: a scatter tosses its coin once, when it first lands, not again each time it falls
further in a cascade.

## 11. The sleigh on top of the board (2026-12-14)

The owner: "We want the bags to be sitting ontop of the board on all screens so he tosses the coin straight up
generate a seperate art for his hands of his hand holding the coin then flicking it with his fingers instead of
just using the same hand image , remake the board outline and make something that makes sense for the bags to be
sitting ontop".

- **The frame** (`art/slayride/jobs/b13_sleigh_frame.json` -> `tools/slayride/install_sleigh_frames.py` ->
  `frontend/assets/frame_{wide,sq}.webp` + `.json`): the candy-cane posts, chain and bottom beam stay; the top
  border is redrawn as the side of Santa's sleigh, in red lacquer with gold trim and filigree, snow on the rim,
  gold scroll curls rising at both corners, and its load bed left empty. The wide frame (landscape windows) has the
  logo plaque standing up in the middle of the side and two sacks either side of it. It was redrawn once with a
  slimmer side panel (`frame_wide_sleigh_b`), so the reels lose about 6% of their height on a landscape screen
  rather than 9%. The squarer frame (upright and squarer windows) has the plaque on the side's face and the four
  sacks in a row along the rim. The installer finds the opening, the plaque and the rim line and writes each sack's
  slot into the frame's json and the page's `--skw` / `--skx-*` / `--sky-*`.
- **The sacks** sit in the board (`#jpBar` covers the board's box with no stacking context of its own), under the
  frame picture, so the sleigh's side hides their feet (9% of a sack's cell). Each nameplate is nailed to the side
  just under the rim, over the frame. The picked sack hops up out of the bed onto the rim, in front of the side, and
  bursts there; the fresh sack drops back into the bed. The rack (`rack.webp`), the plank (`shelf.webp`), their CSS,
  the side-rail placement and the chimney dodge (`clearChimney`) are gone.
- **Santa's hands** (`art/slayride/raw/santa_flick_hand.png` -> `tools/slayride/chars/cut_hands.py` ->
  `parts/fore_r_hold.png`, `fore_r_flick.png`): two drawings of his raised forearm, the fist with a coin balanced on
  its thumbnail and the thumb just snapped up, each fitted to the rig's forearm by its gold watch so the wrist and
  sleeve never jump. The rig swaps them in by face (rig.json `faces`: neutral, hold, flick; charrig.js already shows a
  part only on its face's frames): `hold` up to frame 11, `flick` to frame 23, then his own hand.
- **The toss clip** (40 frames): he dips, drives the fist straight up, flicks the coin off his thumb on frame 11
  (`TOSS_AT`), carries the arm on up a touch while his chin follows the coin, holds the look, and lets the hand
  down. The coin leaves from the coin drawn on his thumb (the rig's `toss` point).
- **The coin's path:** straight up, across at the top of its arc and straight down into the sack's mouth (its height
  on a parabola, its way across eased in and out), and no higher than the window. From Santa it flies higher and a
  little slower.
- **A side effect:** the wide frame's board is narrower, so at 1024x768 there is now room beside the board, and
  Santa and the bonus counter's side rail show there too (before, that size had neither).
- **Cost:** five pictures, $0.354 in all (`art/slayride/cost_log.jsonl`).

Checked with `tools/slayride/qa/sacks_shots.py`, which gained a `flight` step (Chrome's screencast of one toss and
the coin's path), on the local test server:

| Check | Result |
|---|---|
| 1600x900, 1024x768, phone upright (390x844) and sideways (844x390): sacks at rest and at four fills, in the sleigh | Pass |
| Santa's toss at 1600x900 (screencast): coin on his thumb, the dip, the fist up, the flick, the coin straight up, over and into MINI / MINOR | Pass |
| A coin from a cell where he is not drawn (phone upright and sideways): straight up from the cell and down into MAJOR / MAX | Pass |
| The pick, top-up, burst and fresh sack: MAX at 1600x900, MINOR on the phone upright; MAJOR with reduced motion | Pass |
| Bet Replay base 54571 (MAX x1000) at 1024x768: three tosses and the shove from Santa, the round pays $1,021.60 | Pass |
| 26 real spins (20 at 1600x900, 6 with reduced motion) | Pass |
| The rig's toss frames drawn from the export (`qa_rig.py`, which now shows swapped drawings by face) | Pass |
| Console errors | None |

Published (2026-12-14) as front v4 from `e250b66`: 12 files uploaded and verified, the two stands' pictures
deleted from Engine, and the scratch area equal to the commit (980/980). v4 loads in Engine's launcher, upright
and at Desktop 1200x675, with the sleigh, the sacks on top and Santa beside the board. Not approved in any
jurisdiction yet.

Not checked: a real phone.

