"""LUT-weighted (as played) scan of one Slay Ride mode's published books (read-only, streaming).

usage: python lut_scan.py <publish_files dir> <mode> <cost> <out json>

Every book is weighted by its lookup-table weight / total weight. Per round we count events by
context (base = a base-game spin incl. FUEL CHANCE and NITRO, premium / midnight = their free spins,
fillup = the FILL UP board) and report E[count per round] and P(round has >= 1).
Also: payout buckets, RTP split by source, structural checks (book id == LUT line, payout match),
and fixture candidates (highest LUT weight first).
"""
import heapq
import io
import json
import os
import sys
from collections import defaultdict

import zstandard

pub, mode, cost, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
CAP = 5_000_000

ids, W, P = [], [], []
with open(os.path.join(pub, f"lookUpTable_{mode}_0.csv"), encoding="utf-8") as fh:
    for line in fh:
        i, w, p = line.strip().split(",")
        ids.append(int(i)); W.append(int(w)); P.append(int(p))
n = len(ids)
tot = sum(W)
assert ids == list(range(n)), "LUT ids are not 0..n-1 in order"

E = defaultdict(float)        # expected count per round
R = defaultdict(float)        # P(round has >= 1)
src = defaultdict(float)      # weighted return by source (hundredths)
buckets = defaultdict(float)
problems = []
FIX = defaultdict(list)       # category -> heap of (weight, -id, payout)


def fix(cat, k):
    item = (W[k], -k, P[k])
    h = FIX[cat]
    if len(h) < 3:
        heapq.heappush(h, item)
    elif item > h[0]:
        heapq.heapreplace(h, item)


edges_x = [0, 0.0001, 1, 2, 5, 10, 20, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000]


def bucket(x):
    if x == 0:
        return "0"
    if x >= 50000:
        return "50000 (max)"
    for a, b in zip(edges_x[1:], edges_x[2:]):
        if a <= x < b:
            return f"[{a:g},{b:g})" if a >= 1 else f"(0,{b:g})"
    return "?"


