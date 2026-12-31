#!/usr/bin/env python3
"""GB200-039-R3 (NCAAF G_minutes_rest, refill pass 3, distinct session):
NEW pregame-geometry / right-side variants:
  - signed leg threshold vs real pregame line ("safety_pts") for Spread/ML/Total, by side
  - normal-approx pregame model probability of the exact leg (pit line + residual sigma)
  - model_edge vs real Kalshi ask; safety x context interactions
  - OOS logistic ranking model (train F1+F2, score F3; train F1, score F2)
  - ask-rank / market-structure micro features
  - red-team of earlier NCAAF candidates (incl. un-reported 039-R1 work)
Research only. Read-only derived inputs; no databases, no bets/orders, no commits/pushes.
Local compute is lightweight (~10.8k NCAAF rows).
"""
import os, json, math, hashlib, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
OUT = os.path.dirname(os.path.abspath(__file__))
HOLDOUT_DATE = "2026-12-28"
# Prior NCAAF variants considered (explicit breakdown):
#   7,366 through 038-R2b (R2 report) + 1,650 (033-R3..037-R3 new) + 1,521 (038-R3 new)
#   + 585 (039-R2) + 1,770 (039-R1 parallel work ledger) + 550 (039-R2-refill3 unique new)
PRIOR_NCAAF_VARIANTS = 7366 + 1650 + 1521 + 585 + 1770 + 550  # 13,442

FIX_MAP = {
    "NCAAF:26SEP19SUUUST": "401868159",
    "NCAAF:26SEP05USTUND": "401867875",
    "NCAAF:26OCT24USTMRST": "401868266",
    "NCAAF:26OCT31MEURI": "401866676",
    "NCAAF:26NOV21UNHME": "401866699",
    "NCAAF:26NOV14DRKEUST": "401868260",
    "NCAAF:26OCT24SEMOEIU": "401868182",
    "NCAAF:26SEP12SEMOSIU": "401867890",
    "NCAAF:26NOV07SEMOTNST": "401868200",
}


def fold_of(d):
    if d <= "2026-10-17":
        return "F1"
    if d <= "2026-11-07":
        return "F2"
    return "F3"


def norm_two_sided_p(z):
    if z is None or not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def cluster_test(diff, clusters):
    d = np.asarray(diff, dtype=float)
    n = len(d)
    if n == 0:
        return (np.nan, 1.0, 0)
    s = pd.Series(d).groupby(pd.Series(clusters).values).sum()
    g = len(s)
    if g < 2:
        return (np.nan, 1.0, g)
    var = (g / (g - 1.0)) * float((s.to_numpy() ** 2).sum()) / (n * n)
    if var <= 0:
        return (np.nan, 1.0, g)
    z = float(d.mean()) / math.sqrt(var)
    return (z, norm_two_sided_p(z), g)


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
    mask = pd.Series(mask, index=d.index).fillna(False).astype(bool)
    s = d[mask]
    n = int(len(s))
    dates = int(s["date"].nunique()) if n else 0
    games = int(s["game_key"].nunique()) if n else 0
    row = {"family": family, "cell": name, "n": n, "dates": dates, "games": games}
    if n == 0:
        row.update({"hits": 0, "hit": np.nan, "ask": np.nan, "mid": np.nan,
                    "edge": np.nan, "edge_mid": np.nan,
                    "z_game": np.nan, "p_game": 1.0, "z_date": np.nan, "p_date": 1.0,
                    "p_binom": 1.0, "p_cons": 1.0, "clusters": 0,
                    "f1_n": 0, "f1_edge": np.nan, "f2_n": 0, "f2_edge": np.nan,
                    "f3_n": 0, "f3_edge": np.nan, "folds_tested": 0, "folds_same": 0,
                    "fold_ok": False, "evaluable": False})
        return row
    x = s["hit"].to_numpy() - s["ask"].to_numpy()
    mean = float(x.mean())
    hit = float(s["hit"].mean())
    ask = float(s["ask"].mean())
    mid = float(s["mid"].mean())
    hits = float(s["hit"].sum())
    zg, pg, ng = cluster_test(x, s["game_key"].to_numpy())
    zd, pd_, nd = cluster_test(x, s["date"].to_numpy())
    if 0 < ask < 1:
        zb = (hits - n * ask) / math.sqrt(max(n * ask * (1 - ask), 1e-12))
        pb = norm_two_sided_p(zb)
    else:
        zb, pb = np.nan, 1.0
    p_cons = max(pg, pd_, pb)
    row.update({"hits": int(s["hit"].sum()), "hit": hit, "ask": ask, "mid": mid,
                "edge": mean, "edge_mid": hit - mid,
                "wilson_lo": wilson_lo(int(s["hit"].sum()), n),
                "z_game": zg, "p_game": pg, "z_date": zd, "p_date": pd_,
                "p_binom": pb, "p_cons": p_cons, "clusters": ng})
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


# ---------------------------------------------------------------------------
# Load Kalshi NCAAF universe + schedule/rest/blowout join (same rebuild as 039-R1/R2)
# ---------------------------------------------------------------------------
k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["quote"] = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
d = d[d["ask"].notna() & d["hit"].notna()].copy().reset_index(drop=True)
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
hold_official = d[d["date"] >= HOLDOUT_DATE].copy()
d = d[d["date"] < HOLDOUT_DATE].copy().reset_index(drop=True)

parts = d["kalshi_ticker"].str.split("-")
d["gamecode"] = parts.str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = parts.str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
d["pos"] = np.where([a.startswith(str(b)) for a, b in zip(d["gamecode"], d["team_tok"])], "away",
                    np.where([a.endswith(str(b)) for a, b in zip(d["gamecode"], d["team_tok"])], "home", "na"))
d["pos"] = np.where(d["stat_family"] == "Total", "na", d["pos"])
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["cluster"] = d["date"] + "|" + d["game"].astype(str)
d["fold"] = d["date"].map(fold_of)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)

sp = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].max()
d["game_spread_k"] = d["game_key"].map(sp)
d["game_total_k"] = d["game_key"].map(tt)
d.loc[d["stat_family"] == "Spread", "game_spread_k"] = d.loc[d["stat_family"] == "Spread", "game_spread_k"].fillna(
    d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total_k"] = d.loc[d["stat_family"] == "Total", "game_total_k"].fillna(
    d.loc[d["stat_family"] == "Total", "leg_line"])
d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)
d["n_tickers_game"] = d.groupby("game_key")["kalshi_ticker"].transform("nunique")
d["legs_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")

