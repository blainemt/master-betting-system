#!/usr/bin/env python3
"""AFL-3 Agent37 worker: real-Kalshi-ask stress test of AFL-1 NBA/NFL hgb_s winners (Track 1),
NBA 0.90-0.95 ask-overconfidence targeted shrinkage + 10-30 leg parlay impact (Track 2).

Research only. Core 6 sports only (NBA, NFL here). Safe exported research files only.
Final holdout 2026-12-28..2027-02-25 excluded at staging and re-checked here.
Args: --shard N
"""
import argparse, json, os, time, math, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats as sps

warnings.filterwarnings("ignore")
T0 = time.time()
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./afl3_out"))
OUT.mkdir(parents=True, exist_ok=True)
DATA = IN / "afl3_inputs" if (IN / "afl3_inputs").exists() else IN
FEE = 0.07
EPS = 1e-6
SEED = 20261226
B_BOOT = 1000
HOLDOUT = ("2026-12-28", "2027-02-25")
TAUS = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08]

FEATS = {
    "NBA": ["line", "f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_prior_over",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp",
            "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior", "f_prior_miss", "alt_dist"],
    "NFL": ["line", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr", "f_route",
            "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "alt_dist"],
}
SCHEDULE = {"NBA": [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])],
            "NFL": [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]}
HGB_S = dict(max_leaf_nodes=15, learning_rate=0.05, max_iter=300, min_samples_leaf=100, l2_regularization=1.0)


def clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def expit(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))


def fee(a):
    return FEE * np.asarray(a, float) * (1 - np.asarray(a, float))


def fee_ceil(a):
    return np.ceil(7.0 * np.asarray(a, float) * (1 - np.asarray(a, float)) - 1e-9) / 100.0


def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(y, p):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def holdout_check(dates):
    d = pd.Series(dates).astype(str).str[:10]
    return int(((d >= HOLDOUT[0]) & (d <= HOLDOUT[1])).sum())


# ---------------------------------------------------------------- clustered inference
def _cl_se_mean(x, c):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return float("nan"), 0
    df = pd.DataFrame({"r": x - x.mean(), "c": np.asarray(c).astype(str)})
    s = df.groupby("c")["r"].sum().to_numpy()
    G = len(s)
    if G < 3:
        return float("nan"), G
    var = (G / (G - 1.0)) * np.sum(s ** 2) / (n ** 2)
    return float(math.sqrt(max(var, 0.0))), G


def _cl_se_ratio(num, den, c):
    num = np.asarray(num, float); den = np.asarray(den, float)
    D = den.sum()
    if len(num) < 3 or D == 0:
        return float("nan"), float("nan"), 0
    R = num.sum() / D
    df = pd.DataFrame({"r": num - R * den, "c": np.asarray(c).astype(str)})
    s = df.groupby("c")["r"].sum().to_numpy()
    G = len(s)
    if G < 3:
        return float(R), float("nan"), G
    var = (G / (G - 1.0)) * np.sum(s ** 2) / (D ** 2)
    return float(R), float(math.sqrt(max(var, 0.0))), G


def _p_from_t(t, G):
    if t is None or not np.isfinite(t) or G < 3:
        return float("nan")
    return float(2 * sps.t.sf(abs(t), G - 1))


