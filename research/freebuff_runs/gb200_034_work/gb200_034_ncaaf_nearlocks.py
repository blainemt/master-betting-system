#!/usr/bin/env python3
"""GB200-034 NCAAF B_nearlocks: near-lock price/situation scan (research only).

Universes:
  A. 2026 NCAAF Kalshi 85-95c universe (real asks, pregame). Discovery + no official holdout rows.
  B. 2023-2024 NCAAF consensus closing moneyline (de-vigged fair probability), 2023 discovery,
     2024 temporal validation, to test the 97-99% band that is absent from the 2026 extract.
  C. Supplemental real-ticket export for Dec-2026 holdout coverage only (not used for selection).

All writes stay under research/freebuff_runs/gb200_034_work/.
"""
import json
import math
import os
import re
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

BASE = "/workspace/master-betting/research/gb200_zero_miss"
WORK = "/workspace/master-betting/research/freebuff_runs/gb200_034_work"
OUT = os.path.join(WORK, "out")
os.makedirs(OUT, exist_ok=True)

HOLDOUT_CUTOFF = "2026-12-28"
MIN_N_MAIN = 100
MIN_FOLD_N = 15
BH_Q = 0.10
BONF_ALPHA = 0.05


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_test(diff, clusters):
    """Two-sided cluster-robust z-test for mean diff == 0."""
    n = len(diff)
    if n == 0:
        return (float("nan"), 1.0, 0)
    s = pd.Series(diff).groupby(clusters).sum()
    g = len(s)
    total = float(s.sum())
    if g < 2:
        return (float("nan"), 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1)
    if var <= 0:
        return (float("nan"), 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, 2.0 * norm.sf(abs(z)), int(g))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * m / rank)
        q[idx] = val
        prev = val
    return q


def poisson_binomial_sf(ps, k):
    ps = np.asarray(ps, dtype=float)
    n = len(ps)
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    dp = np.zeros(n + 1, dtype=float)
    dp[0] = 1.0
    for i, p in enumerate(ps):
        dp[1:i + 2] = dp[1:i + 2] * (1.0 - p) + dp[0:i + 1] * p
        dp[0] *= (1.0 - p)
    return float(min(1.0, max(0.0, dp[k:].sum())))


def add_stats(rec, sub, price_col="ask", hit_col="hit", fold_col="fold", cluster_col="game_key"):
    n = int(len(sub))
    hits = int(sub[hit_col].sum()) if n else 0
    hit = hits / n if n else float("nan")
    price = float(sub[price_col].mean()) if n else float("nan")
    edge = hit - price if n else float("nan")
    wlo, whi = wilson(hits, n)
    diff = sub[hit_col].to_numpy(float) - sub[price_col].to_numpy(float)
    zg, pg, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    zd, pd_, nd = cluster_test(diff, sub["date"].to_numpy()) if "date" in sub else (float("nan"), 1.0, 0)
    p_cons = max(pg, pd_) if n else 1.0
    p_hit97 = float(binomtest(hits, n, 0.97, alternative="greater").pvalue) if n else 1.0
    rec.update({
        "n": n, "hits": hits, "hit": hit, "price": price, "edge": edge,
        "mean_bid": float(sub["bid"].mean()) if "bid" in sub and n else float("nan"),
        "mean_mid": float(sub["mid"].mean()) if "mid" in sub and n else float("nan"),
        "wilson_lo": wlo, "wilson_hi": whi,
        "clusters_game": ng, "p_game": pg, "clusters_date": nd, "p_date": pd_,
        "z_game": zg, "p_cons": p_cons, "p_hit97": p_hit97,
    })
    fold_info = {}
    for f in sorted(sub[fold_col].dropna().unique()):
        fs = sub[sub[fold_col] == f]
        fn = int(len(fs))
        if fn == 0:
            continue
        fh = float(fs[hit_col].mean())
        fp = float(fs[price_col].mean())
        fold_info[f] = {"n": fn, "hit": fh, "price": fp, "edge": fh - fp}
    rec["folds"] = fold_info
    rec["fold_edges"] = ";".join(
        f"{f}:{fold_info[f]['edge']:+.4f}(n={fold_info[f]['n']})" for f in sorted(fold_info)
    )
    tested = [f for f in fold_info if fold_info[f]["n"] >= MIN_FOLD_N]
    rec["folds_tested"] = len(tested)
    rec["folds_same_sign"] = int(sum(np.sign(fold_info[f]["edge"]) == np.sign(edge) for f in tested)) if n else 0
    return rec


