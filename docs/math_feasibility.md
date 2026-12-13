# Slay Ride - math feasibility (Stage 2 research, G2 math)

## Math v2: Santa's Sacks (rebuilt 2026-12-13; commit `e0d0c38`, published on Engine as math v2, not approved yet)

**Verdict: PASS.** The math was rebuilt for the hidden sack prizes in `docs/santa_sacks_DESIGN.md` sections 3 and 4. All six modes were re-simulated, optimised and checked. These are the files now in `library/publish_files/` and `library/configs/`. The v1 sections further down describe the previous files (commit `65c929f` and earlier, 2026-12-10). Keep them for the v1 record: v2 did not re-measure the GP rates, triggers, win sizes or QA fixture ids.

**What changed in the math:** each sack draws a hidden prize from its own table: MINI 5-20x, MINOR 25-100x, MAJOR 125-500x, MAX 1,000-5,000x (`game_config.JACKPOT_PRIZES`). The "?" drops 1 in 300 base spins, 1 in 15 free spins and 1 in 45 STASH spins. The sack weights are 820 / 150 / 27 / 3, and level `grand` is now `max`. Base and chance get the fences `sackmax` (1 in 100,000 spins) and `sackmajor` (1 in 11,111), so a MAX or MAJOR burst exists on a base spin. Their books are forced through `force_sack` and tagged `sack<level>` (`game_executables.pay_jackpot`). The events are the same: `jackpotWin {level, mult, amount}`, where `mult` now varies. Books: base 100,000, chance 50,000, each buy 20,000 (the same as v1).

### Per-mode results [RGS] (`execute_all_tests`, fast path: sidecar SHA-256, payout hash and entry count OK in all six)

| mode | cost | RTP (unrounded, from the LUT) | wins 1 in | max win odds | std (x bet) | etl10k | etl40b | prob5k | prob10k | CVaR | P(win < cost) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 1 | 0.9649999969 | 2.973 | 1 in 8,000,003 | 31.25 | 0.019 | 0.658 | 0.0 | 0.0 | 419.1 | 0.953 |
| chance | 3 | 0.9649999992 | 2.469 | 1 in 4,705,839 | 42.11 | 0.029 | 0.834 | 0.0 | 0.0 | 181.0 | 0.852 |
| fillup | 100 | 0.9650000000 | 1.000 | 1 in 250,000 | 192.70 | 0.551 | 0.700 | 0.0 | 0.0 | 20.8 | 0.696 |
| premium | 300 | 0.9650000000 | 1.000 | 1 in 200,008 | 507.36 | 0.600 | 0.494 | 0.0 | 0.0 | 20.9 | 0.740 |
| nitro | 500 | 0.9650000000 | 1.250 | 1 in 200,000 | 1,117.61 | 0.600 | 0.299 | 0.009 | 0.0 | 20.2 | 0.849 |
| midnight | 500 | 0.9650000000 | 1.000 | 1 in 200,000 | 1,050.36 | 0.600 | 0.296 | 0.006 | 0.0 | 20.0 | 0.870 |

Compliance: every mode passes (RTP inside 96.00-96.70% unrounded, spread under 1e-8, max win 50,000x in every mode, every mode wins more often than 1 in 50, max win more often than 1 in 10M, the 3-star band). The closest to a limit are nitro prob5k 0.009 (limit 0.01), chance etl40b 0.834 (limit 0.9) and the buys' etl10k 0.600 (limit 0.8). From the LUTs: ids are 0..n-1, every payout is on the 0.1x grid, every weight sum is about 2^49, and the heaviest book is 1 in 52,741 in base and 1 in 8,158 in chance (the buys are capped at 1 in 2,000 by `cap_books.py`). [VB] `verify_books.py`: "all books replay cleanly" in all six modes, with every `jackpotWin.mult` one of its level's prizes. `index.json` is unchanged from v1.

