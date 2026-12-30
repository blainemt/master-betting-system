
import os, math, warnings, functools, duckdb
import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy import stats

print = functools.partial(print, flush=True)
warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"
HOLDOUT_START = "2026-12-28"

def cluster_edge(df, ask_col="ask", y_col="y_side", gcol="game_key"):
    n = len(df)
    if n < 20: return None
    g = df.groupby(gcol, observed=True).agg(sr=(y_col, "sum"), sa=(ask_col, "sum"), c=(y_col, "size"))
    G = len(g)
    if G < 5: return None
    hit = g["sr"].sum() / n
    ask = g["sa"].sum() / n
    diff = hit - ask
    resid = (g["sr"] - g["sa"]) - g["c"] * diff
    se = math.sqrt(max((G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2), 1e-12))
    z = diff / se
    p = float(2 * stats.t.sf(abs(z), df=max(G - 1, 1)))
    # Parlay EV ratio per leg = hit / ask; excess per unit of failure risk = (hit - ask) / (1 - ask)
    ev_mult = hit / max(ask, 1e-6)
    edge_per_risk = diff / max(1.0 - ask, 0.01)
    return dict(n=int(n), G=int(G), ask=round(float(ask), 4), hit=round(float(hit), 4),
                edge_pp=round(float(diff*100), 2), se_pp=round(float(se*100), 2),
                z=round(float(z), 2), p=round(p, 5), ev_ratio=round(float(ev_mult), 4),
                edge_per_risk=round(float(edge_per_risk), 3))

# ==============================================================================
# PART 1: NCAAB PRE-TIP SETTLED CONTRACTS (pre-holdout < 2026-12-28)
# ==============================================================================
print("=== PART 1: NCAAB SETTLED_LAST_PRETIP (PRE-HOLDOUT < 2026-12-28) ===")
ncaab = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
ncaab["obs_date"] = ncaab["observed_at"].astype(str).str.slice(0, 10)
ncaab_pre = ncaab[ncaab["obs_date"] < HOLDOUT_START].copy()
ncaab_ho = ncaab[ncaab["obs_date"] >= HOLDOUT_START].copy()
print(f"NCAAB pre-holdout rows: {len(ncaab_pre):,} (holdout rows untouched: {len(ncaab_ho):,})")

# Expand YES/NO
ny = ncaab_pre.copy()
ny["side_bet"] = "yes"; ny["ask"] = ny["ya"]; ny["bid"] = ny["yb"]; ny["y_side"] = (ny["outcome"].astype(str).str.lower().isin(["yes","1","true","win"])).astype(float)
nn = ncaab_pre.copy()
nn["side_bet"] = "no"; nn["ask"] = nn["na"]; nn["bid"] = nn["nb"]; nn["y_side"] = (nn["outcome"].astype(str).str.lower().isin(["no","0","false","loss"])).astype(float)
nc_legs = pd.concat([ny, nn], ignore_index=True)
nc_legs["ask"] = pd.to_numeric(nc_legs["ask"], errors="coerce")
nc_legs["bid"] = pd.to_numeric(nc_legs["bid"], errors="coerce")
nc_legs["spread_side"] = nc_legs["ask"] - nc_legs["bid"]
nc_legs["game_key"] = nc_legs["game_id"].astype(str)
nc_85 = nc_legs[(nc_legs["ask"] >= 0.85) & (nc_legs["ask"] <= 0.98) & (nc_legs["bid"] > 0)].copy()

# Join conference tier from schedule
sched = pd.read_parquet("data/lake/sport=ncaab/table=schedule/season=2027/part.parquet",
                        columns=["game_id", "home_conference_id", "away_conference_id", "neutral_site"])
sched["game_key"] = sched["game_id"].astype(str)
POWER_CONFS = {2, 4, 7, 8, 21, 23}
sched["is_power"] = (sched["home_conference_id"].isin(POWER_CONFS) | sched["away_conference_id"].isin(POWER_CONFS)).astype(int)
nc_85 = nc_85.merge(sched[["game_key", "is_power", "neutral_site"]].drop_duplicates("game_key"), on="game_key", how="left")

print("NCAAB pre-holdout 0.85..0.98 overall:", cluster_edge(nc_85))
rows = []
for (ser, sd), grp in nc_85.groupby(["series", "side_bet"]):
    st = cluster_edge(grp)
    if st: rows.append(dict(series=ser, side=sd, **st))
print(pd.DataFrame(rows).sort_values("edge_pp").to_string(index=False))

