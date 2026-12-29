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
    X = X.loc[:, X.notna().any(axis=0)]  # all-NaN columns break HistGB binning; they carry no information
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


# ---------------------------------------------------------------- RFQ fill haircut curve (AFL-1 definition)
def rfq_curve():
    m = pd.read_parquet(DATA / "kalshi_mult_rows.parquet")
    posted = m["posted_mult"].where(m["posted_mult"].notna(), m["multiplier"]) if "posted_mult" in m else m["multiplier"]
    filled = None
    for c in ("filled_allin_mult", "fill_multiple"):
        if c in m:
            filled = m[c] if filled is None else filled.where(filled.notna(), m[c])
    df = pd.DataFrame({"key": m["key"].astype(str), "posted": posted.astype(float), "filled": filled.astype(float),
                       "n_legs": m["n_legs"].astype(float)})
    df = df[df.posted.notna() & df.filled.notna() & (df.posted > 0) & (df.filled > 0)].drop_duplicates("key")
    df["ratio"] = df.filled / df.posted
    bins = [0, 50, 100, 250, 500, 1000, np.inf]
    labels = ["<50x", "50-100x", "100-250x", "250-500x", "500-1000x", ">=1000x"]
    df["tier"] = pd.cut(df.posted, bins=bins, labels=labels, right=False)
    tab = df.groupby("tier", observed=False).agg(n=("ratio", "size"), median_ratio=("ratio", "median"),
                                                 median_legs=("n_legs", "median")).reset_index()
    ok = (df.posted > 0) & (df.ratio > 0)
    slope, intercept = np.polyfit(np.log(df.posted[ok]), np.log(df.ratio[ok]), 1)
    return df, tab, float(slope), float(intercept), float(df.ratio.median())


def haircut_for(mult, tab, slope, intercept):
    bins = [0, 50, 100, 250, 500, 1000, np.inf]
    idx = np.clip(np.searchsorted(bins, np.asarray(mult, float), side="right") - 1, 0, 5)
    med = tab.median_ratio.to_numpy(float)
    tier_h = med[idx]
    fit_h = np.clip(np.exp(intercept + slope * np.log(np.maximum(mult, 1.0))), 0.05, 1.0)
    return tier_h, fit_h


# ---------------------------------------------------------------- edge rule evaluation
def eval_rule(df, p, tau, fee_fn=fee, slip=0.0, ask_lo=None, ask_hi=None, side=None):
    a = np.minimum(df.ask.to_numpy(float) + slip, 0.99)
    y = df.y.to_numpy(float)
    p = np.asarray(p, float)
    ev = p - a - fee_fn(a)
    m = np.isfinite(p) & np.isfinite(a) & np.isfinite(y) & (ev > tau)
    if ask_lo is not None:
        m &= a >= ask_lo
    if ask_hi is not None:
        m &= a < ask_hi
    if side is not None:
        m &= df.side.to_numpy() == side
    n = int(m.sum())
    r = {"n": n}
    if n == 0:
        return r
    cost = a[m] + fee_fn(a[m])
    pnl = y[m] - cost
    g = df.game.to_numpy()[m]; d = df.date.to_numpy()[m]
    r.update({"n_games": int(pd.Series(g).nunique()), "n_dates": int(pd.Series(d).nunique()),
              "hit": float(y[m].mean()), "mean_p": float(p[m].mean()), "mean_ask": float(a[m].mean()),
              "pnl_net_per_contract": float(pnl.mean())})
    r.update(ratio_stats(pnl, cost, g, d))
    r.update(mean_stats(y[m] - a[m], g, d, prefix="gap_hit_minus_ask_"))
    return r


def score_vs_ask(df, p):
    y = df.y.to_numpy(float); a = df.ask.to_numpy(float); p = np.asarray(p, float)
    m = np.isfinite(p) & np.isfinite(a) & np.isfinite(y)
    g = df.game.to_numpy()[m]; d = df.date.to_numpy()[m]
    out = {"n": int(m.sum()), "brier_model": brier(y[m], p[m]), "brier_ask": brier(y[m], a[m]),
           "logloss_model": logloss(y[m], p[m]), "logloss_ask": logloss(y[m], a[m]), "hit": float(y[m].mean()),
           "mean_ask": float(a[m].mean()), "mean_p": float(p[m].mean())}
    db = (p[m] - y[m]) ** 2 - (a[m] - y[m]) ** 2
    dl = -(y[m] * np.log(clip(p[m])) + (1 - y[m]) * np.log(1 - clip(p[m]))) + (y[m] * np.log(clip(a[m])) + (1 - y[m]) * np.log(1 - clip(a[m])))
    out.update(mean_stats(db, g, d, prefix="brier_diff_"))
    out.update(mean_stats(dl, g, d, prefix="logloss_diff_"))
    return out


ASK_SLICES = [("all", None, None, None), ("ask_lt_0.70", None, 0.70, None), ("ask_0.70_0.85", 0.70, 0.85, None),
              ("ask_0.85_0.90", 0.85, 0.90, None), ("ask_0.90_0.95", 0.90, 0.95, None), ("ask_ge_0.95", 0.95, None, None),
              ("side_YES", None, None, "YES"), ("side_NO", None, None, "NO")]
