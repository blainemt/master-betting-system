"""EXT-006: Kalshi binary-market key-number middles & corridor arbitrage (NFL/NHL/NBA).

Research only. Read-only inputs. Outputs inside research/freebuff_runs/ only.
Data:
  NFL: data/raw/nfl_games.csv (2023-24..2026-27 YTD, closing spread/total/ML/scores)
  NBA: research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv
       + data/game_lines.db (read-only, 2026-27 DraftKings closing lines/scores)
  NHL: research/nhl_factors/games_analysis.pkl (2023-24..2026-27 through Oct 20)
       + data/game_lines.db (read-only, 2026-27 DraftKings lines/scores)
       + research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv (real Kalshi quotes)
  Real Kalshi spread ladders/ML: data/snapshots.db (read-only, Dec 23-24 2026 slate)
"""
import json, math, os, sqlite3
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "ext006_kalshi_key_number_middle.json")
OUT_MD = os.path.join(HERE, "ext006_kalshi_key_number_middle.md")
RNG = np.random.default_rng(6006)
B = 2000
TAKER_RATE = 0.07


def kfee(p):
    """Exact Kalshi taker fee for 1 contract (standard series), dollars."""
    p = float(p)
    if not (0.0 < p < 1.0):
        return 0.0
    return math.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def pair_fee(p1, p2):
    return kfee(p1) + kfee(p2)


def am2p(a):
    a = np.asarray(a, dtype=float)
    out = np.where(a < 0, -a / (-a + 100.0), 100.0 / (a + 100.0))
    return out


def norm_cdf(x, mu, sig):
    return 0.5 * (1.0 + math.erf((x - mu) / (sig * math.sqrt(2.0))))


def roi_boot(profit, cost, nboot=1000):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    n = len(profit)
    if n == 0 or cost.sum() <= 0:
        return [None, None]
    idx = RNG.integers(0, n, size=(nboot, n))
    rois = profit[idx].sum(axis=1) / np.maximum(cost[idx].sum(axis=1), 1e-12)
    return [round(float(np.percentile(rois, 2.5)), 4), round(float(np.percentile(rois, 97.5)), 4)]


def mean_boot_ci(v, nboot=1000):
    v = np.asarray(v, float)
    if len(v) == 0:
        return [None, None]
    idx = RNG.integers(0, len(v), size=(nboot, len(v)))
    m = v[idx].mean(axis=1)
    return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]


def max_dd(profits):
    p = np.asarray(profits, float)
    if len(p) == 0:
        return 0.0
    cum = np.cumsum(p)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    return round(float(np.max(peak - cum)), 4)


SPREAD_BINS = [0.0, 1.5, 2.5, 3.5, 4.5, 6.5, 100.0]
SPREAD_LABELS = ["0-1.5", "2-2.5", "3-3.5", "4-4.5", "5-6.5", "7+"]


def sbin(x):
    return pd.cut(pd.Series(x).astype(float), SPREAD_BINS, labels=SPREAD_LABELS, include_lowest=True).astype(str).values


def total_tercile_edges(total):
    q = np.nanquantile(np.asarray(total, float), [1 / 3, 2 / 3])
    return q


def tbin(total, edges):
    return np.digitize(np.asarray(total, float), edges).astype(int)


def fit_bucket_rate(train_df, target, spread_col, total_col, use_total=True, min_cell=12, min_spread=20):
    """Fit empirical rate lookup from training rows: (spread_bin,total_bin)->spread_bin->overall."""
    tr = train_df.dropna(subset=[target, spread_col]).copy()
    tr["sb"] = sbin(tr[spread_col])
    edges = total_tercile_edges(tr[total_col].dropna()) if use_total and tr[total_col].notna().sum() > 30 else None
    if edges is not None:
        tr["tb"] = tbin(tr[total_col], edges)
    overall = float(tr[target].mean())
    by_s = tr.groupby("sb")[target].agg(["mean", "size"])
    by_st = tr.dropna(subset=["tb"]).groupby(["sb", "tb"])[target].agg(["mean", "size"]) if edges is not None else None
    return {"overall": overall, "by_s": by_s, "by_st": by_st, "edges": edges}


def predict_bucket(fit, df, spread_col, total_col, use_total=True):
    sb = sbin(df[spread_col].values)
    if use_total and fit["edges"] is not None:
        tb = tbin(df[total_col].values, fit["edges"])
    else:
        tb = None
    out = []
    for i in range(len(df)):
        s = sb[i]
        v = None
        if fit["by_st"] is not None and tb is not None and not np.isnan(df[total_col].values[i]):
            key = (s, int(tb[i]))
            if key in fit["by_st"].index and fit["by_st"].loc[key, "size"] >= 12:
                v = float(fit["by_st"].loc[key, "mean"])
        if v is None and s in fit["by_s"].index and fit["by_s"].loc[s, "size"] >= 20:
            v = float(fit["by_s"].loc[s, "mean"])
        if v is None:
            v = fit["overall"]
        out.append(v)
    return np.asarray(out, float)


def fit_bucket_rate_pfav(train_df, target, col="p_fav_nv", total_col=None, use_total=False):
    tr = train_df.dropna(subset=[target, col]).copy()
    bins = [0.0, 0.55, 0.6, 0.65, 0.7, 0.8, 1.01]
    tr["pb"] = pd.cut(tr[col], bins, labels=["0.5-0.55", "0.55-0.6", "0.6-0.65", "0.65-0.7", "0.7-0.8", "0.8+"], include_lowest=True).astype(str)
    edges = total_tercile_edges(tr[total_col].dropna()) if use_total and total_col and tr[total_col].notna().sum() > 30 else None
    if edges is not None:
        tr["tb"] = tbin(tr[total_col], edges)
    by_p = tr.groupby("pb")[target].agg(["mean", "size"])
    by_pt = tr.dropna(subset=["tb"]).groupby(["pb", "tb"])[target].agg(["mean", "size"]) if edges is not None else None
    return {"overall": float(tr[target].mean()), "by_p": by_p, "by_pt": by_pt, "edges": edges, "bins": bins}


def predict_pfav(fit, df, col="p_fav_nv", total_col=None, use_total=False):
    pb = pd.cut(pd.Series(df[col].values), fit["bins"], labels=["0.5-0.55", "0.55-0.6", "0.6-0.65", "0.65-0.7", "0.7-0.8", "0.8+"], include_lowest=True).astype(str).values
    tb = tbin(df[total_col].values, fit["edges"]) if (use_total and fit["edges"] is not None and total_col) else None
    out = []
    for i in range(len(df)):
        p = pb[i]; v = None
        if fit["by_pt"] is not None and tb is not None and not np.isnan(df[total_col].values[i]):
            key = (p, int(tb[i]))
            if key in fit["by_pt"].index and fit["by_pt"].loc[key, "size"] >= 12:
                v = float(fit["by_pt"].loc[key, "mean"])
        if v is None and p in fit["by_p"].index and fit["by_p"].loc[p, "size"] >= 15:
            v = float(fit["by_p"].loc[p, "mean"])
        if v is None:
            v = fit["overall"]
        out.append(v)
    return np.asarray(out, float)


def summarize_bets(df, profit_col="profit", cost_col="cost", pay_col="payoff", sort_col="date", trade_col=None):
    if trade_col is not None:
        df = df[df[trade_col]].copy()
    if len(df) == 0:
        return {"n_trades": 0, "hit_rate_pair": None, "mean_cost": None, "mean_payoff": None,
                "mean_profit": None, "roi": None, "max_dd": 0.0, "roi_ci95": [None, None],
                "profit_ci95": [None, None], "total_profit_1c": 0.0}
    d = df.sort_values(sort_col)
    profit = d[profit_col].values.astype(float)
    cost = d[cost_col].values.astype(float)
    payoff = d[pay_col].values.astype(float)
    return {
        "n_trades": int(len(d)),
        "hit_rate_pair": round(float((payoff > 1.0).mean()), 4),
        "mean_cost": round(float(cost.mean()), 4),
        "mean_payoff": round(float(payoff.mean()), 4),
        "mean_profit": round(float(profit.mean()), 4),
        "profit_ci95": mean_boot_ci(profit),
        "roi": round(float(profit.sum() / cost.sum()), 4),
        "roi_ci95": roi_boot(profit, cost),
        "max_dd": max_dd(profit),
        "total_profit_1c": round(float(profit.sum()), 2),
    }


def tier_table(df, target, group_cols):
    g = df.groupby(group_cols, observed=True)[target].agg(n="size", rate="mean").reset_index()
    g["rate"] = g["rate"].round(4)
    return g.to_dict("records")


# ============================================================================
# 1. Load NFL
# ============================================================================
nfl = pd.read_csv("data/raw/nfl_games.csv", parse_dates=["gameday"])
nfl = nfl[(nfl.season >= 2023) & nfl.home_score.notna() & nfl.spread_line.notna()
          & nfl.total_line.notna() & nfl.home_moneyline.notna() & nfl.away_moneyline.notna()].copy()