print("\nNCAAB pre-holdout by ask band (rung aggressiveness) & spread & conference:")
nc_splits = [
    ("ask 0.85..0.88 (aggressive rung)", (nc_85["ask"] >= 0.85) & (nc_85["ask"] < 0.88)),
    ("ask 0.88..0.92 (mid rung)", (nc_85["ask"] >= 0.88) & (nc_85["ask"] < 0.92)),
    ("ask 0.92..0.95 (safe rung)", (nc_85["ask"] >= 0.92) & (nc_85["ask"] < 0.95)),
    ("ask 0.95..0.98 (ultra-safe rung)", (nc_85["ask"] >= 0.95) & (nc_85["ask"] <= 0.98)),
    ("spread <= 0.02 (tight)", nc_85["spread_side"] <= 0.02),
    ("spread 0.02..0.04", (nc_85["spread_side"] > 0.02) & (nc_85["spread_side"] <= 0.04)),
    ("spread > 0.04 (wide)", nc_85["spread_side"] > 0.04),
    ("Power conf == 1", nc_85["is_power"] == 1),
    ("Mid/Low-major (is_power == 0)", nc_85["is_power"] == 0),
    ("TOTAL YES & spread > 0.04", (nc_85["series"].str.contains("TOTAL")) & (nc_85["side_bet"] == "yes") & (nc_85["spread_side"] > 0.04)),
    ("SPREAD NO & spread <= 0.03", (nc_85["series"].str.contains("SPREAD")) & (nc_85["side_bet"] == "no") & (nc_85["spread_side"] <= 0.03)),
]
sr = []
for name, m in nc_splits:
    st = cluster_edge(nc_85[m])
    if st: sr.append(dict(split=name, **st))
print(pd.DataFrame(sr).to_string(index=False))

# ==============================================================================
# PART 2: TIER / MAGNITUDE ATTRIBUTION & OPTIMAL RUNG SELECTION (NBA, NHL, NCAAB)
# ==============================================================================
print("\n=== PART 2: RUNG AGGRESSIVENESS CURVE BY ASK BAND (GH029 KALSHI PRE-HOLDOUT) ===")
legs = pd.read_parquet(f"{OUT}/stage2_kalshi_legs.parquet")