j = pd.read_csv(os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work", "join_games_038.csv"))
j["game_id"] = j["game_id"].astype(str)
for game, gid in FIX_MAP.items():
    j.loc[j["game"] == game, "game_id"] = gid
j = j.drop_duplicates(subset=["date", "game"]).copy()

s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet")).copy()
s["game_id"] = s["game_id"].astype(str)
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["et"] = s["start_utc"].dt.tz_convert("America/New_York")
s["et_date"] = s["et"].dt.strftime("%Y-%m-%d")
s["dt"] = pd.to_datetime(s["et_date"])

rows = []
for side_ in ("home", "away"):
    opp = "away" if side_ == "home" else "home"
    rows.append(pd.DataFrame({
        "game_id": s["game_id"].values, "et_date": s["et_date"].values, "dt": s["dt"].values,
        "start_utc": s["start_utc"].values, "team_id": s[f"{side_}_id"].astype(str).values,
        "team": s[f"{side_}_team"].values, "is_home": int(side_ == "home"),
        "pf": pd.to_numeric(s[f"{side_}_points"], errors="coerce").values,
        "pa": pd.to_numeric(s[f"{opp}_points"], errors="coerce").values,
    }))
long = pd.concat(rows, ignore_index=True).sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
long["margin"] = long["pf"] - long["pa"]

feat_rows = []
for tid, grp in long.groupby("team_id", sort=False):
    grp = grp.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
    dts = grp["dt"].to_numpy()
    starts = grp["start_utc"].to_numpy()
    margins = grp["margin"].to_numpy(dtype=float)
    out = []
    for i in range(len(grp)):
        pj = [jj for jj in range(i) if starts[jj] < starts[i]]
        rest = float((dts[i] - dts[pj[-1]]).astype("timedelta64[D]").astype(int)) if pj else np.nan
        diffs = [(dts[i] - dts[jj]).astype("timedelta64[D]").astype(int) for jj in pj]
        n3 = sum(1 for v in diffs if v <= 3)
        n7 = sum(1 for v in diffs if v <= 7)
        n13 = sum(1 for v in diffs if v <= 13)
        n20 = sum(1 for v in diffs if v <= 20)
        n27 = sum(1 for v in diffs if v <= 27)
        pm = margins[pj] if pj else np.array([])
        pm = pm[np.isfinite(pm)]
        prev_margin = margins[pj[-1]] if pj else np.nan
        l4 = float(np.mean(pm[-4:])) if len(pm) else np.nan
        l8 = float(np.mean(pm[-8:])) if len(pm) else np.nan
        out.append({
            "rest": rest, "nprior": len(pj), "np_3d": n3, "np_7d": n7, "np_13d": n13,
            "np_20d": n20, "np_27d": n27, "prev_margin": prev_margin,
            "l4_margin": l4, "l8_margin": l8,
            "prior_blowout_rate21": float(np.mean(np.abs(pm) >= 21)) if len(pm) else np.nan,
            "prior_blowout_rate14": float(np.mean(np.abs(pm) >= 14)) if len(pm) else np.nan,
            "prior_close_rate7": float(np.mean(np.abs(pm) <= 7)) if len(pm) else np.nan,
            "prior_win_rate": float(np.mean(pm > 0)) if len(pm) else np.nan,
            "prior_mean_margin": float(np.mean(pm)) if len(pm) else np.nan,
            "prior_n_margins": int(len(pm)),
        })
    fdf = pd.DataFrame(out)
    fdf["game_id"] = grp["game_id"].values
    fdf["is_home"] = grp["is_home"].values
    feat_rows.append(fdf)
long_f = pd.concat(feat_rows, ignore_index=True)

hf = long_f[long_f["is_home"] == 1].drop(columns=["is_home"]).rename(columns={c: f"h_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
af = long_f[long_f["is_home"] == 0].drop(columns=["is_home"]).rename(columns={c: f"a_{c}" for c in long_f.columns if c not in ("game_id", "is_home")})
games = pd.DataFrame({"game_id": s["game_id"].values})
games = games.merge(hf, on="game_id", how="left").merge(af, on="game_id", how="left")
smeta = s[["game_id", "et_date", "et", "week", "season_type", "neutral_site", "conference_game",
           "home_team", "away_team", "home_abbreviation", "away_abbreviation",
           "home_division", "away_division", "home_conference", "away_conference",
           "home_rank", "away_rank", "fbs_game", "completed", "home_points", "away_points"]].copy()
smeta = smeta.rename(columns={c: f"s_{c}" for c in smeta.columns if c != "game_id"})
games = games.merge(smeta, on="game_id", how="left")

pit = pd.read_parquet(os.path.join(ROOT, "research", "main_line_75", "datasets", "ncaaf_games_pit.parquet"))
pit = pit[pit["season"] == 2026].copy()
pit["game_id"] = pit["game_id"].astype(str)
pit = pit[["game_id", "home_spread", "total_line", "abs_spread", "spread_std", "total_std"]].drop_duplicates("game_id")
games = games.merge(pit, on="game_id", how="left")
games["s_home_points"] = pd.to_numeric(games["s_home_points"], errors="coerce")
games["s_away_points"] = pd.to_numeric(games["s_away_points"], errors="coerce")

d = d.merge(j[["date", "game", "game_id", "match_method", "score"]], on=["date", "game"], how="left")
d = d.merge(games, on="game_id", how="left")

pos = d["pos"].to_numpy()
team_rest = np.where(pos == "home", d["h_rest"], np.where(pos == "away", d["a_rest"], np.nan))
opp_rest = np.where(pos == "home", d["a_rest"], np.where(pos == "away", d["h_rest"], np.nan))
team_prev = np.where(pos == "home", d["h_prev_margin"], np.where(pos == "away", d["a_prev_margin"], np.nan))
opp_prev = np.where(pos == "home", d["a_prev_margin"], np.where(pos == "away", d["h_prev_margin"], np.nan))
team_l4 = np.where(pos == "home", d["h_l4_margin"], np.where(pos == "away", d["a_l4_margin"], np.nan))
opp_l4 = np.where(pos == "home", d["a_l4_margin"], np.where(pos == "away", d["h_l4_margin"], np.nan))
team_pbr = np.where(pos == "home", d["h_prior_blowout_rate21"], np.where(pos == "away", d["a_prior_blowout_rate21"], np.nan))
opp_pbr = np.where(pos == "home", d["a_prior_blowout_rate21"], np.where(pos == "away", d["h_prior_blowout_rate21"], np.nan))
team_pwr = np.where(pos == "home", d["h_prior_win_rate"], np.where(pos == "away", d["a_prior_win_rate"], np.nan))
team_pclose = np.where(pos == "home", d["h_prior_close_rate7"], np.where(pos == "away", d["a_prior_close_rate7"], np.nan))
team_n7 = np.where(pos == "home", d["h_np_7d"], np.where(pos == "away", d["a_np_7d"], np.nan))
team_n13 = np.where(pos == "home", d["h_np_13d"], np.where(pos == "away", d["a_np_13d"], np.nan))
team_n20 = np.where(pos == "home", d["h_np_20d"], np.where(pos == "away", d["a_np_20d"], np.nan))
team_n27 = np.where(pos == "home", d["h_np_27d"], np.where(pos == "away", d["a_np_27d"], np.nan))
team_n3 = np.where(pos == "home", d["h_np_3d"], np.where(pos == "away", d["a_np_3d"], np.nan))
opp_pclose = np.where(pos == "home", d["a_prior_close_rate7"], np.where(pos == "away", d["h_prior_close_rate7"], np.nan))

d["team_rest"] = team_rest
d["opp_rest"] = opp_rest
d["team_prev_margin"] = team_prev
d["opp_prev_margin"] = opp_prev
d["team_l4_margin"] = team_l4
d["opp_l4_margin"] = opp_l4
d["team_pbr"] = team_pbr
d["opp_pbr"] = opp_pbr
d["team_pwr"] = team_pwr
d["team_pclose"] = team_pclose
d["opp_pclose"] = opp_pclose
d["team_n7"] = team_n7
d["team_n13"] = team_n13
d["team_n20"] = team_n20
d["team_n27"] = team_n27
d["team_n3"] = team_n3
d["rest_diff"] = d["team_rest"] - d["opp_rest"]

d["min_rest"] = d[["h_rest", "a_rest"]].min(axis=1)
d["max_rest"] = d[["h_rest", "a_rest"]].max(axis=1)
d["avg_rest"] = d[["h_rest", "a_rest"]].mean(axis=1)
d["abs_rest_diff"] = (d["h_rest"] - d["a_rest"]).abs()
d["game_prev_any_blowout21"] = ((d["h_prev_margin"].abs() >= 21) | (d["a_prev_margin"].abs() >= 21))
d["game_prev_any_close7"] = ((d["h_prev_margin"].abs() <= 7) | (d["a_prev_margin"].abs() <= 7))
d["game_max_pbr"] = d[["h_prior_blowout_rate21", "a_prior_blowout_rate21"]].max(axis=1)

d["pit_matched"] = d["home_spread"].notna() & d["total_line"].notna()
d["abs_spread"] = d["home_spread"].abs()
d["team_is_fav"] = (((pos == "home") & (d["home_spread"] < 0)) | ((pos == "away") & (d["home_spread"] > 0))) & d["pit_matched"]
d["team_is_dog"] = (((pos == "home") & (d["home_spread"] > 0)) | ((pos == "away") & (d["home_spread"] < 0))) & d["pit_matched"]
home_implied = d["total_line"] / 2.0 - d["home_spread"] / 2.0
away_implied = d["total_line"] / 2.0 + d["home_spread"] / 2.0
d["team_implied_total"] = np.where(pos == "home", home_implied, np.where(pos == "away", away_implied, np.nan))
d["spread_gap"] = np.where(d["stat_family"] == "Spread", d["abs_spread"] - d["leg_line"], np.nan)
d["total_gap"] = np.where(d["stat_family"] == "Total", d["leg_line"] - d["total_line"], np.nan)
d["is_spread_pit"] = d["pit_matched"] & (d["stat_family"] == "Spread")
d["is_total_pit"] = d["pit_matched"] & (d["stat_family"] == "Total")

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


htier = [tier_of(a, b) for a, b in zip(d["s_home_division"], d["s_home_conference"])]
atier = [tier_of(a, b) for a, b in zip(d["s_away_division"], d["s_away_conference"])]
d["conf_tier"] = [conf_tier_row(a, b) for a, b in zip(htier, atier)]
hr = pd.to_numeric(d["s_home_rank"], errors="coerce")
ar = pd.to_numeric(d["s_away_rank"], errors="coerce")
d["rank_struct"] = np.select([hr.notna() & ar.notna(), hr.notna() & ar.isna(), hr.isna() & ar.notna()],
                             ["both_ranked", "home_ranked", "away_ranked"], default="none")
d["quote60"] = d["quote"] == 60
d["quote30"] = d["quote"] == 30
d["width_le1"] = d["width"] <= 0.0101
d["ask_ge90"] = d["ask"] >= 0.90
d["pos_home"] = d["pos"] == "home"
d["pos_away"] = d["pos"] == "away"
d["pos_na"] = d["pos"] == "na"
d["is_team"] = d["pos"].isin(["home", "away"])
d["side_yes"] = d["side"] == "yes"
d["side_no"] = d["side"] == "no"
d["week"] = pd.to_numeric(d["s_week"], errors="coerce")
d["neutral"] = d["s_neutral_site"].fillna(False).astype(bool)
d["conf_game"] = d["s_conference_game"].fillna(False).astype(bool)
d["fbs_game"] = d["s_fbs_game"].fillna(False).astype(bool)
team_rank = np.where(pos == "home", hr, np.where(pos == "away", ar, np.nan))
d["team_rank"] = team_rank
d["team_ranked"] = pd.Series(team_rank).notna().to_numpy()
d["team_top10"] = pd.Series(team_rank <= 10).fillna(False).to_numpy()
d["team_top25"] = pd.Series(team_rank <= 25).fillna(False).to_numpy()
d["et_dt"] = pd.to_datetime(d["s_et"], utc=True).dt.tz_convert("America/New_York")
d["et_dow"] = d["et_dt"].dt.dayofweek
d["et_hour"] = d["et_dt"].dt.hour
d["weekday_midweek"] = d["et_dow"].isin([1, 2])
d["weekday_sat"] = d["et_dow"] == 5

d["actual_margin"] = d["s_home_points"] - d["s_away_points"]
d["actual_total"] = d["s_home_points"] + d["s_away_points"]
d["actual_completed"] = d["actual_margin"].notna()
d["actual_blowout21"] = d["actual_margin"].abs() >= 21
d["actual_blowout14"] = d["actual_margin"].abs() >= 14
d["actual_close7"] = d["actual_margin"].abs() <= 7

# ---------------------------------------------------------------------------
# NEW R3 pregame features: exact leg semantics decoded against schedule scores
#   Spread ticker TEAMn : side=yes iff team wins by >= n
#   Total  ticker n    : side=yes iff total points >= n
#   ML     ticker TEAM : side=yes iff team wins outright
# ---------------------------------------------------------------------------
d["side_yes_f"] = d["side_yes"].astype(float)
exp_home_margin = -d["home_spread"]
exp_away_margin = d["home_spread"]
exp_team_margin = np.where(pos == "home", exp_home_margin, np.where(pos == "away", exp_away_margin, np.nan))
d["exp_team_margin"] = exp_team_margin

fam = d["stat_family"].to_numpy()
syd = d["side"].to_numpy()
em = d["exp_team_margin"].to_numpy(dtype=float)
ll = d["leg_line"].to_numpy(dtype=float)
tl = d["total_line"].to_numpy(dtype=float)

safety = np.full(len(d), np.nan, dtype=float)
sp_m = fam == "Spread"
tot_m = fam == "Total"
ml_m = fam == "ML"
safety = np.where(sp_m & (syd == "yes"), em - ll, safety)
safety = np.where(sp_m & (syd == "no"), ll - em, safety)
safety = np.where(ml_m & (syd == "yes"), em, safety)
safety = np.where(ml_m & (syd == "no"), -em, safety)
safety = np.where(tot_m & (syd == "yes"), tl - ll, safety)
safety = np.where(tot_m & (syd == "no"), ll - tl, safety)
d["safety_pts"] = safety
d["safety_abs"] = np.abs(safety)
d["safety_rel"] = d["safety_pts"] / d["total_line"].replace(0, np.nan)
d["safety_z"] = np.where(d["stat_family"] == "Total", d["safety_pts"] / d["total_line"].replace(0, np.nan),
                         d["safety_pts"] / d["abs_spread"].replace(0, np.nan))

# empirical residual sigma from completed games (discovery only)
gd = d.drop_duplicates("game_key").copy()
vm = (pd.to_numeric(gd["s_home_points"], errors="coerce") - pd.to_numeric(gd["s_away_points"], errors="coerce")) - (-gd["home_spread"])
vt = (pd.to_numeric(gd["s_home_points"], errors="coerce") + pd.to_numeric(gd["s_away_points"], errors="coerce")) - gd["total_line"]
sigma_margin = float(vm.std(ddof=1))
sigma_total = float(vt.std(ddof=1))
sigma_used = np.where(d["stat_family"] == "Total", sigma_total, sigma_margin)
d["leg_sigma"] = sigma_used
z_leg = d["safety_pts"] / sigma_used
d["model_p_leg"] = 0.5 * (1.0 + np.vectorize(math.erf)(z_leg / math.sqrt(2.0)))
d["model_edge"] = d["model_p_leg"] - d["ask"]
d["model_edge_mid"] = d["model_p_leg"] - d["mid"]

# Line proximity / market geometry
d["total_at_pit_line"] = (d["stat_family"] == "Total") & (np.abs(d["leg_line"] - d["total_line"]) <= 0.5)
d["total_within3_pit"] = (d["stat_family"] == "Total") & (np.abs(d["leg_line"] - d["total_line"]) <= 3.5)
d["total_above_pit_ge5"] = (d["stat_family"] == "Total") & ((d["leg_line"] - d["total_line"]) >= 5)
d["total_below_pit_ge5"] = (d["stat_family"] == "Total") & ((d["leg_line"] - d["total_line"]) <= -5)
d["ask_pct_game"] = d.groupby("game_key")["ask"].rank(pct=True)
d["ask_minus_game_mean"] = d["ask"] - d.groupby("game_key")["ask"].transform("mean")
d["ask_is_game_min"] = d["ask"] <= d.groupby("game_key")["ask"].transform("min") + 1e-9
d["ask_is_game_max"] = d["ask"] >= d.groupby("game_key")["ask"].transform("max") - 1e-9

# Rest / form helpers
d["team_rest_short_le6"] = d["is_team"] & (d["team_rest"] <= 6)
d["team_rest_10_12"] = d["is_team"] & d["team_rest"].between(10, 12)
d["team_rest_8_11"] = d["is_team"] & d["team_rest"].between(8, 11)
d["team_rest_ge14"] = d["is_team"] & (d["team_rest"] >= 14)
d["team_prev_close7"] = d["team_prev_margin"].abs() <= 7
d["team_prev_blowout21"] = d["team_prev_margin"].abs() >= 21
d["team_prev_loss_blowout21"] = d["team_prev_margin"] <= -21
d["short_after_loss"] = d["is_team"] & (d["team_rest"] <= 6) & (d["team_prev_margin"] < 0)
d["dense_3in14_team"] = d["is_team"] & (d["team_n13"] >= 2)
d["dense_4in21_team"] = d["is_team"] & (d["team_n20"] >= 3)
d["team_is_weaker_wp"] = d["team_pwr"] < d["team_pwr"].where(d["pos_away"].fillna(False), np.nan)  # placeholder
# direct team vs opp prior win rate comparison
team_wp = d["team_pwr"].to_numpy()
opp_wp = np.where(pos == "home", d["a_prior_win_rate"], np.where(pos == "away", d["h_prior_win_rate"], np.nan))
d["opp_pwr"] = opp_wp
d["team_weaker_wp"] = pd.Series(team_wp).to_numpy() < pd.Series(opp_wp).to_numpy()
d["team_stronger_wp"] = pd.Series(team_wp).to_numpy() > pd.Series(opp_wp).to_numpy()

print("NCAAF rows", len(d), "dates", d["date"].nunique(), "games", d["game_key"].nunique())
print("sigma_margin", round(sigma_margin, 3), "sigma_total", round(sigma_total, 3))
print("pit matched legs", int(d["pit_matched"].sum()), "safety nonnull", int(d["safety_pts"].notna().sum()))
print("safety quantiles", d["safety_pts"].quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(2).to_dict())
base_hit = float(d["hit"].mean()); base_ask = float(d["ask"].mean()); base_mid = float(d["mid"].mean())
print("baseline hit/ask/mid", round(base_hit, 4), round(base_ask, 4), round(base_mid, 4))

# ---------------------------------------------------------------------------
# OOS logistic ranking model (pregame features only)
# ---------------------------------------------------------------------------
from sklearn.linear_model import LogisticRegression

def fill_series(sr, med):
    return pd.to_numeric(sr, errors="coerce").fillna(med).to_numpy(dtype=float)

med_rest = float(d["team_rest"].median())
med_total = float(d["total_line"].median())
med_ask = float(d["ask"].median())
med_spread = float(d["abs_spread"].median())
med_week = float(d["week"].median()) if d["week"].notna().any() else 8.0
med_n_tick = float(d["n_tickers_game"].median())
med_alt = float(d["alt_dist"].median())
med_til = float(d["team_implied_total"].median())

def model_X(x):
    X = pd.DataFrame(index=x.index)
    X["safety_pts"] = pd.to_numeric(x["safety_pts"], errors="coerce").fillna(0.0).clip(-40, 40)
    X["has_pit"] = x["pit_matched"].astype(float)
    X["mp"] = pd.to_numeric(x["model_p_leg"], errors="coerce").fillna(0.5)
    X["me"] = pd.to_numeric(x["model_edge"], errors="coerce").fillna(0.0).clip(-0.5, 0.5)
    X["ask"] = pd.to_numeric(x["ask"], errors="coerce").fillna(med_ask)
    X["width"] = pd.to_numeric(x["width"], errors="coerce").fillna(0.02).clip(0, 0.5)
    X["quote"] = pd.to_numeric(x["quote"], errors="coerce").fillna(60).clip(0, 300)
    X["side_yes"] = x["side_yes"].astype(float)
    X["is_spread"] = (x["stat_family"] == "Spread").astype(float)
    X["is_total"] = (x["stat_family"] == "Total").astype(float)
    X["is_ml"] = (x["stat_family"] == "ML").astype(float)
    X["pos_home"] = x["pos_home"].astype(float)
    X["pos_away"] = x["pos_away"].astype(float)
    X["abs_spread"] = pd.to_numeric(x["abs_spread"], errors="coerce").fillna(med_spread).clip(0, 70)
    X["total_line"] = pd.to_numeric(x["total_line"], errors="coerce").fillna(med_total).clip(0, 100)
    X["til"] = pd.to_numeric(x["team_implied_total"], errors="coerce").fillna(med_til).clip(0, 70)
    X["is_fav"] = x["team_is_fav"].astype(float)
    X["is_dog"] = x["team_is_dog"].astype(float)
    X["rest"] = pd.to_numeric(x["team_rest"], errors="coerce").fillna(med_rest).clip(0, 30)
    X["rest_diff"] = pd.to_numeric(x["rest_diff"], errors="coerce").fillna(0.0).clip(-30, 30)
    X["rest_short"] = x["team_rest_short_le6"].astype(float)
    X["rest_8_11"] = x["team_rest_8_11"].astype(float)
    X["rest_10_12"] = x["team_rest_10_12"].astype(float)
    X["rest_ge14"] = x["team_rest_ge14"].astype(float)
    X["prev_m"] = pd.to_numeric(x["team_prev_margin"], errors="coerce").fillna(0.0).clip(-70, 70)
    X["prev_missing"] = pd.to_numeric(x["team_prev_margin"], errors="coerce").isna().astype(float)
    X["l4_m"] = pd.to_numeric(x["team_l4_margin"], errors="coerce").fillna(0.0).clip(-70, 70)
    X["pbr"] = pd.to_numeric(x["team_pbr"], errors="coerce").fillna(0.5).clip(0, 1)
    X["pwr"] = pd.to_numeric(x["team_pwr"], errors="coerce").fillna(0.5).clip(0, 1)
    X["pclose"] = pd.to_numeric(x["team_pclose"], errors="coerce").fillna(0.5).clip(0, 1)
    X["prev_blowout21"] = x["team_prev_blowout21"].astype(float)
    X["prev_close7"] = x["team_prev_close7"].astype(float)
    X["dense_3in14"] = x["dense_3in14_team"].astype(float)
    X["week"] = pd.to_numeric(x["week"], errors="coerce").fillna(med_week).clip(0, 20)
    X["neutral"] = x["neutral"].astype(float)
    X["conf_game"] = x["conf_game"].astype(float)
    X["fbs_game"] = x["fbs_game"].astype(float)
    X["n_tick"] = pd.to_numeric(x["n_tickers_game"], errors="coerce").fillna(med_n_tick).clip(0, 50)
    X["alt_dist"] = pd.to_numeric(x["alt_dist"], errors="coerce").fillna(med_alt).clip(0, 50)
    X["ranked"] = x["team_ranked"].astype(float)
    X["top10"] = x["team_top10"].astype(float)
    return X.to_numpy(dtype=float)

X_all = model_X(d)
y_all = d["hit"].to_numpy(dtype=float)
folds = d["fold"].to_numpy()
SC = np.zeros(len(d), dtype=float)  # OOS score: -1 where not OOS
OOS = np.zeros(len(d), dtype=bool)


def fit_predict(train_mask, test_mask):
    Xtr, ytr = X_all[train_mask], y_all[train_mask]
    mu = Xtr.mean(axis=0); sd = Xtr.std(axis=0); sd[sd < 1e-9] = 1.0
    Ztr = (Xtr - mu) / sd; Zte = (X_all[test_mask] - mu) / sd
    clf = LogisticRegression(C=0.5, max_iter=3000, solver="lbfgs")
    clf.fit(Ztr, ytr)
    return clf.predict_proba(Zte)[:, 1]


# Fold chain: F1 -> F2, F1+F2 -> F3
m_f1 = folds == "F1"; m_f2 = folds == "F2"; m_f3 = folds == "F3"
SC[m_f2] = fit_predict(m_f1, m_f2); OOS[m_f2] = True
SC[m_f3] = fit_predict(m_f1 | m_f2, m_f3); OOS[m_f3] = True
d["model_score_oos"] = np.where(OOS, SC, np.nan)
print("OOS rows", int(OOS.sum()), "F2", int(m_f2.sum()), "F3", int(m_f3.sum()))
for fname, msk in [("F2", m_f2), ("F3", m_f3)]:
    ssf = d[msk]
    print(fname, "OOS score quantiles", np.round(np.quantile(SC[msk], [0.1, 0.25, 0.5, 0.75, 0.9]), 3),
          "hit/ask", round(float(ssf["hit"].mean()), 4), round(float(ssf["ask"].mean()), 4))

# OOS decile table
oos_rows = []
for fname, msk in [("F2", m_f2), ("F3", m_f3), ("F2+F3", m_f2 | m_f3)]:
    idx = np.where(msk)[0]
    sc = SC[idx]
    if len(idx) == 0:
        continue
    qs = np.quantile(sc, np.linspace(0, 1, 11))
    bin_id = np.clip(np.searchsorted(qs[1:-1], sc, side="right"), 0, 9)
    sub = d.iloc[idx].copy(); sub["dec"] = bin_id
    for b in range(10):
        sb = sub[sub["dec"] == b]
        if len(sb) == 0:
            continue
        oos_rows.append({
            "fold": fname, "decile": b + 1, "n": int(len(sb)),
            "score_mean": float(sc[bin_id == b].mean()),
            "hit": float(sb["hit"].mean()), "ask": float(sb["ask"].mean()),
            "mid": float(sb["mid"].mean()),
            "edge": float(sb["hit"].mean() - sb["ask"].mean()),
            "edge_mid": float(sb["hit"].mean() - sb["mid"].mean()),
            "model_p_mean": float(sb["model_p_leg"].mean()) if sb["model_p_leg"].notna().any() else None,
            "safety_mean": float(sb["safety_pts"].mean()) if sb["safety_pts"].notna().any() else None,
        })
oos_df = pd.DataFrame(oos_rows)
oos_df.to_csv(os.path.join(OUT, "model_oos_deciles_039R3.csv"), index=False)

# thresholds for model-rank rule masks from the OOS predicted-score distribution (unsupervised: no outcome use)
oos_sc = SC[OOS]
thr90 = float(np.quantile(oos_sc, 0.90))
thr75 = float(np.quantile(oos_sc, 0.75))
thr25 = float(np.quantile(oos_sc, 0.25))
thr10 = float(np.quantile(oos_sc, 0.10))
print("OOS score thresholds q10/25/75/90", round(thr10,3), round(thr25,3), round(thr75,3), round(thr90,3))

# ---------------------------------------------------------------------------
# NEW R3 variant masks
# ---------------------------------------------------------------------------
variants = []

def add(name, fam_, fn):
    variants.append((name, fam_, fn))


def opt(sr, lo=None, hi=None):
    m = sr.notna()
    if lo is not None:
        m &= sr >= lo
    if hi is not None:
        m &= sr <= hi
    return m


# --- Family A: safety_pts (signed cushion vs real pregame line) ---
for t in (1, 2, 3, 5, 7, 10, 14, 21):
    add(f"safety_ge{t}", "safety", lambda x, t=t: opt(x["safety_pts"], lo=t))
for t in (-1, -2, -3, -5, -7, -10, -14):
    add(f"safety_le{t}", "safety", lambda x, t=t: opt(x["safety_pts"], hi=t))
for fam_ in ("Spread", "Total", "ML"):
    for t in (2, 5, 10, 14):
        add(f"safety_ge{t}|{fam_}", "safety", lambda x, t=t, f=fam_: (x["stat_family"] == f) & opt(x["safety_pts"], lo=t))
    for t in (-2, -5, -10):
        add(f"safety_le{t}|{fam_}", "safety", lambda x, t=t, f=fam_: (x["stat_family"] == f) & opt(x["safety_pts"], hi=t))
for sd in ("yes", "no"):
    for t in (3, 5, 7, 10, 14):
        add(f"safety_ge{t}|side_{sd}", "safety", lambda x, t=t, s=sd: (x["side"] == s) & opt(x["safety_pts"], lo=t))
    for t in (-3, -5, -7, -10):
        add(f"safety_le{t}|side_{sd}", "safety", lambda x, t=t, s=sd: (x["side"] == s) & opt(x["safety_pts"], hi=t))
for fam_ in ("Spread", "Total"):
    for sd in ("yes", "no"):
        for t in (3, 5, 10):
            add(f"safety_ge{t}|{fam_}|side_{sd}", "safety",
                lambda x, t=t, f=fam_, s=sd: (x["stat_family"] == f) & (x["side"] == s) & opt(x["safety_pts"], lo=t))
        for t in (-3, -5, -10):
            add(f"safety_le{t}|{fam_}|side_{sd}", "safety",
                lambda x, t=t, f=fam_, s=sd: (x["stat_family"] == f) & (x["side"] == s) & opt(x["safety_pts"], hi=t))
for t in (0.05, 0.10, 0.15, 0.20):
    add(f"safety_rel_ge{t}", "safety", lambda x, t=t: opt(x["safety_rel"], lo=t))
for t in (-0.05, -0.10, -0.15):
    add(f"safety_rel_le{t}", "safety", lambda x, t=t: opt(x["safety_rel"], hi=t))
add("safety_eq_market_abs_le1", "safety", lambda x: opt(x["safety_pts"], lo=-1, hi=1))
add("safety_eq0", "safety", lambda x: opt(x["safety_pts"], lo=0, hi=0))
add("pit_unmatched", "safety", lambda x: ~x["pit_matched"])

# --- Family B: normal-approx model probability / edge ---
for t in (0.90, 0.93, 0.95, 0.96, 0.97, 0.98, 0.99):
    add(f"model_p_ge{t}", "model_p", lambda x, t=t: opt(x["model_p_leg"], lo=t))
for t in (0.0, 0.02, 0.03, 0.05, 0.07, 0.10):
    add(f"model_edge_ge{t}", "model_p", lambda x, t=t: opt(x["model_edge"], lo=t))
for t in (-0.02, -0.05, -0.10):
    add(f"model_edge_le{t}", "model_p", lambda x, t=t: opt(x["model_edge"], hi=t))
for fam_ in ("Spread", "Total", "ML"):
    add(f"model_p_ge0.95|{fam_}", "model_p", lambda x, f=fam_: (x["stat_family"] == f) & opt(x["model_p_leg"], lo=0.95))
    add(f"model_edge_ge0.03|{fam_}", "model_p", lambda x, f=fam_: (x["stat_family"] == f) & opt(x["model_edge"], lo=0.03))
    add(f"model_edge_le-0.03|{fam_}", "model_p", lambda x, f=fam_: (x["stat_family"] == f) & opt(x["model_edge"], hi=-0.03))
for sd in ("yes", "no"):
    add(f"model_p_ge0.95|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_p_leg"], lo=0.95))
    add(f"model_edge_ge0.03|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_edge"], lo=0.03))
    add(f"model_edge_le-0.03|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_edge"], hi=-0.03))