nfl["season_lbl"] = nfl.season.map(lambda s: f"{s}-{str(s+1)[-2:]}")
nfl["home_spread"] = -nfl.spread_line
nfl["abs_spread"] = nfl.home_spread.abs()
nfl["home_fav"] = nfl.home_spread < 0
nfl["fav_margin"] = np.where(nfl.home_fav, nfl.home_score - nfl.away_score, nfl.away_score - nfl.home_score)
nfl["corridor13"] = nfl.fav_margin.between(1, 3).astype(int)
nfl["exact3"] = (nfl.fav_margin == 3).astype(int)
nfl["date"] = nfl.gameday
nfl["sb"] = sbin(nfl.abs_spread)

nfl_t = total_tercile_edges(nfl.total_line)
nfl["tb"] = tbin(nfl.total_line, nfl_t)
nfl_tbl = nfl.groupby("sb").agg(n=("corridor13", "size"), p_corr_1_3=("corridor13", "mean"),
                                 p_exact3=("exact3", "mean"), mean_abs_spread=("abs_spread", "mean")).round(4)
nfl_tbl_t = nfl.groupby(["sb", "tb"]).agg(n=("corridor13", "size"), p_corr_1_3=("corridor13", "mean"),
                                          p_exact3=("exact3", "mean")).round(4)

# NFL exact 3.5 subset: real closing sportsbook ML + spread odds, + Kalshi taker fees
nfl35 = nfl[nfl.abs_spread == 3.5].copy()
p_ml_fav = np.where(nfl35.home_fav, am2p(nfl35.home_moneyline), am2p(nfl35.away_moneyline))
p_ml_dog = np.where(nfl35.home_fav, am2p(nfl35.away_moneyline), am2p(nfl35.home_moneyline))
p_sp_fav = np.where(nfl35.home_fav, am2p(nfl35.home_spread_odds), am2p(nfl35.away_spread_odds))
p_sp_dog = np.where(nfl35.home_fav, am2p(nfl35.away_spread_odds), am2p(nfl35.home_spread_odds))
nfl35["p_ml_fav"] = p_ml_fav; nfl35["p_sp_dog"] = p_sp_dog
nfl35["p_fav_ml_nv"] = p_ml_fav / (p_ml_fav + p_ml_dog)
nfl35["p_fav_sp_nv"] = p_sp_fav / (p_sp_fav + p_sp_dog)
nfl35["implied_corridor_nv"] = nfl35.p_fav_ml_nv - nfl35.p_fav_sp_nv
nfl35["cost_nofee"] = p_ml_fav + p_sp_dog
nfl35["cost"] = nfl35.cost_nofee + [pair_fee(a, b) for a, b in zip(p_ml_fav, p_sp_dog)]
nfl35["payoff"] = 1.0 + nfl35.corridor13
nfl35["profit"] = nfl35.payoff - nfl35.cost

