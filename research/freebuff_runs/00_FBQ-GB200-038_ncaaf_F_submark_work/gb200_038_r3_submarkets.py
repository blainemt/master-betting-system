#!/usr/bin/env python3
"""GB200-038-R3 (NCAAF F_submarkets) - NEW sub-market dimensions + red-team of prior KEEPs/AVOIDs.
Read-only derived extracts. Lightweight local compute. Compact CSV/JSON outputs only.
New dimensions (not in 038-R1 / 038-R2 ledgers):
  ask_exact (1c exact), home_away (subject team from ticker gamecode),
  team_freq (season distinct-game appearances of team token), spread_bin (leg spread magnitude),
  total_bin (leg total line), alt_dist (leg line vs game max line in same family),
  leg_price_rank (ask rank within game), ask_above_game_med, game_ask_range, month.
"""
import os, json, math, hashlib, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
PRIOR_WORK = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
R2_WORK = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R2_ncaaf_F_subm_work")
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_DATE = "2026-12-28"
PRIOR_VARIANTS = 6396  # 5810 (prior 033-038R1) + 586 (038-R2)

def fold_of(d):
    if d <= "2026-10-17": return "F1"
    if d <= "2026-11-07": return "F2"
    return "F3"

def norm_two_sided_p(z):
    return math.erfc(abs(z)/math.sqrt(2.0))

def wilson_lo(k, n, z=1.959963984540054):
    if n == 0: return np.nan
    p = k/n; d = 1+z*z/n; c = p+z*z/(2*n)
    h = z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return (c-h)/d

def bh_q(pvals):
    p = np.array(pvals, dtype=float); m = len(p)
    if m == 0: return np.array([])
    order = np.argsort(p); q = np.empty(m); prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank-1]; prev = min(prev, p[idx]*m/rank); q[idx] = prev
    return np.minimum(q, 1.0)

def cluster_p(x, cl):
    n = len(x); mean = float(np.mean(x)) if n else np.nan
    dfc = pd.DataFrame({"g": cl, "r": x - mean})
    agg = dfc.groupby("g")["r"].agg(["sum", "size"])
    G = int(len(agg))
    if G < 2:
        return mean, np.nan, 1.0, G
    var = (G/(G-1.0))*float((agg["sum"]**2).sum())/(n*n)
    if var <= 0:
        return mean, np.nan, 1.0, G
    z = mean/math.sqrt(var)
    return mean, z, norm_two_sided_p(z), G

def eval_mask(d, mask, name, family):
    s = d[mask]
    n = int(len(s))
    dates = int(s["date"].nunique()) if n else 0
    games = int(s["game_key"].nunique()) if n else 0
    row = {"family": family, "cell": name, "n": n, "dates": dates, "games": games}
    if n == 0:
        row.update({"hits": 0, "hit": np.nan, "ask": np.nan, "mid": np.nan, "edge": np.nan,
                    "edge_mid": np.nan, "wilson_lo": np.nan, "z_cluster": np.nan, "p_cluster": 1.0,
                    "p_date": 1.0, "clusters": 0, "f1_n": 0, "f1_edge": np.nan, "f2_n": 0,
                    "f2_edge": np.nan, "f3_n": 0, "f3_edge": np.nan, "folds_tested": 0,
                    "folds_same": 0, "fold_ok": False, "evaluable": False})
        return row
    x = s["hit"].values - s["ask"].values
    mean, z, p, G = cluster_p(x, s["game_key"].values)
    _, _, p_date, _ = cluster_p(x, s["date"].values)
    hit = float(s["hit"].mean()); ask = float(s["ask"].mean()); mid = float(s["mid"].mean())
    row.update({"hits": int(s["hit"].sum()), "hit": hit, "ask": ask, "mid": mid,
                "edge": mean, "edge_mid": hit - mid,
                "wilson_lo": wilson_lo(int(s["hit"].sum()), n),
                "z_cluster": z, "p_cluster": p, "p_date": p_date, "clusters": G})
    tested = 0; same = 0
    for f in ("F1", "F2", "F3"):
        sf = s[s["fold"] == f]; nf = int(len(sf))
        ef = float(sf["hit"].mean() - sf["ask"].mean()) if nf else np.nan
        row[f"{f.lower()}_n"] = nf; row[f"{f.lower()}_edge"] = ef
        if nf >= 15:
            tested += 1
            if np.sign(ef) == np.sign(mean): same += 1
    row["folds_tested"] = tested; row["folds_same"] = same
    row["fold_ok"] = bool(tested >= 2 and same == tested)
    row["evaluable"] = bool(n >= 100 and dates >= 10)
    return row

# ---------------------------------------------------------------- load
k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["dt"] = pd.to_datetime(d["date"])
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["mid"] = ((d["ask"] + d["bid"])/2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d = d[d["ask"].notna() & d["hit"].notna()].copy()
hold = d[d["date"] >= HOLDOUT_DATE].copy()
d = d[d["date"] < HOLDOUT_DATE].copy().reset_index(drop=True)

parts = d["kalshi_ticker"].str.split("-")
d["gamecode"] = parts.str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = parts.str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["fold"] = d["date"].map(fold_of)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)
d["series"] = parts.str[0]

sp = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].max()
d["game_spread"] = d["game_key"].map(sp)
d["game_total"] = d["game_key"].map(tt)
d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[d["stat_family"] == "Spread", "game_spread"].fillna(d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[d["stat_family"] == "Total", "game_total"].fillna(d.loc[d["stat_family"] == "Total", "leg_line"])
d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)

