"""Gate 3 - Outline (pipeline section 6.3). Writes qa/reports/<date>/G3-outline.json and prints the verdict line.

    .venv/Scripts/python.exe qa/gates/g3_outline.py
"""
import ast, datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = lambda *a: os.path.join(ROOT, *a)
checks = []


def check(cid, ok, note=""):
    checks.append({"id": cid, "pass": bool(ok), "note": note})


# schemas: every contract parses
contracts = {}
for f in ("symbols", "features", "screens", "clips", "audio_cues", "assets", "budgets"):
    try:
        contracts[f] = json.load(open(P("contracts", f + ".json"), encoding="utf-8"))
        check(f"schema.{f}", True)
    except Exception as e:
        check(f"schema.{f}", False, str(e)[:200])

# symbol table covers every id the math can land (read from the math config, not retyped)
src = open(P("math-sdk", "games", "slayride", "game_config.py"), encoding="utf-8").read()
ids = set()
for name in ("PAYING", "FEATURES", "SCATTERS"):
    m = re.search(rf"^{name}\s*=\s*(\(.*?\))", src, re.M)
    ids |= set(ast.literal_eval(m.group(1)))
rows = {r["id"]: r for r in contracts.get("symbols", {}).get("symbols", [])}
missing = sorted(ids - rows.keys())
check("symbols.coverage", not missing, f"math ids {sorted(ids)}; missing rows {missing}")

# clips: every symbol's clip class exists
classes = contracts.get("clips", {}).get("classes", {})
bad = [r["id"] for r in rows.values() if r.get("clip_class") not in classes]
check("clips.coverage", not bad, f"rows without a clip class: {bad}")

# cues: every bonus intro and the base screens are named in screens.json
screens = {s["id"] for s in contracts.get("screens", {}).get("screens", [])}
need = {"intro", "features", "base", "page_close", "bonus_buy", "bonus_outro"} | {f"bonus_intro.{m}" for m in ("fillup", "premium", "midnight", "nitro")}
check("screens.transitions", need <= screens, f"missing {sorted(need - screens)}")

# assets, budgets
check("assets.rows", len(contracts.get("assets", {}).get("assets", [])) >= 20)
b = contracts.get("budgets", {})
check("budgets", all(k in b for k in ("memory_mb", "cold_load_s_at_20mbps", "frame_p95_ms_at_4x_throttle", "bytes_mb")))

# scene map: key light, fill, rim, layers with bands and light notes
sm = open(P("art", "scene_map.yaml"), encoding="utf-8").read()
check("scene_map", all(k in sm for k in ("key_light:", "fill:", "rim:", "layers:", "band:", "light_facing:")))

# no generation yet
prov = P("art", "provenance.jsonl")
n = sum(1 for _ in open(prov)) if os.path.exists(prov) else 0
check("no_generation", n == 0, f"{n} provenance rows")

# art bible skeleton: nine section headings
bible = open(P("docs", "art_bible.md"), encoding="utf-8").read()
heads = re.findall(r"^## \d\. ", bible, re.M)
check("art_bible.sections", len(heads) == 9, f"{len(heads)} sections")

result = "PASS" if all(c["pass"] for c in checks) else "FAIL"
day = datetime.date.today().isoformat()
os.makedirs(P("qa", "reports", day), exist_ok=True)
json.dump({"gate": "G3 outline", "game": "slayride", "ran": day, "result": result, "checks": checks},
          open(P("qa", "reports", day, "G3-outline.json"), "w"), indent=1)
first = next((c for c in checks if not c["pass"]), None)
print(f"[G3 outline]: {result}" + (f" {first['id']} {first['note']}" if first else ""))
sys.exit(0 if result == "PASS" else 1)
