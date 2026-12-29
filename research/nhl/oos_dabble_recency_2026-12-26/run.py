"""NHL Specialist OOS checkpoint (Dec 26 2026): Dabble-band [0.50, 0.70] calibration, L5 SOG recency gap, and Forward vs Defenseman split.
Zero DB. Read-only inputs:
  - data/predictions/nhl_2026-*.json (canonical completed slates <= 2026-12-22)
  - research/nhl/goalie_features_cache/nhl_games.pkl

Preregistered before outcomes were computed:
Periods (same 49 canonical slates as Dec 23-25 checkpoints):
  - discovery: 2026-10-21 .. 2026-11-30 (33 slates)
  - holdout:   2026-12-01 .. 2026-12-16 (13 slates)
  - forward:   2026-12-17 .. 2026-12-22 (3 slates: Dec 17, 18, 21)
Universe: skaters with toi > 0 joined on (date, playerId) to nhl_games.pkl.
Bias = (hit_rate - mean_model_p) * 100 (percentage points; negative = model overconfident).
Bootstrap: 1,000 reps clustered by gameId, seed 26.

Strictly pre-game features (only nhl_games.pkl rows with date < slate date, toi > 0, ordered by date):
  - l5_sog_gap = mean(SOG over player's last 5 prior games) - model_sog_mean (requires >= 5 prior games).
  - is_def = (fwd == 0), i.e., defenseman vs forward.

Part A (Dabble-band [0.50, 0.70] calibration):
  Bias by market/side/line where raw model_p in [0.50, 0.70]:
  SOG Over 1.5, SOG Under 1.5, SOG Over 2.5, SOG Under 2.5, Points Over 0.5.
Part B (L5 SOG recency gap on Dabble-band SOG [0.50, 0.70]):
  diff = bias(l5_sog_gap >= discovery Q75) - bias(l5_sog_gap <= discovery Q25),
  cutoffs frozen on discovery player-slates with >= 5 prior games.
  Markets: SOG Under (lines 1.5/2.5/3.5, p in [0.50, 0.70]) and SOG Over (lines 1.5/2.5/3.5, p in [0.50, 0.70]),
  plus SOG Under Kalshi band [0.80, 0.97].
Part C (Position F vs D calibration split):
  diff = bias(Defensemen) - bias(Forwards) on Points-NO [0.80, 0.97], SOG Under [0.50, 0.70], SOG Over [0.50, 0.70].

Promotion bar (all parts): consistent sign across discovery, holdout and forward; |metric| >= 1.5 pts in all 3 periods;
95% CI excluding 0 in BOTH holdout and forward; >= 5 forward games per arm (diff) or overall (bias).
"""
import glob, json, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
CACHE = ROOT / "research/nhl/goalie_features_cache"
OUT = Path(__file__).parent
SEED = 26

g = pd.read_pickle(CACHE / "nhl_games.pkl")
g = g[g["toi"] > 0].copy()
g["date"] = g["date"].astype(str).str[:10]
g["playerId"] = g["playerId"].astype(str)
g = g.sort_values(["playerId", "date"])

lookup = {}
hist = {}
for pid, sub in g.groupby("playerId"):
    hist[pid] = (sub["date"].tolist(), sub["sog"].tolist(), sub["pts"].tolist())
for row in g.itertuples(index=False):
    lookup[(row.date, row.playerId)] = row

def l5_means(pid, date):
    h = hist.get(pid)
    if h is None:
        return np.nan, np.nan, 0
    dates, sogs, ptss = h
    k = 0
    while k < len(dates) and dates[k] < date:
        k += 1
    if k < 5:
        return np.nan, np.nan, k
    return float(np.mean(sogs[k-5:k])), float(np.mean(ptss[k-5:k])), k

def period_of(d):
    if d <= "2026-11-30":
        return "discovery"
    if d <= "2026-12-16":
        return "holdout"
    return "forward"

rows_sog, rows_pts, slates_used = [], [], []
gap_discovery = []

