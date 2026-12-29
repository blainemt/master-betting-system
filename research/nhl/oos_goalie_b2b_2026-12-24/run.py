"""NHL Specialist OOS checkpoint (Dec 24 2026): Opposing Goalie Quality, Backup Goalie, and B2B Residuals on Served Predictions.
Zero DB. Read-only inputs:
  - data/predictions/nhl_2026-*.json (canonical only; _rerun/provenance ignored)
  - research/nhl/goalie_features_cache/nhl_games.pkl
  - research/nhl/goalie_features_cache/team_goalie_flags.pkl

Preregistered before outcomes were computed:
Periods (matching Dec 23 checkpoint):
  - discovery: 2026-10-21 .. 2026-11-30
  - holdout:   2026-12-01 .. 2026-12-16
  - forward:   2026-12-17 .. 2026-12-22 (slates Dec 17, 18, 21)
Universe: skaters with toi > 0 joined on (date, playerId) to nhl_games.pkl and (gameId, team) to team_goalie_flags.pkl.
Bias = (hit_rate - mean_model_p) * 100 (in percentage points; negative = model overconfident).
Bootstrap: 1000 reps clustered by gameId, seed 24.

Hypotheses & Promotion Rules:
  Part A (Opposing Backup Goalie): On Points-NO (P(pts<=line), lines 0.5/1.5/2.5, raw p in [0.80, 0.97]) and Points-1+ YES (P(pts>=1)):
    Test diff = bias(opp_backup==1) - bias(opp_backup==0).
    PROMOTE only if Points-NO diff < -1.5 pts in discovery, holdout, and forward, with 95% CI excluding 0 in holdout and forward.
  Part B (Opposing Goalie Quality, opp_g_q): Freeze discovery Q25/Q75 cutoffs of opp_g_q (non-null).
    Compare weak opposing goalie (opp_g_q <= Q25) vs strong opposing goalie (opp_g_q >= Q75) on Points-NO [0.80, 0.97] and Points-1+ YES.
    PROMOTE only if Points-NO diff (weak - strong) < -1.5 pts in all 3 periods with 95% CI excluding 0 in holdout and forward.
  Part C (Back-to-Back Effects): Test team_b2b==1 vs 0 AND opp_team_b2b==1 vs 0 on:
    (1) SOG-Under (P(sog<=line), lines 0.5..4.5, all rows and [0.80, 0.97] band)
    (2) Points-NO [0.80, 0.97] band.
    PROMOTE only if |diff| >= 1.5 pts with the same sign in all 3 periods and 95% CI excluding 0 in holdout and forward.
"""
import glob, json, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
CACHE = ROOT / "research/nhl/goalie_features_cache"
OUT = Path(__file__).parent

g = pd.read_pickle(CACHE / "nhl_games.pkl")
g = g[g["toi"] > 0][["gameId", "date", "playerId", "team", "pts", "sog", "toi"]].copy()
g["date"] = g["date"].astype(str).str[:10]
g["playerId"] = g["playerId"].astype(str)

flags = pd.read_pickle(CACHE / "team_goalie_flags.pkl")
flags = flags[["gameId", "team", "opp", "backup", "g_q", "team_b2b", "opp_backup", "opp_g_q", "opp_team_b2b"]].copy()
gf = g.merge(flags, on=["gameId", "team"], how="left")

# Build lookup by (date, playerId)
lookup = {}
for row in gf.itertuples(index=False):
    lookup[(row.date, row.playerId)] = row

pts_rows = []
sog_rows = []
slates_used = []

