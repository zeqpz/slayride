"""QA fixture picker for one Slay Ride mode (read-only). Streams the published books, replays each with
verify_books.Replay (the game's own contract checker, imported - nothing written) for its tags, adds context
(base spin vs bonus), and keeps the 3 highest-LUT-weight books per category (ties -> lowest id).
Book id == LUT line (0-indexed) == replay event id.

usage: python fixtures.py <game dir> <mode> <cost> <out json>
"""
import heapq
import io
import json
import os
import sys
from collections import defaultdict

game, mode, cost, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
sys.path.insert(0, game)
import verify_books as vb  # noqa: E402  (module import only: no main(), no --write-index)
import zstandard  # noqa: E402

pub = os.path.join(game, "library", "publish_files")
W, P = [], []
with open(os.path.join(pub, f"lookUpTable_{mode}_0.csv"), encoding="utf-8") as fh:
    for line in fh:
        _, w, p = line.strip().split(",")
        W.append(int(w)); P.append(int(p))
tot = sum(W)
CAP = 5_000_000
FIX = defaultdict(list)
stat = defaultdict(float)
rp = vb.Replay(vb._CFG.paytable, vb._CFG)
fails = 0


def fix(cat, k):
    item = (W[k], -k)
    h = FIX[cat]
    if len(h) < 3:
        heapq.heappush(h, item)
    elif item > h[0]:
        heapq.heapreplace(h, item)


with open(os.path.join(pub, f"books_{mode}.jsonl.zst"), "rb") as fh:
    for k, line in enumerate(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")):
        b = json.loads(line)
        assert b["id"] == k
        tags = set()
        try:
            rp.run(b, tags)
        except vb.Fail:
            fails += 1
            continue
        p = W[k] / tot
        x = b["payoutMultiplier"] / 100
        ctx, spin = "base", 0
        gp = defaultdict(set)          # ctx -> grades fired
        groups = defaultdict(int)      # (ctx, spin, step) -> pumps fired together
        jp_ctx = set()
        bonus_nat = set()
        tease = set()
        for e in b["events"]:
            t = e["type"]
            if t == "enterBonus":
                ctx = e["reason"]
                if not e["bought"]:
                    bonus_nat.add(e["reason"])
            elif t == "reveal":
                spin += 1
                if e["gameType"] == "basegame":
                    ctx = "base"
                    names = [s["name"] for col in e["board"] for s in col[1:6]]
                    if names.count("BS") == 2:
                        tease.add("2BS")
                    if names.count("DS") == 2:
                        tease.add("2DS")
            elif t == "featureFire" and e["kind"] == "pump":
                gp[ctx].add(e["grade"])
                groups[(ctx, spin, e["step"])] += 1
            elif t == "pumpBoost":
                gp["fillup"].add(f"x{e['mult']}")
            elif t == "jackpotWin":
                jp_ctx.add(ctx)
                fix(f"jackpot_{e['level']}@{ctx}", k)
        multi = any(n >= 2 for (c, _, _), n in groups.items() if c == "base")
        multi_any = max(groups.values(), default=0)
        stat["p_base_spin_2plus_pumps_together"] += p * multi
        stat["p_any_step_3plus_pumps_together"] += p * (multi_any >= 3)
        plain = not bonus_nat and not jp_ctx
        if x == 0:
            fix("loss", k)
        if mode in ("base", "chance"):
            if plain and 0 < x < 1:
                fix("win_under_1x", k)
            if plain and 1 <= x < 10:
                fix("win_1x_to_10x", k)
            if plain and 10 <= x < 50:
                fix("win_10x_to_50x", k)
            if plain and 50 <= x and b["payoutMultiplier"] < CAP:
                fix("big_win_50x_plus_base_spin", k)
            for r in sorted(bonus_nat):
                fix(f"bonus_trigger_{r}", k)
            if "mixed_trigger" in tags:
                fix("bonus_trigger_midnight_mixed_tokens", k)
            if not bonus_nat and "2BS" in tease:
                fix("tease_2_FS_tokens_no_trigger", k)
            if not bonus_nat and "2DS" in tease:
                fix("tease_2_XFS_tokens_no_trigger", k)
            if "base" in jp_ctx:
                fix("jackpot_in_base_spin", k)
        else:
            if 0 < x < cost:
                fix("win_below_cost", k)
            if cost <= x < 2 * cost:
                fix("win_cost_to_2x_cost", k)
            if 10 * cost <= x and b["payoutMultiplier"] < CAP:
                fix("big_win_10x_cost_plus", k)
        if 1000 <= x and b["payoutMultiplier"] < CAP:
            fix("win_1000x_plus_below_max", k)
        for c, grades in gp.items():
            for g in grades:
                fix(f"gp_{g}@{c}" + ("" if c != "base" or mode not in ("base", "chance") else ("_paying" if x > 0 else "_dead_spin")), k)
        if multi:
            fix("gp_2plus_pumps_fire_together@base", k)
        if multi_any >= 3:
            fix("gp_3plus_pumps_fire_together", k)
        if "max_cells" in tags:
            fix("fulltank_max_cells" + ("_then_max_win" if b["payoutMultiplier"] >= CAP else "_no_max_win"), k)
        for lv in ("mini", "minor", "major", "grand"):
            if f"jackpot_{lv}" in tags:
                fix(f"jackpot_{lv}", k)
        if "retrigger" in tags:
            fix("freespin_retrigger", k)
        if "fill_retrigger" in tags:
            fix("fillup_retrigger", k)
        if b["payoutMultiplier"] >= CAP:
            fix("max_win_50000x", k)

res = {
    "mode": mode, "books": k + 1, "replay_fails": fails,
    "stats": dict(stat),
    "fixtures": {c: [{"id": -i, "payout_x": P[-i] / 100, "lut_one_in": round(tot / w) if w else None}
                     for (w, i) in sorted(h, reverse=True)] for c, h in sorted(FIX.items())},
}
json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
print(f"{mode}: {k + 1} books, replay fails {fails}, categories {len(FIX)} -> {out}", flush=True)
