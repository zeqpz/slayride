"""Which shipped files nothing names any more, and which names lead nowhere.

  python tools/slayride/qa/orphans.py [--seen LOG.json ...]

Reads every .html .js .css .json under frontend/ and looks for each asset: by its path, by its file name, or by a name the code
puts together (`assets/sym/${density}/${id}_${clip}.webp`): every template literal or string sum that starts in a known folder is
turned into a pattern. --seen takes the logs of slowlink.py (GET /__log) from real play: a file fetched there is in use whatever
the search says. Prints what is left, by folder, with sizes. It deletes nothing.
"""
import json, os, re, sys
HERE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../frontend"))
A = sys.argv[1:]
seen = set()
if "--seen" in A:
    for f in A[A.index("--seen") + 1:]:
        d = json.load(open(f)); d = d if isinstance(d, list) else [e for rs in d.values() for r in rs for e in r["log"]]
        seen |= {(e.get("path") or e.get("p")).lstrip("/") for e in d}
files, text = [], []
for d, _, fs in os.walk(HERE):
    for f in fs:
        p = os.path.relpath(os.path.join(d, f), HERE).replace("\\", "/")
        files.append(p)
        if f.endswith((".html", ".js", ".css", ".json")) and "pixi" not in f: text.append((p, open(os.path.join(d, f), encoding="utf-8").read()))
def said(t):                                            # without comments, and without the loading bar's table of sizes
    t = re.sub(r"/\*sizes\*/.*?/\*end\*/", "", t, flags=re.S); t = re.sub(r"/\*.*?\*/|<!--.*?-->", "", t, flags=re.S)
    return re.sub(r"(?m)(^|\s)//.*$", "", t)
ALL = "\n".join(said(t) for p, t in text if not p.startswith("assets/"))   # (a manifest names its own sheet: that is not a use)
names = set(re.findall(r"[\w.@-]+\.(?:webp|png|ogg|aac|json|bin|woff2?|gz)", ALL)); paths = set(re.findall(r"assets/[\w./@-]+", ALL))
words = set(re.findall(r"[\w-]+", ALL))
words |= {re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", w).lower() for w in words}          # reelStop -> reel_stop (the sounds)
pats = []
for m in re.finditer(r"assets/[^\"'`\s)]*\$\{[^`\"']*", ALL):
    s = re.sub(r"\$\{[^}]*\}", "\0", m[0])
    if len(s.split("\0")[0]) < len("assets/") + 2: continue        # assets/${anything}: would name every file there is
    pats.append(re.compile("^" + ".+".join(re.escape(x) for x in s.split("\0")) + ("$" if "." in s.split("\0")[-1] else "")))
left = {}
for p in files:
    if not p.startswith("assets/") or p in seen: continue
    n = p.rsplit("/", 1)[-1]; wav = re.sub(r"\.(ogg|aac)$", ".wav", n)
    if p in paths or n in names or wav in ALL and wav != n or any(r.match(p) for r in pats): continue
    # a name the code finishes by itself (sfx("jp_win_" + tier), `${base}/${part}_${shape}.webp`): the stem, the stem
    # without its number, or its beginning up to an underscore as a word anywhere counts as a mention
    st = re.sub(r"^sfx_", "", n.rsplit(".", 1)[0]); w = st.split("_")
    if st in words or re.sub(r"_\d+$", "", st) in words or any("_".join(w[:k]) + "_" in words for k in range(1, len(w))): continue
    left.setdefault(p.rsplit("/", 1)[0], []).append((os.path.getsize(os.path.join(HERE, p)), n))
for d, v in sorted(left.items()): print(f"{sum(s for s, _ in v)/1000:8.0f}K {d}: " + ", ".join(n for _, n in sorted(v, reverse=True)))
print("total", round(sum(s for v in left.values() for s, _ in v) / 1e6, 2), "MB in", sum(map(len, left.values())), "files")
missing = [p for p in paths if re.search(r"\.(webp|png|ogg|aac|json|bin|woff2?)$", p) and p not in files]
print("named but not there:", missing)