| file | SHA-256 | size |
|---|---|---|
| books_base / chance / fillup | `d9028660...3ebb4` / `489aef21...83427` / `a38e1c8d...29c7f` | 41.6 / 27.6 / 28.8 MiB |
| books_premium / nitro / midnight | `53e5e5d9...30d74` / `0b2f30f7...a5690` / `fa39e64e...f390a` | 86.1 / 13.0 / 75.4 MiB |
| LUT base / chance / fillup | `6b1b2fe4...0dc02` / `8b96c0a8...2e1a0` / `305d62fa...a29e2` | |
| LUT premium / nitro / midnight | `bf84e303...02326` / `d5b40b0f...ae514` / `4a72031b...390de` | |

### Santa's Sacks as played [JP] (LUT-weighted; "1 in N" = rounds per burst)

**Base game.** A round has a sack burst 1 in 307. Per round: MINI 1 in 330, MINOR 1 in 1,429, MAJOR 1 in 7,391, MAX 1 in 94,632 (v1: MINI 1 in 413, MINOR 2,247, MAJOR 10,471, GRAND 1,375,037). On the base spin itself a "?" bursts a sack 1 in 565: MINI 1 in 736 (76.8%), MINOR 1 in 3,208 (17.6%), MAJOR 1 in 11,111 (5.1%), MAX 1 in 100,000 (0.6%). **Every sack can now burst on a base spin** (v1: GRAND never did). Average prize as played: MINI 7.44x, MINOR 36.82x, MAJOR 173.36x, MAX 1,476.41x (the table averages are 7.15 / 35.75 / 179.25 / 1,480).

**Sacks' share of the return:** 0.0873 per bet, **9.0% of base's return**: 0.0524 from base spins and 0.0349 from triggered bonuses (v1: 0.0722, 7.5%). That is above the 7-8% the design aimed for. Nearly all of the rise is MAX bursting on base spins (0.0148 per bet, 1.5% of the return), which v1 never had. Lowering the `sackmajor` quota (for example to 1 in 30,000 spins) would bring it to about 8%. That needs a re-optimisation only, with no new sims. It was left at the design's own setting.

| mode | rounds with a burst | MINI | MINOR | MAJOR | MAX | sacks' return (share of RTP) |
|---|---|---|---|---|---|---|
| base (per spin) | 1 in 307 | 1 in 330 | 1 in 1,429 | 1 in 7,391 | 1 in 94,632 | 0.0873 (9.0%) |
| chance (per spin) | 1 in 73 | 1 in 90 | 1 in 285 | 1 in 5,080 | 1 in 74,851 | 0.0882 per 1x staked (9.1%) |
| fillup (per buy) | 1 in 3 | 1 in 3 | 1 in 16 | 1 in 50 | 1 in 3,464 | 0.0883 (9.2%) |
| premium (per buy) | 1 in 2 | 1 in 2 | 1 in 9 | 1 in 46 | 1 in 814 | 0.0450 (4.7%) |
| nitro (per spin) | 1 in 72 | 1 in 85 | 1 in 796 | 1 in 1,000 | never | 0.0007 (0.1%) |
| midnight (per buy) | 1 in 2 | 1 in 1 | 1 in 7 | 1 in 46 | 1 in 1,496 | 0.0286 (3.0%) |

In a chance spin itself a sack bursts 1 in 91: MINI 73.6%, MINOR 25.6%, MAJOR 1 in 12,225, MAX 1 in 100,178. **NOG BOMB has no MAX:** none of its 20,000 books holds one (about 0.8 were expected at the settings, and no quota forces one), the same as v1's GRAND. Game Info says so. Average MAX prize in the buys: 1,088x (fillup), 1,311x (premium), 1,442x (midnight).

QA books (v2 ids, the heaviest per kind): base spin MINI 31020 (5.6x), MINOR 26668 (32.4x), MAJOR 37713 (125.8x), MAX 54571 (1,021.6x); in a bonus from base: MAX 60774; fillup MAX 10391 (1,127.8x).

### How it was built (reproduce)