def mean_stats(x, g, d, prefix=""):
    """Mean with game- and date-clustered SE, t, p, 95% CI (game-clustered)."""
    x = np.asarray(x, float)
    out = {prefix + "n": int(len(x))}
    if len(x) == 0:
        return out
    mu = float(x.mean())
    seg, Gg = _cl_se_mean(x, g)
    sed, Gd = _cl_se_mean(x, d)
    tg = mu / seg if seg and np.isfinite(seg) and seg > 0 else float("nan")
    td = mu / sed if sed and np.isfinite(sed) and sed > 0 else float("nan")
    pg, pd_ = _p_from_t(tg, Gg), _p_from_t(td, Gd)
    ps = [p for p in (pg, pd_) if np.isfinite(p)]
    out.update({prefix + "mean": mu, prefix + "n_games": int(Gg), prefix + "n_dates": int(Gd),
                prefix + "se_game": seg, prefix + "se_date": sed, prefix + "t_game": tg, prefix + "t_date": td,
                prefix + "p_game": pg, prefix + "p_date": pd_, prefix + "p_cons": max(ps) if ps else float("nan"),
                prefix + "ci_lo": mu - 1.96 * seg if np.isfinite(seg) else float("nan"),
                prefix + "ci_hi": mu + 1.96 * seg if np.isfinite(seg) else float("nan")})
    if np.isfinite(sed):
        out[prefix + "ci_date_lo"] = mu - 1.96 * sed
        out[prefix + "ci_date_hi"] = mu + 1.96 * sed
    return out


def ratio_stats(num, den, g, d, prefix=""):
    num = np.asarray(num, float); den = np.asarray(den, float)
    out = {}
    if len(num) == 0 or den.sum() == 0:
        return out
    R, seg, Gg = _cl_se_ratio(num, den, g)
    _, sed, Gd = _cl_se_ratio(num, den, d)
    tg = R / seg if seg and np.isfinite(seg) and seg > 0 else float("nan")
    td = R / sed if sed and np.isfinite(sed) and sed > 0 else float("nan")
    pg, pd_ = _p_from_t(tg, Gg), _p_from_t(td, Gd)
    ps = [p for p in (pg, pd_) if np.isfinite(p)]
    out.update({prefix + "roi_pct": R * 100, prefix + "roi_t_game": tg, prefix + "roi_t_date": td,
                prefix + "roi_p_game": pg, prefix + "roi_p_date": pd_, prefix + "roi_p_cons": max(ps) if ps else float("nan"),
                prefix + "roi_ci_lo_pct": (R - 1.96 * seg) * 100 if np.isfinite(seg) else float("nan"),
                prefix + "roi_ci_hi_pct": (R + 1.96 * seg) * 100 if np.isfinite(seg) else float("nan")})
    return out


# ---------------------------------------------------------------- hgb_s (AFL-1 architecture, identical)
def design(df, sport, cols_fit=None):
    cols = [c for c in FEATS[sport] if c in df.columns]
    X = df[cols].astype(float).copy()
    X["side_yes"] = (df["side"].astype(str).str.upper().to_numpy() == "YES").astype(float)
    for mk in sorted(df["market"].astype(str).unique()):
        X["mk_" + mk] = (df["market"].astype(str).to_numpy() == mk).astype(float)
    X["logit_fair"] = logit(df["fair"].to_numpy(float))
    X["logit_ask"] = logit(df["ask"].to_numpy(float))
    return X


def fit_hgb(tr, sport):
    from sklearn.ensemble import HistGradientBoostingClassifier
    X = design(tr, sport)
    clf = HistGradientBoostingClassifier(random_state=SEED, early_stopping=False, **HGB_S)
    clf.fit(X.to_numpy(float), tr["hit"].to_numpy(int))
    return clf, list(X.columns)


def predict_hgb(clf, cols, te, sport):
    X = design(te, sport).reindex(columns=cols, fill_value=0.0)
    return clf.predict_proba(X.to_numpy(float))[:, 1]


# ---------------------------------------------------------------- real Kalshi loaders
def game_from_ticker(t):
    parts = str(t).split("-")
    return parts[1] if len(parts) > 1 else str(t)