SENS = [("base", fee, 0.0), ("cent_rounded_fee", fee_ceil, 0.0), ("slip_1c", fee, 0.01), ("slip_2c", fee, 0.02)]


def grid_rows(df, preds, base, full_sens=True):
    rows = []
    for pname, p in preds.items():
        p = np.asarray(p, float)
        if np.isfinite(p).sum() < 20:
            continue
        for tau in TAUS:
            for sname, lo, hi, side in ASK_SLICES:
                for fname, ffn, slip in (SENS if full_sens else SENS[:1]):
                    if fname != "base" and sname != "all":
                        continue
                    r = dict(base); r.update({"predictor": pname, "tau": tau, "slice": sname, "cost_model": fname})
                    r.update(eval_rule(df, p, tau, ffn, slip, lo, hi, side))
                    r["rule"] = f"{pname}|edge_ev_gt_{tau:.2f}|{sname}|{fname}"
                    rows.append(r)
    return rows


# ---------------------------------------------------------------- Track 1 jobs
def proxy_oos_predictions(sport):
    d = load_hist(sport)
    folds, preds = [], []
    for season, train_seasons in SCHEDULE[sport]:
        tr = d[d.season.isin(train_seasons)]; te = d[d.season == season].copy()
        ov = len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))
        assert ov == 0
        clf, cols = fit_hgb(tr, sport)
        te["p_hgb_s"] = predict_hgb(clf, cols, te, sport)
        folds.append({"sport": sport, "test_season": season, "train_seasons": train_seasons, "gid_overlap": ov,
                      "n_train": int(len(tr)), "n_test": int(len(te))})
        preds.append(te)
    return d, pd.concat(preds), folds


def job_proxy(sport, shard):
    d, oos, folds = proxy_oos_predictions(sport)
    rows, scores = [], []
    for season, g in oos.groupby("season"):
        base = {"track": "T1_proxy_reproduction", "sport": sport, "price_source": "+".join(sorted(g.price_source.unique())),
                "real_kalshi_ask": False, "test_season": season, "shard": shard}
        rows += grid_rows(g, {"hgb_s": g.p_hgb_s.to_numpy(float)}, base)
        s = dict(base); s.update(score_vs_ask(g, g.p_hgb_s.to_numpy(float))); scores.append(s)
        for ps, gg in g.groupby("price_source"):
            b2 = dict(base); b2["price_source"] = ps; b2["test_season"] = season + "|slice"
            rr = grid_rows(gg, {"hgb_s": gg.p_hgb_s.to_numpy(float)}, b2, full_sens=False)
            rows += [x for x in rr if x["slice"] == "all"]
    return {"folds": folds, "rows": rows, "scores": scores, "holdout_rows": holdout_check(d.date)}


def transfer_frame_legs_all(sport):
    """Map real Kalshi placed legs to hgb_s market-structure inputs. Rolling player features are NOT available
    for 2026-27 in safe exports, so they are NaN (HistGB native missing branch). Transfer variant, labeled."""
    d, info = load_legs_all(sport)
    mk = d.market.astype(str).str.upper()
    out = pd.DataFrame(index=d.index)
    out["side"] = d.side
    out["ask"] = d.ask
    out["fair"] = d.ask  # fs_forward convention: fair := kalshi ask
    if sport == "NBA":
        mp = {"KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
              "KXNBAAST": "ast", "KXNBAASTPROT": "ast", "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm"}
        out["market"] = mk.map(mp)
        t = pd.to_numeric(d.thr, errors="coerce")
        tt = pd.to_numeric(d.ticker.astype(str).str.split("-").str[-1], errors="coerce")
        out["line"] = t.where(t.notna(), tt) - 0.5  # 'N+' == over N-0.5
    else:
        mp = {"KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds",
              "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
              "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds"}
        out["market"] = mk.map(mp)
        t = pd.to_numeric(d.thr, errors="coerce")
        tt = pd.to_numeric(d.ticker.astype(str).str.split("-").str[-1], errors="coerce")
        t = t.where(t.notna(), tt)
        out["line"] = t - 0.5  # 'N+' == over N-0.5
    keep = out.market.notna() & out.line.notna()
    info["rows_mappable_to_hgb_markets"] = int(keep.sum())
    info["market_map"] = mp
    res = d[keep].copy()
    for c in ("market", "line", "fair"):
        res[c] = out.loc[keep, c].to_numpy()
    res["alt_dist"] = np.nan
    return res, info


def transfer_frame_combo(sport):
    d, info = load_combo(sport)
    parts = d.market_ticker.astype(str).str.split("-")
    thr = pd.to_numeric(parts.str[-1], errors="coerce")
    mk = d.market.astype(str).str.upper()
    if sport == "NBA":
        mp = {"KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
              "KXNBAAST": "ast", "KXNBAASTPROT": "ast", "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm"}
        line = thr - 0.5
    else:
        mp = {"KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds",
              "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
              "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds"}
        # rushing/receiving yard tickers quote 'N+' thresholds -> line N-0.5 ; receptions likewise
        line = thr - 0.5
    d["market_h"] = mk.map(mp)
    d["line"] = line
    keep = d.market_h.notna() & d.line.notna()
    info["rows_mappable_to_hgb_markets"] = int(keep.sum())
    res = d[keep].copy()
    res["market"] = res.market_h
    res["fair"] = res.ask
    res["alt_dist"] = np.nan
    return res, info


