#!/usr/bin/env python3
"""GB200-038-R2 refill2 (NCAAF F_submarkets) - NEW untested dimensions + red-team.
New dimensions vs prior R1/R2 ledgers: attendance (venue liquidity proxy),
alt-line distance (obscure/alt-line depth), rank structure (both/home/away ranked,
rank gap, top-10), home vs away leg orientation, service academies / independents,
fine quote-time extremes. Read-only inputs, lightweight local compute.
Writes compact CSV/JSON only.
"""
import os, json, math, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
PRIOR_R1 = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
PRIOR_R2 = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R2_ncaaf_F_subm_work")
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 5810 + 586  # R1+prior 5810 plus R2 586


def fold_of(dt):
    if dt <= "2026-10-17":
        return "F1"
    if dt <= "2026-11-07":
        return "F2"
    return "F3"


def norm_two_sided_p(z):
    return math.erfc(abs(z) / math.sqrt(2.0))


def wilson_lo(k, n, z=1.959963984540054):
    if n == 0:
        return np.nan
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (c - h) / d


def bh_q(pvals):
    p = np.array(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        prev = min(prev, p[idx] * m / rank)
        q[idx] = prev
    return np.minimum(q, 1.0)


def eval_mask(d, mask, name, family):
    s = d[mask]
    n = int(len(s))
    dates = int(s["date"].nunique()) if n else 0
    games = int(s["game_key"].nunique()) if n else 0
    row = {"family": family, "cell": name, "n": n, "dates": dates, "games": games}
    if n == 0:
        row.update({"hits": 0, "hit": np.nan, "ask": np.nan, "mid": np.nan,
                    "edge": np.nan, "edge_mid": np.nan, "p_cluster": 1.0,
                    "clusters": 0, "f1_n": 0, "f1_edge": np.nan, "f2_n": 0,
                    "f2_edge": np.nan, "f3_n": 0, "f3_edge": np.nan,
                    "folds_tested": 0, "folds_same": 0, "fold_ok": False,
                    "evaluable": False})
        return row
    x = s["hit"].values - s["ask"].values
    mean = float(x.mean())
    hit = float(s["hit"].mean())
    ask = float(s["ask"].mean())
    mid = float(s["mid"].mean())
    dfc = pd.DataFrame({"g": s["game_key"].values, "r": x - mean})
    agg = dfc.groupby("g")["r"].agg(["sum", "size"])
    G = int(len(agg))
    if G >= 2:
        var = (G / (G - 1.0)) * float((agg["sum"] ** 2).sum()) / (n * n)
        z = mean / math.sqrt(var) if var > 0 else np.nan
        p = norm_two_sided_p(z) if var > 0 else 1.0
    else:
        z, p = np.nan, 1.0
    row.update({"hits": int(s["hit"].sum()), "hit": hit, "ask": ask, "mid": mid,
                "edge": mean, "edge_mid": hit - mid,
                "wilson_lo": wilson_lo(int(s["hit"].sum()), n),
                "z_cluster": z, "p_cluster": p, "clusters": G})
    tested = 0
    same = 0
    for f in ("F1", "F2", "F3"):
        sf = s[s["fold"] == f]
        nf = int(len(sf))
        ef = float(sf["hit"].mean() - sf["ask"].mean()) if nf else np.nan
        row[f"{f.lower()}_n"] = nf
        row[f"{f.lower()}_edge"] = ef
        if nf >= 15:
            tested += 1
            if np.sign(ef) == np.sign(mean):
                same += 1
    row["folds_tested"] = tested
    row["folds_same"] = same
    row["fold_ok"] = bool(tested >= 2 and same == tested)
    row["evaluable"] = bool(n >= 100 and dates >= 10)
    return row


# ---------------------------------------------------------------- load & features
k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["dt"] = pd.to_datetime(d["date"])
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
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
mix_map = {"": "none", "S": "Spread_only", "T": "Total_only", "M": "ML_only",
           "ST": "Spread+Total", "SM": "Spread+ML", "TM": "Total+ML", "STM": "Spread+Total+ML"}
d["market_mix"] = mix.map(mix_map).fillna("none")

# schedule metadata
join = pd.read_csv(os.path.join(PRIOR_R1, "join_games_038.csv"))
join["game_id"] = join["game_id"].astype(str)
s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet"))
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["edt"] = s["start_utc"].dt.tz_convert("America/New_York")
s["edt_hour"] = s["edt"].dt.hour
meta = s[["game_id", "edt_hour", "week", "conference_game", "neutral_site", "home_division",
          "away_division", "home_conference", "away_conference", "home_rank", "away_rank",
          "fbs_game", "attendance", "home_abbreviation", "away_abbreviation"]].copy()
meta["game_id"] = meta["game_id"].astype(str)
j2 = join.merge(meta, on="game_id", how="left")
d = d.merge(j2[["date", "game", "edt_hour", "week", "conference_game", "neutral_site",
                "home_division", "away_division", "home_conference", "away_conference",
                "home_rank", "away_rank", "fbs_game", "attendance",
                "home_abbreviation", "away_abbreviation"]], on=["date", "game"], how="left")

P4 = {"SEC", "Big Ten", "Big 12", "ACC", "Pac-12"}
G5 = {"American Athletic", "Sun Belt", "Mid-American", "Mountain West", "Conference USA"}
def tier_of(div, conf):
    if pd.isna(div):
        return "unknown"
    if str(div).lower() != "fbs":
        return "nonFBS"
    c = str(conf)
    if c in P4:
        return "P4"
    if c in G5:
        return "G5"
    return "FBS_other"
d["home_tier"] = [tier_of(a, b) for a, b in zip(d["home_division"], d["home_conference"])]
d["away_tier"] = [tier_of(a, b) for a, b in zip(d["away_division"], d["away_conference"])]
def conf_tier_row(ht, at):
    if ht == "unknown" or at == "unknown":
        return "unknown"
    if ht == "nonFBS" and at == "nonFBS":
        return "nonFBS_both"
    if ht == "nonFBS" or at == "nonFBS":
        return "FBS_vs_nonFBS"
    if ht == "P4" and at == "P4":
        return "P4"
    if ht == "G5" and at == "G5":
        return "G5"
    if {ht, at} == {"P4", "G5"}:
        return "P4_vs_G5"
    if "P4" in (ht, at):
        return "P4_otherFBS"
    return "G5_otherFBS"
d["conf_tier"] = [conf_tier_row(a, b) for a, b in zip(d["home_tier"], d["away_tier"])]
d["conf_game_flag"] = d["conference_game"].map({True: "yes", False: "no"}).fillna("na")
d["neutral_flag"] = d["neutral_site"].map({True: "yes", False: "no"}).fillna("na")
wk = pd.to_numeric(d["week"], errors="coerce")
d["week_bin"] = np.select([wk <= 2, wk <= 4, wk <= 8, wk <= 13], ["w1-2", "w3-4", "w5-8", "w9-13"], default="na")
qt = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
d["timing3"] = np.select([qt <= 30, qt <= 60, qt <= 119], ["late_le30", "std_31_60", "early_61_119"], default="early_ge120")
d["width_fine"] = np.select([d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501, d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
                            ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001], right=False,
                       labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)", "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
gt_ = d["game_total"]
d["total_new"] = np.select([gt_ <= 40, gt_ <= 45, gt_ <= 50, gt_ <= 60, gt_ <= 65, gt_ <= 70, gt_ >= 71],
                           ["<=40", "41-45", "46-50", "51-60", "61-65", "66-70", ">=71"], default="na")
gs = d["game_spread"]
d["spread_new"] = np.select([gs <= 21, gs <= 27, gs <= 34, gs >= 35], ["<=21", "22-27", "28-34", ">=35"], default="na")
d["legs_game_new"] = np.select([d["legs_game"] <= 2, d["legs_game"] <= 4, d["legs_game"] <= 10, d["legs_game"] <= 20, d["legs_game"] >= 21],
                               ["1-2", "3-4", "5-10", "11-20", ">=21"], default="na")

# ---- NEW features (this refill pass) ----
att = pd.to_numeric(d["attendance"], errors="coerce")
d["attend_bin"] = np.select(
    [att.isna(), att <= 10000, att <= 25000, att <= 50000, att <= 80000],
    ["missing", "<=10k", "10-25k", "25-50k", "50-80k"], default=">80k")

ad = d["alt_dist"]
d["alt_bin"] = np.select(
    [ad <= 0.001, ad <= 2.001, ad <= 6.001, ad <= 14.001, ad <= 29.001],
    ["is_max_alt", "1-2", "3-6", "7-14", "15-29"], default=">=30")

hr_n = pd.to_numeric(d["home_rank"], errors="coerce")
ar_n = pd.to_numeric(d["away_rank"], errors="coerce")
d["rank_struct"] = np.select(
    [hr_n.notna() & ar_n.notna(), hr_n.notna() & ar_n.isna(), hr_n.isna() & ar_n.notna()],
    ["both_ranked", "home_ranked", "away_ranked"], default="none")
d["top10_any"] = np.where((hr_n <= 10) | (ar_n <= 10), "yes", "no")
gap = (hr_n - ar_n).abs()
d["rank_gap_bin"] = np.select([gap.isna(), gap <= 5, gap <= 15], ["na", "<=5", "6-15"], default=">15")

home_ab = d["home_abbreviation"].astype(str).str.upper()
away_ab = d["away_abbreviation"].astype(str).str.upper()
tok = d["team_tok"].astype(str).str.upper()
d["leg_home_away"] = np.select(
    [d["stat_family"] == "Total", tok == home_ab, tok == away_ab],
    ["Total", "home", "away"], default="unmatched")

SERVICE = {"ARMY", "NAVY", "AFA"}
INDEP = {"ND", "CONN", "UCONN", "UMASS", "ARMY", "NAVY"}
d["service_any"] = np.where(home_ab.isin(SERVICE) | away_ab.isin(SERVICE), "yes", "no")
d["indep_any"] = np.where(home_ab.isin(INDEP) | away_ab.isin(INDEP), "yes", "no")

d["qt_fine"] = np.select(
    [qt <= 15, qt < 30, qt == 30, qt <= 60, qt <= 120, qt <= 240],
    ["le15m", "16-29m", "30m", "31-60m", "61-120m", "121-240m"], default=">240m")

# obscure composite
d["obscure_lowatt"] = np.where(att.notna() & (att <= 10000), "yes",
                               np.where(att.isna(), "missing", "no"))
d["alt_vs_main"] = np.where(d["alt_dist"] <= 0.001, "max_alt", "below_max")

print("universe", len(d), "dates", d["date"].nunique(), "games", d["game_key"].nunique(), "holdout", len(hold))
print("attend_bin", d["attend_bin"].value_counts().to_dict())
print("alt_bin", d["alt_bin"].value_counts().to_dict())
print("rank_struct", d["rank_struct"].value_counts().to_dict())
print("leg_home_away", d["leg_home_away"].value_counts().to_dict())
print("service", d["service_any"].value_counts().to_dict(), "indep", d["indep_any"].value_counts().to_dict())
print("qt_fine", d["qt_fine"].value_counts().to_dict())

# ---------------------------------------------------------------- grids
prior_cells = set()
for f in [os.path.join(PRIOR_R1, "ledger_new_038_NCAAF.csv"), os.path.join(PRIOR_R2, "ledger_new_038R2_NCAAF.csv")]:
    prior_cells |= set(pd.read_csv(f)["cell"].astype(str))

variants = []
def add(name, mask, family="R2b_new_grid"):
    if name in prior_cells:
        return False
    ssub = d[mask]
    if len(ssub) < 100 or ssub["date"].nunique() < 10:
        return False
    variants.append((name, mask, family))
    return True

common = {
    "stat_family": [(c, d["stat_family"] == c) for c in sorted(d["stat_family"].unique())],
    "side": [(c, d["side"] == c) for c in sorted(d["side"].unique())],
    "conf_tier": [(c, d["conf_tier"] == c) for c in sorted(d["conf_tier"].unique())],
    "width_fine": [(c, d["width_fine"] == c) for c in sorted(d["width_fine"].unique())],
    "ask_band": [(c, d["ask_band"] == c) for c in sorted(d["ask_band"].unique())],
    "timing3": [(c, d["timing3"] == c) for c in sorted(d["timing3"].unique())],
}
new_dims = {
    "attend": [(c, d["attend_bin"] == c) for c in ["missing", "<=10k", "10-25k", "25-50k", "50-80k", ">80k"]],
    "alt": [(c, d["alt_bin"] == c) for c in ["is_max_alt", "1-2", "3-6", "7-14", "15-29", ">=30"]],
    "rank_struct": [(c, d["rank_struct"] == c) for c in ["both_ranked", "home_ranked", "away_ranked", "none"]],
    "rank_gap": [(c, d["rank_gap_bin"] == c) for c in ["na", "<=5", "6-15", ">15"]],
    "top10": [(c, d["top10_any"] == c) for c in ["yes", "no"]],
    "home_away": [(c, d["leg_home_away"] == c) for c in ["Total", "home", "away", "unmatched"]],
    "service": [(c, d["service_any"] == c) for c in ["yes", "no"]],
    "indep": [(c, d["indep_any"] == c) for c in ["yes", "no"]],
    "qt_fine": [(c, d["qt_fine"] == c) for c in ["le15m", "16-29m", "30m", "31-60m", "61-120m", "121-240m", ">240m"]],
}

for dim, items in new_dims.items():
    for lab, m in items:
        add(f"{dim}={lab}", m)

for dim, items in new_dims.items():
    for cdim, citems in common.items():
        for lab, m in items:
            for clab, cm in citems:
                add(f"{dim}={lab}|{cdim}={clab}", m & cm)

for a, b in [("attend", "alt"), ("attend", "rank_struct"), ("attend", "home_away"),
             ("attend", "service"), ("attend", "indep"), ("alt", "rank_struct"),
             ("alt", "home_away"), ("alt", "service"), ("alt", "qt_fine"),
             ("rank_struct", "home_away"), ("rank_gap", "top10"), ("qt_fine", "service")]:
    for lab, m in new_dims[a]:
        for clab, cm in new_dims[b]:
            add(f"{a}={lab}|{b}={clab}", m & cm)

# 3D focused on family/side and width
for dim in ["attend", "alt", "home_away", "rank_struct"]:
    for lab, m in new_dims[dim]:
        for clab, cm in common["stat_family"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|stat_family={clab}|side={slab}", m & cm & sm)
        for wlab, wm in common["width_fine"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|width_fine={wlab}|side={slab}", m & wm & sm)
        for alab, am in common["ask_band"]:
            for clab, cm in common["stat_family"]:
                add(f"{dim}={lab}|ask_band={alab}|stat_family={clab}", m & am & cm)

for lab, m in new_dims["service"]:
    for clab, cm in common["stat_family"]:
        for slab, sm in common["side"]:
            add(f"service={lab}|stat_family={clab}|side={slab}", m & cm & sm)
for lab, m in new_dims["qt_fine"]:
    for clab, cm in common["stat_family"]:
        for slab, sm in common["side"]:
            add(f"qt_fine={lab}|stat_family={clab}|side={slab}", m & cm & sm)

# Named hypotheses (obscure/low-liquidity/alt-line)
named = [
    ("R2b_H1_low_attendance_<=10k", d["attend_bin"] == "<=10k"),
    ("R2b_H1_low_attendance_Total", (d["attend_bin"] == "<=10k") & (d["stat_family"] == "Total")),
    ("R2b_H1_low_attendance_small_conf", (d["attend_bin"] == "<=10k") & d["conf_tier"].isin(["G5", "nonFBS_both"])),
    ("R2b_H1_missing_attendance", d["attend_bin"] == "missing"),
    ("R2b_H1_missing_attendance_nonFBS", (d["attend_bin"] == "missing") & (d["conf_tier"] == "nonFBS_both")),
    ("R2b_H2_max_alt_line_spread", (d["alt_bin"] == "is_max_alt") & (d["stat_family"] == "Spread")),
    ("R2b_H2_max_alt_line_Total", (d["alt_bin"] == "is_max_alt") & (d["stat_family"] == "Total")),
    ("R2b_H2_far_from_max_spread", (d["alt_bin"].isin(["15-29", ">=30"])) & (d["stat_family"] == "Spread")),
    ("R2b_H2_max_alt_side_yes", (d["alt_bin"] == "is_max_alt") & (d["side"] == "yes")),
    ("R2b_H2_max_alt_side_no", (d["alt_bin"] == "is_max_alt") & (d["side"] == "no")),
    ("R2b_H3_both_ranked", d["rank_struct"] == "both_ranked"),
    ("R2b_H3_both_ranked_yes", (d["rank_struct"] == "both_ranked") & (d["side"] == "yes")),
    ("R2b_H3_top10_any", d["top10_any"] == "yes"),
    ("R2b_H3_top10_Total", (d["top10_any"] == "yes") & (d["stat_family"] == "Total")),
    ("R2b_H4_away_leg", d["leg_home_away"] == "away"),
    ("R2b_H4_away_leg_side_yes", (d["leg_home_away"] == "away") & (d["side"] == "yes")),
    ("R2b_H4_home_leg_side_no", (d["leg_home_away"] == "home") & (d["side"] == "no")),
    ("R2b_H4_home_leg_Spread_yes", (d["leg_home_away"] == "home") & (d["stat_family"] == "Spread") & (d["side"] == "yes")),
    ("R2b_H5_service_academy", d["service_any"] == "yes"),
    ("R2b_H5_service_academy_Total", (d["service_any"] == "yes") & (d["stat_family"] == "Total")),
    ("R2b_H5_service_academy_Total_no", (d["service_any"] == "yes") & (d["stat_family"] == "Total") & (d["side"] == "no")),
    ("R2b_H5_independent", d["indep_any"] == "yes"),
    ("R2b_H6_very_late_le15m", d["qt_fine"] == "le15m"),
    ("R2b_H6_very_early_gt240m", d["qt_fine"] == ">240m"),
    ("R2b_H6_very_early_gt240m_side_no", (d["qt_fine"] == ">240m") & (d["side"] == "no")),
]
for nm, mk in named:
    add(nm, mk, family="R2b_named")

print("new variants generated:", len(variants))

# ---------------------------------------------------------------- red-team priors
def m_P4_yes_6670(d):
    return (d["conf_tier"] == "P4") & (d["side"] == "yes") & (d["total_new"] == "66-70")
def m_CUSA_6670(d):
    cn = "Conference USA"
    return ((d["home_conference"] == cn) | (d["away_conference"] == cn)) & (d["total_new"] == "66-70")
def m_033_spread814_no(d):
    return (d["game_spread"] >= 8) & (d["game_spread"] <= 14) & (d["side"] == "no")
def m_033_spread814_no_narrow2(d):
    return m_033_spread814_no(d) & (d["width"] <= 0.0201)
def m_R1_G5_no_total_2c(d):
    return (d["conf_tier"] == "G5") & (d["side"] == "no") & (d["stat_family"] == "Total") & (d["width_fine"] == "2c")
def m_R1_qt60_spread_yes_narrow(d):
    return (qt == 60) & (d["side"] == "yes") & (d["stat_family"] == "Spread") & (d["width_fine"] == "<=1c")
def m_AV_nonFBS_yes_total(d):
    return (d["conf_tier"] == "nonFBS_both") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_legs510_yes_total(d):
    return (d["legs_game_new"] == "5-10") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_gw_gt10_yes_total(d):
    gwm = d.groupby("game_key")["width"].transform("median")
    return (gwm > 0.10) & (d["side"] == "yes") & (d["stat_family"] == "Total")

prior_masks = {
    "PRIOR_R2_TOP_KEEP_(P4,side=yes,total66-70)": m_P4_yes_6670,
    "PRIOR_R2_KEEP_(CUSA,total66-70)": m_CUSA_6670,
    "PRIOR_033_KEEP_(spread8-14,side=no)": m_033_spread814_no,
    "PRIOR_033_KEEP_(spread8-14,no,narrow<=2c)": m_033_spread814_no_narrow2,
    "PRIOR_R1_KEEP_(G5,no,Total,2c)": m_R1_G5_no_total_2c,
    "PRIOR_R1_KEEP_(60m,Spread,yes,w<=1c)": m_R1_qt60_spread_yes_narrow,
    "PRIOR_AVOID_(nonFBS_both,side=yes,Total)": m_AV_nonFBS_yes_total,
    "PRIOR_AVOID_(legs5-10,side=yes,Total)": m_AV_legs510_yes_total,
    "PRIOR_AVOID_(game_width>10c,side=yes,Total)": m_AV_gw_gt10_yes_total,
}

def redteam_diag(d, base_mask, label):
    out = []
    s = d[base_mask]
    if len(s) == 0:
        return out
    base_edge = float(s["hit"].mean() - s["ask"].mean())
    out.append({"rule": label, "cut": "ALL", "n": int(len(s)), "dates": int(s["date"].nunique()),
                "games": int(s["game_key"].nunique()), "hit": float(s["hit"].mean()),
                "ask": float(s["ask"].mean()), "mid": float(s["mid"].mean()),
                "edge": base_edge, "edge_mid": float(s["hit"].mean() - s["mid"].mean()),
                "top_date_share": float(s["date"].value_counts(normalize=True).iloc[0]),
                "top_game_share": float(s["game_key"].value_counts(normalize=True).iloc[0]),
                "top_team_share": float(s["team_tok"].value_counts(normalize=True).iloc[0])})
    cuts = [
        ("attend_low_le25k", d["attend_bin"].isin(["<=10k", "10-25k"])),
        ("attend_missing", d["attend_bin"] == "missing"),
        ("attend_gt50k", d["attend_bin"].isin(["50-80k", ">80k"])),
        ("alt_is_max", d["alt_bin"] == "is_max_alt"),
        ("alt_far_ge7", d["alt_bin"].isin(["7-14", "15-29", ">=30"])),
        ("rank_both", d["rank_struct"] == "both_ranked"),
        ("rank_none", d["rank_struct"] == "none"),
        ("top10", d["top10_any"] == "yes"),
        ("home_leg", d["leg_home_away"] == "home"),
        ("away_leg", d["leg_home_away"] == "away"),
        ("service", d["service_any"] == "yes"),
        ("qt_le15m", d["qt_fine"] == "le15m"),
        ("qt_gt240m", d["qt_fine"] == ">240m"),
        ("weekday_Sat", d["dt"].dt.dayofweek == 5),
        ("weekday_nonSat", d["dt"].dt.dayofweek != 5),
        ("opening_4wk", d["date"] <= "2026-09-19"),
        ("conference_game", d["conf_game_flag"] == "yes"),
    ]
    for cut, mk in cuts:
        ss = s[mk.reindex(s.index).fillna(False)]
        if len(ss) < 10:
            continue
        row = eval_mask(d, base_mask & mk, f"{label}|{cut}", "redteam")
        row["rule"] = label
        row["cut"] = cut
        row["top_date_share"] = float(ss["date"].value_counts(normalize=True).iloc[0])
        row["top_game_share"] = float(ss["game_key"].value_counts(normalize=True).iloc[0])
        row["top_team_share"] = float(ss["team_tok"].value_counts(normalize=True).iloc[0])
        out.append(row)
    # leave-one-out
    lodo, loto, logo = [], [], []
    for dt in s["date"].unique():
        rest = s[s["date"] != dt]
        if len(rest) >= 30:
            lodo.append(float(rest["hit"].mean() - rest["ask"].mean()))
    for tm in s["team_tok"].unique():
        rest = s[s["team_tok"] != tm]
        if len(rest) >= 30:
            loto.append(float(rest["hit"].mean() - rest["ask"].mean()))
    for gm in s["game_key"].unique():
        rest = s[s["game_key"] != gm]
        if len(rest) >= 30:
            logo.append(float(rest["hit"].mean() - rest["ask"].mean()))
    out.append({"rule": label, "cut": "DIAG", "n": int(len(s)),
                "lodo_tested": len(lodo), "lodo_min": min(lodo) if lodo else None, "lodo_max": max(lodo) if lodo else None,
                "loto_tested": len(loto), "loto_min": min(loto) if loto else None, "loto_max": max(loto) if loto else None,
                "logo_tested": len(logo), "logo_min": min(logo) if logo else None, "logo_max": max(logo) if logo else None})
    return out

rt_rows = []
for lab, fn in prior_masks.items():
    bm = fn(d)
    rt_rows.extend(redteam_diag(d, bm, lab))
    r = eval_mask(d, bm, lab, "redteam")
    r["rule"] = lab
    r["cut"] = "ALL"
    rt_rows.append(r)
rt_df = pd.DataFrame(rt_rows)

# evaluate
rows = [eval_mask(d, mask, name, fam) for name, mask, fam in variants]
led = pd.DataFrame(rows)
rt_overall = rt_df[(rt_df["cut"] == "ALL") & (rt_df["evaluable"] == True)].copy()
rt_overall["cell"] = rt_overall["rule"]
led = pd.concat([led, rt_overall[[c for c in rt_overall.columns if c in led.columns or c in ("cell", "family", "rule", "cut")]]], ignore_index=True)
led = led.drop_duplicates(subset=["cell"]).reset_index(drop=True)

ev = led[led["evaluable"] == True].copy().reset_index(drop=True)
m_new = len(ev)
ev["q_bh_new"] = bh_q(ev["p_cluster"].values)
ev["bh_pass"] = ev["q_bh_new"] <= 0.10
ev["bonf_new_pass"] = ev["p_cluster"] <= 0.05 / max(m_new, 1)
ev["bonf_combined_pass"] = ev["p_cluster"] <= 0.05 / (m_new + PRIOR_NCAAF_VARIANTS)
ev["disc_pass"] = ev["bh_pass"] & ev["bonf_new_pass"] & ev["fold_ok"]
ev["tier"] = np.where(ev["edge"] >= 0, "KEEP", "AVOID")
ev["verdict"] = np.where(ev["disc_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
led = led.merge(ev[["cell", "q_bh_new", "bh_pass", "bonf_new_pass", "bonf_combined_pass", "disc_pass", "tier", "verdict"]], on="cell", how="left")

led.to_csv(os.path.join(OUT, "ledger_new_038R2b_NCAAF.csv"), index=False)
ev.to_csv(os.path.join(OUT, "ledger_new_038R2b_NCAAF_evaluable.csv"), index=False)
rt_df.to_csv(os.path.join(OUT, "redteam_038R2b_NCAAF.csv"), index=False)

keep_disc = ev[(ev["tier"] == "KEEP") & (ev["disc_pass"])].sort_values("edge", ascending=False)
if len(keep_disc):
    top = keep_disc.iloc[0].to_dict()
    sel = "max edge among new KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)"
else:
    kbh = ev[(ev["tier"] == "KEEP") & (ev["bh_pass"]) & (ev["fold_ok"])].sort_values("edge", ascending=False)
    if len(kbh):
        top = kbh.iloc[0].to_dict()
        sel = "no full discovery pass; frozen max edge KEEP passing BH+fold_ok"
    else:
        top = ev[ev["tier"] == "KEEP"].sort_values("edge", ascending=False).iloc[0].to_dict()
        sel = "fallback max edge KEEP"
frozen = {"selection_rule": sel, "selected_cell": top.get("cell"), "n": int(top.get("n", 0)),
          "hit": float(top.get("hit", np.nan)), "ask": float(top.get("ask", np.nan)),
          "edge": float(top.get("edge", np.nan)), "p_cluster": float(top.get("p_cluster", np.nan)),
          "q_bh_new": float(top.get("q_bh_new", np.nan)), "fold_ok": bool(top.get("fold_ok", False)),
          "disc_pass": bool(top.get("disc_pass", False))}
with open(os.path.join(OUT, "frozen_rule_038R2b.json"), "w") as f:
    json.dump(frozen, f, indent=2, default=str)

# holdout (official + supplemental export)
supp_path = os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv")
holdout_supp = {"official_kalshi_rows_ge_2026_12_28": int(len(hold))}
if os.path.exists(supp_path):
    supp = pd.read_csv(supp_path)
    sn = supp[supp["sport"].astype(str).str.lower() == "ncaaf"].copy()
    sn["dt_et"] = pd.to_datetime(sn["time_placed_utc"], utc=True).dt.tz_convert("America/New_York")
    sn["slate_date_et"] = sn["dt_et"].dt.date.astype(str)
    hold_supp = sn[sn["slate_date_et"] >= HOLDOUT_DATE].copy()
    settled = hold_supp[hold_supp["leg_result"].isin(["hit", "miss"])].copy()
    holdout_supp = {
        "official_kalshi_rows_ge_2026_12_28": int(len(hold)),
        "supp_rows_ge_2026_12_28_ET": int(len(hold_supp)),
        "supp_dates": sorted(hold_supp["slate_date_et"].unique().tolist()),
        "supp_games": sorted(hold_supp.get("game", pd.Series()).astype(str).unique().tolist())
        if "game" in hold_supp.columns else [],
        "supp_settled_rows": int(len(settled)),
        "supp_settled_hit": float(settled["leg_result"].eq("hit").mean()) if len(settled) else None,
        "frozen_rule_evaluable_rows": 0,
        "note": "Discovery extract has 0 NCAAF rows >=2026-12-28; supplemental settled holdout lacks game-conference/total-max/bid-ask/attendance/alt-line fields needed by frozen & new rules.",
    }
with open(os.path.join(OUT, "holdout_score_038R2b.json"), "w") as f:
    json.dump(holdout_supp, f, indent=2, default=str)

def top_table(df, tier, n):
    cols = ["cell", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid",
            "p_cluster", "q_bh_new", "folds_same", "folds_tested", "fold_ok", "disc_pass"]
    return df[df["tier"] == tier].sort_values("edge", ascending=False).head(n)[cols].to_dict(orient="records")

summary = {
    "universe_n": int(len(d)), "dates": int(d["date"].nunique()), "games": int(d["game_key"].nunique()),
    "date_min": d["date"].min(), "date_max": d["date"].max(),
    "baseline_hit": float(d["hit"].mean()), "baseline_ask": float(d["ask"].mean()),
    "baseline_mid": float(d["mid"].mean()),
    "holdout_official_n": int(len(hold)),
    "n_variants_tested": int(m_new), "n_evaluable": int(m_new),
    "n_new_grid_named": int(len(variants)), "n_redteam_overall": int(len(rt_overall)),
    "bh_pass": int(ev["bh_pass"].sum()), "bonf_new_pass": int(ev["bonf_new_pass"].sum()),
    "bonf_combined_pass": int(ev["bonf_combined_pass"].sum()), "fold_ok": int(ev["fold_ok"].sum()),
    "disc_pass": int(ev["disc_pass"].sum()),
    "disc_pass_keep": int((ev["disc_pass"] & (ev["tier"] == "KEEP")).sum()),
    "disc_pass_avoid": int((ev["disc_pass"] & (ev["tier"] == "AVOID")).sum()),
    "verdict_counts": ev["verdict"].value_counts().to_dict(),
    "prior_ncaaf_variants_considered": PRIOR_NCAAF_VARIANTS,
    "top_keep": top_table(ev, "KEEP", 20), "top_avoid": top_table(ev, "AVOID", 20),
    "frozen_rule": frozen, "holdout_supplemental": holdout_supp,
}
with open(os.path.join(OUT, "summary_038R2b.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

print("=== SUMMARY ===")
print(json.dumps({kk: vv for kk, vv in summary.items() if kk not in ("top_keep", "top_avoid")}, indent=1, default=str))
print("--- top KEEP ---")
print(pd.DataFrame(summary["top_keep"])[["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- top AVOID ---")
print(pd.DataFrame(summary["top_avoid"])[["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- redteam ALL rows ---")
print(rt_df[rt_df["cut"] == "ALL"][["rule", "n", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster", "folds_same", "folds_tested"]].to_string(index=False))
print("--- redteam DIAG rows ---")
print(rt_df[rt_df["cut"] == "DIAG"][["rule", "n", "lodo_tested", "lodo_min", "lodo_max", "loto_tested", "loto_min", "loto_max", "logo_tested", "logo_min", "logo_max"]].to_string(index=False))
