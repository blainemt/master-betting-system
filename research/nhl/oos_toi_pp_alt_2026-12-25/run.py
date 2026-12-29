"""NHL Specialist OOS checkpoint (Dec 25 2026): TOI trend/surge, PP usage / high-TOI role, and alt-line threshold calibration.
Zero DB. Read-only inputs:
  - data/predictions/nhl_2026-*.json (canonical only; _rerun/provenance ignored)
  - research/nhl/goalie_features_cache/nhl_games.pkl

Preregistered before outcomes were computed (this docstring written first):
Periods (same 49 canonical slates as the Dec 23/24 checkpoints):
  - discovery: 2026-10-21 .. 2026-11-30 (33 slates)
  - holdout:   2026-12-01 .. 2026-12-16 (13 slates)
  - forward:   2026-12-17 .. 2026-12-22 (3 slates: Dec 17, 18, 21)
Universe: skaters with toi > 0 joined on (date, playerId) to nhl_games.pkl.
Bias = (hit_rate - mean_model_p) * 100 (percentage points; negative = model overconfident).
Bootstrap: 1,000 reps clustered by gameId, seed 25.

Strictly pre-game features (only nhl_games.pkl rows with date < slate date, toi > 0, ordered by date):
  - toi_surge = mean TOI of the player's last 5 prior games minus mean TOI of the 15 prior games before those
    (requires >= 20 prior games; otherwise excluded).
  - pp_usage = mean PP TOI (`pp`) over the player's last 10 prior games, ONLY if the most recent prior game has
    non-null pp and at least 5 of the last 10 prior games have non-null pp (mean over the non-null ones).
    Known data limit: `pp` is NaN for every skater row dated >= 2026-12-09 (boxscore fallback has no PP split),
    so recent PP usage is unavailable for late-holdout and forward slates.
  - toi_role = mean TOI over the player's last 10 prior games (requires >= 5 prior games).

Part A (TOI trend / surge): diff = bias(toi_surge >= discovery Q75) - bias(toi_surge <= discovery Q25),
  cutoffs = Q25/Q75 of toi_surge over discovery player-slates with the feature. Markets: Points-NO (P(pts<=line),
  lines 0.5/1.5/2.5) raw p in [0.80, 0.97]; Points-1+ YES (P(pts>=1), all rows); SOG-Under (P(sog<=line),
  lines 0.5..4.5) raw p in [0.80, 0.97]. Secondary (descriptive): top quartile vs all non-top-quartile.
Part B (PP usage / high-TOI role): PP columns exist, so primary = pp_usage >= discovery Q75 vs pp_usage <= discovery Q25,
  plus pp_usage >= discovery Q75 vs pp_usage == 0. If the forward period has < 5 games in either arm of the primary
  contrast (PP split missing), Part B falls back to the preregistered high-TOI role test: toi_role >= discovery Q75 vs
  toi_role <= discovery Q25. Markets: Points-NO [0.80, 0.97] and SOG-Under [0.80, 0.97].
Part C (Alt-line threshold calibration): bias by market and line threshold within raw p [0.80, 0.97]:
  Points-NO 1+ (line 0.5), 2+ (1.5), 3+ (2.5); SOG-Under lines 0.5, 1.5, 2.5, 3.5, 4.5; each market's full band.
  Assists-NO / Goals-NO: only if present in canonical prediction files (checked; absent -> not tested).

Promotion bar (all parts): consistent sign across discovery, holdout and forward; |metric| >= 1.5 pts in all 3 periods;
95% CI excluding 0 in BOTH holdout and forward; adequate sample, i.e. >= 5 games in each arm (diff) or overall (bias)
in forward. Anything short of the bar is at most a watch candidate.
"""
import glob, json, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
CACHE = ROOT / "research/nhl/goalie_features_cache"
OUT = Path(__file__).parent
SEED = 25

g = pd.read_pickle(CACHE / "nhl_games.pkl")
g = g[g["toi"] > 0].copy()
g["date"] = g["date"].astype(str).str[:10]
g["playerId"] = g["playerId"].astype(str)
g = g.sort_values(["playerId", "date"])

lookup = {}
hist = {}
for pid, sub in g.groupby("playerId"):
    hist[pid] = (sub["date"].tolist(), sub["toi"].tolist(), sub["pp"].tolist())
for row in g.itertuples(index=False):
    lookup[(row.date, row.playerId)] = row