def transfer_frame_forward():
    d, info = load_forward_nba()
    d["fair"] = d.ask
    d["market"] = d.market.map({"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"})
    d["line"] = np.where(d.line % 1 == 0, d.line - 0.5, d.line)
    info["rows_mappable_to_hgb_markets"] = int(d.market.notna().sum())
    d = d[d.market.notna()].copy()
    return d, info


def job_real(sport, dataset, shard):
    hist = load_hist(sport)
    if dataset == "legs_all":
        te, info = transfer_frame_legs_all(sport)
    elif dataset == "combo":
        te, info = transfer_frame_combo(sport)
    else:
        te, info = transfer_frame_forward()
    raw, raw_info = (load_legs_all(sport) if dataset == "legs_all" else load_combo(sport) if dataset == "combo" else load_forward_nba())
    rows, scores, variants = [], [], {}
    # transfer variants
    variants_def = {
        "hgb_s_transfer_nanfeat": hist,
        "hgb_s_transfer_mktstruct_only": hist,
    }
    for vname, tr in variants_def.items():
        tr2 = tr.copy()
        if vname.endswith("mktstruct_only"):
            for c in FEATS[sport]:
                if c not in ("line", "alt_dist"):
                    tr2[c] = np.nan
        clf, cols = fit_hgb(tr2, sport)
        te[vname] = predict_hgb(clf, cols, te, sport)
        variants[vname] = {"train_rows": int(len(tr2)), "train_seasons": sorted(tr2.season.unique().tolist()),
                           "train_gid_overlap_with_test": 0,
                           "note": "trained on all proxy-priced historical seasons; 2026-27 rolling features unavailable -> NaN" if vname.endswith("nanfeat") else "trained with rolling features masked to NaN so train and test use identical inputs (market structure + ask only)"}
    preds = {v: te[v].to_numpy(float) for v in variants_def}
    base = {"track": "T1_real_kalshi", "sport": sport, "dataset": dataset, "real_kalshi_ask": True, "shard": shard,
            "price_source": info["price"], "test_season": "2026-27"}
    rows += grid_rows(te, preds, base)
    for v in preds:
        s = dict(base); s["predictor"] = v; s.update(score_vs_ask(te, preds[v])); scores.append(s)
    # logged model probabilities on the raw real-ask legs (not hgb_s)
    logged = {}
    if dataset == "legs_all":
        for c in ("model_p", "cal_p", "cal_use"):
            if c in raw.columns:
                logged["logged_" + c] = pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    elif dataset == "combo":
        for c in ("model_p", "cal_p", "placement_p_alt"):
            if c in raw.columns:
                logged["logged_" + c] = pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    else:
        logged["logged_f_p_model"] = pd.to_numeric(raw.f_p_model, errors="coerce").to_numpy(float)
    b2 = dict(base); b2["track"] = "T1_real_kalshi_logged_model"
    rows += grid_rows(raw, logged, b2)
    for k, p in logged.items():
        if np.isfinite(p).sum() >= 20:
            s = dict(b2); s["predictor"] = k; s["n_with_pred"] = int(np.isfinite(p).sum())
            mm = np.isfinite(p)
            s.update(score_vs_ask(raw[mm], p[mm])); scores.append(s)
    # market-only baselines on raw legs
    for sname, lo, hi, side in ASK_SLICES:
        m = np.ones(len(raw), bool)
        if lo is not None: m &= raw.ask.to_numpy() >= lo
        if hi is not None: m &= raw.ask.to_numpy() < hi
        if side is not None: m &= raw.side.to_numpy() == side
        sub = raw[m]
        if len(sub) == 0:
            continue
        a = sub.ask.to_numpy(float); y = sub.y.to_numpy(float)
        cost = a + fee(a)
        r = dict(base); r.update({"track": "T1_real_kalshi_market_baseline", "predictor": "buy_all_at_ask", "rule": f"buy_all|{sname}",
                                  "slice": sname, "n": int(len(sub)), "hit": float(y.mean()), "mean_ask": float(a.mean())})
        r.update(ratio_stats(y - cost, cost, sub.game.to_numpy(), sub.date.to_numpy()))
        r.update(mean_stats(y - a, sub.game.to_numpy(), sub.date.to_numpy(), prefix="gap_hit_minus_ask_"))
        rows.append(r)
    return {"rows": rows, "scores": scores, "transfer_info": info, "raw_info": raw_info, "variants": variants,
            "holdout_rows": info["holdout_rows"] + raw_info["holdout_rows"]}


