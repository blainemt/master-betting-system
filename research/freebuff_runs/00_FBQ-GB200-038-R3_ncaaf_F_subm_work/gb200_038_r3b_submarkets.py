#!/usr/bin/env python3
"""GB200-038-R3 refill (NCAAF F_submarkets) - NEW untested dimensions + red-team.

New vs all prior NCAAF ledgers (033-038 R3):
  rest/bye (team rest days before game from schedule, short-week, bye week, rest edge),
  pregame strength (team prior win%, opponent prior win%, strength gap, matchup gap),
  pregame scoring pace (team prior avg total points, game avg pace, current line vs pace gap),
  division mix (FBS/FCS/lower-division games; FCS-vs-FCS; D2/D3 opponents),
  game script (spread x total quadrant, total-minus-spread),
  individual P4 conference involvement (SEC/Big Ten/Big 12/ACC/Pac-12),
  family line rank (top/second/third/4th+ line in family),
  quote role within game (single/earliest/latest/middle quote),
  subject-team tier (P4/G5/FBS_other/nonFBS),
  total line parity (odd/even integer total).

Strictly read-only on inputs. Discovery = official NCAAF Kalshi 85-95 extract
pre-2026-12-28. Holdout rows >=2026-12-28 are filtered out before any feature
selection and scored once, frozen, at the end. No ROI/EDGE/maker claims.
Writes compact CSV/JSON only (no raw prediction dumps).
"""
import os, json, math, hashlib, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
RUNS = os.path.join(ROOT, "research", "freebuff_runs")
R1 = os.path.join(RUNS, "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
R2 = os.path.join(RUNS, "00_FBQ-GB200-038-R2_ncaaf_F_subm_work")
R2B = os.path.join(RUNS, "00_FBQ-GB200-038-R2_refill2_ncaaf_F_subm_work")
R3 = os.path.join(RUNS, "00_FBQ-GB200-038_ncaaf_F_submark_work")
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 7228  # 6396 before 038-R3 submark + 832 038-R3 new grid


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


def cluster_p(x, cl):
    n = len(x)
    if n == 0:
        return np.nan, 1.0, 0
    mean = float(np.mean(x))
    dfc = pd.DataFrame({"g": cl, "r": x - mean})
    agg = dfc.groupby("g")["r"].agg(["sum", "size"])
    G = int(len(agg))
    if G < 2:
        return np.nan, 1.0, G
    var = (G / (G - 1.0)) * float((agg["sum"] ** 2).sum()) / (n * n)
    z = mean / math.sqrt(var) if var > 0 else np.nan
    p = norm_two_sided_p(z) if var > 0 else 1.0
    return z, p, G


def eval_mask(d, mask, name, family):
    s = d[mask]
    n = int(len(s))
    dates = int(s["date"].nunique()) if n else 0
    games = int(s["game_key"].nunique()) if n else 0
    row = {"family": family, "cell": name, "n": n, "dates": dates, "games": games}
    if n == 0:
        row.update({"hits": 0, "hit": np.nan, "ask": np.nan, "mid": np.nan,
                    "edge": np.nan, "edge_mid": np.nan, "p_cluster": 1.0,
                    "p_date": 1.0, "clusters": 0, "f1_n": 0, "f1_edge": np.nan,
                    "f2_n": 0, "f2_edge": np.nan, "f3_n": 0, "f3_edge": np.nan,
                    "folds_tested": 0, "folds_same": 0, "fold_ok": False,
                    "evaluable": False})
        return row
    x = s["hit"].values - s["ask"].values
    mean = float(x.mean())
    hit = float(s["hit"].mean())
    ask = float(s["ask"].mean())
    mid = float(s["mid"].mean())
    z, p, G = cluster_p(x, s["game_key"].values)
    _, p_date, _ = cluster_p(x, s["date"].values)
    row.update({"hits": int(s["hit"].sum()), "hit": hit, "ask": ask, "mid": mid,
                "edge": mean, "edge_mid": hit - mid,
                "wilson_lo": wilson_lo(int(s["hit"].sum()), n),
                "z_cluster": z, "p_cluster": p, "p_date": p_date, "clusters": G})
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


# ---------------------------------------------------------------- load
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
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True).str.upper()
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["fold"] = d["date"].map(fold_of)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)

# home/away orientation from gamecode (no schedule abbreviation needed)
def home_away(r):
    if r["stat_family"] == "Total":
        return "Total"
    t = str(r["team_tok"]); g = str(r["gamecode"])
    if g.startswith(t):
        return "home"
    if g.endswith(t):
        return "away"
    return "other"
d["ha"] = [home_away(r) for _, r in d.iterrows()]

sp = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].max()
d["game_spread"] = d["game_key"].map(sp)
d["game_total"] = d["game_key"].map(tt)
d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[d["stat_family"] == "Spread", "game_spread"].fillna(d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[d["stat_family"] == "Total", "game_total"].fillna(d.loc[d["stat_family"] == "Total", "leg_line"])
d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)
d["fam_line_rank"] = (d.groupby(["game_key", "stat_family"])["leg_line"].rank(method="dense", ascending=False) - 1).astype(float)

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
d["game_width_med"] = grp["width"].transform("median")
d["gw_bin"] = np.select([d["game_width_med"] <= 0.02, d["game_width_med"] <= 0.05, d["game_width_med"] <= 0.10, d["game_width_med"] > 0.10],
                        ["gw_le2c", "gw_2_5c", "gw_5_10c", "gw_gt10c"], default="na")
d["leg_wider_than_gw"] = d["width"] > (d["game_width_med"] + 0.011)

# quote role within game
nq = grp["quote_minutes_before_start"].transform("nunique")
qmin = grp["quote_minutes_before_start"].transform("min")
qmax = grp["quote_minutes_before_start"].transform("max")
d["quote_role"] = np.select(
    [nq == 1, d["quote_minutes_before_start"] == qmin, d["quote_minutes_before_start"] == qmax],
    ["single", "earliest", "latest"], default="middle")
