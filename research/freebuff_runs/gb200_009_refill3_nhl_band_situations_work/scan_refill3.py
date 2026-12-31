#!/usr/bin/env python3
"""GB200-009 R3 (refill pass 3) NHL 80-95% band -- NEW discovery variants + red-team checks.

Discovery only (is_holdout == 0). Holdout is NOT read here.
All outputs go to research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work/.
NHL only; never pooled with other sports.
"""
import json, math, hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work")
WORK.mkdir(parents=True, exist_ok=True)


def load_real(band=True):
    d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    d = d[d.sport == "nhl"].copy()
    if band:
        d = d[(d.price >= 0.80) & (d.price < 0.95)].copy()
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
                wilson_lo=round(wl, 4))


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
    if col not in g.columns:
        return (None, np.nan, 0)
    vc = g[col].dropna().astype(str).value_counts()
    return (str(vc.index[0]), round(float(vc.iloc[0] / max(len(g), 1)), 3), int(vc.iloc[0])) if len(vc) else (None, np.nan, 0)


def loo_date(g):
    vc = g["placed_date"].value_counts()
    loo = []
    for dt in vc.index:
        gg = g[g.placed_date != dt]
        if len(gg) >= 10:
            loo.append(float(gg["y"].mean()))
    return (round(min(loo), 4), round(max(loo), 4)) if loo else (np.nan, np.nan)


def loo_col(g, col, min_left=10):
    g = g[g[col].notna()]
    vc = g[col].astype(str).value_counts()
    loo = []
    for v in vc.index:
        gg = g[g[col].astype(str) != v]
        if len(gg) >= min_left:
            loo.append(float(gg["y"].mean()))
    return (round(min(loo), 4), round(max(loo), 4)) if loo else (np.nan, np.nan)


# =================== load + features ===================
d = load_real(True)
disc = d[d.is_holdout == 0].copy().reset_index(drop=True)
dates = sorted(disc["placed_date"].unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))
fold_map = {f: {"start": str(min([dt for dt in dates if (f == "F1" and dt < c1) or (f == "F2" and c1 <= dt < c2) or (f == "F3" and dt >= c2)])),
                "end": str(max([dt for dt in dates if (f == "F1" and dt < c1) or (f == "F2" and c1 <= dt < c2) or (f == "F3" and dt >= c2)]))}
            for f in ["F1", "F2", "F3"]}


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


full = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
nhl_full = full[full.sport == "nhl"].copy()
nhl_full["start_et"] = pd.to_datetime(nhl_full["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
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
disc["f_prop_bar"] = disc["f_prop_thr"].map({
    "GOAL1": "1+", "PTS_other": "1+", "AST1": "1+", "PTS2": "2+", "GOAL2": "2+", "AST2": "2+",
    "PTS3": "3+", "GAME_TOTAL": "game", "TEAM_TOTAL": "game", "GAME_SPREAD": "game", "GAME_OTHER": "game"})
disc["f_is_prop"] = np.where(disc["f_prop_bar"] != "game", "prop", "game")
disc["f_placed_hour"] = pd.cut(disc["placed_et"].dt.hour, [-1, 11, 14, 17, 21, 24],
                               labels=["am_lt12", "12-14", "15-17", "18-21", "22-23"]).astype(str)
disc["f_slate_size"] = pd.cut(disc["slate_games"], [0, 4, 8, 100], labels=["1-4", "5-8", "9+"]).astype(str)
disc["f_series"] = np.where(disc["series"].isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLTOTAL", "KXNHLSPREAD", "KXNHLTEAMTOTAL"]),
                            disc["series"], "other")
disc["f_ticket_size"] = pd.cut(disc["ticket_size"], [0, 10, 25, 45, 200], labels=["<=10", "11-25", "26-45", "46+"]).astype(str)

# prior dims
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
disc["f_start_et"] = pd.cut(disc["start_et"].dt.hour, [-1, 14, 17, 19, 21, 24],
                            labels=["<15", "15-17", "18-19", "20-21", "22+"]).astype(str).fillna("unk")
disc["f_weekend"] = np.where(disc["start_et"].dt.dayofweek >= 5, "weekend", "weekday")
disc["f_price_cent"] = disc["price"].round(2).map(lambda v: f"{int(round(v*100))}c")
disc["f_n_tickets"] = pd.cut(disc["n_tickets"], [0, 1, 3, 6, 100], labels=["1", "2-3", "4-6", "7+"]).astype(str)

# ---- NEW R3 feature construction ----
# 1. lead time fine
def lead_fine_mask(row):
    return row
disc["f_lead_fine"] = "unk"
lf = pd.cut(disc["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1, 2, 4, 8, 12, 24, 48, 1e9],
            labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h", "2-4h", "4-8h", "8-12h", "12-24h", "24-48h", "48h+"]).astype(str)
disc["f_lead_fine"] = lf.fillna("unk")
disc.loc[disc["live"].fillna(False).astype(bool), "f_lead_fine"] = "after_start"
# 2. same day placement (ET dates)
sd = (disc["start_et"].dt.tz_localize(None).dt.normalize() - disc["placed_et"].dt.tz_localize(None).dt.normalize()).dt.days
disc["f_same_day"] = np.where(sd.isna(), "unk", np.where(sd < 0, "after_start", np.where(sd == 0, "same_day", np.where(sd == 1, "day_before", "earlier"))))
# 3. day of week of game start ET
disc["f_dow"] = disc["start_et"].dt.dayofweek.map({0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}).fillna("unk")
# 4. placed hour finer
disc["f_placed_hour2"] = pd.cut(disc["placed_et"].dt.hour, [-1, 8, 11, 13, 15, 17, 19, 21, 24],
                                labels=["<9", "9-11", "12-13", "14-15", "16-17", "18-19", "20-21", "22+"]).astype(str)
# 5. exact n_tickets
disc["f_n_tick_exact"] = disc["n_tickets"].map(lambda v: "1" if v == 1 else ("2" if v == 2 else ("3" if v == 3 else ("4" if v == 4 else ("5-6" if v <= 6 else "7+")))))
# 6. player frequency proxy (pre-holdout reference, all NHL prices, is_holdout==0 only)
pre = nhl_full[nhl_full.is_holdout == 0]
pf = pre.dropna(subset=["player"]).groupby("player").size()
disc["f_player_freq"] = disc["player"].map(pf).fillna(0)
disc["f_player_freq"] = pd.cut(disc["f_player_freq"], [-1, 0, 1, 4, 9, 19, 1e9],
                               labels=["new", "1", "2-4", "5-9", "10-19", "20+"]).astype(str)
# 7. team and opponent
disc["f_team"] = disc["subject_team"].fillna("unk").astype(str)
gk = disc["game_key"].fillna("").astype(str)
away = gk.str[7:10]; home = gk.str[10:13]
disc["f_opp_team"] = np.where(disc["subject_team"].fillna("") == away, home,
                              np.where(disc["subject_team"].fillna("") == home, away, "unk"))
disc["f_opp_team"] = disc["f_opp_team"].replace("", "unk")
# 8. model source / agreement
disc["f_model_src"] = np.where(disc.cal_p.notna() & disc.model_p.notna(), "both",
                               np.where(disc.cal_p.notna(), "cal_only", np.where(disc.model_p.notna(), "model_only", "none")))
cmd = disc["cal_p"] - disc["model_p"]
disc["f_cal_model"] = np.where(cmd.isna(), "not_both",
                               np.where(cmd < -0.03, "cal<-3c", np.where(cmd < -0.01, "cal-3..-1c",
                                       np.where(cmd <= 0.01, "agree", np.where(cmd <= 0.03, "cal+1..3c", "cal>3c")))))
# 9. gap fine (non-fallback vs fallback)
disc["f_gap_fine"] = "no_model"
m = disc["mp"].notna()
disc.loc[m & ~disc["eq_fallback"], "f_gap_fine"] = np.where(
    disc.loc[m & ~disc["eq_fallback"], "gap"] < -0.02, "<-2c",
    np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0, "-2..0c",
             np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0.005, "0..0.5c",
                      np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0.01, "0.5..1c",
                               np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0.02, "1..2c",
                                        np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0.03, "2..3c",
                                                 np.where(disc.loc[m & ~disc["eq_fallback"], "gap"] < 0.05, "3..5c", "5c+")))))))
