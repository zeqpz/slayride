"""Write the sizes the loading bar counts by into frontend/loader.js: every picture the opening screens and the resting board can
show, in KB. Run it after changing one of them (a stale size only makes the bar a little uneven).

  python tools/slayride/load_sizes.py
"""
import os, re
F = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../frontend"))
WANT = re.compile(r"^(frame_|logo|bonus_btn|board_bg|cards/|sacks/|jackpot/|flat/[BD]S|panels/price|scene/base/plate|world/base/|world/x/snow|world/flames|spine/)")
out = {}
for d, _, fs in os.walk(os.path.join(F, "assets")):
    for f in fs:
        p = os.path.relpath(os.path.join(d, f), os.path.join(F, "assets")).replace("\\", "/")
        kb = round(os.path.getsize(os.path.join(d, f)) / 1000)
        if f.endswith(".webp") and kb >= 30 and WANT.match(p): out[p[:-5]] = kb
s = open(os.path.join(F, "loader.js"), encoding="utf-8", newline="").read()
t = "{" + ", ".join(f'"{k}": {v}' for k, v in sorted(out.items())) + "}"
s2 = re.sub(r"/\*sizes\*/\{.*?\}/\*end\*/", lambda m: "/*sizes*/" + t + "/*end*/", s, flags=re.S)
open(os.path.join(F, "loader.js"), "w", encoding="utf-8", newline="").write(s2)
print(len(out), "pictures,", sum(out.values()), "KB in all;", len(t), "characters")