for path in sorted(glob.glob(str(ROOT / "data/predictions/nhl_2026-*.json"))):
    base = os.path.basename(path)
    if "rerun" in base or "provenance" in base:
        continue
    date = base.replace("nhl_", "").replace(".json", "")
    if date > "2026-12-22":
        continue
    with open(path) as f:
        data = json.load(f)
    per = period_of(date)
    matched = 0
    for p in data.get("players", {}).values():
        pid = str(p.get("athlete_id", ""))
        rec = lookup.get((date, pid))
        if rec is None:
            continue
        matched += 1
        l5_sog, l5_pts, n_prior = l5_means(pid, date)
        is_def = int(rec.fwd == 0)
        mkts = p.get("markets", {})

        sm = mkts.get("player_shots_on_goal")
        if sm and sm.get("pmf") and sm.get("mean") is not None:
            pmf = sm["pmf"]
            m_sog = float(sm["mean"])
            gap = (l5_sog - m_sog) if not np.isnan(l5_sog) else np.nan
            if per == "discovery" and not np.isnan(gap):
                gap_discovery.append(gap)
            for thr in (1, 2, 3):  # line = thr + 0.5 -> under: sog <= thr, over: sog >= thr + 1
                p_under = float(sum(pmf[:thr + 1]))
                p_over = 1.0 - p_under
                rows_sog.append({
                    "date": date, "period": per, "gameId": rec.gameId, "playerId": pid,
                    "line": thr + 0.5, "p_under": p_under, "p_over": p_over,
                    "hit_under": int(rec.sog <= thr), "hit_over": int(rec.sog >= thr + 1),
                    "l5_sog_gap": gap, "is_def": is_def,
                })

        pm = mkts.get("player_points")
        if pm and pm.get("pmf"):
            pmf = pm["pmf"]
            for thr in (0, 1, 2):  # line = thr + 0.5 -> no: pts <= thr, yes: pts >= thr + 1
                p_no = float(sum(pmf[:thr + 1]))
                p_yes = 1.0 - p_no
                rows_pts.append({
                    "date": date, "period": per, "gameId": rec.gameId, "playerId": pid,
                    "line": thr + 0.5, "p_no": p_no, "p_yes": p_yes,
                    "hit_no": int(rec.pts <= thr), "hit_yes": int(rec.pts >= thr + 1),
                    "is_def": is_def,
                })
    if matched > 0:
        slates_used.append(date)

df_sog = pd.DataFrame(rows_sog)
df_pts = pd.DataFrame(rows_pts)
q25 = float(np.quantile(gap_discovery, 0.25))
q75 = float(np.quantile(gap_discovery, 0.75))

rng = np.random.default_rng(SEED)

def boot_bias(sub, p_col, h_col, reps=1000):
    if sub.empty:
        return {"n": 0, "games": 0, "bias": None, "ci95": None}
    gids = sub["gameId"].unique()
    n_g = len(gids)
    # Pre-aggregate per game for fast clustered bootstrap
    grp = sub.groupby("gameId")[[h_col, p_col]].agg(["sum", "count"])
    h_sum = grp[(h_col, "sum")].to_numpy()
    p_sum = grp[(p_col, "sum")].to_numpy()
    cnt = grp[(h_col, "count")].to_numpy()
    bias = float((h_sum.sum() - p_sum.sum()) / cnt.sum() * 100.0)
    idx = rng.integers(0, n_g, size=(reps, n_g))
    b_h = h_sum[idx].sum(axis=1)
    b_p = p_sum[idx].sum(axis=1)
    b_c = cnt[idx].sum(axis=1)
    boots = (b_h - b_p) / b_c * 100.0
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {"n": int(len(sub)), "games": int(n_g), "bias": round(bias, 2), "ci95": [round(float(lo), 2), round(float(hi), 2)]}

def boot_diff(sub_a, sub_b, p_col, h_col, reps=1000):
    if sub_a.empty or sub_b.empty:
        return {"n_a": len(sub_a), "n_b": len(sub_b), "diff": None, "ci95": None}
    gids = np.union1d(sub_a["gameId"].unique(), sub_b["gameId"].unique())
    n_g = len(gids)
    g2i = {g: i for i, g in enumerate(gids)}
    def agg(df):
        hs = np.zeros(n_g); ps = np.zeros(n_g); cs = np.zeros(n_g)
        for gid, grp in df.groupby("gameId"):
            i = g2i[gid]
            hs[i] = grp[h_col].sum(); ps[i] = grp[p_col].sum(); cs[i] = len(grp)
        return hs, ps, cs
    ha, pa, ca = agg(sub_a)
    hb, pb, cb = agg(sub_b)
    ba = (ha.sum() - pa.sum()) / ca.sum() * 100.0
    bb = (hb.sum() - pb.sum()) / cb.sum() * 100.0
    diff = float(ba - bb)
    idx = rng.integers(0, n_g, size=(reps, n_g))
    ca_b = ca[idx].sum(axis=1); cb_b = cb[idx].sum(axis=1)
    valid = (ca_b > 0) & (cb_b > 0)
    boots = ((ha[idx].sum(axis=1)[valid] - pa[idx].sum(axis=1)[valid]) / ca_b[valid] -
             (hb[idx].sum(axis=1)[valid] - pb[idx].sum(axis=1)[valid]) / cb_b[valid]) * 100.0
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {
        "n_a": int(len(sub_a)), "games_a": int(sub_a["gameId"].nunique()), "bias_a": round(float(ba), 2),
        "n_b": int(len(sub_b)), "games_b": int(sub_b["gameId"].nunique()), "bias_b": round(float(bb), 2),
        "diff_pts": round(diff, 2), "ci95": [round(float(lo), 2), round(float(hi), 2)],
    }