with open(os.path.join(pub, f"books_{mode}.jsonl.zst"), "rb") as fh:
    stream = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
    k = -1
    for line in stream:
        if not line.strip():
            continue
        k += 1
        b = json.loads(line)
        if b["id"] != k:
            problems.append(f"line {k}: book id {b['id']}")
        if b["payoutMultiplier"] != P[k]:
            problems.append(f"line {k}: book payout {b['payoutMultiplier']} != LUT {P[k]}")
        p = W[k] / tot
        pay = b["payoutMultiplier"]
        x = pay / 100
        buckets[bucket(x)] += p
        if x > 0:
            buckets["_cost_ge"] += p * (x >= cost)

        c = defaultdict(int)
        ctx, bonus = "base", None
        base_win = 0
        paid = defaultdict(int)
        for e in b["events"]:
            t = e["type"]
            if t == "enterBonus":
                bonus = e["reason"]
                ctx = bonus
                c[f"trigger:{bonus}" + (":bought" if e["bought"] else "")] += 1
            elif t == "reveal":
                if e["gameType"] == "basegame":
                    ctx = "base"
                    names = [s["name"] for col in e["board"] for s in col[1:6]]
                    c["base:reveal"] += 1
                    nb, nd = names.count("BS"), names.count("DS")
                    if nb == 2:
                        c["base:tease_2BS_on_reveal"] += 1
                    if nd == 2:
                        c["base:tease_2DS_on_reveal"] += 1
                    c["base:GP_on_reveal"] += names.count("GP")
                else:
                    ctx = bonus or "free?"
                    c[f"{ctx}:freespin"] += 1
            elif t == "freeSpinTrigger" and not e.get("positions") == []:
                syms = e["symbol"]
                c[f"trigger_symbol:{syms}"] += 1
            elif t == "featureFire":
                kind = e["kind"]
                if kind == "pump":
                    c[f"{ctx}:GP_fire"] += 1
                    c[f"{ctx}:GP_{e['grade']}"] += 1
                    c[f"{ctx}:GP_x{e['mult']}" if e["mult"] else f"{ctx}:GP_fulltank_xMAX"] += 1
                else:
                    c[f"{ctx}:{kind}"] += 1
            elif t == "maxCells":
                c[f"{ctx}:maxCells"] += 1
            elif t == "pumpBoost":
                c["fillup:GP_fire"] += 1
                c[f"fillup:GP_x{e['mult']}"] += 1
            elif t == "fillUpLand":
                for cell in e["cells"]:
                    if cell["name"] in ("GP", "ST", "GT", "BS"):
                        c[f"fillup:land_{cell['name']}"] += 1
            elif t == "fillUpRetrigger":
                c["fillup:retrigger"] += 1
            elif t == "collect" and not e["removed"]:
                c[f"fillup:collect_{e['kind']}"] += 1
            elif t == "jackpotDrop":
                c[f"{ctx}:jackpot_drop"] += 1
                c["any:jackpot_drop"] += 1
            elif t == "jackpotWin":
                c[f"{ctx}:jackpot_{e['level']}"] += 1
                c[f"any:jackpot_{e['level']}"] += 1
                c["any:jackpot"] += 1
                c[f"{ctx}:jackpot"] += 1
                paid[f"jackpot@{ctx}"] += e["amount"]
            elif t == "winInfo":
                paid[f"clusters@{ctx}"] += e["totalWin"]
                c[f"{ctx}:cluster_pay_step"] += 1
                if any(w["meta"].get("maxWin") for w in e["wins"]):
                    c[f"{ctx}:max_cluster"] += 1
            elif t == "fillUpEnd":
                paid["fillup_board"] += e["win"]
            elif t == "wincap":
                c["wincap_event"] += 1
            elif t == "freeSpinRetrigger":
                c[f"{ctx}:retrigger"] += 1
        if sum(paid.values()) != pay:
            problems.append(f"book {k}: sources {sum(paid.values())} != payout {pay}")
        for key, v in paid.items():
            src[key] += p * v / 100
        for key, v in c.items():
            E[key] += p * v
            R[key] += p * (v > 0)

        # ---------------- fixture candidates
        nat_trig = [kk for kk in c if kk.startswith("trigger:") and not kk.endswith(":bought")]
        has_jp = c.get("any:jackpot", 0) > 0
        if pay == 0:
            fix("loss", k)
        if mode in ("base", "chance"):
            if 0 < x < 50 and not nat_trig and not has_jp:
                fix("normal_win (0<win<50x, no bonus, no jackpot)", k)
            if x >= 50 and pay < CAP and not nat_trig and not has_jp:
                fix("big_win (>=50x, base spin only, no jackpot)", k)
        else:
            if 0 < x < cost:
                fix("normal_win (0<win<cost)", k)
            if x >= 10 * cost and pay < CAP:
                fix("big_win (>=10x cost, below max)", k)
        for g in ("regular", "plus", "premium", "fulltank"):
            for cx in ("base", "premium", "midnight"):
                if c.get(f"{cx}:GP_{g}"):
                    fix(f"gp_fire_{g}@{cx}", k)
        if c.get("fillup:GP_fire"):
            fix("gp_fire@fillup (pumpBoost)", k)
        for lv in ("mini", "minor", "major", "grand"):
            if c.get(f"any:jackpot_{lv}"):
                fix(f"jackpot_{lv}", k)
        for tk in nat_trig:
            fix(f"bonus_{tk}", k)
        if c.get("trigger_symbol:DS") and c.get("trigger:midnight") and mode in ("base", "chance"):
            pass
        if c.get("fillup:retrigger"):
            fix("fillup_retrigger", k)
        if pay == CAP:
            fix("max_win (50,000x)", k)

hits = 1 - buckets.get("0", 0)
PMAX, WMAX = max(P), max(W)
res = {
    "mode": mode, "cost": cost, "books": k + 1, "lut_rows": n, "weight_sum": tot,
    "rtp": sum(src.values()) / cost,
    "hit_rate": hits, "hit_one_in": (1 / hits) if hits else None,
    "p_win_ge_cost": buckets.pop("_cost_ge", 0),
    "max_payout_x": PMAX / 100,
    "max_payout_lut_prob": sum(W[i] for i in range(n) if P[i] == PMAX) / tot,
    "max_payout_books": sum(1 for i in range(n) if P[i] == PMAX),
    "max_payout_books_weight_gt0": sum(1 for i in range(n) if P[i] == PMAX and W[i] > 0),
    "heaviest_book_prob": WMAX / tot, "heaviest_book_id": W.index(WMAX),
    "zero_weight_books": sum(1 for w in W if w == 0),
    "buckets": dict(sorted(buckets.items())),
    "return_by_source_x": {k2: v / cost for k2, v in sorted(src.items())},
    "per_round_expected": dict(sorted(E.items())),
    "per_round_prob": dict(sorted(R.items())),
    "fixtures": {cat: [{"id": -i, "weight": w, "payout_x": pp / 100, "one_in": (tot / w) if w else None}
                       for (w, i, pp) in sorted(h, reverse=True)] for cat, h in sorted(FIX.items())},
    "problems": problems[:50], "n_problems": len(problems),
}
with open(out, "w", encoding="utf-8") as fh:
    json.dump(res, fh, indent=1)
print(f"{mode}: books {k + 1}, rtp {res['rtp']:.6f}, hit 1 in {res['hit_one_in']:.3f}, problems {len(problems)} -> {out}", flush=True)
