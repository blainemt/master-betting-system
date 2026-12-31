#!/usr/bin/env python3
"""GB200-009 R2 (refill pass 2) NHL 80-95% band -- NEW discovery variants + red-team checks.

Discovery only (is_holdout == 0). Holdout is NOT read here.
All outputs go to research/freebuff_runs/gb200_009_refill2_nhl_band_situations_work/.
NHL only; never pooled with other sports.
"""
import json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill2_nhl_band_situations_work")
WORK.mkdir(parents=True, exist_ok=True)


def load_real():
    d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    return d


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan,
                    t=np.nan, p2=np.nan, games=0, wilson_lo=np.nan)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan; p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
        se = float(math.sqrt(max(var, 1e-18)))
        p2 = (0.0 if abs(edge) > 0 else 1.0) if se == 0 else float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    hit = float(g["hit"].mean()); k = int(g["hit"].sum())
    z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=k, hit=round(hit, 4), price=round(float(g["price"].mean()), 4),
                edge=round(edge, 4), se=round(se, 4) if se == se else np.nan,
                t=round(edge / se, 3) if se == se and se > 0 else np.nan,
                p2=round(p2, 4) if p2 == p2 else np.nan, games=int(g[cluster].nunique()),
                wilson_lo=round(wl, 4),
                mp_mean=round(float(g["mp"].mean()), 4) if ("mp" in g.columns and g["mp"].notna().any()) else np.nan)


def date_p(g, date_col="placed_date"):
    n = len(g)
    if n == 0 or g[date_col].nunique() < 2:
        return np.nan
    edge = float(g["y"].mean())
    grp = g.groupby(date_col)["y"].agg(["sum", "count"])
    m = len(grp)
    resid = grp["sum"].values - grp["count"].values * edge
    var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 0.0 if abs(edge) > 0 else 1.0
    return float(2 * stats.t.sf(abs(edge / se), df=m - 1))


def bh(p, q=0.10):
    p = np.asarray(p, float); n = len(p)
    out = np.zeros(n, bool)
    if n == 0:
        return out
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    out[o[:k]] = True
    return out


def top_share(g, col):
    vc = g[col].astype(str).value_counts()
    return (str(vc.index[0]), round(float(vc.iloc[0] / len(g)), 3), int(vc.iloc[0])) if len(vc) else (None, np.nan, 0)


def loo_date(g):
    vc = g["placed_date"].value_counts()
    loo = []
    for dt in vc.index:
        gg = g[g.placed_date != dt]
        if len(gg) >= 10:
            loo.append(float(gg["y"].mean()))
    return (round(min(loo), 4), round(max(loo), 4)) if loo else (np.nan, np.nan)


# =================== load + features ===================
d = load_real()
disc = d[d.is_holdout == 0].copy().reset_index(drop=True)
dates = sorted(disc["placed_date"].unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))
def fold_of_dt(dt):
    return "F1" if dt < c1 else ("F2" if dt < c2 else "F3")


fold_map = {}
for f in ["F1", "F2", "F3"]:
    fdates = [dt for dt in dates if fold_of_dt(dt) == f]
    fold_map[f] = {"start": str(min(fdates)), "end": str(max(fdates))}


def fold_info(g):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        out[f"n_{f}"] = int(len(gg))
        out[f"edge_{f}"] = round(float(gg["y"].mean()), 4) if len(gg) else np.nan
        edges.append(out[f"edge_{f}"])
    sign = 1 if g["y"].mean() > 0 else -1
    tested = [(out[f"n_{f}"] >= 10, out[f"edge_{f}"]) for f in ["F1", "F2", "F3"]]
    valid = [e for ok, e in tested if ok and np.isfinite(e)]
    out["folds_valid"] = len(valid)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in valid)) if sign != 0 else 0
    out["fold_min_edge"] = round(float(min(valid)), 4) if valid else np.nan
    out["fold_max_edge"] = round(float(max(valid)), 4) if valid else np.nan
    out["fold_stable"] = bool(len(valid) >= 2 and out["folds_same_sign"] >= 2 and
                              all(np.sign(e) == sign for e in valid) and abs(out["fold_min_edge"]) >= 0.005)
    return out