def feats(pid, date):
    h = hist.get(pid)
    out = {"toi_surge": np.nan, "pp_usage": np.nan, "toi_role": np.nan, "n_prior": 0}
    if h is None:
        return out
    dates, tois, pps = h
    k = 0
    while k < len(dates) and dates[k] < date:
        k += 1
    pt, pp = tois[:k], pps[:k]
    out["n_prior"] = k
    if k >= 20:
        out["toi_surge"] = float(np.mean(pt[-5:]) - np.mean(pt[-20:-5]))
    if k >= 5:
        out["toi_role"] = float(np.mean(pt[-10:]))
    if k >= 1 and not pd.isna(pp[-1]):
        last = [x for x in pp[-10:] if not pd.isna(x)]
        if len(last) >= 5:
            out["pp_usage"] = float(np.mean(last))
    return out

pts_rows, sog_rows, slates_used = [], [], []
markets_seen = set()
feat_cache = {}
for path in sorted(glob.glob(str(ROOT / "data/predictions/nhl_2026-*.json"))):
    base = os.path.basename(path)
    if "rerun" in base or "provenance" in base:
        continue
    d = json.load(open(path))
    date = str(d.get("date", ""))[:10]
    if not date or date > "2026-12-22":
        continue
    period = "discovery" if date <= "2026-11-30" else ("holdout" if date <= "2026-12-16" else "forward")
    slates_used.append((date, period))
    for pid, pinfo in (d.get("players") or {}).items():
        aid = str(pinfo.get("athlete_id") or pid)
        rec = lookup.get((date, aid)) or lookup.get((date, str(pid)))
        if rec is None:
            continue
        key = (rec.playerId, date)
        if key not in feat_cache:
            feat_cache[key] = feats(rec.playerId, date)
        f = feat_cache[key]
        markets = pinfo.get("markets") or {}
        markets_seen.update(markets.keys())
        common = {"period": period, "date": date, "gameId": rec.gameId, "playerId": rec.playerId, **f}
        mp = markets.get("player_points")
        if mp and mp.get("pmf"):
            cdf = np.cumsum(np.asarray(mp["pmf"], dtype=float))
            pts_rows.append({**common, "kind": "pts_yes_1+", "line": 0.5,
                             "p": float(1.0 - cdf[0]), "hit": int(rec.pts >= 1)})
            for k in (0, 1, 2):
                if k < len(cdf):
                    pts_rows.append({**common, "kind": "pts_no", "line": k + 0.5,
                                     "p": float(cdf[k]), "hit": int(rec.pts <= k)})
        ms = markets.get("player_shots_on_goal")
        if ms and ms.get("pmf"):
            cdf = np.cumsum(np.asarray(ms["pmf"], dtype=float))
            for k in (0, 1, 2, 3, 4):
                if k < len(cdf):
                    sog_rows.append({**common, "line": k + 0.5,
                                     "p": float(cdf[k]), "hit": int(rec.sog <= k)})

df_pts = pd.DataFrame(pts_rows)
df_sog = pd.DataFrame(sog_rows)

def _games(sub):
    return int(sub["gameId"].nunique())