def job_nfl_tail_audit(shard):
    d = load_hist("NFL")
    s = pd.read_parquet(DATA / "fs_scored_nfl.parquet").drop(columns=["sport", "season"])
    m = d.merge(s, on="leg_id", how="left", validate="1:1")
    out = {"shard": shard, "track": "T1_nfl_lgbm_tail_audit", "joined": int(len(m)), "match": float(m.p_lgbm_tail.notna().mean())}
    # pair YES/NO rows of same contract
    key = ["gid", "player_key", "market", "line"]
    piv = m.pivot_table(index=key, columns="side", values=["ask", "fair", "hit", "p_lgbm_tail"], aggfunc="first")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.dropna(subset=["ask_YES", "ask_NO"])
    out["paired_contracts"] = int(len(piv))
    out["ask_yes_plus_no_mean"] = float((piv.ask_YES + piv.ask_NO).mean())
    out["ask_yes_plus_no_share_gt_1"] = float(((piv.ask_YES + piv.ask_NO) > 1.0).mean())
    out["hit_yes_plus_no_mean"] = float((piv.hit_YES + piv.hit_NO).mean())
    out["corr_ask_yes_vs_1_minus_ask_no"] = float(np.corrcoef(piv.ask_YES, 1 - piv.ask_NO)[0, 1])
    out["mean_abs_ask_yes_minus_fair_yes"] = float((piv.ask_YES - piv.fair_YES).abs().mean())
    rows = []
    for season in ("2024-25", "2025-26"):
        g = m[m.season == season]
        for pc in ("p_lgbm_tail", "p_mono_lgbm_tail"):
            for f in (0.75, 0.80, 0.85):
                sel = g[g[pc] >= f]
                if len(sel) == 0:
                    continue
                a = sel.ask.to_numpy(float); y = sel.y.to_numpy(float)
                cost = a + fee(a)
                r = {"track": "T1_nfl_lgbm_tail_audit", "sport": "NFL", "test_season": season, "predictor": pc,
                     "rule": f"{pc}|floor_{f:.2f}", "price_source": "book_contract", "real_kalshi_ask": False, "shard": shard,
                     "n": int(len(sel)), "hit": float(y.mean()), "mean_p": float(sel[pc].mean()), "mean_ask": float(a.mean()),
                     "mean_fair": float(sel.fair.mean()), "share_yes": float((sel.side == "YES").mean()),
                     "share_ask_lt_0.60": float((a < 0.60).mean()),
                     "brier_model": brier(y, sel[pc]), "brier_ask": brier(y, a), "brier_fair": brier(y, sel.fair)}
                r.update(ratio_stats(y - cost, cost, sel.game.to_numpy(), sel.date.to_numpy()))
                # complement check: for each selected leg, the opposite side of the same contract
                kk = sel[key + ["side"]].copy()
                opp = m[key + ["side", "ask", "fair", "y", pc]].copy()
                opp["side"] = np.where(opp.side == "YES", "NO", "YES")
                j = kk.merge(opp, on=key + ["side"], how="left")
                r["opp_side_mean_ask"] = float(j.ask.mean())
                r["opp_side_hit"] = float(j.y.mean())
                r["selected_plus_opp_ask_mean"] = float((sel.ask.to_numpy() + j.ask.to_numpy()).mean())
                # reliability: is the tail model calibrated in this region?
                r["model_minus_hit"] = float(sel[pc].mean() - y.mean())
                r["ask_minus_hit"] = float(a.mean() - y.mean())
                rows.append(r)
    # calibration by model band
    cal = []
    for season in ("2024-25", "2025-26"):
        g = m[m.season == season]
        for lo, hi in ((0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.75), (0.75, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 1.01)):
            sel = g[(g.p_lgbm_tail >= lo) & (g.p_lgbm_tail < hi)]
            if len(sel):
                cal.append({"season": season, "band_lo": lo, "band_hi": hi, "n": int(len(sel)), "mean_p": float(sel.p_lgbm_tail.mean()),
                            "hit": float(sel.y.mean()), "mean_ask": float(sel.ask.mean()), "mean_fair": float(sel.fair.mean())})
    # ask distribution overall
    out["ask_describe"] = {k: float(v) for k, v in m.ask.describe().items()}
    out["price_sources"] = m.price_source.value_counts().to_dict()
    out["rows"] = rows
    out["calibration"] = cal
    out["holdout_rows"] = holdout_check(m.date)
    # real Kalshi NFL comparison: logged model on real asks in high bands
    real_rows = []
    for ds, (rd, info) in {"legs_all": load_legs_all("NFL"), "combo": load_combo("NFL")}.items():
        pc = "cal_p" if "cal_p" in rd.columns else None
        for c in ("model_p", "cal_p", "placement_p_alt"):
            if c not in rd.columns:
                continue
            p = pd.to_numeric(rd[c], errors="coerce").to_numpy(float)
            for f in (0.75, 0.85):
                sel = rd[np.isfinite(p) & (p >= f)]
                if len(sel) < 5:
                    real_rows.append({"dataset": ds, "predictor": "logged_" + c, "floor": f, "n": int(len(sel))})
                    continue
                a = sel.ask.to_numpy(float); y = sel.y.to_numpy(float); cost = a + fee(a)
                rr = {"dataset": ds, "predictor": "logged_" + c, "floor": f, "n": int(len(sel)), "hit": float(y.mean()),
                      "mean_ask": float(a.mean()), "real_kalshi_ask": True}
                rr.update(ratio_stats(y - cost, cost, sel.game.to_numpy(), sel.date.to_numpy()))
                real_rows.append(rr)
    out["real_kalshi_nfl_floor_compare"] = real_rows
    return out