# ---------------------------------------------------------------------------
# Universe A: 2026 NCAAF Kalshi 85-95c
# ---------------------------------------------------------------------------
k = pd.read_csv(os.path.join(BASE, "inputs", "kalshi_legs_85_95.csv.gz"))
assert "NCAAF" in set(k["sport"])
cf = k[k["sport"] == "NCAAF"].copy()
cf["date"] = pd.to_datetime(cf["date"])
cf["game_key"] = cf["game"].str.replace("NCAAF:", "", regex=False)
cf["ask"] = cf["ask"].astype(float)
cf["bid"] = cf["bid"].astype(float)
cf["hit"] = cf["outcome_hit"].astype(int)
cf["width"] = cf["ask"] - cf["bid"]
cf["mid"] = (cf["ask"] + cf["bid"]) / 2.0


def parse_line(row):
    t = row["kalshi_ticker"]
    if row["stat_family"] == "Total":
        m = re.search(r"-(\d+)$", t)
        return float(m.group(1)) if m else np.nan
    if row["stat_family"] == "Spread":
        m = re.search(r"-([A-Z]+)(\d+)$", t)
        return float(m.group(2)) if m else np.nan
    return np.nan


cf["line"] = cf.apply(parse_line, axis=1)


def fold_for(d):
    if d <= pd.Timestamp("2026-10-17"):
        return "F1_2026-08-27_to_10-17"
    if d <= pd.Timestamp("2026-11-07"):
        return "F2_2026-10-20_to_11-07"
    return "F3_2026-11-10_to_11-28"


cf["fold"] = cf["date"].map(fold_for)
cf["is_holdout"] = (cf["date"] >= pd.Timestamp(HOLDOUT_CUTOFF)).astype(int)
holdout_main = cf[cf["is_holdout"] == 1]
disc = cf[cf["is_holdout"] == 0].copy()

atoms = [
    ("ask>=0.90", disc["ask"] >= 0.90),
    ("ask>=0.92", disc["ask"] >= 0.92),
    ("ask>=0.93", disc["ask"] >= 0.93),
    ("ask>=0.94", disc["ask"] >= 0.94),
    ("ask==0.95", disc["ask"] == 0.95),
    ("ask_band[0.92,0.93)", (disc["ask"] >= 0.92) & (disc["ask"] < 0.93)),
    ("ask_band[0.93,0.94)", (disc["ask"] >= 0.93) & (disc["ask"] < 0.94)),
    ("ask_band[0.94,0.95]", (disc["ask"] >= 0.94) & (disc["ask"] <= 0.95)),
    ("bid>=0.85", disc["bid"] >= 0.85),
    ("bid>=0.90", disc["bid"] >= 0.90),
    ("bid>=0.92", disc["bid"] >= 0.92),
    ("bid>=0.93", disc["bid"] >= 0.93),
    ("bid>=0.94", disc["bid"] >= 0.94),
    ("width<=0.01", disc["width"] <= 0.01),
    ("width<=0.02", disc["width"] <= 0.02),
    ("width<=0.05", disc["width"] <= 0.05),
    ("width<=0.10", disc["width"] <= 0.10),
    ("width>0.10", disc["width"] > 0.10),
    ("mid>=0.92", disc["mid"] >= 0.92),
    ("mid>=0.94", disc["mid"] >= 0.94),
    ("mid>=0.95", disc["mid"] >= 0.95),
    ("stat_family=ML", disc["stat_family"] == "ML"),
    ("stat_family=Spread", disc["stat_family"] == "Spread"),
    ("stat_family=Total", disc["stat_family"] == "Total"),
    ("side=yes", disc["side"] == "yes"),
    ("side=no", disc["side"] == "no"),
    ("spread_line>=7", (disc["stat_family"] == "Spread") & (disc["line"] >= 7)),
    ("spread_line>=14", (disc["stat_family"] == "Spread") & (disc["line"] >= 14)),
    ("spread_line>=21", (disc["stat_family"] == "Spread") & (disc["line"] >= 21)),
    ("total_line<=45", (disc["stat_family"] == "Total") & (disc["line"] <= 45)),
    ("total_line>=65", (disc["stat_family"] == "Total") & (disc["line"] >= 65)),
    ("total_line>=70", (disc["stat_family"] == "Total") & (disc["line"] >= 70)),
    ("quote_eq_60", disc["quote_minutes_before_start"] == 60),
    ("quote_eq_30", disc["quote_minutes_before_start"] == 30),
    ("quote<=60", disc["quote_minutes_before_start"] <= 60),
    ("quote<=120", disc["quote_minutes_before_start"] <= 120),
    ("quote>120", disc["quote_minutes_before_start"] > 120),
]