for path in sorted(glob.glob(str(ROOT / "data/predictions/nhl_2026-*.json"))):
    base = os.path.basename(path)
    if "rerun" in base or "provenance" in base:
        continue
    d = json.load(open(path))
    date = str(d.get("date", ""))[:10]
    if not date or date > "2026-12-22":
        continue
    if date <= "2026-11-30":
        period = "discovery"
    elif date <= "2026-12-16":
        period = "holdout"
    else:
        period = "forward"
    slates_used.append((date, period))

    for pid, pinfo in (d.get("players") or {}).items():
        # Match by athlete_id or key
        aid = str(pinfo.get("athlete_id") or pid)
        rec = lookup.get((date, aid)) or lookup.get((date, str(pid)))
        if rec is None:
            continue
        markets = pinfo.get("markets") or {}
        mp = markets.get("player_points")
        if mp and mp.get("pmf"):
            pmf = np.asarray(mp["pmf"], dtype=float)
            cdf = np.cumsum(pmf)
            # 1+ pts YES
            p_yes1 = float(1.0 - cdf[0]) if len(cdf) > 0 else np.nan
            pts_rows.append({
                "period": period, "date": date, "gameId": rec.gameId, "kind": "pts_yes_1+",
                "line": 0.5, "p": p_yes1, "hit": int(rec.pts >= 1),
                "opp_backup": rec.opp_backup, "opp_g_q": rec.opp_g_q,
                "team_b2b": rec.team_b2b, "opp_team_b2b": rec.opp_team_b2b,
            })
            # Points-NO lines 0.5, 1.5, 2.5
            for k in (0, 1, 2):
                if k < len(cdf):
                    p_no = float(cdf[k])
                    pts_rows.append({
                        "period": period, "date": date, "gameId": rec.gameId, "kind": "pts_no",
                        "line": k + 0.5, "p": p_no, "hit": int(rec.pts <= k),
                        "opp_backup": rec.opp_backup, "opp_g_q": rec.opp_g_q,
                        "team_b2b": rec.team_b2b, "opp_team_b2b": rec.opp_team_b2b,
                    })
        ms = markets.get("player_shots_on_goal")
        if ms and ms.get("pmf"):
            pmf = np.asarray(ms["pmf"], dtype=float)
            cdf = np.cumsum(pmf)
            for k in (0, 1, 2, 3, 4):
                if k < len(cdf):
                    p_u = float(cdf[k])
                    sog_rows.append({
                        "period": period, "date": date, "gameId": rec.gameId,
                        "line": k + 0.5, "p": p_u, "hit": int(rec.sog <= k),
                        "opp_backup": rec.opp_backup, "opp_g_q": rec.opp_g_q,
                        "team_b2b": rec.team_b2b, "opp_team_b2b": rec.opp_team_b2b,
                    })

df_pts = pd.DataFrame(pts_rows)
df_sog = pd.DataFrame(sog_rows)

def boot_diff(df, mask_a, mask_b, n_boot=1000, seed=24):
    rng = np.random.default_rng(seed)
    sub_a = df[mask_a]
    sub_b = df[mask_b]
    if len(sub_a) == 0 or len(sub_b) == 0:
        return {"n_a": int(len(sub_a)), "n_b": int(len(sub_b)), "diff_pts": None}
    bias_a = (sub_a["hit"].mean() - sub_a["p"].mean()) * 100.0
    bias_b = (sub_b["hit"].mean() - sub_b["p"].mean()) * 100.0
    diff = bias_a - bias_b
    # Cluster bootstrap by gameId across union of games
    sub = df[mask_a | mask_b].copy()
    sub["is_a"] = mask_a[sub.index].astype(int)
    sub["res"] = (sub["hit"] - sub["p"]) * 100.0
    grp = sub.groupby("gameId")
    gids = list(grp.groups.keys())
    # Precompute per-game sums for fast bootstrap
    ga_sum, ga_cnt, gb_sum, gb_cnt = [], [], [], []
    for gid in gids:
        gdf = grp.get_group(gid)
        a_part = gdf[gdf["is_a"] == 1]
        b_part = gdf[gdf["is_a"] == 0]
        ga_sum.append(a_part["res"].sum())
        ga_cnt.append(len(a_part))
        gb_sum.append(b_part["res"].sum())
        gb_cnt.append(len(b_part))
    ga_sum = np.array(ga_sum); ga_cnt = np.array(ga_cnt)
    gb_sum = np.array(gb_sum); gb_cnt = np.array(gb_cnt)
    ng = len(gids)
    idx = rng.integers(0, ng, size=(n_boot, ng))
    sa = ga_sum[idx].sum(axis=1); ca = ga_cnt[idx].sum(axis=1)
    sb = gb_sum[idx].sum(axis=1); cb = gb_cnt[idx].sum(axis=1)
    valid = (ca > 0) & (cb > 0)
    diffs = (sa[valid] / ca[valid]) - (sb[valid] / cb[valid])
    lo, hi = np.percentile(diffs, [2.5, 97.5]) if len(diffs) > 20 else (np.nan, np.nan)
    return {
        "n_a": int(len(sub_a)), "games_a": int(sub_a["gameId"].nunique()), "bias_a": round(float(bias_a), 2),
        "n_b": int(len(sub_b)), "games_b": int(sub_b["gameId"].nunique()), "bias_b": round(float(bias_b), 2),
        "diff_pts": round(float(diff), 2),
        "ci95": [round(float(lo), 2), round(float(hi), 2)],
    }