# ---------------------------------------------------------------- Track 2: NBA 0.90-0.95 pocket shrinkage
def nba_real_union():
    """Union of real-Kalshi NBA legs. legs_all is primary (placed asks); combo legs and fs_forward add ticker-sides not in legs_all."""
    la, i1 = load_legs_all("NBA")
    co, i2 = load_combo("NBA")
    fw, i3 = load_forward_nba()
    a = pd.DataFrame({"key": la.ticker.astype(str) + "|" + la.side, "ticker": la.ticker.astype(str), "side": la.side, "market": la.market.astype(str),
                      "ask": la.ask, "y": la.y, "date": la.date, "game": la.ticker.map(game_from_ticker),
                      "model_p": pd.to_numeric(la.model_p, errors="coerce"), "cal_p": pd.to_numeric(la.cal_p, errors="coerce"),
                      "prot": la.prot, "src": "legs_all"})
    b = pd.DataFrame({"key": co.market_ticker.astype(str) + "|" + co.side, "ticker": co.market_ticker.astype(str), "side": co.side,
                      "market": co.market.astype(str), "ask": co.ask, "y": co.y, "date": co.date, "game": co.market_ticker.map(game_from_ticker),
                      "model_p": pd.to_numeric(co.model_p, errors="coerce"), "cal_p": pd.to_numeric(co.cal_p, errors="coerce"),
                      "prot": co.prot, "src": "combo"})
    fside = fw.side.str.lower()
    c = pd.DataFrame({"key": fw.gid.astype(str) + "|" + fw.player_key.astype(str) + "|" + fw.market.astype(str) + "|" + fw.line.astype(str) + "|" + fside,
                      "ticker": "", "side": fw.side, "market": fw.market.astype(str), "ask": fw.ask.astype(float), "y": fw.y, "date": fw.date,
                      "game": fw.gid.astype(str), "model_p": pd.to_numeric(fw.f_p_model, errors="coerce"), "cal_p": np.nan,
                      "prot": fw.prot, "src": "fs_forward"})
    u = pd.concat([a, b[~b.key.isin(set(a.key))]], ignore_index=True)
    # fs_forward has no ticker; dedupe within itself and keep separate from ticker-keyed sources only if not overlapping by date+game? Keep, but flag.
    c = c.drop_duplicates("key")
    u["p_model"] = u.cal_p.where(u.cal_p.notna(), u.model_p)
    c["p_model"] = c.model_p
    info = {"legs_all": i1, "combo": i2, "fs_forward": i3, "union_ticker_rows": int(len(u)),
            "union_by_src": u.src.value_counts().to_dict(), "fs_forward_rows": int(len(c)),
            "note": "fs_forward NBA (Dec 1-16) overlaps legs_all/combo in time but has no ticker; kept as a separate evaluation set to avoid double counting."}
    return u, c, info


def seg_mask(df, segment):
    ask = df.ask.to_numpy(float)
    if segment == "prot_floor_yes":
        prot = df.prot.to_numpy(bool)
        floor = (df.side.to_numpy() == "YES") & ((df.p_model.to_numpy(float) >= 0.80) | (ask >= 0.80))
        return (prot & (df.side.to_numpy() == "YES")) | (~prot & floor)
    if segment == "ask_band_090_095":
        return (ask >= 0.80) & (ask < 1.0)
    return np.ones(len(df), bool)


POCKET = {
    "prot_floor_yes": (0.90, 0.95),
    "ask_band_090_095": (0.90, 0.95),
}
WINDOWS = {"pocket_0.90_0.95": (0.90, 0.95), "wide_0.88_0.96": (0.88, 0.96)}


def fit_pocket_stats(train, segment):
    """Empirical hit rates used as shrinkage targets, estimated on training dates only."""
    st = {}
    ask = train.ask.to_numpy(float); y = train.y.to_numpy(float)
    for wname, (lo, hi) in WINDOWS.items():
        m = (ask >= lo) & (ask < hi)
        st[wname] = {"n": int(m.sum()), "hit": float(y[m].mean()) if m.sum() else float("nan"),
                     "ask": float(ask[m].mean()) if m.sum() else float("nan")}
    m = (ask >= 0.80)
    st["base_ge_080"] = {"n": int(m.sum()), "hit": float(y[m].mean()) if m.sum() else float(y.mean())}
    # ask-band empirical curve (0.02 bins) for piecewise mapping
    bins = np.round(np.arange(0.50, 1.001, 0.02), 2)
    idx = np.clip(np.searchsorted(bins, ask, side="right") - 1, 0, len(bins) - 2)
    curve = {}
    for b in range(len(bins) - 1):
        mm = idx == b
        if mm.sum() >= 20:
            curve[b] = float(y[mm].mean())
    st["curve"] = curve; st["bins"] = bins.tolist()
    # beta calibration on training rows
    try:
        from sklearn.linear_model import LogisticRegression
        X = np.column_stack([np.log(clip(ask)), -np.log(1 - clip(ask))])
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(X, y.astype(int))
        st["beta"] = [float(lr.coef_[0][0]), float(lr.coef_[0][1]), float(lr.intercept_[0])]
    except Exception:
        st["beta"] = None
    return st