# Unique non-empty masks: atoms + all unique pairs.
mask_dict = {}
for name, mask in atoms:
    mask = mask.fillna(False).to_numpy(dtype=bool)
    if mask.any():
        key = mask.tobytes()
        if key not in mask_dict:
            mask_dict[key] = (name, mask)
for i in range(len(atoms)):
    n1, m1 = atoms[i]
    a1 = m1.fillna(False).to_numpy(dtype=bool)
    for j in range(i + 1, len(atoms)):
        n2, m2 = atoms[j]
        a2 = m2.fillna(False).to_numpy(dtype=bool)
        mask = a1 & a2
        if not mask.any():
            continue
        key = mask.tobytes()
        if key not in mask_dict:
            mask_dict[key] = (f"{n1} & {n2}", mask)

rows = []
for name, mask in mask_dict.values():
    sub = disc[mask]
    rec = {"universe": "kalshi85_95_NCAAF", "rule": name, "depth": len(name.split(" & "))}
    add_stats(rec, sub)
    rec["tier"] = "KEEP_NOMINAL" if rec["edge"] > 0 else "AVOID_NOMINAL"
    rows.append(rec)

led = pd.DataFrame(rows)
led["q_edge"] = bh_q(led["p_cons"].to_numpy())
m_main = len(led)
led["p_bonf_edge"] = np.minimum(1.0, led["p_cons"].to_numpy() * m_main)
led["bh_pass_edge"] = led["q_edge"] <= BH_Q
led["bonf_pass_edge"] = led["p_bonf_edge"] <= BONF_ALPHA
led["q_hit97"] = bh_q(led["p_hit97"].to_numpy())
led["bh_pass_hit97"] = led["q_hit97"] <= BH_Q
led["fold_ok"] = (led["folds_tested"] >= 2) & (led["folds_same_sign"] == led["folds_tested"])
led["discovery_pass"] = led["bh_pass_edge"] & led["bonf_pass_edge"] & led["fold_ok"]
led["holdout_n_main"] = 0
led["holdout_hit_main"] = np.nan
led["holdout_price_main"] = np.nan

# Candidate freeze before holding out: tight threshold, positive edge, stable folds, n>=100.
cand_mask = (
    (led["n"] >= MIN_N_MAIN)
    & (led["hit"] >= 0.95)
    & (led["edge"] > 0)
    & (led["wilson_lo"] >= 0.93)
    & (led["folds_tested"] >= 2)
    & (led["folds_same_sign"] == led["folds_tested"])
)
candidates = led[cand_mask].sort_values(["edge", "hit", "n"], ascending=[False, False, False]).copy()
candidates["verdict"] = np.where(candidates["discovery_pass"], "INCONCLUSIVE", "NOT CONFIRMED")

ref_names = [
    "ask>=0.94", "ask==0.95", "bid>=0.92", "bid>=0.94",
    "ask>=0.94 & bid>=0.92", "ask>=0.94 & stat_family=ML",
    "ask>=0.94 & stat_family=Spread & side=no", "quote<=60 & ask>=0.94",
]
refs = led[led["rule"].isin(ref_names)].copy()
refs["verdict"] = np.where(refs["discovery_pass"], "INCONCLUSIVE", "NOT CONFIRMED")

# Frozen manifest written after discovery selection and before any holdout read.
manifest = {
    "study": "GB200-034 NCAAF B_nearlocks",
    "sport": "NCAAF",
    "research_only": True,
    "holdout_cutoff": HOLDOUT_CUTOFF,
    "discovery_universe": "kalshi_legs_85_95.csv.gz NCAAF, ask 0.85-0.95",
    "discovery_n": int(len(disc)),
    "discovery_dates": [str(disc["date"].min().date()), str(disc["date"].max().date())],
    "variant_count_main": int(m_main),
    "candidate_rule": "n>=100, hit>=0.95, edge>0, Wilson lower>=0.93, >=2 folds n>=15 same edge sign",
    "candidates": candidates["rule"].tolist(),
    "reference_rules": ref_names,
    "holdout_scoring": "main Kalshi 85-95 holdout has 0 rows on/after 2026-12-28; supplemental export scored separately",
    "frozen_at_pt": "2026-12-30",
}
with open(os.path.join(OUT, "frozen_manifest.json"), "w") as fh:
    json.dump(manifest, fh, indent=2)