disc.loc[disc["eq_fallback"], "f_gap_fine"] = "fallback0"
# 10. rest fine
disc["f_rest_fine"] = disc["rest_days"].map(lambda v: "unk" if pd.isna(v) else (
    "b2b" if v <= 1 else ("2d" if v == 2 else ("3-4d" if v <= 4 else "5d+"))))
# 11. slate fine
disc["f_slate_fine"] = pd.cut(disc["slate_games"], [0, 2, 4, 6, 8, 11, 100],
                              labels=["1-2", "3-4", "5-6", "7-8", "9-11", "12+"]).astype(str)
# 12. legs per game fine
glegs = disc.groupby("game_key")["price"].transform("size")
disc["f_game_legs_fine"] = pd.cut(glegs, [0, 1, 3, 6, 10, 100], labels=["1", "2-3", "4-6", "7-10", "11+"]).astype(str)

for c in ["f_prop_thr", "f_prop_bar", "f_is_prop", "f_placed_hour", "f_slate_size", "f_series", "f_ticket_size",
          "f_lead_fine", "f_same_day", "f_dow", "f_placed_hour2", "f_n_tick_exact", "f_player_freq",
          "f_team", "f_opp_team", "f_model_src", "f_cal_model", "f_gap_fine", "f_rest_fine", "f_slate_fine",
          "f_game_legs_fine"]:
    disc[c] = disc[c].astype(str).fillna("unk").astype(object)

# =================== RED-TEAM (pre-specified, discovery only) ===================
rt = {}
rt["baseline"] = cluster_stats(disc)
rt["baseline_date_p"] = round(date_p(disc), 4)
rt["discovery"] = {"n": int(len(disc)), "games": int(disc.game_key.nunique()),
                   "dates": [str(dates[0]), str(dates[-1])], "n_dates": int(len(dates))}
rt["folds"] = fold_map


def cand_report(mask, splits=None):
    g = disc[mask]
    out = {"all": cluster_stats(g),
           "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
           "folds": fold_info(g), "n_dates": int(g.placed_date.nunique()),
           "top_date": top_share(g, "placed_date"), "top_game": top_share(g, "game_key"),
           "top_player": top_share(g, "player"), "top_team": top_share(g, "subject_team"),
           "top_ticket": top_share(g, "ticket"),
           "loo_date": loo_date(g),
           "loo_player": loo_col(g, "player"),
           "eq_fallback_share": round(float(g.eq_fallback.mean()), 4)}
    if splits:
        mv = np.asarray(mask, dtype=bool)
        for k, m2 in splits.items():
            m2v = pd.Series(m2).fillna(False).values
            out[k] = cluster_stats(disc[mv & m2v.astype(bool)])
    return out


def pair_of_players_mask(g, other_mask):
    # rows in g whose player also has rows under other_mask
    pl = set(disc.loc[other_mask, "player"].dropna())
    return g["player"].isin(pl)


p91 = disc.price.round(2).eq(0.91)
pts3 = disc.f_prop_thr.eq("PTS3")
pts2 = disc.f_prop_thr.eq("PTS2")
game_mkt = disc.f_is_prop.eq("game")
t11_25 = disc.f_ticket_size.eq("11-25")
gap02 = disc["gap"].gt(0) & disc["gap"].lt(0.02) & disc.mp.notna()
slate9 = disc.f_slate_size.eq("9+")
model9095 = (disc.mp >= 0.90) & (disc.mp < 0.95)
placed1214 = disc.f_placed_hour.eq("12-14")
oppb2b = disc.opp_b2b.fillna(False).astype(bool)
n1_8386 = (disc.n_tickets == 1) & (disc.price >= 0.83) & (disc.price < 0.86)
kngoal = disc.f_prop_thr.isin(["GOAL1", "GOAL2"])
pts_m9095 = disc.f_market.eq("prop_pts") & model9095
pts_8386 = disc.f_market.eq("prop_pts") & (disc.price >= 0.83) & (disc.price < 0.86)

# 1. 3+ points red-team
s3 = {
    "home": disc.home_away.eq("home"), "away": disc.home_away.eq("away"),
    "band80_86": disc.price < 0.86, "band86_89": (disc.price >= 0.86) & (disc.price < 0.89), "band89+": disc.price >= 0.89,
    "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
    "placed_12_14": disc.f_placed_hour.eq("12-14"), "placed_15_17": disc.f_placed_hour.eq("15-17"),
    "placed_18_21": disc.f_placed_hour.eq("18-21"), "placed_am": disc.f_placed_hour.eq("am_lt12"),
    "no_b2b": disc.f_b2b.eq("no_b2b"), "opp_b2b": oppb2b,
    "rest2": disc.f_rest.eq("2d"), "rest3p": disc.f_rest.eq("3d+"),
    "slate9p": slate9, "slate1_8": ~slate9,
    "same_day": disc.f_same_day.eq("same_day"), "day_before": disc.f_same_day.eq("day_before"),
    "freq20p": disc.f_player_freq.eq("20+"), "freq10_19": disc.f_player_freq.eq("10-19"),
    "freq_lt10": disc.f_player_freq.isin(["new", "1", "2-4", "5-9"]),
    "ticket_le25": disc.ticket_size <= 25, "ticket_gt25": disc.ticket_size > 25,
    "excl_fallback": ~disc.eq_fallback,
}
rt["rt_pts3"] = cand_report(pts3, s3)
rt["rt_pts3"]["tick_table"] = {t: cluster_stats(disc[pts3 & disc.f_price_cent.eq(t)])
                               for t in sorted(disc[pts3].f_price_cent.unique())}
