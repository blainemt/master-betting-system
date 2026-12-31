#!/usr/bin/env python3
"""GB200-039-R3 (NCAAF G_minutes_rest) - NEW PIT-form x rest/role/market-gap
variants, red-team of prior NCAAF candidates, ex-post blowout/rest diagnostics,
and a 2023-2025 multi-season game-level mechanism check.

Research only. Read-only derived inputs; no databases, no bets/orders, no commits/pushes.
Local compute is lightweight (~10.8k NCAAF Kalshi rows + ~4.8k PIT games).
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
# Prior NCAAF variants considered through 039-R2 + later R3 passes:
# 7,366 through 038-R2b + 033-R3 789 + 034-R3 39 + 035-R3 418 + 036-R3 54 +
# 037-R3 350 + 039-R2 585 = 9,601, plus concurrent 039-R2-refill3
# report (published 16:14 before this run) 550 unique new = 10,151.
PRIOR_NCAAF_VARIANTS = 10151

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
    if not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def cluster_test(diff, clusters):
    d = np.asarray(diff, dtype=float)
    n = len(d)
    if n == 0:
        return (np.nan, 1.0, 0)
    s = pd.Series(d).groupby(np.asarray(clusters)).sum()
    g = len(s)
    total = float(np.sum(d))
    if g < 2:
        return (np.nan, 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1.0)
    if var <= 0:
        return (np.nan, 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, norm_two_sided_p(z), int(g))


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
# Load Kalshi NCAAF universe + schedule/rest/blowout join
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

PIT_COLS = ["game_id", "home_spread", "total_line", "abs_spread", "spread_std", "total_std",
            "n_books", "h_l4_pf", "h_l4_pa", "h_l4_m", "h_l4_wp", "h_l8_m", "h_s_wp",
            "a_l4_pf", "a_l4_pa", "a_l4_m", "a_l4_wp", "a_l8_m", "a_s_wp",
            "l4_margin_diff", "l8_margin_diff", "s_wp_diff", "momentum_diff",
            "exp_total_l4", "total_gap_l4", "spread_gap_l4", "spread_gap_l8", "late_season"]
pit = pd.read_parquet(os.path.join(ROOT, "research", "main_line_75", "datasets", "ncaaf_games_pit.parquet"))
pit = pit[pit["season"] == 2026].copy()
pit["game_id"] = pit["game_id"].astype(str)
pit = pit[PIT_COLS].drop_duplicates("game_id")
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
d["game_prev_both_blowout21"] = ((d["h_prev_margin"].abs() >= 21) & (d["a_prev_margin"].abs() >= 21))
d["game_prev_any_close7"] = ((d["h_prev_margin"].abs() <= 7) | (d["a_prev_margin"].abs() <= 7))
d["game_prev_both_close7"] = ((d["h_prev_margin"].abs() <= 7) & (d["a_prev_margin"].abs() <= 7))
d["game_prev_any_loss_blowout"] = ((d["h_prev_margin"] <= -21) | (d["a_prev_margin"] <= -21))
d["game_prev_any_win_blowout"] = ((d["h_prev_margin"] >= 21) | (d["a_prev_margin"] >= 21))
d["game_max_pbr"] = d[["h_prior_blowout_rate21", "a_prior_blowout_rate21"]].max(axis=1)
d["game_l4_mismatch"] = (d["h_l4_margin"] - d["a_l4_margin"]).abs()
d["game_l4_both_abs14"] = ((d["h_l4_margin"].abs() >= 14) & (d["a_l4_margin"].abs() >= 14))
d["game_any_np13_ge2"] = ((d["h_np_13d"] >= 2) | (d["a_np_13d"] >= 2))
d["game_any_np27_ge3"] = ((d["h_np_27d"] >= 3) | (d["a_np_27d"] >= 3))
d["game_any_np3_ge2"] = ((d["h_np_3d"] >= 2) | (d["a_np_3d"] >= 2))

# Pit pregame blowout/role features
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

# ---- NEW R3 PIT-derived pregame team/game features (strictly prior + pregame market)
def pick_pit(hcol, acol):
    return np.where(pos == "home", d[hcol], np.where(pos == "away", d[acol], np.nan))

d["pit_team_l4_m"] = pick_pit("h_l4_m", "a_l4_m")
d["pit_opp_l4_m"] = pick_pit("a_l4_m", "h_l4_m")
d["pit_team_l8_m"] = pick_pit("h_l8_m", "a_l8_m")
d["pit_opp_l8_m"] = pick_pit("a_l8_m", "h_l8_m")
d["pit_team_l4_pf"] = pick_pit("h_l4_pf", "a_l4_pf")
d["pit_opp_l4_pf"] = pick_pit("a_l4_pf", "h_l4_pf")
d["pit_team_l4_pa"] = pick_pit("h_l4_pa", "a_l4_pa")
d["pit_opp_l4_pa"] = pick_pit("a_l4_pa", "h_l4_pa")
d["pit_team_l4_wp"] = pick_pit("h_l4_wp", "a_l4_wp")
d["pit_opp_l4_wp"] = pick_pit("a_l4_wp", "h_l4_wp")
d["pit_team_s_wp"] = pick_pit("h_s_wp", "a_s_wp")
d["pit_opp_s_wp"] = pick_pit("a_s_wp", "h_s_wp")
d["pit_form_edge"] = d["pit_team_l4_m"] - d["pit_opp_l4_m"]
d["pit_s_wp_diff"] = d["pit_team_s_wp"] - d["pit_opp_s_wp"]
d["pit_momentum"] = (d["pit_team_l4_m"] - d["pit_team_l8_m"]) - (d["pit_opp_l4_m"] - d["pit_opp_l8_m"])
team_line = np.where(pos == "home", d["home_spread"], np.where(pos == "away", -d["home_spread"], np.nan))
d["pit_team_line"] = team_line
d["pit_form_vs_line"] = d["pit_team_l4_m"] + team_line

# ---- NEW R3 schedule/calendar/rank/context features
hr = pd.to_numeric(d["s_home_rank"], errors="coerce")
ar = pd.to_numeric(d["s_away_rank"], errors="coerce")
team_rank = np.where(pos == "home", hr, np.where(pos == "away", ar, np.nan))
opp_rank = np.where(pos == "home", ar, np.where(pos == "away", hr, np.nan))
d["week"] = pd.to_numeric(d["s_week"], errors="coerce")
d["conf_game"] = d["s_conference_game"].fillna(False).astype(bool)
d["neutral_b"] = d["s_neutral_site"].fillna(False).astype(bool)
d["fbs_game_b"] = d["s_fbs_game"].fillna(False).astype(bool)
d["team_ranked"] = pd.Series(team_rank).notna().to_numpy()
d["opp_ranked"] = pd.Series(opp_rank).notna().to_numpy()
d["both_ranked_b"] = d["s_home_rank"].notna() & d["s_away_rank"].notna()

# Actual (ex-post descriptive only; never used in filter masks)
d["actual_margin"] = d["s_home_points"] - d["s_away_points"]
d["actual_total"] = d["s_home_points"] + d["s_away_points"]
d["actual_completed"] = d["actual_margin"].notna()
d["actual_blowout21"] = d["actual_margin"].abs() >= 21
d["actual_blowout14"] = d["actual_margin"].abs() >= 14
d["actual_close7"] = d["actual_margin"].abs() <= 7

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
d["rank_struct"] = np.select([hr.notna() & ar.notna(), hr.notna() & ar.isna(), hr.isna() & ar.notna()],
                             ["both_ranked", "home_ranked", "away_ranked"], default="none")
d["quote60"] = d["quote"] == 60
d["quote30"] = d["quote"] == 30
d["width_le1"] = d["width"] <= 0.0101
d["pos_home"] = d["pos"] == "home"
d["pos_away"] = d["pos"] == "away"
d["is_team"] = d["pos"].isin(["home", "away"])

# ---------------------------------------------------------------------------
# NEW R3 variant masks (PIT form/role/rest/market-gap/context crosses)
# ---------------------------------------------------------------------------
def between(sr, lo, hi):
    return (sr >= lo) & (sr <= hi)

P = {}
variants = []

def pred(name, fn):
    P[name] = fn
    return fn

# Single PIT-form / opponent-spot features (never tested in prior 039 passes)
pred("pit_form_edge_ge7", lambda x: x["is_team"] & (x["pit_form_edge"] >= 7))
pred("pit_form_edge_le-7", lambda x: x["is_team"] & (x["pit_form_edge"] <= -7))
pred("pit_form_edge_ge14", lambda x: x["is_team"] & (x["pit_form_edge"] >= 14))
pred("pit_form_edge_le-14", lambda x: x["is_team"] & (x["pit_form_edge"] <= -14))
pred("pit_team_l4_m_ge14", lambda x: x["is_team"] & (x["pit_team_l4_m"] >= 14))
pred("pit_team_l4_m_le-14", lambda x: x["is_team"] & (x["pit_team_l4_m"] <= -14))
pred("pit_team_l8_m_ge10", lambda x: x["is_team"] & (x["pit_team_l8_m"] >= 10))
pred("pit_team_l8_m_le-10", lambda x: x["is_team"] & (x["pit_team_l8_m"] <= -10))
pred("pit_team_l4_pf_ge35", lambda x: x["is_team"] & (x["pit_team_l4_pf"] >= 35))
pred("pit_team_l4_pf_le17", lambda x: x["is_team"] & (x["pit_team_l4_pf"] <= 17))
pred("pit_team_l4_pa_ge35", lambda x: x["is_team"] & (x["pit_team_l4_pa"] >= 35))
pred("pit_team_l4_pa_le17", lambda x: x["is_team"] & (x["pit_team_l4_pa"] <= 17))
pred("pit_team_l4_wp_ge075", lambda x: x["is_team"] & (x["pit_team_l4_wp"] >= 0.75))
pred("pit_team_l4_wp_le025", lambda x: x["is_team"] & (x["pit_team_l4_wp"] <= 0.25))
pred("pit_team_s_wp_ge075", lambda x: x["is_team"] & (x["pit_team_s_wp"] >= 0.75))
pred("pit_team_s_wp_le025", lambda x: x["is_team"] & (x["pit_team_s_wp"] <= 0.25))
pred("pit_s_wp_diff_ge025", lambda x: x["is_team"] & (x["pit_s_wp_diff"] >= 0.25))
pred("pit_s_wp_diff_le-025", lambda x: x["is_team"] & (x["pit_s_wp_diff"] <= -0.25))
pred("pit_form_vs_line_ge7", lambda x: x["is_team"] & (x["pit_form_vs_line"] >= 7))
pred("pit_form_vs_line_le-7", lambda x: x["is_team"] & (x["pit_form_vs_line"] <= -7))
pred("pit_total_gap_l4_ge7", lambda x: x["total_gap_l4"] >= 7)
pred("pit_total_gap_l4_le-7", lambda x: x["total_gap_l4"] <= -7)
pred("pit_total_gap_l4_ge3", lambda x: x["total_gap_l4"] >= 3)
pred("pit_total_gap_l4_le-3", lambda x: x["total_gap_l4"] <= -3)
pred("pit_spread_gap_l4_ge7", lambda x: x["spread_gap_l4"] >= 7)
pred("pit_spread_gap_l4_le-7", lambda x: x["spread_gap_l4"] <= -7)
pred("pit_spread_gap_l8_ge7", lambda x: x["spread_gap_l8"] >= 7)
pred("pit_spread_gap_l8_le-7", lambda x: x["spread_gap_l8"] <= -7)
pred("pit_exp_total_l4_ge62", lambda x: x["exp_total_l4"] >= 62)
pred("pit_exp_total_l4_le42", lambda x: x["exp_total_l4"] <= 42)
pred("pit_n_books_le3", lambda x: x["n_books"] <= 3)
pred("pit_n_books_ge15", lambda x: x["n_books"] >= 15)
pred("pit_spread_std_ge2", lambda x: x["spread_std"] >= 2)
pred("pit_total_std_ge2", lambda x: x["total_std"] >= 2)
# opponent spot (prior game/form of the opponent; new ground)
pred("opp_prev_close7", lambda x: x["is_team"] & (x["opp_prev_margin"].abs() <= 7))
pred("opp_prev_loss_blowout21", lambda x: x["is_team"] & (x["opp_prev_margin"] <= -21))
pred("opp_prev_win_blowout21", lambda x: x["is_team"] & (x["opp_prev_margin"] >= 21))
pred("opp_prev_blowout14", lambda x: x["is_team"] & (x["opp_prev_margin"].abs() >= 14))
pred("opp_l4_pf_le17", lambda x: x["is_team"] & (x["pit_opp_l4_pf"] <= 17))
pred("opp_l4_pf_ge35", lambda x: x["is_team"] & (x["pit_opp_l4_pf"] >= 35))
pred("opp_l4_pa_le17", lambda x: x["is_team"] & (x["pit_opp_l4_pa"] <= 17))
pred("opp_l4_pa_ge35", lambda x: x["is_team"] & (x["pit_opp_l4_pa"] >= 35))
pred("opp_l4_wp_le025", lambda x: x["is_team"] & (x["pit_opp_l4_wp"] <= 0.25))
pred("opp_l4_wp_ge075", lambda x: x["is_team"] & (x["pit_opp_l4_wp"] >= 0.75))
pred("opp_s_wp_le025", lambda x: x["is_team"] & (x["pit_opp_s_wp"] <= 0.25))
pred("opp_s_wp_ge075", lambda x: x["is_team"] & (x["pit_opp_s_wp"] >= 0.75))
pred("game_prev_both_close7", lambda x: x["game_prev_both_close7"])

single_names = [
    "pit_form_edge_ge7", "pit_form_edge_le-7", "pit_form_edge_ge14", "pit_form_edge_le-14",
    "pit_team_l4_m_ge14", "pit_team_l4_m_le-14", "pit_team_l8_m_ge10", "pit_team_l8_m_le-10",
    "pit_team_l4_pf_ge35", "pit_team_l4_pf_le17", "pit_team_l4_pa_ge35", "pit_team_l4_pa_le17",
    "pit_team_l4_wp_ge075", "pit_team_l4_wp_le025", "pit_team_s_wp_ge075", "pit_team_s_wp_le025",
    "pit_s_wp_diff_ge025", "pit_s_wp_diff_le-025", "pit_form_vs_line_ge7", "pit_form_vs_line_le-7",
    "pit_total_gap_l4_ge7", "pit_total_gap_l4_le-7", "pit_total_gap_l4_ge3", "pit_total_gap_l4_le-3",
    "pit_spread_gap_l4_ge7", "pit_spread_gap_l4_le-7", "pit_spread_gap_l8_ge7", "pit_spread_gap_l8_le-7",
    "pit_exp_total_l4_ge62", "pit_exp_total_l4_le42", "pit_n_books_le3", "pit_n_books_ge15",
    "pit_spread_std_ge2", "pit_total_std_ge2",
]
for nm in single_names:
    variants.append((nm, "pit_form", nm))
for nm in ["opp_prev_close7", "opp_prev_loss_blowout21", "opp_prev_win_blowout21", "opp_prev_blowout14",
           "opp_l4_pf_le17", "opp_l4_pf_ge35", "opp_l4_pa_le17", "opp_l4_pa_ge35",
           "opp_l4_wp_le025", "opp_l4_wp_ge075", "opp_s_wp_le025", "opp_s_wp_ge075",
           "game_prev_both_close7"]:
    variants.append((nm, "opp_spot", nm))

# Rest / blowout base predicates for crosses
pred("r_short_le6", lambda x: x["is_team"] & (x["team_rest"] <= 6))
pred("r_bye_ge10", lambda x: x["is_team"] & (x["team_rest"] >= 10))
pred("r_adv_ge3", lambda x: x["is_team"] & (x["rest_diff"] >= 3))
pred("r_disadv_le3", lambda x: x["is_team"] & (x["rest_diff"] <= -3))
pred("r_dense_3in14", lambda x: x["is_team"] & (x["team_n13"] >= 2))
pred("r_dense_4in28", lambda x: x["is_team"] & (x["team_n27"] >= 3))
pred("r_prev_blowout21", lambda x: x["is_team"] & (x["team_prev_margin"].abs() >= 21))
pred("r_prev_close7", lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7))
pred("r_prev_loss_blowout21", lambda x: x["is_team"] & (x["team_prev_margin"] <= -21))
pred("r_prev_win_blowout21", lambda x: x["is_team"] & (x["team_prev_margin"] >= 21))

# Role / blowout base predicates
pred("x_fav", lambda x: x["team_is_fav"])
pred("x_dog", lambda x: x["team_is_dog"])
pred("x_fav_big14", lambda x: x["team_is_fav"] & (x["abs_spread"] >= 14))
pred("x_dog_big14", lambda x: x["team_is_dog"] & (x["abs_spread"] >= 14))
pred("x_pit_spread_ge14", lambda x: x["pit_matched"] & (x["abs_spread"] >= 14))
pred("x_pit_spread_ge21", lambda x: x["pit_matched"] & (x["abs_spread"] >= 21))
pred("x_pit_total_ge60", lambda x: x["pit_matched"] & (x["total_line"] >= 60))
pred("x_pit_total_le45", lambda x: x["pit_matched"] & (x["total_line"] <= 45))
pred("x_implied_le17", lambda x: x["team_implied_total"] <= 17)
pred("x_implied_ge30", lambda x: x["team_implied_total"] >= 30)
pred("x_team_ranked", lambda x: x["is_team"] & x["team_ranked"])
pred("x_opp_ranked", lambda x: x["is_team"] & x["opp_ranked"])

# PIT form/features for crosses
pred("p_form_vs_line_ge7", lambda x: x["is_team"] & (x["pit_form_vs_line"] >= 7))
pred("p_form_vs_line_le-7", lambda x: x["is_team"] & (x["pit_form_vs_line"] <= -7))
pred("p_form_edge_ge7", lambda x: x["is_team"] & (x["pit_form_edge"] >= 7))
pred("p_form_edge_le-7", lambda x: x["is_team"] & (x["pit_form_edge"] <= -7))
pred("p_total_gap_l4_ge5", lambda x: x["total_gap_l4"] >= 5)
pred("p_total_gap_l4_le-5", lambda x: x["total_gap_l4"] <= -5)
pred("p_spread_gap_l4_le-7", lambda x: x["spread_gap_l4"] <= -7)
pred("p_spread_gap_l4_ge7", lambda x: x["spread_gap_l4"] >= 7)

def add_pair(fam, a, b):
    nm = f"{a}|{b}"
    P[nm] = (lambda x, fa=P[a], fb=P[b]: fa(x) & fb(x))
    variants.append((nm, fam, nm))

# 1) rest/blowout x PIT form & market-gap-l4 features
rest_pairs = {
    "r_short_le6": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5",
                    "p_total_gap_l4_le-5", "p_spread_gap_l4_le-7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "r_bye_ge10": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5",
                   "p_total_gap_l4_le-5", "p_spread_gap_l4_le-7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "r_adv_ge3": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5", "p_form_edge_le-7"],
    "r_disadv_le3": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_le-5", "p_form_edge_ge7"],
    "r_dense_3in14": ["p_form_vs_line_le-7", "p_total_gap_l4_ge5", "p_form_edge_le-7"],
    "r_dense_4in28": ["p_form_vs_line_le-7", "p_total_gap_l4_ge5"],
    "r_prev_blowout21": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5",
                         "p_spread_gap_l4_le-7", "p_form_edge_le-7"],
    "r_prev_close7": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5", "p_total_gap_l4_le-5"],
}
for a, bs in rest_pairs.items():
    for b in bs:
        add_pair("pit_rest_cross", a, b)

# 2) role x PIT form/features
role_pairs = {
    "x_fav": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5", "p_total_gap_l4_le-5",
              "p_spread_gap_l4_le-7", "p_spread_gap_l4_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_dog": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5", "p_total_gap_l4_le-5",
              "p_spread_gap_l4_le-7", "p_spread_gap_l4_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_fav_big14": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5",
                    "p_total_gap_l4_le-5", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_dog_big14": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5",
                    "p_total_gap_l4_le-5", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_pit_total_ge60": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_pit_total_le45": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_pit_spread_ge14": ["p_total_gap_l4_ge5", "p_total_gap_l4_le-5"],
    "x_implied_le17": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_implied_ge30": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_form_edge_le-7", "p_form_edge_ge7"],
    "x_team_ranked": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5"],
    "x_opp_ranked": ["p_form_vs_line_le-7", "p_form_vs_line_ge7", "p_total_gap_l4_ge5"],
}
for a, bs in role_pairs.items():
    for b in bs:
        add_pair("pit_role_cross", a, b)

# 3) market-gap (Kalshi leg threshold vs pit pregame line) x rest/context (NEW interactions)
pred("mg_spread_gap_ge7", lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 7))
pred("mg_spread_gap_ge10", lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 10))
pred("mg_spread_gap_ge3", lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 3))
pred("mg_total_gap_ge5", lambda x: x["is_total_pit"] & (x["total_gap"] >= 5))
pred("mg_total_gap_le-5", lambda x: x["is_total_pit"] & (x["total_gap"] <= -5))
pred("mg_total_gap_ge3", lambda x: x["is_total_pit"] & (x["total_gap"] >= 3))
pred("mg_total_gap_le-3", lambda x: x["is_total_pit"] & (x["total_gap"] <= -3))
pred("ctx_quote30", lambda x: x["quote"] == 30)
pred("ctx_conf_game", lambda x: x["conf_game"])
pred("ctx_fbs_game", lambda x: x["fbs_game_b"])
pred("ctx_week_ge11", lambda x: x["week"] >= 11)
pred("ctx_pos_away", lambda x: x["pos"] == "away")
pred("ctx_pos_home", lambda x: x["pos"] == "home")
# Rest/blowout/context predicates reusable
for nm in ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_disadv_le3", "r_dense_3in14",
           "r_prev_blowout21", "r_prev_close7"]:
    pass

mg_pairs = {
    "mg_spread_gap_ge7": ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_disadv_le3", "r_dense_3in14",
                          "r_prev_blowout21", "r_prev_close7", "ctx_quote30", "ctx_conf_game",
                          "ctx_fbs_game", "ctx_week_ge11", "ctx_pos_away", "ctx_pos_home"],
    "mg_spread_gap_ge10": ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_prev_blowout21", "r_prev_close7",
                           "ctx_quote30", "ctx_conf_game", "ctx_fbs_game", "ctx_week_ge11"],
    "mg_spread_gap_ge3": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "ctx_quote30"],
    "mg_total_gap_ge5": ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_disadv_le3", "r_dense_3in14",
                         "r_prev_blowout21", "r_prev_close7", "ctx_quote30", "ctx_conf_game",
                         "ctx_fbs_game", "ctx_week_ge11", "ctx_pos_away", "ctx_pos_home"],
    "mg_total_gap_le-5": ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_disadv_le3", "r_dense_3in14",
                          "r_prev_blowout21", "r_prev_close7", "ctx_quote30", "ctx_conf_game",
                          "ctx_fbs_game", "ctx_week_ge11", "ctx_pos_away", "ctx_pos_home"],
    "mg_total_gap_ge3": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "ctx_quote30"],
    "mg_total_gap_le-3": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "ctx_quote30"],
}
for a, bs in mg_pairs.items():
    for b in bs:
        add_pair("market_gap_rest", a, b)

# 4) schedule context x rest/blowout (NEW crosses; not identical to prior grids)
pred("ctx_neutral", lambda x: x["neutral_b"])
pred("ctx_both_ranked", lambda x: x["both_ranked_b"])
pred("ctx_week_le4", lambda x: x["week"] <= 4)
sched_pairs = {
    "ctx_conf_game": ["r_short_le6", "r_bye_ge10", "r_adv_ge3", "r_disadv_le3", "r_dense_3in14",
                      "r_prev_blowout21", "r_prev_close7", "x_pit_total_ge60", "x_pit_spread_ge14"],
    "ctx_fbs_game": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "r_adv_ge3",
                     "x_pit_total_ge60", "x_pit_spread_ge14"],
    "ctx_neutral": ["r_prev_blowout21", "r_short_le6", "r_bye_ge10", "x_pit_total_ge60", "x_team_ranked"],
    "ctx_week_ge11": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "r_dense_3in14", "r_adv_ge3"],
    "ctx_week_le4": ["r_bye_ge10", "r_prev_blowout21", "x_fav", "x_dog"],
    "x_team_ranked": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "r_prev_close7", "r_adv_ge3"],
    "x_opp_ranked": ["r_short_le6", "r_bye_ge10", "r_prev_blowout21", "x_fav", "x_dog"],
    "ctx_both_ranked": ["r_prev_blowout21", "r_short_le6", "r_bye_ge10"],
}
for a, bs in sched_pairs.items():
    for b in bs:
        add_pair("sched_rest_cross", a, b)

# 5) opponent spot x rest (NEW)
pred("o_opp_prev_close7", lambda x: x["is_team"] & (x["opp_prev_margin"].abs() <= 7))
pred("o_opp_prev_loss_blowout21", lambda x: x["is_team"] & (x["opp_prev_margin"] <= -21))
pred("o_opp_prev_win_blowout21", lambda x: x["is_team"] & (x["opp_prev_margin"] >= 21))
pred("o_opp_l4_m_le-14", lambda x: x["is_team"] & (x["pit_opp_l4_m"] <= -14))
pred("o_opp_l4_m_ge14", lambda x: x["is_team"] & (x["pit_opp_l4_m"] >= 14))
opp_pairs = {
    "o_opp_prev_close7": ["r_short_le6", "r_bye_ge10", "r_adv_ge3"],
    "o_opp_prev_loss_blowout21": ["r_short_le6", "r_bye_ge10", "r_adv_ge3"],
    "o_opp_prev_win_blowout21": ["r_short_le6", "r_bye_ge10", "r_adv_ge3"],
    "o_opp_l4_m_le-14": ["r_short_le6", "r_bye_ge10", "r_adv_ge3"],
    "o_opp_l4_m_ge14": ["r_short_le6", "r_bye_ge10"],
}
for a, bs in opp_pairs.items():
    for b in bs:
        add_pair("opp_rest_cross", a, b)

# 6) triple cuts: PIT primary x stat_family x side (NEW primaries)
triple_prim = ["p_form_vs_line_ge7", "p_form_vs_line_le-7", "p_total_gap_l4_ge5",
               "p_total_gap_l4_le-5", "p_form_edge_ge7", "p_form_edge_le-7",
               "x_team_ranked", "x_opp_ranked"]
for pn in triple_prim:
    for fam in ("Spread", "Total"):
        for sd in ("no", "yes"):
            nm = f"{pn}|{fam}|side_{sd}"
            P[nm] = (lambda x, a=P[pn], fam=fam, sd=sd: a(x) & (x["stat_family"] == fam) & (x["side"] == sd))
            variants.append((nm, "triple_new", nm))

# Deduplicate internally and against prior 039-R2 + concurrent draft R3 ledgers
prior_hash_paths = [
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_ncaaf_G_minu_work", "ledger_new_039R2_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-039-R2_refill3_ncaaf_G_minu_work", "ledger_new_039R3_NCAAF.csv"),
]
prior_hashes = set()
for hp in prior_hash_paths:
    if os.path.exists(hp):
        hh = pd.read_csv(hp)
        if "mask_hash" in hh.columns:
            prior_hashes |= set(hh["mask_hash"].dropna().astype(str))
seen = {}
uniq = []
dup_internal = 0
dup_prior = 0
for name, fam, pname in variants:
    try:
        m = pd.Series(P[pname](d), index=d.index).fillna(False).astype(bool).to_numpy()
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
    seen[h] = name
    uniq.append((name, fam, pname, h))

rows = []
for name, fam, pname, h in uniq:
    mask = P[pname](d)
    r = eval_mask(d, mask, name, fam)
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
led = led.merge(ev[[c for c in ["cell", "family", "q_bh_new", "bh_pass", "bonf_new_pass", "bonf_combined_pass", "disc_pass", "tier", "verdict"] if c in ev.columns]],
                on=["cell", "family"], how="left")
led.to_csv(os.path.join(OUT, "ledger_new_039R3_NCAAF.csv"), index=False)
ev.to_csv(os.path.join(OUT, "ledger_new_039R3_NCAAF_evaluable.csv"), index=False)

# Top-cell diagnostics (leave-one-out, composition, overlap with prior 033/039-R2 KEEP)
prior033_mask = ((d["stat_family"] == "Spread") & (d["leg_line"] <= 7) & (d["side"] == "no") &
                 (d["quote"] == 60) & (d["width"] <= 0.0101))
prior_r2_top = {
    "r2_dog_big_ge14_pos_home": d["team_is_dog"] & (d["abs_spread"] >= 14) & (d["pos"] == "home"),
    "r2_implied_le17_quote60": (d["team_implied_total"] <= 17) & (d["quote"] == 60),
    "r2_prev_blowout21_total_le45": d["is_team"] & (d["team_prev_margin"].abs() >= 21) & d["pit_matched"] & (d["total_line"] <= 45),
    "r2_spread_gap_ge10_quote60": d["is_spread_pit"] & (d["spread_gap"] >= 10) & (d["quote"] == 60),
}

def cell_diag(name, pname, base_mask):
    ss = d[base_mask]
    if len(ss) == 0:
        return None
    lodo = [float(ss.loc[ss["date"] != dt, "hit"].mean() - ss.loc[ss["date"] != dt, "ask"].mean())
            for dt in ss["date"].unique() if len(ss[ss["date"] != dt]) >= 30]
    logo = [float(ss.loc[ss["game_key"] != gm, "hit"].mean() - ss.loc[ss["game_key"] != gm, "ask"].mean())
            for gm in ss["game_key"].unique() if len(ss[ss["game_key"] != gm]) >= 30]
    loto = [float(ss.loc[ss["team_tok"] != tm, "hit"].mean() - ss.loc[ss["team_tok"] != tm, "ask"].mean())
            for tm in ss["team_tok"].unique() if len(ss[ss["team_tok"] != tm]) >= 30]
    ov = int((base_mask & prior033_mask).sum())
    resid = base_mask & ~prior033_mask
    rs = d[resid]
    r_out = {
        "residual_033_n": int(len(rs)),
        "residual_033_hit": float(rs["hit"].mean()) if len(rs) else None,
        "residual_033_ask": float(rs["ask"].mean()) if len(rs) else None,
        "residual_033_edge": float(rs["hit"].mean() - rs["ask"].mean()) if len(rs) else None,
    }
    r2_overlaps = {k: int((base_mask & v).sum()) for k, v in prior_r2_top.items()}
    return {
        "cell": name, "n": int(len(ss)), "hit": float(ss["hit"].mean()), "ask": float(ss["ask"].mean()),
        "edge": float(ss["hit"].mean() - ss["ask"].mean()),
        "dates": int(ss["date"].nunique()), "games": int(ss["game_key"].nunique()),
        "top_date_share": float(ss["date"].value_counts(normalize=True).iloc[0]),
        "top_game_share": float(ss["game_key"].value_counts(normalize=True).iloc[0]),
        "top_team_share": float(ss["team_tok"].value_counts(normalize=True).iloc[0]),
        "lodo_min": min(lodo) if lodo else None, "lodo_max": max(lodo) if lodo else None,
        "logo_min": min(logo) if logo else None, "logo_max": max(logo) if logo else None,
        "loto_min": min(loto) if loto else None, "loto_max": max(loto) if loto else None,
        "stat_family_mix": ss["stat_family"].value_counts().to_dict(),
        "side_mix": ss["side"].value_counts().to_dict(),
        "quote60_share": float((ss["quote"] == 60).mean()),
        "width_le1_share": float((ss["width"] <= 0.0101).mean()),
        "pos_mix": ss["pos"].value_counts().to_dict(),
        "overlap_033R2_KEEP_n": ov,
        "overlap_r2_top": r2_overlaps,
        **r_out,
        "top_dates": ss["date"].value_counts().head(5).to_dict(),
    }
pname_by_name = {name: pname for name, fam, pname, h in uniq}
diag_rows = []
for tier, asc in [("KEEP", False), ("AVOID", True)]:
    top_cells = ev[ev["tier"] == tier].sort_values("edge", ascending=asc).head(12)
    for _, rr in top_cells.iterrows():
        nm = rr["cell"]
        if nm in pname_by_name:
            base_m = pd.Series(P[pname_by_name[nm]](d), index=d.index).fillna(False).astype(bool)
            row = cell_diag(nm, pname_by_name[nm], base_m)
            if row:
                diag_rows.append(row)
pd.DataFrame(diag_rows).to_csv(os.path.join(OUT, "top_diag_039R3.csv"), index=False)

# ---------------------------------------------------------------------------
# Red-team prior NCAAF candidates + concurrent R3 draft leaders
# ---------------------------------------------------------------------------
rt_defs = {
    "RT_033R2_KEEP_Spread_linele7_no_60m_w1": lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101),
    "RT_033R3_KEEP_spread_away_no_line7_narrow60": lambda x: (x["stat_family"] == "Spread") & (x["pos"] == "away") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101),
    "RT_035R3_KEEP_spread_away_60_narrow": lambda x: (x["stat_family"] == "Spread") & (x["quote"] == 60) & (x["width"] <= 0.0101) & (x["pos"] == "away"),
    "RT_034R3_KEEP_fav_ranked_fbs": lambda x: x["team_is_fav"] & x["team_ranked"] & x["fbs_game_b"],
    "RT_038R1_KEEP_P4_sideyes_total66_70": lambda x: (x["conf_tier"] == "P4") & (x["side"] == "yes") & (x["game_total_k"] >= 66) & (x["game_total_k"] <= 70),
    "RT_038R2_KEEP_homeRanked_awayLeg": lambda x: (x["rank_struct"] == "home_ranked") & (x["pos"] == "away"),
    "RT_038_AVOID_tickers5_10": lambda x: (x["n_tickers_game"] >= 5) & (x["n_tickers_game"] <= 10),
    "RT_039R2_KEEP_dog_big_ge14_pos_home": lambda x: x["team_is_dog"] & (x["abs_spread"] >= 14) & (x["pos"] == "home"),
    "RT_039R2_KEEP_implied_le17_pos_home": lambda x: (x["team_implied_total"] <= 17) & (x["pos"] == "home"),
    "RT_039R2_KEEP_implied_le17_quote60": lambda x: (x["team_implied_total"] <= 17) & (x["quote"] == 60),
    "RT_039R2_KEEP_prev_blowout21_total_le45": lambda x: x["is_team"] & (x["team_prev_margin"].abs() >= 21) & x["pit_matched"] & (x["total_line"] <= 45),
    "RT_039R2_KEEP_dog_big_ge14_quote60": lambda x: x["team_is_dog"] & (x["abs_spread"] >= 14) & (x["quote"] == 60),
    "RT_039R2_KEEP_spread_gap_ge10_quote60": lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 10) & (x["quote"] == 60),
    "RT_039R2_AVOID_prev_close7_total_ge60": lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & x["pit_matched"] & (x["total_line"] >= 60),
    "RT_039R2_AVOID_team_prev_close7_side_yes": lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & (x["side"] == "yes"),
    "RT_039R2_AVOID_dense_3in14_pos_home": lambda x: x["is_team"] & (x["team_n13"] >= 2) & (x["pos"] == "home"),
    "RT_039R2_AVOID_pit_total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    # concurrent 039-R3 draft leaders (read from its ledger; red-team only, not counted as ours)
    "RT_039R3draft_team_top10_quote60": lambda x: x["is_team"] & (np.where(x["pos"] == "home", pd.to_numeric(x["s_home_rank"], errors="coerce"), np.where(x["pos"] == "away", pd.to_numeric(x["s_away_rank"], errors="coerce"), np.nan)) <= 10) & (x["quote"] == 60),
    "RT_039R3draft_rest_10_12": lambda x: x["is_team"] & between(x["team_rest"], 10, 12),
    "RT_039R3draft_short_after_loss": lambda x: x["is_team"] & (x["team_rest"] <= 6) & (x["team_prev_margin"] < 0),
    "RT_039R3draft_dog_ranked": lambda x: x["team_is_dog"] & x["team_ranked"],
    "RT_039R3draft_width_ge4_side_yes": lambda x: (x["width"] >= 0.04) & (x["side"] == "yes"),
    "RT_ALL_NCAAF": lambda x: pd.Series(True, index=x.index),
}
rt_cuts = {
    "short_le6": P["r_short_le6"], "bye_ge10": P["r_bye_ge10"], "adv_ge3": P["r_adv_ge3"],
    "disadv_le3": P["r_disadv_le3"], "dense_3in14": P["r_dense_3in14"], "dense_4in28": P["r_dense_4in28"],
    "prev_blowout21": P["r_prev_blowout21"], "prev_close7": P["r_prev_close7"],
    "pit_spread_ge14": P["x_pit_spread_ge14"], "pit_total_ge60": P["x_pit_total_ge60"],
    "pit_total_le45": P["x_pit_total_le45"], "fav": P["x_fav"], "dog": P["x_dog"],
    "form_vs_line_le-7": P["p_form_vs_line_le-7"], "form_vs_line_ge7": P["p_form_vs_line_ge7"],
    "total_gap_l4_ge5": P["p_total_gap_l4_ge5"], "total_gap_l4_le-5": P["p_total_gap_l4_le-5"],
}
rt_rows = []
for rname, rfn in rt_defs.items():
    base_mask = rfn(d)
    r = eval_mask(d, base_mask, rname, "redteam")
    r["rule"] = rname
    r["cut"] = "ALL"
    rt_rows.append(r)
    sb = d[base_mask]
    if len(sb) >= 10:
        for cname, cfn in rt_cuts.items():
            cm = rfn(d) & cfn(d)
            ss = d[cm]
            if len(ss) < 10:
                continue
            r2 = eval_mask(d, cm, f"{rname}|{cname}", "redteam")
            r2["rule"] = rname
            r2["cut"] = cname
            rt_rows.append(r2)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(os.path.join(OUT, "redteam_039R3_NCAAF.csv"), index=False)

# ---------------------------------------------------------------------------
# Ex-post blowout/rest descriptive (not pregame filters; not in multiple testing)
# ---------------------------------------------------------------------------
ex_rows = []
sub = d[d["actual_completed"]].copy()
for lbl, mk in [
    ("actual_blowout21", sub["actual_blowout21"]),
    ("actual_blowout14", sub["actual_blowout14"]),
    ("actual_close7", sub["actual_close7"]),
    ("actual_all", pd.Series(True, index=sub.index)),
]:
    ss = sub[mk]
    for fam in ("ALL", "Spread", "Total", "ML"):
        for sd in ("ALL", "no", "yes"):
            ff = ss if fam == "ALL" else ss[ss["stat_family"] == fam]
            ff = ff if sd == "ALL" else ff[ff["side"] == sd]
            if len(ff) == 0:
                continue
            ex_rows.append({
                "ex_post_group": lbl, "stat_family": fam, "side": sd, "n": int(len(ff)),
                "hit": float(ff["hit"].mean()), "ask": float(ff["ask"].mean()), "mid": float(ff["mid"].mean()),
                "gap_vs_ask": float(ff["hit"].mean() - ff["ask"].mean()),
                "gap_vs_mid": float(ff["hit"].mean() - ff["mid"].mean()),
                "dates": int(ff["date"].nunique()), "games": int(ff["game_key"].nunique()),
            })
ex_df = pd.DataFrame(ex_rows)
ex_df.to_csv(os.path.join(OUT, "ex_post_blowout_039R3.csv"), index=False)

# Ex-post: actual blowout rate and leg edge by pregame rest/blowout spot
exr_rows = []
spot_defs = {
    "ALL": pd.Series(True, index=sub.index),
    "short_le6": P["r_short_le6"](sub),
    "rest_7": sub["is_team"] & (sub["team_rest"] == 7),
    "bye_ge10": P["r_bye_ge10"](sub),
    "prev_blowout21": P["r_prev_blowout21"](sub),
    "prev_loss_blowout21": P["r_prev_loss_blowout21"](sub),
    "prev_close7": P["r_prev_close7"](sub),
    "short_after_loss": sub["is_team"] & (sub["team_rest"] <= 6) & (sub["team_prev_margin"] < 0),
    "bye_after_blowout21": sub["is_team"] & (sub["team_rest"] >= 10) & (sub["team_prev_margin"].abs() >= 21),
}
for sn, sm in spot_defs.items():
    ss = sub[sm.fillna(False)]
    if len(ss) == 0:
        continue
    exr_rows.append({
        "spot": sn, "n": int(len(ss)),
        "actual_blowout21_rate": float(ss["actual_blowout21"].mean()),
        "actual_blowout14_rate": float(ss["actual_blowout14"].mean()),
        "actual_close7_rate": float(ss["actual_close7"].mean()),
        "hit": float(ss["hit"].mean()), "ask": float(ss["ask"].mean()),
        "edge_ask": float(ss["hit"].mean() - ss["ask"].mean()),
        "games": int(ss["game_key"].nunique()), "dates": int(ss["date"].nunique()),
    })
exr_df = pd.DataFrame(exr_rows)
exr_df.to_csv(os.path.join(OUT, "ex_post_rest_blowout_039R3.csv"), index=False)

# ---------------------------------------------------------------------------
# Frozen rule selection (discovery only) + holdout scoring
# ---------------------------------------------------------------------------
keep_disc = ev[(ev["tier"] == "KEEP") & (ev["disc_pass"])].sort_values("edge", ascending=False)
if len(keep_disc):
    top = keep_disc.iloc[0].to_dict()
    sel = "max edge among NEW KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100,dates>=10)"
else:
    kbh = ev[(ev["tier"] == "KEEP") & (ev["bh_pass"]) & (ev["fold_ok"])].sort_values("edge", ascending=False)
    if len(kbh):
        top = kbh.iloc[0].to_dict()
        sel = "no full discovery pass; frozen max edge NEW KEEP passing BH+fold_ok"
    elif len(ev[ev["tier"] == "KEEP"]):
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
with open(os.path.join(OUT, "frozen_rule_039R3.json"), "w") as f:
    json.dump(frozen, f, indent=2, default=str)

# Official holdout checks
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
    h["bid"] = np.nan
    h["mid"] = h["ask"]
    h["width"] = np.nan
    h["quote"] = np.nan
    h["hit"] = h["leg_result"].map({"hit": 1.0, "miss": 0.0})
    h["date"] = h["slate_date_et"]
    h["fold"] = "HOLD"
    code = h["market_or_ticker"].astype(str).str.split("-").str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
    legc = h["market_or_ticker"].astype(str).str.split("-").str[2]
    tok = legc.str.replace(r"\d+$", "", regex=True)
    h["team_tok"] = tok
    h["leg_line"] = pd.to_numeric(legc.str.extract(r"(\d+)$")[0], errors="coerce")
    h["pos"] = np.where([str(a).startswith(str(b)) for a, b in zip(code, tok)], "away",
                        np.where([str(a).endswith(str(b)) for a, b in zip(code, tok)], "home", "na"))
    h["pos"] = np.where(h["stat_family"].isin(["Total", "TeamTotal"]), "na", h["pos"])
    h["kalshi_ticker"] = h["market_or_ticker"]
    h = h.merge(games[[c for c in games.columns if c.startswith(("h_", "a_", "s_")) or c in ("game_id",)]],
                on="game_id", how="left")
    pos = h["pos"].to_numpy()
    h["team_rest"] = np.where(pos == "home", h["h_rest"], np.where(pos == "away", h["a_rest"], np.nan))
    h["opp_rest"] = np.where(pos == "home", h["a_rest"], np.where(pos == "away", h["h_rest"], np.nan))
    h["team_prev_margin"] = np.where(pos == "home", h["h_prev_margin"], np.where(pos == "away", h["a_prev_margin"], np.nan))
    h["opp_prev_margin"] = np.where(pos == "home", h["a_prev_margin"], np.where(pos == "away", h["h_prev_margin"], np.nan))
    h["team_l4_margin"] = np.where(pos == "home", h["h_l4_margin"], np.where(pos == "away", h["a_l4_margin"], np.nan))
    h["opp_l4_margin"] = np.where(pos == "home", h["a_l4_margin"], np.where(pos == "away", h["h_l4_margin"], np.nan))
    h["team_pbr"] = np.where(pos == "home", h["h_prior_blowout_rate21"], np.where(pos == "away", h["a_prior_blowout_rate21"], np.nan))
    h["team_pwr"] = np.where(pos == "home", h["h_prior_win_rate"], np.where(pos == "away", h["a_prior_win_rate"], np.nan))
    h["team_pclose"] = np.where(pos == "home", h["h_prior_close_rate7"], np.where(pos == "away", h["a_prior_close_rate7"], np.nan))
    h["team_n7"] = np.where(pos == "home", h["h_np_7d"], np.where(pos == "away", h["a_np_7d"], np.nan))
    h["team_n13"] = np.where(pos == "home", h["h_np_13d"], np.where(pos == "away", h["a_np_13d"], np.nan))
    h["team_n20"] = np.where(pos == "home", h["h_np_20d"], np.where(pos == "away", h["a_np_20d"], np.nan))
    h["team_n27"] = np.where(pos == "home", h["h_np_27d"], np.where(pos == "away", h["a_np_27d"], np.nan))
    h["team_n3"] = np.where(pos == "home", h["h_np_3d"], np.where(pos == "away", h["a_np_3d"], np.nan))
    h["rest_diff"] = h["team_rest"] - h["opp_rest"]
    h["min_rest"] = h[["h_rest", "a_rest"]].min(axis=1)
    h["max_rest"] = h[["h_rest", "a_rest"]].max(axis=1)
    h["abs_rest_diff"] = (h["h_rest"] - h["a_rest"]).abs()
    # schedule context
    h["week"] = pd.to_numeric(h["s_week"], errors="coerce")
    h["conf_game"] = h["s_conference_game"].fillna(False).astype(bool)
    h["neutral_b"] = h["s_neutral_site"].fillna(False).astype(bool)
    h["fbs_game_b"] = h["s_fbs_game"].fillna(False).astype(bool)
    hr_h = pd.to_numeric(h["s_home_rank"], errors="coerce")
    ar_h = pd.to_numeric(h["s_away_rank"], errors="coerce")
    tr_h = np.where(pos == "home", hr_h, np.where(pos == "away", ar_h, np.nan))
    or_h = np.where(pos == "home", ar_h, np.where(pos == "away", hr_h, np.nan))
    h["team_ranked"] = pd.Series(tr_h).notna().to_numpy()
    h["opp_ranked"] = pd.Series(or_h).notna().to_numpy()
    h["both_ranked_b"] = h["s_home_rank"].notna() & h["s_away_rank"].notna()
    h["is_team"] = h["pos"].isin(["home", "away"])
    h["quote"] = np.nan
    h["width"] = np.nan
    h["quote60"] = False
    h["quote30"] = False
    # PIT pregame fields unavailable for 12-29/30 holdout games: set NaN/False
    h["pit_matched"] = False
    h["home_spread"] = np.nan
    h["total_line"] = np.nan
    h["abs_spread"] = np.nan
    h["team_is_fav"] = False
    h["team_is_dog"] = False
    h["team_implied_total"] = np.nan
    h["spread_gap"] = np.nan
    h["total_gap"] = np.nan
    h["is_spread_pit"] = False
    h["is_total_pit"] = False
    for c in ["spread_std", "total_std", "n_books", "pit_team_l4_m", "pit_opp_l4_m", "pit_team_l8_m",
              "pit_opp_l8_m", "pit_team_l4_pf", "pit_opp_l4_pf", "pit_team_l4_pa", "pit_opp_l4_pa",
              "pit_team_l4_wp", "pit_opp_l4_wp", "pit_team_s_wp", "pit_opp_s_wp", "pit_form_edge",
              "pit_s_wp_diff", "pit_momentum", "pit_team_line", "pit_form_vs_line",
              "total_gap_l4", "spread_gap_l4", "spread_gap_l8", "exp_total_l4"]:
        h[c] = np.nan
    h["game_prev_any_blowout21"] = (h["h_prev_margin"].abs() >= 21) | (h["a_prev_margin"].abs() >= 21)
    h["game_prev_both_blowout21"] = (h["h_prev_margin"].abs() >= 21) & (h["a_prev_margin"].abs() >= 21)
    h["game_prev_any_close7"] = (h["h_prev_margin"].abs() <= 7) | (h["a_prev_margin"].abs() <= 7)
    h["game_prev_both_close7"] = (h["h_prev_margin"].abs() <= 7) & (h["a_prev_margin"].abs() <= 7)
    h["game_prev_any_loss_blowout"] = (h["h_prev_margin"] <= -21) | (h["a_prev_margin"] <= -21)
    h["game_prev_any_win_blowout"] = (h["h_prev_margin"] >= 21) | (h["a_prev_margin"] >= 21)
    h["game_max_pbr"] = h[["h_prior_blowout_rate21", "a_prior_blowout_rate21"]].max(axis=1)
    h["game_l4_mismatch"] = (h["h_l4_margin"] - h["a_l4_margin"]).abs()
    h["game_l4_both_abs14"] = (h["h_l4_margin"].abs() >= 14) & (h["a_l4_margin"].abs() >= 14)
    h["game_any_np13_ge2"] = (h["h_np_13d"] >= 2) | (h["a_np_13d"] >= 2)
    h["game_any_np27_ge3"] = (h["h_np_27d"] >= 3) | (h["a_np_27d"] >= 3)
    h["game_any_np3_ge2"] = (h["h_np_3d"] >= 2) | (h["a_np_3d"] >= 2)
    return h

supp_feat = make_holdout_features(hold_supp)
supp_settled_feat = supp_feat[supp_feat["leg_result"].isin(["hit", "miss"])].copy()
frozen_mask_fn = None
if frozen["selected_cell"]:
    for name, fam, pname, h in uniq:
        if name == frozen["selected_cell"]:
            frozen_mask_fn = P[pname]
            break

def score_hold(dh, label):
    if dh is None or len(dh) == 0 or frozen_mask_fn is None:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": "no rows or no frozen mask"}
    try:
        m = pd.Series(frozen_mask_fn(dh), index=dh.index).fillna(False).astype(bool)
    except Exception as e:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": f"mask error: {e}"}
    ss = dh[m]
    if len(ss) == 0:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": "frozen rule matches 0 holdout rows"}
    return {
        "label": label, "n": int(len(ss)),
        "hits": int((ss["leg_result"] == "hit").sum()),
        "hit": float((ss["leg_result"] == "hit").mean()),
        "mean_fill": float(ss["fill_price"].mean()),
        "games": sorted(ss["game_or_event"].dropna().unique().tolist()),
        "dates": sorted(ss["slate_date_et"].dropna().unique().tolist()),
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
    "note": "Official NCAAF extracts have 0 rows >=2026-12-28. Supplemental export settled holdout is one game (HOU-ORE, 2026-12-29 ET); pit pregame spread/total and PIT L4 features unavailable for 12-29/30 games, so PIT-based rules have 0 evaluable holdout rows.",
}
with open(os.path.join(OUT, "holdout_score_039R3.json"), "w") as f:
    json.dump(holdout_supp, f, indent=2, default=str)

# ---------------------------------------------------------------------------
# Multi-season 2023-2025 game-level mechanism check (PIT games + schedule)
# ---------------------------------------------------------------------------
def team_long(s):
    rows = []
    for side_ in ("home", "away"):
        opp = "away" if side_ == "home" else "home"
        rows.append(pd.DataFrame({
            "game_id": s["game_id"].astype(str).values, "dt": pd.to_datetime(s["et_date"]).values,
            "start_utc": s["start_utc"].values, "team_id": s[f"{side_}_id"].astype(str).values,
            "is_home": int(side_ == "home"),
            "pf": pd.to_numeric(s[f"{side_}_points"], errors="coerce").values,
            "pa": pd.to_numeric(s[f"{opp}_points"], errors="coerce").values,
        }))
    lg = pd.concat(rows, ignore_index=True).sort_values(["team_id", "start_utc", "game_id"]).reset_index(drop=True)
    lg["margin"] = lg["pf"] - lg["pa"]
    out = []
    for tid, grp in lg.groupby("team_id", sort=False):
        grp = grp.sort_values(["start_utc", "game_id"]).reset_index(drop=True)
        dts = grp["dt"].to_numpy()
        starts = grp["start_utc"].to_numpy()
        margins = grp["margin"].to_numpy(dtype=float)
        for i in range(len(grp)):
            pj = [jj for jj in range(i) if starts[jj] < starts[i]]
            rest = float((dts[i] - dts[pj[-1]]).astype("timedelta64[D]").astype(int)) if pj else np.nan
            pm = margins[pj] if pj else np.array([])
            pm = pm[np.isfinite(pm)]
            prev_margin = margins[pj[-1]] if pj else np.nan
            out.append({
                "game_id": grp["game_id"].iloc[i], "team_id": grp["team_id"].iloc[i],
                "is_home": int(grp["is_home"].iloc[i]), "rest": rest,
                "prev_margin": prev_margin,
                "l4_margin": float(np.mean(pm[-4:])) if len(pm) else np.nan,
            })
    return pd.DataFrame(out)

def mechanism_season(yr):
    try:
        s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=%d" % yr, "part.parquet")).copy()
    except Exception:
        return None
    s["game_id"] = s["game_id"].astype(str)
    s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
    s["et_date"] = s["start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    tl = team_long(s)
    pit_y = pit_all[pit_all["season"] == yr].copy()
    pit_y["game_id"] = pit_y["game_id"].astype(str)
    keep = ["game_id", "home_spread", "total_line", "actual_margin", "actual_total"]
    pit_y = pit_y[[c for c in keep if c in pit_y.columns]].drop_duplicates("game_id")
    games_y = s[["game_id", "home_points", "away_points"]].drop_duplicates("game_id")
    mm = pit_y.merge(games_y, on="game_id", how="left")
    mm["actual_margin"] = pd.to_numeric(mm["home_points"], errors="coerce") - pd.to_numeric(mm["away_points"], errors="coerce")
    mm["actual_total"] = pd.to_numeric(mm["home_points"], errors="coerce") + pd.to_numeric(mm["away_points"], errors="coerce")
    mm = mm[mm["actual_margin"].notna() & mm["home_spread"].notna() & mm["total_line"].notna()].copy()
    tm = tl.merge(mm[["game_id", "home_spread", "total_line", "actual_margin", "actual_total"]], on="game_id", how="left")
    tm = tm[tm["actual_margin"].notna()].copy()
    # team perspective
    tm["team_spread"] = np.where(tm["is_home"] == 1, tm["home_spread"], -tm["home_spread"])
    tm["team_margin"] = np.where(tm["is_home"] == 1, tm["actual_margin"], -tm["actual_margin"])
    tm["team_win"] = (tm["team_margin"] > 0).astype(float)
    tm["team_cover"] = (tm["team_margin"] + tm["team_spread"] > 0).astype(float)
    tm["team_blowout_win"] = (tm["team_margin"] >= 14).astype(float)
    tm["team_blowout_loss"] = (tm["team_margin"] <= -14).astype(float)
    tm["abs_margin14"] = (tm["team_margin"].abs() >= 14).astype(float)
    tm["is_fav"] = tm["team_spread"] < 0
    tm["is_dog"] = tm["team_spread"] > 0
    tm["season"] = yr
    return tm

pit_all = pd.read_parquet(os.path.join(ROOT, "research", "main_line_75", "datasets", "ncaaf_games_pit.parquet"))
mech_dfs = []
for yr in (2023, 2024, 2025, 2026):
    m = mechanism_season(yr)
    if m is not None and len(m):
        mech_dfs.append(m)
mech = pd.concat(mech_dfs, ignore_index=True) if mech_dfs else pd.DataFrame()
mech_rows = []
if len(mech):
    defs = {
        "ALL": mech["prev_margin"].notna() | mech["rest"].notna(),
        "rest_le6": mech["rest"] <= 6,
        "rest_7": mech["rest"] == 7,
        "rest_ge10": mech["rest"] >= 10,
        "rest_ge14": mech["rest"] >= 14,
        "prev_blowout21": mech["prev_margin"].abs() >= 21,
        "prev_loss_blowout21": mech["prev_margin"] <= -21,
        "prev_win_blowout21": mech["prev_margin"] >= 21,
        "prev_close7": mech["prev_margin"].abs() <= 7,
        "short_after_loss": (mech["rest"] <= 6) & (mech["prev_margin"] < 0),
        "short_after_blowout21": (mech["rest"] <= 6) & (mech["prev_margin"].abs() >= 21),
        "bye_after_blowout21": (mech["rest"] >= 10) & (mech["prev_margin"].abs() >= 21),
    }
    for season_lbl in ("2023-2025", "2026"):
        if season_lbl == "2023-2025":
            base = mech[mech["season"].isin([2023, 2024, 2025])]
        else:
            base = mech[mech["season"] == 2026]
        for role_name, role_mask in [("ALL", pd.Series(True, index=base.index)),
                                     ("FAV", base["is_fav"]), ("DOG", base["is_dog"])]:
            for dname, dmask in defs.items():
                sel = base[role_mask & pd.Series(dmask, index=base.index).fillna(False)]
                if len(sel) < 50:
                    continue
                mech_rows.append({
                    "seasons": season_lbl, "role": role_name, "spot": dname,
                    "team_games": int(len(sel)),
                    "win_rate": float(sel["team_win"].mean()),
                    "cover_rate": float(sel["team_cover"].mean()),
                    "blowout_win14_rate": float(sel["team_blowout_win"].mean()),
                    "blowout_loss14_rate": float(sel["team_blowout_loss"].mean()),
                    "abs_margin14_rate": float(sel["abs_margin14"].mean()),
                    "mean_margin": float(sel["team_margin"].mean()),
                })
mech_df = pd.DataFrame(mech_rows)
mech_df.to_csv(os.path.join(OUT, "mechanism_check_039R3.csv"), index=False)
mech_json = {
    "note": "Descriptive game-level mechanism check, PIT games 2023-2025 (pre-2026) and 2026 reference. Team perspective; not a Kalshi leg filter and not in the variant multiplicity count.",
    "rows": mech_rows,
}
with open(os.path.join(OUT, "mechanism_check_039R3.json"), "w") as f:
    json.dump(mech_json, f, indent=2, default=str)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid",
        "p_cons", "q_bh_new", "folds_same", "folds_tested", "fold_ok", "disc_pass", "tier", "verdict"]
def top_table(df, tier, k=15):
    x = df[df["tier"] == tier].sort_values("edge", ascending=(tier == "AVOID")).head(k)
    return x[[c for c in cols if c in x.columns]].to_dict("records")

summary = {
    "lane": "GB200-039-R3 NCAAF G_minutes_rest",
    "universe_n": int(len(d)),
    "dates": int(d["date"].nunique()),
    "games": int(d["game_key"].nunique()),
    "date_min": d["date"].min(),
    "date_max": d["date"].max(),
    "baseline_hit": float(d["hit"].mean()),
    "baseline_ask": float(d["ask"].mean()),
    "baseline_mid": float(d["mid"].mean()),
    "baseline_edge_vs_ask": float(d["hit"].mean() - d["ask"].mean()),
    "baseline_edge_vs_mid": float(d["hit"].mean() - d["mid"].mean()),
    "pit_matched_legs": int(d["pit_matched"].sum()),
    "pit_matched_games": int(d.loc[d["pit_matched"], "game_key"].nunique()),
    "pit_l4_nonnull_legs": int(d["pit_team_l4_m"].notna().sum()),
    "pit_total_gap_nonnull_legs": int(d["total_gap_l4"].notna().sum()),
    "rest_nonnull_legs": int(d["min_rest"].notna().sum()),
    "team_rest_nonnull_legs": int(d["team_rest"].notna().sum()),
    "structural_zeros": {
        "b2b_le1_team_n": int((d["pos"].isin(["home", "away"]) & (d["team_rest"] <= 1)).sum()),
        "three_in_four_team_n": int((d["pos"].isin(["home", "away"]) & (d["team_n3"] >= 2)).sum()),
        "min_team_rest_seen": float(d["team_rest"].min()) if d["team_rest"].notna().any() else None,
        "rest_counts_le7": {str(k): int(v) for k, v in d.loc[d["pos"].isin(["home", "away"]), "team_rest"].value_counts().sort_index().head(8).items()},
    },
    "context_counts": {
        "conf_game_legs": int(d["conf_game"].sum()),
        "neutral_legs": int(d["neutral_b"].sum()),
        "fbs_game_legs": int(d["fbs_game_b"].sum()),
        "team_ranked_legs": int(d["team_ranked"].sum()),
        "week_min": float(d["week"].min()) if d["week"].notna().any() else None,
        "week_max": float(d["week"].max()) if d["week"].notna().any() else None,
    },
    "holdout_official_n": hold_kalshi_n,
    "n_variants_defined": int(len(variants)),
    "n_variants_unique": int(len(uniq)),
    "n_duplicate_masks_removed_internal": int(dup_internal),
    "n_duplicate_masks_removed_vs_prior": int(dup_prior),
    "n_evaluable": int(m_new),
    "n_by_family_defined": pd.Series([v[1] for v in variants]).value_counts().to_dict(),
    "n_by_family_unique": pd.Series([v[1] for v in uniq]).value_counts().to_dict(),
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
    "top_keep": top_table(ev, "KEEP", 20),
    "top_avoid": top_table(ev, "AVOID", 20),
    "frozen_rule": frozen,
    "holdout_supplemental": holdout_supp,
    "ex_post_blowout_top": ex_df[(ex_df["stat_family"] == "ALL") & (ex_df["side"] == "ALL")].to_dict("records"),
    "ex_post_rest_blowout": exr_df.to_dict("records"),
    "redteam_overall": rt_df[rt_df["cut"] == "ALL"][["rule", "n", "dates", "games", "hit", "ask", "mid", "edge", "p_cons"]].to_dict("records"),
    "top_diag": diag_rows,
    "mechanism_rows_n": int(len(mech_df)),
}
with open(os.path.join(OUT, "summary_039R3_NCAAF.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

with open(os.path.join(OUT, "multiple_testing_ledger_039R3.jsonl"), "w") as f:
    rec = {
        "recorded_pt": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lane": "GB200-039-R3_ncaaf_G_minu",
        "sport": "NCAAF",
        "variants_defined": int(len(variants)),
        "variants_unique": int(len(uniq)),
        "variants_evaluable": int(m_new),
        "bh_pass": int(summary["bh_pass"]),
        "bonf_new_pass": int(summary["bonf_new_pass"]),
        "disc_pass": int(summary["disc_pass"]),
        "frozen_cell": frozen["selected_cell"],
        "frozen_n": frozen["n"],
        "frozen_edge": frozen["edge"],
        "research_only": True,
    }
    f.write(json.dumps(rec, default=str) + "\n")

print("NCAAF rows", len(d), "dates", d["date"].nunique(), "games", d["game_key"].nunique())
print("baseline hit/ask/mid", round(summary["baseline_hit"], 4), round(summary["baseline_ask"], 4), round(summary["baseline_mid"], 4))
print("pit matched legs", summary["pit_matched_legs"], "games", summary["pit_matched_games"],
      "pit_l4_nonnull", summary["pit_l4_nonnull_legs"], "rest nonnull", summary["rest_nonnull_legs"])
print("structural zeros", summary["structural_zeros"])
print("context counts", summary["context_counts"])
print("variants defined/unique/evaluable", len(variants), len(uniq), m_new,
      "dups internal/prior", dup_internal, dup_prior)
print("by family eval", summary["n_by_family_evaluable"])
print("bh/bonf/bonf_comb/fold_ok/disc", summary["bh_pass"], summary["bonf_new_pass"],
      summary["bonf_combined_pass"], summary["fold_ok"], summary["disc_pass"],
      "keep/avoid", summary["disc_pass_keep"], summary["disc_pass_avoid"])
print("frozen", frozen)
print("top KEEP:")
for r in summary["top_keep"][:8]:
    print(" ", r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4),
          round(r["p_cons"], 5), r["fold_ok"], r["disc_pass"])
print("top AVOID:")
for r in summary["top_avoid"][:8]:
    print(" ", r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4),
          round(r["p_cons"], 5), r["fold_ok"], r["disc_pass"])
print("holdout supp", {k: holdout_supp[k] for k in ["official_kalshi_rows_ge_2026_12_28", "supp_rows_ge_2026_12_28_ET", "supp_settled_rows", "supp_settled_games", "supp_settled_hit", "supp_settled_mean_fill"]})
print("frozen holdout score", holdout_supp["frozen_rule_settled_supp_score"])
print("ex-post rest blowout", summary["ex_post_rest_blowout"])
print("redteam overall", summary["redteam_overall"])
print("mechanism rows", len(mech_df))
