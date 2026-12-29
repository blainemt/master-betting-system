"""CLA-562 add-ons: NHL total residual moments (CLA-113 games_nhl) and maker-fill calibration at fill time."""
import json, math, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-562_scripts")
import cla562_xsport_pricing as M  # noqa: E402

out = {}
# NHL: closing total line tlc and final total ft
nhl = [r for r in M.rows("CLA-113_scripts/games_nhl.jsonl") if r.get("tlc") is not None and r.get("ft") is not None and r["d"] < M.HOLDOUT]
res = [float(r["ft"]) - float(r["tlc"]) for r in nhl]
out["nhl_total_moments"] = M.moments(res) if len(res) > 2 else {"n": len(res)}
out["nhl_dates"] = [min(r["d"] for r in nhl), max(r["d"] for r in nhl)] if nhl else None
# line-centred normal (live SD 2.2) on NHL rungs line +/- k, in-sample only (no training history): report as descriptive
cells = collections.defaultdict(list)
for r in nhl:
    L, T = float(r["tlc"]), float(r["ft"])
    for off in (1.0, 2.0, 3.0, 4.0):
        th = math.floor(L + off) + 0.5
        p = M.phi((th - L) / 2.2)
        cells["ceilNO+%d" % off].append({"y": 1 if T < th else 0, "p": p, "cl": r["d"]})
        th = math.ceil(L - off) - 0.5
        p = 1 - M.phi((th - L) / 2.2)
        cells["floorYES-%d" % off].append({"y": 1 if T > th else 0, "p": p, "cl": r["d"]})
out["nhl_live_normal_sd22"] = {k: M.cgap(v, "p") for k, v in cells.items()}

# maker fill: calibration of the last mid on filled legs; pooled across sports
F = []
for r in M.rows("CLA-090_scripts/legs_fl.jsonl"):
    if None in (r.get("hit"), r.get("fm"), r.get("lm"), r.get("fa"), r.get("la")) or r["tip"][:10] >= M.HOLDOUT:
        continue
    b0 = 2 * r["fm"] - r["fa"]
    if r["fa"] - b0 > 0.05 or b0 < 0.80 or b0 > 0.98:
        continue
    r.update(y=r["hit"], cl=r.get("gid") or r["e"], b0=b0,
             fs=1 if r["la"] <= b0 + 1e-9 else 0,
             fl=1 if (r["lm"] <= b0 + 1e-9 or (r.get("pm") is not None and r["pm"] <= b0 + 1e-9)) else 0)
    F.append(r)
for sp in ("nba", "ncaab", "nhl", "ALL"):
    S = [r for r in F if sp == "ALL" or r["s"] == sp]
    fs = [r for r in S if r["fs"]]
    fl = [r for r in S if r["fl"]]
    out["fill_" + sp] = {"n": len(S), "strict_vs_bid": M.cgap(fs, "b0"), "strict_vs_last_mid": M.cgap(fs, "lm"),
                         "loose_vs_bid": M.cgap(fl, "b0"), "loose_vs_last_mid": M.cgap(fl, "lm"),
                         "all_vs_bid": M.cgap(S, "b0"), "all_vs_first_mid": M.cgap(S, "fm"),
                         "strict_mean_move_pts": round(sum((r["lm"] - r["fm"]) * 100 for r in fs) / max(len(fs), 1), 2),
                         "net_maker_strict": round(sum(r["y"] - r["b0"] - M.fee_maker(r["b0"]) for r in fs) / max(len(fs), 1), 4),
                         "net_maker_loose": round(sum(r["y"] - r["b0"] - M.fee_maker(r["b0"]) for r in fl) / max(len(fl), 1), 4),
                         "net_taker_first_ask_all": round(sum(r["y"] - r["fa"] - M.fee_taker(r["fa"]) for r in S) / len(S), 4)}
M.dump("g_addon_nhl_and_fill.json", out)
print(json.dumps(out, indent=1))