rt["rt_pts3"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[pts3].placed_date.value_counts().head(8).items()}
rt["rt_pts3"]["player_mix_top8"] = {str(k): int(v) for k, v in disc[pts3].player.value_counts().head(8).items()}
rt["rt_pts3"]["team_mix_top8"] = {str(k): int(v) for k, v in disc[pts3].subject_team.value_counts().head(8).items()}
# same players: pts2 legs of players who also have pts3 legs (and converse)
p3_players = set(disc.loc[pts3, "player"].dropna())
p2_players = set(disc.loc[pts2, "player"].dropna())
rt["rt_pts3"]["same_players"] = {
    "pts3_players_with_pts2": len(p3_players & p2_players),
    "pts3_n_players": len(p3_players),
    "pts3_on_pts2_players": cluster_stats(disc[pts3 & disc.player.isin(p2_players)]),
    "pts3_on_no_pts2_players": cluster_stats(disc[pts3 & ~disc.player.isin(p2_players)]),
    "pts2_on_pts3_players": cluster_stats(disc[pts2 & disc.player.isin(p3_players)]),
    "pts2_on_no_pts3_players": cluster_stats(disc[pts2 & ~disc.player.isin(p3_players)]),
}
# all-price pts3 check (discovery, any price; full nhl rows)
allp = load_real(False)
allp = allp[allp.is_holdout == 0].copy()
allp["suffix"] = allp["market_ticker"].str.rsplit("-", n=1).str[-1]
allp_pts3 = allp[(allp.series == "KXNHLPTS") & allp.suffix.eq("3") & (allp.price > 0) & allp.hit.notna()]
rt["rt_pts3"]["all_prices_pts3"] = cluster_stats(allp_pts3)
rt["rt_pts3"]["all_prices_pts3_band_split"] = {
    "lt80": cluster_stats(allp_pts3[allp_pts3.price < 0.80]),
    "80_95": cluster_stats(allp_pts3[(allp_pts3.price >= 0.80) & (allp_pts3.price < 0.95)]),
    "95p": cluster_stats(allp_pts3[allp_pts3.price >= 0.95]),
}
rt["rt_pts3"]["all_prices_pts2"] = cluster_stats(allp[(allp.series == "KXNHLPTS") & allp.suffix.eq("2") & allp.hit.notna()])

# 2. 91c tick red-team
rt["rt_price91"] = cand_report(p91, {
    "prop": disc.f_is_prop.eq("prop"), "game": game_mkt, "pts2": pts2, "pts3": pts3,
    "excl_fallback": ~disc.eq_fallback,
    "pre_dec10": disc.placed_date < "2026-12-10", "post_dec10": disc.placed_date >= "2026-12-10",
    "band_90_92": (disc.price >= 0.90) & (disc.price < 0.92),
    "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
    "placed_am": disc.f_placed_hour.eq("am_lt12"), "placed_pm": disc.f_placed_hour != "am_lt12",
})
# full-range price tick curve (discovery all prices)
allp["tick"] = allp.price.round(2).map(lambda v: f"{int(round(v*100))}c")
rt["rt_price91"]["tick_curve_all_prices"] = {
    t: cluster_stats(allp[allp.tick == t]) for t in sorted(allp.tick.unique(), key=lambda x: int(x[:-1]))
    if len(allp[allp.tick == t]) >= 10}
allp["live"] = allp["live"].map({True: "live", False: "pregame"}).fillna("unk")
allp["is_prop"] = np.where(allp.series.str.startswith("KXNHL") & allp.series.str.contains("PTS|GOAL|AST"), "prop", "game")
rt["rt_price91"]["tick_curve_prop_gt70"] = {
    t: cluster_stats(allp[(allp.tick == t) & allp.is_prop.eq("prop") & (allp.price >= 0.70)])
    for t in ["85c", "88c", "89c", "90c", "91c", "92c", "93c", "94c", "95c"]}

# 3. game-level market avoid red-team
rt["rt_game_avoid"] = cand_report(game_mkt, {
    "side_no": disc.side.eq("no"), "side_yes": disc.side.eq("yes"),
    "mkt_total": disc.f_market.eq("total"), "mkt_spread": disc.f_market.isin(["spread", "alt_spread"]),
    "mkt_team_total": disc.f_market.eq("team_total"), "mkt_ml": disc.f_market.eq("moneyline"),
    "band80_86": disc.price < 0.86, "band86_89": (disc.price >= 0.86) & (disc.price < 0.89),
    "band89_92": (disc.price >= 0.89) & (disc.price < 0.92), "band92_95": disc.price >= 0.92,
    "excl_fallback": ~disc.eq_fallback,
    "live": disc.live.fillna(False).astype(bool), "pregame": ~disc.live.fillna(False).astype(bool),
    "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
    "excl_nov28": disc.placed_date != "2026-11-28",
})
rt["rt_game_avoid"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[game_mkt].placed_date.value_counts().head(8).items()}

# 4. ticket 11-25 & gap 0-2 red-team
rt["rt_ticket_gap"] = cand_report(t11_25 & gap02, {
    "prop": disc.f_is_prop.eq("prop"), "game": game_mkt,
    "band80_86": disc.price < 0.86, "band86_89": (disc.price >= 0.86) & (disc.price < 0.89), "band89+": disc.price >= 0.89,
    "excl_fallback": ~disc.eq_fallback,
})
rt["rt_ticket_gap"]["alternatives"] = {
    "gap_pos_all_tickets": cluster_stats(disc[disc["gap"].gt(0) & disc.mp.notna()]),
    "gap_pos_ticket_other": cluster_stats(disc[disc["gap"].gt(0) & disc.mp.notna() & ~t11_25]),
    "gap_pos_ticket_11_25": cluster_stats(disc[disc["gap"].gt(0) & disc.mp.notna() & t11_25]),
    "t11_25_gap_le0": cluster_stats(disc[t11_25 & disc.mp.notna() & ~disc["gap"].gt(0)]),
    "t11_25_gap_0_1c": cluster_stats(disc[t11_25 & disc["gap"].gt(0) & disc["gap"].lt(0.01) & disc.mp.notna()]),
    "t11_25_gap_1_2c": cluster_stats(disc[t11_25 & disc["gap"].ge(0.01) & disc["gap"].lt(0.02) & disc.mp.notna()]),
    "other_ticket_gap_0_2": cluster_stats(disc[~t11_25 & gap02]),
    "t11_25_all": cluster_stats(disc[t11_25]),
}