grp = d.groupby("game_key")
d["legs_game"] = grp["kalshi_ticker"].transform("size")
d["has_spread"] = grp["stat_family"].transform(lambda s: (s == "Spread").any())
d["has_total"] = grp["stat_family"].transform(lambda s: (s == "Total").any())
d["has_ml"] = grp["stat_family"].transform(lambda s: (s == "ML").any())
sp_lines = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].nunique()
tt_lines = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].nunique()
d["n_spread_lines"] = d["game_key"].map(sp_lines).fillna(0).astype(int)
d["n_total_lines"] = d["game_key"].map(tt_lines).fillna(0).astype(int)
mix = (d["has_spread"].map({True: "S", False: ""}) + d["has_total"].map({True: "T", False: ""}) + d["has_ml"].map({True: "M", False: ""}))
d["market_mix"] = mix.map({"": "none", "S": "Spread_only", "T": "Total_only", "M": "ML_only",
                           "ST": "Spread+Total", "SM": "Spread+ML", "TM": "Total+ML", "STM": "Spread+Total+ML"}).fillna("none")

join = pd.read_csv(os.path.join(PRIOR_WORK, "join_games_038.csv"))
join["game_id"] = join["game_id"].astype(str)
sched = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet"))
sched["start_utc"] = pd.to_datetime(sched["start_date"], utc=True)
sched["edt"] = sched["start_utc"].dt.tz_convert("America/New_York")
sched["edt_hour"] = sched["edt"].dt.hour
meta = sched[["game_id", "edt_hour", "week", "conference_game", "neutral_site", "home_division", "away_division",
              "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game"]].copy()
meta["game_id"] = meta["game_id"].astype(str)
j2 = join.merge(meta, on="game_id", how="left")
d = d.merge(j2[["date", "game", "edt_hour", "week", "conference_game", "neutral_site", "home_division", "away_division",
                "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game"]], on=["date", "game"], how="left")

P4 = {"SEC", "Big Ten", "Big 12", "ACC", "Pac-12"}
G5 = {"American Athletic", "Sun Belt", "Mid-American", "Mountain West", "Conference USA"}
def tier_of(div, conf):
    if pd.isna(div): return "unknown"
    if str(div).lower() != "fbs": return "nonFBS"
    c = str(conf)
    if c in P4: return "P4"
    if c in G5: return "G5"
    return "FBS_other"
d["home_tier"] = [tier_of(a, b) for a, b in zip(d["home_division"], d["home_conference"])]
d["away_tier"] = [tier_of(a, b) for a, b in zip(d["away_division"], d["away_conference"])]
def conf_tier_row(ht, at):
    if ht == "unknown" or at == "unknown": return "unknown"
    if ht == "nonFBS" and at == "nonFBS": return "nonFBS_both"
    if ht == "nonFBS" or at == "nonFBS": return "FBS_vs_nonFBS"
    if ht == "P4" and at == "P4": return "P4"
    if ht == "G5" and at == "G5": return "G5"
    if {ht, at} == {"P4", "G5"}: return "P4_vs_G5"
    if "P4" in (ht, at): return "P4_otherFBS"
    return "G5_otherFBS"
d["conf_tier"] = [conf_tier_row(a, b) for a, b in zip(d["home_tier"], d["away_tier"])]
d["conf_game_flag"] = d["conference_game"].map({True: "yes", False: "no"}).fillna("na")
d["neutral_flag"] = d["neutral_site"].map({True: "yes", False: "no"}).fillna("na")
d["ranked_any"] = np.where(d["home_rank"].notna() | d["away_rank"].notna(), "ranked", "unranked")
wk = pd.to_numeric(d["week"], errors="coerce")
d["week_bin"] = np.select([wk <= 2, wk <= 4, wk <= 8, wk <= 13], ["w1-2", "w3-4", "w5-8", "w9-13"], default="na")
hr = pd.to_numeric(d["edt_hour"], errors="coerce")
d["kickoff_win"] = np.select([hr < 12, hr < 15, hr < 18, hr < 21], ["morning", "early_aft", "late_aft", "evening"], default="late_night")
qt = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
d["early_flag"] = np.where(qt >= 180, "early>=180m", np.where(qt <= 30, "late<=30m", "mid"))
d["timing3"] = np.select([qt <= 30, qt <= 60, qt <= 119], ["late_le30", "std_31_60", "early_61_119"], default="early_ge120")
d["width_fine"] = np.select([d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501, d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
                            ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001], right=False,
                       labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)", "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
d["bid_bin"] = pd.cut(d["bid"], bins=[-0.001, 0.50, 0.70, 0.85, 1.0], right=True,
                      labels=["<0.50", "0.50-0.70", "0.70-0.85", ">=0.85"]).astype(str)
d["spread_new"] = np.select([d["game_spread"] <= 21, d["game_spread"] <= 27, d["game_spread"] <= 34, d["game_spread"] >= 35],
                            ["<=21", "22-27", "28-34", ">=35"], default="na")
d["total_new"] = np.select([d["game_total"] <= 40, d["game_total"] <= 45, d["game_total"] <= 50, d["game_total"] <= 60,
                            d["game_total"] <= 65, d["game_total"] <= 70, d["game_total"] >= 71],
                           ["<=40", "41-45", "46-50", "51-60", "61-65", "66-70", ">=71"], default="na")
d["legs_game_new"] = np.select([d["legs_game"] <= 2, d["legs_game"] <= 4, d["legs_game"] <= 10, d["legs_game"] <= 20, d["legs_game"] >= 21],
                               ["1-2", "3-4", "5-10", "11-20", ">=21"], default="na")
