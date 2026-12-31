#!/usr/bin/env python3
"""GB200-038-R2 (NCAAF F_submarkets) - NEW sub-market variants + red-team of 038-R1/prior candidates.
Read-only inputs. Lightweight local compute. Writes compact ledgers/JSONs only.
"""
import os, json, math, hashlib, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
PRIOR_WORK = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 5810  # 033(336+804+1842)+034(349)+035(803)+036(86)+037(528)+038R1(1062)


def fold_of(d):
    if d <= "2026-10-17":
        return "F1"
    if d <= "2026-11-07":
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
    # cluster-robust SE on clusters = game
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
d["cluster"] = d["date"] + "|" + d["game"].astype(str)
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

# schedule metadata via prior join (read-only)
join = pd.read_csv(os.path.join(PRIOR_WORK, "join_games_038.csv"))
join["game_id"] = join["game_id"].astype(str)
s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet"))
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["edt"] = s["start_utc"].dt.tz_convert("America/New_York")
s["edt_hour"] = s["edt"].dt.hour
meta = s[["game_id", "edt_hour", "week", "conference_game", "neutral_site", "home_division", "away_division", "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game"]].copy()
meta["game_id"] = meta["game_id"].astype(str)
j2 = join.merge(meta, on="game_id", how="left")
d = d.merge(j2[["date", "game", "edt_hour", "week", "conference_game", "neutral_site",
                 "home_division", "away_division", "home_conference", "away_conference",
                 "home_rank", "away_rank", "fbs_game"]], on=["date", "game"], how="left")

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
d["ranked_any"] = np.where(d["home_rank"].notna() | d["away_rank"].notna(), "ranked", "unranked")
wk = pd.to_numeric(d["week"], errors="coerce")
d["week_bin"] = np.select([wk <= 2, wk <= 4, wk <= 8, wk <= 13], ["w1-2", "w3-4", "w5-8", "w9-13"], default="na")
hr = pd.to_numeric(d["edt_hour"], errors="coerce")
d["kickoff_win"] = np.select([hr < 12, hr < 15, hr < 18, hr < 21], ["morning", "early_aft", "late_aft", "evening"], default="late_night")
gs = d["game_spread"]
d["spread_new"] = np.select([gs <= 21, gs <= 27, gs <= 34, gs >= 35], ["<=21", "22-27", "28-34", ">=35"], default="na")
gt_ = d["game_total"]
d["total_new"] = np.select([gt_ <= 40, gt_ <= 45, gt_ <= 50, gt_ <= 60, gt_ <= 65, gt_ <= 70, gt_ >= 71],
                           ["<=40", "41-45", "46-50", "51-60", "61-65", "66-70", ">=71"], default="na")
d["legs_game_new"] = np.select([d["legs_game"] <= 2, d["legs_game"] <= 4, d["legs_game"] <= 10, d["legs_game"] <= 20, d["legs_game"] >= 21],
                               ["1-2", "3-4", "5-10", "11-20", ">=21"], default="na")
d["spread_lines_bin"] = np.select([d["n_spread_lines"] <= 0, d["n_spread_lines"] == 1, d["n_spread_lines"] <= 3, d["n_spread_lines"] >= 4], ["none", "1", "2-3", ">=4"], default="na")
d["total_lines_bin"] = np.select([d["n_total_lines"] <= 0, d["n_total_lines"] == 1, d["n_total_lines"] <= 3, d["n_total_lines"] >= 4], ["none", "1", "2-3", ">=4"], default="na")
qt = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
d["early_flag"] = np.where(qt >= 180, "early>=180m", np.where(qt <= 30, "late<=30m", "mid"))
d["timing3"] = np.select([qt <= 30, qt <= 60, qt <= 119], ["late_le30", "std_31_60", "early_61_119"], default="early_ge120")
d["width_fine"] = np.select([d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501, d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
                            ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001], right=False,
                       labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)", "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