for sp in ["NBA", "NHL", "NCAAB"]:
    sub = legs[(legs["sport"] == sp) & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
    if len(sub) < 50: continue
    print(f"\n--- {sp} Rung Aggressiveness Curve (n={len(sub):,}) ---")
    bands = [
        ("0.85-0.88 (aggressive)", 0.85, 0.88),
        ("0.88-0.91 (mid-low)", 0.88, 0.91),
        ("0.91-0.94 (mid-high)", 0.91, 0.94),
        ("0.94-0.96 (safe)", 0.94, 0.96),
        ("0.96-0.98 (ultra-safe)", 0.96, 0.9801),
    ]
    brows = []
    for label, lo, hi in bands:
        st = cluster_edge(sub[(sub["ask"] >= lo) & (sub["ask"] < hi)])
        if st: brows.append(dict(band=label, **st))
    print(pd.DataFrame(brows).to_string(index=False))

# NBA Multi-rung within-player-game comparison: safest vs mid vs aggressive rung on the SAME player/game/stat!
nba85 = legs[(legs["sport"] == "NBA") & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
grp_cols = ["game_key", "market_type", "player", "side"]
nba85["rung_rank_safe"] = nba85.groupby(grp_cols)["ask"].rank(ascending=False, method="first")
nba85["n_rungs_in_band"] = nba85.groupby(grp_cols)["ask"].transform("size")
multi = nba85[nba85["n_rungs_in_band"] >= 2].copy()
multi["rung_pos"] = np.where(multi["rung_rank_safe"] == 1, "SAFEST_IN_BAND",
                    np.where(multi["rung_rank_safe"] == multi["n_rungs_in_band"], "MOST_AGGRESSIVE_IN_BAND", "MIDDLE_RUNG"))
print("\n--- NBA Within-Same-Player-Stat Rung Choice (when >=2 rungs in 0.85..0.98, n={:,}) ---".format(len(multi)))
mrows = []
for rp, g in multi.groupby("rung_pos"):
    st = cluster_edge(g)
    if st: mrows.append(dict(rung_pos=rp, **st))
print(pd.DataFrame(mrows).to_string(index=False))

# ==============================================================================
# PART 3: NBA ACTUAL CLEARANCE DISTRIBUTION & MAGNITUDE MODEL (LGBM + TREESHAP)
# ==============================================================================
print("\n=== PART 3: NBA PROP ACTUAL CLEARANCE DISTRIBUTION (MAIN LINE -> RUNGS) ===")
nba_all = legs[(legs["sport"] == "NBA") & (legs["side"] == "yes") & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
# Map actual stat
nba_all["actual_stat"] = np.select(
    [nba_all["market_type"]=="prop_points", nba_all["market_type"]=="prop_rebounds",
     nba_all["market_type"]=="prop_assists", nba_all["market_type"]=="prop_threes"],
    [nba_all["actual_pts"], nba_all["actual_reb"], nba_all["actual_ast"], nba_all["actual_fg3m"]],
    default=np.nan
)
nba_all["l10_stat"] = np.select(
    [nba_all["market_type"]=="prop_points", nba_all["market_type"]=="prop_rebounds",
     nba_all["market_type"]=="prop_assists", nba_all["market_type"]=="prop_threes"],
    [nba_all["l10_pts"], nba_all["l10_reb"], nba_all["l10_ast"], nba_all["l10_fg3m"]],
    default=np.nan
)
nba_all["l10_stat_sd"] = np.select(
    [nba_all["market_type"]=="prop_points", nba_all["market_type"]=="prop_rebounds",
     nba_all["market_type"]=="prop_assists", nba_all["market_type"]=="prop_threes"],
    [nba_all["l10_pts_sd"], nba_all["l10_reb_sd"], nba_all["l10_ast_sd"], nba_all["l10_fg3m_sd"]],
    default=np.nan
)
nba_m = nba_all[nba_all["actual_stat"].notna() & nba_all["line"].notna()].copy()
nba_m["clearance"] = nba_m["actual_stat"] - nba_m["line"]
nba_m["main_diff"] = nba_m["actual_stat"] - nba_m["k_main"]
nba_m["z_from_line"] = nba_m["clearance"] / nba_m["l10_stat_sd"].clip(lower=0.5)
nba_m["stat_cv"] = nba_m["l10_stat_sd"] / nba_m["l10_stat"].clip(lower=0.5)
nba_m["buffer_z"] = (nba_m["l10_stat"] - nba_m["line"]) / nba_m["l10_stat_sd"].clip(lower=0.5)

# Rung step sizes on Kalshi: PTS=5 (or 2-5), REB=2, AST=2, 3PT=1
step_map = {"prop_points": 5.0, "prop_rebounds": 2.0, "prop_assists": 2.0, "prop_threes": 1.0}
nba_m["step"] = nba_m["market_type"].map(step_map)
nba_m["cleared_plus1_rung"] = (nba_m["actual_stat"] >= nba_m["line"] + nba_m["step"]).astype(float)
nba_m["cleared_plus2_rung"] = (nba_m["actual_stat"] >= nba_m["line"] + 2 * nba_m["step"]).astype(float)
nba_m["missed_by_1_rung"] = ((nba_m["actual_stat"] < nba_m["line"]) & (nba_m["actual_stat"] >= nba_m["line"] - nba_m["step"])).astype(float)

print("NBA YES 0.85..0.98 Rung Clearance Rates by Stat Type:")
cstats = nba_m.groupby("market_type").agg(
    n=("actual_stat", "size"),
    hit=("y_side", "mean"),
    ask=("ask", "mean"),
    cleared_p1=("cleared_plus1_rung", "mean"),
    cleared_p2=("cleared_plus2_rung", "mean"),
    miss_within_1rung=("missed_by_1_rung", lambda s: s.sum() / max(1, (nba_m.loc[s.index, "y_side"] == 0).sum())),
    med_clearance=("clearance", "median"),
    p10_clearance=("clearance", lambda s: np.quantile(s, 0.10)),
    mean_buffer_z=("buffer_z", "mean"),
)
print(cstats.round(3).to_string())

# Check buffer_z split on YES AND NO!
nba_both = legs[(legs["sport"] == "NBA") & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
nba_both["l10_stat"] = np.select(
    [nba_both["market_type"]=="prop_points", nba_both["market_type"]=="prop_rebounds",
     nba_both["market_type"]=="prop_assists", nba_both["market_type"]=="prop_threes"],
    [nba_both["l10_pts"], nba_both["l10_reb"], nba_both["l10_ast"], nba_both["l10_fg3m"]],
    default=np.nan
)
nba_both["l10_stat_sd"] = np.select(
    [nba_both["market_type"]=="prop_points", nba_both["market_type"]=="prop_rebounds",
     nba_both["market_type"]=="prop_assists", nba_both["market_type"]=="prop_threes"],
    [nba_both["l10_pts_sd"], nba_both["l10_reb_sd"], nba_both["l10_ast_sd"], nba_both["l10_fg3m_sd"]],
    default=np.nan
)
nba_both["buffer_z"] = np.where(
    nba_both["side"] == "yes",
    (nba_both["l10_stat"] - nba_both["line"]) / nba_both["l10_stat_sd"].clip(lower=0.5),
    (nba_both["line"] - nba_both["l10_stat"]) / nba_both["l10_stat_sd"].clip(lower=0.5)
)
print("\nNBA Buffer-Z (L10 stat cushion in SDs) vs Hit Rate:")
for label, lo, hi in [("buffer_z < 0.75 (thin cushion)", -99, 0.75), ("0.75 <= buffer_z < 1.25", 0.75, 1.25), ("1.25 <= buffer_z < 1.75", 1.25, 1.75), ("buffer_z >= 1.75 (deep cushion)", 1.75, 99)]:
    st = cluster_edge(nba_both[(nba_both["buffer_z"] >= lo) & (nba_both["buffer_z"] < hi)])
    print(f"  {label:32s}: {st}")

# Fit LightGBM + TreeSHAP predicting magnitude (z_from_line) on NBA YES props!
fcols = ["l10_min", "l10_min_sd", "l10_min_cv", "l10_starter_rate", "l10_stat", "l10_stat_sd", "stat_cv", "buffer_z",
         "ask", "spread_side", "mp_minus_ask", "line_minus_main", "main_lean_strength", "side_first_aligned", "is_b2b", "rest_days", "is_home"]
Xm = nba_m[fcols].apply(pd.to_numeric, errors="coerce")
ym = nba_m["z_from_line"].values
dates = sorted(nba_m["date_et"].unique())
tr = nba_m["date_et"].isin(dates[:int(len(dates)*0.7)]).values
va = ~tr
gbm_m = lgb.LGBMRegressor(n_estimators=120, max_depth=4, num_leaves=12, learning_rate=0.04, min_child_samples=30, n_jobs=2, random_state=42, verbose=-1)
gbm_m.fit(Xm[tr], ym[tr])
sv = gbm_m.predict(Xm[va], pred_contrib=True)[:, :-1]
ma = np.abs(sv).mean(axis=0)
sh_rows = []
for i, c in enumerate(fcols):
    v = Xm[va][c].values
    ok = np.isfinite(v)
    sgn = np.corrcoef(v[ok], sv[ok, i])[0, 1] if ok.sum() > 10 and np.std(v[ok]) > 0 and np.std(sv[ok, i]) > 0 else 0.0
    sh_rows.append(dict(feature=c, shap_z=round(float(ma[i]), 4), dir=round(float(sgn), 3)))
print("\nTop 10 TreeSHAP drivers of Tier Magnitude (z-score clearance above rung):")
print(pd.DataFrame(sh_rows).sort_values("shap_z", ascending=False).head(10).to_string(index=False))

# ==============================================================================
# PART 4: SPORTSBOOK PANELS (NBA, NFL, NHL) — MAIN-LINE SIDE ATTRIBUTION & CLV
# ==============================================================================
print("\n=== PART 4: SPORTSBOOK PANELS (NBA, NFL, NHL) MAIN-LINE & CLV ATTRIBUTION ===")
for sp in ["NBA", "NFL", "NHL"]:
    p = f"research/freebuff_runs/gh029_work/panel_{sp}.parquet"
    if not os.path.exists(p): continue
    df = pd.read_parquet(p)
    df = df[df["date_et"].astype(str) < HOLDOUT_START].copy()
    # Deduplicate to 1 closing/pregame row per (event_id, market, pn, line, side)
    df = df.sort_values("lead_min").groupby(["event_id", "market", "pn", "line", "side"], as_index=False).first()
    df = df[df["y_side"].notna() & df["fair_p"].notna()].copy()
    df["excess"] = df["y_side"] - df["fair_p"]
    print(f"\n--- Panel {sp} (n={len(df):,}, dates={df['date_et'].min()}..{df['date_et'].max()}) ---")
    for label, m in [
        ("ALL", pd.Series(True, index=df.index)),
        ("CLV > +0.01 (positive CLV)", df["clv_entry"] > 0.01),
        ("CLV < -0.01 (negative CLV)", df["clv_entry"] < -0.01),
        ("edge >= +0.02 & no conflict", (df["edge"] >= 0.02) & (df["conflict_outlier8"] == 0) & (df["conflict_hold"] == 0)),
        ("conflict_outlier8 == 1 (stale/bad book)", df["conflict_outlier8"] == 1),
        ("quote_age_min > 60 (stale quote)", df["quote_age_min"] > 60),
    ]:
        s = df[m]
        if len(s) >= 50:
            print(f"  {label:42s}: n={len(s):6d}, fair={s['fair_p'].mean():.4f}, hit={s['y_side'].mean():.4f}, edge={100*(s['y_side'].mean()-s['fair_p'].mean()):+.2f}pp")