- From a short-path copy of `math-sdk` (robocopy without `.venv`, `library/publish_files`, `temp_multi_threaded_files`, `target`). Through the junction, `src/config/paths.py` resolves `__file__` back to the long repo path, and the sims fail on the 260-character limit ("No such file ... books_base_0_0.jsonl.zst").
- `run.py --modes base --base 100000 --threads 8`, `--modes chance --others 50000 --threads 8`, `--modes fillup --others 20000 --threads 8`. Run `premium nitro midnight` with `--others 20000 --threads 4 --batch 625`: at 8 threads, premium hit MemoryError in zstd on this 16 GB machine.
- `run.py --no-sims --optimize --rust-threads 6`. This also runs `cap_books.py` (buys) and `trim_chance_tail.py` (chance: etl40b 0.978 down to 0.834). **`optimization_program/Cargo.toml` is not in git** (`math-sdk/.gitignore` ignores `*.toml`), so a fresh checkout cannot build the optimiser. It was copied from an identical upstream checkout and built with `cargo build --release --offline`.
- Checks: `execute_all_tests(GameConfig())` from the game folder; `verify_books.py --modes <mode>` one mode at a time; `jackpot_stats.py`.

Run 2026-12-10. **Verdict: `[G2 research]: PASS`**. All 81 checks pass (`qa/reports/2026-12-10/G2-math.json`).

Slay Ride reuses High Peaks' math unchanged: 7x5 cluster pays with tumbles, cell multipliers x1-x2048, six modes, RTP 96.50%, max win 50,000x, and MINI/MINOR/MAJOR/GRAND jackpots. Every number below was measured on the exact files in `math-sdk/games/slayride/library/publish_files/`. Nothing was re-simulated or re-optimised, and no math, reel, config or publish file was changed. The SHA-256 of all 42 files (publish files, `library/configs/*`, `games/slayride/*.py`) is identical before and after the run, and `git diff` shows nothing under `math-sdk/`.

## Target checked against

| item | target |
|---|---|
| RTP per mode | 96.50% design; must be within 96.00-96.70%, checked on the unrounded float (the RGS fails `rtp > 0.967`) |
| RTP spread between modes | <= 0.5% |
| max payout | 50,000x design; must be <= 500,000x |
| hit rate | every mode wins (non-zero) more often than 1 in 50 |
| modes | <= 20 (6 here) |
| buy costs | <= 1000x (2-star) and <= 1500x (3-star); costs are 3 / 100 / 300 / 500 / 500 |
| also checked | base mode 1x and cheapest; base std >= 0.6; max win more often than 1 in 10M; 3-star risk band (etl10k <= 0.8, etl40b <= 0.9, prob5k <= 0.01, prob10k <= 0.005, CVaR <= 800); LUT and book payouts identical; ids, format, weights; every book replays under the event contract |

## Sources (what produced each number)

| tag | source | how it was run |
|---|---|---|
| **[RGS]** | `math-sdk/utils/rgs_verification.py` (repo copy) | (1) `execute_all_tests(GameConfig())`, the same call `run.py --checks` makes ("fast path": sidecar SHA-256 and payout hash). (2) The same module's `verify_lookup_format`, `verify_books_and_payout_mults`, `compare_payout_values` and `get_lut_statistics`, with every book actually read ("full path"). Unrounded statistics come from the same `utils/analysis/distribution_functions.py` functions, because `to_dict()` rounds to 3 dp. Its `stats_summary.json` (written to a cwd-relative path) went to the session scratch folder, not into the game. |
| **[VB]** | `math-sdk/games/slayride/verify_books.py --modes <mode>` | Run once per mode without `--write-index`, so nothing is written. Every mode prints "all books replay cleanly" and exits 0. |
| **[JP]** | `math-sdk/games/slayride/jackpot_stats.py` | Read-only, all modes. Its numbers count jackpot events per round. |
| **[LUT]** | LUT-weighted book scan (session script) | Every book in `books_<mode>.jsonl.zst` is weighted by `weight / sum(weights)` from `lookUpTable_<mode>_0.csv`. Events are counted by context: base spin (also chance and nitro), PREMIUM / MIDNIGHT free spins, or the FILL UP board. Reported as "1 in N rounds" = 1 / P(round has at least one). It also checks book id == LUT line, LUT payout == book payout, and that the per-source sums equal `payoutMultiplier` for every book (0 problems in every mode). |
| **[FX]** | Fixture picker (session script) | Replays each book with `verify_books.Replay` (imported; its `main()` is not run) for tags such as `mixed_trigger`, then keeps the highest-LUT-weight books per category. |