d["tickers_game"] = d.groupby("game_key")["kalshi_ticker"].transform("nunique")
d["game_width_med"] = d.groupby("game_key")["width"].transform("median")
d["gw_bin"] = np.select([d["game_width_med"] <= 0.02, d["game_width_med"] <= 0.05, d["game_width_med"] <= 0.10, d["game_width_med"] > 0.10],
                        ["gw_le2c", "gw_2_5c", "gw_5_10c", "gw_gt10c"], default="na")
d["leg_wider_than_gw"] = d["width"] > (d["game_width_med"] + 0.011)

# ---- NEW features (R3) ----
d["ask_exact"] = (d["ask"]*100).round().astype(int).astype(str) + "c"
def home_away(r):
    t = str(r["team_tok"]); g = str(r["gamecode"])
    if t == "" or t == "nan": return "na"
    if g.startswith(t): return "home"
    if g.endswith(t): return "away"
    return "other"
d["home_away"] = [home_away(r) for _, r in d.iterrows()]
team_games = d[d["team_tok"].astype(str).str.len() > 0].groupby("team_tok")["game_key"].nunique().to_dict()
d["team_season_games"] = d["team_tok"].map(team_games).fillna(0).astype(int)
d["team_freq"] = np.select([d["team_season_games"] == 0, d["team_season_games"] <= 3, d["team_season_games"] <= 7, d["team_season_games"] >= 8],
                           ["na", "rare_le3", "mid_4-7", "freq_ge8"], default="na")
d["spread_bin"] = np.select(
    [d["stat_family"] != "Spread", d["leg_line"] <= 3, d["leg_line"] <= 7, d["leg_line"] <= 14, d["leg_line"] <= 21, d["leg_line"] <= 28],
    ["notspread", "S<=3", "S4-7", "S8-14", "S15-21", "S22-28"], default="S>28")
d["total_bin"] = np.select(
    [d["stat_family"] != "Total", d["leg_line"] <= 40, d["leg_line"] <= 45, d["leg_line"] <= 50, d["leg_line"] <= 55,
     d["leg_line"] <= 60, d["leg_line"] <= 65, d["leg_line"] <= 70],
    ["nottotal", "T<=40", "T41-45", "T46-50", "T51-55", "T56-60", "T61-65", "T66-70"], default="T>=71")
d["alt_dist_bin"] = np.select(
    [d["alt_dist"].isna(), d["alt_dist"] == 0, d["alt_dist"] <= 3, d["alt_dist"] <= 10],
    ["na", "main_0", "alt_1-3", "alt_4-10"], default="alt_gt10")
gmax = d.groupby("game_key")["ask"].transform("max")
gmin = d.groupby("game_key")["ask"].transform("min")
gmed = d.groupby("game_key")["ask"].transform("median")
d["leg_price_rank"] = np.where(d["ask"] >= gmax - 1e-9, "game_max_ask", np.where(d["ask"] <= gmin + 1e-9, "game_min_ask", "game_mid_ask"))
d["ask_above_med"] = np.where(d["ask"] > gmed, "above_med", "at_or_below_med")
d["game_ask_range"] = (gmax - gmin).round(4)
d["game_ask_range_bin"] = np.select([d["game_ask_range"] <= 0.0201, d["game_ask_range"] <= 0.0501, d["game_ask_range"] > 0.0501],
                                    ["range<=2c", "range_3-5c", "range>5c"], default="na")