# 5. slate >=9 & model 90-95 red-team
rt["rt_slate_model"] = cand_report(slate9 & model9095, {
    "prop": disc.f_is_prop.eq("prop"), "game": game_mkt,
    "excl_fallback": ~disc.eq_fallback,
    "model_90_95_nofb": model9095 & ~disc.eq_fallback,
    "slate9_only": slate9, "model9095_only": model9095,
})
rt["rt_slate_model"]["date_mix"] = {str(k): int(v) for k, v in disc[slate9 & model9095].placed_date.value_counts().items()}

# 6. placed 12-14 & opp_b2b red-team
rt["rt_placed_oppb2b"] = cand_report(placed1214 & oppb2b, {
    "prop": disc.f_is_prop.eq("prop"), "game": game_mkt,
    "home": disc.home_away.eq("home"), "away": disc.home_away.eq("away"),
    "lead_1_3h": disc.f_lead_h.eq("1-3h"), "lead_3_8h": disc.f_lead_h.eq("3-8h"),
    "lead_8_24h": disc.f_lead_h.eq("8-24h"), "lead_24p": disc.f_lead_h.eq("24h+"),
    "excl_fallback": ~disc.eq_fallback,
})
rt["rt_placed_oppb2b"]["components"] = {
    "placed12_14_all": cluster_stats(disc[placed1214]),
    "placed12_14_no_oppb2b": cluster_stats(disc[placed1214 & ~oppb2b]),
    "oppb2b_all": cluster_stats(disc[oppb2b]),
    "oppb2b_no_placed12_14": cluster_stats(disc[oppb2b & ~placed1214]),
}
rt["rt_placed_oppb2b"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[placed1214 & oppb2b].placed_date.value_counts().head(8).items()}

# 7. prop_pts model 90-95 / 83-86 red-team
rt["rt_pts_model9095"] = cand_report(pts_m9095, {
    "pts2": pts2, "pts3": pts3, "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
    "excl_fallback": ~disc.eq_fallback, "cal_only": disc.f_model_src.eq("cal_only"),
    "model_only": disc.f_model_src.eq("model_only"), "both": disc.f_model_src.eq("both"),
})
rt["rt_pts_model9095"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[pts_m9095].placed_date.value_counts().head(8).items()}
rt["rt_pts_8386"] = cand_report(pts_8386, {
    "pts2": pts2, "pts3": pts3, "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
    "ticket_le25": disc.ticket_size <= 25, "ticket_gt25": disc.ticket_size > 25,
})

# 8. n_tickets=1 & 83-86 red-team
rt["rt_n1_8386"] = cand_report(n1_8386, {
    "pts2": pts2, "pts3": pts3, "prop": disc.f_is_prop.eq("prop"), "game": game_mkt,
    "ticket_gt10": disc.ticket_size > 10,
})
rt["rt_n1_8386"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[n1_8386].placed_date.value_counts().head(8).items()}

# 9. KXNHLGOAL (T5 sweep candidate) red-team
rt["rt_kngoal"] = cand_report(kngoal, {
    "side_no": disc.side.eq("no"), "goal1": disc.f_prop_thr.eq("GOAL1"), "goal2": disc.f_prop_thr.eq("GOAL2"),
    "band80_86": disc.price < 0.86, "band86_89": (disc.price >= 0.86) & (disc.price < 0.89), "band89+": disc.price >= 0.89,
    "home": disc.home_away.eq("home"), "away": disc.home_away.eq("away"),
    "pre_dec10": disc.placed_date < "2026-12-10", "post_dec10": disc.placed_date >= "2026-12-10",
    "n1": disc.n_tickets.eq(1), "n_gt1": disc.n_tickets.gt(1),
})
rt["rt_kngoal"]["date_mix_top8"] = {str(k): int(v) for k, v in disc[kngoal].placed_date.value_counts().head(8).items()}
rt["rt_kngoal"]["player_mix_top8"] = {str(k): int(v) for k, v in disc[kngoal].player.value_counts().head(8).items()}

# 10. Kalshi red-team (new checks: Points 89c avoid hint; 3+ points; game families; 91c)
k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kk = k[k.sport == "NHL"].copy()
kk["hit"] = kk.outcome_hit.astype(float)
kk["price"] = kk["ask"].astype(float)
kk["y"] = kk.hit - kk.price
kk["tick"] = kk.price.round(2).map(lambda v: f"{int(round(v*100))}c")
kk["thr"] = np.where(kk.stat_family.eq("NHL Points"), kk.kalshi_ticker.str.rsplit("-", n=1).str[-1], "")
kk["month"] = kk["date"].astype(str).str[:7]
kk["f_time"] = pd.cut(kk.quote_minutes_before_start, [-1, 60, 180, 720, 1e9], labels=["<1h", "1-3h", "3-12h", "12h+"]).astype(str)
kk["f_width"] = pd.cut(kk.ask - kk.bid, [-0.001, 0.011, 0.021, 1.0], labels=["1c", "2c", "3c+"]).astype(str)
krt = {"baseline": cluster_stats(kk, cluster="game"), "n": int(len(kk)), "games": int(kk.game.nunique())}
krt["family_table"] = {fam: cluster_stats(kk[kk.stat_family == fam], cluster="game")
                       for fam in sorted(kk.stat_family.dropna().unique())}
krt["family_band_table"] = {f"{fam}|{lo:.2f}-{hi:.2f}": cluster_stats(kk[(kk.stat_family == fam) & (kk.ask >= lo) & (kk.ask < hi)], cluster="game")
                            for fam, lo, hi in [("Total", 0.85, 0.90), ("Total", 0.90, 0.95),
                                                ("Spread", 0.85, 0.90), ("Spread", 0.90, 0.95),
                                                ("NHL Points", 0.85, 0.90), ("NHL Points", 0.90, 0.95)]}
