# Slay Ride - Stage 2 research (2026-12-10)

Two read-only passes: **slot-frontend-researcher** (Engine rules, content, fonts, character art) and
**stake-math-engineer** (the forked High Peaks math, verified on the exact publish files). Math detail:
`docs/math_feasibility.md`, `qa/reports/2026-12-10/G2-math.json`.

## Math (G2: PASS)
All six modes: RTP 96.50% (raw 0.96499999...), max win 50,000x, books and LUT agree, `verify_books.py` replays every
book. Base hit rate 1 in 2.97. Closest to a limit: nitro prob5k 0.0085 (limit 0.01), chance etl40b 0.798 (limit 0.9).
As played (base): a snowman (GP) fires 1 in 5.3 spins; Santa's Stash 1 in 400, Snowed In 1 in 2,700, Naughty List
1 in 14,000; a jackpot round 1 in 383 (GRAND never in a base spin). QA fixture book ids are in G2-math.json.

Notes carried forward:
- A base-game FULL TANK ("ENCORE" here) is nearly always the same 0x book (75166): don't hype it as a likely max win.
- The rules must not quote design weights as jackpot odds (a ? lands 1 in 686 base spins, not 1 in 400).
- Buy modes have 20k books, chance 50k: Stake guidance mentions 100k+ simulations; confirm before upload.
- `math-sdk/games/slayride/EVENTS.md` is out of date (retrigger events, the game name).
- Re-run the newest `rgs_verification.py` before upload (only the local copy was available).
- The math scan scripts are kept in `tools/slayride/math/` (lut_scan.py, fixtures.py).

## Engine rules (live docs unreadable; newest text read: engineio/docs, 2026-03-17)
- **Jackpots.** The March 2026 approval text says games "cannot include jackpots, gamble features, continuation, or
  early cashout options". High Peaks' math (copied as asked) has a fixed-multiple MINI/MINOR/MAJOR/GRAND bar. No
  ruling on High Peaks' bar is recorded. OPEN RISK for the owner: ask Engine whether a fixed, non-progressive prize
  bar counts, before submission. Not renamed to get past review.
- **Theme.** Nothing in the official text names alcohol, cannabis, smoking or Santa. Precedent on stake.com: Ganja
  Snail (Donut, weed mascot), Ganja Santa (Zongaming, tagged Engine + Christmas). The rule that matters: nothing that
  appeals to minors - so every character stays clearly adult and mean (no elves, no cuddly Santa), and the title and
  copy avoid explicit words ("pimp" stays out of all player-facing text).
- **Social mode.** Restricted words apply to imagery too: no BUY / BET / PAY lettering in art. Both social tables
  (the skills' and the March docs') are applied together.
- **Fonts.** "Standard fonts" is a rejection tell: the HUD keeps the bundled Fredoka WOFF2 (OFL), never a system font.
  Display lettering is generated image glyphs, held in memory (High Peaks hit ~820 refetches once when released).
- **Lobby art.** 3:4 tile with one main character (Santa, waist up), bright, no dark edges, no lettering; 16:9 cover
  with no text. The title is typed in the dashboard.
- **Characters.** Reviewer complaints are about low frame rate, stiffness and image swaps, not cut-out rigs as such:
  full-rate live rigs from separated parts (Rigify IK + Jiggle), no character on phones.
- **Generic-AI tells.** Stock gradients, glow borders, emoji, white fringes on cut-outs, blurry outlines, an
  inconsistent style, and AI faces. Countermeasures: edge pass on every cut-out, one outline weight (art bible),
  no stock gradients or glows, and all smoke simulated in Blender (owner, 2026-12-10), not painted.
- Rule changes since 2026-12-05: none could be confirmed (the live pages render empty). Someone should open the live
  approval, jurisdiction and changelog pages in a browser before submission.

## Distribution
Reskins of Only-on-Stake games can't go on the Network: decide Only-on-Stake vs Network knowing that.