Running `run.py --no-sims --checks` was avoided on purpose: before checking, it always calls `OptimizationSetup` and `generate_configs`, which rewrite `library/configs`.

Environment: `math-sdk/.venv`, created with `uv venv --python 3.12` (CPython 3.12.10). The PyPI packages from `requirements.txt` were installed; its `-e git+https://github.com/StakeEngine/math-sdk...` line was skipped (GitHub, not PyPI), and the local math-sdk is imported through `sys.path` as `run.py` does. The venv's `.pyd` extensions will not load from this repo path, which is longer than 260 characters ("filename or extension is too long"). The same venv was therefore run through a short directory junction in the session temp folder.

## Files verified

`index.json`: 6 modes, costs 1 / 3 / 100 / 300 / 500 / 500, each pointing to its LUT and books file in the upload root (SHA-256 `5877f6d5...e3685`).

| mode | LUT rows = books | LUT SHA-256 | books SHA-256 (= sidecar `file_hash`) | books packed / unpacked | largest book |
|---|---|---|---|---|---|
| base | 100,000 | `0d9f11ca...016c4` | `c8995023...c0c56` | 41.6 MiB / 470 MiB | 119 KiB |
| chance | 50,000 | `82171284...49a40` | `e4e2b002...0627d` | 27.7 MiB / 315 MiB | 124 KiB |
| fillup | 20,000 | `b25d503c...592b2` | `e12b4c7a...398ef` | 28.6 MiB / 505 MiB | 125 KiB |
| premium | 20,000 | `29f1f34b...1fd0` | `f28ab7f0...ba7fa6` | 86.2 MiB / 814 MiB | 163 KiB |
| nitro | 20,000 | `293ae1d6...943ca` | `f4c8f25c...baf1d` | 13.0 MiB / 128 MiB | 37 KiB |
| midnight | 20,000 | `46a415a6...a47ea` | `ff5bd922...b6948` | 75.5 MiB / 714 MiB | 157 KiB |

Every book is well under the 1 MB per-book limit and the 4 GiB per-mode limit. Ids are 0..n-1 in LUT order, so **book id = LUT line (0-indexed) = replay event id**. Weights are integers and every weight sum is about 2^50 (1.1259e15, far under 2^64). Payouts are integer hundredths in 0.1x steps (`verify_lookup_format` asserts `payout % 10 == 0`). The smallest gap between distinct payouts is 0.1x, or 0.4x in nitro and midnight. No book has weight 0. The chance LUT has 15 books at weight 1 (effectively never drawn, about 1 in 1e15).

## Per-mode results [RGS]

| mode | cost | RTP (unrounded) | wins 1 in | max win | max win odds | std (x bet) | std / cost | etl10k | etl40b | prob5k* | prob10k* | CVaR / cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 1 | 0.9649999970 | 2.974 | 50,000x | 1 in 8,000,003 | 34.13 | 34.13 | 0.0235 | 0.6460 | 0.0000060 | 0.0000016 | 404.4 |
| chance | 3 | 0.9649999992 | 2.469 | 50,000x | 1 in 4,705,839 | 42.05 | 14.02 | 0.0376 | 0.7982 | 0.0000058 | 0.0000018 | 173.7 |
| fillup | 100 | 0.96499999998 | 1.000 | 50,000x | 1 in 250,000 | 189.11 | 1.89 | 0.5473 | 0.7000 | 0.0000393 | 0.0000244 | 18.7 |
| premium | 300 | 0.96499999997 | 1.000 | 50,000x | 1 in 200,008 | 461.89 | 1.54 | 0.6000 | 0.5107 | 0.000443 | 0.0000210 | 20.4 |
| nitro | 500 | 0.96499999999 | 1.250 | 50,000x | 1 in 200,000 | 1,153.99 | 2.31 | 0.6000 | 0.3471 | 0.00851 | 0.0000145 | 20.3 |
| midnight | 500 | 0.96499999998 | 1.000 | 50,000x | 1 in 200,000 | 1,072.06 | 2.14 | 0.6000 | 0.3380 | 0.00601 | 0.0000141 | 19.1 |