# Points 89c avoid hint
pm89 = (kk.stat_family == "NHL Points") & kk.tick.eq("89c")
g89 = kk[pm89]
krt["points_89c"] = {
    "all": cluster_stats(g89, cluster="game"),
    "thr2": cluster_stats(g89[g89.thr.eq("2")], cluster="game"),
    "thr3": cluster_stats(g89[g89.thr.eq("3")], cluster="game"),
    "dec": cluster_stats(g89[g89.month.eq("2026-12")], cluster="game"),
    "nov": cluster_stats(g89[g89.month.eq("2026-11")], cluster="game"),
    "time_lt1h": cluster_stats(g89[g89.f_time.eq("<1h")], cluster="game"),
    "time_1h_p": cluster_stats(g89[~g89.f_time.eq("<1h")], cluster="game"),
    "width_1c": cluster_stats(g89[g89.f_width.eq("1c")], cluster="game"),
    "width_2c_p": cluster_stats(g89[~g89.f_width.eq("1c")], cluster="game"),
    "loo_game": [round(min([float(g89[g89.game != gm].y.mean()) for gm in g89.game.unique() if len(g89[g89.game != gm]) >= 10]), 4),
                 round(max([float(g89[g89.game != gm].y.mean()) for gm in g89.game.unique() if len(g89[g89.game != gm]) >= 10]), 4)],
    "top_game": top_share(g89, "game"), "top_player": top_share(g89, "player"),
}
# 3+ points Kalshi detail
p3k = kk[(kk.stat_family == "NHL Points") & kk.thr.eq("3")]
krt["points_thr3"] = {
    "all": cluster_stats(p3k, cluster="game"),
    "by_month": {m: cluster_stats(p3k[p3k.month == m], cluster="game") for m in sorted(p3k.month.unique())},
    "by_band": {"85-90": cluster_stats(p3k[p3k.price < 0.90], cluster="game"),
                "90-95": cluster_stats(p3k[p3k.price >= 0.90], cluster="game")},
    "by_time": {t: cluster_stats(p3k[p3k.f_time == t], cluster="game") for t in sorted(p3k.f_time.unique())},
    "top_player": top_share(p3k, "player"), "top_game": top_share(p3k, "game"),
    "loo_game": [round(min([float(p3k[p3k.game != gm].y.mean()) for gm in p3k.game.unique() if len(p3k[p3k.game != gm]) >= 10]), 4),
                 round(max([float(p3k[p3k.game != gm].y.mean()) for gm in p3k.game.unique() if len(p3k[p3k.game != gm]) >= 10]), 4)],
}
# 91c by family/side/time
g91k = kk[kk.tick.eq("91c")]
krt["tick91"] = {
    "all": cluster_stats(g91k, cluster="game"),
    "by_family": {fam: cluster_stats(g91k[g91k.stat_family == fam], cluster="game") for fam in sorted(g91k.stat_family.unique())},
    "by_month": {m: cluster_stats(g91k[g91k.month == m], cluster="game") for m in sorted(g91k.month.unique())},
    "by_time": {t: cluster_stats(g91k[g91k.f_time == t], cluster="game") for t in sorted(g91k.f_time.unique())},
}
rt["kalshi"] = krt

# 11. fs_parlay real-vig red-team (new dims + 3+ points all prices)
fscols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source",
          "line", "f_travel", "f_line_vs_modal", "f_pct_min20", "f_min_mean", "f_rest_days", "f_b2b",
          "f_opp_b2b", "f_three_in_four", "f_prior_miss", "f_pace", "f_dvp", "f_p_pf36"]
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet", columns=fscols)
fs = fs[fs.sport.astype(str).str.upper() == "NHL"].copy()
fs["price"] = fs["ask"].astype(float)
fs["y"] = fs.hit.astype(float) - fs.price
fband = fs[(fs.ask >= 0.80) & (fs.ask < 0.95) & (fs.fair < fs.ask)].copy()
frt = {"n": int(len(fband)), "games": int(fband.gid.nunique()),
       "seasons": fband.season.value_counts().to_dict(),
       "baseline": cluster_stats(fband, cluster="gid")}
for label, mask in {
    "market_points": fband.market.eq("player_points"),
    "market_sog": fband.market.eq("player_shots_on_goal"),
    "travel_yes": fband.f_travel.gt(0).fillna(False),
    "line_vs_modal_pos": fband.f_line_vs_modal.gt(0).fillna(False),
    "line_vs_modal_neg": fband.f_line_vs_modal.lt(0).fillna(False),
    "pct_min20_hi": fband.f_pct_min20.gt(fband.f_pct_min20.median()),
    "min_mean_hi": fband.f_min_mean.gt(fband.f_min_mean.median()),
    "rest_b2b": fband.f_rest_days.le(1).fillna(False),
    "opp_b2b": fband.f_opp_b2b.eq(1).fillna(False),
    "three_in_four": fband.f_three_in_four.eq(1).fillna(False),
    "pace_hi": fband.f_pace.gt(fband.f_pace.median()),
    "dvp_hi": fband.f_dvp.gt(fband.f_dvp.median()),
    "pp_pf36_hi": fband.f_p_pf36.gt(fband.f_p_pf36.median()),
}.items():
    g = fband[mask]
    frt[label] = cluster_stats(g, cluster="gid")
# 3+ points all asks (fair<ask)
fs["fair_y"] = fs.hit.astype(float) - fs.fair.astype(float)
p3fs = fs[(fs.market == "player_points") & (fs.line >= 2.5) & (fs.fair < fs.ask)].copy()
frt["points_line_ge2.5_all_asks"] = {
    "vs_ask": cluster_stats(p3fs, cluster="gid"),
    "vs_fair": {k: v for k, v in cluster_stats(p3fs.assign(y=p3fs.fair_y), cluster="gid").items()},
    "rows": [{"date": str(r.date), "season": str(r.season), "line": float(r.line), "side": str(r.side),
              "ask": float(r.ask), "fair": float(r.fair), "hit": int(r.hit)} for r in p3fs.itertuples()][:20],
}
# fs 91c tick curve in 85-95
fs_85 = fs[(fs.ask >= 0.85) & (fs.ask < 0.95) & (fs.fair < fs.ask)].copy()
fs_85["tick"] = fs_85.price.round(2).map(lambda v: f"{int(round(v*100))}c")
frt["tick_curve_85_95"] = {t: cluster_stats(fs_85[fs_85.tick == t], cluster="gid")
                           for t in sorted(fs_85.tick.unique(), key=lambda x: int(x[:-1]))
                           if len(fs_85[fs_85.tick == t]) >= 15}
rt["fs_parlay"] = frt