# Freeze opp_g_q Q25/Q75 on discovery unique (gameId, opp_g_q)
disc_gq = df_pts[(df_pts["period"] == "discovery") & (df_pts["kind"] == "pts_yes_1+")]["opp_g_q"].dropna()
q25, q75 = float(np.percentile(disc_gq, 25)), float(np.percentile(disc_gq, 75))

results = {
    "slates_count": len(slates_used),
    "periods": {p: sum(1 for _, per in slates_used if per == p) for p in ("discovery", "holdout", "forward")},
    "opp_g_q_discovery_cutoffs": {"q25": round(q25, 4), "q75": round(q75, 4)},
    "part_A_opp_backup": {},
    "part_B_opp_goalie_q": {},
    "part_C_b2b": {},
}

for period in ("discovery", "holdout", "forward"):
    p_no = df_pts[(df_pts["period"] == period) & (df_pts["kind"] == "pts_no") & (df_pts["p"] >= 0.80) & (df_pts["p"] <= 0.97)]
    p_y1 = df_pts[(df_pts["period"] == period) & (df_pts["kind"] == "pts_yes_1+")]
    s_all = df_sog[df_sog["period"] == period]
    s_hi = df_sog[(df_sog["period"] == period) & (df_sog["p"] >= 0.80) & (df_sog["p"] <= 0.97)]

    results["part_A_opp_backup"][period] = {
        "pts_no_80_97": boot_diff(p_no, p_no["opp_backup"] == 1, p_no["opp_backup"] == 0),
        "pts_yes_1plus": boot_diff(p_y1, p_y1["opp_backup"] == 1, p_y1["opp_backup"] == 0),
    }
    results["part_B_opp_goalie_q"][period] = {
        "pts_no_80_97_weak_vs_strong": boot_diff(p_no, p_no["opp_g_q"] <= q25, p_no["opp_g_q"] >= q75),
        "pts_yes_1plus_weak_vs_strong": boot_diff(p_y1, p_y1["opp_g_q"] <= q25, p_y1["opp_g_q"] >= q75),
    }
    results["part_C_b2b"][period] = {
        "sog_under_all_team_b2b": boot_diff(s_all, s_all["team_b2b"] == 1, s_all["team_b2b"] == 0),
        "sog_under_80_97_team_b2b": boot_diff(s_hi, s_hi["team_b2b"] == 1, s_hi["team_b2b"] == 0),
        "sog_under_all_opp_b2b": boot_diff(s_all, s_all["opp_team_b2b"] == 1, s_all["opp_team_b2b"] == 0),
        "sog_under_80_97_opp_b2b": boot_diff(s_hi, s_hi["opp_team_b2b"] == 1, s_hi["opp_team_b2b"] == 0),
        "pts_no_80_97_team_b2b": boot_diff(p_no, p_no["team_b2b"] == 1, p_no["team_b2b"] == 0),
        "pts_no_80_97_opp_b2b": boot_diff(p_no, p_no["opp_team_b2b"] == 1, p_no["opp_team_b2b"] == 0),
    }

(OUT / "results.json").write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