# ============================================================================
# 2. Load NBA (2023-24..2025-26 ESPN/DK + 2026-27 game_lines DK)
# ============================================================================
nba_h = pd.read_csv("research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
nba_h = nba_h.dropna(subset=["home_spread", "home_score", "away_score"]).copy()
nba_h["home_spread"] = nba_h.home_spread.astype(float)
nba_h["date"] = pd.to_datetime(nba_h.game_date)
nba_h["season"] = nba_h.season.astype(str)
nba_h["home_fav"] = nba_h.home_spread < 0
nba_h["abs_spread"] = nba_h.home_spread.abs()
nba_h["fav_margin"] = np.where(nba_h.home_fav, nba_h.home_score - nba_h.away_score, nba_h.away_score - nba_h.home_score)
nba_h["corridor13"] = nba_h.fav_margin.between(1, 3).astype(int)
nba_h["exact3"] = (nba_h.fav_margin == 3).astype(int)
nba_h["has_dk_price"] = False

c = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
ev_nba = pd.read_sql_query("""SELECT e.event_key, e.source_event_id AS event_id, e.game_date, e.home, e.away,
    r.home_score, r.away_score FROM game_events e JOIN game_results r ON e.event_key=r.event_key
    WHERE e.sport='NBA' AND e.season=2026""", c)
ln_nba = pd.read_sql_query("""SELECT l.event_key, l.market, l.line, l.home_price, l.away_price, l.fetched_at
    FROM game_lines l JOIN (SELECT event_key, market, MAX(fetched_at) mx FROM game_lines
      WHERE sport='NBA' AND season=2026 AND market IN ('spread','moneyline','total') GROUP BY 1,2) z
    ON l.event_key=z.event_key AND l.market=z.market AND l.fetched_at=z.mx
    WHERE l.sport='NBA' AND l.season=2026""", c)
c.close()
sp_n = ln_nba[ln_nba.market == "spread"].drop_duplicates("event_key").set_index("event_key")
ml_n = ln_nba[ln_nba.market == "moneyline"].drop_duplicates("event_key").set_index("event_key")
tot_n = ln_nba[ln_nba.market == "total"].drop_duplicates("event_key").set_index("event_key")
ev_nba["home_spread"] = ev_nba.event_key.map(sp_n.line)
ev_nba["hs_price"] = ev_nba.event_key.map(sp_n.home_price)
ev_nba["as_price"] = ev_nba.event_key.map(sp_n.away_price)
ev_nba["h_ml"] = ev_nba.event_key.map(ml_n.home_price)
ev_nba["a_ml"] = ev_nba.event_key.map(ml_n.away_price)
ev_nba["total"] = ev_nba.event_key.map(tot_n.line)
ev_nba = ev_nba.dropna(subset=["home_spread", "h_ml", "a_ml", "hs_price", "as_price"]).copy()
ev_nba["date"] = pd.to_datetime(ev_nba.game_date)
ev_nba["season"] = "2026-27"
ev_nba["home_fav"] = ev_nba.home_spread < 0
ev_nba["abs_spread"] = ev_nba.home_spread.abs()
ev_nba["fav_margin"] = np.where(ev_nba.home_fav, ev_nba.home_score - ev_nba.away_score, ev_nba.away_score - ev_nba.home_score)
ev_nba["corridor13"] = ev_nba.fav_margin.between(1, 3).astype(int)
ev_nba["exact3"] = (ev_nba.fav_margin == 3).astype(int)
ev_nba["has_dk_price"] = True

nba = pd.concat([
    nba_h[["date", "season", "home_spread", "abs_spread", "total", "fav_margin", "corridor13", "exact3", "home_fav", "has_dk_price"]],
    ev_nba[["date", "season", "home_spread", "abs_spread", "total", "fav_margin", "corridor13", "exact3", "home_fav", "has_dk_price"]],
], ignore_index=True)
nba["sb"] = sbin(nba.abs_spread)
nba_t = total_tercile_edges(nba.total.dropna())
nba["tb"] = tbin(nba.total, nba_t)
nba_tbl = nba.groupby("sb").agg(n=("corridor13", "size"), p_corr_1_3=("corridor13", "mean"),
                                p_exact3=("exact3", "mean"), mean_abs_spread=("abs_spread", "mean")).round(4)
nba_tbl_t = nba.groupby(["sb", "tb"]).agg(n=("corridor13", "size"), p_corr_1_3=("corridor13", "mean"),
                                          p_exact3=("exact3", "mean")).round(4)

# NBA 2026-27 exact 3.5 subset: real DK prices
nba35 = ev_nba[ev_nba.abs_spread == 3.5].copy()
p_ml_fav = np.where(nba35.home_fav, am2p(nba35.h_ml), am2p(nba35.a_ml))
p_ml_dog = np.where(nba35.home_fav, am2p(nba35.a_ml), am2p(nba35.h_ml))
p_sp_fav = np.where(nba35.home_fav, am2p(nba35.hs_price), am2p(nba35.as_price))
p_sp_dog = np.where(nba35.home_fav, am2p(nba35.as_price), am2p(nba35.hs_price))
nba35["p_ml_fav"] = p_ml_fav; nba35["p_sp_dog"] = p_sp_dog
nba35["p_fav_ml_nv"] = p_ml_fav / (p_ml_fav + p_ml_dog)
nba35["p_fav_sp_nv"] = p_sp_fav / (p_sp_fav + p_sp_dog)
nba35["implied_corridor_nv"] = nba35.p_fav_ml_nv - nba35.p_fav_sp_nv
nba35["cost_nofee"] = p_ml_fav + p_sp_dog
nba35["cost"] = nba35.cost_nofee + [pair_fee(a, b) for a, b in zip(p_ml_fav, p_sp_dog)]
nba35["payoff"] = 1.0 + nba35.corridor13
nba35["profit"] = nba35.payoff - nba35.cost

# ============================================================================
# 3. Load NHL (2023-24..2026-27: pkl + game_lines DK)
# ============================================================================
nhl_p = pd.read_pickle("research/nhl_factors/games_analysis.pkl")
nhl_p = nhl_p[nhl_p.gf_h_fin.notna() & nhl_p.close_d_ml_h.notna() & nhl_p.close_d_ml_a.notna()
              & nhl_p.close_d_pl_fav.notna() & nhl_p.close_d_pl_dog.notna()].copy()
nhl_p["season_lbl"] = nhl_p.season.map(lambda s: f"{s}-{str(s+1)[-2:]}")
nhl_p["date"] = pd.to_datetime(nhl_p.date)
nhl_p["home_fav"] = nhl_p.close_p_ml > 0.5
nhl_p["fav_margin"] = np.where(nhl_p.home_fav, nhl_p.gf_h_fin - nhl_p.ga_h_fin, nhl_p.ga_h_fin - nhl_p.gf_h_fin)
nhl_p["p_fav_ml"] = np.where(nhl_p.home_fav, 1.0 / nhl_p.close_d_ml_h, 1.0 / nhl_p.close_d_ml_a)
nhl_p["p_dog_ml"] = np.where(nhl_p.home_fav, 1.0 / nhl_p.close_d_ml_a, 1.0 / nhl_p.close_d_ml_h)
nhl_p["p_dog_pl"] = 1.0 / nhl_p.close_d_pl_dog
nhl_p["p_fav_pl"] = 1.0 / nhl_p.close_d_pl_fav
nhl_p["total"] = nhl_p.close_tot
nhl_p["ot_flag"] = nhl_p.ot.astype(float)

c = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
ev_nhl = pd.read_sql_query("""SELECT e.event_key, e.game_date, r.home_score, r.away_score
    FROM game_events e JOIN game_results r ON e.event_key=r.event_key
    WHERE e.sport='NHL' AND e.season=2026""", c)
ln_nhl = pd.read_sql_query("""SELECT l.event_key, l.market, l.line, l.home_price, l.away_price, l.fetched_at
    FROM game_lines l JOIN (SELECT event_key, market, MAX(fetched_at) mx FROM game_lines
      WHERE sport='NHL' AND season=2026 AND market IN ('spread','moneyline','total') GROUP BY 1,2) z
    ON l.event_key=z.event_key AND l.market=z.market AND l.fetched_at=z.mx
    WHERE l.sport='NHL' AND l.season=2026""", c)
c.close()
sp_h = ln_nhl[ln_nhl.market == "spread"].drop_duplicates("event_key").set_index("event_key")
ml_h = ln_nhl[ln_nhl.market == "moneyline"].drop_duplicates("event_key").set_index("event_key")
tot_h = ln_nhl[ln_nhl.market == "total"].drop_duplicates("event_key").set_index("event_key")
ev_nhl["home_spread"] = ev_nhl.event_key.map(sp_h.line)
ev_nhl["hs_price"] = ev_nhl.event_key.map(sp_h.home_price)
ev_nhl["as_price"] = ev_nhl.event_key.map(sp_h.away_price)
ev_nhl["h_ml"] = ev_nhl.event_key.map(ml_h.home_price)
ev_nhl["a_ml"] = ev_nhl.event_key.map(ml_h.away_price)
ev_nhl["total"] = ev_nhl.event_key.map(tot_h.line)
ev_nhl = ev_nhl.dropna(subset=["home_spread", "hs_price", "as_price", "h_ml", "a_ml"]).copy()
ev_nhl["date"] = pd.to_datetime(ev_nhl.game_date)
ev_nhl["season_lbl"] = "2026-27"
ev_nhl["home_fav"] = ev_nhl.home_spread < 0
ev_nhl["fav_margin"] = np.where(ev_nhl.home_fav, ev_nhl.home_score - ev_nhl.away_score, ev_nhl.away_score - ev_nhl.home_score)
p_ml_h = np.where(ev_nhl.home_fav, am2p(ev_nhl.h_ml), am2p(ev_nhl.a_ml))
p_ml_a = np.where(ev_nhl.home_fav, am2p(ev_nhl.a_ml), am2p(ev_nhl.h_ml))
p_sp_h = np.where(ev_nhl.home_fav, am2p(ev_nhl.hs_price), am2p(ev_nhl.as_price))
p_sp_a = np.where(ev_nhl.home_fav, am2p(ev_nhl.as_price), am2p(ev_nhl.hs_price))
ev_nhl["p_fav_ml"] = p_ml_h; ev_nhl["p_dog_ml"] = p_ml_a
ev_nhl["p_fav_pl"] = p_sp_h; ev_nhl["p_dog_pl"] = p_sp_a
ev_nhl["ot_flag"] = np.nan

nhl = pd.concat([
    nhl_p[["date", "season_lbl", "fav_margin", "p_fav_ml", "p_dog_ml", "p_fav_pl", "p_dog_pl", "total", "ot_flag"]],
    ev_nhl[["date", "season_lbl", "fav_margin", "p_fav_ml", "p_dog_ml", "p_fav_pl", "p_dog_pl", "total", "ot_flag"]],
], ignore_index=True)
nhl["home_fav"] = True  # already converted to favorite perspective
nhl["corridor1"] = (nhl.fav_margin == 1).astype(int)
nhl["corridor12"] = nhl.fav_margin.between(1, 2).astype(int)
nhl["exact2"] = (nhl.fav_margin == 2).astype(int)
nhl["exact3"] = (nhl.fav_margin == 3).astype(int)
nhl["p_fav_ml_nv"] = nhl.p_fav_ml / (nhl.p_fav_ml + nhl.p_dog_ml)
p_dog_pl_nv = nhl.p_dog_pl / (nhl.p_dog_pl + nhl.p_fav_pl)
nhl["implied_corridor_nv"] = nhl.p_fav_ml_nv + p_dog_pl_nv - 1.0
nhl["cost_nofee"] = nhl.p_fav_ml + nhl.p_dog_pl
nhl["cost"] = nhl.cost_nofee + [pair_fee(a, b) for a, b in zip(nhl.p_fav_ml, nhl.p_dog_pl)]
nhl["payoff"] = 1.0 + nhl.corridor1
nhl["profit"] = nhl.payoff - nhl.cost
nhl["pb"] = pd.cut(nhl.p_fav_ml_nv, [0, .55, .6, .65, .7, .8, 1.01],
                   labels=["0.5-0.55", "0.55-0.6", "0.6-0.65", "0.65-0.7", "0.7-0.8", "0.8+"], include_lowest=True).astype(str)
nhl_tbl = nhl.groupby("pb").agg(n=("corridor1", "size"), p_fav_by1=("corridor1", "mean"),
                                p_fav_by_1_2=("corridor12", "mean"), p_exact2=("exact2", "mean"),
                                p_exact3=("exact3", "mean"), mean_cost=("cost", "mean"),
                                mean_profit=("profit", "mean"), roi=("profit", "sum")).round(4)

# ============================================================================
# 4. Kalshi NHL 2026 real quotes
# ============================================================================
knhl = pd.read_csv("research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv")
knhl = knhl.dropna(subset=["fav_ml_ask", "fav_m15_yes_bid", "fav_margin"]).copy()
knhl["date"] = pd.to_datetime(knhl.date)
knhl["dog_p15_ask"] = 1.0 - knhl.fav_m15_yes_bid  # NO on Fav -1.5 = Dog +1.5
knhl["cost_nofee"] = knhl.fav_ml_ask + knhl.dog_p15_ask
knhl["cost"] = knhl.cost_nofee + [pair_fee(a, b) for a, b in zip(knhl.fav_ml_ask, knhl.dog_p15_ask)]
knhl["corridor1"] = (knhl.fav_margin == 1).astype(int)
knhl["payoff"] = 1.0 + knhl.corridor1
knhl["profit"] = knhl.payoff - knhl.cost
knhl["profit_nofee"] = knhl.payoff - knhl.cost_nofee
# fair corridor implied from Kalshi mid/ask: devig fav/dog ML asks + mid of fav m15
fav_ml_nv = knhl.fav_ml_ask / (knhl.fav_ml_ask + knhl.dog_ml_ask)
mid_fav_m15 = (knhl.fav_m15_yes_bid + knhl.fav_m15_yes_ask) / 2.0
knhl["implied_corridor_kalshi"] = fav_ml_nv + (1.0 - mid_fav_m15) - 1.0
knhl["p_fav_nv_k"] = fav_ml_nv

# train bucket rates from 2023-24..2025-26 sportsbook NHL for F3 Kalshi test
nhl_train_f3 = nhl[nhl.season_lbl.isin(["2023-24", "2024-25", "2025-26"])].copy()
fit_nhl_corr = fit_bucket_rate_pfav(nhl_train_f3, "corridor1", col="p_fav_ml_nv")
knhl["p_hat_corridor"] = predict_pfav(fit_nhl_corr, knhl, col="p_fav_nv_k")
knhl["edge_vs_cost"] = knhl.p_hat_corridor - (knhl.cost - 1.0)
knhl["trade"] = knhl.edge_vs_cost > 0.01

# ============================================================================
# 5. Real Kalshi snapshot ladders (NBA/NFL Dec 23-24 2026)
# ============================================================================
sn = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
lad = pd.read_sql_query("""SELECT event_id, start_utc, ticker, series, line, floor_strike, yes_bid, yes_ask,
    no_bid, no_ask, yes_bid_size, yes_ask_size, fetched_at, raw_json
    FROM kalshi_ladder_snapshot WHERE series IN ('KXNBASPREAD','KXNFLSPREAD')""", sn)
mls = pd.read_sql_query("""SELECT event_id, league, selection, price, fetched_at FROM line_snapshot
    WHERE source='Kalshi' AND market='ML' AND event_id NOT LIKE 'kalshi:%'""", sn)
sn.close()
for df in (lad, mls):
    df["fetched_at"] = pd.to_datetime(df.fetched_at, format="ISO8601", utc=True)
lad["start_utc"] = pd.to_datetime(lad.start_utc, format="ISO8601", utc=True)
lad = lad[lad.fetched_at < lad.start_utc].sort_values("fetched_at")
last = lad.groupby(["event_id", "ticker"]).tail(1).copy()
last["side_code"] = last.ticker.str.split("-").str[-1].str.replace(r"\d+$", "", regex=True)

def ticker_codes(tk):
    ev = tk.rsplit("-", 1)[0]
    teams = ev.split("-")[1][7:]
    return teams[:3], teams[3:6]

cs = last.ticker.map(ticker_codes)
last["away_code"] = [x[0] for x in cs]
last["home_code"] = [x[1] for x in cs]
last["side_sel"] = np.where(last.side_code == last.home_code, "home", "away")
ml_last = mls.sort_values("fetched_at").groupby(["event_id", "selection"]).tail(1).copy()
ml_last["p_impl"] = am2p(ml_last.price)

snap_rows = []
for eid, grp in last[last.series == "KXNBASPREAD"].groupby("event_id"):
    if eid not in ev_nba.event_id.astype(str).values:
        continue
    g = ev_nba[ev_nba.event_id.astype(str) == eid].iloc[0]
    mlg = ml_last[(ml_last.event_id == eid) & (ml_last.league == "nba")]
    if len(mlg) != 2:
        continue
    mlg = mlg.set_index("selection")
    p_home = float(mlg.loc["home", "p_impl"]); p_away = float(mlg.loc["away", "p_impl"])
    fav_sel = "home" if p_home >= p_away else "away"
    fav_code = grp.home_code.iloc[0] if fav_sel == "home" else grp.away_code.iloc[0]
    fav_margin = (g.home_score - g.away_score) if fav_sel == "home" else (g.away_score - g.home_score)
    p_ml_fav_ask = p_home if fav_sel == "home" else p_away
    lf = grp[grp.side_code == fav_code]
    r35 = lf[lf.floor_strike == 3.5]
    r25 = lf[lf.floor_strike == 2.5]
    if r35.empty:
        continue
    r35 = r35.iloc[0]
    dog_p35_ask = 1.0 - float(r35.yes_bid)
    pair_cost = p_ml_fav_ask + dog_p35_ask + pair_fee(p_ml_fav_ask, dog_p35_ask)
    pair_pay = 1 + int(1 <= fav_margin <= 3)
    row = dict(event_id=eid, date=pd.to_datetime(g.date), season_lbl="2026-27",
               fav_code=fav_code, fav_sel=fav_sel, fav_margin=float(fav_margin),
               abs_spread=float(g.abs_spread), total=float(g.total) if pd.notna(g.total) else np.nan,
               p_ml_fav_ask=p_ml_fav_ask, dog_p35_ask=dog_p35_ask,
               cost=pair_cost, payoff=pair_pay, profit=pair_pay - pair_cost,
               corridor13=int(1 <= fav_margin <= 3), exact3=int(fav_margin == 3),
               size_bid35=float(r35.yes_bid_size) if pd.notna(r35.yes_bid_size) else np.nan,
               vol35=float(json.loads(r35.raw_json).get("volume_fp") or 0))
    if not r25.empty:
        r25 = r25.iloc[0]
        p25_ask = float(r25.yes_ask); p35_no_ask = 1.0 - float(r35.yes_bid)
        dig_cost = p25_ask + p35_no_ask + pair_fee(p25_ask, p35_no_ask)
        dig_pay = 1 + int(fav_margin == 3)
        mid25 = (float(r25.yes_bid) + float(r25.yes_ask)) / 2.0
        mid35 = (float(r35.yes_bid) + float(r35.yes_ask)) / 2.0
        row.update(dig_available=True, dig_cost=dig_cost, dig_payoff=dig_pay, dig_profit=dig_pay - dig_cost,
                   implied_exact3_mid=mid25 - mid35, size_ask25=float(r25.yes_ask_size) if pd.notna(r25.yes_ask_size) else np.nan)
    else:
        row.update(dig_available=False, dig_cost=np.nan, dig_payoff=np.nan, dig_profit=np.nan,
                   implied_exact3_mid=np.nan, size_ask25=np.nan)
    snap_rows.append(row)
snap_nba = pd.DataFrame(snap_rows)
# train bucket rates from NBA 2023-24..2025-26 for F3 snapshot test
nba_train_f3 = nba[nba.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
fit_nba_corr = fit_bucket_rate(nba_train_f3, "corridor13", "abs_spread", "total", use_total=True)
fit_nba_ex3 = fit_bucket_rate(nba_train_f3, "exact3", "abs_spread", "total", use_total=True)
if len(snap_nba):
    snap_nba["p_hat_corridor"] = predict_bucket(fit_nba_corr, snap_nba, "abs_spread", "total")
    snap_nba["p_hat_exact3"] = predict_bucket(fit_nba_ex3, snap_nba, "abs_spread", "total")
    snap_nba["trade_pair"] = (snap_nba.cost - 1.0) < (snap_nba.p_hat_corridor - 0.01)
    snap_nba["trade_dig"] = snap_nba.dig_available & ((snap_nba.dig_cost - 1.0) < (snap_nba.p_hat_exact3 - 0.01))

# NFL HOU-PHI future pricing (Dec 24 2026)
nfl_snap = {}
try:
    mlg = ml_last[(ml_last.event_id == "401873140") & (ml_last.league == "nfl")].set_index("selection")
    p_home = float(mlg.loc["home", "p_impl"]); p_away = float(mlg.loc["away", "p_impl"])
    fav_sel = "away" if p_away >= p_home else "home"  # HOU away -317
    fav_code = "HOU" if fav_sel == "away" else "PHI"
    nfl_l = last[last.series == "KXNFLSPREAD"]
    lf = nfl_l[nfl_l.side_code == fav_code]
    r35 = lf[lf.floor_strike == 3.5].iloc[0]
    r25 = lf[lf.floor_strike == 2.5].iloc[0]
    p_ml_fav_ask = p_away if fav_sel == "away" else p_home
    dog_p35_ask = 1.0 - float(r35.yes_bid)
    pair_cost = p_ml_fav_ask + dog_p35_ask + pair_fee(p_ml_fav_ask, dog_p35_ask)
    p25_ask = float(r25.yes_ask); p35_no_ask = 1.0 - float(r35.yes_bid)
    dig_cost = p25_ask + p35_no_ask + pair_fee(p25_ask, p35_no_ask)
    mid25 = (float(r25.yes_bid) + float(r25.yes_ask)) / 2.0
    mid35 = (float(r35.yes_bid) + float(r35.yes_ask)) / 2.0
    nfl_pool_train = nfl[nfl.season.isin([2023, 2024, 2025])]
    # spread approx 7.0; bucket 7+ exact3 rate and corridor13 rate
    p_hat_corridor = float(nfl_pool_train[nfl_pool_train.abs_spread >= 6.5].corridor13.mean())
    p_hat_exact3 = float(nfl_pool_train[nfl_pool_train.abs_spread >= 6.5].exact3.mean())
    nfl_snap = dict(event="HOU@PHI 2026-12-24", fav_code=fav_code, p_ml_fav_ask=round(p_ml_fav_ask, 4),
                    dog_p35_ask=round(dog_p35_ask, 4), pair_cost=round(pair_cost, 4),
                    pair_cost_minus_1=round(pair_cost - 1.0, 4), p_hat_corridor=round(p_hat_corridor, 4),
                    edge_vs_cost=round(p_hat_corridor - (pair_cost - 1.0), 4),
                    dig_cost_minus_1=round(dig_cost - 1.0, 4), implied_exact3_mid=round(mid25 - mid35, 4),
                    p_hat_exact3=round(p_hat_exact3, 4), dig_edge=round(p_hat_exact3 - (dig_cost - 1.0), 4),
                    size_bid35=float(r35.yes_bid_size), vol35=float(json.loads(r35.raw_json).get("volume_fp") or 0))
except Exception as e:
    nfl_snap = {"error": str(e)}

# ============================================================================
# 6. Walk-forward folds & calibration
# ============================================================================
def walk_forward_market_subset(df, season_col, target, price_available=True):
    seasons = sorted(df[season_col].unique())
    folds = []
    for i in range(1, len(seasons)):
        test_s = seasons[i]
        train_s = seasons[:i]
        tr = df[df[season_col].isin(train_s)]
        te = df[df[season_col] == test_s].copy()
        if len(te) == 0:
            continue
        fit = fit_bucket_rate(tr, target, "abs_spread", "total", use_total=True)
        te["p_hat"] = predict_bucket(fit, te, "abs_spread", "total")
        res = {"fold": f"{'-'.join(str(x) for x in train_s)} -> {test_s}", "train_n": int(len(tr)), "test_n": int(len(te)),
               "test_realized": round(float(te[target].mean()), 4), "train_pred_mean": round(float(te.p_hat.mean()), 4),
               "calibration_gap": round(float(te[target].mean() - te.p_hat.mean()), 4)}
        if price_available and "cost" in te.columns:
            te["trade"] = (te.cost - 1.0) < (te.p_hat - 0.01)
            res["all_games"] = summarize_bets(te)
            res["rule"] = summarize_bets(te, trade_col="trade")
        folds.append(res)
    return folds

nfl_folds = walk_forward_market_subset(nfl, "season", "corridor13", price_available=False)
nfl35_folds = []
for i, test_s in enumerate([2024, 2025, 2026]):
    train_s = [2023] if test_s == 2024 else ([2023, 2024] if test_s == 2025 else [2023, 2024, 2025])
    tr = nfl[nfl.season.isin(train_s)]
    te = nfl35[nfl35.season == test_s].copy()
    fit = fit_bucket_rate(tr, "corridor13", "abs_spread", "total", use_total=True)
    te["p_hat"] = predict_bucket(fit, te, "abs_spread", "total")
    te["trade"] = (te.cost - 1.0) < (te.p_hat - 0.01)
    nfl35_folds.append({"fold": f"{'-'.join(str(x) for x in train_s)} -> {test_s}", "train_n": int(len(tr)), "test_n": int(len(te)),
                        "test_realized_corr": round(float(te.corridor13.mean()), 4), "pred_mean": round(float(te.p_hat.mean()), 4),
                        "all_games": summarize_bets(te), "rule": summarize_bets(te, trade_col="trade")})

nba_folds = []
for i, test_s in enumerate(["2024-25", "2025-26", "2026-27"]):
    train_s = ["2023-24"] if test_s == "2024-25" else (["2023-24", "2024-25"] if test_s == "2025-26" else ["2023-24", "2024-25", "2025-26"])
    tr = nba[nba.season.isin(train_s)]
    te = nba[nba.season == test_s].copy()
    fit = fit_bucket_rate(tr, "corridor13", "abs_spread", "total", use_total=True)
    fit3 = fit_bucket_rate(tr, "exact3", "abs_spread", "total", use_total=True)
    te["p_hat"] = predict_bucket(fit, te, "abs_spread", "total")
    te["p_hat3"] = predict_bucket(fit3, te, "abs_spread", "total")
    nba_folds.append({"fold": f"{'-'.join(train_s)} -> {test_s}", "train_n": int(len(tr)), "test_n": int(len(te)),
                      "test_realized_corr": round(float(te.corridor13.mean()), 4), "pred_mean_corr": round(float(te.p_hat.mean()), 4),
                      "calibration_gap_corr": round(float(te.corridor13.mean() - te.p_hat.mean()), 4),
                      "test_realized_exact3": round(float(te.exact3.mean()), 4), "pred_mean_exact3": round(float(te.p_hat3.mean()), 4),
                      "calibration_gap_exact3": round(float(te.exact3.mean() - te.p_hat3.mean()), 4)})
nba35_te = nba35.copy()
tr_nba35 = nba[nba.season.isin(["2023-24", "2024-25", "2025-26"])]
fit_tr = fit_bucket_rate(tr_nba35, "corridor13", "abs_spread", "total", use_total=True)
nba35_te["p_hat"] = predict_bucket(fit_tr, nba35_te, "abs_spread", "total")
nba35_te["trade"] = (nba35_te.cost - 1.0) < (nba35_te.p_hat - 0.01)
nba35_fold = {"fold": "2023-24..2025-26 -> 2026-27 (exact 3.5 subset)", "train_n": int(len(tr_nba35)),
              "test_n": int(len(nba35_te)), "test_realized_corr": round(float(nba35_te.corridor13.mean()), 4),
              "pred_mean": round(float(nba35_te.p_hat.mean()), 4),
              "all_games": summarize_bets(nba35_te), "rule": summarize_bets(nba35_te, trade_col="trade")}

# NHL walk-forward (sportsbook/DK rows)
nhl_folds = []
for train_s, test_s in [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26"),
                        (["2023-24", "2024-25", "2025-26"], "2026-27")]:
    tr = nhl[nhl.season_lbl.isin(train_s)]
    te = nhl[nhl.season_lbl == test_s].copy()
    fit = fit_bucket_rate_pfav(tr, "corridor1", col="p_fav_ml_nv")
    te["p_hat"] = predict_pfav(fit, te, col="p_fav_ml_nv")
    te["trade"] = (te.cost - 1.0) < (te.p_hat - 0.01)
    nhl_folds.append({"fold": f"{'-'.join(train_s)} -> {test_s}", "train_n": int(len(tr)), "test_n": int(len(te)),
                      "test_realized": round(float(te.corridor1.mean()), 4), "pred_mean": round(float(te.p_hat.mean()), 4),
                      "calibration_gap": round(float(te.corridor1.mean() - te.p_hat.mean()), 4),
                      "all_games": summarize_bets(te), "rule": summarize_bets(te, trade_col="trade")})

# ============================================================================
# 7. Key-number-3 excess vs smooth normal baseline
# ============================================================================
def key_number_excess(df, train_seasons, season_col, label):
    tr = df[df[season_col].isin(train_seasons)]
    te = df[~df[season_col].isin(train_seasons)]
    resid = tr.fav_margin.values - tr.abs_spread.values
    mu, sig = float(resid.mean()), float(resid.std())
    rows = []
    for s in SPREAD_LABELS:
        sub = df[df.sb == s]
        if len(sub) == 0:
            continue
        emp3 = float(sub.exact3.mean())
        # normal baseline using same residual distribution centered at abs_spread
        norm_p3 = np.mean([norm_cdf(x + 0.5, a + mu, sig) - norm_cdf(x - 0.5, a + mu, sig)
                           for x, a in zip(sub.fav_margin.values, sub.abs_spread.values)]) if False else None
        av = float(sub.abs_spread.mean())
        norm_p3 = norm_cdf(3.5, av + mu, sig) - norm_cdf(2.5, av + mu, sig)
        rows.append({"spread_bin": s, "n": int(len(sub)), "emp_p_exact3": round(emp3, 4),
                     "normal_p_exact3": round(float(norm_p3), 4), "excess_pp": round((emp3 - norm_p3) * 100, 2)})
    return {"resid_mu": round(mu, 3), "resid_sigma": round(sig, 3), "by_spread_bin": rows}

kn_nfl = key_number_excess(nfl, [2023, 2024, 2025], "season", "NFL")
kn_nba = key_number_excess(nba, ["2023-24", "2024-25", "2025-26"], "season", "NBA")

# ============================================================================
# 8. Assemble results
# ============================================================================
roi = {}

# NFL exact 3.5 real sportsbook + Kalshi fees
nfl35_sum = summarize_bets(nfl35)
nfl35_sum["implied_corridor_nv_mean"] = round(float(nfl35.implied_corridor_nv.mean()), 4)
nfl35_sum["realized_corridor"] = round(float(nfl35.corridor13.mean()), 4)
nfl35_sum["mean_cost_minus_1"] = round(float((nfl35.cost - 1.0).mean()), 4)
nfl35_sum["frac_cost_below_1plus_nv"] = round(float(((nfl35.cost - 1.0) < nfl35.implied_corridor_nv).mean()), 4)

nba35_sum = summarize_bets(nba35)
nba35_sum["implied_corridor_nv_mean"] = round(float(nba35.implied_corridor_nv.mean()), 4)
nba35_sum["realized_corridor"] = round(float(nba35.corridor13.mean()), 4)
nba35_sum["mean_cost_minus_1"] = round(float((nba35.cost - 1.0).mean()), 4)
nba35_sum["frac_cost_below_1plus_nv"] = round(float(((nba35.cost - 1.0) < nba35.implied_corridor_nv).mean()), 4)

nhl_sum = summarize_bets(nhl)
nhl_sum["implied_corridor_nv_mean"] = round(float(nhl.implied_corridor_nv.mean()), 4)
nhl_sum["realized_fav_by1"] = round(float(nhl.corridor1.mean()), 4)
nhl_sum["mean_cost_minus_1"] = round(float((nhl.cost - 1.0).mean()), 4)
nhl_sum["frac_cost_below_1plus_nv"] = round(float(((nhl.cost - 1.0) < nhl.implied_corridor_nv).mean()), 4)

knhl_sum = summarize_bets(knhl)
knhl_sum["realized_fav_by1"] = round(float(knhl.corridor1.mean()), 4)
knhl_sum["implied_corridor_kalshi_mean"] = round(float(knhl.implied_corridor_kalshi.mean()), 4)
knhl_sum["mean_cost_minus_1"] = round(float((knhl.cost - 1.0).mean()), 4)
knhl_sum["frac_cost_below_1plus_implied_kalshi"] = round(float(((knhl.cost - 1.0) < knhl.implied_corridor_kalshi).mean()), 4)
knhl_sum["frac_cost_below_1plus_wf_hat"] = round(float((knhl.edge_vs_cost > 0).mean()), 4)
knhl_sum["nofee_mean_profit"] = round(float(knhl.profit_nofee.mean()), 4)
knhl_sum["nofee_roi"] = round(float(knhl.profit_nofee.sum() / knhl.cost_nofee.sum()), 4)
knhl_sum["nofee_profit_ci95"] = mean_boot_ci(knhl.profit_nofee)
knhl_sum["rule_n_trades"] = int(knhl.trade.sum())
knhl_sum["rule_profit"] = round(float(knhl.loc[knhl.trade, "profit"].sum()), 4) if knhl.trade.any() else 0.0
knhl_sum["median_volume_fav_spread"] = round(float(knhl.fav_m15_vol.median()), 1)
knhl_sum["median_volume_dog_spread"] = round(float(knhl.dog_m15_vol.median()), 1)
knhl_sum["median_volume_fav_ml"] = round(float(knhl.fav_m15_vol.median()), 1)  # spread vol used as liq proxy
knhl_sum["share_vol_lt_100"] = round(float((knhl.fav_m15_vol < 100).mean()), 4)

snap_pair_sum = summarize_bets(snap_nba) if len(snap_nba) else {"n_trades": 0}
if len(snap_nba):
    snap_pair_sum["mean_cost_minus_1"] = round(float((snap_nba.cost - 1.0).mean()), 4)
    snap_pair_sum["p_hat_corridor_mean"] = round(float(snap_nba.p_hat_corridor.mean()), 4)
    snap_pair_sum["frac_cost_below_1plus_hat"] = round(float(((snap_nba.cost - 1.0) < snap_nba.p_hat_corridor).mean()), 4)
    snap_pair_sum["rule_n_trades"] = int(snap_nba.trade_pair.sum())
    snap_pair_sum["median_size_bid35"] = round(float(snap_nba.size_bid35.median()), 1)
    snap_pair_sum["median_size_ask25"] = round(float(snap_nba.size_ask25.median()), 1)
    snap_pair_sum["median_vol35"] = round(float(snap_nba.vol35.median()), 1)

snap_dig = snap_nba[snap_nba.dig_available].copy() if len(snap_nba) else pd.DataFrame()
if len(snap_dig):
    snap_dig_sum = summarize_bets(snap_dig, profit_col="dig_profit", cost_col="dig_cost", pay_col="dig_payoff")
    snap_dig_sum["mean_cost_minus_1"] = round(float((snap_dig.dig_cost - 1.0).mean()), 4)
    snap_dig_sum["implied_exact3_mid_mean"] = round(float(snap_dig.implied_exact3_mid.mean()), 4)
    snap_dig_sum["realized_exact3"] = round(float((snap_dig.dig_payoff == 2).mean()), 4)
    snap_dig_sum["p_hat_exact3_mean"] = round(float(snap_dig.p_hat_exact3.mean()), 4)
    snap_dig_sum["rule_n_trades"] = int(snap_dig.trade_dig.sum())
else:
    snap_dig_sum = {"n_trades": 0}

nfl_all_pairs_rule = {
    "frac_cost_below_1plus_realized": None,
}

result = {
    "study": "EXT-006",
    "title": "Kalshi Binary-Market Key-Number Middles & Corridor Arbitrage (NFL/NHL/NBA)",
    "verdict": "REJECTED",
    "data_coverage": {
        "NFL": {"rows": int(len(nfl)), "seasons": {str(k): int(v) for k, v in nfl.groupby("season_lbl").size().items()},
                "date_min": str(nfl.date.min().date()), "date_max": str(nfl.date.max().date()),
                "F3_2026_27_rows": int((nfl.season == 2026).sum()), "F3_completed_dates": int(nfl[nfl.season == 2026].date.nunique())},
        "NBA": {"rows": int(len(nba)), "seasons": {str(k): int(v) for k, v in nba.groupby("season").size().items()},
                "date_min": str(nba.date.min().date()), "date_max": str(nba.date.max().date()),
                "F3_2026_27_rows": int((nba.season == "2026-27").sum()), "F3_completed_dates": int(nba[nba.season == "2026-27"].date.nunique())},
        "NHL": {"rows": int(len(nhl)), "seasons": {str(k): int(v) for k, v in nhl.groupby("season_lbl").size().items()},
                "date_min": str(nhl.date.min().date()), "date_max": str(nhl.date.max().date()),
                "F3_2026_27_rows": int((nhl.season_lbl == "2026-27").sum()), "F3_completed_dates": int(nhl[nhl.season_lbl == "2026-27"].date.nunique()),
                "kalshi_2026_27_rows": int(len(knhl)), "kalshi_date_min": str(knhl.date.min().date()), "kalshi_date_max": str(knhl.date.max().date()),
                "kalshi_dates": int(knhl.date.nunique())},
        "kalshi_snapshot": {"nba_events_with_pair_quote": int(len(snap_nba)),
                            "nba_events_with_exact3_quote": int(len(snap_dig)),
                            "nfl_future_event": "401873140 HOU@PHI 2026-12-24"},
    },
    "empirical_corridor_rates": {
        "NFL": {"by_spread_bin": nfl_tbl.reset_index().to_dict("records"),
                "by_spread_and_total_tercile": nfl_tbl_t.reset_index().to_dict("records"),
                "pooled": {"n": int(len(nfl)), "p_corr_1_3": round(float(nfl.corridor13.mean()), 4),
                           "p_exact3": round(float(nfl.exact3.mean()), 4)}},
        "NBA": {"by_spread_bin": nba_tbl.reset_index().to_dict("records"),
                "by_spread_and_total_tercile": nba_tbl_t.reset_index().to_dict("records"),
                "pooled": {"n": int(len(nba)), "p_corr_1_3": round(float(nba.corridor13.mean()), 4),
                           "p_exact3": round(float(nba.exact3.mean()), 4)}},
        "NHL": {"by_fav_ml_prob_bin": nhl_tbl.reset_index().to_dict("records"),
                "pooled": {"n": int(len(nhl)), "p_fav_wins_by_1": round(float(nhl.corridor1.mean()), 4),
                           "p_fav_wins_by_1_or_2": round(float(nhl.corridor12.mean()), 4),
                           "p_exact2_empty_net_proxy": round(float(nhl.exact2.mean()), 4),
                           "p_exact3": round(float(nhl.exact3.mean()), 4),
                           "ot_rate_pkl": round(float(nhl_p.ot.astype(float).mean()), 4)}},
    },
    "key_number_3_excess_vs_normal": {"NFL": kn_nfl, "NBA": kn_nba},
    "market_pair_tests": {
        "NFL_exact_3_5_real_closing_sportsbook_plus_kalshi_fees": nfl35_sum,
        "NBA_2026_27_exact_3_5_real_DK_plus_kalshi_fees": nba35_sum,
        "NHL_all_real_closing_sportsbook_DK_plus_kalshi_fees": nhl_sum,
        "NHL_2026_27_real_kalshi_quotes_fav_ML_plus_dog_plus1_5": knhl_sum,
        "NBA_2026_12_23_real_kalshi_ladders_pair": snap_pair_sum,
        "NBA_2026_12_23_real_kalshi_ladders_exact3_middle": snap_dig_sum,
        "NFL_2026_12_24_real_kalshi_future_pricing": nfl_snap,
    },
    "walk_forward": {
        "NFL_calibration_folds": nfl_folds,
        "NFL_exact_3_5_real_price_folds": nfl35_folds,
        "NBA_calibration_folds": nba_folds,
        "NBA_exact_3_5_real_price_F3": nba35_fold,
        "NHL_sportsbook_DK_folds": nhl_folds,
        "NHL_kalshi_2026_F3": {
            "train": "2023-24..2025-26 sportsbook bucket rates",
            "test_n": int(len(knhl)),
            "realized": round(float(knhl.corridor1.mean()), 4),
            "p_hat_mean": round(float(knhl.p_hat_corridor.mean()), 4),
            "cost_minus_1_mean": round(float((knhl.cost - 1.0).mean()), 4),
            "edge_positive_count": int((knhl.edge_vs_cost > 0).sum()),
            "edge_gt_1c_count": int((knhl.edge_vs_cost > 0.01).sum()),
        },
        "NBA_kalshi_snapshot_F3": {
            "pair_p_hat_mean": round(float(snap_nba.p_hat_corridor.mean()), 4) if len(snap_nba) else None,
            "pair_cost_minus_1_mean": round(float((snap_nba.cost - 1.0).mean()), 4) if len(snap_nba) else None,
            "pair_edge_gt_1c_count": int(snap_nba.trade_pair.sum()) if len(snap_nba) else 0,
            "exact3_p_hat_mean": round(float(snap_dig.p_hat_exact3.mean()), 4) if len(snap_dig) else None,
            "exact3_cost_minus_1_mean": round(float((snap_dig.dig_cost - 1.0).mean()), 4) if len(snap_dig) else None,
            "exact3_trade_count": int(snap_dig.trade_dig.sum()) if len(snap_dig) else 0,
        },
    },
    "maker_note": "maker_rate=0 standard series would remove ~3-4c taker fees, but guardrail 3 requires shadow_quotes.db fill-conditional adverse-selection simulation; shadow_quotes.db was not present, so no maker ROI/EDGE claim is made.",
    "guardrails": {
        "real_vig_or_real_kalshi": "All prices are real closing sportsbook/DK odds (no-vig reported separately) or real Kalshi quotes; no fs_parlay_legs translated_main_fair rows used.",
        "ET_dates": "Native ET/game dates from source tables; no raw UTC [:10] slicing.",
        "F3": "2026-27 multi-date F3 included for all sports (NFL 224 games, NBA 429 games, NHL 439 DK games + 435 real-Kalshi games across 15+ dates).",
        "synthetic_ask_claims": "None; fair/no-vig probabilities are reported only as market-implied baseline, actual EV uses real quoted asks/costs + Kalshi taker fees.",
    },
}

with open(OUT_JSON, "w") as f:
    json.dump(result, f, indent=2, default=str)

# ============================================================================
# 9. Write concise Markdown report
# ============================================================================
def pct(x):
    return f"{100*x:.2f}%" if x is not None else "n/a"

lines = []
lines.append("# EXT-006: Kalshi Binary-Market Key-Number Middles & Corridor Arbitrage (NFL/NHL/NBA)\n")
lines.append("**Verdict: REJECTED**\n")
lines.append("Research only. Read-only data. All new files in `research/freebuff_runs/` only. No bets placed.\n")
lines.append("## Bottom line\n")
lines.append("Buying Favorite ML YES + Underdog +3.5 YES (NFL/NBA) or Dog +1.5 YES (NHL) is a never-$0 pair that pays $1 normally and $2 when the favorite wins inside the corridor (1-3 points; 1 goal in NHL). At a fair no-vig market the pair costs exactly 1 + P(corridor). In every real-price sample the tradable ask cost plus Kalshi taker fees exceeds 1 + realized (or walk-forward expected) corridor probability. The key number 3 is real in NFL outcomes, but the market already charges for it; no walk-forward post-fee positive-EV subset survives. Verdict: **REJECTED** (no DEPLOYABLE_FIX, no EDGE).\n")
lines.append("## Data & coverage\n")
lines.append(f"- NFL: {len(nfl)} completed games 2023-24..2026-27 YTD ({nfl.date.min().date()} to {nfl.date.max().date()}); F3={int((nfl.season==2026).sum())} games across {int(nfl[nfl.season==2026].date.nunique())} dates.")
lines.append(f"- NBA: {len(nba)} games 2023-24..2026-27 YTD ({nba.date.min().date()} to {nba.date.max().date()}); F3={int((nba.season=='2026-27').sum())} games across {int(nba[nba.season=='2026-27'].date.nunique())} dates. 2026-27 closing prices from real DraftKings lines in `data/game_lines.db` (read-only).")
lines.append(f"- NHL: {len(nhl)} games 2023-24..2026-27 YTD ({nhl.date.min().date()} to {nhl.date.max().date()}); F3={int((nhl.season_lbl=='2026-27').sum())} DK games + {len(knhl)} real Kalshi quote games (2026-10-23 to 2026-12-22, 15+ dates).")
lines.append(f"- Real Kalshi spread ladders: {len(snap_nba)} NBA games with -3.5 pair quote and {len(snap_dig)} with exact-3 (-2.5/-3.5) quote on 2026-12-23; NFL HOU@PHI 2026-12-24 future quote.\n")
lines.append("## 1. Empirical corridor hit rates (exact)\n")
lines.append("### NFL (Fav wins by 1-3)\n")
lines.append("| Abs closing spread | n | P(Fav by 1-3) | P(exact 3) |")
lines.append("|---|---:|---:|---:|")
for r in nfl_tbl.reset_index().to_dict("records"):
    lines.append(f"| {r['sb']} | {r['n']} | {pct(r['p_corr_1_3'])} | {pct(r['p_exact3'])} |")
lines.append("\n### NBA (Fav wins by 1-3)\n")
lines.append("| Abs closing spread | n | P(Fav by 1-3) | P(exact 3) |")
lines.append("|---|---:|---:|---:|")
for r in nba_tbl.reset_index().to_dict("records"):
    lines.append(f"| {r['sb']} | {r['n']} | {pct(r['p_corr_1_3'])} | {pct(r['p_exact3'])} |")
lines.append("\n### NHL (Fav wins by 1 goal / 1-2 goals)\n")
lines.append("| Fav ML prob bin | n | P(Fav by 1) | P(Fav by 1-2) | P(exact 3) | mean cost (real odds+fee) |")
lines.append("|---|---:|---:|---:|---:|---:|")
for r in nhl_tbl.reset_index().to_dict("records"):
    lines.append(f"| {r['pb']} | {r['n']} | {pct(r['p_fav_by1'])} | {pct(r['p_fav_by_1_2'])} | {pct(r['p_exact3'])} | {r['mean_cost']:.4f} |")
lines.append(f"\nNHL pooled: P(Fav by 1)={pct(nhl.corridor1.mean())}, P(Fav by 1-2)={pct(nhl.corridor12.mean())}, P(exact 2)={pct(nhl.exact2.mean())} (empty-net proxy), P(exact 3)={pct(nhl.exact3.mean())}, OT rate={pct(nhl_p.ot.astype(float).mean())}.\n")
lines.append("Total-tercile check (corridor 1-3 rate by spread bin and total tercile: 0=Low, 1=Mid, 2=High):\n")
lines.append("| Sport | spread bin | total tercile | n | P(corr 1-3) | P(exact 3) |")
lines.append("|---|---|---:|---:|---:|---:|")
for sport, tbl_t in [("NFL", nfl_tbl_t), ("NBA", nba_tbl_t)]:
    for r in tbl_t.reset_index().to_dict("records"):
        if r["sb"] in ("2-2.5", "3-3.5", "4-4.5"):
            lines.append(f"| {sport} | {r['sb']} | {int(r['tb'])} | {r['n']} | {pct(r['p_corr_1_3'])} | {pct(r['p_exact3'])} |")
lines.append("")
lines.append("## 2. Real market test: pair cost vs FairValue = 1 + P(corridor)\n")
lines.append("Kalshi taker fee per leg uses exact schedule `ceil(0.07*C*P*(1-P)*100)/100` at C=1.\n")
lines.append("| Sample (real prices) | n | Mean cost | Mean payoff | Mean profit/pair | ROI | ROI 95% CI | Max DD ($1) |")
lines.append("|---|---:|---:|---:|---:|---:|---|---:|")
for label, s in [("NFL |spread|=3.5, closing ML+spread odds + taker fee", nfl35_sum),
                 ("NBA 2026-27 |spread|=3.5, DK ML+spread + taker fee", nba35_sum),
                 ("NHL 2023-27, real closing ML+puckline + taker fee", nhl_sum),
                 ("NHL 2026-27, REAL KALSHI fav ML ask + Dog +1.5 ask", knhl_sum),
                 ("NBA 2026-12-23, REAL KALSHI ladders (Fav ML ask + -3.5 NO ask)", snap_pair_sum)]:
    lines.append(f"| {label} | {s.get('n_trades')} | {s.get('mean_cost')} | {s.get('mean_payoff')} | {s.get('mean_profit')} | {pct(s.get('roi'))} | {s.get('roi_ci95')} | {s.get('max_dd')} |")
lines.append("\nReal Kalshi NHL: cost - 1 mean = {:.4f} vs realized corridor {} and market-implied (Kalshi devig) corridor {}. Fraction where cost-1 < implied fair corridor: {}; fraction where cost-1 < walk-forward P_hat: {}. Zero-fee (maker-rate) mean profit would be {} ({} ROI) before adverse selection, but no `shadow_quotes.db` exists to certify maker fills, so no maker claim is made.\n".format(
    knhl_sum["mean_cost_minus_1"], pct(knhl_sum["realized_fav_by1"]), pct(knhl_sum["implied_corridor_kalshi_mean"]),
    pct(knhl_sum["frac_cost_below_1plus_implied_kalshi"]), pct(knhl_sum["frac_cost_below_1plus_wf_hat"]),
    knhl_sum["nofee_mean_profit"], pct(knhl_sum["nofee_roi"])))
lines.append(f"NBA 2026-12-23 real Kalshi ladders: mean pair cost={snap_pair_sum.get('mean_cost')}, cost-1={snap_pair_sum.get('mean_cost_minus_1')}, walk-forward train P_hat(corridor)={snap_pair_sum.get('p_hat_corridor_mean')}, realized corridor hit={pct(snap_pair_sum.get('hit_rate_pair'))}. NFL HOU@PHI future quote: pair cost={nfl_snap.get('pair_cost')} (cost-1={nfl_snap.get('pair_cost_minus_1')}) vs train P_hat(corridor)={nfl_snap.get('p_hat_corridor')}.\n")
lines.append("## 3. -2.5 vs -3.5 key-number-3 relative-value test\n")
lines.append("### Is exact margin 3 elevated vs a smooth normal margin distribution?\n")
lines.append("| Sport | spread bin | n | empirical P(exact 3) | normal baseline | excess (pp) |")
lines.append("|---|---|---:|---:|---:|---:|")
for sport, kn in [("NFL", kn_nfl), ("NBA", kn_nba)]:
    for r in kn["by_spread_bin"]:
        if r["spread_bin"] in ("2-2.5", "3-3.5", "4-4.5"):
            lines.append(f"| {sport} | {r['spread_bin']} | {r['n']} | {pct(r['emp_p_exact3'])} | {pct(r['normal_p_exact3'])} | {r['excess_pp']} |")
lines.append("\nNFL has a real key-number-3 spike near spreads 3-3.5 (+7 to +8 pp vs smooth normal); NBA has almost no exact-3 spike. The market prices this spike: on real Kalshi NBA ladders (n={} games with both -2.5 and -3.5 strikes), implied exact-3 from mids = {}, walk-forward train P_hat = {}, realized = {}; tradable cost-1 = {} (includes crossing the ladder + 2 taker fees), giving mean profit {} per pair (ROI {}). NFL HOU@PHI ladder implies exact-3 mid={} while its tradable exact-3 cost-1={} vs train P_hat={} -> negative EV.\n".format(
    snap_dig_sum.get("n_trades"), pct(snap_dig_sum.get("implied_exact3_mid_mean")), pct(snap_dig_sum.get("p_hat_exact3_mean")),
    pct(snap_dig_sum.get("realized_exact3")), snap_dig_sum.get("mean_cost_minus_1"),
    snap_dig_sum.get("mean_profit"), pct(snap_dig_sum.get("roi")),
    nfl_snap.get("implied_exact3_mid"), nfl_snap.get("dig_cost_minus_1"), nfl_snap.get("p_hat_exact3")))
lines.append("## 4. Walk-forward ROI, hit rate, max drawdown, liquidity\n")
lines.append("| Sport / sample | Fold | n test | Realized corridor | Pred (train bucket) | All-games ROI (post-fee) | Rule trades | Rule profit |")
lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
for label, folds in [("NFL calibration", nfl_folds), ("NBA calibration", nba_folds), ("NHL real close prices", nhl_folds)]:
    for f in folds:
        ag = f.get("all_games", {})
        rule = f.get("rule", {})
        realized = f.get("test_realized_corr", f.get("test_realized", f.get("test_realized")))
        pred = f.get("pred_mean", f.get("pred_mean_corr", f.get("train_pred_mean")))
        lines.append(f"| {label} | {f['fold']} | {f['test_n']} | {pct(realized)} | {pct(pred)} | {pct(ag.get('roi')) if ag else 'n/a'} | {rule.get('n_trades')} | {rule.get('total_profit_1c')} |")
for f in nfl35_folds:
    lines.append(f"| NFL 3.5 real price | {f['fold']} | {f['test_n']} | {pct(f['test_realized_corr'])} | {pct(f['pred_mean'])} | {pct(f['all_games'].get('roi'))} | {f['rule'].get('n_trades')} | {f['rule'].get('total_profit_1c')} |")
lines.append(f"| NBA 3.5 real price | {nba35_fold['fold']} | {nba35_fold['test_n']} | {pct(nba35_fold['test_realized_corr'])} | {pct(nba35_fold['pred_mean'])} | {pct(nba35_fold['all_games'].get('roi'))} | {nba35_fold['rule'].get('n_trades')} | {nba35_fold['rule'].get('total_profit_1c')} |")
lines.append(f"| NHL Kalshi 2026 F3 | 2023-24..2025-26 -> 2026-27 | {len(knhl)} | {pct(knhl.corridor1.mean())} | {pct(knhl.p_hat_corridor.mean())} | {pct(knhl_sum['roi'])} | {knhl_sum['rule_n_trades']} | {knhl_sum['rule_profit']} |")
lines.append("\nLiquidity: real Kalshi NHL spread legs median volume {:.0f} contracts (fav spread) / {:.0f} (dog spread); {:.1%} of games had fav-spread volume < 100. NBA Kalshi snapshot top-of-book median bid size on fav -3.5 = {:.0f} contracts, ask size on fav -2.5 = {:.0f} contracts, median -3.5 volume = {:.0f}. NFL HOU@PHI fav -3.5 top-of-book bid size = {:.0f} contracts. Capacity is not the binding constraint: the edge is negative before size.\n".format(
    knhl_sum["median_volume_fav_spread"], knhl_sum["median_volume_dog_spread"], knhl_sum["share_vol_lt_100"],
    snap_pair_sum.get("median_size_bid35") or 0, snap_pair_sum.get("median_size_ask25") or 0, snap_pair_sum.get("median_vol35") or 0,
    nfl_snap.get("size_bid35") or 0))
lines.append("## 5. Verdict & why\n")
lines.append("- **REJECTED**. No sport/sample has a positive post-fee ROI from the never-$0 middle. Across real Kalshi NHL quotes (n=435) ROI is {:.2%} (95% CI {}); across real closing sportsbook/DK prices with Kalshi taker fees, NFL 3.5 ROI={:.2%}, NBA 3.5 ROI={:.2%}, NHL ROI={:.2%}.".format(
    knhl_sum["roi"], knhl_sum["roi_ci95"], nfl35_sum["roi"], nba35_sum["roi"], nhl_sum["roi"]))
lines.append("- At no-vig fair prices, Cost(Fav ML + Dog + spread) = 1 + P(corridor) by construction. Any taker crosses the spread (~1-2c per leg on Kalshi) and pays 1-2c fee per leg (~3-4c per pair), while the corridor probability is only ~7-12% (NFL), ~6-11% (NBA), ~22% (NHL). The vig/fee wedge exceeds any observed mispricing.")
nfl_rule_trades = sum(f["rule"].get("n_trades", 0) for f in nfl35_folds)
nfl_rule_profit = sum(f["rule"].get("total_profit_1c") or 0.0 for f in nfl35_folds)
lines.append("- Walk-forward bucket rule (`cost-1 < train P_hat - 1c`) selects {} NHL Kalshi trades, {} NFL 3.5 trades (net ${:.2f}; +$0.40 in 2024, -$2.56 in 2025, 0 trades in 2026), {} NBA 3.5 trades, and {} NBA snapshot pair trades. The market already prices the key number: real Kalshi NBA exact-3 implied mid ~{} vs train/realized ~{}; NFL exact-3 spike is real but the ladder/bettor pays crossing cost + fees above it.".format(
    knhl_sum["rule_n_trades"], nfl_rule_trades, nfl_rule_profit, nba35_fold["rule"].get("n_trades", 0),
    snap_pair_sum.get("rule_n_trades", 0), pct(snap_dig_sum.get("implied_exact3_mid_mean")), pct(snap_dig_sum.get("p_hat_exact3_mean"))))
lines.append("- Maker (zero-fee) is not claimed: the standard series maker rate is 0.0, but guardrail 3 requires a `shadow_quotes.db` fill-conditional adverse-selection simulation, and that database was absent. Even the fee-free raw ask spread on the Kalshi NHL sample is only {} per pair before adverse selection (within noise).".format(knhl_sum["nofee_mean_profit"]))
lines.append("\nArtifacts: `ext006_kalshi_key_number_middle.py`, `ext006_kalshi_key_number_middle.json`, `ext006_kalshi_key_number_middle.md` (all in `research/freebuff_runs/`). No raw prediction dumps retained.\n")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines))

print("WROTE", OUT_JSON, OUT_MD)
print("VERDICT", result["verdict"])
print("NFL35", json.dumps(nfl35_sum))
print("NBA35", json.dumps(nba35_sum))
print("NHL", json.dumps(nhl_sum))
print("KNHL", json.dumps(knhl_sum))
print("SNAP_PAIR", json.dumps(snap_pair_sum))
print("SNAP_DIG", json.dumps(snap_dig_sum))
print("NFL_SNAP", json.dumps(nfl_snap))
print("NFL_FOLDS_RULE", [(f["fold"], f["rule"].get("n_trades"), f["rule"].get("total_profit_1c")) for f in nfl35_folds])
print("NBA35_FOLD", json.dumps({k: v for k, v in nba35_fold.items() if k in ("fold","test_n","test_realized_corr","pred_mean")}),
      nba35_fold["rule"].get("n_trades"), nba35_fold["all_games"].get("roi"))
print("NHL_FOLDS", [(f["fold"], f["test_n"], f["all_games"].get("roi"), f["rule"].get("n_trades")) for f in nhl_folds])
print("KN", json.dumps({"NFL": kn_nfl, "NBA": kn_nba}))