\* prob5k and prob10k are as the SDK reports them: scaled by 0.8 for cost >= 200 and 0.5 for cost >= 500. etl10k and etl40b are absolute, in bets. `std` is the SDK's value in base bets, not divided by cost.

- The fast path also passed for every mode: the sidecar SHA-256 matches the books, the payout hash matches the LUT, and the entry counts match. The full path's md5 comparison of book payouts against LUT payouts passed for every mode. The RGS script raised **no volatility warnings**.
- Closest to a limit: nitro prob5k 0.0085 (limit 0.01), chance etl40b 0.798 (limit 0.9), and premium/nitro/midnight etl10k 0.600 (limit 0.8). Base max-win odds of 1 in 8.0M are inside the 1 in 10M reachability guideline.
- Other values: median win is 0 (base, chance), 38.1x (fillup), 129.1x (premium), 168.0x (nitro), 167.2x (midnight). P(win < cost) is 0.947 / 0.852 / 0.715 / 0.710 / 0.885 / 0.864. Minimum payout is 0.6x (fillup), 0.2x (premium) and 4.0x (midnight). Nitro loses 20% of the time. The most likely single book is base 1 in 52,733, chance 1 in 7,977, and buys 1 in 2,000 (the `cap_books.py` cap).

## Compliance (gate criteria in **bold**)

| check | value | limit | pass |
|---|---|---|---|
| **RTP every mode** | 0.9649999970 to 0.96499999999 | 0.9600-0.9670, unrounded | yes (all 6) |
| RTP spread | 3.0e-9 | <= 0.005 | yes |
| **max payout** | 50,000x every mode | <= 500,000x | yes |
| **hit rate** | worst is base, 1 in 2.97 | more often than 1 in 50 | yes |
| **mode count** | 6 | <= 20 | yes |
| **buy costs** | 3 / 100 / 300 / 500 / 500 | <= 1000 (2-star), <= 1500 (3-star) | yes |
| base 1x and cheapest | 1.0 | | yes |
| base std | 34.13 | >= 0.6 | yes |
| max win reachable | worst is base, 1 in 8.0M | more often than 1 in 10M | yes |
| 3-star risk band | see table above | etl10k 0.8, etl40b 0.9, prob5k 0.01, prob10k 0.005, CVaR 800 | yes (all 6) |
| LUT = books | md5 equal; sidecars agree | | yes |
| event contract | [VB] "all books replay cleanly" in all 6 modes | | yes |

## As played: LUT-weighted player-visible frequencies [LUT], cross-checked with [JP]

### Base game (1x), per base round

**GP (guitar snowman, column multiplier).** It fires in 1 base spin in 5.3 (0.206 fires per spin). The snowman is visible on the opening reveal in 1 spin in 6.4; refills drop the rest.

| GP grade | multiplier | fires per spin | spins with one (1 in) | by multiplier |
|---|---|---|---|---|
| REGULAR | x2 / x4 | 0.1498 | 7.2 | x2 1 in 11.3, x4 1 in 18.0 |
| PLUS | x8 / x16 | 0.0483 | 21.1 | x8 1 in 31.1, x16 1 in 63.9 |
| PREMIUM | x32 / x64 | 0.00774 | 129.7 | x32 1 in 169.1, x64 1 in 549.0 |
| FULL TANK | MAX column | 0.0000191 | 52,391 | 99.4% of this is one 0x book (id 75166); the other 100 FULL TANK books end in a max-win MAX-cell cluster, 1 in 8.08M combined |

Two or more snowmen firing together in one step happens in 1 base spin in 77.6. Three or more happens 1 in 1,575.