def apply_candidate(df, cand, st, segment):
    """Return (adjusted probability, keep mask). Shrinkage acts on the ASK (the pocket is ask overconfidence)."""
    ask = df.ask.to_numpy(float)
    p = ask.copy()
    keep = np.ones(len(df), bool)
    kind = cand["kind"]
    if kind == "identity":
        return p, keep
    if kind == "global_alpha":
        tgt = st["base_ge_080"]["hit"]
        return (1 - cand["alpha"]) * ask + cand["alpha"] * tgt, keep
    if kind == "global_logit_temp":
        return expit(logit(ask) / cand["T"]), keep
    if kind == "beta":
        if st["beta"] is None:
            return p, keep
        a, b, c0 = st["beta"]
        return expit(a * np.log(clip(ask)) - b * np.log(1 - clip(ask)) + c0), keep
    if kind == "ask_cap":
        keep &= ask < cand["cap"]
        return p, keep
    lo, hi = WINDOWS[cand["window"]]
    inw = (ask >= lo) & (ask < hi)
    if kind == "piece_alpha_ask":
        # shrink ask toward the training empirical hit rate of the window
        tgt = st[cand["window"]]["hit"]
        p[inw] = (1 - cand["alpha"]) * ask[inw] + cand["alpha"] * tgt
        return p, keep
    if kind == "piece_shift":
        p[inw] = np.clip(ask[inw] - cand["delta"], EPS, 1 - EPS)
        return p, keep
    if kind == "piece_curve":
        bins = np.asarray(st["bins"])
        idx = np.clip(np.searchsorted(bins, ask, side="right") - 1, 0, len(bins) - 2)
        for i in np.where(inw)[0]:
            if idx[i] in st["curve"]:
                p[i] = st["curve"][idx[i]]
        return p, keep
    if kind == "piece_model_blend":
        pm = df.p_model.to_numpy(float)
        ok = inw & np.isfinite(pm)
        p[ok] = (1 - cand["w"]) * ask[ok] + cand["w"] * pm[ok]
        return p, keep
    if kind == "exclude":
        keep &= ~inw
        return p, keep
    raise ValueError(kind)


def candidates_for(segment):
    c = [{"name": "identity_ask", "kind": "identity"}]
    for a in (0.1, 0.2, 0.3, 0.5):
        c.append({"name": f"global_alpha_{a:.1f}", "kind": "global_alpha", "alpha": a})
    for T in (1.05, 1.10, 1.20):
        c.append({"name": f"global_logit_temp_{T:.2f}", "kind": "global_logit_temp", "T": T})
    c.append({"name": "beta_calibration", "kind": "beta"})
    for w in WINDOWS:
        for a in (0.25, 0.5, 0.75, 1.0):
            c.append({"name": f"piece_{w}_alpha_{a:.2f}", "kind": "piece_alpha_ask", "window": w, "alpha": a})
        for dl in (0.01, 0.02, 0.03, 0.05):
            c.append({"name": f"piece_{w}_shift_{dl:.2f}", "kind": "piece_shift", "window": w, "delta": dl})
        c.append({"name": f"piece_{w}_empirical_curve", "kind": "piece_curve", "window": w})
        for ww in (0.25, 0.5):
            c.append({"name": f"piece_{w}_model_blend_{ww:.2f}", "kind": "piece_model_blend", "window": w, "w": ww})
        c.append({"name": f"exclude_{w}", "kind": "exclude", "window": w})
    for cap in (0.90, 0.92, 0.95):
        c.append({"name": f"ask_cap_{cap:.2f}", "kind": "ask_cap", "cap": cap})
    return c


def walk_forward_adjust(df, segment, min_train_dates=4):
    """Expanding date walk-forward: for each evaluation date, fit targets on strictly earlier dates."""
    df = df.sort_values("date").reset_index(drop=True)
    dates = sorted(df.date.unique())
    cands = candidates_for(segment)
    adj = {c["name"]: np.full(len(df), np.nan) for c in cands}
    keep = {c["name"]: np.zeros(len(df), bool) for c in cands}
    eval_mask = np.zeros(len(df), bool)
    fits = []
    for i, dt in enumerate(dates):
        if i < min_train_dates:
            continue
        tr = df[df.date < dt]
        te_idx = np.where(df.date.to_numpy() == dt)[0]
        st = fit_pocket_stats(tr, segment)
        fits.append({"eval_date": dt, "n_train": int(len(tr)), "pocket": st["pocket_0.90_0.95"], "wide": st["wide_0.88_0.96"]})
        te = df.iloc[te_idx]
        for c in cands:
            p, k = apply_candidate(te, c, st, segment)
            adj[c["name"]][te_idx] = p
            keep[c["name"]][te_idx] = k
        eval_mask[te_idx] = True
    return df, cands, adj, keep, eval_mask, fits