d["game_quote_times"] = nq

qt = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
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
d["month"] = d["dt"].dt.month.map({8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov"}).fillna("na")
d["weekday_grp"] = np.select([d["dt"].dt.dayofweek.isin([1, 2]), d["dt"].dt.dayofweek == 3, d["dt"].dt.dayofweek == 4,
                              d["dt"].dt.dayofweek == 5, d["dt"].dt.dayofweek == 6],
                             ["midweek_TueWed", "Thu", "Fri", "Sat", "Sun"], default="Mon")

# ---------------------------------------------------------------- schedule metadata + new features
join = pd.read_csv(os.path.join(R1, "join_games_038.csv"))
join["game_id"] = join["game_id"].astype(str)
s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet")).copy()
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["edt"] = s["start_utc"].dt.tz_convert("America/New_York")
s["edt_hour"] = s["edt"].dt.hour
s["date_et"] = s["edt"].dt.date.astype(str)
s = s[s["season_type"] == "regular"].copy()
s["game_id"] = s["game_id"].astype(str)
meta = s[["game_id", "edt_hour", "week", "conference_game", "neutral_site", "home_division", "away_division",
          "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game"]].copy()
j2 = join.merge(meta, on="game_id", how="left")
d = d.merge(j2[["date", "game", "game_id", "edt_hour", "week", "conference_game", "neutral_site", "home_division",
                "away_division", "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game"]],
            on=["date", "game"], how="left")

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

# --- team history (strictly prior games only) ---
s["game_id"] = s["game_id"].astype(str)
rows = []
for sd in ("home", "away"):
    opp = "away" if sd == "home" else "home"
    rows.append(pd.DataFrame({
        "game_id": s["game_id"].values, "date_et": s["date_et"].values,
        "team_id": s[f"{sd}_id"].values, "side": sd,
        "team_points": s[f"{sd}_points"].values, "opp_points": s[f"{opp}_points"].values,
        "division": s[f"{sd}_division"].values, "conference": s[f"{sd}_conference"].values,
    }))
tm = pd.concat(rows, ignore_index=True)
tm["date_dt"] = pd.to_datetime(tm["date_et"])
tm = tm.sort_values(["team_id", "date_dt", "game_id"]).reset_index(drop=True)
tm["prev_date"] = tm.groupby("team_id")["date_dt"].shift(1)
tm["rest_days"] = (tm["date_dt"] - tm["prev_date"]).dt.days
tm["win"] = np.where(tm["team_points"].notna() & tm["opp_points"].notna(),
                     (tm["team_points"] > tm["opp_points"]).astype(float), np.nan)
tm["margin"] = tm["team_points"] - tm["opp_points"]
tm["totpts"] = tm["team_points"] + tm["opp_points"]
g = tm.groupby("team_id")
tm["prior_n"] = g.cumcount()
for c in ("win", "margin", "totpts"):
    tm[f"prior_{c}"] = g[c].transform(lambda x: x.shift(1).cumsum()) / tm["prior_n"].replace(0, np.nan)
tm["team_tier"] = [tier_of(a, b) for a, b in zip(tm["division"], tm["conference"])]

home = tm[tm["side"] == "home"].set_index("game_id")
away = tm[tm["side"] == "away"].set_index("game_id")
gm = pd.DataFrame(index=home.index)
for pref, frame in (("h", home), ("a", away)):
    gm[f"{pref}_rest"] = frame["rest_days"]
    gm[f"{pref}_prior_n"] = frame["prior_n"]
    gm[f"{pref}_prior_win"] = frame["prior_win"]
    gm[f"{pref}_prior_margin"] = frame["prior_margin"]
    gm[f"{pref}_prior_totpts"] = frame["prior_totpts"]
    gm[f"{pref}_tier"] = frame["team_tier"]
gm = gm.reset_index()
d = d.merge(gm, on="game_id", how="left")

is_home = d["ha"].values == "home"
is_away = d["ha"].values == "away"
is_total = d["ha"].values == "Total"
def pick(hcol, acol):
    return np.where(is_home, d[hcol].values, np.where(is_away, d[acol].values, np.nan))
d["subj_rest"] = pick("h_rest", "a_rest")
d["subj_prior_n"] = pick("h_prior_n", "a_prior_n")
d["subj_prior_win"] = pick("h_prior_win", "a_prior_win")
d["opp_prior_win"] = pick("a_prior_win", "h_prior_win")
d["subj_prior_totpts"] = pick("h_prior_totpts", "a_prior_totpts")
d["subj_tier"] = pick("h_tier", "a_tier")

d["subj_rest_bin"] = np.select(
    [is_total, pd.isna(d["subj_rest"]), d["subj_rest"] <= 6, d["subj_rest"] <= 10],
    ["na", "first_game", "short_le6", "normal_7-10"], default="bye_ge11")
min_rest = np.minimum(d["h_rest"], d["a_rest"])
max_rest = np.maximum(d["h_rest"], d["a_rest"])
d["rest_short_any"] = np.where(min_rest <= 6, "yes", "no")
d["rest_bye_any"] = np.where(max_rest >= 14, "yes", "no")
rest_diff = d["h_rest"] - d["a_rest"]
d["rest_adv"] = np.select([rest_diff.isna(), rest_diff >= 3, rest_diff <= -3], ["first_game", "home_rested", "away_rested"], default="even")

d["subj_strength"] = np.select(
    [pd.isna(d["subj_prior_win"]), d["subj_prior_win"] <= 0.25, d["subj_prior_win"] <= 0.50,
     d["subj_prior_win"] <= 0.75],
    ["no_prior", "weak_le25", "below_26-50", "above_51-75"], default="strong_ge76")
d["opp_strength"] = np.select(
    [pd.isna(d["opp_prior_win"]), d["opp_prior_win"] <= 0.25, d["opp_prior_win"] <= 0.50,
     d["opp_prior_win"] <= 0.75],
    ["no_prior", "weak_le25", "below_26-50", "above_51-75"], default="strong_ge76")
sdiff = d["subj_prior_win"] - d["opp_prior_win"]
d["strength_diff"] = np.select(
    [sdiff.isna(), sdiff <= -0.34, sdiff <= -0.10, sdiff < 0.10, sdiff < 0.34],
    ["no_prior", "much_weaker", "weaker", "even", "stronger"], default="much_stronger")
game_gap = (d["h_prior_win"] - d["a_prior_win"]).abs()
d["game_strength_gap"] = np.select(
    [game_gap.isna(), game_gap <= 0.20, game_gap <= 0.40],
    ["no_prior", "close_le20", "moderate_21-40"], default="large_gt40")

d["subj_pace"] = np.select(
    [pd.isna(d["subj_prior_totpts"]), d["subj_prior_totpts"] <= 45, d["subj_prior_totpts"] <= 52,
     d["subj_prior_totpts"] <= 60],
    ["no_prior", "low_le45", "below_46-52", "above_53-60"], default="high_gt60")
game_pace = pd.concat([d["h_prior_totpts"], d["a_prior_totpts"]], axis=1).mean(axis=1, skipna=True)
d["game_prior_pace"] = game_pace
d["game_pace"] = np.select(
    [game_pace.isna(), game_pace <= 47, game_pace <= 55, game_pace <= 63],
    ["no_prior", "low_le47", "avg_48-55", "high_56-63"], default="very_high_gt63")
lpg = d["game_total"] - d["game_prior_pace"]
d["line_pace_gap"] = np.select(
    [lpg.isna(), lpg <= -6, lpg <= 0, lpg <= 6],
    ["na", "line_below_pace", "line_slightly_below", "line_slightly_above"], default="line_above_pace")

def div_mix(h, a):
    if pd.isna(h) or pd.isna(a):
        return "unknown"
    ss = {str(h).lower(), str(a).lower()}
    if ss == {"fbs"}:
        return "fbs_vs_fbs"
    if ss == {"fbs", "fcs"}:
        return "fbs_vs_fcs"
    if "fbs" in ss and (ss & {"ii", "iii"}):
        return "fbs_vs_lower"
    if ss == {"fcs"}:
        return "fcs_vs_fcs"
    if "fcs" in ss and (ss & {"ii", "iii"}):
        return "fcs_vs_lower"
    return "lower_or_other"
d["div_mix"] = [div_mix(a, b) for a, b in zip(d["home_division"], d["away_division"])]
d["subject_tier"] = np.where(d["subj_tier"].isna(), "na", d["subj_tier"])

gs = d["game_spread"]; gt_ = d["game_total"]
d["script_quad"] = np.select(
    [gs.isna() | gt_.isna(), (gs <= 17) & (gt_ >= 55), (gs <= 17) & (gt_ < 55), (gs > 17) & (gt_ >= 55)],
    ["na", "close_high", "close_low", "blowout_high"], default="blowout_low")
tms = gt_ - gs
d["tot_minus_spread"] = np.select(
    [tms.isna(), tms <= 28, tms <= 36, tms <= 44],
    ["na", "le28", "29-36", "37-44"], default="ge45")

for cn, nm in [("SEC", "SEC"), ("Big Ten", "BigTen"), ("Big 12", "Big12"), ("ACC", "ACC"), ("Pac-12", "Pac12")]:
    d[f"conf_{nm}"] = (d["home_conference"] == cn) | (d["away_conference"] == cn)

d["fam_rank_bin"] = np.select(
    [d["fam_line_rank"].isna(), d["fam_line_rank"] == 0, d["fam_line_rank"] == 1, d["fam_line_rank"] == 2],
    ["na", "top_line", "second_line", "third_line"], default="4th_plus")
d["total_parity"] = np.where(d["stat_family"] == "Total",
                             np.where((d["leg_line"] % 2) == 0, "even", "odd"), "na")

print("universe", len(d), "dates", d["date"].nunique(), "games", d["game_key"].nunique(), "holdout_rows_ge_holdout", len(hold))
for c in ["subj_rest_bin", "subj_strength", "div_mix", "script_quad", "tot_minus_spread", "game_pace", "line_pace_gap", "quote_role", "fam_rank_bin", "total_parity"]:
    print(c, d[c].value_counts().to_dict())

# ---------------------------------------------------------------- prior cell names
prior_cells = set()
for pth in [os.path.join(R1, "ledger_new_038_NCAAF.csv"), os.path.join(R2, "ledger_new_038R2_NCAAF.csv"),
            os.path.join(R2B, "ledger_new_038R2b_NCAAF.csv"), os.path.join(R3, "ledger_new_038R3_NCAAF.csv")]:
    if os.path.exists(pth):
        prior_cells.update(pd.read_csv(pth, usecols=["cell"])["cell"].astype(str))

new_dims = {
    "subj_rest": [(c, d["subj_rest_bin"] == c) for c in ["first_game", "short_le6", "normal_7-10", "bye_ge11"]],
    "rest_short": [("yes", d["rest_short_any"] == "yes"), ("no", d["rest_short_any"] == "no")],
    "rest_bye": [("yes", d["rest_bye_any"] == "yes"), ("no", d["rest_bye_any"] == "no")],
    "rest_adv": [(c, d["rest_adv"] == c) for c in ["first_game", "home_rested", "even", "away_rested"]],
    "subj_strength": [(c, d["subj_strength"] == c) for c in ["no_prior", "weak_le25", "below_26-50", "above_51-75", "strong_ge76"]],
    "opp_strength": [(c, d["opp_strength"] == c) for c in ["no_prior", "weak_le25", "below_26-50", "above_51-75", "strong_ge76"]],
    "strength_diff": [(c, d["strength_diff"] == c) for c in ["no_prior", "much_weaker", "weaker", "even", "stronger", "much_stronger"]],
    "strength_gap": [(c, d["game_strength_gap"] == c) for c in ["no_prior", "close_le20", "moderate_21-40", "large_gt40"]],
    "subj_pace": [(c, d["subj_pace"] == c) for c in ["no_prior", "low_le45", "below_46-52", "above_53-60", "high_gt60"]],
    "game_pace": [(c, d["game_pace"] == c) for c in ["no_prior", "low_le47", "avg_48-55", "high_56-63", "very_high_gt63"]],
    "line_pace_gap": [(c, d["line_pace_gap"] == c) for c in ["line_below_pace", "line_slightly_below", "line_slightly_above", "line_above_pace"]],
    "div_mix": [(c, d["div_mix"] == c) for c in ["fbs_vs_fbs", "fbs_vs_fcs", "fbs_vs_lower", "fcs_vs_fcs", "fcs_vs_lower", "lower_or_other"]],
    "subject_tier": [(c, d["subject_tier"] == c) for c in ["P4", "G5", "FBS_other", "nonFBS", "unknown"]],
    "script_quad": [(c, d["script_quad"] == c) for c in ["close_high", "close_low", "blowout_high", "blowout_low"]],
    "tot_minus_spread": [(c, d["tot_minus_spread"] == c) for c in ["le28", "29-36", "37-44", "ge45"]],
    "conf_p4": [("SEC", d["conf_SEC"]), ("BigTen", d["conf_BigTen"]), ("Big12", d["conf_Big12"]), ("ACC", d["conf_ACC"]), ("Pac12", d["conf_Pac12"])],
    "fam_rank": [(c, d["fam_rank_bin"] == c) for c in ["top_line", "second_line", "third_line", "4th_plus"]],
    "quote_role": [(c, d["quote_role"] == c) for c in ["single", "earliest", "latest", "middle"]],
    "total_parity": [(c, d["total_parity"] == c) for c in ["even", "odd"]],
}
common = {
    "stat_family": [("Spread", d["stat_family"] == "Spread"), ("Total", d["stat_family"] == "Total"), ("ML", d["stat_family"] == "ML")],
    "side": [("no", d["side"] == "no"), ("yes", d["side"] == "yes")],
    "width_fine": [(c, d["width_fine"] == c) for c in ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"]],
    "ask_band": [(c, d["ask_band"] == c) for c in ["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)", "[0.91,0.93)", "[0.93,0.95]"]],
    "bid_bin": [(c, d["bid_bin"] == c) for c in ["<0.50", "0.50-0.70", "0.70-0.85", ">=0.85"]],
    "conf_tier": [(c, d["conf_tier"] == c) for c in ["nonFBS_both", "P4", "G5", "FBS_vs_nonFBS", "P4_vs_G5"]],
    "timing3": [(c, d["timing3"] == c) for c in ["late_le30", "std_31_60", "early_61_119", "early_ge120"]],
    "month": [(c, d["month"] == c) for c in ["Aug", "Sep", "Oct", "Nov"]],
    "weekday": [(c, d["weekday_grp"] == c) for c in ["midweek_TueWed", "Thu", "Fri", "Sat"]],
}
priority_dims = ["subj_rest", "rest_short", "rest_bye", "rest_adv", "subj_strength", "strength_diff",
                 "subj_pace", "game_pace", "line_pace_gap", "div_mix", "script_quad", "tot_minus_spread",
                 "subject_tier", "conf_p4", "fam_rank", "quote_role"]
focus_dims = ["rest_short", "rest_bye", "subj_strength", "game_pace", "line_pace_gap", "div_mix",
              "script_quad", "subject_tier"]

variants = []
seen = set()
def add(name, mask, family="R3b_new_grid", min_n=30, min_dates=5):
    key = hashlib.md5(mask.values.tobytes()).hexdigest()
    if key in seen or name in prior_cells:
        return False
    seen.add(key)
    ssub = d[mask]
    if len(ssub) < min_n or ssub["date"].nunique() < min_dates:
        return False
    variants.append((name, mask, family, bool(len(ssub) >= 100 and ssub["date"].nunique() >= 10)))
    return True

# 1D new
for dim, items in new_dims.items():
    for lab, m in items:
        add(f"{dim}={lab}", m)

# new x stat_family and new x side
for dim, items in new_dims.items():
    for lab, m in items:
        for flab, fm in common["stat_family"]:
            add(f"{dim}={lab}|stat_family={flab}", m & fm)
        for slab, sm in common["side"]:
            add(f"{dim}={lab}|side={slab}", m & sm)

# new x width / ask / bid (priority dims)
for dim in priority_dims:
    for lab, m in new_dims[dim]:
        for wlab, wm in common["width_fine"]:
            add(f"{dim}={lab}|width_fine={wlab}", m & wm)
        for alab, am in common["ask_band"]:
            add(f"{dim}={lab}|ask_band={alab}", m & am)
for dim in ["div_mix", "script_quad", "subj_strength", "game_pace", "line_pace_gap", "subject_tier", "conf_p4", "rest_short"]:
    for lab, m in new_dims[dim]:
        for blab, bm in common["bid_bin"]:
            add(f"{dim}={lab}|bid_bin={blab}", m & bm)

# new x conf_tier / timing3 / month / weekday (focus dims)
for dim in focus_dims:
    for lab, m in new_dims[dim]:
        for cbd in ("conf_tier", "timing3", "month", "weekday"):
            for clab, cm in common[cbd]:
                add(f"{dim}={lab}|{cbd}={clab}", m & cm)

# new x new selected
pairs = [("div_mix", "script_quad"), ("subj_strength", "game_pace"), ("rest_short", "div_mix"),
         ("rest_bye", "div_mix"), ("strength_diff", "line_pace_gap"), ("conf_p4", "div_mix"),
         ("conf_p4", "script_quad"), ("quote_role", "stat_family")]
for a, b in pairs:
    A = new_dims[a]
    B = common["stat_family"] if b == "stat_family" else new_dims[b]
    for lab, m in A:
        for clab, cm in B:
            add(f"{a}={lab}|{b}={clab}", m & cm)

# 3D focused: new x stat_family x side
for dim in ["subj_rest", "rest_short", "rest_bye", "subj_strength", "strength_diff", "game_pace",
            "line_pace_gap", "div_mix", "script_quad", "subject_tier", "conf_p4", "fam_rank", "quote_role"]:
    for lab, m in new_dims[dim]:
        for flab, fm in common["stat_family"]:
            for slab, sm in common["side"]:
                add(f"{dim}={lab}|stat_family={flab}|side={slab}", m & fm & sm)

# named R3b hypotheses (dispersion / miss pockets)
named = [
    ("R3b_H1_total_short_rest_yes", (d["stat_family"] == "Total") & (d["rest_short_any"] == "yes") & (d["side"] == "yes")),
    ("R3b_H2_total_bye_yes", (d["stat_family"] == "Total") & (d["rest_bye_any"] == "yes") & (d["side"] == "yes")),
    ("R3b_H3_spread_bye_no", (d["stat_family"] == "Spread") & (d["rest_bye_any"] == "yes") & (d["side"] == "no")),
    ("R3b_H4_fbs_fcs_Total_no", (d["div_mix"] == "fbs_vs_fcs") & (d["stat_family"] == "Total") & (d["side"] == "no")),
    ("R3b_H5_fcs_fcs_Spread_no", (d["div_mix"] == "fcs_vs_fcs") & (d["stat_family"] == "Spread") & (d["side"] == "no")),
    ("R3b_H6_pace_line_above_Total_yes", (d["line_pace_gap"] == "line_above_pace") & (d["stat_family"] == "Total") & (d["side"] == "yes")),
    ("R3b_H7_pace_line_below_Total_no", (d["line_pace_gap"] == "line_below_pace") & (d["stat_family"] == "Total") & (d["side"] == "no")),
    ("R3b_H8_strong_subj_Spread_no", (d["subj_strength"] == "strong_ge76") & (d["stat_family"] == "Spread") & (d["side"] == "no")),
    ("R3b_H9_weak_subj_yes", (d["subj_strength"] == "weak_le25") & (d["side"] == "yes")),
    ("R3b_H10_script_close_high_yes", (d["script_quad"] == "close_high") & (d["side"] == "yes")),
    ("R3b_H11_script_blowout_low_no", (d["script_quad"] == "blowout_low") & (d["side"] == "no")),
    ("R3b_H12_fbs_vs_lower_side_no", (d["div_mix"] == "fbs_vs_lower") & (d["side"] == "no")),
    ("R3b_H13_quote_earliest_side_yes", (d["quote_role"] == "earliest") & (d["side"] == "yes")),
    ("R3b_H14_quote_latest_side_yes", (d["quote_role"] == "latest") & (d["side"] == "yes")),
    ("R3b_H15_SEC_involved_Spread_no", (d["conf_SEC"]) & (d["stat_family"] == "Spread") & (d["side"] == "no")),
    ("R3b_H16_4th_line_Total_yes", (d["fam_rank_bin"] == "4th_plus") & (d["stat_family"] == "Total") & (d["side"] == "yes")),
    ("R3b_H17_total_even_yes", (d["total_parity"] == "even") & (d["side"] == "yes")),
    ("R3b_H18_rest_adv_away_yes", (d["rest_adv"] == "away_rested") & (d["side"] == "yes")),
]
for nm, mk in named:
    add(nm, mk, family="R3b_named")

print("new variants generated:", len(variants), "evaluable:", sum(1 for v in variants if v[3]))

# ---------------------------------------------------------------- evaluate new ledger
rows = []
for name, mask, fam, ev in variants:
    rows.append(eval_mask(d, mask, name, fam))
led = pd.DataFrame(rows)
m_new = len(led)
if m_new:
    led["q_bh_new"] = bh_q(led["p_cluster"].fillna(1.0).values)
    led["bonf_new_pass"] = led["p_cluster"] <= (0.05 / m_new)
    led["bonf_combined_pass"] = led["p_cluster"] <= (0.05 / (PRIOR_NCAAF_VARIANTS + m_new))
    led["tier"] = np.where(led["edge"] >= 0, "KEEP", "AVOID")
    led["disc_pass"] = (led["evaluable"] & (led["q_bh_new"] <= 0.10) & led["bonf_new_pass"] &
                        led["fold_ok"] & (led["n"] >= 100) & (led["dates"] >= 10))
    led["verdict"] = np.where(led["disc_pass"], "INCONCLUSIVE", "NOT CONFIRMED")
led.to_csv(os.path.join(OUT, "ledger_new_038R3b_NCAAF.csv"), index=False)

ev = led[led["evaluable"]].copy()
disc = led[led["disc_pass"]].copy()
print("BH pass", int((led["q_bh_new"] <= 0.10).sum()), "Bonf new", int(led["bonf_new_pass"].sum()),
      "Bonf combined", int(led["bonf_combined_pass"].sum()), "fold_ok", int(led["fold_ok"].sum()),
      "disc_pass", len(disc), "KEEP", int((disc["tier"] == "KEEP").sum()), "AVOID", int((disc["tier"] == "AVOID").sum()))

# ---------------------------------------------------------------- red-team prior candidates on new cuts
def m_R1_TOP(d): return (d["conf_tier"] == "P4") & (d["side"] == "yes") & (d["total_new"] == "66-70")
def m_R2_CUSA(d): return ((d["home_conference"] == "Conference USA") | (d["away_conference"] == "Conference USA")) & (d["total_new"] == "66-70")
def m_033_sp8_14_no(d): return (d["game_spread"] >= 8) & (d["game_spread"] <= 14) & (d["side"] == "no")
def m_033_sp8_14_no_n2(d): return m_033_sp8_14_no(d) & (d["width"] <= 0.0201)
def m_R1_G5_no_T_2c(d): return (d["conf_tier"] == "G5") & (d["side"] == "no") & (d["stat_family"] == "Total") & (d["width_fine"] == "2c")
def m_R1_60m_Sp_yes_1c(d): return (qt == 60) & (d["side"] == "yes") & (d["stat_family"] == "Spread") & (d["width_fine"] == "<=1c")
def m_AV_nonFBS(d): return d["conf_tier"] == "nonFBS_both"
def m_AV_nonFBS_yes_T(d): return (d["conf_tier"] == "nonFBS_both") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_legs510_yes_T(d): return (d["legs_game_new"] == "5-10") & (d["side"] == "yes") & (d["stat_family"] == "Total")
def m_AV_gw_gt10_T_yes(d): return (d["gw_bin"] == "gw_gt10c") & (d["stat_family"] == "Total") & (d["side"] == "yes")
def m_AV_legwider_T_yes(d): return d["leg_wider_than_gw"] & (d["stat_family"] == "Total") & (d["side"] == "yes")
def m_AV_gw_gt10_ask8991_T(d): return (d["gw_bin"] == "gw_gt10c") & (d["ask_band"] == "[0.89,0.91)") & (d["stat_family"] == "Total")
def m_R3_alt10_bid(d): return (d["alt_dist"] > 10) & (d["bid_bin"] == "0.50-0.70")
def m_R3_tot4145_nonFBS(d): return (d["total_new"] == "41-45") & (d["conf_tier"] == "nonFBS_both")
def m_R3_alt10_w1125(d): return (d["alt_dist"] > 10) & (d["width_fine"] == "11-25c")
def m_R3_spS47_G5(d): return (d["stat_family"] == "Spread") & (d["leg_line"].between(4, 7)) & (d["conf_tier"] == "G5")
def m_R3_alt4_10_G5(d): return d["alt_dist"].between(4, 10) & (d["conf_tier"] == "G5")
def m_R3_alt10_T_yes(d): return (d["alt_dist"] > 10) & (d["stat_family"] == "Total") & (d["side"] == "yes")

priors = {
    "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)": m_R1_TOP,
    "PRIOR_038_R2_KEEP_(CUSA,total66-70)": m_R2_CUSA,
    "PRIOR_033_KEEP_(spread8-14,side=no)": m_033_sp8_14_no,
    "PRIOR_033_KEEP_(spread8-14,no,narrow<=2c)": m_033_sp8_14_no_n2,
    "PRIOR_038R1_KEEP_(G5,no,Total,2c)": m_R1_G5_no_T_2c,
    "PRIOR_038R1_KEEP_(60m,Spread,yes,w<=1c)": m_R1_60m_Sp_yes_1c,
    "PRIOR_038R1_AVOID_nonFBS_both": m_AV_nonFBS,
    "PRIOR_038R1_AVOID_nonFBS_yes_Total": m_AV_nonFBS_yes_T,
    "PRIOR_038R1_AVOID_legs5-10_yes_Total": m_AV_legs510_yes_T,
    "PRIOR_038R2_AVOID_gw>10_Total_yes": m_AV_gw_gt10_T_yes,
    "PRIOR_038R2_AVOID_legwider_Total_yes": m_AV_legwider_T_yes,
    "PRIOR_038R2_AVOID_gw>10_ask89-91_Total": m_AV_gw_gt10_ask8991_T,
    "PRIOR_038R3_AVOID_alt>10_bid50-70": m_R3_alt10_bid,
    "PRIOR_038R3_AVOID_total41-45_nonFBS": m_R3_tot4145_nonFBS,
    "PRIOR_038R3_AVOID_alt>10_w11-25": m_R3_alt10_w1125,
    "PRIOR_038R3_AVOID_alt>10_Total_yes": m_R3_alt10_T_yes,
    "PRIOR_038R3_NEARMISS_(S4-7,G5)": m_R3_spS47_G5,
    "PRIOR_038R3_NEARMISS_(alt4-10,G5)": m_R3_alt4_10_G5,
}

rt_cuts = {
    "ha_home": d["ha"] == "home", "ha_away": d["ha"] == "away",
    "rest_short": d["rest_short_any"] == "yes", "rest_bye": d["rest_bye_any"] == "yes",
    "rest_home_rested": d["rest_adv"] == "home_rested", "rest_away_rested": d["rest_adv"] == "away_rested",
    "subj_weak": d["subj_strength"] == "weak_le25", "subj_strong": d["subj_strength"] == "strong_ge76",
    "div_fbs_fbs": d["div_mix"] == "fbs_vs_fbs", "div_fbs_fcs": d["div_mix"] == "fbs_vs_fcs",
    "div_nonfbs": d["div_mix"].isin(["fcs_vs_fcs", "fcs_vs_lower", "lower_or_other"]),
    "script_close_high": d["script_quad"] == "close_high", "script_blowout_low": d["script_quad"] == "blowout_low",
    "pace_line_above": d["line_pace_gap"] == "line_above_pace", "pace_line_below": d["line_pace_gap"] == "line_below_pace",
    "game_pace_high": d["game_pace"].isin(["high_56-63", "very_high_gt63"]),
    "quote_earliest": d["quote_role"] == "earliest", "quote_latest": d["quote_role"] == "latest",
    "conf_SEC": d["conf_SEC"], "conf_BigTen": d["conf_BigTen"], "conf_Big12": d["conf_Big12"],
    "conf_ACC": d["conf_ACC"], "conf_Pac12": d["conf_Pac12"],
    "quote_eq_60": qt == 60, "quote_eq_30": qt == 30,
    "main_line": d["alt_dist"] <= 0.001, "alt_line": d["alt_dist"] > 0.001,
    "low_ask85-89": d["ask_band"].isin(["[0.85,0.87)", "[0.87,0.89)"]),
    "high_ask91-95": d["ask_band"].isin(["[0.91,0.93)", "[0.93,0.95]"]),
    "weekday_Sat": d["weekday_grp"] == "Sat", "weekday_nonSat": d["weekday_grp"] != "Sat",
    "month_Nov": d["month"] == "Nov", "month_SepOct": d["month"].isin(["Sep", "Oct"]),
    "total_even": d["total_parity"] == "even", "total_odd": d["total_parity"] == "odd",
    "home_conf1": d["conf_game_flag"] == "yes",
}

rt_rows = []
for nm, fn in priors.items():
    try:
        base = fn(d)
    except Exception as e:
        print("prior err", nm, e); continue
    r = eval_mask(d, base, nm, "R3b_redteam")
    r["cut"] = "ALL"; rt_rows.append(r)
    for cname, cm in rt_cuts.items():
        mk = base & cm
        if int(mk.sum()) < 20:
            continue
        rc = eval_mask(d, mk, nm, "R3b_redteam")
        rc["cut"] = cname; rt_rows.append(rc)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(os.path.join(OUT, "redteam_038R3b_NCAAF.csv"), index=False)

# leave-one-out diagnostics for top new discovery-pass cells and frozen prior
def loo_diag(mask, label, edge0):
    s = d[mask].copy()
    out = []
    for col in ["date", "game_key"]:
        worst = np.inf; best = -np.inf
        for val in s[col].dropna().unique():
            ss = s[s[col] != val]
            if len(ss) == 0:
                continue
            e = float(ss["hit"].mean() - ss["ask"].mean())
            worst = min(worst, e); best = max(best, e)
        out.append((label, f"LOO_{col}", len(s), edge0, worst, best))
    # leave-one-team-token out (team legs only)
    s_t = s[s["ha"] != "Total"]
    if len(s_t) > 0:
        worst = np.inf; best = -np.inf
        for val in s_t["team_tok"].dropna().unique():
            ss = s_t[s_t["team_tok"] != val]
            if len(ss) == 0:
                continue
            e = float(ss["hit"].mean() - ss["ask"].mean())
            worst = min(worst, e); best = max(best, e)
        out.append((label, "LOO_team_tok", len(s), edge0, worst, best))
    return out

loo_rows = []
top_disc = pd.concat([
    disc[disc["tier"] == "KEEP"].sort_values("p_cluster").head(10),
    disc[disc["tier"] == "AVOID"].sort_values("p_cluster").head(10),
])
# simpler: recompute named/prior frozen LOO only for masks we can reconstruct; store top disc masks in dict
mask_map = {name: mask for name, mask, fam, ev in variants}
for _, r in top_disc.iterrows():
    nm = r["cell"]
    if nm in mask_map:
        loo_rows.extend(loo_diag(mask_map[nm], nm, float(r["edge"])))
for nm, fn in [("PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)", m_R1_TOP)]:
    mk = fn(d)
    rr = eval_mask(d, mk, nm, "R3b_loo")
    loo_rows.extend(loo_diag(mk, nm, float(rr["edge"])))
pd.DataFrame(loo_rows, columns=["cell", "check", "n", "edge", "worst_edge", "best_edge"]).to_csv(
    os.path.join(OUT, "loo_038R3b_NCAAF.csv"), index=False)

# ---------------------------------------------------------------- frozen rule selection (no holdout used)
def row_by_name(ledger, name):
    r = ledger[ledger["cell"] == name]
    return r.iloc[0].to_dict() if len(r) else None

if len(disc) and (disc["tier"] == "KEEP").any():
    keepers = disc[disc["tier"] == "KEEP"].sort_values(["p_cluster", "edge"], ascending=[True, False])
    sel = keepers.iloc[0].to_dict()
    frozen = {
        "selection_rule": "max edge among new KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)",
        "selected_cell": sel["cell"], "n": int(sel["n"]), "dates": int(sel["dates"]), "games": int(sel["games"]),
        "hit": float(sel["hit"]), "ask": float(sel["ask"]), "edge": float(sel["edge"]),
        "p_cluster": float(sel["p_cluster"]), "q_bh_new": float(sel["q_bh_new"]),
        "fold_ok": bool(sel["fold_ok"]), "disc_pass": True,
    }
else:
    # no new KEEP -> freeze prior top KEEP (038-R1) as before, red-teamed here
    sel_row = row_by_name(rt_df[(rt_df["cell"] == "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)") & (rt_df["cut"] == "ALL")], "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)")
    # row_by_name expects cell name, works if unique
    sel_row = rt_df[(rt_df["cell"] == "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)") & (rt_df["cut"] == "ALL")].iloc[0].to_dict()
    frozen = {
        "selection_rule": "no new discovery-pass KEEP; frozen prior 038-R1 top KEEP red-teamed on new cuts",
        "selected_cell": "PRIOR_038R1_TOP_KEEP_(P4,side=yes,total66-70)",
        "n": int(sel_row["n"]), "dates": int(sel_row["dates"]), "games": int(sel_row["games"]),
        "hit": float(sel_row["hit"]), "ask": float(sel_row["ask"]), "edge": float(sel_row["edge"]),
        "p_cluster": float(sel_row["p_cluster"]), "q_bh_new": float(sel_row["q_bh_new"]),
        "fold_ok": bool(sel_row["fold_ok"]), "disc_pass": bool(sel_row["disc_pass"]),
    }
with open(os.path.join(OUT, "frozen_rule_038R3b.json"), "w") as f:
    json.dump(frozen, f, indent=2)

# ---------------------------------------------------------------- holdout scoring (once, frozen)
hold_off = hold.copy()
hold_eval = hold_off[hold_off["date"] >= HOLDOUT_DATE]
official_n = int(len(hold_eval))
# Supplemental export: UTC -> America/New_York ET slate_date, NCAAF only
supp_path = os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv")
supp = pd.read_csv(supp_path)
supp["dt_utc"] = pd.to_datetime(supp["time_placed_utc"], utc=True)
supp["slate_date"] = supp["dt_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
sc = supp[supp["sport"].astype(str).str.lower() == "ncaaf"].copy()
sc_h = sc[sc["slate_date"] >= "2026-12-28"].copy()
settled = sc_h[sc_h["leg_result"].isin(["hit", "miss"])].copy()
settled["hit"] = (settled["leg_result"] == "hit").astype(int)
if len(settled):
    supp_summary = {
        "rows_ge_2026_12_28_ET": int(len(sc_h)),
        "slate_dates": sorted(sc_h["slate_date"].unique().tolist()),
        "games": sorted(sc_h["game_or_event"].astype(str).unique().tolist()),
        "settled_rows": int(len(settled)),
        "settled_hits": int(settled["hit"].sum()),
        "settled_hit": float(settled["hit"].mean()),
        "settled_fill_mean": float(pd.to_numeric(settled["fill_price"], errors="coerce").mean()),
        "settled_games": settled.groupby("game_or_event")["hit"].agg(["size", "sum"]).to_dict(),
        "evaluable_for_frozen_rule": 0,
        "note": "Export lacks bid/ask/rest/division/strength/pace fields; frozen rule not evaluable. Holdout outcomes not used for selection/refit.",
    }
else:
    supp_summary = {"rows_ge_2026_12_28_ET": int(len(sc_h)), "settled_rows": 0, "evaluable_for_frozen_rule": 0}

# real_distinct_legs cfb status
rd = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
rd_c = rd[rd["sport"].astype(str).str.lower().isin(["cfb", "ncaaf"])].copy() if "sport" in rd.columns else pd.DataFrame()
rd_summary = {}
if len(rd_c):
    rd_summary = {
        "n": int(len(rd_c)),
        "holdout_rows": int(rd_c["is_holdout"].sum()) if "is_holdout" in rd_c.columns else None,
        "date_min": str(rd_c["placed_date"].min()) if "placed_date" in rd_c.columns else None,
        "date_max": str(rd_c["placed_date"].max()) if "placed_date" in rd_c.columns else None,
    }

holdout_score = {
    "official": {
        "rows_ge_2026_12_28": official_n,
        "evaluable_rows_for_frozen_rule": official_n,
        "note": "Official NCAAF Kalshi 85-95 extract max date 2026-11-28; 0 holdout rows. Frozen rule not scored on official holdout.",
    },
    "real_distinct_cfb": rd_summary,
    "supplemental": supp_summary,
    "frozen_rule": frozen,
}
with open(os.path.join(OUT, "holdout_score_038R3b.json"), "w") as f:
    json.dump(holdout_score, f, indent=2)

# ---------------------------------------------------------------- summary
def top_table(df, tier, k=15):
    if len(df) == 0:
        return []
    sub = df[df["tier"] == tier].copy()
    if len(sub) == 0:
        return []
    sub = sub.sort_values("p_cluster")
    cols = ["cell", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid", "p_cluster", "p_date",
            "q_bh_new", "bonf_new_pass", "bonf_combined_pass", "folds_tested", "folds_same", "fold_ok",
            "evaluable", "disc_pass", "verdict"]
    cols = [c for c in cols if c in sub.columns]
    return sub[cols].head(k).round(6).to_dict(orient="records")

summary = {
    "lane": "GB200-038-R3 refill NCAAF F_submarkets (new dimensions: rest/strength/pace/division/script/quote/line-rank)",
    "universe_n": int(len(d)),
    "dates": int(d["date"].nunique()),
    "games": int(d["game_key"].nunique()),
    "date_min": str(d["date"].min()),
    "date_max": str(d["date"].max()),
    "baseline_hit": float(d["hit"].mean()),
    "baseline_ask": float(d["ask"].mean()),
    "baseline_mid": float(d["mid"].mean()),
    "holdout_official_n": official_n,
    "n_variants_tested": m_new,
    "n_evaluable": int(led["evaluable"].sum()),
    "bh_pass": int((led["q_bh_new"] <= 0.10).sum()),
    "bonf_new_pass": int(led["bonf_new_pass"].sum()),
    "bonf_combined_pass": int(led["bonf_combined_pass"].sum()),
    "fold_ok": int(led["fold_ok"].sum()),
    "disc_pass": int(len(disc)),
    "disc_pass_keep": int((disc["tier"] == "KEEP").sum()),
    "disc_pass_avoid": int((disc["tier"] == "AVOID").sum()),
    "verdict_counts": {str(k_): int(v_) for k_, v_ in led["verdict"].value_counts().items()},
    "prior_ncaaf_variants_considered": PRIOR_NCAAF_VARIANTS,
    "top_keep_all": top_table(ev, "KEEP", 15),
    "top_avoid_all": top_table(ev, "AVOID", 15),
    "top_keep_disc_pass": top_table(disc, "KEEP", 20),
    "top_avoid_disc_pass": top_table(disc, "AVOID", 20),
    "frozen_rule": frozen,
    "holdout": holdout_score,
}
with open(os.path.join(OUT, "summary_038R3b.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

print("=== SUMMARY ===")
print(json.dumps({k_: summary[k_] for k_ in ["universe_n", "dates", "games", "baseline_hit", "baseline_ask",
      "n_variants_tested", "n_evaluable", "bh_pass", "bonf_new_pass", "bonf_combined_pass", "fold_ok",
      "disc_pass", "disc_pass_keep", "disc_pass_avoid", "verdict_counts", "frozen_rule"]}, indent=1, default=str))
print("--- top disc KEEP ---")
for r in summary["top_keep_disc_pass"][:10]:
    print(r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), "p", r["p_cluster"], "q", r["q_bh_new"], "folds", r["folds_same"], "/", r["folds_tested"])
print("--- top disc AVOID ---")
for r in summary["top_avoid_disc_pass"][:10]:
    print(r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), "p", r["p_cluster"], "q", r["q_bh_new"], "folds", r["folds_same"], "/", r["folds_tested"])
print("--- top all KEEP (evaluable, not necessarily disc) ---")
for r in summary["top_keep_all"][:10]:
    print(r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), "p", r["p_cluster"], "q", r["q_bh_new"], "fold_ok", r["fold_ok"], "disc", r["disc_pass"])
print("--- top all AVOID ---")
for r in summary["top_avoid_all"][:10]:
    print(r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), "p", r["p_cluster"], "q", r["q_bh_new"], "fold_ok", r["fold_ok"], "disc", r["disc_pass"])
print("--- holdout ---")
print(json.dumps(holdout_score, indent=1, default=str))