# Exact per-slate inventory for 2026 Kalshi 85-95 (discovery) and all rows.
def slate_inventory(df, date_col, label):
    g = df.groupby(date_col)
    inv = pd.DataFrame({
        "n": g.size(),
        "ask_ge_94": g["ask"].apply(lambda s: int((s >= 0.94).sum())),
        "ask_eq_95": g["ask"].apply(lambda s: int((s == 0.95).sum())),
        "bid_ge_94": g["bid"].apply(lambda s: int((s >= 0.94).sum())),
        "ask_ge_97": g["ask"].apply(lambda s: int((s >= 0.97).sum())),
        "hit": g["hit"].mean(),
    }).reset_index().rename(columns={date_col: "date"})
    inv["date"] = inv["date"].astype(str)
    inv["universe"] = label
    return inv


inv_k = slate_inventory(cf, "date", "kalshi85_95_NCAAF_2026")
inv_k.to_csv(os.path.join(OUT, "slate_inventory_kalshi85_95.csv"), index=False)

# Real distinct NCAAF ticket legs inventory.
r = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
rc = r[r["sport"].astype(str).str.lower() == "cfb"].copy()
rc["ask"] = rc["price"].astype(float)
rc["bid"] = np.nan
rc["mid"] = np.nan
rc["hit"] = rc["hit"].astype(int)
rc["width"] = np.nan
rc["line"] = np.nan
rc["game_key"] = rc["game_key"].astype(str)
rc["date"] = pd.to_datetime(rc["placed_date"])
rc["fold"] = "NA"
rc["is_holdout"] = (rc["date"] >= pd.Timestamp(HOLDOUT_CUTOFF)).astype(int)
inv_r = rc.groupby("placed_date").agg(
    n=("hit", "size"), ask_ge_94=("ask", lambda s: int((s >= 0.94).sum())),
    ask_eq_95=("ask", lambda s: int((s == 0.95).sum())),
    ask_ge_97=("ask", lambda s: int((s >= 0.97).sum())), hit=("hit", "mean"),
).reset_index().rename(columns={"placed_date": "date"})
inv_r["universe"] = "real_distinct_cfb_2026"
inv_r.to_csv(os.path.join(OUT, "slate_inventory_real_distinct_cfb.csv"), index=False)

# ---------------------------------------------------------------------------
# Holdout scoring (official extract has n=0; supplemental export separately)
# ---------------------------------------------------------------------------
holdout_main_n = int(len(holdout_main))
holdout_main_hits = int(holdout_main["hit"].sum()) if holdout_main_n else 0

supp = pd.read_csv("/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv", low_memory=False)
sx = supp[supp["sport"].astype(str).str.lower() == "ncaaf"].copy()
sx["placed_dt_utc"] = pd.to_datetime(sx["time_placed_utc"], utc=True, errors="coerce")
sx["slate_date_et"] = sx["placed_dt_utc"].dt.tz_convert(ZoneInfo("America/New_York")).dt.date.astype(str)
sx["settled"] = sx["leg_result"].isin(["hit", "miss"])
sx["hit"] = (sx["leg_result"] == "hit").astype(int)
sx["fill_price"] = pd.to_numeric(sx["fill_price"], errors="coerce")
sx_hold = sx[(sx["slate_date_et"] >= HOLDOUT_CUTOFF) & sx["settled"] & sx["fill_price"].notna()].copy()
supp_scored = []
for rule, mask in [
    ("fill_price>=0.94", sx_hold["fill_price"] >= 0.94),
    ("fill_price==0.95", sx_hold["fill_price"] == 0.95),
    ("fill_price>=0.97", sx_hold["fill_price"] >= 0.97),
    ("all settled NCAAF holdout", pd.Series(True, index=sx_hold.index)),
]:
    sub = sx_hold[mask]
    supp_scored.append({
        "rule": rule, "n": int(len(sub)),
        "hits": int(sub["hit"].sum()) if len(sub) else 0,
        "hit": float(sub["hit"].mean()) if len(sub) else None,
        "price": float(sub["fill_price"].mean()) if len(sub) else None,
        "games": int(sub["game_or_event"].nunique()) if len(sub) else 0,
        "dates_et": sorted(sub["slate_date_et"].unique().tolist()),
    })
