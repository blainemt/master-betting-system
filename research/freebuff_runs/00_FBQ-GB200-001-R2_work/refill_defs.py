#!/usr/bin/env python3
"""GB200-001 refill pass 2 -- shared loaders, feature bins, cluster stats.

Research only. Reads derived research extracts read-only. Never touches .db files.
Holdout = rows with is_holdout == 1 (placed_date >= 2026-12-28). Discovery scripts
must only use is_holdout == 0 rows for any selection/statistic.
"""
import math
import numpy as np
import pandas as pd
from scipy import stats

BASE = "/workspace/master-betting/research/gb200_zero_miss"
HOLDOUT_START = "2026-12-28"


def _safe_bin(x, edges, labels):
    return pd.cut(x, edges, right=False, labels=labels).astype(str)


def load_real_band_all():
    """NBA distinct real ticket legs in 80-95% band, discovery + holdout.

    Feature construction uses only placement-time / extract-context fields, never outcomes.
    """
    d = pd.read_parquet(f"{BASE}/inputs/real_distinct_legs.parquet")
    d = d[(d.sport == "nba") & (d.price >= 0.80) & (d.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    d["y_mid"] = d["hit"].astype(float) - d["price"].astype(float)

    pl = pd.to_datetime(d["placed"], format="ISO8601", utc=True)
    pl_et = pl.dt.tz_convert("America/New_York")
    d["placed_et_hour"] = pl_et.dt.hour
    d["placed_et_dow"] = pl_et.dt.dayofweek

    # --- extract-context counts (placement-time ordering; only same-game legs placed <= this one)
    d["_pl"] = pl
    d = d.sort_values(["game_key", "_pl", "ticket"]).reset_index(drop=True)
    d["n_game_band_legs"] = d.groupby("game_key")["ticket"].transform("size")
    d["n_prior_game_legs"] = d.groupby("game_key").cumcount() + 1
    d["n_player_game_legs"] = d.groupby(["game_key", "player"])["ticket"].transform("size")
    d["n_prior_player_legs"] = d.groupby(["game_key", "player"]).cumcount() + 1
    d["slate_games"] = d.groupby("placed_date")["game_key"].transform("nunique")
    d = d.drop(columns=["_pl"])

    d["f_market"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    d["f_side"] = d["side"].astype(str)
    d["f_band"] = _safe_bin(d["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95],
                            ["80-83", "83-86", "86-89", "89-92", "92-95"])
    d["f_price1c"] = d["price"].round(2).map(lambda v: f"{v:.2f}")
    d["f_live"] = d["live"].map({True: "live", False: "pregame"}).fillna("unk")
    d["f_prot"] = d["prot"].map({True: "prot", False: "unprot"}).fillna("unk")

    # existing dims (rebuilt to match prior report definitions)
    lead = pd.cut(d["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                  labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str)
    lead = lead.where(~d["live"].fillna(False).astype(bool), "after_start")
    d["f_lead_h"] = lead.fillna("unk")
    d["f_rest"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
    d["f_b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    d["f_spread"] = pd.cut(d["abs_spread"], [-0.01, 3, 6, 9, 13, 100],
                           labels=["0-3", "3-6", "6-9", "9-13", "13+"]).astype(str)
    d["f_l5min"] = pd.cut(d["base_l5_min"], [0, 20, 25, 30, 34, 100],
                          labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_l5_min"].isna(), "f_l5min"] = "unk"
    d["f_start_rate"] = d["base_start_rate_l10"].map(
        lambda v: "unk" if pd.isna(v) else ("never" if v <= 0.001 else (
            "sometimes" if v < 0.5 else ("mostly" if v < 0.999 else "always"))))
    d["f_dnp5"] = d["base_dnp_l5"].map(
        lambda v: "unk" if pd.isna(v) else ("0" if v == 0 else "1+"))
    d["f_gap"] = pd.cut(d["gap"], [-1e9, -0.05, -0.02, 0.0, 0.02, 0.05, 1e9],
                        labels=["<-5c", "-5..-2c", "-2..0c", "0..2c", "2..5c", "5c+"]).astype(str)
    d.loc[d["mp"].isna(), "f_gap"] = "no_model"
    d["f_model"] = pd.cut(d["mp"], [0, 0.80, 0.85, 0.90, 0.95, 1.01], right=False,
                          labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
    d.loc[d["mp"].isna(), "f_model"] = "no_model"
    d["f_home_away"] = d["home_away"].fillna("unk").astype(str)
    d["f_opp_b2b"] = d["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    d["f_period"] = d["period"].fillna("unk").astype(str)

    # ---- NEW refill-2 dimensions ----
    d["f_ntix"] = pd.cut(d["n_tickets"], [0, 1, 2, 3, 5, 100],
                         labels=["1", "2", "3", "4-5", "6+"]).astype(str)
    d["f_ngame"] = pd.cut(d["n_game_band_legs"], [0, 5, 12, 25, 1000],
                          labels=["1-5", "6-12", "13-25", "26+"]).astype(str)
    d["f_nprior"] = pd.cut(d["n_prior_game_legs"], [0, 3, 8, 16, 1000],
                           labels=["1-3", "4-8", "9-16", "17+"]).astype(str)
    d["f_pglevels"] = pd.cut(d["n_player_game_legs"], [0, 1, 2, 100],
                             labels=["1", "2", "3+"]).astype(str)
    d["f_pprior"] = pd.cut(d["n_prior_player_legs"], [0, 1, 2, 100],
                           labels=["1", "2", "3+"]).astype(str)
    rdelta = d["base_l5_min"] - d["base_season_min"]
    d["f_roledelta"] = pd.cut(rdelta, [-1e9, -2, 0, 2, 4, 1e9],
                              labels=["<-2", "-2..0", "0..2", "2..4", "4+"]).astype(str)
    d.loc[rdelta.isna(), "f_roledelta"] = "unk"
    d["f_l10min"] = pd.cut(d["base_l10_min"], [0, 20, 25, 30, 34, 100],
                           labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_l10_min"].isna(), "f_l10min"] = "unk"
    d["f_seasonmin"] = pd.cut(d["base_season_min"], [0, 20, 25, 30, 34, 100],
                              labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_season_min"].isna(), "f_seasonmin"] = "unk"
    d["f_hour"] = pd.cut(d["placed_et_hour"], [-1, 5, 11, 14, 17, 20, 23],
                         labels=["0-5", "6-11", "12-14", "15-17", "18-20", "21-23"]).astype(str)
    d["f_weekend"] = np.where(d["placed_et_dow"] >= 5, "weekend", "weekday")
    lh = pd.cut(d["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1, 2, 4, 8, 24, 1e9],
                labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h",
                        "2-4h", "4-8h", "8-24h", "24h+"]).astype(str)
    lh = lh.where(~d["live"].fillna(False).astype(bool), "after_start")
    d["f_leadfine"] = lh.fillna("unk")
    def _startfine(v):
        if pd.isna(v):
            return "unk"
        if v <= 0.001:
            return "0"
        if v <= 0.3:
            return "(0,0.3]"
        if v <= 0.6:
            return "(0.3,0.6]"
        if v <= 0.9:
            return "(0.6,0.9]"
        if v < 0.999:
            return "(0.9,1)"
        return "1"
    d["f_startfine"] = d["base_start_rate_l10"].map(_startfine)
    series_counts = d["series"].value_counts()
    keep_series = set(series_counts[series_counts >= 30].index)
    d["f_series"] = np.where(d["series"].isin(keep_series), d["series"].astype(str), "other")
    d["f_mpdef"] = np.select(
        [(d["cal_p"].notna() & d["model_p"].notna()),
         (d["cal_p"].notna() & d["model_p"].isna()),
         (d["cal_p"].isna() & d["model_p"].notna())],
        ["both", "cal_only", "model_only"], "none")
    cmd = d["cal_p"] - d["model_p"]
    d["f_calmod"] = pd.cut(cmd, [-1e9, -0.02, 0.0, 0.02, 1e9],
                           labels=["<-2c", "-2..0c", "0..2c", "2c+"]).astype(str)
    d.loc[cmd.isna(), "f_calmod"] = "na"
    d["f_spreadfine"] = pd.cut(d["abs_spread"], [-0.01, 2.5, 5, 8, 11, 15, 100],
                               labels=["0-2.5", "2.5-5", "5-8", "8-11", "11-15", "15+"]).astype(str)
    d.loc[d["abs_spread"].isna(), "f_spreadfine"] = "unk"
    d["f_injury"] = np.where(d["injury_status"].notna(), "listed", "not_listed")
    pg = d["proj_min_logged"] - d["base_l5_min"]
    d["f_projgap"] = pd.cut(pg, [-1e9, -2, 0, 2, 1e9],
                            labels=["<-2", "-2..0", "0..2", "2+"]).astype(str)
    d.loc[pg.isna(), "f_projgap"] = "unk"
    for c in FEATURE_COLS:
        d[c] = d[c].fillna("unk").astype(str)
    return d


# New dimensions to scan 1-way and 2-way against key dims
NEW_DIMS = ["f_ntix", "f_ngame", "f_nprior", "f_pglevels", "f_pprior", "f_roledelta",
            "f_l10min", "f_seasonmin", "f_hour", "f_weekend", "f_leadfine", "f_startfine",
            "f_series", "f_mpdef", "f_calmod", "f_spreadfine", "f_price1c", "f_injury",
            "f_projgap"]
KEY_DIMS = ["f_market", "f_band", "f_side", "f_live", "f_prot"]
FEATURE_COLS = NEW_DIMS + KEY_DIMS + ["f_lead_h", "f_rest", "f_b2b", "f_spread", "f_l5min",
                                     "f_start_rate", "f_dnp5", "f_gap", "f_model", "f_home_away",
                                     "f_opp_b2b", "f_period"]


def add_folds(df, disc_dates):
    dates = sorted(disc_dates)
    c1 = dates[len(dates) // 3]
    c2 = dates[(2 * len(dates)) // 3]
    df["fold"] = np.where(df["placed_date"] < c1, "F1",
                          np.where(df["placed_date"] < c2, "F2", "F3"))
    return df, {"F1": [str(dates[0]), str(max([x for x in dates if x < c1]))],
                "F2": [str(c1), str(max([x for x in dates if c1 <= x < c2]))],
                "F3": [str(c2), str(dates[-1])]}


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan,
                    t=np.nan, p2=np.nan, games=0)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan
        p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
        se = float(math.sqrt(max(var, 1e-18)))
        if se == 0:
            p2 = 0.0 if abs(edge) > 0 else 1.0
        else:
            p2 = float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    return dict(n=n, hits=int(g["hit"].sum()), hit=float(g["hit"].mean()),
                price=float(g["price"].mean()), edge=edge, se=se, p2=p2, games=m,
                mp=float(g["mp"].mean()) if g["mp"].notna().any() else np.nan,
                edge_vs_model=float((g["hit"] - g["mp"]).mean()) if g["mp"].notna().any() else np.nan)


def cluster_stats_both(g):
    """Game- and date-cluster p-values; conservative p = max."""
    sg = cluster_stats(g, "game_key")
    sd = cluster_stats(g, "placed_date")
    p = np.nan
    if np.isfinite(sg["p2"]) and np.isfinite(sd["p2"]):
        p = max(sg["p2"], sd["p2"])
    elif np.isfinite(sg["p2"]):
        p = sg["p2"]
    elif np.isfinite(sd["p2"]):
        p = sd["p2"]
    out = dict(sg)
    out["se_date"] = sd["se"]
    out["p2_date"] = sd["p2"]
    out["dates"] = int(g["placed_date"].nunique())
    out["p2_cons"] = p
    return out


def fold_info(g, min_n=10, min_abs=0.005):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        out[f"n_{f}"] = len(gg)
        out[f"edge_{f}"] = float(gg["y"].mean()) if len(gg) else np.nan
        if len(gg) >= min_n and np.isfinite(out[f"edge_{f}"]):
            edges.append(out[f"edge_{f}"])
    if len(g) and np.isfinite(g["y"].mean()):
        sign = 1 if g["y"].mean() > 0 else -1
    else:
        sign = 0
    out["folds_valid"] = len(edges)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in edges)) if sign != 0 else 0
    out["fold_min_edge"] = float(min(edges)) if edges else np.nan
    out["fold_max_edge"] = float(max(edges)) if edges else np.nan
    out["fold_stable"] = bool(len(edges) >= 2 and out["folds_same_sign"] >= 2 and
                              all(np.sign(e) == sign for e in edges) and
                              min(abs(e) for e in edges) >= min_abs)
    return out


def bh_mask(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([], dtype=bool)
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, dtype=bool)
    out[order[:k]] = True
    return out


def logo_worst(g, cluster="game_key", positive=None):
    """Worst leave-one-cluster-out edge (adverse direction)."""
    if len(g) == 0:
        return np.nan
    if positive is None:
        positive = g["y"].mean() > 0
    tot = g.groupby(cluster)["y"].agg(["sum", "count"])
    n = len(g)
    if len(tot) < 2:
        return np.nan
    edge_all = g["y"].mean()
    vals = (tot["sum"].sum() - tot["sum"]) / (n - tot["count"])
    # exclude cluster itself; worst for the hypothesis direction
    return float(vals.min() if positive else vals.max())


def lodo_worst(g, positive=None):
    return logo_worst(g, "placed_date", positive)


def load_kalshi_nba():
    k = pd.read_csv(f"{BASE}/inputs/kalshi_legs_85_95.csv.gz")
    df = k[k.sport == "NBA"].copy()
    df["hit"] = df.outcome_hit.astype(int)
    df["price"] = df.ask.astype(float)
    df["mid"] = (df.ask + df.bid) / 2.0
    df["width"] = df.ask - df.bid
    df["y"] = df.hit.astype(float) - df.price.astype(float)
    df["y_mid"] = df.hit.astype(float) - df.mid.astype(float)
    df["f_stat"] = df.stat_family.astype(str)
    df["f_legtype"] = df.leg_type.astype(str)
    df["f_side"] = df.side.astype(str)
    df["f_band"] = pd.cut(df.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501],
                          labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
    df["f_time"] = pd.cut(df.quote_minutes_before_start, [-1, 15, 30, 60, 180, 720, 1e9],
                          labels=["<15m", "15-30m", "30-60m", "1-3h", "3-12h", "12h+"]).astype(str)
    df["f_width"] = pd.cut(df.width, [-0.001, 0.011, 0.021, 1.0],
                           labels=["1c", "2c", "3c+"]).astype(str)
    df["f_month"] = df.date.str[:7].astype(str)
    # ---- NEW refill-2 dimensions ----
    df["f_timefine"] = pd.cut(df.quote_minutes_before_start,
                              [-1, 10, 20, 30, 45, 60, 120, 240, 720, 1e9],
                              labels=["<10m", "10-20m", "20-30m", "30-45m", "45-60m",
                                      "1-2h", "2-4h", "4-12h", "12h+"]).astype(str)
    df["f_widthfine"] = pd.cut(df.width * 100, [-0.001, 1.01, 2.01, 3.01, 5.01, 10.01, 1e9],
                               labels=["1c", "2c", "3c", "4-5c", "6-10c", "11c+"]).astype(str)
    df["f_relw"] = pd.cut(df.width / df.ask, [-0.001, 0.05, 0.10, 0.20, 1e9],
                          labels=["<5%", "5-10%", "10-20%", "20%+"]).astype(str)
    df["f_askexact"] = df.ask.round(2).map(lambda v: f"{v:.2f}")
    game_depth = df.groupby("game")["kalshi_ticker"].transform("size")
    df["f_depth"] = pd.cut(game_depth, [0, 9, 17, 29, 49, 1000],
                           labels=["4-9", "10-17", "18-29", "30-49", "50+"]).astype(str)
    slate_games = df.groupby("date")["game"].transform("nunique")
    df["f_slate"] = pd.cut(slate_games, [0, 3, 6, 9, 100],
                           labels=["1-3", "4-6", "7-9", "10+"]).astype(str)
    df["f_sidefam"] = df["f_stat"] + "|" + df["f_side"]
    df["game_key"] = df["game"].astype(str)
    df["placed_date"] = df["date"].astype(str)
    df["mp"] = np.nan
    for c in ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month",
              "f_timefine", "f_widthfine", "f_relw", "f_askexact", "f_depth", "f_slate", "f_sidefam"]:
        df[c] = df[c].fillna("unk").astype(str)
    return df
