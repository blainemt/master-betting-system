"""CLA-419 analysis 8: Dabble assists legs by cushion = line - as-of 20-game assist mean (pg140, strictly prior)."""
import json, os, re, unicodedata, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
norm = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
pg = collections.defaultdict(list)
for line in open(R + "CLA-140_scripts/pg140.jsonl"):
    r = json.loads(line)
    pg[norm(r["n"])].append(r)
for v in pg.values():
    v.sort(key=lambda r: r["dt"])
D = [json.loads(l) for l in open(R + "CLA-088_scripts/legs_u.jsonl")]
A = [d for d in D if d.get("lg") == "nba" and d.get("stat") == "assists" and d.get("hit") is not None and d["date"] <= "2026-12-26"]
rows = []
for d in A:
    h = [r for r in pg.get(norm(d["player"]), []) if r["d"] < d["date"]][-20:]
    if len(h) < 5:
        continue
    m20 = sum(r["ast"] for r in h) / len(h)
    cush = (d["line"] - m20) if d["side"] == "less" else (m20 - d["line"])
    rows.append({"side": d["side"], "cush": cush, "hit": d["hit"], "p": d.get("pf"), "date": d["date"], "n": len(h)})
print("joined", len(rows), "of", len(A))
for side in ("less", "more"):
    for lo, hi in ((-99, 0), (0, 1.5), (1.5, 3), (3, 99)):
        rr = [r for r in rows if r["side"] == side and lo <= r["cush"] < hi]
        if rr:
            ps = [r["p"] for r in rr if r["p"] is not None]
            print(f"{side} cushion {lo}..{hi}: n={len(rr)} hit={sum(r['hit'] for r in rr)/len(rr):.3f} model_p={sum(ps)/len(ps) if ps else float('nan'):.3f} dates={len({r['date'] for r in rr})}")