supp_info = {
    "note": "Supplemental export, not used for selection; only settled rows scored once.",
    "settled_holdout_n": int(len(sx_hold)),
    "settled_holdout_hit": float(sx_hold["hit"].mean()) if len(sx_hold) else None,
    "settled_holdout_price_min": float(sx_hold["fill_price"].min()) if len(sx_hold) else None,
    "settled_holdout_price_max": float(sx_hold["fill_price"].max()) if len(sx_hold) else None,
    "rows_ge_097": int((sx_hold["fill_price"] >= 0.97).sum()) if len(sx_hold) else 0,
    "unfinalized_holdout_rows": int(((sx["slate_date_et"] >= HOLDOUT_CUTOFF) & (~sx["settled"])).sum()),
    "scored": supp_scored,
}
with open(os.path.join(OUT, "holdout_supplemental.json"), "w") as fh:
    json.dump(supp_info, fh, indent=2)

# Save compact candidate/reference table and full ledger.
candidates.to_csv(os.path.join(OUT, "candidate_filters.csv"), index=False)
refs.to_csv(os.path.join(OUT, "reference_rules.csv"), index=False)
led.to_csv(os.path.join(OUT, "ledger_kalshi85_95_NCAAF.csv"), index=False)

# Reference descriptive slices, not multiplicity-tested.
def slice_row(name, sub):
    return {
        "slice": name, "n": int(len(sub)), "hit": float(sub["hit"].mean()) if len(sub) else None,
        "ask": float(sub["ask"].mean()) if len(sub) else None,
        "bid": float(sub["bid"].mean()) if len(sub) else None,
        "mid": float(sub["mid"].mean()) if len(sub) else None,
        "edge_vs_ask": float(sub["hit"].mean() - sub["ask"].mean()) if len(sub) else None,
    }


refs_slices = [slice_row("ALL NCAAF Kalshi 85-95 ask", disc)]
for fam in ["ML", "Spread", "Total"]:
    refs_slices.append(slice_row(f"stat_family={fam}", disc[disc["stat_family"] == fam]))
for askv in sorted(disc["ask"].unique()):
    refs_slices.append(slice_row(f"ask={askv}", disc[disc["ask"] == askv]))
for b in [0.90, 0.92, 0.93, 0.94]:
    refs_slices.append(slice_row(f"ask>={b}", disc[disc["ask"] >= b]))
for b in [0.90, 0.92, 0.93, 0.94]:
    refs_slices.append(slice_row(f"bid>={b}", disc[disc["bid"] >= b]))