def boot_diff(df, mask_a, mask_b, n_boot=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    mask_a = mask_a.fillna(False).astype(bool)
    mask_b = mask_b.fillna(False).astype(bool)
    sub_a, sub_b = df[mask_a], df[mask_b]
    if len(sub_a) == 0 or len(sub_b) == 0:
        return {"n_a": int(len(sub_a)), "games_a": _games(sub_a), "n_b": int(len(sub_b)), "games_b": _games(sub_b), "diff_pts": None}
    bias_a = (sub_a["hit"].mean() - sub_a["p"].mean()) * 100.0
    bias_b = (sub_b["hit"].mean() - sub_b["p"].mean()) * 100.0
    sub = df[mask_a | mask_b].copy()
    sub["is_a"] = mask_a[sub.index].astype(int)
    sub["res"] = (sub["hit"] - sub["p"]) * 100.0
    agg = []
    for _, gdf in sub.groupby("gameId"):
        a, b = gdf[gdf["is_a"] == 1], gdf[gdf["is_a"] == 0]
        agg.append((a["res"].sum(), len(a), b["res"].sum(), len(b)))
    agg = np.array(agg, dtype=float)
    ng = len(agg)
    idx = rng.integers(0, ng, size=(n_boot, ng))
    s = agg[idx].sum(axis=1)
    valid = (s[:, 1] > 0) & (s[:, 3] > 0)
    diffs = s[valid, 0] / s[valid, 1] - s[valid, 2] / s[valid, 3]
    lo, hi = np.percentile(diffs, [2.5, 97.5]) if len(diffs) > 20 else (np.nan, np.nan)
    return {
        "n_a": int(len(sub_a)), "games_a": _games(sub_a), "bias_a": round(float(bias_a), 2),
        "n_b": int(len(sub_b)), "games_b": _games(sub_b), "bias_b": round(float(bias_b), 2),
        "diff_pts": round(float(bias_a - bias_b), 2),
        "ci95": [round(float(lo), 2), round(float(hi), 2)],
    }

def boot_bias(df, n_boot=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    if len(df) == 0:
        return {"n": 0, "games": 0, "bias_pts": None}
    res = (df["hit"] - df["p"]) * 100.0
    bias = float(res.mean())
    tmp = pd.DataFrame({"gameId": df["gameId"].values, "res": res.values})
    agg = tmp.groupby("gameId")["res"].agg(["sum", "count"]).values
    ng = len(agg)
    idx = rng.integers(0, ng, size=(n_boot, ng))
    s = agg[idx].sum(axis=1)
    bs = s[:, 0] / s[:, 1]
    lo, hi = np.percentile(bs, [2.5, 97.5]) if ng > 1 else (np.nan, np.nan)
    return {"n": int(len(df)), "games": int(ng), "hit_rate": round(float(df["hit"].mean()), 4),
            "mean_p": round(float(df["p"].mean()), 4), "bias_pts": round(bias, 2),
            "ci95": [round(float(lo), 2), round(float(hi), 2)]}

def excl0(ci):
    return ci is not None and (ci[0] > 0 or ci[1] < 0)

def promote_diff(per, key="diff_pts"):
    vals = [per[p].get(key) for p in ("discovery", "holdout", "forward")]
    if any(v is None for v in vals):
        return False, "missing contrast"
    signs = {np.sign(v) for v in vals}
    same = len(signs) == 1 and 0 not in signs
    mag = all(abs(v) >= 1.5 for v in vals)
    ci = excl0(per["holdout"].get("ci95")) and excl0(per["forward"].get("ci95"))
    fw = per["forward"]
    if "games_a" in fw:
        size = fw["games_a"] >= 5 and fw["games_b"] >= 5
    else:
        size = fw.get("games", 0) >= 5
    ok = same and mag and ci and size
    why = f"same_sign={same}, |metric|>=1.5_all={mag}, holdout&forward_CI_excl0={ci}, forward_games_ok={size}"
    return ok, why

# Discovery cutoffs on unique discovery player-slates
disc_players = df_pts[(df_pts["period"] == "discovery") & (df_pts["kind"] == "pts_yes_1+")]
def qs(col):
    v = disc_players[col].dropna()
    return float(np.percentile(v, 25)), float(np.percentile(v, 75)), int(len(v))
surge_q25, surge_q75, surge_n = qs("toi_surge")
pp_q25, pp_q75, pp_n = qs("pp_usage")
role_q25, role_q75, role_n = qs("toi_role")

BAND = lambda df: df[(df["p"] >= 0.80) & (df["p"] <= 0.97)]
results = {
    "slates_count": len(slates_used),
    "slates": [s for s, _ in slates_used],
    "periods": {p: sum(1 for _, per in slates_used if per == p) for p in ("discovery", "holdout", "forward")},
    "markets_in_canonical_files": sorted(markets_seen),
    "bootstrap": {"reps": 1000, "cluster": "gameId", "seed": SEED},
    "discovery_cutoffs": {
        "toi_surge": {"q25": round(surge_q25, 4), "q75": round(surge_q75, 4), "n_player_slates": surge_n},
        "pp_usage": {"q25": round(pp_q25, 4), "q75": round(pp_q75, 4), "n_player_slates": pp_n},
        "toi_role": {"q25": round(role_q25, 4), "q75": round(role_q75, 4), "n_player_slates": role_n},
    },
    "feature_coverage_player_slates": {},
    "part_A_toi_surge": {},
    "part_B_pp_usage": {},
    "part_B_high_toi_role": {},
    "part_C_threshold_calibration": {},
}

for period in ("discovery", "holdout", "forward"):
    dp = df_pts[(df_pts["period"] == period) & (df_pts["kind"] == "pts_yes_1+")]
    results["feature_coverage_player_slates"][period] = {
        "player_slates": int(len(dp)),
        "toi_surge_defined": int(dp["toi_surge"].notna().sum()),
        "pp_usage_defined": int(dp["pp_usage"].notna().sum()),
        "toi_role_defined": int(dp["toi_role"].notna().sum()),
        "by_slate_pp_usage_defined": {d: int(x["pp_usage"].notna().sum()) for d, x in dp.groupby("date")},
    }
    p_no = BAND(df_pts[(df_pts["period"] == period) & (df_pts["kind"] == "pts_no")])
    p_y1 = df_pts[(df_pts["period"] == period) & (df_pts["kind"] == "pts_yes_1+")]
    s_hi = BAND(df_sog[df_sog["period"] == period])

    top, bot = (lambda x: x["toi_surge"] >= surge_q75), (lambda x: x["toi_surge"] <= surge_q25)
    results["part_A_toi_surge"][period] = {
        "pts_no_80_97_top_vs_bottom": boot_diff(p_no, top(p_no), bot(p_no)),
        "pts_yes_1plus_top_vs_bottom": boot_diff(p_y1, top(p_y1), bot(p_y1)),
        "sog_under_80_97_top_vs_bottom": boot_diff(s_hi, top(s_hi), bot(s_hi)),
        "pts_no_80_97_top_vs_non_top": boot_diff(p_no, top(p_no), p_no["toi_surge"].notna() & ~top(p_no)),
        "sog_under_80_97_top_vs_non_top": boot_diff(s_hi, top(s_hi), s_hi["toi_surge"].notna() & ~top(s_hi)),
    }
    ptop, pbot = (lambda x: x["pp_usage"] >= pp_q75), (lambda x: x["pp_usage"] <= pp_q25)
    results["part_B_pp_usage"][period] = {
        "pts_no_80_97_top_vs_bottom": boot_diff(p_no, ptop(p_no), pbot(p_no)),
        "sog_under_80_97_top_vs_bottom": boot_diff(s_hi, ptop(s_hi), pbot(s_hi)),
        "pts_no_80_97_top_vs_zero": boot_diff(p_no, ptop(p_no), p_no["pp_usage"] == 0),
        "sog_under_80_97_top_vs_zero": boot_diff(s_hi, ptop(s_hi), s_hi["pp_usage"] == 0),
    }
    rtop, rbot = (lambda x: x["toi_role"] >= role_q75), (lambda x: x["toi_role"] <= role_q25)
    results["part_B_high_toi_role"][period] = {
        "pts_no_80_97_top_vs_bottom": boot_diff(p_no, rtop(p_no), rbot(p_no)),
        "sog_under_80_97_top_vs_bottom": boot_diff(s_hi, rtop(s_hi), rbot(s_hi)),
    }
    pc = {}
    for line, lab in ((0.5, "pts_no_1plus"), (1.5, "pts_no_2plus"), (2.5, "pts_no_3plus")):
        pc[lab] = boot_bias(p_no[p_no["line"] == line])
    pc["pts_no_all_lines"] = boot_bias(p_no)
    for line in (0.5, 1.5, 2.5, 3.5, 4.5):
        pc[f"sog_under_{line}"] = boot_bias(s_hi[s_hi["line"] == line])
    pc["sog_under_all_lines"] = boot_bias(s_hi)
    results["part_C_threshold_calibration"][period] = pc

# Promotion evaluation
promo = {}
def collect(part, contrast):
    return {p: results[part][p][contrast] for p in ("discovery", "holdout", "forward")}
for part, contrasts in (
    ("part_A_toi_surge", ["pts_no_80_97_top_vs_bottom", "pts_yes_1plus_top_vs_bottom", "sog_under_80_97_top_vs_bottom"]),
    ("part_B_pp_usage", ["pts_no_80_97_top_vs_bottom", "sog_under_80_97_top_vs_bottom", "pts_no_80_97_top_vs_zero", "sog_under_80_97_top_vs_zero"]),
    ("part_B_high_toi_role", ["pts_no_80_97_top_vs_bottom", "sog_under_80_97_top_vs_bottom"]),
):
    for c in contrasts:
        ok, why = promote_diff(collect(part, c))
        promo[f"{part}.{c}"] = {"promoted": bool(ok), "checks": why}
for c in results["part_C_threshold_calibration"]["discovery"]:
    per = {p: results["part_C_threshold_calibration"][p][c] for p in ("discovery", "holdout", "forward")}
    ok, why = promote_diff(per, key="bias_pts")
    promo[f"part_C_threshold_calibration.{c}"] = {"promoted": bool(ok), "checks": why}

fwpp = results["part_B_pp_usage"]["forward"]
pp_inadequate = any(
    fwpp[c]["games_a"] < 5 or fwpp[c]["games_b"] < 5 for c in ("pts_no_80_97_top_vs_bottom", "sog_under_80_97_top_vs_bottom")
)
results["part_B_decision"] = {
    "pp_forward_inadequate": bool(pp_inadequate),
    "primary": "high_toi_role_fallback" if pp_inadequate else "pp_usage",
}
results["promotion"] = promo
results["any_promoted"] = any(v["promoted"] for v in promo.values())

(OUT / "results.json").write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
