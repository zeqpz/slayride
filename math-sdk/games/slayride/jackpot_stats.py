"""LUT-weighted (as played) RTP and Santa's Sacks frequencies per mode, from the published books: every sack
bursting anywhere in a round, and (second line) on the round's own base spin - before any bonus starts - with the
share of the mode's return the sacks carry and the average prize per sack.

    python jackpot_stats.py [modes...]
"""
import io, json, os, sys
from collections import defaultdict
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, "library", "publish_files")
COST = {"base": 1, "chance": 3, "fillup": 100, "premium": 300, "nitro": 500, "midnight": 500}

for mode in sys.argv[1:] or list(COST):
    w = {}
    for line in open(os.path.join(PUB, f"lookUpTable_{mode}_0.csv")):
        i, wt, p = line.strip().split(",")
        w[int(i)] = int(wt)
    tot = sum(w.values())
    rtp = hit = drops = jpret = 0.0
    lv = defaultdict(float)
    base_lv, base_ret, avg = defaultdict(float), 0.0, defaultdict(lambda: [0.0, 0.0])
    with open(os.path.join(PUB, f"books_{mode}.jsonl.zst"), "rb") as fh:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            b = json.loads(line)
            p = w[b["id"]] / tot
            rtp += p * b["payoutMultiplier"] / 100
            hit += p * (b["payoutMultiplier"] > 0)
            got, in_bonus = False, False
            for e in b["events"]:
                if e["type"] in ("enterBonus", "freeSpinTrigger"):
                    in_bonus = True
                if e["type"] == "jackpotWin":
                    lv[e["level"]] += p
                    jpret += p * e["amount"] / 100
                    avg[e["level"]][0] += p * e["mult"]
                    avg[e["level"]][1] += p
                    if not in_bonus and mode in ("base", "chance", "nitro"):
                        base_lv[e["level"]] += p
                        base_ret += p * e["amount"] / 100
                    got = True
            drops += p * got
    c = COST[mode]
    one = lambda x: f"1 in {1/x:,.0f}" if x > 0 else "never"
    print(f"{mode:9} RTP {rtp/c:.4f}  hit {one(hit)}  rounds with a jackpot {one(drops)}  "
          f"sacks return {jpret/c:.4f} per bet ({jpret / rtp:.1%} of RTP)  "
          + "  ".join(f"{k} {one(v)}" for k, v in sorted(lv.items(), key=lambda kv: -kv[1])))
    if base_lv:
        n = sum(base_lv.values())
        print(f"{'':9} on the base spin: a sack {one(n)}, return {base_ret/c:.4f}  "
              + "  ".join(f"{k} {one(v)} ({v / n:.1%})" for k, v in sorted(base_lv.items(), key=lambda kv: -kv[1])))
    print(f"{'':9} average prize: " + "  ".join(f"{k} {a / q:,.2f}x" for k, (a, q) in avg.items() if q))