d["bid_bin"] = pd.cut(d["bid"], bins=[-0.001, 0.50, 0.70, 0.85, 1.0], right=True,
                      labels=["<0.50", "0.50-0.70", "0.70-0.85", ">=0.85"]).astype(str)
d["dow"] = d["dt"].dt.dayofweek

# ---- NEW features ----
d["weekday_grp"] = np.select(
    [d["dow"].isin([1, 2]), d["dow"] == 3, d["dow"] == 4, d["dow"] == 5, d["dow"] == 6],
    ["midweek_TueWed", "Thu", "Fri", "Sat", "Sun"], default="Mon")
d["game_width_med"] = d.groupby("game_key")["width"].transform("median")
d["gw_bin"] = np.select(
    [d["game_width_med"] <= 0.02, d["game_width_med"] <= 0.05, d["game_width_med"] <= 0.10, d["game_width_med"] > 0.10],
    ["gw_le2c", "gw_2_5c", "gw_5_10c", "gw_gt10c"], default="na")
d["leg_wider_than_gw"] = d["width"] > (d["game_width_med"] + 0.011)
d["spread_key_number"] = (d["stat_family"] == "Spread") & d["leg_line"].isin([3, 7, 10, 14])
d["opening_4wk"] = d["date"] <= "2026-09-19"
for nm, cn in [("MAC", "Mid-American"), ("SunBelt", "Sun Belt"), ("CUSA", "Conference USA"),
               ("MWC", "Mountain West"), ("AAC", "American Athletic")]:
    d[f"conf_{nm}"] = (d["home_conference"] == cn) | (d["away_conference"] == cn)
d["both_G5_same"] = (d["home_tier"] == "G5") & (d["away_tier"] == "G5") & (d["home_conference"] == d["away_conference"])
d["both_P4_same"] = (d["home_tier"] == "P4") & (d["away_tier"] == "P4") & (d["home_conference"] == d["away_conference"])

print("universe", len(d), "dates", d["date"].nunique(), "games", d["game_key"].nunique(), "holdout", len(hold))
print("weekday", d["weekday_grp"].value_counts().to_dict())
print("gw_bin", d["gw_bin"].value_counts().to_dict())
print("conf_focus", {k: int(v) for k, v in [("MAC", d["conf_MAC"].sum()), ("SunBelt", d["conf_SunBelt"].sum()), ("CUSA", d["conf_CUSA"].sum()), ("MWC", d["conf_MWC"].sum()), ("AAC", d["conf_AAC"].sum())]})
print("spread_key_number rows", int(d["spread_key_number"].sum()), "opening_4wk", int(d["opening_4wk"].sum()))

# ---------------------------------------------------------------- variant grid
prior_ledger = pd.read_csv(os.path.join(PRIOR_WORK, "ledger_new_038_NCAAF.csv"))
prior_cells = set(prior_ledger["cell"].astype(str))