def leg_eval(df, p_adj, keep, eval_mask, subset):
    m = eval_mask & subset
    y = df.y.to_numpy(float); ask = df.ask.to_numpy(float)
    g = df.game.to_numpy(); d = df.date.to_numpy()
    base_m = m
    kept = m & keep
    out = {"n_eval": int(base_m.sum()), "n_kept": int(kept.sum()), "n_excluded": int((base_m & ~keep).sum())}
    if kept.sum() < 5:
        return out
    # scoring: excluded legs contribute nothing; for exclusion rules compare on kept legs AND report excluded-leg realized gap
    yk, pk, ak = y[kept], p_adj[kept], ask[kept]
    out.update({"hit_kept": float(yk.mean()), "mean_adj_p_kept": float(pk.mean()), "mean_ask_kept": float(ak.mean()),
                "brier_adj": brier(yk, pk), "brier_ask": brier(yk, ak), "logloss_adj": logloss(yk, pk), "logloss_ask": logloss(yk, ak),
                "calib_gap_hit_minus_adj": float(yk.mean() - pk.mean()), "calib_gap_hit_minus_ask": float(yk.mean() - ak.mean())})
    db = (pk - yk) ** 2 - (ak - yk) ** 2
    dl = -(yk * np.log(clip(pk)) + (1 - yk) * np.log(1 - clip(pk))) + (yk * np.log(clip(ak)) + (1 - yk) * np.log(1 - clip(ak)))
    out.update(mean_stats(db, g[kept], d[kept], prefix="brier_diff_"))
    out.update(mean_stats(dl, g[kept], d[kept], prefix="logloss_diff_"))
    out.update(mean_stats(yk - ak, g[kept], d[kept], prefix="gap_hit_minus_ask_"))
    # leg buying economics on kept legs
    cost = ak + fee(ak)
    out.update(ratio_stats(yk - cost, cost, g[kept], d[kept], prefix="kept_buy_"))
    ex = base_m & ~keep
    if ex.sum():
        out.update({"excluded_hit": float(y[ex].mean()), "excluded_mean_ask": float(ask[ex].mean())})
        ce = ask[ex] + fee(ask[ex])
        out.update(ratio_stats(y[ex] - ce, ce, g[ex], d[ex], prefix="excluded_buy_"))
    return out


