"""Fixed admission rule, forward half (Dec 15-26), broken down by sport x class."""
import sys, json, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze as A  # noqa: E402

L = A.load_panel()
fwd = [r for r in L if r["slate"] >= "2026-12-15"]
ok = lambda r: 0.85 <= r["a"] < 0.95 and r["w"] <= 0.03 and r["mid"] >= 0.85
g = collections.defaultdict(list)
for r in fwd:
    g[(r["sport"], r["cls"], "admit" if ok(r) else ("reject80" if r["a"] >= 0.80 else "below80"))].append(r)
out = {}
for k, v in sorted(g.items()):
    if len(v) >= 40 and k[2] != "below80":
        s = A.summarize(v); out["|".join(k)] = s
        print(k, s["n"], s["clusters"], s["hit"], s["ask"], s["hit_minus_ask_pp"], s["se_pp"], s["e"])
json.dump(out, open(HERE / "out/a1_by_class.json", "w"), indent=1)