pd.DataFrame(refs_slices).to_csv(os.path.join(OUT, "reference_slices_kalshi85_95_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Universe B: 2023-2024 NCAAF consensus closing moneyline, de-vigged
# ---------------------------------------------------------------------------
LAKE = "/workspace/master-betting/data/lake/sport=ncaaf/table="
hist_rows = []
hist_games = []
for season in [2023, 2024]:
    sched = pd.read_parquet(f"{LAKE}schedule/season={season}/part.parquet")
    sched = sched[sched["completed"] == True].copy()  # noqa: E712
    lines = pd.read_parquet(f"{LAKE}closing_lines_espn/season={season}/part.parquet")
    lines = lines[lines["home_ml"].notna() & lines["away_ml"].notna()].copy()

    def mlp(m):
        m = np.asarray(m, dtype=float)
        return np.where(m < 0, -m / (-m + 100.0), 100.0 / (m + 100.0))

    lines = lines[(lines["home_ml"] != 0) & (lines["away_ml"] != 0)].copy()
    lines["ph"] = mlp(lines["home_ml"])
    lines["pa"] = mlp(lines["away_ml"])
    lines["ph_fair"] = lines["ph"] / (lines["ph"] + lines["pa"])
    lines = lines[np.isfinite(lines["ph_fair"])].copy()
    g = lines.groupby("game_id").agg(
        ph_fair=("ph_fair", "mean"), n_books=("book", "nunique"),
        home_spread=("home_spread", "median"), total=("total", "median"),
        game_date=("game_date", "first"),
    ).reset_index()
    g["season"] = season
    m = sched[[
        "game_id", "home_team", "away_team", "home_points", "away_points",
        "home_division", "away_division", "neutral_site", "conference_game",
        "home_rank", "away_rank", "week", "season_type",
    ]]
    g = g.merge(m, on="game_id", how="inner")
    g["home_won"] = (g["home_points"] > g["away_points"]).astype(int)
    g["fav_home"] = (g["ph_fair"] >= 0.5).astype(int)
    g["fav_prob"] = np.where(g["fav_home"] == 1, g["ph_fair"], 1 - g["ph_fair"])
    g["fav_won"] = np.where(g["fav_home"] == 1, g["home_won"], 1 - g["home_won"])
    g["fav_team"] = np.where(g["fav_home"] == 1, g["home_team"], g["away_team"])
    g["dog_team"] = np.where(g["fav_home"] == 1, g["away_team"], g["home_team"])
    g["fav_div"] = np.where(g["fav_home"] == 1, g["home_division"], g["away_division"])
    g["dog_div"] = np.where(g["fav_home"] == 1, g["away_division"], g["home_division"])
    g["fav_ranked"] = np.where(g["fav_home"] == 1, g["home_rank"].notna(), g["away_rank"].notna())
    g["date"] = pd.to_datetime(g["game_date"])
    g["game_key"] = g["game_id"].astype(str)
    hist_games.append(g)

hg = pd.concat(hist_games, ignore_index=True)
hg["hit"] = hg["fav_won"].astype(int)
hg["ask"] = hg["fav_prob"].astype(float)  # de-vigged fair probability, not an ask
hg["bid"] = np.nan
hg["mid"] = np.nan
hg["width"] = np.nan
hg["line"] = np.nan

# Bins (all consensus games, descriptive).
bin_edges = [0.0, 0.85, 0.90, 0.95, 0.97, 0.98, 0.99, 1.0001]
bin_labels = ["<0.85", "0.85-0.90", "0.90-0.95", "0.95-0.97", "0.97-0.98", "0.98-0.99", "0.99+"]
hg["prob_bin"] = pd.cut(hg["fav_prob"], bin_edges, right=False, labels=bin_labels)
hist_bins = []
for lab in bin_labels:
    sub = hg[hg["prob_bin"] == lab]
    hist_bins.append({
        "bin": lab, "n": int(len(sub)), "wins": int(sub["hit"].sum()) if len(sub) else 0,
        "hit": float(sub["hit"].mean()) if len(sub) else None,
        "price": float(sub["fav_prob"].mean()) if len(sub) else None,
        "edge": float(sub["hit"].mean() - sub["fav_prob"].mean()) if len(sub) else None,
    })
pd.DataFrame(hist_bins).to_csv(os.path.join(OUT, "historical_bins.csv"), index=False)

hist_rules = [0.95, 0.97, 0.98, 0.99]
hist_led = []
for cut in hist_rules:
    sub = hg[hg["fav_prob"] >= cut]
    d23 = hg[(hg["season"] == 2023) & (hg["fav_prob"] >= cut)]
    d24 = hg[(hg["season"] == 2024) & (hg["fav_prob"] >= cut)]
    n = int(len(sub))
    wins = int(sub["hit"].sum()) if n else 0
    hit = wins / n if n else float("nan")
    price = float(sub["fav_prob"].mean()) if n else float("nan")
    p_exact = poisson_binomial_sf(sub["fav_prob"].to_numpy(), wins) if n else 1.0
    zd, p_date, nd = cluster_test(
        sub["hit"].to_numpy(float) - sub["fav_prob"].to_numpy(float), sub["date"].to_numpy()
    ) if n else (float("nan"), 1.0, 0)
    p_cons = max(p_exact, p_date)
    rec = {
        "universe": "closing_ml_espn_NCAAF_2023_2024", "rule": f"consensus fair prob>={cut:.2f}",
        "n": n, "wins": wins, "hit": hit, "price": price, "edge": hit - price if n else float("nan"),
        "p_exact_pb": p_exact, "p_date_cluster": p_date, "p_cons": p_cons,
        "disc_2023_n": int(len(d23)), "disc_2023_hit": float(d23["hit"].mean()) if len(d23) else None,
        "disc_2023_price": float(d23["fav_prob"].mean()) if len(d23) else None,
        "val_2024_n": int(len(d24)), "val_2024_hit": float(d24["hit"].mean()) if len(d24) else None,
        "val_2024_price": float(d24["fav_prob"].mean()) if len(d24) else None,
        "dates": int(sub["date"].nunique()) if n else 0,
    }
    if n == 0:
        rec["verdict"] = "INCONCLUSIVE (no games in band)"
    elif len(d23) >= 10 and len(d24) >= 10 and d23["hit"].mean() >= 0.97 and d24["hit"].mean() >= 0.97 and (d24["hit"].mean() - d24["fav_prob"].mean()) >= -0.01:
        rec["verdict"] = "CONFIRMED (2024 temporal holdout; no 2026 Kalshi rows)"
    else:
        rec["verdict"] = "NOT CONFIRMED"
    hist_led.append(rec)
hl = pd.DataFrame(hist_led)
m_hist = len(hl)
hl["q_bh"] = bh_q(hl["p_cons"].to_numpy())
hl["p_bonf"] = np.minimum(1.0, hl["p_cons"].to_numpy() * m_hist)
hl.to_csv(os.path.join(OUT, "ledger_historical_nearlocks.csv"), index=False)

# Historical inventory per date for >=0.97.
near = hg[hg["fav_prob"] >= 0.97].copy()
inv_h = near.groupby("game_date").agg(
    n=("hit", "size"), wins=("hit", "sum"), hit=("hit", "mean"), price=("fav_prob", "mean")
).reset_index().rename(columns={"game_date": "date"})
inv_h["universe"] = "closing_ml_espn_NCAAF_2023_2024_fair>=0.97"
inv_h.to_csv(os.path.join(OUT, "slate_inventory_historical_nearlocks.csv"), index=False)

# Compact historical near-lock game list (41 rows).
near[[
    "season", "game_date", "fav_team", "dog_team", "fav_prob", "home_spread", "total",
    "fav_div", "dog_div", "neutral_site", "conference_game", "fav_ranked", "home_points",
    "away_points", "fav_home", "fav_won",
]].sort_values(["season", "game_date", "fav_team"]).to_csv(
    os.path.join(OUT, "historical_nearlock_games.csv"), index=False
)

# Per-slate stats summaries.
def inv_summary(df, col="n"):
    if len(df) == 0:
        return {}
    s = df[col]
    return {
        "dates": int(len(df)),
        "mean_per_slate": float(s.mean()), "median_per_slate": float(s.median()),
        "max_per_slate": int(s.max()), "total": int(s.sum()),
    }


summary = {
    "study": "GB200-034 NCAAF B_nearlocks",
    "research_only": True,
    "universe_A_kalshi85_95_2026": {
        "n": int(len(cf)), "dates": int(cf["date"].nunique()), "games": int(cf["game_key"].nunique()),
        "date_min": str(cf["date"].min().date()), "date_max": str(cf["date"].max().date()),
        "hit": float(cf["hit"].mean()), "ask": float(cf["ask"].mean()), "bid": float(cf["bid"].mean()),
        "rows_ask_ge_097": int((cf["ask"] >= 0.97).sum()),
        "rows_ask_ge_095": int((cf["ask"] >= 0.95).sum()),
        "rows_bid_ge_094": int((cf["bid"] >= 0.94).sum()),
        "official_holdout_rows": holdout_main_n,
    },
    "universe_B_real_distinct_cfb_2026": {
        "n": int(len(rc)), "dates": int(rc["date"].nunique()),
        "date_min": str(rc["date"].min().date()), "date_max": str(rc["date"].max().date()),
        "hit": float(rc["hit"].mean()), "price": float(rc["ask"].mean()),
        "price_max": float(rc["ask"].max()),
        "rows_ask_ge_095": int((rc["ask"] >= 0.95).sum()),
        "rows_ask_ge_097": int((rc["ask"] >= 0.97).sum()),
        "official_holdout_rows": int((rc["is_holdout"] == 1).sum()),
    },
    "universe_C_historical_closing_ml_2023_2024": {
        "games": int(len(hg)), "by_season": hg["season"].value_counts().to_dict(),
        "fav_prob_max": float(hg["fav_prob"].max()),
        "games_fair_ge_095": int((hg["fav_prob"] >= 0.95).sum()),
        "games_fair_ge_097": int((hg["fav_prob"] >= 0.97).sum()),
        "games_fair_ge_098": int((hg["fav_prob"] >= 0.98).sum()),
        "games_fair_ge_099": int((hg["fav_prob"] >= 0.99).sum()),
        "near097_hit": float(near["hit"].mean()) if len(near) else None,
        "near097_price": float(near["fav_prob"].mean()) if len(near) else None,
        "near097_by_season": {
            str(s): {"n": int((near["season"] == s).sum()), "hit": float(near[near["season"] == s]["hit"].mean()) if (near["season"] == s).any() else None, "price": float(near[near["season"] == s]["fav_prob"].mean()) if (near["season"] == s).any() else None}
            for s in [2023, 2024]
        },
        "near097_per_date": near.groupby("game_date").size().describe().round(3).to_dict(),
    },
    "variant_counts": {
        "kalshi85_95_NCAAF_main": int(m_main),
        "kalshi_nonempty_atoms_plus_pairs": int(len(mask_dict)),
        "historical_thresholds": int(m_hist),
        "total_variants_logged": int(m_main + m_hist),
        "bh_q": BH_Q, "bonferroni_alpha": BONF_ALPHA,
        "main_bh_pass_edge": int(led["bh_pass_edge"].sum()),
        "main_bonf_pass_edge": int(led["bonf_pass_edge"].sum()),
        "main_bh_pass_hit97": int(led["bh_pass_hit97"].sum()),
        "main_discovery_pass": int(led["discovery_pass"].sum()),
    },
    "candidate_count": int(len(candidates)),
    "candidate_rules": candidates[[
        "rule", "n", "hits", "hit", "price", "mean_bid", "edge", "wilson_lo",
        "fold_edges", "folds_tested", "folds_same_sign", "q_edge", "p_bonf_edge",
        "bh_pass_edge", "bonf_pass_edge", "bh_pass_hit97", "verdict",
    ]].to_dict(orient="records"),
    "reference_rules": refs[[
        "rule", "n", "hits", "hit", "price", "mean_bid", "edge", "wilson_lo",
        "fold_edges", "folds_tested", "folds_same_sign", "q_edge", "p_bonf_edge",
        "bh_pass_edge", "bonf_pass_edge", "bh_pass_hit97", "verdict",
    ]].to_dict(orient="records"),
    "top_by_hit_n100": led[led["n"] >= 100].sort_values(["hit", "n"], ascending=[False, False])[[
        "rule", "n", "hit", "price", "mean_bid", "edge", "wilson_lo", "fold_edges", "verdict" if "verdict" in led else "tier",
    ]].head(10).to_dict(orient="records"),
    "top_by_edge_n100": led[led["n"] >= 100].sort_values(["edge", "n"], ascending=[False, False])[[
        "rule", "n", "hit", "price", "mean_bid", "edge", "wilson_lo", "fold_edges", "tier",
    ]].head(10).to_dict(orient="records"),
    "historical_ledger": hl.to_dict(orient="records"),
    "historical_bins": hist_bins,
    "slate_inventory": {
        "kalshi85_95_total_rows": inv_k["n"].sum(), "dates": len(inv_k),
        "ask_ge_94_per_slate": inv_summary(inv_k, "ask_ge_94"),
        "ask_eq_95_per_slate": inv_summary(inv_k, "ask_eq_95"),
        "bid_ge_94_per_slate": inv_summary(inv_k, "bid_ge_94"),
        "historical_near097_per_slate": inv_summary(inv_h, "n"),
    },
    "holdout_supplemental": supp_info,
    "holdout_official_main": {"n": holdout_main_n, "hits": holdout_main_hits, "note": "No NCAAF rows on/after 2026-12-28 in kalshi_legs_85_95 or real_distinct_legs."},
}
with open(os.path.join(OUT, "summary_gb200_034.json"), "w") as fh:
    json.dump(summary, fh, indent=2, default=str)

print("DONE main_n", len(cf), "variants", m_main, "candidates", len(candidates),
      "bh_pass_edge", int(led["bh_pass_edge"].sum()), "bonf_pass_edge", int(led["bonf_pass_edge"].sum()),
      "bh_pass_hit97", int(led["bh_pass_hit97"].sum()))
print("top_by_hit_n100:")
for x in summary["top_by_hit_n100"][:5]:
    print(x)
print("candidates:")
for x in summary["candidate_rules"]:
    print(x["rule"], x["n"], round(x["hit"], 4), round(x["price"], 4), round(x["edge"], 4), x["fold_edges"], x["verdict"])
print("historical:")
for x in summary["historical_ledger"]:
    print(x["rule"], x["n"], x["wins"], x["hit"], round(x["price"], 4) if x["price"] == x["price"] else None, x["verdict"])
print("supp holdout:", supp_info)