# --- Family C: safety/model interactions with context (pregame-knowable) ---
prim = {
    "safety_ge3": lambda x: opt(x["safety_pts"], lo=3),
    "safety_ge5": lambda x: opt(x["safety_pts"], lo=5),
    "safety_ge10": lambda x: opt(x["safety_pts"], lo=10),
    "safety_le-5": lambda x: opt(x["safety_pts"], hi=-5),
    "model_edge_ge0.03": lambda x: opt(x["model_edge"], lo=0.03),
    "model_edge_le-0.03": lambda x: opt(x["model_edge"], hi=-0.03),
    "model_p_ge0.95": lambda x: opt(x["model_p_leg"], lo=0.95),
}
cuts = {
    "Spread": lambda x: x["stat_family"] == "Spread",
    "Total": lambda x: x["stat_family"] == "Total",
    "side_no": lambda x: x["side"] == "no",
    "side_yes": lambda x: x["side"] == "yes",
    "quote60": lambda x: x["quote60"],
    "ask_ge92": lambda x: x["ask"] >= 0.92,
    "ask_le88": lambda x: x["ask"] <= 0.88,
    "width_le1": lambda x: x["width_le1"],
    "rest_short_le6": lambda x: x["team_rest_short_le6"],
    "rest_10_12": lambda x: x["team_rest_10_12"],
    "rest_ge14": lambda x: x["team_rest_ge14"],
    "prev_blowout21": lambda x: x["is_team"] & x["team_prev_blowout21"],
    "prev_close7": lambda x: x["is_team"] & x["team_prev_close7"],
    "dense_3in14": lambda x: x["dense_3in14_team"],
    "pit_total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    "pit_spread_ge14": lambda x: x["pit_matched"] & (x["abs_spread"] >= 14),
    "fav": lambda x: x["team_is_fav"],
    "dog": lambda x: x["team_is_dog"],
}
for pn, pf in prim.items():
    for cn, cf in cuts.items():
        add(f"{pn}|{cn}", "safety_x", lambda x, a=pf, b=cf: a(x) & b(x))