# 12. role probe red-team + supporting features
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
rp["f_band3"] = pd.cut(rp["ask"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
rp["f_pos"] = rp["pos"].fillna("unk").astype(str)
rp["f_reused"] = rp.ticket_reuse.map({True: "reused", False: "not_reused"}).fillna("unk")
rp["f_p_source"] = rp.p_source.fillna("none").astype(str)
rp["f_l10_reach"] = pd.cut(rp.l10_reach, [-0.001, 0.1, 0.2, 0.4, 1.001], labels=["<=0.1", "0.2", "0.3-0.4", "0.5+"]).astype(str)
rp.loc[rp.l10_reach.isna(), "f_l10_reach"] = "unk"
rp["f_season_min"] = pd.cut(rp.season_min, [0, 15, 18, 21, 100], labels=["<15", "15-18", "18-21", "21+"]).astype(str)
rp.loc[rp.season_min.isna(), "f_season_min"] = "unk"


def rp_bar(row):
    m = str(row["market"])
    t = row["thr"]
    if m in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST") and pd.notna(t):
        return "1+" if t <= 1 else ("2+" if t <= 2 else "3+")
    return "game"


rp["f_prop_bar"] = rp.apply(rp_bar, axis=1)
# NEW role dims
rp["f_line"] = pd.to_numeric(rp["line"], errors="coerce").map(lambda v: "na" if pd.isna(v) else ("0.5" if v <= 0.5 else ("1.5" if v <= 1.5 else ("2.5" if v <= 2.5 else "3.5+"))))
rp["f_lead_rp"] = pd.cut(rp.lead_h, [-1e9, 1, 3, 8, 24, 1e9], labels=["0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str)
rp.loc[rp.lead_h.isna(), "f_lead_rp"] = "unk"
rp["f_stat_rp"] = rp["stat"].fillna("unk").astype(str)
rp["f_ticket_n"] = rp.ticket_n_legs.map(lambda v: "na" if pd.isna(v) else ("1" if v <= 1 else ("2-3" if v <= 3 else ("4-6" if v <= 6 else "7+"))))
rp["f_l10mean"] = pd.cut(rp.l10_mean, [-0.001, 0.5, 1.0, 2.0, 100], labels=["<0.5", "0.5-1", "1-2", "2+"]).astype(str)
rp.loc[rp.l10_mean.isna(), "f_l10mean"] = "unk"
rp["f_l10ppp"] = pd.cut(rp.l10_ppp, [-0.001, 1, 2, 3, 100], labels=["<1", "1-2", "2-3", "3+"]).astype(str)
rp.loc[rp.l10_ppp.isna(), "f_l10ppp"] = "unk"
rp["f_l5min"] = pd.cut(rp.l5_min, [0, 15, 18, 21, 100], labels=["<15", "15-18", "18-21", "21+"]).astype(str)
rp.loc[rp.l5_min.isna(), "f_l5min"] = "unk"
for c in ["f_line", "f_lead_rp", "f_stat_rp", "f_ticket_n", "f_l10mean", "f_l10ppp", "f_l5min"]:
    rp[c] = rp[c].astype(str).fillna("unk").astype(object)

rrt = {"n": int(len(rp)), "games": int(rp.game.nunique()),
       "dates": [str(rp.slate_date.min()), str(rp.slate_date.max())],
       "baseline": cluster_stats(rp, cluster="game")}
rp_pts3 = rp.f_prop_bar.eq("3+")
rrt["pts3"] = {
    "all": cluster_stats(rp[rp_pts3], cluster="game"),
    "l10mean_ge1": cluster_stats(rp[rp_pts3 & rp.l10_mean.ge(1)], cluster="game"),
    "l10mean_lt1": cluster_stats(rp[rp_pts3 & rp.l10_mean.lt(1)], cluster="game"),
    "l10_reach_02p": cluster_stats(rp[rp_pts3 & rp.l10_reach.ge(0.2)], cluster="game"),
    "season_min_18p": cluster_stats(rp[rp_pts3 & rp.season_min.ge(18)], cluster="game"),
    "season_min_lt18": cluster_stats(rp[rp_pts3 & rp.season_min.lt(18)], cluster="game"),
    "pos_C": cluster_stats(rp[rp_pts3 & rp.f_pos.eq("C")], cluster="game"),
    "pos_W": cluster_stats(rp[rp_pts3 & rp.f_pos.isin(["L", "R", "LW", "RW"])], cluster="game"),
    "top_player": top_share(rp[rp_pts3], "player"),
}
# role probe 2+ vs 3+ on same players
rp_pts2 = rp.f_prop_bar.eq("2+")
rrt["pts2"] = {"all": cluster_stats(rp[rp_pts2], cluster="game")}
rrt["same_players"] = {
    "pts2_on_pts3_players": cluster_stats(rp[rp_pts2 & rp.player.isin(set(rp.loc[rp_pts3, "player"].dropna()))], cluster="game"),
    "pts3_on_pts2_players": cluster_stats(rp[rp_pts3 & rp.player.isin(set(rp.loc[rp_pts2, "player"].dropna()))], cluster="game"),
}
rt["role_probe"] = rrt

(WORK / "redteam_refill3.json").write_text(json.dumps(rt, indent=1, default=str))
print("REDTEAM written", len(json.dumps(rt)))

# =================== NEW discovery variants (real legs) ===================
B = disc.copy()
PRIOR = ["f_market", "f_side", "f_band", "f_live", "f_lead_h", "f_rest", "f_b2b", "f_opp_b2b",
         "f_gap", "f_model", "f_home_away", "f_price_cent", "f_n_tickets", "f_start_et", "f_weekend"]
NEW2 = ["f_prop_thr", "f_prop_bar", "f_placed_hour", "f_slate_size", "f_series", "f_is_prop", "f_ticket_size"]
NEW3 = ["f_lead_fine", "f_same_day", "f_dow", "f_placed_hour2", "f_n_tick_exact", "f_player_freq",
        "f_model_src", "f_cal_model", "f_gap_fine", "f_rest_fine", "f_slate_fine", "f_game_legs_fine"]
ALLD = PRIOR + NEW2 + NEW3
rows = []
row_idx_sets = []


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
    row_idx_sets.append(set(np.where(mask)[0].astype(int).tolist()))


# 1-way new dims (team and opp team require n>=40)
for dim in NEW3:
    for lv in sorted(set(B[dim].astype(str).fillna("unk").tolist())):
        add_cell("new3_1way", [dim], [lv], "1way", min_n=40 if dim in ("f_player_freq",) else 30)
for dim in ["f_team", "f_opp_team"]:
    for lv in sorted(set(B[dim].astype(str).fillna("unk").tolist())):
        if lv != "unk":
            add_cell("new3_team", [dim], [lv], "1way", min_n=40, min_games=8)
# 2-way new x all
for n1 in NEW3:
    for other in ALLD:
        if other == n1:
            continue
        if other in NEW3 and NEW3.index(other) < NEW3.index(n1):
            continue
        sub = B.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30:
                continue
            add_cell("new3_2way", [n1, other], [v1, v2], "2way")
# targeted 3-way
TRIPLES = [
    ("f_prop_thr", "f_n_tick_exact", "f_band"),
    ("f_prop_thr", "f_rest_fine", "f_band"),
    ("f_prop_thr", "f_same_day", "f_band"),
    ("f_prop_thr", "f_player_freq", "f_band"),
    ("f_is_prop", "f_lead_fine", "f_band"),
    ("f_is_prop", "f_same_day", "f_band"),
    ("f_market", "f_lead_fine", "f_band"),
    ("f_market", "f_dow", "f_band"),
    ("f_series", "f_n_tick_exact", "f_band"),
    ("f_series", "f_rest_fine", "f_band"),
    ("f_n_tick_exact", "f_ticket_size", "f_band"),
    ("f_model_src", "f_gap_fine", "f_band"),
    ("f_prop_thr", "f_placed_hour2", "f_band"),
    ("f_player_freq", "f_band", "f_side"),
    ("f_is_prop", "f_placed_hour2", "f_band"),
]
for tr in TRIPLES:
    sub = B.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 38:
            continue
        add_cell("new3_3way", list(tr), list(vals), "3way")

L = pd.DataFrame(rows).drop_duplicates(subset=["rule", "family"]).reset_index(drop=True)
# align idx sets after drop_duplicates
keep_idx = pd.DataFrame(rows).drop_duplicates(subset=["rule", "family"]).index.tolist()
row_idx_sets = [row_idx_sets[i] for i in keep_idx]
if len(row_idx_sets) != len(L):
    row_idx_sets = row_idx_sets[:len(L)]
L["sig"] = [hashlib.md5(np.array(sorted(s), dtype=np.int32).tobytes()).hexdigest()[:12] for s in row_idx_sets]

# prior tested candidate predicates (GB200-009, R1, R2 reports) for duplicate detection
PRIOR_MASKS = {
    "prior_price91": B["f_price_cent"].eq("91c"),
    "prior_prop_pts_91c": B["f_market"].eq("prop_pts") & B["f_price_cent"].eq("91c"),
    "prior_n1_8386": (B["n_tickets"] == 1) & (B["price"] >= 0.83) & (B["price"] < 0.86),
    "prior_start2021_away": B["f_start_et"].eq("20-21") & B["home_away"].eq("away"),
    "prior_weekend_8689": B["f_weekend"].eq("weekend") & (B["price"] >= 0.86) & (B["price"] < 0.89),
    "prior_n23_model9095": B["n_tickets"].isin([2, 3]) & (B["mp"] >= 0.90) & (B["mp"] < 0.95),
    "prior_pts_8386": B["f_market"].eq("prop_pts") & (B["price"] >= 0.83) & (B["price"] < 0.86),
    "prior_pts_model9095": B["f_market"].eq("prop_pts") & (B["mp"] >= 0.90) & (B["mp"] < 0.95),
    "prior_gap5p": B["gap"] >= 0.05,
    "prior_rest3p_gap0_2": (B["rest_days"].fillna(0) >= 3) & (B["gap"] >= 0) & (B["gap"] < 0.02),
    "prior_b2b": B["b2b"].fillna(False).astype(bool),
    "prior_opp_b2b": B["opp_b2b"].fillna(False).astype(bool),
    "prior_band8689_oppb2b": (B["price"] >= 0.86) & (B["price"] < 0.89) & B["opp_b2b"].fillna(False).astype(bool),
    "prior_pts_gap5p": B["f_market"].eq("prop_pts") & (B["gap"] >= 0.05),
    "prior_pts3": B["f_prop_thr"].eq("PTS3"),
    "prior_pts3_nob2b": B["f_prop_thr"].eq("PTS3") & B["f_b2b"].eq("no_b2b"),
    "prior_pts3_away": B["f_prop_thr"].eq("PTS3") & B["home_away"].eq("away"),
    "prior_prop_91c": B["f_is_prop"].eq("prop") & B["f_price_cent"].eq("91c"),
    "prior_ticket1125_gap02": B["f_ticket_size"].eq("11-25") & (B["gap"] > 0) & (B["gap"] < 0.02),
    "prior_slate9_model9095": B["f_slate_size"].eq("9+") & (B["mp"] >= 0.90) & (B["mp"] < 0.95),
    "prior_placed1214_oppb2b": B["f_placed_hour"].eq("12-14") & B["opp_b2b"].fillna(False).astype(bool),
    "prior_game_markets": B["f_is_prop"].eq("game"),
    "prior_game_slate5_8": B["f_is_prop"].eq("game") & B["f_slate_size"].eq("5-8"),
    "prior_pts3_rest2": B["f_prop_thr"].eq("PTS3") & B["f_rest"].eq("2d"),
    "prior_gap0_2_model9095": (B["gap"] > 0) & (B["gap"] < 0.02) & (B["mp"] >= 0.90) & (B["mp"] < 0.95),
    "prior_price8386": (B["price"] >= 0.83) & (B["price"] < 0.86),
    "prior_model9095": (B["mp"] >= 0.90) & (B["mp"] < 0.95),
    "prior_spread": B["f_market"].isin(["spread", "alt_spread"]),
    "prior_band9295": B["price"] >= 0.92,
    "prior_live": B["live"].fillna(False).astype(bool),
    "prior_prop_ast": B["f_market"].eq("prop_ast"),
    "prior_band8083": B["price"] < 0.83,
    "prior_kngoal_side_no": B["f_prop_thr"].isin(["GOAL1", "GOAL2"]) & B["side"].eq("no"),
}
PRIOR_SETS = {k: set(np.where(v.values)[0].astype(int).tolist()) for k, v in PRIOR_MASKS.items() if len(v) and v.sum() > 0}

def jaccard(a, b):
    if not a or not b:
        return 0.0
    u = len(a | b)
    return len(a & b) / u if u else 0.0

dup_prior, dup_prior_rule, dup_internal = [], [], []
seen_sig = {}
for i, s in enumerate(row_idx_sets):
    best, br = 0.0, ""
    for k, ps in PRIOR_SETS.items():
        j = jaccard(s, ps)
        if j > best:
            best, br = j, k
    if best >= 0.90:
        dup_prior.append(True); dup_prior_rule.append(br)
    else:
        dup_prior.append(False); dup_prior_rule.append("")
    sg = L.loc[i, "sig"]
    if sg in seen_sig:
        dup_internal.append(True)
    else:
        dup_internal.append(False); seen_sig[sg] = i
L["dup_of_prior"] = dup_prior
L["dup_of_prior_rule"] = dup_prior_rule
L["dup_internal"] = dup_internal
L["unique_new"] = (~L["dup_of_prior"]) & (~L["dup_internal"])
valid_p = L["p2"].notna()
new_valid = valid_p & L["unique_new"]
m = int(new_valid.sum())
L["bh_pass"] = False
L.loc[new_valid, "bh_pass"] = bh(L.loc[new_valid, "p2"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = False
L.loc[new_valid, "bonf_pass"] = L.loc[new_valid, "p2"] < bonf
L["usable_feature"] = ~L["rule"].str.contains("=unk|no_model", regex=True)
L["construction_metadata"] = L["rule"].str.contains("f_ticket_size|f_n_tick_exact|f_player_freq")
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       (L["edge"].abs() >= 0.015) & (L["games"] >= 10) & (L["n"] >= 40))
L.to_csv(WORK / "refill3_scan_ledger.csv", index=False)

meta = {
    "study": "GB200-009-R3", "sport": "nhl", "band": "[0.80,0.95)",
    "discovery_rows": int(len(B)), "discovery_games": int(B.game_key.nunique()),
    "discovery_dates": [str(dates[0]), str(dates[-1])], "n_dates": int(len(dates)),
    "folds": fold_map, "variants_tested_raw": int(len(L)),
    "dup_of_prior": int(L["dup_of_prior"].sum()), "dup_internal": int(L["dup_internal"].sum()),
    "variants_unique_new": int(L["unique_new"].sum()), "valid_p_unique_new": m,
    "bh_pass": int(L["bh_pass"].sum()), "bonf_pass": int(L["bonf_pass"].sum()),
    "candidate_pass": int(L["candidate_pass"].sum()), "bonferroni_alpha": bonf,
    "families": L.groupby("family").size().to_dict(),
    "dup_prior_rule_counts": L.loc[L["dup_of_prior"], "dup_of_prior_rule"].value_counts().to_dict(),
    "baseline": cluster_stats(B), "baseline_date_p": round(date_p(B), 4),
}
(WORK / "refill3_scan_meta.json").write_text(json.dumps(meta, indent=1, default=str))

pd.set_option("display.width", 320)
cols = ["family", "depth", "rule", "n", "hit", "price", "edge", "p2", "p2_date", "games", "n_dates",
        "n_F1", "edge_F1", "n_F2", "edge_F2", "n_F3", "edge_F3", "folds_same_sign", "folds_valid",
        "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("NEW R3 DISCOVERY VARIANTS: raw", len(L), "dup_prior", int(L.dup_of_prior.sum()),
      "dup_internal", int(L.dup_internal.sum()), "unique_new", int(L.unique_new.sum()),
      "valid_p_unique_new", m, "BH", int(L.bh_pass.sum()),
      "Bonf", int(L.bonf_pass.sum()), "candidate", int(L.candidate_pass.sum()))
print("DUP PRIOR TOP:", meta["dup_prior_rule_counts"])
print("\nTOP 20 BY p2 (usable, n>=40, games>=10):")
top = L[L.usable_feature & (L.n >= 40) & (L.games >= 10)].sort_values("p2").head(20)
print(top[cols].to_string(index=False) if len(top) else "(none)")
print("\nCANDIDATES:")
print(L[L.candidate_pass][cols].sort_values("edge", ascending=False).head(50).to_string(index=False) if L.candidate_pass.any() else "(none)")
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
    srows.append({"family": family, "depth": "1way" if len(feat_names) == 1 else ("2way" if len(feat_names) == 2 else "3way"),
                  "rule": name, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
                  "p2_date": round(date_p(g, dcol), 4) if np.isfinite(date_p(g, dcol)) else np.nan})


# Kalshi supporting new dims
KK = kk.copy()
sl = KK.groupby("date")["game"].nunique()
KK["f_slate_n"] = pd.cut(KK["date"].map(sl), [0, 2, 5, 8, 100], labels=["1-2", "3-5", "6-8", "9+"]).astype(str)
KK["f_thr"] = np.where(KK.stat_family.eq("NHL Points"),
                       np.where(KK.thr.eq("2"), "thr2", np.where(KK.thr.eq("3"), "thr3", "thr_other")), "not_pts")
KK["f_month"] = KK.month.astype(str)
KK["f_stat"] = KK.stat_family.astype(str)
KK["f_legtype"] = KK.leg_type.astype(str)
KK["f_side"] = KK.side.astype(str)
KK["f_band"] = pd.cut(KK.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501], labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
KK["tick"] = KK.tick.astype(str)
KK["f_time"] = KK.f_time.astype(str)
KK["f_width"] = KK.f_width.astype(str)
KNEW3 = ["f_slate_n", "f_thr", "f_month"]
for c in KNEW3:
    KK[c] = KK[c].astype(str).fillna("unk").astype(object)
for dim in KNEW3:
    for lv in sorted(set(KK[dim].astype(str).fillna("unk").tolist())):
        add_s("kalshi_new3_1way", [dim], [lv], KK, "game")
K2 = [("f_slate_n", "f_stat"), ("f_slate_n", "f_band"), ("f_slate_n", "f_side"),
      ("f_thr", "f_band"), ("f_thr", "f_side"), ("f_thr", "f_time"),
      ("f_time", "f_stat"), ("f_time", "f_band"), ("f_width", "f_stat"), ("f_width", "f_band"),
      ("f_month", "f_stat"), ("f_month", "f_band"), ("f_month", "f_side"),
      ("f_time", "f_side"), ("f_width", "f_side")]
for a, b in K2:
    sub = KK.groupby([a, b], observed=True).size()
    for (v1, v2), cnt in sub.items():
        if cnt < 25:
            continue
        add_s("kalshi_new3_2way", [a, b], [v1, v2], KK, "game")
for tr in [("f_stat", "f_side", "f_band"), ("f_thr", "f_side", "f_band"), ("f_slate_n", "f_stat", "f_side"),
           ("f_month", "f_stat", "f_side")]:
    sub = KK.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 25:
            continue
        add_s("kalshi_new3_3way", list(tr), list(vals), KK, "game")

# Role probe new dims (overlaps discovery, NOT independent; no holdout)
RNEW = ["f_line", "f_lead_rp", "f_stat_rp", "f_ticket_n", "f_l10mean", "f_l10ppp", "f_l5min"]
for c in RNEW + ["f_market", "f_band", "f_side", "f_prop_bar", "f_pos"]:
    rp[c] = rp[c].astype(str).fillna("unk").astype(object)
for dim in RNEW:
    for lv in sorted(set(rp[dim].astype(str).fillna("unk").tolist())):
        add_s("role_new3_1way", [dim], [lv], rp, "game")
for n1 in RNEW:
    for other in ["f_market", "f_band", "f_side", "f_prop_bar", "f_pos"]:
        sub = rp.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 25:
                continue
            add_s("role_new3_2way", [n1, other], [v1, v2], rp, "game")
for tr in [("f_prop_bar", "f_band", "f_side"), ("f_prop_bar", "f_line", "f_band"),
           ("f_season_min", "f_band", "f_side"), ("f_l10_reach", "f_band", "f_side")]:
    sub = rp.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 25:
            continue
        add_s("role_new3_3way", list(tr), list(vals), rp, "game")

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
smeta = {"study": "GB200-009-R3 supporting", "kalshi_n": int(len(KK)), "kalshi_games": int(KK.game.nunique()),
         "role_n": int(len(rp)), "role_games": int(rp.game.nunique()),
         "role_dates": [str(rp.slate_date.min()), str(rp.slate_date.max())],
         "families": S.groupby("family").size().to_dict(),
         "bh_pass": S.groupby("family")["bh_pass"].sum().astype(int).to_dict()}
(WORK / "supporting_meta.json").write_text(json.dumps(smeta, indent=1, default=str))
print("\nSUPPORTING VARIANTS:", len(S), S.family.value_counts().to_dict())
print("SUPPORTING TOP 15 BY p2:")
sc = ["family", "rule", "n", "hit", "price", "edge", "p2", "games", "bh_pass", "bonf_pass"]
print(S.sort_values("p2").head(15)[sc].to_string(index=False))
print("\nDONE")