d["month"] = d["dt"].dt.month.map({8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov"}).fillna("na")

# ---------------------------------------------------------------- variant grid
prior_cells = set()
for pth in [os.path.join(PRIOR_WORK, "ledger_new_038_NCAAF.csv"), os.path.join(R2_WORK, "ledger_new_038R2_NCAAF.csv")]:
    if os.path.exists(pth):
        prior_cells.update(pd.read_csv(pth)["cell"].astype(str))

new_dims = {
    "ask_exact": [(f"{v}c", d["ask_exact"] == f"{v}c") for v in range(85, 96)],
    "ha": [("home", d["home_away"] == "home"), ("away", d["home_away"] == "away")],
    "team_freq": [("rare_le3", d["team_freq"] == "rare_le3"), ("mid_4-7", d["team_freq"] == "mid_4-7"), ("freq_ge8", d["team_freq"] == "freq_ge8")],
    "spread_bin": [("S<=3", d["spread_bin"] == "S<=3"), ("S4-7", d["spread_bin"] == "S4-7"), ("S8-14", d["spread_bin"] == "S8-14"),
                   ("S15-21", d["spread_bin"] == "S15-21"), ("S22-28", d["spread_bin"] == "S22-28"), ("S>28", d["spread_bin"] == "S>28")],
    "total_bin": [("T<=40", d["total_bin"] == "T<=40"), ("T41-45", d["total_bin"] == "T41-45"), ("T46-50", d["total_bin"] == "T46-50"),
                  ("T51-55", d["total_bin"] == "T51-55"), ("T56-60", d["total_bin"] == "T56-60"), ("T61-65", d["total_bin"] == "T61-65"),
                  ("T66-70", d["total_bin"] == "T66-70"), ("T>=71", d["total_bin"] == "T>=71")],
    "alt_dist": [("main_0", d["alt_dist_bin"] == "main_0"), ("alt_1-3", d["alt_dist_bin"] == "alt_1-3"),
                 ("alt_4-10", d["alt_dist_bin"] == "alt_4-10"), ("alt_gt10", d["alt_dist_bin"] == "alt_gt10")],
    "price_rank": [("game_max_ask", d["leg_price_rank"] == "game_max_ask"), ("game_min_ask", d["leg_price_rank"] == "game_min_ask"),
                   ("game_mid_ask", d["leg_price_rank"] == "game_mid_ask")],
    "above_med": [("above_med", d["ask_above_med"] == "above_med"), ("at_or_below_med", d["ask_above_med"] == "at_or_below_med")],
    "game_range": [("range<=2c", d["game_ask_range_bin"] == "range<=2c"), ("range_3-5c", d["game_ask_range_bin"] == "range_3-5c"),
                   ("range>5c", d["game_ask_range_bin"] == "range>5c")],
    "month": [("Aug", d["month"] == "Aug"), ("Sep", d["month"] == "Sep"), ("Oct", d["month"] == "Oct"), ("Nov", d["month"] == "Nov")],
}
common = {
    "stat_family": [("Spread", d["stat_family"] == "Spread"), ("Total", d["stat_family"] == "Total"), ("ML", d["stat_family"] == "ML")],
    "side": [("no", d["side"] == "no"), ("yes", d["side"] == "yes")],
    "width_fine": [("<=1c", d["width_fine"] == "<=1c"), ("2c", d["width_fine"] == "2c"), ("3-5c", d["width_fine"] == "3-5c"),
                   ("6-10c", d["width_fine"] == "6-10c"), ("11-25c", d["width_fine"] == "11-25c"), (">25c", d["width_fine"] == ">25c")],
    "ask_band": [("85-87", d["ask_band"] == "[0.85,0.87)"), ("87-89", d["ask_band"] == "[0.87,0.89)"),
                 ("89-91", d["ask_band"] == "[0.89,0.91)"), ("91-93", d["ask_band"] == "[0.91,0.93)"), ("93-95", d["ask_band"] == "[0.93,0.95]")],
    "bid_bin": [("<0.50", d["bid_bin"] == "<0.50"), ("0.50-0.70", d["bid_bin"] == "0.50-0.70"),
                ("0.70-0.85", d["bid_bin"] == "0.70-0.85"), (">=0.85", d["bid_bin"] == ">=0.85")],
    "conf_tier": [("nonFBS_both", d["conf_tier"] == "nonFBS_both"), ("P4", d["conf_tier"] == "P4"), ("G5", d["conf_tier"] == "G5"),
                  ("FBS_vs_nonFBS", d["conf_tier"] == "FBS_vs_nonFBS"), ("P4_vs_G5", d["conf_tier"] == "P4_vs_G5")],
    "timing3": [("late_le30", d["timing3"] == "late_le30"), ("std_31_60", d["timing3"] == "std_31_60"),
                ("early_61_119", d["timing3"] == "early_61_119"), ("early_ge120", d["timing3"] == "early_ge120")],
}

variants = []; seen = set()
def add(name, mask, family="R3_new_grid", min_n=100, min_dates=10):
    key = hashlib.md5(mask.values.tobytes()).hexdigest()
    if key in seen or name in prior_cells: return False
    seen.add(key)
    ssub = d[mask]
    if len(ssub) < 30 or ssub["date"].nunique() < 5: return False
    variants.append((name, mask, family, bool(len(ssub) >= min_n and ssub["date"].nunique() >= min_dates)))
    return True

# 1D new
for dim, items in new_dims.items():
    for lab, m in items:
        add(f"{dim}={lab}", m)

# new x stat_family / side
for dim, items in new_dims.items():
    for lab, m in items:
        if dim in ("spread_bin", "total_bin"):
            for clab, cm in common["side"]:
                add(f"{dim}={lab}|side={clab}", m & cm)
            continue
        for clab, cm in common["stat_family"]:
            add(f"{dim}={lab}|stat_family={clab}", m & cm)
        for slab, sm in common["side"]:
            add(f"{dim}={lab}|side={slab}", m & sm)

# new x width / ask_band / bid_bin
marquee = {kk: vv for kk, vv in new_dims.items() if kk not in ("above_med", "game_range")}
for dim, items in marquee.items():
    for lab, m in items:
        for wlab, wm in common["width_fine"]:
            add(f"{dim}={lab}|width_fine={wlab}", m & wm)
        for alab, am in common["ask_band"]:
            add(f"{dim}={lab}|ask_band={alab}", m & am)
for dim in ("ha", "team_freq", "alt_dist", "total_bin"):
    for lab, m in new_dims[dim]:
        for blab, bm in common["bid_bin"]:
            add(f"{dim}={lab}|bid_bin={blab}", m & bm)
for dim in ("ha", "team_freq", "alt_dist", "spread_bin", "total_bin"):
    for lab, m in new_dims[dim]:
        for cbd in ("conf_tier", "timing3"):
            for clab, cm in common[cbd]:
                add(f"{dim}={lab}|{cbd}={clab}", m & cm)

# new x new
for a, b in [("ha", "ask_exact"), ("ha", "team_freq"), ("ha", "spread_bin"), ("ha", "total_bin"),
             ("team_freq", "ask_exact"), ("month", "ha"), ("month", "stat_family"), ("alt_dist", "stat_family"),
             ("price_rank", "stat_family"), ("game_range", "stat_family"), ("above_med", "stat_family"),
             ("team_freq", "stat_family"), ("month", "side"), ("game_range", "side"), ("price_rank", "side")]:
    if a == "stat_family" or b == "stat_family":
        A = new_dims[a]; B = common["stat_family"]
    elif a == "side" or b == "side":
        A = new_dims[a]; B = common["side"]
    else:
        A = new_dims[a]; B = new_dims[b]
    for lab, m in A:
        for clab, cm in B:
            add(f"{a}={lab}|{b}={clab}", m & cm)

# 3D focused: new x stat_family x side
for dim in ("ha", "team_freq", "spread_bin", "total_bin", "alt_dist", "price_rank", "month", "game_range"):
    for lab, m in new_dims[dim]:
        for flab, fm in common["stat_family"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|stat_family={flab}|side={slab}", m & fm & sm)

# named R3 hypotheses
named = [
    ("R3_H1_total_bin=T66-70|side=yes", (d["total_bin"] == "T66-70") & (d["side"] == "yes")),
    ("R3_H1_total_bin=T66-70|side=no", (d["total_bin"] == "T66-70") & (d["side"] == "no")),
    ("R3_H2_ha=home|Spread|side=no", (d["home_away"] == "home") & (d["stat_family"] == "Spread") & (d["side"] == "no")),
    ("R3_H2_ha=away|Spread|side=no", (d["home_away"] == "away") & (d["stat_family"] == "Spread") & (d["side"] == "no")),
    ("R3_H3_ask_exact=85c|Spread", (d["ask_exact"] == "85c") & (d["stat_family"] == "Spread")),
    ("R3_H4_team_freq=rare_le3|Total", (d["team_freq"] == "rare_le3") & (d["stat_family"] == "Total")),
    ("R3_H5_month=Nov|nonFBS_both", (d["month"] == "Nov") & (d["conf_tier"] == "nonFBS_both")),
    ("R3_H6_alt_dist=main_0|Total|side=yes", (d["alt_dist_bin"] == "main_0") & (d["stat_family"] == "Total") & (d["side"] == "yes")),
    ("R3_H7_alt_dist=alt>0|Spread", (d["alt_dist_bin"].isin(["alt_1-3", "alt_4-10", "alt_gt10"])) & (d["stat_family"] == "Spread")),
    ("R3_H8_price_rank=game_max_ask|Total|side=yes", (d["leg_price_rank"] == "game_max_ask") & (d["stat_family"] == "Total") & (d["side"] == "yes")),
    ("R3_H9_game_range=range<=2c|Spread", (d["game_ask_range_bin"] == "range<=2c") & (d["stat_family"] == "Spread")),
    ("R3_H10_spread_bin=S<=3|side=no", (d["spread_bin"] == "S<=3") & (d["side"] == "no")),
    ("R3_H10_spread_bin=S<=3|side=yes", (d["spread_bin"] == "S<=3") & (d["side"] == "yes")),
    ("R3_H11_ha=home|ask_exact=93c", (d["home_away"] == "home") & (d["ask_exact"] == "93c")),
    ("R3_H12_month=Oct|width_fine=>5c", (d["month"] == "Oct") & (d["width"] > 0.05)),
    ("R3_H13_game_range=range>5c|Total|side=yes", (d["game_ask_range_bin"] == "range>5c") & (d["stat_family"] == "Total") & (d["side"] == "yes")),
]
for nm, mk in named:
    add(nm, mk, family="R3_named")

print("new variants generated:", len(variants), "evaluable:", sum(1 for v in variants if v[3]))

# ---------------------------------------------------------------- evaluate new ledger
rows = []
for name, mask, fam, ev in variants:
    r = eval_mask(d, mask, name, fam)
    rows.append(r)
led = pd.DataFrame(rows)
m_new = len(led)
if m_new:
    led["q_bh_new"] = bh_q(led["p_cluster"].fillna(1.0).values)
    led["bonf_new_pass"] = led["p_cluster"] <= (0.05 / m_new)
    led["bonf_combined_pass"] = led["p_cluster"] <= (0.05 / (PRIOR_VARIANTS + m_new))
    led["tier"] = np.where(led["edge"] >= 0, "KEEP", "AVOID")
    led["disc_pass"] = (led["evaluable"] & (led["q_bh_new"] <= 0.10) & led["bonf_new_pass"] & led["fold_ok"] & (led["n"] >= 100) & (led["dates"] >= 10))
    led["verdict"] = np.where(led["disc_pass"], "INCONCLUSIVE", "NOT CONFIRMED")
led.to_csv(os.path.join(OUT, "ledger_new_038R3_NCAAF.csv"), index=False)

ev = led[led["evaluable"]].copy()
disc = led[led["disc_pass"]].copy()
print("BH pass", int((led["q_bh_new"] <= 0.10).sum()), "Bonf new", int(led["bonf_new_pass"].sum()),
      "fold_ok", int(led["fold_ok"].sum()), "disc_pass", len(disc),
      "KEEP", int((disc["tier"] == "KEEP").sum()), "AVOID", int((disc["tier"] == "AVOID").sum()))

# ---------------------------------------------------------------- red-team prior candidates
d["game_width_med_all"] = d["game_width_med"]
def m_R1_TOP(d):   return (d["conf_tier"] == "P4") & (d["side"] == "yes") & (d["total_new"] == "66-70")
def m_R2_KEEP_CUSA(d): return ((d["home_conference"] == "Conference USA") | (d["away_conference"] == "Conference USA")) & (d["total_new"] == "66-70")
def m_033_spread814_no(d): return (d["game_spread"] >= 8) & (d["game_spread"] <= 14) & (d["side"] == "no")
def m_033_spread814_no_n2(d): return m_033_spread814_no(d) & (d["width"] <= 0.0201)
def m_R1_G5_no_T_2c(d): return (d["conf_tier"] == "G5") & (d["side"] == "no") & (d["stat_family"] == "Total") & (d["width_fine"] == "2c")
def m_R1_60m_Sp_yes_1c(d): return (qt == 60) & (d["side"] == "yes") & (d["stat_family"] == "Spread") & (d["width_fine"] == "<=1c")
def m_AV_nonFBS(d): return d["conf_tier"] == "nonFBS_both"
def m_AV_nonFBS_yes_T(d): return (d["conf_tier"] == "nonFBS_both") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_legs510_yes_T(d): return (d["legs_game_new"] == "5-10") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_gw_gt10_T_yes(d): return (d["gw_bin"] == "gw_gt10c") & (d["stat_family"] == "Total") & (d["side"] == "yes")
def m_AV_legwider_T_yes(d): return d["leg_wider_than_gw"] & (d["stat_family"] == "Total") & (d["side"] == "yes")
def m_AV_gw_gt10_ask8991_T(d): return (d["gw_bin"] == "gw_gt10c") & (d["ask_band"] == "[0.89,0.91)") & (d["stat_family"] == "Total")

priors = {
    "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)": m_R1_TOP,
    "PRIOR_038R2_KEEP_(CUSA,total66-70)": m_R2_KEEP_CUSA,
    "PRIOR_033_KEEP_(spread8-14,side=no)": m_033_spread814_no,
    "PRIOR_033_KEEP_(spread8-14,no,narrow<=2c)": m_033_spread814_no_n2,
    "PRIOR_038R1_KEEP_(G5,no,Total,2c)": m_R1_G5_no_T_2c,
    "PRIOR_038R1_KEEP_(60m,Spread,yes,w<=1c)": m_R1_60m_Sp_yes_1c,
    "PRIOR_038R1_AVOID_nonFBS_both": m_AV_nonFBS,
    "PRIOR_038R1_AVOID_nonFBS_yes_Total": m_AV_nonFBS_yes_T,
    "PRIOR_038R1_AVOID_legs5-10_yes_Total": m_AV_legs510_yes_T,
    "PRIOR_038R2_AVOID_gw>10_Total_yes": m_AV_gw_gt10_T_yes,
    "PRIOR_038R2_AVOID_legwider_Total_yes": m_AV_legwider_T_yes,
    "PRIOR_038R2_AVOID_gw>10_ask89-91_Total": m_AV_gw_gt10_ask8991_T,
}

rt_rows = []
for nm, fn in priors.items():
    try:
        base = fn(d)
    except Exception as e:
        print("prior err", nm, e); continue
    r = eval_mask(d, base, nm, "R3_redteam")
    r["cut"] = "ALL"; rt_rows.append(r)
    cuts = {
        "ha_home": d["home_away"] == "home", "ha_away": d["home_away"] == "away",
        "freq_rare": d["team_freq"] == "rare_le3", "freq_freq": d["team_freq"] == "freq_ge8",
        "month_Nov": d["month"] == "Nov", "month_SepOct": d["month"].isin(["Sep", "Oct"]),
        "main_line": d["alt_dist_bin"] == "main_0", "alt_line": d["alt_dist_bin"].isin(["alt_1-3", "alt_4-10", "alt_gt10"]),
        "S<=3": d["spread_bin"] == "S<=3", "S>=22": d["spread_bin"].isin(["S22-28", "S>28"]),
        "T<=45": d["total_bin"].isin(["T<=40", "T41-45"]), "T>=66": d["total_bin"].isin(["T66-70", "T>=71"]),
        "low_ask85-89": d["ask_band"].isin(["[0.85,0.87)", "[0.87,0.89)"]),
        "high_ask91-95": d["ask_band"].isin(["[0.91,0.93)", "[0.93,0.95]"]),
        "ask_exact_85": d["ask_exact"] == "85c", "ask_exact_90": d["ask_exact"] == "90c", "ask_exact_95": d["ask_exact"] == "95c",
        "quote_eq_60": qt == 60, "quote_eq_30": qt == 30, "quote_other": ~qt.isin([30, 60]),
        "kickoff_evening": d["kickoff_win"] == "evening", "kickoff_aft": d["kickoff_win"].isin(["early_aft", "late_aft"]),
        "ranked": d["ranked_any"] == "ranked", "conference_game": d["conf_game_flag"] == "yes",
        "price_rank_max": d["leg_price_rank"] == "game_max_ask", "price_rank_min": d["leg_price_rank"] == "game_min_ask",
        "game_range<=2c": d["game_ask_range_bin"] == "range<=2c", "game_range>5c": d["game_ask_range_bin"] == "range>5c",
    }
    for cname, cm in cuts.items():
        mk = base & cm
        if int(mk.sum()) < 20:
            continue
        rc = eval_mask(d, mk, nm, "R3_redteam")
        rc["cut"] = cname; rt_rows.append(rc)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(os.path.join(OUT, "redteam_038R3_NCAAF.csv"), index=False)

# leave-one-out diagnostics for top prior KEEPs
loo_rows = []
def loo_diag(mask, label):
    s = d[mask].copy()
    if len(s) < 20: return
    out = {"rule": label, "n": int(len(s)), "edge": float(s["hit"].mean() - s["ask"].mean())}
    for gcol, tag in [("date", "lodo"), ("team_tok", "loto"), ("game_key", "logo")]:
        if gcol == "team_tok" and (s["team_tok"].astype(str).str.len() == 0).all(): continue
        mn = np.inf; mx = -np.inf; ntest = 0
        for g in s[gcol].dropna().unique():
            ss = s[s[gcol] != g]
            if len(ss) < 10: continue
            e = float(ss["hit"].mean() - ss["ask"].mean())
            mn = min(mn, e); mx = max(mx, e); ntest += 1
        if ntest:
            out[f"{tag}_tested"] = ntest; out[f"{tag}_min"] = round(mn, 4); out[f"{tag}_max"] = round(mx, 4)
    loo_rows.append(out)

for nm in ["PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)", "PRIOR_038R2_KEEP_(CUSA,total66-70)",
           "PRIOR_033_KEEP_(spread8-14,no,narrow<=2c)", "PRIOR_038R1_KEEP_(G5,no,Total,2c)",
           "PRIOR_038R1_KEEP_(60m,Spread,yes,w<=1c)",
           "PRIOR_038R1_AVOID_nonFBS_yes_Total", "PRIOR_038R2_AVOID_legwider_Total_yes"]:
    if nm in priors:
        loo_diag(priors[nm](d), nm)
# top new cells LOO
top_disc = disc[disc["tier"] == "KEEP"].sort_values("edge", ascending=False).head(3)
for _, rr in top_disc.iterrows():
    mk = dict((v[0], v[1]) for v in variants).get(rr["cell"])
    if mk is not None:
        loo_diag(mk, "NEW:" + rr["cell"])
top_avoid_disc = disc[disc["tier"] == "AVOID"].sort_values("edge", ascending=True).head(5)
for _, rr in top_avoid_disc.iterrows():
    mk = dict((v[0], v[1]) for v in variants).get(rr["cell"])
    if mk is not None:
        loo_diag(mk, "NEW_AVOID:" + rr["cell"])
pd.DataFrame(loo_rows).to_csv(os.path.join(OUT, "loo_038R3_NCAAF.csv"), index=False)

# ---------------------------------------------------------------- frozen rule + holdout
frozen = None
if len(top_disc):
    rr = top_disc.iloc[0]
    frozen = {"selection_rule": "max edge among NEW KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)",
              "selected_cell": rr["cell"], "n": int(rr["n"]), "dates": int(rr["dates"]), "games": int(rr["games"]),
              "hit": float(rr["hit"]), "ask": float(rr["ask"]), "edge": float(rr["edge"]),
              "p_cluster": float(rr["p_cluster"]), "q_bh_new": float(rr["q_bh_new"]),
              "bonf_new_pass": bool(rr["bonf_new_pass"]), "fold_ok": bool(rr["fold_ok"]),
              "f1_edge": float(rr["f1_edge"]), "f2_edge": float(rr["f2_edge"]), "f3_edge": float(rr["f3_edge"])}
else:
    # fall back to best prior top KEEP evaluated overall (red-team), frozen before holdout
    rt_all = rt_df[rt_df["cut"] == "ALL"]
    keep_rt = rt_all[rt_all["edge"] > 0].sort_values("edge", ascending=False)
    if len(keep_rt):
        rr = keep_rt.iloc[0]
        frozen = {"selection_rule": "no new discovery pass cell; frozen best prior KEEP red-team overall",
                  "selected_cell": rr["cell"], "n": int(rr["n"]), "dates": int(rr["dates"]), "games": int(rr["games"]),
                  "hit": float(rr["hit"]), "ask": float(rr["ask"]), "edge": float(rr["edge"]),
                  "p_cluster": float(rr["p_cluster"]), "fold_ok": bool(rr["fold_ok"]),
                  "f1_edge": float(rr["f1_edge"]), "f2_edge": float(rr["f2_edge"]), "f3_edge": float(rr["f3_edge"])}
with open(os.path.join(OUT, "frozen_rule_038R3.json"), "w") as f:
    json.dump(frozen, f, indent=2, default=str)

# official holdout
holdout_official = {"rows_ge_2026_12_28": int(len(hold)), "evaluable_rows": 0}
if len(hold):
    holdout_official["dates"] = sorted(hold["date"].unique().tolist())
    holdout_official["hit"] = float(hold["hit"].mean())
    holdout_official["mean_fill"] = float(hold["ask"].mean())

# supplemental export holdout (UTC -> America/New_York ET slate date)
supp = pd.read_csv(os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv"))
sn = supp[supp["sport"].astype(str).str.lower().isin(["ncaaf", "cfb"])].copy()
sn["dt_et"] = pd.to_datetime(sn["time_placed_utc"], utc=True).dt.tz_convert("America/New_York")
sn["slate_date_et"] = sn["dt_et"].dt.date.astype(str)
hs = sn[sn["slate_date_et"] >= HOLDOUT_DATE].copy()
settled = hs[hs["leg_result"].isin(["hit", "miss"])].copy()
holdout_supp = {
    "supp_rows_ge_2026_12_28_ET": int(len(hs)),
    "supp_dates": sorted(hs["slate_date_et"].unique().tolist()),
    "supp_games": sorted(hs["game_or_event"].dropna().unique().tolist()),
    "supp_settled_rows": int(len(settled)),
    "supp_settled_games": sorted(settled["game_or_event"].dropna().unique().tolist()),
    "supp_settled_hit": float((settled["leg_result"] == "hit").mean()) if len(settled) else None,
    "supp_settled_mean_fill": float(settled["fill_price"].mean()) if len(settled) else None,
    "supp_settled_markets": settled["market_or_ticker"].str.split("-").str[0].value_counts().to_dict() if len(settled) else {},
    "supp_unfinalized_rows": int(len(hs) - len(settled)),
    "frozen_rule_evaluable_rows": 0,
    "note": "Official NCAAF extract has 0 rows >=2026-12-28. Supplemental export holdout settled rows are one game (HOU-ORE, 2026-12-29 ET) and lack bid/ask/conference/total-max fields needed to evaluate frozen cell.",
}
if len(settled):
    holdout_supp["settled_by_game"] = settled.groupby("game_or_event").agg(
        n=("leg_result", "size"), hits=("leg_result", lambda s: int((s == "hit").sum())),
        mean_fill=("fill_price", "mean")).reset_index().to_dict("records")
with open(os.path.join(OUT, "holdout_score_038R3.json"), "w") as f:
    json.dump({"official": holdout_official, "supplemental": holdout_supp}, f, indent=2, default=str)

# ---------------------------------------------------------------- external ticket sample (real_distinct_legs cfb)
ext = {}
try:
    rd = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    cfb = rd[rd["sport"] == "cfb"].copy()
    cfb["price"] = pd.to_numeric(cfb["price"], errors="coerce")
    cfb["hit"] = pd.to_numeric(cfb["hit"], errors="coerce")
    cfb = cfb[cfb["price"].notna() & cfb["hit"].notna()]
    def ext_stat(mask, label):
        s = cfb[mask]
        return {"rule": label, "n": int(len(s)), "hit": float(s["hit"].mean()) if len(s) else None,
                "price": float(s["price"].mean()) if len(s) else None,
                "gap": float(s["hit"].mean() - s["price"].mean()) if len(s) else None}
    mfam = cfb["market_ticker"].str.split("-").str[0].str.replace("KXNCAAF", "", regex=False)
    ext["rows"] = int(len(cfb)); ext["dates"] = [str(cfb["placed_date"].min())[:10], str(cfb["placed_date"].max())[:10]]
    ext["holdout_rows"] = int(pd.to_numeric(cfb["is_holdout"], errors="coerce").fillna(0).sum())
    ext["overall"] = ext_stat(pd.Series(True, index=cfb.index), "all_cfb_ticket_legs")
    ext["by_family"] = [ext_stat(mfam == f, f"family={f}") for f in mfam.unique()]
    ext["by_side"] = [ext_stat(cfb["side"].astype(str) == sd, f"side={sd}") for sd in ["yes", "no"]]
    ext["ask_ge_90"] = ext_stat(cfb["price"] >= 0.90, "price>=0.90")
    ext["ask_85_89"] = ext_stat((cfb["price"] >= 0.85) & (cfb["price"] < 0.90), "price 0.85-0.89")
    ext["note"] = "External real-ticket NCAAF sample (real_distinct_legs cfb), pre-holdout, NOT a holdout; price is fill price."
except Exception as e:
    ext["error"] = str(e)

# ---------------------------------------------------------------- summary
cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster", "q_bh_new",
        "fold_ok", "folds_same", "folds_tested", "bonf_new_pass", "disc_pass", "tier", "verdict"]
def top_table(df, tier, k=15):
    x = df[df["tier"] == tier].sort_values("edge", ascending=(tier == "AVOID")).head(k)
    return x[[c for c in cols if c in x.columns]].to_dict("records")

summary = {
    "lane": "GB200-038-R3 NCAAF F_submarkets (new-dimension pass)",
    "universe_n": int(len(d)), "dates": int(d["date"].nunique()), "games": int(d["game_key"].nunique()),
    "date_min": d["date"].min(), "date_max": d["date"].max(),
    "baseline_hit": float(d["hit"].mean()), "baseline_ask": float(d["ask"].mean()), "baseline_mid": float(d["mid"].mean()),
    "holdout_official_n": int(len(hold)),
    "n_variants_tested": int(len(led)), "n_evaluable": int(len(ev)),
    "bh_pass": int((led["q_bh_new"] <= 0.10).sum()), "bonf_new_pass": int(led["bonf_new_pass"].sum()),
    "bonf_combined_pass": int(led["bonf_combined_pass"].sum()), "fold_ok": int(led["fold_ok"].sum()),
    "disc_pass": int(len(disc)),
    "disc_pass_keep": int((disc["tier"] == "KEEP").sum()), "disc_pass_avoid": int((disc["tier"] == "AVOID").sum()),
    "verdict_counts": led["verdict"].value_counts().to_dict(),
    "prior_ncaaf_variants_considered": PRIOR_VARIANTS,
    "top_keep": top_table(ev, "KEEP", 15), "top_avoid": top_table(ev, "AVOID", 15),
    "redteam_all": rt_df[rt_df["cut"] == "ALL"].to_dict("records"),
    "loo": loo_rows,
    "frozen_rule": frozen, "holdout": {"official": holdout_official, "supplemental": holdout_supp},
    "external_ticket_sample": ext,
}
with open(os.path.join(OUT, "summary_038R3.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

print("=== SUMMARY ===")
print(json.dumps({kk: vv for kk, vv in summary.items() if kk not in ("top_keep", "top_avoid", "redteam_all", "loo")}, indent=1, default=str)[:4000])
print("--- top KEEP (all) ---")
tk = ev[ev["tier"] == "KEEP"].sort_values("edge", ascending=False).head(12)
print(tk[["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- top AVOID (all) ---")
ta = ev[ev["tier"] == "AVOID"].sort_values("edge", ascending=True).head(12)
print(ta[["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- disc pass cells ---")
print(disc[["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "tier"]].to_string(index=False) if len(disc) else "(none)")
print("--- redteam ALL ---")
print(rt_df[rt_df["cut"] == "ALL"][["cell", "n", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster", "folds_same", "folds_tested", "fold_ok"]].to_string(index=False))
print("--- LOO ---")
print(pd.DataFrame(loo_rows).to_string(index=False) if loo_rows else "(none)")