# --- Family D: market micro structure (ask rank / min / max in game) ---
add("ask_pct_game_le0.25", "micro", lambda x: x["ask_pct_game"] <= 0.25)
add("ask_pct_game_le0.50", "micro", lambda x: x["ask_pct_game"] <= 0.50)
add("ask_pct_game_ge0.75", "micro", lambda x: x["ask_pct_game"] >= 0.75)
add("ask_pct_game_ge0.90", "micro", lambda x: x["ask_pct_game"] >= 0.90)
add("ask_is_game_min", "micro", lambda x: x["ask_is_game_min"])
add("ask_is_game_max", "micro", lambda x: x["ask_is_game_max"])
add("ask_above_game_mean_2c", "micro", lambda x: x["ask_minus_game_mean"] >= 0.02)
add("ask_below_game_mean_2c", "micro", lambda x: x["ask_minus_game_mean"] <= -0.02)
add("total_at_pit_line", "micro", lambda x: x["total_at_pit_line"])
add("total_within3_pit", "micro", lambda x: x["total_within3_pit"])
add("total_above_pit_ge5", "micro", lambda x: x["total_above_pit_ge5"])
add("total_below_pit_ge5", "micro", lambda x: x["total_below_pit_ge5"])
add("total_at_pit_line|side_no", "micro", lambda x: x["total_at_pit_line"] & (x["side"] == "no"))
add("total_at_pit_line|side_yes", "micro", lambda x: x["total_at_pit_line"] & (x["side"] == "yes"))
add("total_above_pit_ge5|side_yes", "micro", lambda x: x["total_above_pit_ge5"] & (x["side"] == "yes"))
add("total_below_pit_ge5|side_yes", "micro", lambda x: x["total_below_pit_ge5"] & (x["side"] == "yes"))

# --- Family E: rest / form new masks and interactions ---
rest_prims = {
    "team_rest_10_12": lambda x: x["team_rest_10_12"],
    "team_rest_short_le6": lambda x: x["team_rest_short_le6"],
    "team_rest_ge14": lambda x: x["team_rest_ge14"],
    "short_after_loss": lambda x: x["short_after_loss"],
    "dense_3in14": lambda x: x["dense_3in14_team"],
}
rest_cuts = {
    "side_no": lambda x: x["side"] == "no",
    "side_yes": lambda x: x["side"] == "yes",
    "Spread": lambda x: x["stat_family"] == "Spread",
    "Total": lambda x: x["stat_family"] == "Total",
    "ML": lambda x: x["stat_family"] == "ML",
    "quote60": lambda x: x["quote60"],
    "ask_ge92": lambda x: x["ask"] >= 0.92,
    "fav": lambda x: x["team_is_fav"],
    "dog": lambda x: x["team_is_dog"],
    "pos_home": lambda x: x["pos_home"],
    "pos_away": lambda x: x["pos_away"],
    "prev_close7": lambda x: x["team_prev_close7"],
    "prev_blowout21": lambda x: x["team_prev_blowout21"],
}
for pn, pf in rest_prims.items():
    for cn, cf in rest_cuts.items():
        add(f"{pn}|{cn}", "rest_x", lambda x, a=pf, b=cf: a(x) & b(x))
