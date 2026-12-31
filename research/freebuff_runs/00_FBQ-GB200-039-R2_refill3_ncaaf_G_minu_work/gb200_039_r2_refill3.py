#!/usr/bin/env python3
"""GB200-039-R2 refill pass 3 (NCAAF G_minutes_rest) - NEW schedule/calendar/ladder/
form/role variants + red-team of prior 039-R2 and NCAAF lane candidates.

Research only. Read-only derived inputs; no databases, no bets/orders, no commits/pushes.
Local compute is lightweight (10,816 NCAAF rows). Writes compact artifacts in this work dir.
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
# Prior NCAAF variants considered: 7,366 through 038-R2b (R2 report) + later R3 passes
# (033-R3 789, 034-R3 39, 035-R3 418, 036-R3 54, 037-R3 350) + 039-R2 585 = 9,601.
PRIOR_NCAAF_VARIANTS = 9601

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
    pf_arr = grp["pf"].to_numpy(dtype=float)
    pa_arr = grp["pa"].to_numpy(dtype=float)
    home_arr = grp["is_home"].to_numpy(dtype=int)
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
        prev_home = int(home_arr[pj[-1]]) if pj else np.nan
        prev_pf = pf_arr[pj[-1]] if pj else np.nan
        prev_pa = pa_arr[pj[-1]] if pj else np.nan
        l4 = float(np.mean(pm[-4:])) if len(pm) else np.nan
        l8 = float(np.mean(pm[-8:])) if len(pm) else np.nan
        streak = 0
        for jj in reversed(pj):
            m_ = margins[jj]
            if not np.isfinite(m_):
                break
            if m_ > 0 and streak >= 0:
                streak += 1
            elif m_ < 0 and streak <= 0:
                streak -= 1
            else:
                break
        out.append({
            "rest": rest, "nprior": len(pj), "np_3d": n3, "np_7d": n7, "np_13d": n13,
            "np_20d": n20, "np_27d": n27, "prev_margin": prev_margin,
            "prev_is_home": prev_home, "prev_pf": prev_pf, "prev_pa": prev_pa,
            "prev_total": (prev_pf + prev_pa) if (np.isfinite(prev_pf) and np.isfinite(prev_pa)) else np.nan,
            "streak": streak, "l4_margin": l4, "l8_margin": l8,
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
pit = pit[["game_id", "home_spread", "total_line", "abs_spread"]].drop_duplicates("game_id")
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
team_l8 = np.where(pos == "home", d["h_l8_margin"], np.where(pos == "away", d["a_l8_margin"], np.nan))
opp_l8 = np.where(pos == "home", d["a_l8_margin"], np.where(pos == "away", d["h_l8_margin"], np.nan))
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
team_nprior = np.where(pos == "home", d["h_nprior"], np.where(pos == "away", d["a_nprior"], np.nan))
team_prev_home = np.where(pos == "home", d["h_prev_is_home"], np.where(pos == "away", d["a_prev_is_home"], np.nan))
team_prev_total = np.where(pos == "home", d["h_prev_total"], np.where(pos == "away", d["a_prev_total"], np.nan))
team_prev_pf = np.where(pos == "home", d["h_prev_pf"], np.where(pos == "away", d["a_prev_pf"], np.nan))
team_prev_pa = np.where(pos == "home", d["h_prev_pa"], np.where(pos == "away", d["a_prev_pa"], np.nan))
team_streak = np.where(pos == "home", d["h_streak"], np.where(pos == "away", d["a_streak"], np.nan))

d["team_rest"] = team_rest
d["opp_rest"] = opp_rest
d["team_prev_margin"] = team_prev
d["opp_prev_margin"] = opp_prev
d["team_l4_margin"] = team_l4
d["opp_l4_margin"] = opp_l4
d["team_l8_margin"] = team_l8
d["opp_l8_margin"] = opp_l8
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
d["team_nprior"] = team_nprior
d["team_prev_home"] = team_prev_home
d["team_prev_total"] = team_prev_total
d["team_prev_pf"] = team_prev_pf
d["team_prev_pa"] = team_prev_pa
d["team_streak"] = team_streak
d["rest_diff"] = d["team_rest"] - d["opp_rest"]

d["min_rest"] = d[["h_rest", "a_rest"]].min(axis=1)
d["max_rest"] = d[["h_rest", "a_rest"]].max(axis=1)
d["avg_rest"] = d[["h_rest", "a_rest"]].mean(axis=1)
d["abs_rest_diff"] = (d["h_rest"] - d["a_rest"]).abs()
d["game_prev_any_blowout21"] = ((d["h_prev_margin"].abs() >= 21) | (d["a_prev_margin"].abs() >= 21))
d["game_prev_both_blowout21"] = ((d["h_prev_margin"].abs() >= 21) & (d["a_prev_margin"].abs() >= 21))
d["game_prev_any_close7"] = ((d["h_prev_margin"].abs() <= 7) | (d["a_prev_margin"].abs() <= 7))
d["game_prev_any_loss_blowout"] = ((d["h_prev_margin"] <= -21) | (d["a_prev_margin"] <= -21))
d["game_prev_any_win_blowout"] = ((d["h_prev_margin"] >= 21) | (d["a_prev_margin"] >= 21))
d["game_max_pbr"] = d[["h_prior_blowout_rate21", "a_prior_blowout_rate21"]].max(axis=1)
d["game_l4_mismatch"] = (d["h_l4_margin"] - d["a_l4_margin"]).abs()
d["game_l4_both_abs14"] = ((d["h_l4_margin"].abs() >= 14) & (d["a_l4_margin"].abs() >= 14))
d["game_any_np13_ge2"] = ((d["h_np_13d"] >= 2) | (d["a_np_13d"] >= 2))
d["game_any_np27_ge3"] = ((d["h_np_27d"] >= 3) | (d["a_np_27d"] >= 3))
d["game_any_np3_ge2"] = ((d["h_np_3d"] >= 2) | (d["a_np_3d"] >= 2))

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

# ---------------------------------------------------------------------------
# NEW R3 pregame features (calendar/kickoff, new form/travel, ladder structure)
# ---------------------------------------------------------------------------
et_dt = pd.to_datetime(d["s_et"], errors="coerce")
fb_dt = pd.to_datetime(d["date"], errors="coerce")
d["et_dow"] = et_dt.dt.dayofweek.fillna(fb_dt.dt.dayofweek).astype(float)
d["et_hour"] = et_dt.dt.hour.astype(float)
d["week"] = pd.to_numeric(d["s_week"], errors="coerce")
d["neutral"] = d["s_neutral_site"].fillna(False).astype(bool)
d["conf_game"] = d["s_conf_game"] if "s_conf_game" in d else d["s_conference_game"].fillna(False).astype(bool)
d["fbs_game"] = d["s_fbs_game"].fillna(False).astype(bool)
d["season_type"] = d["s_season_type"].astype(str)

team_rank = np.where(pos == "home", hr, np.where(pos == "away", ar, np.nan))
opp_rank = np.where(pos == "home", ar, np.where(pos == "away", hr, np.nan))
d["team_rank"] = team_rank
d["opp_rank"] = opp_rank
d["team_ranked"] = pd.Series(team_rank).notna().to_numpy()
d["team_top10"] = pd.Series(team_rank <= 10).fillna(False).to_numpy()
d["spread_total_ratio"] = d["abs_spread"] / d["total_line"]
d["is_team"] = d["pos"].isin(["home", "away"])

# ---------------------------------------------------------------------------
# NEW R3 variants
# ---------------------------------------------------------------------------
def between(sr, lo, hi):
    return (sr >= lo) & (sr <= hi)

P = {}
def pred(name, fn):
    P[name] = fn
    return fn

# calendar / schedule / venue / tier
pred("dow_weeknight", lambda x: x["et_dow"].isin([0, 1, 2, 3]))
pred("dow_friday", lambda x: x["et_dow"] == 4)
pred("dow_saturday", lambda x: x["et_dow"] == 5)
pred("dow_sunday", lambda x: x["et_dow"] == 6)
pred("kickoff_le12", lambda x: x["et_hour"] <= 12)
pred("kickoff_13_17", lambda x: (x["et_hour"] >= 13) & (x["et_hour"] <= 17))
pred("kickoff_evening_ge18", lambda x: x["et_hour"] >= 18)
pred("kickoff_night_ge19", lambda x: x["et_hour"] >= 19)
pred("early_season_week_le2", lambda x: x["week"] <= 2)
pred("week_1_4", lambda x: between(x["week"], 1, 4))
pred("week_5_8", lambda x: between(x["week"], 5, 8))
pred("week_9_12", lambda x: between(x["week"], 9, 12))
pred("week_ge11", lambda x: x["week"] >= 11)
pred("team_nprior_le1", lambda x: x["is_team"] & (x["team_nprior"] <= 1))
pred("team_nprior_le3", lambda x: x["is_team"] & (x["team_nprior"] <= 3))
pred("team_nprior_ge8", lambda x: x["is_team"] & (x["team_nprior"] >= 8))
pred("neutral_site", lambda x: x["neutral"])
pred("non_neutral", lambda x: ~x["neutral"])
pred("conf_game", lambda x: x["conf_game"])
pred("non_conf_game", lambda x: ~x["conf_game"])
pred("fbs_game_only", lambda x: x["fbs_game"])
pred("non_fbs_game", lambda x: ~x["fbs_game"])
pred("postseason", lambda x: x["season_type"] == "postseason")
pred("conf_tier_P4", lambda x: x["conf_tier"] == "P4")
pred("conf_tier_G5", lambda x: x["conf_tier"] == "G5")
pred("conf_tier_P4_vs_G5", lambda x: x["conf_tier"] == "P4_vs_G5")
pred("conf_tier_FBS_vs_nonFBS", lambda x: x["conf_tier"] == "FBS_vs_nonFBS")
pred("team_ranked", lambda x: x["team_ranked"])
pred("team_top10", lambda x: x["team_top10"])
pred("both_unranked", lambda x: x["rank_struct"] == "none")
pred("both_ranked", lambda x: x["rank_struct"] == "both_ranked")

# rest / density / travel (new combinations)
pred("rest_team_eq5", lambda x: x["is_team"] & (x["team_rest"] == 5))
pred("rest_team_eq6", lambda x: x["is_team"] & (x["team_rest"] == 6))
pred("rest_team_eq8", lambda x: x["is_team"] & (x["team_rest"] == 8))
pred("rest_team_eq9", lambda x: x["is_team"] & (x["team_rest"] == 9))
pred("rest_team_10_12", lambda x: x["is_team"] & between(x["team_rest"], 10, 12))
pred("rest_team_eq13", lambda x: x["is_team"] & (x["team_rest"] == 13))
pred("rest_team_ge15", lambda x: x["is_team"] & (x["team_rest"] >= 15))
pred("rest_team_le7", lambda x: x["is_team"] & (x["team_rest"] <= 7))
pred("rest_diff_eq0", lambda x: x["is_team"] & (x["rest_diff"] == 0))
pred("rest_diff_ge2", lambda x: x["is_team"] & (x["rest_diff"] >= 2))
pred("rest_diff_le-2", lambda x: x["is_team"] & (x["rest_diff"] <= -2))
pred("rest_diff_ge5", lambda x: x["is_team"] & (x["rest_diff"] >= 5))
pred("rest_diff_le-5", lambda x: x["is_team"] & (x["rest_diff"] <= -5))
pred("team_short_vs_bye", lambda x: x["is_team"] & (x["team_rest"] <= 6) & (x["opp_rest"] >= 10))
pred("team_bye_vs_short", lambda x: x["is_team"] & (x["team_rest"] >= 10) & (x["opp_rest"] <= 6))
pred("game_both_le7", lambda x: x["max_rest"] <= 7)
pred("dense_4in14_team", lambda x: x["is_team"] & (x["team_n13"] >= 3))
pred("dense_4in21_team", lambda x: x["is_team"] & (x["team_n20"] >= 3))
pred("dense_5in28_team", lambda x: x["is_team"] & (x["team_n27"] >= 4))
pred("game_any_np13_ge3", lambda x: (x["h_np_13d"] >= 3) | (x["a_np_13d"] >= 3))
pred("game_any_np20_ge3", lambda x: (x["h_np_20d"] >= 3) | (x["a_np_20d"] >= 3))
pred("team_prev_was_away", lambda x: x["is_team"] & (x["team_prev_home"] == 0))
pred("team_prev_was_home", lambda x: x["is_team"] & (x["team_prev_home"] == 1))
pred("consec_away_team", lambda x: (x["pos"] == "away") & (x["team_prev_home"] == 0))
pred("consec_home_team", lambda x: (x["pos"] == "home") & (x["team_prev_home"] == 1))
pred("road_trip_short", lambda x: x["is_team"] & (x["team_prev_home"] == 0) & (x["team_rest"] <= 6))
pred("short_after_close7", lambda x: x["is_team"] & (x["team_rest"] <= 6) & (x["team_prev_margin"].abs() <= 7))
pred("short_after_win", lambda x: x["is_team"] & (x["team_rest"] <= 6) & (x["team_prev_margin"] > 0))
pred("short_after_loss", lambda x: x["is_team"] & (x["team_rest"] <= 6) & (x["team_prev_margin"] < 0))
pred("bye_after_close7", lambda x: x["is_team"] & (x["team_rest"] >= 10) & (x["team_prev_margin"].abs() <= 7))
pred("bye_after_win", lambda x: x["is_team"] & (x["team_rest"] >= 10) & (x["team_prev_margin"] > 0))
pred("bye_after_loss", lambda x: x["is_team"] & (x["team_rest"] >= 10) & (x["team_prev_margin"] < 0))

# prior-game form / scoring / streaks
pred("team_prev_win", lambda x: x["is_team"] & (x["team_prev_margin"] > 0))
pred("team_prev_loss", lambda x: x["is_team"] & (x["team_prev_margin"] < 0))
pred("team_prev_close_after_loss", lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & (x["team_prev_margin"] < 0))
pred("team_prev_close_after_win", lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & (x["team_prev_margin"] > 0))
pred("team_prev_total_ge65", lambda x: x["is_team"] & (x["team_prev_total"] >= 65))
pred("team_prev_total_ge70", lambda x: x["is_team"] & (x["team_prev_total"] >= 70))
pred("team_prev_total_le40", lambda x: x["is_team"] & (x["team_prev_total"] <= 40))
pred("team_prev_total_le35", lambda x: x["is_team"] & (x["team_prev_total"] <= 35))
pred("team_prev_pf_ge40", lambda x: x["is_team"] & (x["team_prev_pf"] >= 40))
pred("team_prev_pa_ge40", lambda x: x["is_team"] & (x["team_prev_pa"] >= 40))
pred("team_prev_margin_8_13", lambda x: x["is_team"] & between(x["team_prev_margin"], 8, 13))
pred("team_prev_margin_neg8_13", lambda x: x["is_team"] & between(x["team_prev_margin"], -13, -8))
pred("team_prev_abs_14_20", lambda x: x["is_team"] & between(x["team_prev_margin"].abs(), 14, 20))
pred("team_win_streak_ge3", lambda x: x["is_team"] & (x["team_streak"] >= 3))
pred("team_loss_streak_ge3", lambda x: x["is_team"] & (x["team_streak"] <= -3))
pred("team_l8_margin_ge10", lambda x: x["is_team"] & (x["team_l8_margin"] >= 10))
pred("team_l8_margin_le-10", lambda x: x["is_team"] & (x["team_l8_margin"] <= -10))
pred("team_l8_abs_ge14", lambda x: x["is_team"] & (x["team_l8_margin"].abs() >= 14))
pred("form_edge_ge14", lambda x: x["is_team"] & (x["team_l4_margin"] - x["opp_l4_margin"] >= 14))
pred("form_edge_le-14", lambda x: x["is_team"] & (x["team_l4_margin"] - x["opp_l4_margin"] <= -14))
pred("form_edge_ge7", lambda x: x["is_team"] & (x["team_l4_margin"] - x["opp_l4_margin"] >= 7))
pred("form_edge_le-7", lambda x: x["is_team"] & (x["team_l4_margin"] - x["opp_l4_margin"] <= -7))
pred("opp_l4_margin_ge14", lambda x: x["is_team"] & (x["opp_l4_margin"] >= 14))
pred("opp_l4_margin_le-14", lambda x: x["is_team"] & (x["opp_l4_margin"] <= -14))
pred("team_pbr_le01", lambda x: x["is_team"] & (x["team_pbr"] <= 0.1))

# pregame blowout risk / role (new thresholds and interactions)
pred("dog_ge7", lambda x: x["team_is_dog"] & (x["abs_spread"] >= 7))
pred("dog_ge10", lambda x: x["team_is_dog"] & (x["abs_spread"] >= 10))
pred("dog_ge17", lambda x: x["team_is_dog"] & (x["abs_spread"] >= 17))
pred("dog_ge28", lambda x: x["team_is_dog"] & (x["abs_spread"] >= 28))
pred("fav_ge7", lambda x: x["team_is_fav"] & (x["abs_spread"] >= 7))
pred("fav_ge10", lambda x: x["team_is_fav"] & (x["abs_spread"] >= 10))
pred("fav_ge17", lambda x: x["team_is_fav"] & (x["abs_spread"] >= 17))
pred("home_dog_big_ge14", lambda x: (x["pos"] == "home") & x["team_is_dog"] & (x["abs_spread"] >= 14))
pred("away_dog_big_ge14", lambda x: (x["pos"] == "away") & x["team_is_dog"] & (x["abs_spread"] >= 14))
pred("home_fav_big_ge14", lambda x: (x["pos"] == "home") & x["team_is_fav"] & (x["abs_spread"] >= 14))
pred("away_fav_big_ge14", lambda x: (x["pos"] == "away") & x["team_is_fav"] & (x["abs_spread"] >= 14))
pred("implied_le14", lambda x: x["team_implied_total"] <= 14)
pred("implied_le20", lambda x: x["team_implied_total"] <= 20)
pred("implied_ge35", lambda x: x["team_implied_total"] >= 35)
pred("implied_ge38", lambda x: x["team_implied_total"] >= 38)
pred("blowout_ratio_ge030", lambda x: x["pit_matched"] & (x["spread_total_ratio"] >= 0.30))
pred("blowout_ratio_ge035", lambda x: x["pit_matched"] & (x["spread_total_ratio"] >= 0.35))
pred("blowout_ratio_ge040", lambda x: x["pit_matched"] & (x["spread_total_ratio"] >= 0.40))
pred("big_spread_low_total", lambda x: x["pit_matched"] & (x["abs_spread"] >= 14) & (x["total_line"] <= 45))
pred("big_spread_high_total", lambda x: x["pit_matched"] & (x["abs_spread"] >= 14) & (x["total_line"] >= 60))
pred("close_high_total", lambda x: x["pit_matched"] & (x["abs_spread"] <= 3) & (x["total_line"] >= 60))
pred("close_low_total", lambda x: x["pit_matched"] & (x["abs_spread"] <= 3) & (x["total_line"] <= 45))
pred("fav_ranked", lambda x: x["team_is_fav"] & x["team_ranked"])
pred("dog_ranked", lambda x: x["team_is_dog"] & x["team_ranked"])

# ladder / market structure (pregame ticket-time structure, real asks only)
pred("alt_dist_eq0", lambda x: x["alt_dist"] == 0)
pred("alt_dist_ge1", lambda x: x["alt_dist"] >= 1)
pred("alt_dist_ge2", lambda x: x["alt_dist"] >= 2)
pred("alt_dist_ge3", lambda x: x["alt_dist"] >= 3)
pred("alt_dist_ge4", lambda x: x["alt_dist"] >= 4)
pred("alt_dist_ge7", lambda x: x["alt_dist"] >= 7)
pred("quote_le15", lambda x: x["quote"] <= 15)
pred("quote15", lambda x: x["quote"] == 15)
pred("quote30_exact", lambda x: x["quote"] == 30)
pred("quote45", lambda x: x["quote"] == 45)
pred("quote_ge120", lambda x: x["quote"] >= 120)
pred("width_eq1", lambda x: x["width"] <= 0.0101)
pred("width_2_3", lambda x: (x["width"] > 0.0101) & (x["width"] <= 0.0301))
pred("width_ge4", lambda x: x["width"] >= 0.04)
pred("width_ge10", lambda x: x["width"] >= 0.10)
pred("ask_le88", lambda x: x["ask"] <= 0.88)
pred("ask_88_91", lambda x: (x["ask"] > 0.88) & (x["ask"] <= 0.91))
pred("ask_91_93", lambda x: (x["ask"] > 0.91) & (x["ask"] <= 0.93))
pred("ask_93_95", lambda x: (x["ask"] > 0.93) & (x["ask"] <= 0.95))
pred("ask_ge93", lambda x: x["ask"] >= 0.93)
pred("n_tickers_le4", lambda x: x["n_tickers_game"] <= 4)
pred("n_tickers_11_20", lambda x: between(x["n_tickers_game"], 11, 20))
pred("n_tickers_ge21", lambda x: x["n_tickers_game"] >= 21)
pred("spread_line_le3", lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] <= 3))
pred("spread_line_4_7", lambda x: (x["stat_family"] == "Spread") & between(x["leg_line"], 4, 7))
pred("spread_line_8_10", lambda x: (x["stat_family"] == "Spread") & between(x["leg_line"], 8, 10))
pred("spread_line_11_14", lambda x: (x["stat_family"] == "Spread") & between(x["leg_line"], 11, 14))
pred("spread_line_ge15", lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] >= 15))
pred("total_line_k_le45", lambda x: (x["stat_family"] == "Total") & (x["leg_line"] <= 45))
pred("total_line_k_46_55", lambda x: (x["stat_family"] == "Total") & between(x["leg_line"], 46, 55))
pred("total_line_k_56_62", lambda x: (x["stat_family"] == "Total") & between(x["leg_line"], 56, 62))
pred("total_line_k_ge63", lambda x: (x["stat_family"] == "Total") & (x["leg_line"] >= 63))

variant_defs = []
def add(name, fam, pname):
    variant_defs.append((name, fam, pname))

sched_names = ["dow_weeknight", "dow_friday", "dow_saturday", "dow_sunday", "kickoff_le12",
               "kickoff_13_17", "kickoff_evening_ge18", "kickoff_night_ge19", "early_season_week_le2",
               "week_1_4", "week_5_8", "week_9_12", "week_ge11", "team_nprior_le1", "team_nprior_le3",
               "team_nprior_ge8", "neutral_site", "non_neutral", "conf_game", "non_conf_game",
               "fbs_game_only", "non_fbs_game", "postseason", "conf_tier_P4", "conf_tier_G5",
               "conf_tier_P4_vs_G5", "conf_tier_FBS_vs_nonFBS", "team_ranked", "both_unranked", "both_ranked"]
for nm in sched_names:
    add(nm, "sched", nm)

rest2_names = ["rest_team_eq5", "rest_team_eq6", "rest_team_eq8", "rest_team_eq9", "rest_team_10_12",
               "rest_team_eq13", "rest_team_ge15", "rest_team_le7", "rest_diff_eq0", "rest_diff_ge2",
               "rest_diff_le-2", "rest_diff_ge5", "rest_diff_le-5", "team_short_vs_bye",
               "team_bye_vs_short", "game_both_le7", "dense_4in14_team", "dense_4in21_team",
               "dense_5in28_team", "game_any_np13_ge3", "game_any_np20_ge3", "team_prev_was_away",
               "team_prev_was_home", "consec_away_team", "consec_home_team", "road_trip_short",
               "short_after_close7", "short_after_win", "short_after_loss", "bye_after_close7",
               "bye_after_win", "bye_after_loss"]
for nm in rest2_names:
    add(nm, "rest2", nm)

prior2_names = ["team_prev_win", "team_prev_loss", "team_prev_close_after_loss", "team_prev_close_after_win",
                "team_prev_total_ge65", "team_prev_total_ge70", "team_prev_total_le40", "team_prev_total_le35",
                "team_prev_pf_ge40", "team_prev_pa_ge40", "team_prev_margin_8_13", "team_prev_margin_neg8_13",
                "team_prev_abs_14_20", "team_win_streak_ge3", "team_loss_streak_ge3", "team_l8_margin_ge10",
                "team_l8_margin_le-10", "team_l8_abs_ge14", "form_edge_ge14", "form_edge_le-14",
                "form_edge_ge7", "form_edge_le-7", "opp_l4_margin_ge14", "opp_l4_margin_le-14", "team_pbr_le01"]
for nm in prior2_names:
    add(nm, "prior2", nm)

role2_names = ["dog_ge7", "dog_ge10", "dog_ge17", "dog_ge28", "fav_ge7", "fav_ge10", "fav_ge17",
               "home_dog_big_ge14", "away_dog_big_ge14", "home_fav_big_ge14", "away_fav_big_ge14",
               "implied_le14", "implied_le20", "implied_ge35", "implied_ge38", "blowout_ratio_ge030",
               "blowout_ratio_ge035", "blowout_ratio_ge040", "big_spread_low_total", "big_spread_high_total",
               "close_high_total", "close_low_total", "fav_ranked", "dog_ranked"]
for nm in role2_names:
    add(nm, "role2", nm)

ladder_names = ["alt_dist_eq0", "alt_dist_ge1", "alt_dist_ge2", "alt_dist_ge3", "alt_dist_ge4", "alt_dist_ge7",
                "quote_le15", "quote15", "quote30_exact", "quote45", "quote_ge120", "width_eq1", "width_2_3",
                "width_ge4", "width_ge10", "ask_le88", "ask_88_91", "ask_91_93", "ask_93_95", "ask_ge93",
                "n_tickers_le4", "n_tickers_11_20", "n_tickers_ge21", "spread_line_le3", "spread_line_4_7",
                "spread_line_8_10", "spread_line_11_14", "spread_line_ge15", "total_line_k_le45",
                "total_line_k_46_55", "total_line_k_56_62", "total_line_k_ge63"]
for nm in ladder_names:
    add(nm, "ladder", nm)

cuts = {
    "Spread": lambda x: x["stat_family"] == "Spread",
    "Total": lambda x: x["stat_family"] == "Total",
    "ML": lambda x: x["stat_family"] == "ML",
    "side_no": lambda x: x["side"] == "no",
    "side_yes": lambda x: x["side"] == "yes",
    "quote60": lambda x: x["quote"] == 60,
    "width_le1": lambda x: x["width"] <= 0.0101,
    "ask_ge90": lambda x: x["ask"] >= 0.90,
    "pos_home": lambda x: x["pos"] == "home",
    "pos_away": lambda x: x["pos"] == "away",
}
grid2_prim = ["dow_weeknight", "dow_friday", "kickoff_evening_ge18", "kickoff_night_ge19",
              "early_season_week_le2", "week_ge11", "team_nprior_le1", "neutral_site", "conf_game",
              "non_fbs_game", "conf_tier_P4", "rest_diff_eq0", "team_short_vs_bye", "team_bye_vs_short",
              "consec_away_team", "short_after_close7", "team_prev_total_ge65", "team_prev_total_le40",
              "team_prev_win", "team_prev_loss", "form_edge_ge14", "team_win_streak_ge3", "dog_ge10",
              "implied_le20", "blowout_ratio_ge035", "team_ranked", "team_top10", "alt_dist_eq0",
              "alt_dist_ge3", "quote30_exact", "quote_le15", "width_eq1", "width_ge4", "ask_le88",
              "ask_ge93", "n_tickers_le4", "n_tickers_ge21", "spread_line_le3", "spread_line_ge15",
              "total_line_k_le45", "total_line_k_ge63"]
for pn in grid2_prim:
    for cn in cuts:
        nm = f"R3G_{pn}|{cn}"
        P[nm] = (lambda x, a=P[pn], b=cuts[cn]: a(x) & b(x))
        add(nm, "grid2", nm)

role_cross = {
    "fav": lambda x: x["team_is_fav"],
    "dog": lambda x: x["team_is_dog"],
    "fav_big_ge14": lambda x: x["team_is_fav"] & (x["abs_spread"] >= 14),
    "dog_big_ge14": lambda x: x["team_is_dog"] & (x["abs_spread"] >= 14),
    "spread_ge21": lambda x: x["pit_matched"] & (x["abs_spread"] >= 21),
    "close_le3": lambda x: x["pit_matched"] & (x["abs_spread"] <= 3),
    "total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    "total_le45": lambda x: x["pit_matched"] & (x["total_line"] <= 45),
}
cross2_prim = ["consec_away_team", "short_after_close7", "rest_diff_eq0", "dow_weeknight",
               "early_season_week_le2", "week_ge11", "team_bye_vs_short", "team_short_vs_bye"]
for rn in cross2_prim:
    for on, of in role_cross.items():
        nm = f"R3X_{rn}|{on}"
        P[nm] = (lambda x, a=P[rn], b=of: a(x) & b(x))
        add(nm, "cross2", nm)

triple2_prim = ["alt_dist_eq0", "quote30_exact", "dow_weeknight", "consec_away_team",
                "team_prev_total_ge65", "dog_ge10", "implied_le20", "team_bye_vs_short"]
for pn in triple2_prim:
    for fam in ("Spread", "Total"):
        for sd in ("no", "yes"):
            nm = f"R3T_{pn}|{fam}|side_{sd}"
            P[nm] = (lambda x, a=P[pn], fam=fam, sd=sd: a(x) & (x["stat_family"] == fam) & (x["side"] == sd))
            add(nm, "triple2", nm)

# Deduplicate internally and against prior 039-R2 mask hashes
prior_hash_path = os.path.join(ROOT, "research", "freebuff_runs",
                               "00_FBQ-GB200-039-R2_ncaaf_G_minu_work", "ledger_new_039R2_NCAAF.csv")
prior_hashes = set()
if os.path.exists(prior_hash_path):
    prior_hashes = set(pd.read_csv(prior_hash_path)["mask_hash"].dropna().astype(str))
seen = {}
uniq = []
dup_internal = 0
dup_prior = 0
for name, fam, pname in variant_defs:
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
led = led.merge(ev[["cell", "family", "q_bh_new", "bh_pass", "bonf_new_pass", "bonf_combined_pass",
                     "disc_pass", "tier", "verdict"]], on=["cell", "family"], how="left")
led.to_csv(os.path.join(OUT, "ledger_new_039R3_NCAAF.csv"), index=False)
ev.to_csv(os.path.join(OUT, "ledger_new_039R3_NCAAF_evaluable.csv"), index=False)

# Top-cell diagnostics
def cell_diag(name, mask):
    base_mask = pd.Series(mask, index=d.index).fillna(False).astype(bool)
    ss = d[base_mask]
    if len(ss) == 0:
        return None
    lodo = [float(ss.loc[ss["date"] != dt, "hit"].mean() - ss.loc[ss["date"] != dt, "ask"].mean())
            for dt in ss["date"].unique() if len(ss[ss["date"] != dt]) >= 30]
    logo = [float(ss.loc[ss["game_key"] != gm, "hit"].mean() - ss.loc[ss["game_key"] != gm, "ask"].mean())
            for gm in ss["game_key"].unique() if len(ss[ss["game_key"] != gm]) >= 30]
    loto = [float(ss.loc[ss["team_tok"] != tm, "hit"].mean() - ss.loc[ss["team_tok"] != tm, "ask"].mean())
            for tm in ss["team_tok"].unique() if len(ss[ss["team_tok"] != tm]) >= 30]
    prior033 = d[(d["stat_family"] == "Spread") & (d["leg_line"] <= 7) & (d["side"] == "no") & (d["quote"] == 60) & (d["width"] <= 0.0101)]
    prior039R2_keep = d[(d["pos"] == "home") & d["team_is_dog"] & (d["abs_spread"] >= 14)]
    prior039R2_spread_gap = d[d["is_spread_pit"] & (d["spread_gap"] >= 10) & (d["quote"] == 60)]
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
        "dow_mix": ss["et_dow"].value_counts().to_dict(),
        "overlap_033R2_KEEP_n": int((base_mask & d.index.isin(prior033.index)).sum()),
        "overlap_039R2_KEEP_n": int((base_mask & d.index.isin(prior039R2_keep.index)).sum()),
        "overlap_039R2_spreadgap_n": int((base_mask & d.index.isin(prior039R2_spread_gap.index)).sum()),
        "top_dates": ss["date"].value_counts().head(5).to_dict(),
    }
pname_by_cell = {name: pname for name, fam, pname, h in uniq}
diag_rows = []
for tier, asc in [("KEEP", False), ("AVOID", True)]:
    top_cells = ev[ev["tier"] == tier].sort_values("edge", ascending=asc).head(12)
    for _, rr in top_cells.iterrows():
        nm = rr["cell"]
        if nm in pname_by_cell:
            row = cell_diag(nm, P[pname_by_cell[nm]](d))
            if row:
                diag_rows.append(row)
pd.DataFrame(diag_rows).to_csv(os.path.join(OUT, "top_diag_039R3.csv"), index=False)

# ---------------------------------------------------------------------------
# Red-team prior candidates under NEW cuts
# ---------------------------------------------------------------------------
rt_defs = {
    "RT_039R2_KEEP_dog_big_ge14_pos_home": lambda x: (x["pos"] == "home") & x["team_is_dog"] & (x["abs_spread"] >= 14),
    "RT_039R2_KEEP_implied_le17_pos_home": lambda x: (x["pos"] == "home") & (x["team_implied_total"] <= 17),
    "RT_039R2_KEEP_implied_le17_quote60": lambda x: (x["team_implied_total"] <= 17) & (x["quote"] == 60),
    "RT_039R2_KEEP_prev_blowout21_total_le45": lambda x: x["is_team"] & (x["team_prev_margin"].abs() >= 21) & (x["pit_matched"]) & (x["total_line"] <= 45),
    "RT_039R2_KEEP_dog_big_ge14_quote60": lambda x: x["team_is_dog"] & (x["abs_spread"] >= 14) & (x["quote"] == 60),
    "RT_039R2_KEEP_spread_gap_ge10_quote60": lambda x: x["is_spread_pit"] & (x["spread_gap"] >= 10) & (x["quote"] == 60),
    "RT_039R2_AVOID_prev_close7_total_ge60": lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & (x["pit_matched"]) & (x["total_line"] >= 60),
    "RT_039R2_AVOID_team_prev_close7_side_yes": lambda x: x["is_team"] & (x["team_prev_margin"].abs() <= 7) & (x["side"] == "yes"),
    "RT_039R2_AVOID_dense_3in14_pos_home": lambda x: (x["pos"] == "home") & x["is_team"] & (x["team_n13"] >= 2),
    "RT_039R2_AVOID_pit_total_ge60": lambda x: x["pit_matched"] & (x["total_line"] >= 60),
    "RT_033R2_R3_KEEP_spread_linele7_no_60_w1": lambda x: (x["stat_family"] == "Spread") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101),
    "RT_033R3_KEEP_spread_away_no_line7_narrow60": lambda x: (x["stat_family"] == "Spread") & (x["pos"] == "away") & (x["leg_line"] <= 7) & (x["side"] == "no") & (x["quote"] == 60) & (x["width"] <= 0.0101),
    "RT_035R3_KEEP_spread_away_60_narrow": lambda x: (x["stat_family"] == "Spread") & (x["quote"] == 60) & (x["width"] <= 0.0101) & (x["pos"] == "away"),
    "RT_034R3_KEEP_fav_ranked_fbs": lambda x: x["team_is_fav"] & x["team_ranked"] & x["fbs_game"],
    "RT_038R1_KEEP_P4_sideyes_total66_70": lambda x: (x["conf_tier"] == "P4") & (x["side"] == "yes") & (x["game_total_k"] >= 66) & (x["game_total_k"] <= 70),
    "RT_038R2_KEEP_homeRanked_awayLeg": lambda x: (x["rank_struct"] == "home_ranked") & (x["pos"] == "away"),
    "RT_038_AVOID_tickers5_10": lambda x: (x["n_tickers_game"] >= 5) & (x["n_tickers_game"] <= 10),
    "RT_ALL_NCAAF": lambda x: pd.Series(True, index=x.index),
}
rt_cut_names = ["dow_weeknight", "dow_friday", "kickoff_evening_ge18", "early_season_week_le2", "week_ge11",
                "team_nprior_le1", "neutral_site", "conf_game", "non_fbs_game", "conf_tier_P4",
                "rest_diff_eq0", "team_short_vs_bye", "team_bye_vs_short", "consec_away_team",
                "short_after_close7", "team_prev_total_ge65", "team_prev_total_le40", "form_edge_ge14",
                "team_win_streak_ge3", "team_ranked", "team_top10", "alt_dist_eq0", "alt_dist_ge3",
                "quote30_exact", "quote_le15", "width_eq1", "width_ge4", "ask_le88", "ask_ge93",
                "n_tickers_le4", "n_tickers_ge21", "spread_line_le3", "spread_line_ge15",
                "total_line_k_le45", "total_line_k_ge63"]
rt_rows = []
for rname, rfn in rt_defs.items():
    base_mask = pd.Series(rfn(d), index=d.index).fillna(False).astype(bool)
    r = eval_mask(d, base_mask, rname, "redteam")
    r["rule"] = rname
    r["cut"] = "ALL"
    rt_rows.append(r)
    if int(base_mask.sum()) >= 10:
        for cname in rt_cut_names:
            cm = base_mask & pd.Series(P[cname](d), index=d.index).fillna(False).astype(bool)
            if int(cm.sum()) < 15:
                continue
            r2 = eval_mask(d, cm, f"{rname}|{cname}", "redteam")
            r2["rule"] = rname
            r2["cut"] = cname
            rt_rows.append(r2)
rt_df = pd.DataFrame(rt_rows)
rt_df.to_csv(os.path.join(OUT, "redteam_039R3_NCAAF.csv"), index=False)

# New descriptive diagnostics (not variants): hit vs ask by rest/dow/hour/ladder bins
desc = []
def desc_block(label, series, bins):
    for bname, bmask in bins:
        ss = d[bmask]
        if len(ss) == 0:
            continue
        desc.append({"block": label, "bin": bname, "n": int(len(ss)), "dates": int(ss["date"].nunique()),
                     "games": int(ss["game_key"].nunique()), "hit": float(ss["hit"].mean()),
                     "ask": float(ss["ask"].mean()), "mid": float(ss["mid"].mean()),
                     "gap_vs_ask": float(ss["hit"].mean() - ss["ask"].mean()),
                     "gap_vs_mid": float(ss["hit"].mean() - ss["mid"].mean())})
desc_block("team_rest", d["team_rest"], [
    ("5", d["is_team"] & (d["team_rest"] == 5)), ("6", d["is_team"] & (d["team_rest"] == 6)),
    ("7", d["is_team"] & (d["team_rest"] == 7)), ("8-9", d["is_team"] & between(d["team_rest"], 8, 9)),
    ("10-12", d["is_team"] & between(d["team_rest"], 10, 12)), ("13", d["is_team"] & (d["team_rest"] == 13)),
    ("14+", d["is_team"] & (d["team_rest"] >= 14))])
desc_block("et_dow", d["et_dow"], [
    ("Mon-Thu", d["et_dow"].isin([0, 1, 2, 3])), ("Fri", d["et_dow"] == 4),
    ("Sat", d["et_dow"] == 5), ("Sun", d["et_dow"] == 6)])
desc_block("et_hour", d["et_hour"], [
    ("<=12", d["et_hour"] <= 12), ("13-17", (d["et_hour"] >= 13) & (d["et_hour"] <= 17)),
    ("18-19", (d["et_hour"] >= 18) & (d["et_hour"] <= 19)), ("20+", d["et_hour"] >= 20)])
desc_block("alt_dist", d["alt_dist"], [
    ("0", d["alt_dist"] == 0), ("1", d["alt_dist"] == 1), ("2-3", between(d["alt_dist"], 2, 3)),
    ("4-6", between(d["alt_dist"], 4, 6)), ("7+", d["alt_dist"] >= 7)])
desc_block("quote", d["quote"], [
    ("<=15m", d["quote"] <= 15), ("30m", d["quote"] == 30), ("45m", d["quote"] == 45),
    ("60m", d["quote"] == 60), (">=120m", d["quote"] >= 120)])
desc_block("week", d["week"], [
    ("1-2", d["week"] <= 2), ("3-4", between(d["week"], 3, 4)), ("5-8", between(d["week"], 5, 8)),
    ("9-10", between(d["week"], 9, 10)), ("11+", d["week"] >= 11)])
pd.DataFrame(desc).to_csv(os.path.join(OUT, "descriptive_bins_039R3.csv"), index=False)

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
    h = h.merge(games[[c for c in games.columns if c.startswith("h_") or c.startswith("a_") or c == "game_id"]].copy(),
                on="game_id", how="left")
    pos = h["pos"].to_numpy()
    def side_col(base):
        return np.where(pos == "home", h[f"h_{base}"], np.where(pos == "away", h[f"a_{base}"], np.nan))
    def opp_col(base):
        return np.where(pos == "home", h[f"a_{base}"], np.where(pos == "away", h[f"h_{base}"], np.nan))
    h["team_rest"] = side_col("rest")
    h["opp_rest"] = opp_col("rest")
    h["team_prev_margin"] = side_col("prev_margin")
    h["opp_prev_margin"] = opp_col("prev_margin")
    h["team_l4_margin"] = side_col("l4_margin")
    h["opp_l4_margin"] = opp_col("l4_margin")
    h["team_l8_margin"] = side_col("l8_margin")
    h["opp_l8_margin"] = opp_col("l8_margin")
    h["team_pbr"] = side_col("prior_blowout_rate21")
    h["opp_pbr"] = opp_col("prior_blowout_rate21")
    h["team_pwr"] = side_col("prior_win_rate")
    h["team_pclose"] = side_col("prior_close_rate7")
    h["team_n7"] = side_col("np_7d")
    h["team_n13"] = side_col("np_13d")
    h["team_n20"] = side_col("np_20d")
    h["team_n27"] = side_col("np_27d")
    h["team_n3"] = side_col("np_3d")
    h["team_nprior"] = side_col("nprior")
    h["team_prev_home"] = side_col("prev_is_home")
    h["team_prev_total"] = side_col("prev_total")
    h["team_prev_pf"] = side_col("prev_pf")
    h["team_prev_pa"] = side_col("prev_pa")
    h["team_streak"] = side_col("streak")
    h["rest_diff"] = h["team_rest"] - h["opp_rest"]
    h["min_rest"] = h[["h_rest", "a_rest"]].min(axis=1)
    h["max_rest"] = h[["h_rest", "a_rest"]].max(axis=1)
    h["avg_rest"] = h[["h_rest", "a_rest"]].mean(axis=1)
    h["abs_rest_diff"] = (h["h_rest"] - h["a_rest"]).abs()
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
    h["game_prev_any_blowout21"] = (h["h_prev_margin"].abs() >= 21) | (h["a_prev_margin"].abs() >= 21)
    h["game_prev_both_blowout21"] = (h["h_prev_margin"].abs() >= 21) & (h["a_prev_margin"].abs() >= 21)
    h["game_prev_any_close7"] = (h["h_prev_margin"].abs() <= 7) | (h["a_prev_margin"].abs() <= 7)
    h["game_prev_any_loss_blowout"] = (h["h_prev_margin"] <= -21) | (h["a_prev_margin"] <= -21)
    h["game_prev_any_win_blowout"] = (h["h_prev_margin"] >= 21) | (h["a_prev_margin"] >= 21)
    h["game_max_pbr"] = h[["h_prior_blowout_rate21", "a_prior_blowout_rate21"]].max(axis=1)
    h["game_l4_mismatch"] = (h["h_l4_margin"] - h["a_l4_margin"]).abs()
    h["game_l4_both_abs14"] = (h["h_l4_margin"].abs() >= 14) & (h["a_l4_margin"].abs() >= 14)
    h["game_any_np13_ge2"] = (h["h_np_13d"] >= 2) | (h["a_np_13d"] >= 2)
    h["game_any_np27_ge3"] = (h["h_np_27d"] >= 3) | (h["a_np_27d"] >= 3)
    h["game_any_np3_ge2"] = (h["h_np_3d"] >= 2) | (h["a_np_3d"] >= 2)
    # fields absent from supplemental export -> default/NaN
    for c in ["alt_dist", "fam_max_line", "game_spread_k", "game_total_k", "n_tickers_game", "legs_game",
              "et_dow", "et_hour", "week", "spread_total_ratio", "team_rank", "opp_rank"]:
        h[c] = np.nan
    h["neutral"] = False
    h["conf_game"] = False
    h["fbs_game"] = False
    h["season_type"] = "unknown"
    h["conf_tier"] = "unknown"
    h["rank_struct"] = "none"
    h["team_ranked"] = False
    h["team_top10"] = False
    h["is_team"] = h["pos"].isin(["home", "away"])
    h["pos_home"] = h["pos"] == "home"
    h["pos_away"] = h["pos"] == "away"
    h["pos_na"] = h["pos"] == "na"
    h["quote60"] = False
    h["quote30"] = False
    h["width_le1"] = False
    h["ask_ge90"] = h["ask"] >= 0.90
    return h

supp_feat = make_holdout_features(hold_supp)
supp_settled_feat = supp_feat[supp_feat["leg_result"].isin(["hit", "miss"])].copy()
frozen_pname = pname_by_cell.get(frozen["selected_cell"])

def score_hold(dh, label):
    if dh is None or len(dh) == 0 or frozen_pname is None:
        return {"label": label, "n": 0, "hit": None, "mean_fill": None,
                "games": [], "dates": [], "note": "no rows or no frozen mask"}
    try:
        m = pd.Series(P[frozen_pname](dh), index=dh.index).fillna(False).astype(bool)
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
        "alt_dist_nonnull": int(pd.to_numeric(supp_settled_feat["alt_dist"], errors="coerce").notna().sum()) if len(supp_settled_feat) else 0,
    },
    "frozen_rule_settled_supp_score": score_hold(supp_settled_feat, "settled_holdout_ET"),
    "frozen_rule_all_supp_score": score_hold(supp_feat, "all_holdout_ET"),
    "note": ("Official NCAAF extracts have 0 rows >=2026-12-28. Supplemental export settled holdout is one game "
             "(HOU-ORE, 2026-12-29 ET); pit pregame spread/total and ladder/calendar fields are unavailable for "
             "12-29/30 games, so most new rules have 0 evaluable holdout rows."),
}
with open(os.path.join(OUT, "holdout_score_039R3.json"), "w") as f:
    json.dump(holdout_supp, f, indent=2, default=str)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid",
        "p_cons", "q_bh_new", "folds_same", "folds_tested", "fold_ok", "disc_pass", "tier", "verdict"]
def top_table(df, tier, k=15):
    x = df[df["tier"] == tier].sort_values("edge", ascending=(tier == "AVOID")).head(k)
    return x[[c for c in cols if c in x.columns]].to_dict("records")

summary = {
    "lane": "GB200-039-R2 refill3 NCAAF G_minutes_rest",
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
    "rest_nonnull_legs": int(d["min_rest"].notna().sum()),
    "team_rest_nonnull_legs": int(d["team_rest"].notna().sum()),
    "structural_zeros": {
        "b2b_le1_team_n": int((d["is_team"] & (d["team_rest"] <= 1)).sum()),
        "three_in_four_team_n": int((d["is_team"] & (d["team_n3"] >= 2)).sum()),
        "min_team_rest_seen": float(d["team_rest"].min()) if d["team_rest"].notna().any() else None,
        "rest_counts_le7": {str(k): int(v) for k, v in d.loc[d["is_team"], "team_rest"].value_counts().sort_index().head(8).items()},
    },
    "calendar_coverage": {
        "et_dow_nonnull": int(d["et_dow"].notna().sum()),
        "et_hour_nonnull": int(d["et_hour"].notna().sum()),
        "week_nonnull": int(d["week"].notna().sum()),
        "et_dow_counts": {str(int(k)): int(v) for k, v in d["et_dow"].value_counts().sort_index().items()},
        "et_hour_le12": int((d["et_hour"] <= 12).sum()),
        "et_hour_13_17": int(((d["et_hour"] >= 13) & (d["et_hour"] <= 17)).sum()),
        "et_hour_ge18": int((d["et_hour"] >= 18).sum()),
        "neutral_n": int(d["neutral"].sum()),
        "conf_game_n": int(d["conf_game"].sum()),
        "fbs_game_n": int(d["fbs_game"].sum()),
        "postseason_n": int((d["season_type"] == "postseason").sum()),
    },
    "holdout_official_n": hold_kalshi_n,
    "n_variants_defined": int(len(variant_defs)),
    "n_variants_unique_new": int(len(uniq)),
    "n_duplicate_masks_internal": int(dup_internal),
    "n_duplicate_masks_prior_039R2": int(dup_prior),
    "n_evaluable": int(m_new),
    "n_by_family_defined": pd.Series([v[1] for v in variant_defs]).value_counts().to_dict(),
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
    "prior_039R2_variants_defined": 585,
    "top_keep": top_table(ev, "KEEP", 20),
    "top_avoid": top_table(ev, "AVOID", 20),
    "frozen_rule": frozen,
    "holdout_supplemental": holdout_supp,
    "descriptive_bins": desc,
    "redteam_overall": rt_df[rt_df["cut"] == "ALL"][["rule", "n", "dates", "games", "hit", "ask", "mid", "edge", "p_cons"]].to_dict("records"),
    "top_diag": diag_rows,
}
with open(os.path.join(OUT, "summary_039R3_NCAAF.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

with open(os.path.join(OUT, "multiple_testing_ledger_039R3.jsonl"), "w") as f:
    rec = {
        "recorded_pt": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lane": "GB200-039-R2_refill3_ncaaf_G_minutes_rest",
        "sport": "NCAAF",
        "variants_defined": int(len(variant_defs)),
        "variants_unique_new": int(len(uniq)),
        "duplicates_internal": int(dup_internal),
        "duplicates_prior_039R2": int(dup_prior),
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
print("calendar", summary["calendar_coverage"])
print("variants defined/unique/evaluable", len(variant_defs), len(uniq), m_new, "dup_internal", dup_internal, "dup_prior", dup_prior)
print("by family eval", summary["n_by_family_evaluable"])
print("bh/bonf/bonf_comb/fold_ok/disc", summary["bh_pass"], summary["bonf_new_pass"], summary["bonf_combined_pass"], summary["fold_ok"], summary["disc_pass"],
      "keep/avoid", summary["disc_pass_keep"], summary["disc_pass_avoid"])
print("frozen", frozen)
print("top KEEP:")
for r in summary["top_keep"][:10]:
    print(" ", r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), round(r["p_cons"], 5), r["fold_ok"], r["disc_pass"])
print("top AVOID:")
for r in summary["top_avoid"][:10]:
    print(" ", r["cell"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), round(r["p_cons"], 5), r["fold_ok"], r["disc_pass"])
print("holdout supp", {k: holdout_supp[k] for k in ["official_kalshi_rows_ge_2026_12_28", "supp_rows_ge_2026_12_28_ET", "supp_settled_rows", "supp_settled_games", "supp_settled_hit", "supp_settled_mean_fill"]})
print("frozen holdout score", holdout_supp["frozen_rule_settled_supp_score"])
print("redteam overall")
for r in summary["redteam_overall"]:
    print(" ", r["rule"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["edge"], 4), round(r["p_cons"], 5))