**Other features per base spin:** Lighter (ZP) 1 in 2.9, Scratch Ticket (ST) 1 in 5.4, Gold Ticket (GT) 1 in 46.8. A cluster pays in 1 spin in 3.0.

**Bonus triggers (FS token = BS, XFS token = DS):**

| trigger | 1 in (base spins) | average bonus win | return per base bet (share of RTP) |
|---|---|---|---|
| Santa's Stash (FILL UP), exactly 3 FS tokens | 400.0 | 117.7x | 0.2709 + 0.0233 jackpots = 0.2942 (30.5%) |
| Snowed In (PREMIUM, FS bonus), 4+ FS tokens | 2,700.0 | 499.8x | 0.1796 + 0.0055 = 0.1851 (19.2%) |
| Naughty List (MIDNIGHT, XFS bonus), 3+ XFS tokens or a mixed 3+ with an XFS | 14,000.0 | 1,159.9x | 0.0807 + 0.0022 = 0.0829 (8.6%) |
| any bonus | 339.9 | | |
| tease: exactly 2 FS tokens on the reveal | 52.9 | | |
| tease: exactly 2 XFS tokens on the reveal | 310.4 | | |

The averages match the design's natural-bonus targets (118x / 500x / 1,160x). The pool has 201 mixed-token Naughty List books ([VB] tag `mixed_trigger`); their LUT-weighted share of triggers was not measured.

**Jackpots** ([JP] counts per event, [LUT] counts per round). A round with a jackpot anywhere in it happens 1 in 383. Per event: MINI 1 in 413, MINOR 1 in 2,247, MAJOR 1 in 10,471, GRAND 1 in 1,375,037. Jackpots return 0.0722 per bet (7.5% of RTP). **Inside the base spin itself** a "?" lands 1 in 686 spins, and the level split is MINI 81.8% / MINOR 12.7% / MAJOR 5.5% / **GRAND 0%**: no base-spin GRAND book exists, so GRAND only comes from a triggered bonus.

**Win sizes:** a win 1 in 2.97, of which 28.3% of spins return under 1x. Cumulative: >= 1x 1 in 18.8, >= 5x 1 in 54.4, >= 10x 1 in 100, >= 20x 1 in 193, >= 50x 1 in 304, >= 100x 1 in 455, >= 1,000x 1 in 16,901, >= 5,000x 1 in 167,944, >= 10,000x 1 in 644,007, and 50,000x 1 in 8,000,003.

**RTP split:** base-spin clusters 0.3616 plus base-spin jackpots 0.0412 is 0.4028 (41.7%); triggered bonuses are 0.5622 (58.3%).

### Naughty Chance (chance, 3x)

- GP per spin: 1 in 4.4 overall (0.253 fires). REGULAR 1 in 6.1, PLUS 1 in 15.7, PREMIUM 1 in 90.8. FULL TANK is 1 in 4.75M and always ends in the max win. Two or more together: 1 in 60.4.
- Triggers are 1.70x the base rate: Stash 1 in 235.3, Snowed In 1 in 1,588.2, Naughty List 1 in 8,235.3, any bonus 1 in 200.0.
- Jackpots: a round 1 in 91. Per event: MINI 1 in 109, MINOR 1 in 400, MAJOR 1 in 24,512, GRAND 1 in 2,991,468. In the chance spin itself a "?" lands 1 in 112, MINI 77% / MINOR 23%. MAJOR and GRAND only come from the bonuses (the base-spin MAJOR books have weight 1).
- Wins: 1 in 2.47. A return of at least the 3x cost happens 14.8% of the time; >= 50x 1 in 89.5; >= 1,000x 1 in 16,849.

### Bought modes (per buy)