add("both_rested_ge10", "rest_x", lambda x: (x["min_rest"] >= 10))
add("both_rested_ge10|side_no", "rest_x", lambda x: (x["min_rest"] >= 10) & (x["side"] == "no"))
add("both_rested_ge10|Total", "rest_x", lambda x: (x["min_rest"] >= 10) & (x["stat_family"] == "Total"))
add("rest_diff_ge7|side_no", "rest_x", lambda x: x["is_team"] & (x["rest_diff"] >= 7) & (x["side"] == "no"))
add("rest_diff_le-7|side_no", "rest_x", lambda x: x["is_team"] & (x["rest_diff"] <= -7) & (x["side"] == "no"))

# --- Family F: OOS model ranking rules (evaluated on OOS rows F2+F3 only) ---
add("MODEL_oos_top10pct", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] >= thr90))
add("MODEL_oos_top25pct", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] >= thr75))
add("MODEL_oos_bottom25pct", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] <= thr25))
add("MODEL_oos_bottom10pct", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] <= thr10))
add("MODEL_oos_top10pct|side_no", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] >= thr90) & (x["side"] == "no"))
add("MODEL_oos_top10pct|side_yes", "model_rank", lambda x: x["model_score_oos"].notna() & (x["model_score_oos"] >= thr90) & (x["side"] == "yes"))

# --- Family B2: additional model_p / model_edge thresholds + interactions ---
for t in (0.85, 0.88, 0.89, 0.91, 0.92, 0.94):
    add(f"model_p_ge{t}", "model_p", lambda x, t=t: opt(x["model_p_leg"], lo=t))
for t in (0.85, 0.88):
    add(f"model_p_le{t}", "model_p", lambda x, t=t: opt(x["model_p_leg"], hi=t))
add("model_p_0.90_0.95", "model_p", lambda x: opt(x["model_p_leg"], lo=0.90, hi=0.95))
for t in (-0.05, -0.02, -0.01, 0.01):
    add(f"model_edge_ge{t}", "model_p", lambda x, t=t: opt(x["model_edge"], lo=t))
for t in (-0.01, -0.02):
    add(f"model_edge_le{t}", "model_p", lambda x, t=t: opt(x["model_edge"], hi=t))
add("model_edge_abs_le0.02", "model_p", lambda x: opt(x["model_edge"], lo=-0.02, hi=0.02))
for fam_ in ("Spread", "Total"):
    for t in (0.90, 0.92):
        add(f"model_p_ge{t}|{fam_}", "model_p", lambda x, t=t, f=fam_: (x["stat_family"] == f) & opt(x["model_p_leg"], lo=t))
    add(f"model_edge_le-0.02|{fam_}", "model_p", lambda x, f=fam_: (x["stat_family"] == f) & opt(x["model_edge"], hi=-0.02))
    add(f"model_edge_ge0.02|{fam_}", "model_p", lambda x, f=fam_: (x["stat_family"] == f) & opt(x["model_edge"], lo=0.02))
for sd in ("yes", "no"):
    add(f"model_p_ge0.90|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_p_leg"], lo=0.90))
    add(f"model_edge_le-0.02|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_edge"], hi=-0.02))
    add(f"model_edge_ge0.02|side_{sd}", "model_p", lambda x, s=sd: (x["side"] == s) & opt(x["model_edge"], lo=0.02))

# --- Family C2: safety/model thresholds x more context ---
prim2 = {
    "safety_ge18": lambda x: opt(x["safety_pts"], lo=18),
    "safety_ge20": lambda x: opt(x["safety_pts"], lo=20),
    "safety_ge22": lambda x: opt(x["safety_pts"], lo=22),
    "safety_7_14": lambda x: opt(x["safety_pts"], lo=7, hi=14),
    "model_p_ge0.90": lambda x: opt(x["model_p_leg"], lo=0.90),
    "model_edge_le-0.02": lambda x: opt(x["model_edge"], hi=-0.02),
    "model_edge_ge0.02": lambda x: opt(x["model_edge"], lo=0.02),
}
cuts2 = {
    "Spread": lambda x: x["stat_family"] == "Spread",
    "Total": lambda x: x["stat_family"] == "Total",
    "side_no": lambda x: x["side"] == "no",
    "side_yes": lambda x: x["side"] == "yes",
    "quote60": lambda x: x["quote60"],
    "quote30": lambda x: x["quote30"],
    "ask_ge92": lambda x: x["ask"] >= 0.92,
    "ask_le88": lambda x: x["ask"] <= 0.88,
    "width_le1": lambda x: x["width_le1"],
    "rest_short_le6": lambda x: x["team_rest_short_le6"],
    "rest_10_12": lambda x: x["team_rest_10_12"],
    "rest_ge14": lambda x: x["team_rest_ge14"],
    "prev_blowout21": lambda x: x["is_team"] & x["team_prev_blowout21"],
    "prev_close7": lambda x: x["is_team"] & x["team_prev_close7"],
    "dense_3in14": lambda x: x["dense_3in14_team"],
    "pit_total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    "pit_spread_ge14": lambda x: x["pit_matched"] & (x["abs_spread"] >= 14),
    "fav": lambda x: x["team_is_fav"],
    "dog": lambda x: x["team_is_dog"],
    "weekday_sat": lambda x: x["weekday_sat"],
}
for pn, pf in prim2.items():
    for cn, cf in cuts2.items():
        add(f"{pn}|{cn}", "safety_x", lambda x, a=pf, b=cf: a(x) & b(x))

# --- Family E2: extra rest context ---
add("team_rest_10_12|ask_le88", "rest_x", lambda x: x["team_rest_10_12"] & (x["ask"] <= 0.88))
add("team_rest_10_12|weekday_sat", "rest_x", lambda x: x["team_rest_10_12"] & x["weekday_sat"])
add("team_rest_10_12|fbs_game", "rest_x", lambda x: x["team_rest_10_12"] & x["fbs_game"])
add("team_rest_10_12|conf_game", "rest_x", lambda x: x["team_rest_10_12"] & x["conf_game"])
add("team_rest_10_12|quote30", "rest_x", lambda x: x["team_rest_10_12"] & x["quote30"])
add("short_after_loss|pos_away", "rest_x", lambda x: x["short_after_loss"] & x["pos_away"])
add("short_after_loss|weekday_sat", "rest_x", lambda x: x["short_after_loss"] & x["weekday_sat"])
add("team_rest_ge14|side_no", "rest_x", lambda x: x["team_rest_ge14"] & (x["side"] == "no"))
add("team_rest_ge14|Total", "rest_x", lambda x: x["team_rest_ge14"] & (x["stat_family"] == "Total"))
add("team_rest_short_le6|side_no", "rest_x", lambda x: x["team_rest_short_le6"] & (x["side"] == "no"))
add("team_rest_short_le6|doc_no", "rest_x", lambda x: x["team_rest_short_le6"] & (x["side"] == "no"))

# ---------------------------------------------------------------------------
# Dedup: internal hash + prior 039-R2 / 039-R2refill3 mask hashes + signature
# ---------------------------------------------------------------------------
prior_hashes = set()
for pth in [
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_ncaaf_G_minu_work", "ledger_new_039R2_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_refill3_ncaaf_G_minu_work", "ledger_new_039R3_NCAAF.csv"),
]:
    if os.path.exists(pth):
        try:
            px = pd.read_csv(pth)
            if "mask_hash" in px.columns:
                prior_hashes |= set(px["mask_hash"].dropna().astype(str))
        except Exception as e:
            print("hash load error", pth, repr(e))

prior_sigs = set()
for pth in [
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039_ncaaf_G_minutes_rest_work", "ledger_new_039_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_ncaaf_G_minu_work", "ledger_new_039R2_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_refill3_ncaaf_G_minu_work", "ledger_new_039R3_NCAAF.csv"),
]:
    if os.path.exists(pth):
        try:
            px = pd.read_csv(pth)
            for _, r in px.iterrows():
                if pd.notna(r.get("n")) and r.get("n", 0) > 0:
                    prior_sigs.add((int(r["n"]), int(r.get("dates", -1)), int(r.get("games", -1)),
                                    round(float(r.get("hit", -1)), 6), round(float(r.get("ask", -1)), 6),
                                    round(float(r.get("mid", -1)), 6)))
        except Exception as e:
            print("sig load error", pth, repr(e))
print("prior hashes", len(prior_hashes), "prior sigs", len(prior_sigs))

uniq = []
seen = {}
dup_internal = 0
dup_prior = 0
dup_sig = 0
for name, fam_, fn in variants:
    try:
        m = pd.Series(fn(d), index=d.index).fillna(False).astype(bool).to_numpy()
    except Exception as e:
        print("MASK ERROR", name, repr(e))
        m = np.zeros(len(d), dtype=bool)
    h = hashlib.md5(np.packbits(m).tobytes()).hexdigest()
    if h in seen:
        dup_internal += 1
        continue
    if h in prior_hashes:
        dup_prior += 1
        continue
    # quick signature check on evaluated result occurs later; keep now
    seen[h] = name
    uniq.append((name, fam_, fn, h))

# Evaluate
rows = []
for name, fam_, fn, h in uniq:
    mask = pd.Series(fn(d), index=d.index).fillna(False).astype(bool)
    r = eval_mask(d, mask, name, fam_)
    sig = (int(r["n"]), int(r["dates"]), int(r["games"]),
           round(float(r["hit"]), 6) if pd.notna(r["hit"]) else -1,
           round(float(r["ask"]), 6) if pd.notna(r["ask"]) else -1,
           round(float(r["mid"]), 6) if pd.notna(r["mid"]) else -1)
    if r["n"] >= 100 and sig in prior_sigs:
        dup_sig += 1
        continue
    r["mask_hash"] = h
    rows.append(r)
led = pd.DataFrame(rows)
ev = led[led["evaluable"] == True].copy().reset_index(drop=True)
m_new = len(ev)
if m_new:
    ev["q_bh_new"] = bh_q(ev["p_cons"].values)
else:
    ev["q_bh_new"] = []