def parlay_eval(df, p_adj, keep, eval_mask, ks=(10, 15, 20, 25, 30), n_sims=4000, rfq=None, seed=SEED):
    """Empirical slate resampling: for each evaluation date, draw k kept legs from that date's candidate pool with at most
    one leg per game; settle with realized outcomes; compare joint probability under adjusted p vs raw ask."""
    rng = np.random.default_rng(seed)
    y = df.y.to_numpy(float); ask = df.ask.to_numpy(float); dates = df.date.to_numpy(); games = df.game.astype(str).to_numpy()
    res = []
    ev_dates = sorted(set(dates[eval_mask]))
    # Two sampling modes: one leg per game (independent-game parlays) and leg-level sampling that allows several legs
    # from the same game, matching real Kalshi combos (83% of real combo tickets have >1 leg per game).
    for mode in ("one_per_game", "multi_leg_per_game"):
      for k in ks:
        recs = []
        for dt in ev_dates:
            idx = np.where(eval_mask & keep & (dates == dt))[0]
            if len(idx) < k:
                continue
            by_g = {}
            for i in idx:
                by_g.setdefault(games[i], []).append(i)
            glist = list(by_g.keys())
            if mode == "one_per_game" and len(glist) < k:
                continue
            n_draw = max(1, n_sims // max(1, len(ev_dates)))
            for _ in range(n_draw):
                if mode == "one_per_game":
                    gs = rng.choice(len(glist), size=k, replace=False)
                    pick = [by_g[glist[j]][rng.integers(0, len(by_g[glist[j]]))] for j in gs]
                else:
                    pick = rng.choice(idx, size=k, replace=False)
                pick = np.asarray(pick)
                won = float(np.all(y[pick] == 1))
                pj_adj = float(np.prod(clip(p_adj[pick])))
                pj_ask = float(np.prod(clip(ask[pick])))
                posted = float(np.prod(1.0 / clip(ask[pick])))
                lpg = k / max(1, len(set(games[pick])))
                recs.append((dt, won, pj_adj, pj_ask, posted, float(np.mean((ask[pick] >= 0.90) & (ask[pick] < 0.95))), lpg))
        if not recs:
            res.append({"mode": mode, "k": k, "n_parlays": 0})
            continue
        R = pd.DataFrame(recs, columns=["date", "won", "pj_adj", "pj_ask", "posted", "pocket_share", "legs_per_game"])
        _, tab, slope, intercept, _ = rfq
        tier_h, fit_h = haircut_for(R.posted.to_numpy(), tab, slope, intercept)
        # parlay cost: $1 buys 1/posted payout units; realized return multiple = won * posted * haircut
        row = {"mode": mode, "k": k, "n_parlays": int(len(R)), "mean_legs_per_game": float(R.legs_per_game.mean()), "n_dates": int(R.date.nunique()), "joint_hit_rate": float(R.won.mean()),
               "mean_pred_joint_adj": float(R.pj_adj.mean()), "mean_pred_joint_ask": float(R.pj_ask.mean()),
               "realized_over_pred_adj": float(R.won.mean() / R.pj_adj.mean()) if R.pj_adj.mean() > 0 else float("nan"),
               "realized_over_pred_ask": float(R.won.mean() / R.pj_ask.mean()) if R.pj_ask.mean() > 0 else float("nan"),
               "joint_brier_adj": float(np.mean((R.pj_adj - R.won) ** 2)), "joint_brier_ask": float(np.mean((R.pj_ask - R.won) ** 2)),
               "joint_logloss_adj": logloss(R.won, R.pj_adj), "joint_logloss_ask": logloss(R.won, R.pj_ask),
               "mean_posted_mult": float(R.posted.mean()), "median_posted_mult": float(R.posted.median()),
               "mean_pocket_share": float(R.pocket_share.mean()),
               "ev_no_haircut": float(np.mean(R.won * R.posted) - 1),
               "ev_tier_haircut": float(np.mean(R.won * R.posted * tier_h) - 1),
               "ev_fit_haircut": float(np.mean(R.won * R.posted * fit_h) - 1),
               "mean_tier_haircut": float(np.mean(tier_h))}
        # date-cluster bootstrap CI for joint hit and EV
        dts = R.date.to_numpy()
        for col, vals in (("joint_hit_rate", R.won.to_numpy()), ("ev_tier_haircut", (R.won * R.posted * tier_h - 1).to_numpy()),
                          ("joint_brier_diff_adj_minus_ask", ((R.pj_adj - R.won) ** 2 - (R.pj_ask - R.won) ** 2).to_numpy())):
            s = mean_stats(vals, dts, dts)
            row[col + "_t_date"] = s.get("t_game")
            row[col + "_ci_lo"] = s.get("ci_lo"); row[col + "_ci_hi"] = s.get("ci_hi")
            if col == "joint_brier_diff_adj_minus_ask":
                row[col] = float(np.mean(vals)); row[col + "_p_date"] = s.get("p_game")
        res.append(row)
    return res


def job_track2(segment, dataset, shard, do_parlay=True):
    u, c, info = nba_real_union()
    df = u if dataset == "union" else c
    sm = seg_mask(df, segment)
    df = df[sm & df.ask.notna() & df.y.isin([0, 1])].copy()
    df, cands, adj, keep, eval_mask, fits = walk_forward_adjust(df, segment)
    rfq = rfq_curve()
    ask = df.ask.to_numpy(float)
    pocket = (ask >= 0.90) & (ask < 0.95)
    rows, parlays = [], []
    subsets = {"segment_all": np.ones(len(df), bool), "pocket_0.90_0.95": pocket}
    for cd in cands:
        for sname, sub in subsets.items():
            r = {"track": "T2_shrinkage", "sport": "NBA", "segment": segment, "dataset": dataset, "candidate": cd["name"],
                 "kind": cd["kind"], "eval_subset": sname, "shard": shard, "real_kalshi_ask": True}
            r.update(leg_eval(df, adj[cd["name"]], keep[cd["name"]], eval_mask, sub))
            rows.append(r)
        if do_parlay:
            for pr in parlay_eval(df, adj[cd["name"]], keep[cd["name"]], eval_mask, rfq=rfq):
                pr.update({"track": "T2_parlay", "sport": "NBA", "segment": segment, "dataset": dataset, "candidate": cd["name"], "shard": shard})
                parlays.append(pr)
    # descriptive pocket calibration on evaluation dates
    desc = {}
    m = eval_mask & pocket
    if m.sum():
        desc = mean_stats(df.y.to_numpy(float)[m] - ask[m], df.game.to_numpy()[m], df.date.to_numpy()[m], prefix="pocket_")
        desc["pocket_hit"] = float(df.y.to_numpy(float)[m].mean()); desc["pocket_mean_ask"] = float(ask[m].mean())
    m2 = eval_mask
    desc_all = mean_stats(df.y.to_numpy(float)[m2] - ask[m2], df.game.to_numpy()[m2], df.date.to_numpy()[m2], prefix="segment_") if m2.sum() else {}
    _, tab, slope, intercept, med = rfq
    return {"rows": rows, "parlays": parlays, "fits": fits, "info": info, "pocket_desc": desc, "segment_desc": desc_all,
            "n_segment": int(len(df)), "dates": [df.date.min(), df.date.max()] if len(df) else None,
            "eval_dates": sorted(set(df.date.to_numpy()[eval_mask])),
            "rfq": {"tiers": tab.to_dict(orient="records"), "slope": slope, "intercept": intercept, "median_ratio": med},
            "holdout_rows": holdout_check(df.date)}


# ---------------------------------------------------------------- dispatch
SHARDS = (
    [("proxy", "NBA"), ("proxy", "NFL"), ("audit", "NFL")]
    + [("real", "NBA", "legs_all"), ("real", "NBA", "combo"), ("real", "NBA", "forward"), ("real", "NFL", "legs_all"), ("real", "NFL", "combo")]
    + [("t2", seg, ds) for seg in ("prot_floor_yes", "ask_band_090_095") for ds in ("union", "fs_forward")]
)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    a = ap.parse_args()
    spec = SHARDS[a.shard]
    if spec[0] == "proxy":
        res = job_proxy(spec[1], a.shard)
    elif spec[0] == "audit":
        res = job_nfl_tail_audit(a.shard)
    elif spec[0] == "real":
        res = job_real(spec[1], spec[2], a.shard)
    else:
        res = job_track2(spec[1], spec[2], a.shard)
    res["shard"] = a.shard
    res["spec"] = list(spec)
    res["seconds"] = round(time.time() - T0, 1)
    rows = res.pop("rows", [])
    parlays = res.pop("parlays", [])
    pd.DataFrame(rows).to_csv(OUT / "rows.csv", index=False)
    if parlays:
        pd.DataFrame(parlays).to_csv(OUT / "parlays.csv", index=False)
    if res.get("scores"):
        pd.DataFrame(res.pop("scores")).to_csv(OUT / "scores.csv", index=False)
    (OUT / "result.json").write_text(json.dumps(clean(res), indent=1, default=str))
    print(json.dumps({"shard": a.shard, "spec": spec, "n_rows": len(rows), "n_parlays": len(parlays),
                      "holdout_rows": res.get("holdout_rows"), "seconds": res["seconds"]}, default=str))


if __name__ == "__main__":
    main()