new_dims = {
    "weekday": [("midweek_TueWed", d["weekday_grp"] == "midweek_TueWed"), ("Thu", d["weekday_grp"] == "Thu"),
                ("Fri", d["weekday_grp"] == "Fri"), ("Sat", d["weekday_grp"] == "Sat")],
    "gw": [("gw_le2c", d["gw_bin"] == "gw_le2c"), ("gw_2_5c", d["gw_bin"] == "gw_2_5c"),
           ("gw_5_10c", d["gw_bin"] == "gw_5_10c"), ("gw_gt10c", d["gw_bin"] == "gw_gt10c"),
           ("leg_wider_than_gw", d["leg_wider_than_gw"])],
    "conf": [("MAC", d["conf_MAC"]), ("SunBelt", d["conf_SunBelt"]), ("CUSA", d["conf_CUSA"]),
             ("MWC", d["conf_MWC"]), ("AAC", d["conf_AAC"]),
             ("G5_same_conf", d["both_G5_same"]), ("P4_same_conf", d["both_P4_same"])],
    "spread_key": [("key_number", d["spread_key_number"])],
    "opening": [("opening_4wk", d["opening_4wk"])],
}
common = {
    "stat_family": [("Spread", d["stat_family"] == "Spread"), ("Total", d["stat_family"] == "Total"), ("ML", d["stat_family"] == "ML")],
    "side": [("no", d["side"] == "no"), ("yes", d["side"] == "yes")],
    "width_fine": [("<=1c", d["width_fine"] == "<=1c"), ("2c", d["width_fine"] == "2c"), ("3-5c", d["width_fine"] == "3-5c"),
                   ("6-10c", d["width_fine"] == "6-10c"), ("11-25c", d["width_fine"] == "11-25c"), (">25c", d["width_fine"] == ">25c")],
    "ask_band": [("85-87", d["ask_band"] == "[0.85,0.87)"), ("87-89", d["ask_band"] == "[0.87,0.89)"),
                 ("89-91", d["ask_band"] == "[0.89,0.91)"), ("91-93", d["ask_band"] == "[0.91,0.93)"),
                 ("93-95", d["ask_band"] == "[0.93,0.95]")],
    "conf_tier": [("nonFBS_both", d["conf_tier"] == "nonFBS_both"), ("P4", d["conf_tier"] == "P4"),
                  ("G5", d["conf_tier"] == "G5"), ("FBS_vs_nonFBS", d["conf_tier"] == "FBS_vs_nonFBS"),
                  ("P4_vs_G5", d["conf_tier"] == "P4_vs_G5")],
    "timing3": [("late_le30", d["timing3"] == "late_le30"), ("std_31_60", d["timing3"] == "std_31_60"),
                ("early_61_119", d["timing3"] == "early_61_119"), ("early_ge120", d["timing3"] == "early_ge120")],
    "market_mix": [("Spread+Total", d["market_mix"] == "Spread+Total"), ("Spread+Total+ML", d["market_mix"] == "Spread+Total+ML"),
                   ("Total_only", d["market_mix"] == "Total_only")],
    "week_bin": [("w1-4", d["week_bin"].isin(["w1-2", "w3-4"])), ("w5-8", d["week_bin"] == "w5-8"), ("w9-13", d["week_bin"] == "w9-13")],
    "spread_new": [("<=21", d["spread_new"] == "<=21"), ("22-27", d["spread_new"] == "22-27"), ("28-34", d["spread_new"] == "28-34"), (">=35", d["spread_new"] == ">=35")],
    "total_new": [("<=50", d["total_new"].isin(["<=40", "41-45", "46-50"])), ("51-60", d["total_new"] == "51-60"),
                  ("61-65", d["total_new"] == "61-65"), ("66-70", d["total_new"] == "66-70"), (">=71", d["total_new"] == ">=71")],
    "legs_game_new": [("1-4", d["legs_game_new"].isin(["1-2", "3-4"])), ("5-10", d["legs_game_new"] == "5-10"),
                      ("11-20", d["legs_game_new"] == "11-20"), (">=21", d["legs_game_new"] == ">=21")],
    "neutral": [("no", d["neutral_flag"] == "no"), ("yes", d["neutral_flag"] == "yes")],
    "ranked": [("ranked", d["ranked_any"] == "ranked"), ("unranked", d["ranked_any"] == "unranked")],
}

variants = []
seen = set()
def add(name, mask, family="R2_new_grid"):
    key = hashlib.md5(mask.values.tobytes()).hexdigest()
    if key in seen or name in prior_cells:
        return False
    seen.add(key)
    ssub = d[mask]
    if len(ssub) < 100 or ssub["date"].nunique() < 10:
        return False
    variants.append((name, mask, family))
    return True

# 1D new slices
for dim, items in new_dims.items():
    for lab, m in items:
        add(f"{dim}={lab}", m)

# 2D: new x common and new x new (selected)
for dim, items in new_dims.items():
    for cdim, citems in common.items():
        if dim == "spread_key" and cdim == "stat_family":
            continue
        if dim == "conf" and cdim in ("conf_tier", "spread_new", "total_new"):
            pass
        for lab, m in items:
            for clab, cm in citems:
                add(f"{dim}={lab}|{cdim}={clab}", m & cm)