ev["bh_pass"] = ev["q_bh_new"] <= 0.10
ev["bonf_new_pass"] = ev["p_cons"] <= 0.05 / max(m_new, 1)
ev["bonf_combined_pass"] = ev["p_cons"] <= 0.05 / max(m_new + PRIOR_NCAAF_VARIANTS, 1)
ev["disc_pass"] = ev["bh_pass"] & ev["bonf_new_pass"] & ev["fold_ok"]
ev["tier"] = np.where(ev["edge"] >= 0, "KEEP", "AVOID")
ev["verdict"] = np.where(ev["disc_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
if m_new:
    led = led.merge(ev[["cell", "family", "q_bh_new", "bh_pass", "bonf_new_pass", "bonf_combined_pass",
                         "disc_pass", "tier", "verdict"]], on=["cell", "family"], how="left")
led.to_csv(os.path.join(OUT, "ledger_new_039R3right_NCAAF.csv"), index=False)
ev.to_csv(os.path.join(OUT, "ledger_new_039R3right_NCAAF_evaluable.csv"), index=False)
print("variants defined/unique/eval", len(variants), len(uniq), m_new,
      "dup_internal", dup_internal, "dup_prior_hash", dup_prior, "dup_sig", dup_sig)
print("by family eval", ev["family"].value_counts().to_dict() if m_new else {})
print("bh/bonf/bonf_comb/fold_ok/disc",
      int(ev["bh_pass"].sum()) if m_new else 0,
      int(ev["bonf_new_pass"].sum()) if m_new else 0,
      int(ev["bonf_combined_pass"].sum()) if m_new else 0,
      int(ev["fold_ok"].sum()) if m_new else 0,
      int(ev["disc_pass"].sum()) if m_new else 0)
if m_new:
    print("top KEEP:")
    for r in ev[ev["tier"] == "KEEP"].sort_values("edge", ascending=False).head(12).itertuples():
        print("  ", r.cell, r.n, round(r.hit, 4), round(r.ask, 4), round(r.edge, 4), round(r.p_cons, 5), r.fold_ok, r.disc_pass)
    print("top AVOID:")
    for r in ev[ev["tier"] == "AVOID"].sort_values("edge").head(12).itertuples():
        print("  ", r.cell, r.n, round(r.hit, 4), round(r.ask, 4), round(r.edge, 4), round(r.p_cons, 5), r.fold_ok, r.disc_pass)

# ---------------------------------------------------------------------------
# Right-side / calibration descriptive bins
# ---------------------------------------------------------------------------
bin_rows = []
def add_bin(block, label, sub):
    if len(sub) == 0:
        return
    bin_rows.append({
        "block": block, "bin": label, "n": int(len(sub)),
        "hit": float(sub["hit"].mean()), "ask": float(sub["ask"].mean()),
        "mid": float(sub["mid"].mean()),
        "gap_vs_ask": float(sub["hit"].mean() - sub["ask"].mean()),
        "gap_vs_mid": float(sub["hit"].mean() - sub["mid"].mean()),
        "dates": int(sub["date"].nunique()), "games": int(sub["game_key"].nunique()),
        "side_yes_share": float((sub["side"] == "yes").mean()),
    })

for fam_ in ("Spread", "Total", "ML"):
    for sd in ("yes", "no"):
        ssf = d[(d["stat_family"] == fam_) & (d["side"] == sd)]
        for lo, hi, lab in [(0.85, 0.88, "85-88"), (0.88, 0.91, "88-91"), (0.91, 0.93, "91-93"), (0.93, 0.951, "93-95")]:
            add_bin(f"family_side_ask={fam_}|{sd}", lab, ssf[(ssf["ask"] >= lo) & (ssf["ask"] < hi)])
for fam_ in ("Spread", "Total", "ML"):
    ssf = d[d["stat_family"] == fam_]
    for lo, hi, lab in [(-100, -7, "<=-7"), (-7, -3, "-7..-3"), (-3, -1, "-3..-1"), (-1, 1, "-1..1"),
                        (1, 3, "1..3"), (3, 7, "3..7"), (7, 14, "7..14"), (14, 100, ">=14")]:
        add_bin(f"safety={fam_}", lab, ssf[(ssf["safety_pts"] >= lo) & (ssf["safety_pts"] < hi)])
for sd in ("yes", "no"):
    ssf = d[d["side"] == sd]
    for lo, hi, lab in [(-100, -7, "<=-7"), (-7, -3, "-7..-3"), (-3, 0, "-3..0"), (0, 3, "0..3"),
                        (3, 7, "3..7"), (7, 14, "7..14"), (14, 100, ">=14")]:
        add_bin(f"safety_by_side={sd}", lab, ssf[(ssf["safety_pts"] >= lo) & (ssf["safety_pts"] < hi)])
for lo, hi, lab in [(0.5, 0.9, "<0.90"), (0.9, 0.95, "0.90-0.95"), (0.95, 0.98, "0.95-0.98"),
                    (0.98, 0.995, "0.98-0.995"), (0.995, 1.01, ">=0.995")]:
    add_bin("model_p", lab, d[(d["model_p_leg"] >= lo) & (d["model_p_leg"] < hi)])
for lo, hi, lab in [(-1, -0.03, "<=-0.03"), (-0.03, 0, "-0.03..0"), (0, 0.03, "0..0.03"),
                    (0.03, 0.07, "0.03..0.07"), (0.07, 1, ">=0.07")]:
    add_bin("model_edge", lab, d[(d["model_edge"] >= lo) & (d["model_edge"] < hi)])
for lo, hi, lab in [(0, 5.9, "<=5d"), (6, 6.9, "6d"), (7, 7.9, "7d"), (8, 9.9, "8-9d"),
                    (10, 12.9, "10-12d"), (13, 13.9, "13d"), (14, 100, ">=14d")]:
    add_bin("team_rest", lab, d[d["is_team"] & (d["team_rest"] >= lo) & (d["team_rest"] <= hi)])
for lab, mk in [("Spread", d["stat_family"] == "Spread"), ("Total", d["stat_family"] == "Total"),
                ("ML", d["stat_family"] == "ML"), ("ALL", pd.Series(True, index=d.index))]:
    add_bin("overall_family", lab, d[mk])
bins_df = pd.DataFrame(bin_rows)
bins_df.to_csv(os.path.join(OUT, "right_side_bins_039R3.csv"), index=False)

# ex-post blowout descriptive (outcome-conditioned, not pregame)
ex_rows = []
sub = d[d["actual_completed"]].copy()
for lbl, mk in [("actual_blowout21", sub["actual_blowout21"]), ("actual_close7", sub["actual_close7"]),
                ("actual_all", pd.Series(True, index=sub.index))]:
    ss = sub[mk]
    for fam_ in ("ALL", "Spread", "Total", "ML"):
        for sd in ("ALL", "no", "yes"):
            ff = ss if fam_ == "ALL" else ss[ss["stat_family"] == fam_]
            ff = ff if sd == "ALL" else ff[ff["side"] == sd]
            if len(ff) == 0:
                continue
            ex_rows.append({
                "ex_post_group": lbl, "stat_family": fam_, "side": sd, "n": int(len(ff)),
                "hit": float(ff["hit"].mean()), "ask": float(ff["ask"].mean()),
                "mid": float(ff["mid"].mean()),
                "gap_vs_ask": float(ff["hit"].mean() - ff["ask"].mean()),
                "gap_vs_mid": float(ff["hit"].mean() - ff["mid"].mean()),
            })
pd.DataFrame(ex_rows).to_csv(os.path.join(OUT, "ex_post_blowout_039R3.csv"), index=False)

# ---------------------------------------------------------------------------
# Red-team prior candidate rules under new cuts
# ---------------------------------------------------------------------------
R1 = {
    "RT_039R1_frozen_KEEP_rest8_11_line8_14": lambda x: (x["team_rest"].between(8, 11)) & (x["stat_family"] == "Spread") & (x["leg_line"].between(8, 14)),
    "RT_039R1_frozen_AVOID_Total_wgt5c_maxrest_le7": lambda x: (x["stat_family"] == "Total") & (x["width"] > 0.0501) & (x["max_rest"] <= 7),
    "RT_033R2_KEEP_Spread_linele7_no_60m_w1": lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101),
    "RT_033R3_KEEP_above_pos_away": lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101) & (x["pos"] == "away"),
    "RT_033R3_AVOID_tickers7_10": lambda x: (x["n_tickers_game"] >= 7) & (x["n_tickers_game"] <= 10),
    "RT_033R3_AVOID_sideyes_widthgt5": lambda x: (x["side"] == "yes") & (x["width"] > 0.05),
    "RT_034R3_AVOID_ask93_94_Spread_no_away_l14_weak": lambda x: (x["ask"] >= 0.93) & (x["ask"] <= 0.94) & (x["stat_family"] == "Spread") & (x["side"] == "no") & (x["pos"] == "away") & (x["leg_line"] <= 14) & x["team_weaker_wp"],
    "RT_035R3_KEEP_away_60_narrow": lambda x: (x["stat_family"] == "Spread") & (x["quote"] == 60) & (x["width"] <= 0.0101) & (x["pos"] == "away"),
    "RT_035R3_AVOID_Spread_30m_narrow": lambda x: (x["stat_family"] == "Spread") & (x["quote"] == 30) & (x["width"] <= 0.0101),
    "RT_038R1_KEEP_P4_sideyes_total66_70": lambda x: (x["conf_tier"] == "P4") & (x["side"] == "yes") & (x["game_total_k"] >= 66) & (x["game_total_k"] <= 70),
    "RT_038R2_KEEP_homeRanked_awayLeg": lambda x: (x["rank_struct"] == "home_ranked") & (x["pos"] == "away"),
    "RT_038_AVOID_tickers5_10": lambda x: (x["n_tickers_game"] >= 5) & (x["n_tickers_game"] <= 10),
    "RT_039R2_KEEP_dog_big_ge14_pos_home": lambda x: (x["pos"] == "home") & x["team_is_dog"] & (x["abs_spread"] >= 14),
    "RT_039R2_KEEP_implied_le17_pos_home": lambda x: (x["pos"] == "home") & (x["team_implied_total"] <= 17),
    "RT_039R2_KEEP_prev_blowout21_total_le45": lambda x: x["is_team"] & (x["team_prev_margin"].abs() >= 21) & x["pit_matched"] & (x["total_line"] <= 45),
    "RT_039R2_KEEP_spread_gap_ge10_quote60": lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 10) & (x["quote"] == 60),
    "RT_039R2refill3_KEEP_team_top10_quote60": lambda x: x["team_top10"] & (x["quote"] == 60),
    "RT_039R2refill3_KEEP_rest_team_10_12": lambda x: x["team_rest_10_12"],
    "RT_039R2refill3_AVOID_short_after_loss": lambda x: x["short_after_loss"],
    "RT_ALL_NCAAF": lambda x: pd.Series(True, index=x.index),
}
new_cuts = {
    "safety_ge5": lambda x: opt(x["safety_pts"], lo=5),
    "safety_le-5": lambda x: opt(x["safety_pts"], hi=-5),
    "model_edge_ge0.03": lambda x: opt(x["model_edge"], lo=0.03),
    "model_edge_le-0.03": lambda x: opt(x["model_edge"], hi=-0.03),
    "model_p_ge0.95": lambda x: opt(x["model_p_leg"], lo=0.95),
    "model_p_le0.90": lambda x: opt(x["model_p_leg"], hi=0.90),
    "rest_short_le6": lambda x: x["team_rest_short_le6"],
    "rest_10_12": lambda x: x["team_rest_10_12"],
    "rest_ge14": lambda x: x["team_rest_ge14"],
    "prev_close7": lambda x: x["is_team"] & x["team_prev_close7"],
    "prev_blowout21": lambda x: x["is_team"] & x["team_prev_blowout21"],
    "pit_spread_ge14": lambda x: x["pit_matched"] & (x["abs_spread"] >= 14),
    "pit_total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    "quote60": lambda x: x["quote60"],
    "side_no": lambda x: x["side"] == "no",
    "side_yes": lambda x: x["side"] == "yes",
}
rt_rows = []
for rname, rfn in R1.items():
    r = eval_mask(d, rfn(d), rname, "redteam")
    r["rule"] = rname; r["cut"] = "ALL"
    rt_rows.append(r)
    for cname, cfn in new_cuts.items():
        cm = rfn(d) & cfn(d)
        if int(pd.Series(cm).fillna(False).sum()) < 10:
            continue
        r2 = eval_mask(d, cm, f"{rname}|{cname}", "redteam")
        r2["rule"] = rname; r2["cut"] = cname
        rt_rows.append(r2)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(os.path.join(OUT, "redteam_039R3right_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Frozen rule (discovery only) + holdout scoring
# ---------------------------------------------------------------------------
keep_disc = ev[(ev["tier"] == "KEEP") & (ev["disc_pass"])].sort_values("edge", ascending=False) if m_new else pd.DataFrame()
if len(keep_disc):
    top = keep_disc.iloc[0].to_dict()
    sel = "max edge among NEW KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)"
else:
    kbh = ev[(ev["tier"] == "KEEP") & (ev["bh_pass"]) & (ev["fold_ok"])].sort_values("edge", ascending=False) if m_new else pd.DataFrame()
    if len(kbh):
        top = kbh.iloc[0].to_dict()
        sel = "no full discovery pass; frozen max edge NEW KEEP passing BH+fold_ok"
    elif m_new and len(ev[ev["tier"] == "KEEP"]):
        top = ev[ev["tier"] == "KEEP"].sort_values("edge", ascending=False).iloc[0].to_dict()
        sel = "fallback max edge NEW KEEP"
    else:
        top = {"cell": None, "n": 0, "hit": np.nan, "ask": np.nan, "edge": np.nan}
        sel = "no KEEP variant"
frozen = {
    "selection_rule": sel,
    "selected_cell": top.get("cell"),
    "family": top.get("family"),
    "n": int(top.get("n", 0)),
    "hit": float(top.get("hit", np.nan)),
    "ask": float(top.get("ask", np.nan)),
    "edge": float(top.get("edge", np.nan)),
    "p_cons": float(top.get("p_cons", np.nan)) if pd.notna(top.get("p_cons", np.nan)) else None,
    "q_bh_new": float(top.get("q_bh_new", np.nan)) if pd.notna(top.get("q_bh_new", np.nan)) else None,
    "fold_ok": bool(top.get("fold_ok", False)),
    "disc_pass": bool(top.get("disc_pass", False)),
}
with open(os.path.join(OUT, "frozen_rule_039R3right.json"), "w") as f:
    json.dump(frozen, f, indent=2, default=str)

hold_kalshi_n = int(len(hold_official))
real = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
real_cfb = real[real["sport"].astype(str).str.lower() == "cfb"].copy()
real_cfb_hold = int(((real_cfb["placed_date"].astype(str) >= HOLDOUT_DATE) | (real_cfb["is_holdout"] == 1)).sum()) if len(real_cfb) else 0
real_cfb_band = real_cfb[(real_cfb["price"] >= 0.80) & (real_cfb["price"] <= 0.95)]

exp_path = os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv")
exp = pd.read_csv(exp_path)
exn = exp[exp["sport"].astype(str).str.lower() == "ncaaf"].copy()
exn["dt_et"] = pd.to_datetime(exn["time_placed_utc"], utc=True).dt.tz_convert("America/New_York")
exn["slate_date_et"] = exn["dt_et"].dt.strftime("%Y-%m-%d")
hold_supp = exn[exn["slate_date_et"] >= HOLDOUT_DATE].copy()
pre_supp = exn[exn["slate_date_et"] < HOLDOUT_DATE].copy()
settled = hold_supp[hold_supp["leg_result"].isin(["hit", "miss"])].copy()

hold_game_map = {
    "NCAAF:26DEC29HOUORE": "401874426",
    "NCAAF:26DEC30PSUUK": "401874428",
    "NCAAF:26DEC30LOUAUB": "401874427",
}


def make_holdout_features(hs):
    h = hs.copy()
    h["game_id"] = h["game_or_event"].map(hold_game_map)
    h["stat_family"] = np.select(
        [h["market_or_ticker"].astype(str).str.startswith("KXNCAAFSPREAD"),
         h["market_or_ticker"].astype(str).str.startswith("KXNCAAFTEAMTOTAL"),
         h["market_or_ticker"].astype(str).str.startswith("KXNCAAFTOTAL")],
        ["Spread", "TeamTotal", "Total"], default="Other")
    h["side"] = h["side"].astype(str)
    h["ask"] = pd.to_numeric(h["fill_price"], errors="coerce")
    h["bid"] = np.nan; h["mid"] = h["ask"]; h["width"] = np.nan; h["quote"] = np.nan
    h["hit"] = h["leg_result"].map({"hit": 1.0, "miss": 0.0})
    h["date"] = h["slate_date_et"]; h["fold"] = "HOLD"
    code = h["market_or_ticker"].astype(str).str.split("-").str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
    legc = h["market_or_ticker"].astype(str).str.split("-").str[2]
    tok = legc.str.replace(r"\d+$", "", regex=True)
    h["team_tok"] = tok
    h["leg_line"] = pd.to_numeric(legc.str.extract(r"(\d+)$")[0], errors="coerce")
    h["pos"] = np.where([str(a).startswith(str(b)) for a, b in zip(code, tok)], "away",
                        np.where([str(a).endswith(str(b)) for a, b in zip(code, tok)], "home", "na"))
    h["pos"] = np.where(h["stat_family"].isin(["Total", "TeamTotal"]), "na", h["pos"])
    h["kalshi_ticker"] = h["market_or_ticker"]
    h = h.merge(games[["game_id", "h_rest", "a_rest", "h_prev_margin", "a_prev_margin",
                       "h_l4_margin", "a_l4_margin", "h_prior_blowout_rate21", "a_prior_blowout_rate21",
                       "h_prior_win_rate", "a_prior_win_rate", "h_prior_close_rate7", "a_prior_close_rate7",
                       "h_np_7d", "a_np_7d", "h_np_13d", "a_np_13d", "h_np_20d", "a_np_20d",
                       "h_np_27d", "a_np_27d", "h_np_3d", "a_np_3d"]], on="game_id", how="left")
    pos = h["pos"].to_numpy()
    h["team_rest"] = np.where(pos == "home", h["h_rest"], np.where(pos == "away", h["a_rest"], np.nan))
    h["opp_rest"] = np.where(pos == "home", h["a_rest"], np.where(pos == "away", h["h_rest"], np.nan))
    h["team_prev_margin"] = np.where(pos == "home", h["h_prev_margin"], np.where(pos == "away", h["a_prev_margin"], np.nan))
    h["team_l4_margin"] = np.where(pos == "home", h["h_l4_margin"], np.where(pos == "away", h["a_l4_margin"], np.nan))
    h["team_pbr"] = np.where(pos == "home", h["h_prior_blowout_rate21"], np.where(pos == "away", h["a_prior_blowout_rate21"], np.nan))
    h["team_pwr"] = np.where(pos == "home", h["h_prior_win_rate"], np.where(pos == "away", h["a_prior_win_rate"], np.nan))
    h["team_pclose"] = np.where(pos == "home", h["h_prior_close_rate7"], np.where(pos == "away", h["a_prior_close_rate7"], np.nan))
    h["team_n7"] = np.where(pos == "home", h["h_np_7d"], np.where(pos == "away", h["a_np_7d"], np.nan))
    h["team_n13"] = np.where(pos == "home", h["h_np_13d"], np.where(pos == "away", h["a_np_13d"], np.nan))
    h["team_n20"] = np.where(pos == "home", h["h_np_20d"], np.where(pos == "away", h["a_np_20d"], np.nan))
    h["team_n3"] = np.where(pos == "home", h["h_np_3d"], np.where(pos == "away", h["a_np_3d"], np.nan))
    h["rest_diff"] = h["team_rest"] - h["opp_rest"]
    h["min_rest"] = h[["h_rest", "a_rest"]].min(axis=1)
    h["max_rest"] = h[["h_rest", "a_rest"]].max(axis=1)
    h["abs_rest_diff"] = (h["h_rest"] - h["a_rest"]).abs()
    h["pit_matched"] = False
    h["home_spread"] = np.nan; h["total_line"] = np.nan; h["abs_spread"] = np.nan
    h["team_is_fav"] = False; h["team_is_dog"] = False; h["team_implied_total"] = np.nan
    h["safety_pts"] = np.nan; h["safety_rel"] = np.nan; h["model_p_leg"] = np.nan; h["model_edge"] = np.nan
    h["team_rest_short_le6"] = h["pos"].isin(["home", "away"]) & (h["team_rest"] <= 6)
    h["team_rest_10_12"] = h["pos"].isin(["home", "away"]) & h["team_rest"].between(10, 12)
    h["team_rest_ge14"] = h["pos"].isin(["home", "away"]) & (h["team_rest"] >= 14)
    h["team_prev_close7"] = h["team_prev_margin"].abs() <= 7
    h["team_prev_blowout21"] = h["team_prev_margin"].abs() >= 21
    h["short_after_loss"] = h["pos"].isin(["home", "away"]) & (h["team_rest"] <= 6) & (h["team_prev_margin"] < 0)
    h["dense_3in14_team"] = h["pos"].isin(["home", "away"]) & (h["team_n13"] >= 2)
    h["game_total_k"] = np.nan; h["game_spread_k"] = np.nan; h["alt_dist"] = np.nan
    h["n_tickers_game"] = np.nan; h["spread_gap"] = np.nan; h["total_gap"] = np.nan
    h["conf_tier"] = "unknown"; h["rank_struct"] = "none"
    h["team_top10"] = False; h["team_ranked"] = False
    h["quote60"] = False; h["quote30"] = False; h["width_le1"] = False; h["ask_ge90"] = False
    h["pos_home"] = h["pos"] == "home"; h["pos_away"] = h["pos"] == "away"; h["pos_na"] = h["pos"] == "na"
    h["is_team"] = h["pos"].isin(["home", "away"])
    h["side_yes"] = h["side"] == "yes"; h["side_no"] = h["side"] == "no"
    return h


supp_feat = make_holdout_features(hold_supp)
supp_settled_feat = supp_feat[supp_feat["leg_result"].isin(["hit", "miss"])].copy()
frozen_mask_fn = None
if frozen["selected_cell"]:
    for name, fam_, fn, h in uniq:
        if name == frozen["selected_cell"]:
            frozen_mask_fn = fn
            break


def score_hold(dh, label, mask_fn=None):
    mf = mask_fn or frozen_mask_fn
    if dh is None or len(dh) == 0 or mf is None:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": "no rows or no mask"}
    try:
        m = pd.Series(mf(dh), index=dh.index).fillna(False).astype(bool)
    except Exception as e:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": f"mask error: {e}"}
    ss = dh[m]
    if len(ss) == 0:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": "rule matches 0 holdout rows"}
    return {
        "label": label, "n": int(len(ss)),
        "hits": int((ss["leg_result"] == "hit").sum()),
        "hit": float((ss["leg_result"] == "hit").mean()),
        "mean_fill": float(ss["fill_price"].mean()) if ss["fill_price"].notna().any() else None,
        "games": sorted(ss["game_or_event"].dropna().unique().tolist()),
        "dates": sorted(ss["slate_date_et"].dropna().unique().tolist()),
    }


# Also pre-specified rest-only prior rules scored on holdout (descriptive, not tuned)
hold_extra_rules = {
    "rest_team_10_12": lambda x: x["team_rest_10_12"],
    "rest_short_le6": lambda x: x["team_rest_short_le6"],
    "short_after_loss": lambda x: x["short_after_loss"],
    "R1_AVOID_Total_wgt5c_maxrest_le7": lambda x: (x["stat_family"] == "Total") & (x["width"] > 0.0501) & (x["max_rest"] <= 7),
}
holdout_supp = {
    "official_kalshi_rows_ge_2026_12_28": hold_kalshi_n,
    "real_distinct_cfb_rows": int(len(real_cfb)),
    "real_distinct_cfb_rows_ge_holdout_or_flag": real_cfb_hold,
    "real_distinct_cfb_band_n": int(len(real_cfb_band)),
    "real_distinct_cfb_band_hit": float(real_cfb_band["hit"].mean()) if len(real_cfb_band) else None,
    "real_distinct_cfb_band_price": float(real_cfb_band["price"].mean()) if len(real_cfb_band) else None,
    "real_distinct_cfb_band_dates": int(real_cfb_band["placed_date"].nunique()) if len(real_cfb_band) else 0,
    "supp_rows_ge_2026_12_28_ET": int(len(hold_supp)),
    "supp_dates": sorted(hold_supp["slate_date_et"].unique().tolist()) if len(hold_supp) else [],
    "supp_games": sorted(hold_supp["game_or_event"].dropna().unique().tolist()) if len(hold_supp) else [],
    "supp_settled_rows": int(len(settled)),
    "supp_settled_games": sorted(settled["game_or_event"].dropna().unique().tolist()) if len(settled) else [],
    "supp_settled_hit": float((settled["leg_result"] == "hit").mean()) if len(settled) else None,
    "supp_settled_mean_fill": float(settled["fill_price"].mean()) if len(settled) else None,
    "supp_unfinalized_rows": int(len(hold_supp) - len(settled)),
    "holdout_settled_feature_coverage": {
        "n": int(len(supp_settled_feat)),
        "rest_nonnull": int(supp_settled_feat["min_rest"].notna().sum()) if len(supp_settled_feat) else 0,
        "pit_matched": int(supp_settled_feat["pit_matched"].sum()) if len(supp_settled_feat) else 0,
    },
    "frozen_rule_settled_supp_score": score_hold(supp_settled_feat, "settled_holdout_ET"),
    "frozen_rule_all_supp_score": score_hold(supp_feat, "all_holdout_ET"),
    "extra_rule_settled_supp_scores": {k: score_hold(supp_settled_feat, "settled_holdout_ET", fn)
                                        for k, fn in hold_extra_rules.items()},
    "note": "Official NCAAF extracts have 0 rows >=2026-12-28. Supplemental export settled holdout is one game (HOU-ORE, 2026-12-29 ET); pit pregame spread/total unavailable for 12-29/30 games, so pit/safety/model-based rules have 0 evaluable holdout rows.",
}
with open(os.path.join(OUT, "holdout_score_039R3right.json"), "w") as f:
    json.dump(holdout_supp, f, indent=2, default=str)

# pre-holdout supplemental slice (placed 12-23/12-26; NOT holdout; fill prices outside 85-95 ask band mostly)
pre_rows = []
pre_s = pre_supp[pre_supp["slate_date_et"] >= "2026-12-01"].copy()
pre_s["fill_num"] = pd.to_numeric(pre_s["fill_price"], errors="coerce")
pre_s = pre_s[pre_s["leg_result"].isin(["hit", "miss"])]
pre_rows.append({
    "slice": "preholdout_placed_before_12_28_settled",
    "n": int(len(pre_s)), "hit": float((pre_s["leg_result"] == "hit").mean()) if len(pre_s) else None,
    "mean_fill": float(pre_s["fill_num"].mean()) if len(pre_s) else None,
    "side_yes_share": float((pre_s["side"] == "yes").mean()) if len(pre_s) else None,
    "n_fill_ge_085": int((pre_s["fill_num"] >= 0.85).sum()) if len(pre_s) else 0,
    "hit_fill_ge_085": float((pre_s[pre_s["fill_num"] >= 0.85]["leg_result"] == "hit").mean()) if (pre_s["fill_num"] >= 0.85).any() else None,
    "n_dates": int(pre_s["slate_date_et"].nunique()) if len(pre_s) else 0,
    "n_games": int(pre_s["game_or_event"].nunique()) if len(pre_s) else 0,
    "n_fill_ge_085": int((pre_s["fill_num"] >= 0.85).sum()) if len(pre_s) else 0,
    "hit_fill_ge_085": float((pre_s[pre_s["fill_num"] >= 0.85]["leg_result"] == "hit").mean()) if (pre_s["fill_num"] >= 0.85).any() else None,
    "note": "supplemental ticket fills placed 2026-12-23/26 (bowl ML yes mostly, fill 0.52-0.87); not part of official 85-95c pregame extract; descriptive only",
})
pd.DataFrame(pre_rows).to_csv(os.path.join(OUT, "preholdout_supp_slice_039R3.csv"), index=False)

# ---------------------------------------------------------------------------
# Summary JSON + compact multiple-testing ledger
# ---------------------------------------------------------------------------
cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid",
        "p_cons", "q_bh_new", "folds_same", "folds_tested", "fold_ok", "disc_pass", "tier", "verdict"]
def top_table(df, tier, k=15):
    if len(df) == 0 or not (df["tier"] == tier).any():
        return []
    x = df[df["tier"] == tier].sort_values("edge", ascending=(tier == "AVOID")).head(k)
    return x[[c for c in cols if c in x.columns]].to_dict("records")

summary = {
    "lane": "GB200-039-R3 NCAAF G_minutes_rest right-side geometry/model",
    "universe_n": int(len(d)), "dates": int(d["date"].nunique()), "games": int(d["game_key"].nunique()),
    "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
    "baseline_hit": base_hit, "baseline_ask": base_ask, "baseline_mid": base_mid,
    "baseline_edge_vs_ask": base_hit - base_ask, "baseline_edge_vs_mid": base_hit - base_mid,
    "sigma_margin": sigma_margin, "sigma_total": sigma_total,
    "pit_matched_legs": int(d["pit_matched"].sum()), "pit_matched_games": int(d.loc[d["pit_matched"], "game_key"].nunique()),
    "safety_nonnull_legs": int(d["safety_pts"].notna().sum()),
    "safety_by_family_mean": d.groupby("stat_family")["safety_pts"].mean().round(3).to_dict(),
    "model_oos_rows": int(OOS.sum()), "model_oos_deciles": oos_rows,
    "holdout_official_n": hold_kalshi_n,
    "n_variants_defined": int(len(variants)),
    "n_variants_unique_new": int(len(uniq)),
    "n_duplicate_masks_internal": int(dup_internal),
    "n_duplicate_masks_prior_hash": int(dup_prior),
    "n_duplicate_masks_prior_sig": int(dup_sig),
    "n_evaluable": int(m_new),
    "n_by_family_evaluable": ev["family"].value_counts().to_dict() if m_new else {},
    "bh_pass": int(ev["bh_pass"].sum()) if m_new else 0,
    "bonf_new_pass": int(ev["bonf_new_pass"].sum()) if m_new else 0,
    "bonf_combined_pass": int(ev["bonf_combined_pass"].sum()) if m_new else 0,
    "fold_ok": int(ev["fold_ok"].sum()) if m_new else 0,
    "disc_pass": int(ev["disc_pass"].sum()) if m_new else 0,
    "disc_pass_keep": int((ev["disc_pass"] & (ev["tier"] == "KEEP")).sum()) if m_new else 0,
    "disc_pass_avoid": int((ev["disc_pass"] & (ev["tier"] == "AVOID")).sum()) if m_new else 0,
    "verdict_counts": ev["verdict"].value_counts().to_dict() if m_new else {},
    "prior_ncaaf_variants_considered": PRIOR_NCAAF_VARIANTS,
    "top_keep": top_table(ev, "KEEP", 15) if m_new else [],
    "top_avoid": top_table(ev, "AVOID", 15) if m_new else [],
    "frozen_rule": frozen,
    "holdout_supplemental": holdout_supp,
    "right_side_bins": bin_rows,
    "redteam_overall": rt_df[rt_df["cut"] == "ALL"][["rule", "n", "dates", "games", "hit", "ask", "mid", "edge", "p_cons"]].to_dict("records") if len(rt_df) else [],
    "preholdout_supp": pre_rows,
}
with open(os.path.join(OUT, "summary_039R3right_NCAAF.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

with open(os.path.join(OUT, "multiple_testing_ledger_039R3right.jsonl"), "w") as f:
    rec = {
        "recorded_pt": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lane": "GB200-039-R3_ncaaf_G_minutes_rest_right_side",
        "sport": "NCAAF",
        "variants_defined": int(len(variants)),
        "variants_unique_new": int(len(uniq)),
        "duplicates_internal": int(dup_internal),
        "duplicates_prior_hash": int(dup_prior),
        "duplicates_prior_sig": int(dup_sig),
        "variants_evaluable": int(m_new),
        "bh_pass": int(summary["bh_pass"]),
        "bonf_new_pass": int(summary["bonf_new_pass"]),
        "bonf_combined_pass": int(summary["bonf_combined_pass"]),
        "disc_pass": int(summary["disc_pass"]),
        "prior_ncaaf_variants_considered": int(PRIOR_NCAAF_VARIANTS),
        "frozen_cell": frozen["selected_cell"],
        "frozen_n": frozen["n"],
        "frozen_edge": frozen["edge"],
        "research_only": True,
    }
    f.write(json.dumps(rec, default=str) + "\n")

print("DONE. frozen:", frozen)
print("holdout supp:", {k: holdout_supp[k] for k in ["official_kalshi_rows_ge_2026_12_28", "supp_rows_ge_2026_12_28_ET", "supp_settled_rows", "supp_settled_games", "supp_settled_hit", "supp_settled_mean_fill"]})
print("frozen holdout score:", holdout_supp["frozen_rule_settled_supp_score"])
print("extra holdout scores:", {k: {"n": v["n"], "hit": v["hit"]} for k, v in holdout_supp["extra_rule_settled_supp_scores"].items()})
print("redteam overall:")
for r in summary["redteam_overall"]:
    print("  ", r["rule"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), round(r["p_cons"], 5))
