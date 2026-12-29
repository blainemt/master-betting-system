"""CLA-562: NHL final-total tail rates by season (a3 finals, no lines) and implied normal SD check."""
import json, math, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-562_scripts")
import cla562_xsport_pricing as M  # noqa: E402

G = [g for g in M.rows("CLA-550_scripts/a3_games_unified.jsonl") if g["sp"] == "nhl" and g.get("T") is not None and g["d"] < M.HOLDOUT]
by = collections.defaultdict(list)
for g in G:
    by[M.season_of("nhl", g["d"])].append(float(g["T"]))
out = {}
for s, v in sorted(by.items()):
    n = len(v)
    m = sum(v) / n
    var = sum((x - m) ** 2 for x in v) / (n - 1)
    out[str(s)] = {"n": n, "mean": round(m, 3), "var": round(var, 3), "sd": round(math.sqrt(var), 3),
                   "p_ge10": round(sum(1 for x in v if x >= 10) / n, 4), "p_ge11": round(sum(1 for x in v if x >= 11) / n, 4),
                   "p_ge9": round(sum(1 for x in v if x >= 9) / n, 4),
                   "se_ge10": round(math.sqrt((sum(1 for x in v if x >= 10) / n) * (1 - sum(1 for x in v if x >= 10) / n) / n), 4)}
# live-formula claim for NO Over 9.5 at line 6.5 / 5.5 with a fair main line, SD 2.2 vs 2.56
for L in (5.5, 6.5):
    for sd in (2.2, 2.56):
        out["live_claim_NO_over9.5_line%.1f_sd%.2f" % (L, sd)] = round(M.phi((9.5 - L) / sd), 4)
M.dump("h_nhl_tail_rates.json", out)
print(json.dumps(out, indent=1))