| mode | GP per buy (per free spin) | GP grades | retrigger | jackpot in a buy | P(win >= cost) |
|---|---|---|---|---|---|
| Santa's Stash (fillup, 100x) | 1.53 pumps (pumpBoost); 66.3% of buys have one | x2 1 in 2.0, x4 3.3, x8 5.9, x16 11.2, x32 41.3, x64 206.6 (buys) | fillUpRetrigger 19.5% | 1 in 4.1; MINI 1 in 4, MINOR 27, MAJOR 64, GRAND 108,102; 8.7% of RTP | 28.5% |
| Snowed In (premium, 300x) | 2.34 (0.222 per free spin over 10.51 spins); 90.8% of buys | per free spin: REG 0.163, PLUS 0.052, PREM 0.0073 (1 in 13.8 buys); FULL TANK 1 in 217,509 buys | freeSpinRetrigger 9.8% | 1 in 2.2; MINI 1 in 2, MINOR 12, MAJOR 73, GRAND 2,847; 4.6% | 29.0% |
| Nog Bomb (nitro, 500x) | 0.295 per spin; 1 in 3.9 spins | REG 1 in 5.0, PLUS 16.1, PREM 81.4; no FULL TANK | none | 1 in 68; no GRAND | 11.5% |
| Naughty List (midnight, 500x) | 6.11 (0.595 per free spin over 10.27 spins); 99.8% of buys | per free spin: REG 0.446, PLUS 0.132, PREM 0.0171 (1 in 6.1 buys); FULL TANK 1 in 212,500 buys | freeSpinRetrigger 5.1% | 1 in 2.3; MINI 1 in 2, MINOR 16, MAJOR 244, GRAND 960; 2.4% | 13.6% |

Three or more snowmen firing together: Snowed In 1 in 174 buys, Naughty List 1 in 9.2 buys, Nog Bomb 1 in 2,238 spins.

## QA fixtures [FX]

An id is the book id, which equals the LUT line (0-indexed) and the replay event id within that mode's file. Within each category the pick is the highest-LUT-weight book. The full candidate lists (3 per category, about 200 categories) are in `G2-math.json` under `fixtures_all_candidates`.

| mode | normal win | big win | GP fire | jackpot | bonus trigger | max win |
|---|---|---|---|---|---|---|
| base | 2209 (6.3x), 28457 (21.6x), 0 (0.2x) | 70606 (189.2x), 95613 (125.8x), 11017 (111.7x), all base spin only | 72 REGULAR, 71052 PLUS, 3610 PREMIUM; FULL TANK 75166 (0x) and 1875 (max win); 2+ together 417 | 66137 MINI, 26668 MINOR, 40891 MAJOR (base spin); 60774 GRAND (in Naughty List) | 35477 Stash, 95751 Snowed In, 20842 Naughty List, 83589 Naughty List via mixed tokens | 1875, 2312, 2935 |
| chance | 7023 (9.9x), 28100 (48.2x), 113 (0.9x) | 23307 (118.4x), 11017 (111.7x), 37751 (96.0x) | 37751 REGULAR, 23307 PLUS, 9891 PREMIUM; FULL TANK 33 (max win) | 8015 MINI, 26668 MINOR (spin); 7997 MAJOR (Snowed In); 28711 GRAND (Naughty List) | 28653 Stash, 13672 Snowed In, 4980 Naughty List (mixed) | 33, 937, 1029 |
| fillup | 8674 (8.8x), 5117 (9.7x), 13228 (133.9x) | 43 (1,000.6x), 891 (1,028.2x) | 18128 x2, 16732 x32, 19119 x64 | 7704 MINI, 17672 MINOR, 1542 MAJOR, 12370 GRAND | bought; retrigger 16570, 13463 | 982, 2289, 2439 |
| premium | 11402 (93.5x), 16095 (76.7x), 12089 (347.2x) | 3670 (3,006.6x), 14070 (3,045.0x) | 11402 REGULAR, 5088 PREMIUM, 17504 (3+ together); FULL TANK 982 | 19060 MINI, 16095 MINOR, 11531 MAJOR, 18288 GRAND | bought; retrigger 11402, 15883 | 982, 1107, 2188 |
| nitro | 11227 (286.8x), 15768 (184.4x), 10833 (557.2x); loss 44 | 17589 (7,510.4x), 15110 (7,556.8x) | 11109 REGULAR, 14203 PLUS, 16624 PREMIUM, 9870 (2+ together) | 11227 MINI, 4583 MINOR, 6920 MAJOR (no GRAND in the pool) | none (no scatters) | 982, 1037, 1107 |
| midnight | 9103 (211.6x), 2040 (956.8x), 17478 (852.4x) | 224 (5,006.4x), 9214 (5,005.2x) | 9103 REGULAR, 17362 PREMIUM, 1485 (3+ together); FULL TANK 982 | 9103 MINI, 19038 MINOR, 16414 MAJOR, 224 GRAND | bought; retrigger 13186 | 982, 1107, 2188 |