res = {
    "slates_count": len(slates_used),
    "periods": {p: len([d for d in slates_used if period_of(d) == p]) for p in ("discovery", "holdout", "forward")},
    "discovery_cutoffs": {"l5_sog_gap_q25": round(q25, 4), "l5_sog_gap_q75": round(q75, 4)},
    "part_A_dabble_band": {},
    "part_B_l5_sog_gap": {},
    "part_C_position_D_vs_F": {},
}

# Part A
for per in ("discovery", "holdout", "forward"):
    ds = df_sog[df_sog["period"] == per]
    dp = df_pts[df_pts["period"] == per]
    res["part_A_dabble_band"][per] = {
        "sog_over_1.5": boot_bias(ds[(ds["line"] == 1.5) & (ds["p_over"].between(0.50, 0.70))], "p_over", "hit_over"),
        "sog_under_1.5": boot_bias(ds[(ds["line"] == 1.5) & (ds["p_under"].between(0.50, 0.70))], "p_under", "hit_under"),
        "sog_over_2.5": boot_bias(ds[(ds["line"] == 2.5) & (ds["p_over"].between(0.50, 0.70))], "p_over", "hit_over"),
        "sog_under_2.5": boot_bias(ds[(ds["line"] == 2.5) & (ds["p_under"].between(0.50, 0.70))], "p_under", "hit_under"),
        "pts_over_0.5": boot_bias(dp[(dp["line"] == 0.5) & (dp["p_yes"].between(0.50, 0.70))], "p_yes", "hit_yes"),
    }

# Part B
for per in ("discovery", "holdout", "forward"):
    ds = df_sog[(df_sog["period"] == per) & (df_sog["l5_sog_gap"].notna())]
    su_dab = ds[ds["p_under"].between(0.50, 0.70)]
    so_dab = ds[ds["p_over"].between(0.50, 0.70)]
    su_kal = ds[ds["p_under"].between(0.80, 0.97)]
    res["part_B_l5_sog_gap"][per] = {
        "sog_under_50_70": boot_diff(su_dab[su_dab["l5_sog_gap"] >= q75], su_dab[su_dab["l5_sog_gap"] <= q25], "p_under", "hit_under"),
        "sog_over_50_70": boot_diff(so_dab[so_dab["l5_sog_gap"] >= q75], so_dab[so_dab["l5_sog_gap"] <= q25], "p_over", "hit_over"),
        "sog_under_80_97": boot_diff(su_kal[su_kal["l5_sog_gap"] >= q75], su_kal[su_kal["l5_sog_gap"] <= q25], "p_under", "hit_under"),
    }

# Part C
for per in ("discovery", "holdout", "forward"):
    ds = df_sog[df_sog["period"] == per]
    dp = df_pts[df_pts["period"] == per]
    pno = dp[dp["p_no"].between(0.80, 0.97)]
    su_dab = ds[ds["p_under"].between(0.50, 0.70)]
    so_dab = ds[ds["p_over"].between(0.50, 0.70)]
    res["part_C_position_D_vs_F"][per] = {
        "pts_no_80_97": boot_diff(pno[pno["is_def"] == 1], pno[pno["is_def"] == 0], "p_no", "hit_no"),
        "sog_under_50_70": boot_diff(su_dab[su_dab["is_def"] == 1], su_dab[su_dab["is_def"] == 0], "p_under", "hit_under"),
        "sog_over_50_70": boot_diff(so_dab[so_dab["is_def"] == 1], so_dab[so_dab["is_def"] == 0], "p_over", "hit_over"),
    }

with open(OUT / "results.json", "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps(res, indent=2))