for a, b in [("weekday", "gw"), ("weekday", "conf"), ("weekday", "spread_key"), ("weekday", "opening"),
             ("gw", "conf"), ("gw", "spread_key"), ("gw", "opening"), ("conf", "spread_key"),
             ("conf", "opening"), ("spread_key", "opening")]:
    for lab, m in new_dims[a]:
        for clab, cm in new_dims[b]:
            add(f"{a}={lab}|{b}={clab}", m & cm)

# 3D focused
for dim in ["weekday", "gw", "conf"]:
    for lab, m in new_dims[dim]:
        if dim == "conf" and lab in ("G5_same_conf", "P4_same_conf"):
            continue
        for clab, cm in common["stat_family"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|stat_family={clab}|side={slab}", m & cm & sm)
        for wlab, wm in common["width_fine"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|width_fine={wlab}|side={slab}", m & wm & sm)
        for alab, am in common["ask_band"]:
            for clab, cm in common["stat_family"]:
                add(f"{dim}={lab}|ask_band={alab}|stat_family={clab}", m & am & cm)
for lab, m in new_dims["spread_key"]:
    for clab, cm in common["side"]:
        for tlab, tm in common["timing3"]:
            add(f"spread_key={lab}|side={clab}|timing3={tlab}", m & cm & tm)
        for wlab, wm in common["width_fine"]:
            add(f"spread_key={lab}|side={clab}|width_fine={wlab}", m & cm & wm)

# Named hypotheses
named = [
    ("F2_H1_midweek_TueWed_Total", (d["weekday_grp"] == "midweek_TueWed") & (d["stat_family"] == "Total")),
    ("F2_H1_midweek_TueWed_side_yes", (d["weekday_grp"] == "midweek_TueWed") & (d["side"] == "yes")),
    ("F2_H1_midweek_TueWed_wide_gt5c", (d["weekday_grp"] == "midweek_TueWed") & (d["width"] > 0.05)),
    ("F2_H1_MAC_midweek", d["conf_MAC"] & (d["weekday_grp"] == "midweek_TueWed")),
    ("F2_H1_MAC_all", d["conf_MAC"]),
    ("F2_H1_G5_same_conf_midweek", d["both_G5_same"] & (d["weekday_grp"] == "midweek_TueWed")),
    ("F2_H2_gw_gt10c", d["gw_bin"] == "gw_gt10c"),
    ("F2_H2_gw_gt10c_side_yes", (d["gw_bin"] == "gw_gt10c") & (d["side"] == "yes")),
    ("F2_H2_gw_gt10c_Total", (d["gw_bin"] == "gw_gt10c") & (d["stat_family"] == "Total")),
    ("F2_H2_gw_le2c", d["gw_bin"] == "gw_le2c"),
    ("F2_H2_gw_le2c_side_no", (d["gw_bin"] == "gw_le2c") & (d["side"] == "no")),
    ("F2_H2_leg_wider_than_gw", d["leg_wider_than_gw"]),
    ("F2_H2_leg_wider_than_gw_side_yes", d["leg_wider_than_gw"] & (d["side"] == "yes")),
    ("F2_H3_nonFBS_both_weekday_Sat", (d["conf_tier"] == "nonFBS_both") & (d["weekday_grp"] == "Sat")),
    ("F2_H3_nonFBS_both_weekday_midweek", (d["conf_tier"] == "nonFBS_both") & (d["weekday_grp"] == "midweek_TueWed")),
    ("F2_H3_nonFBS_both_gw_le2c", (d["conf_tier"] == "nonFBS_both") & (d["gw_bin"] == "gw_le2c")),
    ("F2_H3_nonFBS_both_gw_gt2c", (d["conf_tier"] == "nonFBS_both") & (d["gw_bin"] != "gw_le2c")),
    ("F2_H4_spread_key_number", d["spread_key_number"]),
    ("F2_H4_spread_key_number_side_no", d["spread_key_number"] & (d["side"] == "no")),
    ("F2_H4_spread_key_number_60m", d["spread_key_number"] & (qt == 60)),
    ("F2_H4_spread_key_number_narrow", d["spread_key_number"] & (d["width"] <= 0.02)),
    ("F2_H5_opening_4wk_side_yes", d["opening_4wk"] & (d["side"] == "yes")),
    ("F2_H5_opening_4wk_nonFBS_both", d["opening_4wk"] & (d["conf_tier"] == "nonFBS_both")),
    ("F2_H5_opening_4wk_P4", d["opening_4wk"] & (d["conf_tier"] == "P4")),
    ("F2_H6_MAC_60m_narrow", d["conf_MAC"] & (qt == 60) & (d["width"] <= 0.02)),
]
for nm, mk in named:
    add(nm, mk, family="R2_named")

print("new variants generated:", len(variants))

# ---------------------------------------------------------------- red-team priors
def m_R2KEEP1(d):
    # conf_tier=P4 | side=yes | total_new=66-70 (038-R1 top KEEP)
    return (d["conf_tier"] == "P4") & (d["side"] == "yes") & (d["total_new"] == "66-70")
def m_033_spread814_no(d):
    return (d["game_spread"] >= 8) & (d["game_spread"] <= 14) & (d["side"] == "no")
def m_033_spread814_no_narrow2(d):
    return m_033_spread814_no(d) & (d["width"] <= 0.0201)
def m_R1_G5_no_total_2c(d):
    return (d["conf_tier"] == "G5") & (d["side"] == "no") & (d["stat_family"] == "Total") & (d["width_fine"] == "2c")
def m_R1_qt60_spread_yes_narrow(d):
    return (qt == 60) & (d["side"] == "yes") & (d["stat_family"] == "Spread") & (d["width_fine"] == "<=1c")
def m_AV_nonFBS(d):
    return d["conf_tier"] == "nonFBS_both"
def m_AV_nonFBS_wide(d):
    return (d["conf_tier"] == "nonFBS_both") & (d["width"] > 0.05)
def m_AV_nonFBS_yes_total(d):
    return (d["conf_tier"] == "nonFBS_both") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_legs510_yes_total(d):
    return (d["legs_game_new"] == "5-10") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_tick_tickers(d):
    return (d["tickers_game"] >= 5) & (d["tickers_game"] <= 10) if "tickers_game" in d else ((d["legs_game"] >= 5) & (d["legs_game"] <= 10))
d["tickers_game"] = d.groupby("game_key")["kalshi_ticker"].transform("nunique")

prior_masks = {
    "PRIOR_R1_TOP_KEEP_(P4,side=yes,total66-70)": m_R2KEEP1,
    "PRIOR_033_KEEP_(spread8-14,side=no)": m_033_spread814_no,
    "PRIOR_033_KEEP_(spread8-14,no,narrow<=2c)": m_033_spread814_no_narrow2,
    "PRIOR_038R1_KEEP_(G5,no,Total,2c)": m_R1_G5_no_total_2c,
    "PRIOR_038R1_KEEP_(60m,Spread,yes,w<=1c)": m_R1_qt60_spread_yes_narrow,
    "PRIOR_038R1_AVOID_nonFBS_both": m_AV_nonFBS,
    "PRIOR_038R1_AVOID_nonFBS_both_wide>5c": m_AV_nonFBS_wide,
    "PRIOR_038R1_AVOID_nonFBS_yes_Total": m_AV_nonFBS_yes_total,
    "PRIOR_038R1_AVOID_legs5-10_yes_Total": m_AV_legs510_yes_total,
    "PRIOR_033_AVOID_tickers_game5-10": m_AV_tick_tickers,
}

# deep diagnostics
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
        ("weekday_Sat", d["weekday_grp"] == "Sat"),
        ("weekday_nonSat", d["weekday_grp"] != "Sat"),
        ("weekday_midweek", d["weekday_grp"] == "midweek_TueWed"),
        ("gw_le2c", d["gw_bin"] == "gw_le2c"),
        ("gw_gt2c", d["gw_bin"] != "gw_le2c"),
        ("gw_gt10c", d["gw_bin"] == "gw_gt10c"),
        ("timing_early_ge120", d["timing3"] == "early_ge120"),
        ("timing_std_31_60", d["timing3"] == "std_31_60"),
        ("width_le2c", d["width"] <= 0.0201),
        ("width_gt5c", d["width"] > 0.05),
        ("ask_85_89", d["ask"] < 0.90),
        ("ask_90plus", d["ask"] >= 0.90),
        ("opening4wk", d["opening_4wk"]),
        ("not_opening4wk", ~d["opening_4wk"]),
        ("conf_P4", d["conf_tier"] == "P4"),
        ("conf_G5", d["conf_tier"] == "G5"),
        ("conf_nonFBS_both", d["conf_tier"] == "nonFBS_both"),
        ("conference_game", d["conf_game_flag"] == "yes"),
        ("neutral", d["neutral_flag"] == "yes"),
        ("spread_key_number", d["spread_key_number"]),
        ("legs_game_5_10", d["legs_game_new"] == "5-10"),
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
    # leave-one-out diagnostics
    lodo = []
    for dt in s["date"].unique():
        rest = s[s["date"] != dt]
        if len(rest) >= 30:
            lodo.append(float(rest["hit"].mean() - rest["ask"].mean()))
    loto = []
    for tm in s["team_tok"].unique():
        rest = s[s["team_tok"] != tm]
        if len(rest) >= 30:
            loto.append(float(rest["hit"].mean() - rest["ask"].mean()))
    logo = []
    for gm in s["game_key"].unique():
        rest = s[s["game_key"] != gm]
        if len(rest) >= 30:
            logo.append(float(rest["hit"].mean() - rest["ask"].mean()))
    out.append({"rule": label, "cut": "DIAG",
                "n": int(len(s)),
                "lodo_tested": len(lodo), "lodo_min": min(lodo) if lodo else None, "lodo_max": max(lodo) if lodo else None,
                "loto_tested": len(loto), "loto_min": min(loto) if loto else None, "loto_max": max(loto) if loto else None,
                "logo_tested": len(logo), "logo_min": min(logo) if logo else None, "logo_max": max(logo) if logo else None})
    return out

rt_rows = []
for lab, fn in prior_masks.items():
    bm = fn(d)
    rt_rows.extend(redteam_diag(d, bm, lab))
    # also overall eval row
    r = eval_mask(d, bm, lab, "redteam")
    r["rule"] = lab
    r["cut"] = "ALL"
    rt_rows.append(r)

rt_df = pd.DataFrame(rt_rows)

# ---------------------------------------------------------------- evaluate new variants
rows = [eval_mask(d, mask, name, fam) for name, mask, fam in variants]
led = pd.DataFrame(rows)

# combine redteam overall rows into ledger for multiplicity (unique cells)
rt_overall = rt_df[(rt_df["cut"] == "ALL") & (rt_df["evaluable"] == True)].copy()
rt_overall["cell"] = rt_overall["rule"]
led = pd.concat([led, rt_overall[[c for c in rt_overall.columns if c in led.columns or c in ("cell", "family", "rule", "cut")]]], ignore_index=True)
led = led.drop_duplicates(subset=["cell"]).reset_index(drop=True)

# multiple testing on evaluable candidates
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

led.to_csv(os.path.join(OUT, "ledger_new_038R2_NCAAF.csv"), index=False)
ev.to_csv(os.path.join(OUT, "ledger_new_038R2_NCAAF_evaluable.csv"), index=False)
rt_df.to_csv(os.path.join(OUT, "redteam_038R2_NCAAF.csv"), index=False)

# frozen rule selection from discovery (new variants + redteam overall kept in ev)
keep_disc = ev[(ev["tier"] == "KEEP") & (ev["disc_pass"])].sort_values("edge", ascending=False)
if len(keep_disc):
    top = keep_disc.iloc[0].to_dict()
    sel = "max edge among new KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)"
else:
    kbh = ev[(ev["tier"] == "KEEP") & (ev["bh_pass"]) & (ev["fold_ok"])].sort_values("edge", ascending=False)
    if len(kbh):
        top = kbh.iloc[0].to_dict()
        sel = "no full discovery pass; frozen max edge KEEP passing BH+fold_ok (not multiplicity-confirmed)"
    else:
        top = ev[ev["tier"] == "KEEP"].sort_values("edge", ascending=False).iloc[0].to_dict()
        sel = "fallback max edge KEEP"
frozen = {"selection_rule": sel, "selected_cell": top.get("cell"), "n": int(top.get("n", 0)),
          "hit": float(top.get("hit", np.nan)), "ask": float(top.get("ask", np.nan)),
          "edge": float(top.get("edge", np.nan)), "p_cluster": float(top.get("p_cluster", np.nan)),
          "q_bh_new": float(top.get("q_bh_new", np.nan)), "fold_ok": bool(top.get("fold_ok", False)),
          "disc_pass": bool(top.get("disc_pass", False))}
with open(os.path.join(OUT, "frozen_rule_038R2.json"), "w") as f:
    json.dump(frozen, f, indent=2, default=str)

# extra diagnostics + overlap for new top KEEP cells
name_to_mask = {nm: mk for nm, mk, fam in variants}
new_diag_rows = []
for nm in ["conf=CUSA|total_new=66-70", "weekday=Sat|conf=CUSA"]:
    if nm in name_to_mask:
        new_diag_rows.extend(redteam_diag(d, name_to_mask[nm], "NEW_" + nm))
if new_diag_rows:
    rt_df = pd.concat([rt_df, pd.DataFrame(new_diag_rows)], ignore_index=True)
    rt_df.to_csv(os.path.join(OUT, "redteam_038R2_NCAAF.csv"), index=False)
# overlap of new frozen cell with prior top KEEP
if "conf=CUSA|total_new=66-70" in name_to_mask:
    m_c = name_to_mask["conf=CUSA|total_new=66-70"]
    m_p = m_R2KEEP1(d)
    new_overlap = {
        "cusa_cell_n": int(m_c.sum()),
        "overlap_with_P4_yes_66_70": int((m_c & m_p).sum()),
        "cusa_dates": int(d.loc[m_c, "date"].nunique()),
        "cusa_games": int(d.loc[m_c, "game_key"].nunique()),
        "cusa_teams": d.loc[m_c, "team_tok"].value_counts().head(10).to_dict(),
        "cusa_game_counts": d.loc[m_c, "game_key"].value_counts().head(15).to_dict(),
    }
    with open(os.path.join(OUT, "new_top_diag_038R2.json"), "w") as f:
        json.dump(new_overlap, f, indent=2, default=str)

# holdout scoring (official + supplemental export)
supp = pd.read_csv(os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv"))
sn = supp[supp["sport"].astype(str).str.lower() == "ncaaf"].copy()
sn["dt_et"] = pd.to_datetime(sn["time_placed_utc"], utc=True).dt.tz_convert("America/New_York")
sn["slate_date_et"] = sn["dt_et"].dt.date.astype(str)
hold_supp = sn[sn["slate_date_et"] >= HOLDOUT_DATE].copy()
settled = hold_supp[hold_supp["leg_result"].isin(["hit", "miss"])].copy()
holdout_supp = {
    "official_kalshi_rows_ge_2026_12_28": int(len(hold)),
    "supp_rows_ge_2026_12_28_ET": int(len(hold_supp)),
    "supp_dates": sorted(hold_supp["slate_date_et"].unique().tolist()),
    "supp_games": sorted(hold_supp["game_or_event"].dropna().unique().tolist()),
    "supp_settled_rows": int(len(settled)),
    "supp_settled_games": sorted(settled["game_or_event"].dropna().unique().tolist()),
    "supp_settled_hit": float((settled["leg_result"] == "hit").mean()) if len(settled) else None,
    "supp_settled_mean_fill": float(settled["fill_price"].mean()) if len(settled) else None,
    "supp_settled_markets": settled["market_or_ticker"].str.split("-").str[0].value_counts().to_dict() if len(settled) else {},
    "supp_unfinalized_rows": int(len(hold_supp) - len(settled)),
    "frozen_rule_evaluable_rows": 0,
    "note": "Discovery extract has 0 NCAAF rows >=2026-12-28; supplemental export settled holdout rows are one game (HOU-ORE, 2026-12-29 ET) and lack game-conference/total-max/bid-ask fields.",
}
with open(os.path.join(OUT, "holdout_score_038R2.json"), "w") as f:
    json.dump(holdout_supp, f, indent=2, default=str)

# summary
cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster",
        "q_bh_new", "folds_same", "folds_tested", "fold_ok", "disc_pass", "tier", "verdict"]
def top_table(df, tier, k=15):
    x = df[df["tier"] == tier].sort_values("edge", ascending=(tier == "AVOID")).head(k)
    return x[[c for c in cols if c in x.columns]].to_dict("records")

summary = {
    "lane": "GB200-038-R2 NCAAF F_submarkets",
    "universe_n": int(len(d)), "dates": int(d["date"].nunique()), "games": int(d["game_key"].nunique()),
    "date_min": d["date"].min(), "date_max": d["date"].max(),
    "baseline_hit": float(d["hit"].mean()), "baseline_ask": float(d["ask"].mean()), "baseline_mid": float(d["mid"].mean()),
    "holdout_official_n": int(len(hold)),
    "n_variants_tested": int(len(led)), "n_evaluable": int(m_new),
    "n_new_grid_named": int(len(variants)), "n_redteam_overall": int(len(rt_overall)),
    "bh_pass": int(ev["bh_pass"].sum()), "bonf_new_pass": int(ev["bonf_new_pass"].sum()),
    "bonf_combined_pass": int(ev["bonf_combined_pass"].sum()), "fold_ok": int(ev["fold_ok"].sum()),
    "disc_pass": int(ev["disc_pass"].sum()),
    "disc_pass_keep": int((ev["disc_pass"] & (ev["tier"] == "KEEP")).sum()),
    "disc_pass_avoid": int((ev["disc_pass"] & (ev["tier"] == "AVOID")).sum()),
    "verdict_counts": ev["verdict"].value_counts().to_dict(),
    "prior_ncaaf_variants_considered": PRIOR_NCAAF_VARIANTS,
    "top_keep": top_table(ev, "KEEP", 15), "top_avoid": top_table(ev, "AVOID", 15),
    "frozen_rule": frozen, "holdout_supplemental": holdout_supp,
}
with open(os.path.join(OUT, "summary_038R2.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

print("=== SUMMARY ===")
print(json.dumps({kk: vv for kk, vv in summary.items() if kk not in ("top_keep", "top_avoid")}, indent=1, default=str))
print("--- top KEEP ---")
print(pd.DataFrame(summary["top_keep"])[["cell", "n", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- top AVOID ---")
print(pd.DataFrame(summary["top_avoid"])[["cell", "n", "hit", "ask", "edge", "edge_mid", "p_cluster", "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
print("--- redteam ALL rows ---")
print(rt_df[rt_df["cut"] == "ALL"][["rule", "n", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster", "folds_same", "folds_tested"]].to_string(index=False))
print("--- redteam DIAG rows ---")
print(rt_df[rt_df["cut"] == "DIAG"][["rule", "n", "lodo_tested", "lodo_min", "lodo_max", "loto_tested", "loto_min", "loto_max", "logo_tested", "logo_min", "logo_max"]].to_string(index=False))