Base extras: loss 1; tease with 2 FS tokens 38; tease with 2 XFS tokens 512. In buy modes, "big win" means at least 10x the cost and "normal" means below cost or between cost and 2x cost.

## Findings and open items (none block G2; also listed in `advisories` in the JSON)

1. **A base FULL TANK is almost always the same 0x board.** As played, a FULL TANK snowman fires 1 in 52,391 base spins, but 99.4% of that is book 75166, which pays 0x. The pool's other 100 FULL TANK books all reach max win and are 1 in 808M each (1 in 8.08M together). One more max-win book reaches the cap without a FULL TANK. The optimiser weights payout values, not features, so this one 0x FULL TANK book carries the same weight as any other 0x book. The frontend and rules should not present FULL TANK as a likely max win. Released math, so left unchanged.
2. **Jackpot odds as played are not the design's natural rates.** The design doc quotes a "?" 1 in 400 base spins and per-drop level weights of 860/115/22/3. As played, a base-spin "?" lands 1 in 686 with MINI 81.8 / MINOR 12.7 / MAJOR 5.5 / GRAND 0%. The rules screen must not quote those weights or 1 in 400 as odds.
3. **EVENTS.md is behind the books.** `freeSpinRetrigger` (Snowed In 9.8%, Naughty List 5.1% of buys), `fillUpRetrigger` and gauge reason `retrigger` (Stash 19.5%) appear in the books and are checked by `verify_books.py`. EVENTS.md never documents them, its section 6 (lines 289 and 293) still says "no retriggers", and its header says game id `falcos`. This is a documentation fix only; left untouched per the brief.
4. **Book counts.** Base has 100,000 books, chance 50,000 and each buy mode 20,000. Studio guidance (late 2026) asks for 100k+ simulations per mode. That is not one of this gate's criteria, and I could not confirm it is a hard block. These are the same files as High Peaks, whose approval history is not in this repo. Fixing it would mean re-simulating, which this stage forbids. The approval reviewer should confirm with Stake before upload.
5. **Not checked against the latest upstream RGS script.** The repo's local `rgs_verification.py` was used. It already has the 0.967 limit and cost-scaled p5k/p10k, but the upstream script was not pulled because network access was limited to PyPI. Re-run against upstream before upload.
6. **Design doc table is stale.** The table in `docs/highpeaks_DESIGN.md` is the pre-jackpot Falcos run (for example base std 26.8 and etl10k 0.01). Use this file's numbers.
7. **RTP split leans on bonuses.** In base mode the split is 41.7% base spins to 58.3% bonuses. This is informational only.
8. **Unrelated files in the tree.** `math-sdk/games/slayride/library/beta_cache/` (about 3 GB, gitignored) was created at 12:10 by `rgs/mock_rgs.py`, a separate running process. It is not part of the publish set and was not touched.

## Reproduce

```
cd math-sdk
uv venv --python 3.12 .venv && uv pip install --python .venv/Scripts/python.exe -r <requirements.txt without the -e git+ line>
# from a path short enough for .pyd loading (or via a junction to math-sdk):
.venv/Scripts/python.exe games/slayride/verify_books.py --modes base      # one mode per run; ~1 GB RAM peak for premium
.venv/Scripts/python.exe games/slayride/jackpot_stats.py
# RGS checks: call utils.rgs_verification.execute_all_tests(GameConfig()) directly with cwd outside the repo
# (do NOT use run.py --no-sims --checks on release files: it regenerates library/configs first)
```