def load_legs_all(sport):
    d = pd.read_parquet(DATA / "legs_all_nba_nfl.parquet")
    d = d[d.sport == sport].copy()
    n0 = len(d)
    d = d[d.result.astype(str).str.lower().isin(["hit", "miss"])]
    d = d[d.ask.notna()]
    n_ingame = int((d.placed_in_game == True).sum())  # noqa: E712
    d = d[~(d.placed_in_game == True)]  # noqa: E712
    d["y"] = (d.result.astype(str).str.lower() == "hit").astype(float)
    d["side"] = d.side.astype(str).str.upper()
    d["date"] = d.slate_date.astype(str).str[:10]
    d["game"] = d.event_id.astype(str).where(d.event_id.notna(), d.ticker.map(game_from_ticker))
    d["game"] = d["game"].where(d.event_id.notna(), d.ticker.map(game_from_ticker))
    d = d.sort_values("placed")
    n_before_dedupe = len(d)
    d = d.drop_duplicates(["ticker", "side"], keep="first").copy()
    d["prot"] = d.market.astype(str).str.upper().str.endswith("PROT")
    d["ask"] = d.ask.astype(float)
    info = {"source": "research/loss_autopsy/legs_all.jsonl (== runpod_gpu/payload/kalshi_graded_legs.jsonl)", "sport": sport,
            "rows_raw": int(n0), "in_game_rows_excluded": n_ingame, "rows_before_dedupe": int(n_before_dedupe),
            "rows_unique_ticker_side": int(len(d)), "dates": [d.date.min(), d.date.max()], "n_dates": int(d.date.nunique()),
            "n_games": int(d.game.nunique()), "holdout_rows": holdout_check(d.date), "price": "real Kalshi leg ask at placement"}
    return d, info


def load_combo(sport):
    d = pd.read_parquet(DATA / "kalshi_combo_legs_nba_nfl.parquet")
    d = d[d.sport == sport].copy()
    n0 = len(d)
    d = d[d.outcome.isin(["hit", "miss"]) & d.side_ask.notna()]
    d["y"] = (d.outcome == "hit").astype(float)
    d["side"] = d.side.astype(str).str.upper()
    d["date"] = d.slate_date.astype(str).str[:10]
    d["game"] = d.market_ticker.map(game_from_ticker)
    d["market"] = d.series.astype(str)
    d = d.sort_values("graded_at")
    nb = len(d)
    d = d.drop_duplicates(["market_ticker", "side"], keep="first").copy()
    d["ask"] = d.side_ask.astype(float)
    d["prot"] = d.market.str.upper().str.endswith("PROT")
    d = d[(d.ask > 0) & (d.ask < 1)]
    info = {"source": "data/real_kalshi_combos.jsonl leg grades (afl1_inputs/kalshi_combo_legs.parquet)", "sport": sport,
            "rows_raw": int(n0), "rows_before_dedupe": int(nb), "rows_unique_ticker_side": int(len(d)),
            "dates": [d.date.min(), d.date.max()], "n_dates": int(d.date.nunique()), "n_games": int(d.game.nunique()),
            "holdout_rows": holdout_check(d.date), "price": "real Kalshi leg side_ask recorded on combo placement"}
    return d, info


def load_forward_nba():
    d = pd.read_parquet(DATA / "fs_forward_nba.parquet")
    d = d[d.hit.isin([0, 1]) & d.ask.notna()].copy()
    d["y"] = d.hit.astype(float)
    d["side"] = d.side.astype(str).str.upper()
    d["date"] = d.date.astype(str).str[:10]
    d["game"] = d.gid.astype(str)
    d["prot"] = d.market.astype(str).str.upper().str.endswith("PROT")
    nb = len(d)
    d = d.drop_duplicates(["gid", "player_key", "market", "side", "line"], keep="first").copy()
    info = {"source": "research/freebuff_runs/fs_parlay_forward_legs.parquet (price_source=kalshi_ask)", "sport": "NBA",
            "rows_before_dedupe": int(nb), "rows": int(len(d)), "dates": [d.date.min(), d.date.max()],
            "n_dates": int(d.date.nunique()), "n_games": int(d.game.nunique()), "holdout_rows": holdout_check(d.date),
            "price": "real Kalshi ask"}
    return d, info


def load_hist(sport):
    d = pd.read_parquet(DATA / "fs_legs_nba_nfl.parquet")
    d = d[d.sport == sport].copy()
    d["side"] = d.side.astype(str).str.upper()
    d["date"] = d.date.astype(str).str[:10]
    d["game"] = d.gid.astype(str)
    d["y"] = d.hit.astype(float)
    return d