# ---- new feature construction ----
full = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
full["series_full"] = full["market_ticker"].str.split("-").str[0]
full["start_et"] = pd.to_datetime(full["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
# slate size: distinct NHL games starting on same ET calendar date (covariate only, no outcomes)
nhl_full = full[full.sport == "nhl"].copy()
slate_games = nhl_full.groupby(nhl_full["start_et"].dt.date)["game_key"].nunique()
disc["start_et"] = pd.to_datetime(disc["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
disc["placed_et"] = pd.to_datetime(disc["placed"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
disc["slate_games"] = disc["start_et"].dt.date.map(slate_games).astype(float)
ticket_sz = full.groupby("ticket").size()
disc["ticket_size"] = disc["ticket"].map(ticket_sz).astype(float)

disc["suffix"] = disc["market_ticker"].str.rsplit("-", n=1).str[-1]
disc["mtype2"] = disc["mtype2"].fillna(disc["mtype"]).astype(str)


def prop_thr(row):
    s, suf = row["series"], str(row["suffix"])
    if s.startswith("KXNHLPTS"):
        return "PTS2" if suf == "2" else ("PTS3" if suf == "3" else "PTS_other")
    if s.startswith("KXNHLGOAL"):
        return "GOAL1" if suf == "1" else "GOAL2"
    if s.startswith("KXNHLAST"):
        return "AST2" if suf == "2" else "AST1"
    if s.startswith("KXNHLTOTAL"):
        return "GAME_TOTAL"
    if s.startswith("KXNHLTEAMTOTAL"):
        return "TEAM_TOTAL"
    if "SPREAD" in s:
        return "GAME_SPREAD"
    return "GAME_OTHER"


disc["f_prop_thr"] = disc.apply(prop_thr, axis=1)


def prop_bar(row):
    t = row["f_prop_thr"]
    if t in ("GOAL1", "PTS_other", "AST1"):
        return "1+"
    if t in ("PTS2", "GOAL2", "AST2"):
        return "2+"
    if t == "PTS3":
        return "3+"
    return "game"


disc["f_prop_bar"] = disc.apply(prop_bar, axis=1)
disc["f_is_prop"] = np.where(disc["f_prop_bar"] != "game", "prop", "game")
disc["f_placed_hour"] = pd.cut(disc["placed_et"].dt.hour, [-1, 11, 14, 17, 21, 24],
                               labels=["am_lt12", "12-14", "15-17", "18-21", "22-23"]).astype(str)
disc["f_slate_size"] = pd.cut(disc["slate_games"], [0, 4, 8, 100], labels=["1-4", "5-8", "9+"]).astype(str)
disc["f_series"] = np.where(disc["series"].isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLTOTAL", "KXNHLSPREAD", "KXNHLTEAMTOTAL"]),
                            disc["series"], "other")
disc["f_ticket_size"] = pd.cut(disc["ticket_size"], [0, 10, 25, 45, 200], labels=["<=10", "11-25", "26-45", "46+"]).astype(str)

# prior dims (same definitions as prior lanes)
start_et_all = pd.to_datetime(disc["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
disc["f_market"] = disc["mtype2"]
disc["f_side"] = disc["side"].astype(str)
disc["f_band"] = pd.cut(disc["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
disc["f_live"] = disc["live"].map({True: "live", False: "pregame"}).fillna("unk")
disc["f_lead_h"] = pd.cut(disc["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                          labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str).fillna("unk")
disc.loc[disc["live"].fillna(False).astype(bool), "f_lead_h"] = "after_start"
disc["f_rest"] = disc["rest_days"].map(lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
disc["f_b2b"] = disc["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
disc["f_opp_b2b"] = disc["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")


def gap_bin(v):
    if pd.isna(v):
        return "no_model"
    if abs(v) < 1e-9:
        return "=0"
    if v < -0.05:
        return "<-5c"
    if v < -0.02:
        return "-5..-2c"
    if v < 0:
        return "-2..0c"
    if v < 0.02:
        return "0..2c"
    if v < 0.05:
        return "2..5c"
    return "5c+"


disc["f_gap"] = disc["gap"].map(gap_bin)
disc["f_model"] = pd.cut(disc["mp"], [0, 0.80, 0.85, 0.90, 0.95, 1.01], right=False,
                         labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
disc.loc[disc["mp"].isna(), "f_model"] = "no_model"
disc["f_home_away"] = disc["home_away"].fillna("unk").astype(str)
disc["f_start_et"] = pd.cut(start_et_all.dt.hour, [-1, 14, 17, 19, 21, 24],
                            labels=["<15", "15-17", "18-19", "20-21", "22+"]).astype(str).fillna("unk")
disc["f_weekend"] = np.where(start_et_all.dt.dayofweek >= 5, "weekend", "weekday")
disc["f_price_cent"] = disc["price"].round(2).map(lambda v: f"{int(round(v*100))}c")
disc["f_n_tickets"] = pd.cut(disc["n_tickets"], [0, 1, 3, 6, 100], labels=["1", "2-3", "4-6", "7+"]).astype(str)
for c in ["f_prop_thr", "f_prop_bar", "f_is_prop", "f_placed_hour", "f_slate_size", "f_series", "f_ticket_size"]:
    disc[c] = disc[c].astype(str).fillna("unk").astype(object)

# =================== RED-TEAM (pre-specified checks, discovery only) ===================
rt = {}
rt["baseline"] = cluster_stats(disc)
rt["baseline_date_p"] = round(date_p(disc), 4)
rt["eq_fallback_rows"] = int(disc.eq_fallback.sum())


def cand_report(mask, extra_split=None):
    g = disc[mask]
    out = {"all": cluster_stats(g), "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
           "folds": fold_info(g), "dates": int(g.placed_date.nunique()),
           "top_date": top_share(g, "placed_date"),
           "top_game": top_share(g, "game_key"),
           "loo_date": loo_date(g),
           "eq_fallback_share": round(float(g.eq_fallback.mean()), 4)}
    if extra_split:
        for k, m2 in extra_split(g).items():
            out[k] = cluster_stats(g[m2.values])
    return out


p91 = disc.price.round(2).eq(0.91)
n1_8386 = (disc.n_tickets == 1) & (disc.price >= 0.83) & (disc.price < 0.86)
s2021_away = disc.f_start_et.eq("20-21") & disc.home_away.eq("away")
wknd_8689 = disc.f_weekend.eq("weekend") & (disc.price >= 0.86) & (disc.price < 0.89)
n23_m9095 = disc.n_tickets.isin([2, 3]) & (disc.mp >= 0.90) & (disc.mp < 0.95)
pts_m9095 = disc.f_market.eq("prop_pts") & (disc.mp >= 0.90) & (disc.mp < 0.95)
pts_8386 = disc.f_market.eq("prop_pts") & (disc.price >= 0.83) & (disc.price < 0.86)

rt["r1_price91"] = cand_report(
    p91,
    lambda g: {
        "prop": g.f_is_prop.eq("prop"), "game": g.f_is_prop.eq("game"),
        "pts_no": g.f_market.eq("prop_pts") & g.side.eq("no"),
        "non_pts": ~g.f_market.eq("prop_pts"),
        "n_tickets_1": g.n_tickets.eq(1), "n_tickets_gt1": g.n_tickets.gt(1),
        "excl_fallback": ~g.eq_fallback,
        "by_band_90_92": (g.price >= 0.90) & (g.price < 0.92),
    })
rt["r1_price91"]["ticket_concentration"] = top_share(disc[p91], "ticket")
rt["r1_price91"]["market_mix"] = disc[p91].f_prop_thr.value_counts().to_dict()
rt["r1_price91"]["date_mix_top6"] = {str(k): int(v) for k, v in disc[p91].placed_date.value_counts().head(6).items()}

rt["r1_n1_8386"] = cand_report(
    n1_8386,
    lambda g: {"prop": g.f_is_prop.eq("prop"), "game": g.f_is_prop.eq("game"),
               "prop_pts": g.f_market.eq("prop_pts"), "non_pts": ~g.f_market.eq("prop_pts"),
               "pts2": g.f_prop_thr.eq("PTS2"), "pts3": g.f_prop_thr.eq("PTS3")})
rt["r1_n1_8386"]["market_mix"] = disc[n1_8386].f_prop_thr.value_counts().to_dict()
rt["r1_n1_8386"]["date_mix_top6"] = {str(k): int(v) for k, v in disc[n1_8386].placed_date.value_counts().head(6).items()}
rt["r1_n1_allbands"] = cluster_stats(disc[disc.n_tickets.eq(1)])

rt["r1_start20_21_away"] = cand_report(
    s2021_away,
    lambda g: {"prop": g.f_is_prop.eq("prop"), "game": g.f_is_prop.eq("game"),
               "side_no": g.side.eq("no"), "side_yes": g.side.eq("yes"),
               "excl_fallback": ~g.eq_fallback})
rt["r1_start20_21_away"]["team_concentration"] = top_share(disc[s2021_away], "subject_team")
rt["r1_start20_21_away"]["market_mix"] = disc[s2021_away].f_prop_thr.value_counts().to_dict()
rt["r1_start20_21_away"]["date_mix_top6"] = {str(k): int(v) for k, v in disc[s2021_away].placed_date.value_counts().head(6).items()}
rt["r1_start20_21_home"] = cluster_stats(disc[disc.f_start_et.eq("20-21") & disc.home_away.eq("home")])
rt["r1_start20_21_all"] = cluster_stats(disc[disc.f_start_et.eq("20-21")])

rt["r1_weekend_8689"] = cand_report(wknd_8689)
rt["r1_weekend_8689"]["date_mix"] = {str(k): int(v) for k, v in disc[wknd_8689].placed_date.value_counts().items()}

rt["r1_n23_model9095"] = cand_report(
    n23_m9095,
    lambda g: {"excl_fallback": ~g.eq_fallback, "fallback_only": g.eq_fallback})
rt["r1_n23_model9095"]["fallback_share"] = round(float(disc[n23_m9095].eq_fallback.mean()), 4)
rt["r1_n23_model9095"]["date_mix_top6"] = {str(k): int(v) for k, v in disc[n23_m9095].placed_date.value_counts().head(6).items()}

rt["prior_pts_model9095"] = cand_report(
    pts_m9095,
    lambda g: {"excl_fallback": ~g.eq_fallback,
               "pts2": g.f_prop_thr.eq("PTS2"), "pts3": g.f_prop_thr.eq("PTS3"),
               "n1": g.n_tickets.eq(1), "n_gt1": g.n_tickets.gt(1)})
rt["prior_pts_model9095"]["fallback_share"] = round(float(disc[pts_m9095].eq_fallback.mean()), 4)

rt["prior_pts_8386"] = cand_report(
    pts_8386,
    lambda g: {"n1": g.n_tickets.eq(1), "n_gt1": g.n_tickets.gt(1),
               "pts2": g.f_prop_thr.eq("PTS2"), "pts3": g.f_prop_thr.eq("PTS3")})
rt["prior_pts_8386"]["n1_pts2"] = cluster_stats(disc[pts_8386 & (disc.n_tickets == 1) & disc.f_prop_thr.eq("PTS2")])
rt["prior_pts_8386"]["n1_pts3"] = cluster_stats(disc[pts_8386 & (disc.n_tickets == 1) & disc.f_prop_thr.eq("PTS3")])

rt["prior_opp_b2b"] = cand_report(disc.opp_b2b.fillna(False).astype(bool))
rt["prior_opp_b2b"]["team_concentration"] = top_share(disc[disc.opp_b2b.fillna(False).astype(bool)], "subject_team")
rt["prior_band8689_oppb2b"] = cand_report((disc.price >= 0.86) & (disc.price < 0.89) & disc.opp_b2b.fillna(False).astype(bool))
rt["prior_band8689_oppb2b"]["team_concentration"] = top_share(
    disc[(disc.price >= 0.86) & (disc.price < 0.89) & disc.opp_b2b.fillna(False).astype(bool)], "subject_team")

# avoid-side decomposition (new checks)
sp = disc.f_market.isin(["spread", "alt_spread"])
rt["avoid_spread"] = cand_report(sp, lambda g: {"side_no": g.side.eq("no"), "side_yes": g.side.eq("yes"),
                                                "band_80_86": g.price < 0.86, "band_86plus": g.price >= 0.86})
rt["avoid_92_95"] = cand_report(disc.price >= 0.92, lambda g: {"prop": g.f_is_prop.eq("prop"), "game": g.f_is_prop.eq("game")})
rt["avoid_live"] = cand_report(disc.live.fillna(False).astype(bool),
                               lambda g: {"prop": g.f_is_prop.eq("prop"), "game": g.f_is_prop.eq("game")})

# NEW-feature red-team: threshold and placement-hour
rt["new_pts3"] = cand_report(disc.f_prop_thr.eq("PTS3"),
                             lambda g: {"n1": g.n_tickets.eq(1), "n_gt1": g.n_tickets.gt(1),
                                        "excl_fallback": ~g.eq_fallback})
rt["new_pts3"]["ticket_concentration"] = top_share(disc[disc.f_prop_thr.eq("PTS3")], "ticket")
rt["new_pts3"]["date_mix_top6"] = {str(k): int(v) for k, v in disc[disc.f_prop_thr.eq("PTS3")].placed_date.value_counts().head(6).items()}
rt["new_pts3_no_model_frac"] = round(float(disc[disc.f_prop_thr.eq("PTS3")].mp.isna().mean()), 4)

# Kalshi supporting red-team / new checks
k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kk = k[k.sport == "NHL"].copy()
kk["hit"] = kk.outcome_hit.astype(float)
kk["price"] = kk["ask"].astype(float)
kk["y"] = kk.hit - kk.price
kk["tick"] = kk.price.round(2).map(lambda v: f"{int(round(v*100))}c")
krt = {"baseline": cluster_stats(kk, cluster="game"), "n": int(len(kk)), "games": int(kk.game.nunique())}
for label, mask in {
    "ask_91c": kk.tick.eq("91c"),
    "ask_90c": kk.tick.eq("90c"),
    "ask_92c": kk.tick.eq("92c"),
    "points_no_91c": (kk.stat_family == "NHL Points") & kk.tick.eq("91c"),
    "ask_93_95": kk.price >= 0.93,
}.items():
    g = kk[mask]
    loo = []
    for gm in g.game.unique():
        gg = g[g.game != gm]
        if len(gg) >= 10:
            loo.append(float(gg.y.mean()))
    krt[label] = {"st": cluster_stats(g, cluster="game"),
                  "loo_min": round(min(loo), 4) if loo else np.nan,
                  "loo_max": round(max(loo), 4) if loo else np.nan}
krt["ask_tick_table"] = {t: cluster_stats(kk[kk.tick == t], cluster="game") for t in sorted(kk.tick.unique())}
rt["kalshi"] = krt

# fs_parlay real-vig red-team checks
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet",
                     columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source",
                              "line", "f_alt_line", "f_three_in_four", "f_travel", "f_line_vs_modal", "f_prior_miss",
                              "f_pct_min20", "f_min_mean"])
fs = fs[fs.sport.astype(str).str.upper() == "NHL"].copy()
fs = fs[(fs.ask >= 0.80) & (fs.ask < 0.95) & (fs.fair < fs.ask)].copy()
fs["price"] = fs["ask"].astype(float)
fs["y"] = fs.hit.astype(float) - fs.price
frt = {"n": int(len(fs)), "baseline": cluster_stats(fs, cluster="gid")}
for label, mask in {
    "ask_91c": fs.price.round(2).eq(0.91),
    "ask_93c": fs.price.round(2).eq(0.93),
    "line_0.5": fs.line.eq(0.5),
    "line_1.5": fs.line.eq(1.5),
    "line_2.5": fs.line.eq(2.5),
    "three_in_four": fs.f_three_in_four.eq(1) if fs.f_three_in_four.dtype != object else fs.f_three_in_four.astype(str).eq("1"),
    "prior_miss_hi": fs.f_prior_miss > fs.f_prior_miss.median(),
}.items():
    g = fs[mask]
    frt[label] = cluster_stats(g, cluster="gid")
rt["fs_parlay"] = frt

(WORK / "redteam_refill2.json").write_text(json.dumps(rt, indent=1, default=str))
print("REDTEAM written", len(json.dumps(rt)))

# =================== NEW discovery variants (real legs) ===================
B = disc.copy()
PRIOR = ["f_market", "f_side", "f_band", "f_live", "f_lead_h", "f_rest", "f_b2b", "f_opp_b2b",
         "f_gap", "f_model", "f_home_away", "f_price_cent", "f_n_tickets", "f_start_et", "f_weekend"]
NEW2 = ["f_prop_thr", "f_prop_bar", "f_placed_hour", "f_slate_size", "f_series", "f_is_prop", "f_ticket_size"]
ALLD = PRIOR + NEW2
rows = []


def add_cell(family, feat_names, keyvals, depth, min_n=30, min_games=5):
    mask = np.ones(len(B), dtype=bool)
    for fn, kv in zip(feat_names, keyvals):
        mask &= (B[fn].astype(str).values == str(kv))
    g = B[mask]
    if len(g) < min_n or g["game_key"].nunique() < min_games:
        return
    name = " AND ".join(f"{fn}={kv}" for fn, kv in zip(feat_names, keyvals))
    st = cluster_stats(g)
    fi = fold_info(g)
    r = {"family": family, "depth": depth, "rule": name, "dims": "|".join(feat_names),
         "spec": json.dumps({"feats": list(feat_names), "vals": [str(v) for v in keyvals]}),
         **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
         "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
         "n_dates": int(g["placed_date"].nunique())}
    r.update({k: (round(v, 4) if isinstance(v, float) else v) for k, v in fi.items()})
    r["direction"] = "keep" if st["edge"] > 0 else "avoid"
    rows.append(r)


for dim in NEW2:
    for lv in sorted(set(B[dim].astype(str).fillna("unk").tolist())):
        add_cell("new2_1way", [dim], [lv], "1way")
for n1 in NEW2:
    for other in ALLD:
        if other == n1:
            continue
        if other in NEW2 and NEW2.index(other) < NEW2.index(n1):
            continue
        sub = B.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30:
                continue
            add_cell("new2_2way", [n1, other], [v1, v2], "2way")
TRIPLES = [
    ("f_prop_thr", "f_band", "f_side"),
    ("f_prop_thr", "f_b2b", "f_opp_b2b"),
    ("f_prop_thr", "f_model", "f_band"),
    ("f_prop_bar", "f_band", "f_side"),
    ("f_prop_bar", "f_model", "f_band"),
    ("f_placed_hour", "f_band", "f_side"),
    ("f_placed_hour", "f_market", "f_side"),
    ("f_slate_size", "f_band", "f_home_away"),
    ("f_slate_size", "f_market", "f_side"),
    ("f_series", "f_band", "f_side"),
    ("f_ticket_size", "f_band", "f_side"),
    ("f_is_prop", "f_slate_size", "f_band"),
]
for tr in TRIPLES:
    sub = B.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 38:
            continue
        add_cell("new2_3way", list(tr), list(vals), "3way")

L = pd.DataFrame(rows).drop_duplicates(subset=["rule", "family"])
valid_p = L["p2"].notna()
m = int(valid_p.sum())
L["bh_pass"] = False
L.loc[valid_p, "bh_pass"] = bh(L.loc[valid_p, "p2"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = L["p2"] < bonf
L["usable_feature"] = ~L["rule"].str.contains("=unk|no_model", regex=True)
L["construction_metadata"] = L["rule"].str.contains("f_ticket_size|f_n_tickets")
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       (L["edge"].abs() >= 0.015) & (L["games"] >= 10) & (L["n"] >= 40))
L.to_csv(WORK / "refill2_scan_ledger.csv", index=False)

meta = {
    "study": "GB200-009-R2", "sport": "nhl", "band": "[0.80,0.95)",
    "discovery_rows": int(len(B)), "discovery_games": int(B.game_key.nunique()),
    "discovery_dates": [str(dates[0]), str(dates[-1])], "n_dates": int(len(dates)),
    "folds": fold_map, "variants_tested": int(len(L)), "valid_p_variants": m,
    "bh_pass": int(L["bh_pass"].sum()), "bonf_pass": int(L["bonf_pass"].sum()),
    "candidate_pass": int(L["candidate_pass"].sum()), "bonferroni_alpha": bonf,
    "families": L.groupby("family").size().to_dict(),
    "baseline": cluster_stats(B), "baseline_date_p": round(date_p(B), 4),
}
(WORK / "refill2_scan_meta.json").write_text(json.dumps(meta, indent=1, default=str))

pd.set_option("display.width", 320)
cols = ["family", "depth", "rule", "n", "hit", "price", "edge", "p2", "p2_date", "games", "n_dates",
        "n_F1", "edge_F1", "n_F2", "edge_F2", "n_F3", "edge_F3", "folds_same_sign", "folds_valid",
        "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("NEW R2 DISCOVERY VARIANTS:", len(L), "valid_p", m, "BH", int(L.bh_pass.sum()),
      "Bonf", int(L.bonf_pass.sum()), "candidate", int(L.candidate_pass.sum()))
print("\nTOP 20 BY p2 (usable, n>=40, games>=10):")
top = L[L.usable_feature & (L.n >= 40) & (L.games >= 10)].sort_values("p2").head(20)
print(top[cols].to_string(index=False) if len(top) else "(none)")
print("\nCANDIDATES:")
print(L[L.candidate_pass][cols].sort_values("edge", ascending=False).to_string(index=False) if L.candidate_pass.any() else "(none)")
print("\nTOP AVOID (edge<0 by p2):")
print(L[(L.edge < 0) & L.usable_feature].sort_values("p2").head(10)[cols].to_string(index=False))
print("\nTOP KEEP (edge>0 by p2):")
print(L[(L.edge > 0) & L.usable_feature].sort_values("p2").head(10)[cols].to_string(index=False))

# =================== supporting new variants: Kalshi + role probe ===================
srows = []


def add_s(family, feat_names, keyvals, df, cluster, min_n=25, min_games=5):
    mask = np.ones(len(df), dtype=bool)
    for fn, kv in zip(feat_names, keyvals):
        mask &= (df[fn].astype(str).values == str(kv))
    g = df[mask]
    if len(g) < min_n or g[cluster].nunique() < min_games:
        return
    st = cluster_stats(g, cluster=cluster)
    name = " AND ".join(f"{fn}={kv}" for fn, kv in zip(feat_names, keyvals))
    dcol = "placed_date" if "placed_date" in df.columns else ("date" if "date" in df.columns else "slate_date")
    srows.append({"family": family, "depth": "1way" if len(feat_names) == 1 else "2way", "rule": name,
                  **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
                  "p2_date": round(date_p(g, dcol), 4) if np.isfinite(date_p(g, dcol)) else np.nan})


# Kalshi new dims
KK = kk.copy()
KK["f_qpg"] = pd.cut(KK.groupby("game")["kalshi_ticker"].transform("size"), [0, 3, 5, 9, 100],
                     labels=["2-3", "4-5", "6-9", "10+"]).astype(str)
dt = pd.to_datetime(KK["date"], errors="coerce")
KK["f_dow"] = np.where(dt.dt.dayofweek >= 5, "weekend", "weekday")
KK["f_mid_band"] = pd.cut((KK.bid + KK.ask) / 2, [0.80, 0.85, 0.90, 0.95, 1.0], right=False,
                          labels=["mid80-85", "mid85-90", "mid90-95", "mid95+"]).astype(str)
KK["f_stat"] = KK.stat_family.astype(str)
KK["f_legtype"] = KK.leg_type.astype(str)
KK["f_side"] = KK.side.astype(str)
KK["f_band"] = pd.cut(KK.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501], labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
KNEW = ["tick", "f_qpg", "f_dow", "f_mid_band"]
for c in KNEW + ["f_stat", "f_legtype", "f_side", "f_band"]:
    KK[c] = KK[c].astype(str).fillna("unk").astype(object)
for dim in KNEW:
    for lv in sorted(set(KK[dim].astype(str).fillna("unk").tolist())):
        add_s("kalshi_new_1way", [dim], [lv], KK, "game")
for n1 in KNEW:
    for other in ["f_stat", "f_legtype", "f_side", "f_band"]:
        sub = KK.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 25:
                continue
            add_s("kalshi_new_2way", [n1, other], [v1, v2], KK, "game")

# Role probe new dims (overlaps discovery, NOT independent; no holdout)
rows_j = []
with open(BASE / "inputs/real_legs_preholdout.jsonl") as f:
    for line in f:
        r = json.loads(line)
        if r.get("sport") == "nhl":
            rows_j.append(r)
rp = pd.DataFrame(rows_j)
rp["hit"] = rp.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
rp = rp[(rp.ask >= 0.80) & (rp.ask < 0.95) & rp.hit.notna()].sort_values("placed").drop_duplicates("ticker").copy()
rp["y"] = rp.hit - rp.ask
rp["price"] = rp["ask"]
rp["game"] = rp.event_id.astype(str)
miss = rp.event_id.isna()
rp.loc[miss, "game"] = "T:" + rp.loc[miss, "ticker"].str.split("-").str[1]
rp["f_market"] = rp["market"].astype(str)
rp["f_side"] = rp["side"].astype(str)
rp["f_band"] = pd.cut(rp["ask"], [0.80, 0.85, 0.90, 0.95], right=False, labels=["80-85", "85-90", "90-95"]).astype(str)
rp["f_l10_reach"] = pd.cut(rp.l10_reach, [-0.001, 0.1, 0.2, 0.4, 1.001],
                           labels=["<=0.1", "0.2", "0.3-0.4", "0.5+"]).astype(str)
rp.loc[rp.l10_reach.isna(), "f_l10_reach"] = "unk"
rp["f_season_min"] = pd.cut(rp.season_min, [0, 15, 18, 21, 100], labels=["<15", "15-18", "18-21", "21+"]).astype(str)
rp.loc[rp.season_min.isna(), "f_season_min"] = "unk"
rp["f_pos"] = rp["pos"].fillna("unk").astype(str)
rp["f_reused"] = rp.ticket_reuse.map({True: "reused", False: "not_reused"}).fillna("unk")
rp["f_p_source"] = rp.p_source.fillna("none").astype(str)


def rp_bar(row):
    m = str(row["market"])
    t = row["thr"]
    if m in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST") and pd.notna(t):
        return "1+" if t <= 1 else ("2+" if t <= 2 else "3+")
    return "game"


rp["f_prop_bar"] = rp.apply(rp_bar, axis=1)
RNEW = ["f_l10_reach", "f_season_min", "f_pos", "f_reused", "f_p_source", "f_prop_bar"]
for c in RNEW + ["f_market", "f_band", "f_side"]:
    rp[c] = rp[c].astype(str).fillna("unk").astype(object)
for dim in RNEW:
    for lv in sorted(set(rp[dim].astype(str).fillna("unk").tolist())):
        add_s("role_new_1way", [dim], [lv], rp, "game")
for n1 in ["f_l10_reach", "f_season_min", "f_prop_bar", "f_pos"]:
    for other in ["f_market", "f_band", "f_side"]:
        sub = rp.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 25:
                continue
            add_s("role_new_2way", [n1, other], [v1, v2], rp, "game")

S = pd.DataFrame(srows).drop_duplicates(subset=["family", "rule"])
for fam in S["family"].unique():
    idx = S.index[S.family == fam]
    vp = S.loc[idx, "p2"].notna()
    mf = int(vp.sum())
    S.loc[idx, "bh_pass"] = False
    if mf:
        S.loc[idx[vp], "bh_pass"] = bh(S.loc[idx[vp], "p2"].values, q=0.10)
    S.loc[idx, "bonf_pass"] = S.loc[idx, "p2"] < 0.05 / max(mf, 1)
S.to_csv(WORK / "supporting_scan_ledger.csv", index=False)
smeta = {"study": "GB200-009-R2 supporting", "kalshi_n": int(len(KK)), "kalshi_games": int(KK.game.nunique()),
         "role_n": int(len(rp)), "role_games": int(rp.game.nunique()),
         "role_dates": [str(rp.slate_date.min()), str(rp.slate_date.max())],
         "families": S.groupby("family").size().to_dict(),
         "bh_pass": S.groupby("family")["bh_pass"].sum().astype(int).to_dict()}
(WORK / "supporting_meta.json").write_text(json.dumps(smeta, indent=1, default=str))
print("\nSUPPORTING VARIANTS:", len(S), S.family.value_counts().to_dict())
print("SUPPORTING TOP 12 BY p2:")
sc = ["family", "rule", "n", "hit", "price", "edge", "p2", "games", "bh_pass", "bonf_pass"]
print(S.sort_values("p2").head(12)[sc].to_string(index=False))
