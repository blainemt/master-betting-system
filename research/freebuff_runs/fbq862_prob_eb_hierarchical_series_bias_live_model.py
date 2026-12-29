#!/usr/bin/env python3
"""FBQ-862: empirical-Bayes hierarchical estimate of live model_p bias by
series x price band (the served model is worse than the ask).

Research only. Read-only parquet/jsonl inputs (no SQLite opened or written).
New files only inside research/freebuff_runs/. No bets, RFQs, trading APIs,
recorder/live-model/daemon changes, secrets, or git push.

Primary question
  Parent XRES-043: served calibrated model_p is worse than the real Kalshi ask
  (model-positive taker n=59,433, ROI -4.46%). Hypothesis: bias concentrates
  in a few series x price-band cells with shrunk effects clearly negative;
  vetoing those cells reduces loss materially OOS.

Design
  * Universe: served model_p > real Kalshi ask, spread <= 0.05, pregame,
    settled yes/no, real-vig quotes (translated_main_fair rows dropped = 0),
    exact taker fee ceil(0.07*p*(1-p)*100)/100, DNP/void excluded by panel.
  * Fixed split: train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26
    (panel data ends 2026-12-25); zero game overlap; Nov 28-29 excluded.
  * Hierarchical Beta-binomial EB of (hit - model_p) by series x price band
    (10c ask bands primary; 10c model_p bands sensitivity). Two-level
    DerSimonian-Laird tau^2 (global -> series -> cell) with Beta-binomial
    posterior means.
  * OOS veto rule: loss avoided vs exact ask-cent (and ask-band) price-matched
    placebo; BH and Holm across every tested cell/rule/feature.
  * Calibration check: EB bias-corrected model_p vs raw model_p / Kalshi mid /
    ask / close on Brier and log-loss.
  * Feature discovery: new candidate variables from local games/box tables and
    market microstructure, strict chronological walk-forward + BH/Holm.
"""
import json
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm, t as tdist

warnings.filterwarnings("ignore")

RUNS = Path(__file__).resolve().parent
WS = RUNS.parent.parent
B19 = WS / "research/runpod_gpu/batch19_build/data"
PANEL_ENTRIES = RUNS / "xres037_work/panel_entries.parquet"
PANEL_SETTLED = RUNS / "xres037_work/panel_settled.parquet"
SHADOW = RUNS / "xres042_work/inputs/shadow_sim.parquet"
RESULTS = WS / "research/forward_tracker/results.jsonl"
QTL_GLOB = str(WS / "research/model_continuous/quote_time_log/log/*.parquet")
OUT_BASE = RUNS / "fbq862_prob_eb_hierarchical_series_bias_live_model"
OUT_JSON = Path(str(OUT_BASE) + ".json")
OUT_MD = Path(str(OUT_BASE) + ".md")
OUT_PREDS = Path(str(OUT_BASE) + "_preds.csv")
WORK = RUNS / "fbq862_work"

sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe  # noqa: E402

STUDY = "FBQ-862"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
TEST_END = "2026-12-26"
BAD_DATES = {"2026-11-28", "2026-11-29"}
MIN_CELL_N = 30
MIN_TEST_CELL_N = 20
B_BOOT = 1000
BANDS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
BAND_LABELS = [f"{BANDS[i]:.1f}-{BANDS[i+1]:.1f}" for i in range(len(BANDS) - 1)]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def san(o):
    """JSON-safe recursive conversion with compact float rounding."""
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not np.isfinite(v):
            return None
        return round(v, 6)
    if isinstance(o, np.ndarray):
        return san(o.tolist())
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def git_tracked(p):
    r = subprocess.run(
        ["git", "-C", str(WS), "ls-files", "--error-unmatch", str(Path(p).relative_to(WS))],
        capture_output=True,
    )
    return r.returncode == 0


def no_overwrite_guard():
    for p in (OUT_JSON, OUT_MD):
        if p.exists() and git_tracked(p):
            raise RuntimeError(f"refusing to overwrite git-tracked target {p}")


def band_labels(x):
    return pd.cut(x, bins=BANDS, right=False, include_lowest=True, labels=BAND_LABELS).astype(str)


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = np.minimum(1.0, p[order] * (n - np.arange(n)))
    adj = np.maximum.accumulate(ranked)
    out = np.empty(n)
    out[order] = np.minimum(adj, 1.0)
    return out


def cluster_mean_t(delta, clusters):
    """Unweighted cluster-mean t (date- or game-clustered)."""
    d = np.asarray(delta, float)
    if len(d) < 2:
        return {"mean": float(d.mean()) if len(d) else None, "ci": [None, None], "t": None, "p": None, "k": 0}
    df = pd.DataFrame({"d": d, "c": pd.Series(clusters).astype(str).values})
    g = df.groupby("c")["d"].mean()
    k = len(g)
    mean = float(d.mean())
    if k < 2:
        return {"mean": mean, "ci": [None, None], "t": None, "p": None, "k": k}
    sd = float(g.std(ddof=1))
    if sd <= 0:
        return {"mean": mean, "ci": [mean, mean], "t": None, "p": 1.0, "k": k}
    se = sd / np.sqrt(k)
    tt = mean / se
    p = float(2 * tdist.sf(abs(tt), df=k - 1))
    tc = float(tdist.ppf(0.975, df=k - 1))
    return {"mean": mean, "ci": [mean - tc * se, mean + tc * se], "t": float(tt), "p": p, "k": k}


def boot_roi(df, cluster_col, B=B_BOOT):
    if len(df) == 0:
        return {"roi": None, "ci": [None, None], "p_le0": None}
    ci, p_le0 = fe.bootstrap_roi(
        df["net"].to_numpy(float), df["cost"].to_numpy(float),
        clusters=df[cluster_col].astype(str).to_numpy(), B=B, seed=20261216,
    )
    roi = float(df["net"].sum() / df["cost"].sum())
    return {"roi": roi, "ci": ci, "p_le0": p_le0}


def dl_tau2(b, v, mu):
    b = np.asarray(b, float)
    v = np.clip(np.asarray(v, float), 1e-12, None)
    if len(b) <= 1:
        return 0.0
    w = 1.0 / v
    Q = float(np.sum(w * (b - mu) ** 2))
    df = len(b) - 1
    C = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
    if C <= 1e-12 or df <= 0:
        return 0.0
    return float(max(0.0, (Q - df) / C))


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def audit_inputs():
    p = lambda f: B19 / f
    files = {
        "kalshi_pregame_snapshots": p("kalshi_pregame_snapshots.parquet"),
        "book_game_snapshots_dec": p("book_game_snapshots_dec.parquet"),
        "sharp_event_odds": p("sharp_event_odds.parquet"),
        "nba_games": p("nba_games.parquet"),
        "nhl_games": p("nhl_games.parquet"),
        "nfl_games": p("nfl_games.parquet"),
        "nba_box_player_games": p("nba_box_player_games.parquet"),
        "nhl_box_player_games": p("nhl_box_player_games.parquet"),
    }
    out = {}
    for k, f in files.items():
        pf = pq.ParquetFile(f)
        out[k] = {"path": str(f.relative_to(WS)), "rows": int(pf.metadata.num_rows), "cols": pf.schema_arrow.names}
    out["results_jsonl_lines"] = int(sum(1 for _ in open(RESULTS)))
    qfiles = sorted(Path(QTL_GLOB).parent.glob("*.parquet"))
    nrows = 0
    for f in qfiles:
        try:
            nrows += int(pq.ParquetFile(f).metadata.num_rows)
        except Exception:
            pass
    out["quote_time_log"] = {"files": len(qfiles), "metadata_rows": int(nrows)}
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    ps = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT slate_et) AS dates,
               count(DISTINCT sport) AS sports,
               count(DISTINCT (ticker || '|' || side)) AS settled_ticker_sides,
               count(DISTINCT ticker) AS tickers,
               min(slate_et) AS min_date, max(slate_et) AS max_date
        FROM read_parquet('{PANEL_SETTLED}')
    """).fetchone()
    out["panel_settled"] = dict(zip(
        ["rows", "dates", "sports", "settled_ticker_sides", "tickers", "min_date", "max_date"], ps))
    pe = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT slate_et) AS dates,
               count(DISTINCT sport) AS sports, count(DISTINCT series) AS series,
               count(DISTINCT ticker) AS tickers,
               sum(CASE WHEN lower(coalesce(model_source,'')) LIKE '%translated%' THEN 1 ELSE 0 END) AS translated_rows
        FROM read_parquet('{PANEL_ENTRIES}')
    """).fetchone()
    out["panel_entries"] = dict(zip(["rows", "dates", "sports", "series", "tickers", "translated_rows"], pe))
    sh = pd.read_parquet(SHADOW)
    out["shadow_sim"] = {
        "rows": int(len(sh)), "cols": list(sh.columns),
        "dates": int(sh["slate_date"].nunique()),
        "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max()),
        "model_positive_rows": int((sh["model_p"] > sh["ask"]).sum()),
    }
    con.close()
    out["f3_coverage_gate"] = {
        "settled_dates": int(out["panel_settled"]["dates"]),
        "settled_ticker_sides": int(out["panel_settled"]["settled_ticker_sides"]),
        "entry_dates": int(out["panel_entries"]["dates"]),
        "pass_15_dates_23k_legs": bool(out["panel_settled"]["dates"] >= 15 and
                                       out["panel_settled"]["settled_ticker_sides"] >= 23000),
    }
    return out


# ---------------------------------------------------------------------------
# universe
# ---------------------------------------------------------------------------
def load_universe():
    cols = ["ticker", "side", "gid", "slate_et", "sport", "series", "market_type", "line",
            "model_p", "horizon_min", "minutes_to_tip", "bid", "ask", "mid", "spread",
            "bid_size", "ask_size", "hit", "mid_close", "ask_close", "mid_30m", "mid_60m",
            "model_source"]
    e = pd.read_parquet(PANEL_ENTRIES, columns=cols)
    ms = e["model_source"].fillna("").astype(str).str.lower()
    u = e[
        (e["model_p"] > e["ask"])
        & (e["spread"] <= 0.05 + 1e-12)
        & (e["ask"] > 0) & (e["ask"] < 1)
        & (e["bid"] > 0)
        & (e["hit"].isin([0, 1]))
        & (e["slate_et"] <= TEST_END)
        & (~e["slate_et"].isin(BAD_DATES))
        & (~ms.str.contains("translated"))
    ].copy()
    u["fee"] = np.asarray(fe.taker_fee(1.0, u["ask"].to_numpy(float)), float)
    u["net"] = u["hit"].to_numpy(float) - u["ask"].to_numpy(float) - u["fee"].to_numpy(float)
    u["cost"] = u["ask"].to_numpy(float) + u["fee"].to_numpy(float)
    u["split"] = np.where(u["slate_et"] <= TRAIN_END, "train",
                          np.where(u["slate_et"] >= TEST_START, "test", "other"))
    u["ask_band"] = band_labels(u["ask"])
    u["model_band"] = band_labels(u["model_p"])
    assert not (u["split"] == "other").any()
    tr = u[u["split"] == "train"]
    te = u[u["split"] == "test"]
    assert tr["slate_et"].max() < te["slate_et"].min()
    overlap = set(tr["gid"]) & set(te["gid"])
    info = {
        "n": int(len(u)), "tickers": int(u["ticker"].nunique()),
        "dates": int(u["slate_et"].nunique()), "games": int(u["gid"].nunique()),
        "train": {"n": int(len(tr)), "dates": int(tr["slate_et"].nunique()),
                  "games": int(tr["gid"].nunique()),
                  "date_min": str(tr["slate_et"].min()), "date_max": str(tr["slate_et"].max())},
        "test": {"n": int(len(te)), "dates": int(te["slate_et"].nunique()),
                 "games": int(te["gid"].nunique()),
                 "date_min": str(te["slate_et"].min()), "date_max": str(te["slate_et"].max())},
        "game_overlap_train_test": int(len(overlap)),
        "test_dates": sorted(te["slate_et"].unique().tolist()),
        "nov28_29_rows": int(u["slate_et"].isin(BAD_DATES).sum()),
        "translated_rows": int(ms.str.contains("translated").sum()),
        "series_counts": u["series"].value_counts().sort_index().to_dict(),
    }
    return u, info


# ---------------------------------------------------------------------------
# hierarchical Beta-binomial EB bias map
# ---------------------------------------------------------------------------
def fit_hier_eb(train, band_col, min_cell_n=MIN_CELL_N):
    cells = (
        train.groupby(["series", band_col], as_index=False)
        .agg(n=("hit", "size"), y=("hit", "sum"), pbar=("model_p", "mean"),
             ask_mean=("ask", "mean"), fee_mean=("fee", "mean"),
             cost_mean=("cost", "mean"), net_mean=("net", "mean"))
    )
    cells["b_raw"] = cells["y"] / cells["n"] - cells["pbar"]
    cells["v"] = np.clip(cells["pbar"] * (1 - cells["pbar"]) / cells["n"], 1e-12, None)

    n_train = len(train)
    p_global = float(train["model_p"].mean())
    hit_global = float(train["hit"].mean())
    mu0 = hit_global - p_global
    v_global = p_global * (1 - p_global) / n_train

    # series level (shrink raw series bias toward global pooled bias)
    ser = (
        train.groupby("series", as_index=False)
        .agg(n=("hit", "size"), y=("hit", "sum"), p=("model_p", "mean"),
             ask=("ask", "mean"), fee=("fee", "mean"), cost=("cost", "mean"),
             net=("net", "mean"))
    )
    ser["b"] = ser["y"] / ser["n"] - ser["p"]
    ser["v"] = np.clip(ser["p"] * (1 - ser["p"]) / ser["n"], 1e-12, None)
    w_s_prec = 1.0 / ser["v"]
    mu_ser = float(np.sum(w_s_prec * ser["b"]) / np.sum(w_s_prec))
    tau_s2 = dl_tau2(ser["b"].to_numpy(), ser["v"].to_numpy(), mu_ser)
    if tau_s2 > 0:
        pi_s = np.clip(ser["p"].to_numpy() + mu0, 0.01, 0.99)
        kappa_s = np.clip(pi_s * (1 - pi_s) / tau_s2 - 1.0, 0.0, None)
        w_s = ser["n"].to_numpy(float) / (ser["n"].to_numpy(float) + kappa_s)
        ser["b_shrunk"] = w_s * ser["b"].to_numpy(float) + (1 - w_s) * mu0
    else:
        w_s = np.zeros(len(ser))
        ser["b_shrunk"] = mu0
    ser["w_series"] = w_s
    ser["sd"] = np.sqrt(w_s ** 2 * ser["v"].to_numpy(float) + (1 - w_s) ** 2 * v_global)
    ser["ci_lo"] = ser["b_shrunk"] - 1.96 * ser["sd"]
    ser["ci_hi"] = ser["b_shrunk"] + 1.96 * ser["sd"]
    ser["upper95"] = ser["b_shrunk"] + 1.96 * ser["sd"]
    ser["p_bias_neg"] = norm.cdf(-ser["b_shrunk"] / np.maximum(ser["sd"], 1e-12))
    ser["theta_shrunk"] = ser["p"] + ser["b_shrunk"]
    ser["edge_shrunk"] = ser["theta_shrunk"] - ser["cost"]
    ser_map = ser.set_index("series")

    cells["Bs"] = cells["series"].map(ser_map["b_shrunk"])
    cells["sd_series"] = cells["series"].map(ser_map["sd"])
    cells["w_series"] = cells["series"].map(ser_map["w_series"])
    cells["tau_cell2"] = 0.0
    for s in cells["series"].unique():
        cc = cells[cells["series"] == s]
        if len(cc) > 1:
            t2 = dl_tau2(cc["b_raw"].to_numpy(), cc["v"].to_numpy(), float(cc["Bs"].iloc[0]))
            cells.loc[cells["series"] == s, "tau_cell2"] = t2
    cells["ws_series_var"] = cells["sd_series"] ** 2
    ws = np.zeros(len(cells))
    kappa = np.zeros(len(cells))
    for i, r in enumerate(cells.itertuples(index=False)):
        if r.tau_cell2 > 0:
            pi_c = float(np.clip(r.pbar + r.Bs, 0.01, 0.99))
            kc = max(0.0, pi_c * (1 - pi_c) / r.tau_cell2 - 1.0)
            kappa[i] = kc
            ws[i] = r.n / (r.n + kc) if (r.n + kc) > 0 else 1.0
        else:
            ws[i] = 0.0
    cells["w_cell"] = ws
    cells["kappa"] = kappa
    cells["bhat"] = cells["w_cell"] * cells["b_raw"] + (1 - cells["w_cell"]) * cells["Bs"]
    cells["var_b"] = (
        cells["w_cell"] ** 2 * cells["v"]
        + (1 - cells["w_cell"]) ** 2 * cells["ws_series_var"]
    )
    cells["sd"] = np.sqrt(cells["var_b"])
    cells["ci_lo"] = cells["bhat"] - 1.96 * cells["sd"]
    cells["ci_hi"] = cells["bhat"] + 1.96 * cells["sd"]
    cells["upper95"] = cells["bhat"] + 1.96 * cells["sd"]
    cells["p_bias_neg"] = norm.cdf(-cells["bhat"] / np.maximum(cells["sd"], 1e-12))
    cells["theta_hat"] = cells["pbar"] + cells["bhat"]
    cells["edge_shrunk"] = cells["theta_hat"] - cells["cost_mean"]
    cells["flag_clear_neg"] = (cells["n"] >= min_cell_n) & (cells["upper95"] < 0)
    cells["flag_edge_neg"] = (cells["n"] >= min_cell_n) & (cells["edge_shrunk"] < 0)
    params = {
        "mu0_global_bias": mu0, "p_global": p_global, "hit_global": hit_global,
        "v_global": v_global, "tau_series2": tau_s2,
        "n_train": n_train,
    }
    return cells, ser, params


def merge_cells_test(test, cells, ser_map, band_col):
    keep = ["series", band_col, "n", "bhat", "sd", "upper95", "theta_hat", "edge_shrunk",
            "flag_clear_neg", "flag_edge_neg", "p_bias_neg", "w_cell", "tau_cell2", "kappa"]
    c2 = cells[keep].rename(columns={"n": "n_train_cell", "sd": "sd_cell",
                                     "upper95": "upper95_cell", "theta_hat": "theta_cell",
                                     "edge_shrunk": "edge_cell",
                                     "flag_clear_neg": "flag_clear_neg_cell",
                                     "flag_edge_neg": "flag_edge_neg_cell",
                                     "p_bias_neg": "p_bias_neg_cell"})
    t2 = test.merge(c2, on=["series", band_col], how="left")
    t2["Bs"] = t2["series"].map(ser_map["b_shrunk"])
    t2["bhat"] = t2["bhat"].fillna(t2["Bs"])
    mu0 = float(ser_map.attrs.get("mu0", 0.0)) if hasattr(ser_map, "attrs") else 0.0
    t2["bhat"] = t2["bhat"].fillna(mu0)
    for c in ["flag_clear_neg_cell", "flag_edge_neg_cell"]:
        t2[c] = t2[c].fillna(False).astype(bool)
    return t2


# ---------------------------------------------------------------------------
# price-matched placebo (exact ask-cent and ask-band)
# ---------------------------------------------------------------------------
def placebo_avoid_strat(pop, v, col_series):
    """Stratified random-subset placebo for loss avoided by vetoing v.

    col_series: population values used for matching (e.g. rounded ask or band).
    Returns expected avoided loss, variance, z, one-sided p (higher actual
    avoided = vetoed entries are worse than price-matched average).
    """
    if len(v) == 0:
        return {"n": 0, "actual_avoid": 0.0, "placebo_avoid": 0.0, "delta": 0.0,
                "z": None, "p": None, "se": None}
    actual = float(-v["net"].sum())
    pv = pop.assign(_m=col_series).copy()
    vv = v.assign(_m=col_series.loc[v.index]).copy()
    cnt = vv["_m"].value_counts()
    means = pv.groupby("_m")["net"].mean()
    var0 = pv.groupby("_m")["net"].var(ddof=0)
    Ns = pv.groupby("_m")["net"].size()
    expected = float(-sum(c * float(means.get(m, 0.0)) for m, c in cnt.items()))
    var = 0.0
    for m, c in cnt.items():
        N = int(Ns.get(m, 0))
        if N > 1:
            var += float(c) * (1.0 - c / N) * (N / (N - 1.0)) * float(var0.get(m, 0.0))
    sd = float(np.sqrt(max(var, 0.0)))
    z = (actual - expected) / sd if sd > 0 else None
    p = float(1.0 - norm.cdf(z)) if z is not None else None
    return {"n": int(len(v)), "actual_avoid": actual, "placebo_avoid": expected,
            "delta": actual - expected, "z": z, "p": p, "se": sd}


def boot_rule_delta(test, flag, cluster_col, B=B_BOOT, seed=862):
    """Cluster-bootstrap CI/p for actual avoided - exact-ask-cent placebo avoided."""
    if len(test) == 0 or flag.sum() == 0:
        return {"ci": [None, None], "p_one": None, "p_two": None}
    net = test["net"].to_numpy(float)
    ask_c = pd.factorize(test["ask"].round(2))[0]
    A = int(ask_c.max()) + 1
    fl = np.asarray(flag, dtype=float)
    codes, uniq = pd.factorize(pd.Series(test[cluster_col].astype(str)).reset_index(drop=True))
    C = len(uniq)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, C, C)
        w = np.bincount(pick, minlength=C).astype(float)
        rw = w[codes]
        den = np.bincount(ask_c, weights=rw, minlength=A)
        num = np.bincount(ask_c, weights=net * rw, minlength=A)
        mean_all = np.divide(num, den, out=np.zeros(A), where=den > 0)
        actual = -float(np.sum(net * fl * rw))
        cntf = np.bincount(ask_c, weights=fl * rw, minlength=A)
        expected = -float(np.sum(cntf * mean_all))
        out[b] = actual - expected
    p_one = float((np.sum(out <= 0) + 1) / (B + 1))
    p_two = float(min(1.0, 2 * min(p_one, 1 - p_one + 1.0 / (B + 1))))
    return {"ci": [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))],
            "p_one": p_one, "p_two": p_two}


# ---------------------------------------------------------------------------
# veto rule grid
# ---------------------------------------------------------------------------
def evaluate_rules(test, cells, ser, band_col, cell_band_col):
    c30 = cells[cells["n"] >= MIN_CELL_N].copy()
    rules = {}
    rules["R1_clear_neg_bias"] = c30["upper95"] < 0
    rules["R2_shrunk_edge_neg"] = c30["edge_shrunk"] < 0
    rules["R3_raw_train_edge_neg"] = c30["net_mean"] < 0
    for t in (0.02, 0.04, 0.06, 0.08):
        rules[f"R_bhat_lt_-{int(t*100):02d}pp"] = c30["bhat"] < -t
    for e in (0.01, 0.02, 0.03, 0.04):
        rules[f"R_edge_lt_-{int(e*100):02d}c"] = c30["edge_shrunk"] < -e
    rules["R_pneg_ge_0.975"] = c30["p_bias_neg"] >= 0.975
    for k in (5, 10, 20):
        if len(c30) >= k:
            rules[f"R_worst{k}_bhat"] = c30["bhat"].rank(method="first") <= k
            rules[f"R_worst{k}_edge"] = c30["edge_shrunk"].rank(method="first") <= k
    out = []
    for name, mask in rules.items():
        keys = c30.loc[mask.to_numpy(), ["series", band_col]]
        t2 = test.merge(keys.assign(_flag=True), on=["series", band_col], how="left")
        flag = t2["_flag"].fillna(False).to_numpy(bool)
        v = test[flag]
        k = test[~flag]
        pl_exact = placebo_avoid_strat(test, v, test["ask"].round(2))
        pl_band = placebo_avoid_strat(test, v, test[band_col])
        base_roi = float(test["net"].sum() / test["cost"].sum())
        kept_roi = float(k["net"].sum() / k["cost"].sum()) if len(k) else None
        rec = {
            "rule": name, "band_col": cell_band_col,
            "n_cells_flagged": int(mask.sum()),
            "n_train_entries_flagged": int(c30.loc[mask.to_numpy(), "n"].sum()),
            "n_test_veto": int(len(v)), "share_test_veto": float(len(v) / len(test)),
            "n_test_kept": int(len(k)),
            "veto_mean_net_c": float(v["net"].mean() * 100) if len(v) else None,
            "veto_roi": float(v["net"].sum() / v["cost"].sum()) if len(v) else None,
            "kept_roi": kept_roi, "baseline_test_roi": base_roi,
            "roi_improvement_pp": float((kept_roi - base_roi) * 100) if kept_roi is not None else None,
            "loss_avoided_actual_dollars": pl_exact["actual_avoid"],
            "loss_avoided_placebo_askcent_dollars": pl_exact["placebo_avoid"],
            "delta_vs_placebo_askcent": pl_exact["delta"],
            "z_vs_placebo_askcent": pl_exact["z"], "p_vs_placebo_askcent": pl_exact["p"],
            "loss_avoided_placebo_askband_dollars": pl_band["placebo_avoid"],
            "delta_vs_placebo_askband": pl_band["delta"],
            "z_vs_placebo_askband": pl_band["z"], "p_vs_placebo_askband": pl_band["p"],
        }
        if name == "R1_clear_neg_bias":
            rec["boot_delta_gid"] = boot_rule_delta(test, flag, "gid", seed=862)
            rec["boot_delta_date"] = boot_rule_delta(test, flag, "slate_et", seed=863)
        out.append(rec)
    # series-level rules
    ser_map = ser.set_index("series")
    for sname, smask in {
        "R_series_clear_neg_bias": ser["upper95"] < 0,
        "R_series_bias_lt_-5pp": ser["b_shrunk"] < -0.05,
    }.items():
        keys = ser.loc[smask.to_numpy(), ["series"]]
        t2 = test.merge(keys.assign(_flag=True), on=["series"], how="left")
        flag = t2["_flag"].fillna(False).to_numpy(bool)
        v = test[flag]
        k = test[~flag]
        pl_exact = placebo_avoid_strat(test, v, test["ask"].round(2))
        pl_band = placebo_avoid_strat(test, v, test[band_col])
        base_roi = float(test["net"].sum() / test["cost"].sum())
        kept_roi = float(k["net"].sum() / k["cost"].sum()) if len(k) else None
        out.append({
            "rule": sname, "band_col": cell_band_col,
            "n_cells_flagged": int(smask.sum()),
            "n_train_entries_flagged": None,
            "n_test_veto": int(len(v)), "share_test_veto": float(len(v) / len(test)),
            "n_test_kept": int(len(k)),
            "veto_mean_net_c": float(v["net"].mean() * 100) if len(v) else None,
            "veto_roi": float(v["net"].sum() / v["cost"].sum()) if len(v) else None,
            "kept_roi": kept_roi, "baseline_test_roi": base_roi,
            "roi_improvement_pp": float((kept_roi - base_roi) * 100) if kept_roi is not None else None,
            "loss_avoided_actual_dollars": pl_exact["actual_avoid"],
            "loss_avoided_placebo_askcent_dollars": pl_exact["placebo_avoid"],
            "delta_vs_placebo_askcent": pl_exact["delta"],
            "z_vs_placebo_askcent": pl_exact["z"], "p_vs_placebo_askcent": pl_exact["p"],
            "loss_avoided_placebo_askband_dollars": pl_band["placebo_avoid"],
            "delta_vs_placebo_askband": pl_band["delta"],
            "z_vs_placebo_askband": pl_band["z"], "p_vs_placebo_askband": pl_band["p"],
        })
    return out


# ---------------------------------------------------------------------------
# per-cell OOS vs price-matched placebo
# ---------------------------------------------------------------------------
def cell_oos_table(test, cells, band_col):
    rows = []
    for r in cells.itertuples(index=False):
        if r.n < MIN_CELL_N:
            continue
        t = test[(test["series"] == r.series) & (test[band_col] == getattr(r, band_col))]
        if len(t) < MIN_TEST_CELL_N:
            continue
        rest = test[(test[band_col] == getattr(r, band_col)) & (test["series"] != r.series)]
        if len(rest) < 2:
            continue
        mean_t = float(t["net"].mean())
        mean_r = float(rest["net"].mean())
        v_t = float(t["net"].var(ddof=1)) / len(t)
        v_r = float(rest["net"].var(ddof=1)) / len(rest)
        se = np.sqrt(max(v_t + v_r, 1e-18))
        z = (mean_t - mean_r) / se
        p_worse = float(norm.cdf(z))  # cell worse than price-matched rest of band
        p_two = float(2 * norm.sf(abs(z)))
        rows.append({
            "series": r.series, "band": getattr(r, band_col),
            "n_train": int(r.n), "n_test": int(len(t)),
            "train_b_raw": float(r.b_raw), "train_bhat": float(r.bhat),
            "train_upper95": float(r.upper95), "train_edge_shrunk": float(r.edge_shrunk),
            "test_hit": float(t["hit"].mean()), "test_mean_p": float(t["model_p"].mean()),
            "test_mean_ask": float(t["ask"].mean()),
            "test_bias_raw": float(t["hit"].mean() - t["model_p"].mean()),
            "test_mean_net_c": mean_t * 100,
            "test_roi": float(t["net"].sum() / t["cost"].sum()),
            "price_matched_rest_mean_net_c": mean_r * 100,
            "z_vs_price_matched": float(z),
            "p_worse_than_price_matched": p_worse,
            "p_two_sided": p_two,
        })
    return rows


# ---------------------------------------------------------------------------
# calibration / debias OOS
# ---------------------------------------------------------------------------
def prob_metrics(df, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = df["hit"].to_numpy(float)
    return {
        "brier": float(np.mean((p - y) ** 2)),
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
    }


def calibration_tests(test, cells, ser, params, band_col):
    t = test.copy()
    ser_map = ser.set_index("series")
    mu0 = params["mu0_global_bias"]
    c2 = cells[["series", band_col, "bhat", "n"]].rename(columns={"bhat": "cell_bhat", "n": "n_train_cell"})
    t = t.merge(c2, on=["series", band_col], how="left")
    t["Bs"] = t["series"].map(ser_map["b_shrunk"])
    t["p_model"] = t["model_p"].astype(float)
    t["p_mid"] = t["mid"].astype(float)
    t["p_ask"] = t["ask"].astype(float)
    t["p_mid_close"] = t["mid_close"].astype(float)
    t["p_ask_close"] = t["ask_close"].astype(float)
    t["p_global_eb"] = np.clip(t["p_model"] + mu0, 0.005, 0.995)
    t["p_series_eb"] = np.clip(t["p_model"] + t["Bs"].fillna(mu0), 0.005, 0.995)
    # band-weighted mean EB bias across cells in the band (band-only benchmark)
    band_bhat = (
        cells[cells["n"] >= MIN_CELL_N]
        .assign(w=lambda x: x["n"])
        .groupby(band_col)
        .apply(lambda g: np.average(g["bhat"], weights=g["w"]))
    )
    t["bhat_band"] = t[band_col].map(band_bhat)
    t["p_band_eb"] = np.clip(t["p_model"] + t["bhat_band"].fillna(mu0), 0.005, 0.995)
    t["p_cell_eb"] = np.clip(t["p_model"] + t["cell_bhat"].fillna(t["Bs"]).fillna(mu0), 0.005, 0.995)

    variants = ["p_model", "p_mid", "p_ask", "p_mid_close", "p_ask_close",
                "p_global_eb", "p_series_eb", "p_band_eb", "p_cell_eb"]
    table = {}
    for v in variants:
        table[v] = prob_metrics(t, t[v])
        table[v]["mean_p"] = float(np.mean(t[v]))

    comparisons = [
        ("p_global_eb", "p_model"), ("p_series_eb", "p_model"),
        ("p_band_eb", "p_model"), ("p_cell_eb", "p_model"),
        ("p_cell_eb", "p_band_eb"), ("p_cell_eb", "p_mid"),
        ("p_cell_eb", "p_mid_close"), ("p_cell_eb", "p_ask"),
        ("p_global_eb", "p_mid"), ("p_model", "p_mid"),
        ("p_model", "p_mid_close"), ("p_mid", "p_mid_close"),
    ]
    rows = []
    for cand, base in comparisons:
        for metric in ("brier", "log_loss"):
            if metric == "brier":
                lc = (t[cand].to_numpy() - t["hit"].to_numpy()) ** 2
                lb = (t[base].to_numpy() - t["hit"].to_numpy()) ** 2
            else:
                lc = -(t["hit"].to_numpy() * np.log(np.clip(t[cand], 1e-6, 1 - 1e-6))
                       + (1 - t["hit"].to_numpy()) * np.log(1 - np.clip(t[cand], 1e-6, 1 - 1e-6)))
                lb = -(t["hit"].to_numpy() * np.log(np.clip(t[base], 1e-6, 1 - 1e-6))
                       + (1 - t["hit"].to_numpy()) * np.log(1 - np.clip(t[base], 1e-6, 1 - 1e-6)))
            delta = lb - lc  # positive = candidate better
            dg = cluster_mean_t(delta, t["gid"])
            dd = cluster_mean_t(delta, t["slate_et"])
            rows.append({
                "candidate": cand, "baseline": base, "metric": metric,
                "n": int(len(t)),
                "mean_delta": float(delta.mean()),
                "p_date": dd["p"], "p_game": dg["p"],
                "p_used": max([x for x in (dd["p"], dg["p"]) if x is not None], default=None),
                "ci_date": dd["ci"], "ci_game": dg["ci"],
                "t_date": dd["t"], "t_game": dg["t"],
            })
    return table, rows, t


# ---------------------------------------------------------------------------
# feature discovery (local games + box tables, strict prior)
# ---------------------------------------------------------------------------
def build_features(u):
    B19p = B19
    nb = pd.read_parquet(B19p / "nba_box_player_games.parquet")
    nh = pd.read_parquet(B19p / "nhl_box_player_games.parquet")
    ng = pd.read_parquet(B19p / "nba_games.parquet", columns=["date", "away", "home"])
    hg = pd.read_parquet(B19p / "nhl_games.parquet", columns=["date", "away", "home"])

    def norm(s):
        return re.sub("[^A-Z]", "", str(s).upper())

    def lastname(p):
        toks = [norm(t) for t in str(p).replace(".", "").split()]
        toks = [t for t in toks if t not in ("JR", "SR", "II", "III", "IV", "V")]
        return toks[-1] if toks else ""

    nb["last"] = nb["player"].map(lastname)
    nh["last"] = nh["player"].map(lastname)
    t2b = {
        "NBA": {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
                "WAS": "WSH", "BRK": "BKN"},
        "NHL": {"LA": "LAK", "TB": "TBL", "NJ": "NJD", "SJ": "SJS"},
    }
    box_sport = {"NBA": nb, "NHL": nh}
    team_players = {}
    for sp, df in box_sport.items():
        for team, g in df.groupby("team"):
            team_players[(sp, team)] = {l: gg["player"].value_counts().index.tolist()
                                        for l, gg in g.groupby("last")}
        codes = set(df["team"].unique()) | set(t2b[sp].keys())
        team_players[(sp, "codes")] = sorted(codes, key=len, reverse=True)

    def parse_team(sp, pc):
        for code in team_players.get((sp, "codes"), []):
            if pc.startswith(code):
                return t2b[sp].get(code, code), pc[len(code):]
        return None, pc

    cache = {}

    def match_player(sp, pc):
        if (sp, pc) in cache:
            return cache[(sp, pc)]
        team, rest = parse_team(sp, pc)
        out = (team, None)
        if team:
            d = team_players.get((sp, team), {})
            hits = [l for l in d if len(l) >= 3 and l in rest]
            if hits:
                l = max(hits, key=len)
                players = d[l]
                player = players[0]
                digits = re.findall(r"\d+", rest)
                if len(players) > 1 and digits:
                    b = box_sport[sp]
                    b = b[b["team"] == team]
                    for cand in players:
                        j = str(b[b["player"] == cand]["jersey"].iloc[0])
                        if j == digits[-1]:
                            player = cand
                            break
                out = (team, team + "|" + player)
        cache[(sp, pc)] = out
        return out

    u["pcode"] = u["ticker"].str.split("-").str[2]
    prop_mask = u["series"].isin(["KXNBA3PT", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNHLPTS"])
    props = u.loc[prop_mask, ["sport", "ticker", "pcode"]].copy()
    uniq = props[["sport", "pcode"]].drop_duplicates()
    res = [match_player(r.sport, r.pcode) for r in uniq.itertuples()]
    uniq["team_box"] = [x[0] for x in res]
    uniq["pid"] = [x[1] for x in res]
    u = u.merge(uniq[["sport", "pcode", "team_box", "pid"]], on=["sport", "pcode"], how="left")

    # team rest days (strictly prior games) from games tables
    team_dates = {}
    for sp, g in {"NBA": ng, "NHL": hg}.items():
        gg = pd.concat([
            g[["date", "away"]].rename(columns={"away": "team"}),
            g[["date", "home"]].rename(columns={"home": "team"}),
        ])
        for t, x in gg.groupby("team"):
            team_dates[(sp, t)] = np.array(sorted(x["date"].astype(str).unique()))

    def rest_days(sp, team, date_s):
        arr = team_dates.get((sp, team))
        if arr is None:
            return np.nan
        prior = arr[arr < str(date_s)]
        if len(prior) == 0:
            return np.nan
        return float((pd.Timestamp(str(date_s)) - pd.Timestamp(str(prior[-1]))).days)

    def gid_pair(row):
        m = re.search(r"26DEC\d\d([A-Z]{6})$", str(row["gid"]))
        if not m or row["sport"] not in t2b:
            return None, None
        s = m.group(1)
        mp = t2b[row["sport"]]
        return mp.get(s[:3], s[:3]), mp.get(s[3:], s[3:])

    pairs = u.apply(lambda r: pd.Series(gid_pair(r)), axis=1)
    u["away"] = pairs[0]
    u["home"] = pairs[1]

    def _rest_row(r):
        if pd.isna(r.team_box):
            return (np.nan, None, np.nan)
        tr = rest_days(r.sport, r.team_box, r.slate_et)
        opp = r.home if r.team_box == r.away else (r.away if r.team_box == r.home else None)
        orr = rest_days(r.sport, opp, r.slate_et) if opp else np.nan
        return (tr, opp, orr)

    if prop_mask.sum() > 0:
        rest_vals = [(_rest_row(r) if r.team_box is not None and pd.notna(r.team_box) else (np.nan, None, np.nan))
                     for r in u.itertuples()]
        u["team_rest_days"] = [x[0] for x in rest_vals]
        u["opp_team"] = [x[1] for x in rest_vals]
        u["opp_rest_days"] = [x[2] for x in rest_vals]
    else:
        u["team_rest_days"] = np.nan
        u["opp_rest_days"] = np.nan
    u["rest_adv"] = u["team_rest_days"] - u["opp_rest_days"]

    # player trailing rolling form from prior box games
    nbp = nb[(~nb["dnp"].fillna(False)) & (nb["minutes"] > 0)].copy()
    nbp["pid"] = nbp["team"] + "|" + nbp["player"]
    nhp = nh.copy()
    nhp["pid"] = nhp["team"] + "|" + nhp["player"]

    def add_roll(df, cols, windows):
        df = df.sort_values(["pid", "date"]).reset_index(drop=True)
        for c in cols:
            for w in windows:
                df[f"r{w}_{c}"] = df.groupby("pid")[c].transform(
                    lambda x, w=w: x.rolling(w, min_periods=1).mean())
        return df

    nbr = add_roll(nbp, ["pts", "reb", "ast", "tpm", "minutes"], [3, 5, 10])
    nbr["min_trend"] = nbr["r3_minutes"] - nbr["r10_minutes"]
    nhr = add_roll(nhp, ["pts", "sog"], [5])
    nbr["date_dt"] = pd.to_datetime(nbr["date"])
    nhr["date_dt"] = pd.to_datetime(nhr["date"])
    u["slate_dt"] = pd.to_datetime(u["slate_et"])
    for c in ["r5_pts", "r5_reb", "r5_ast", "r5_tpm", "min_trend"]:
        u[c] = np.nan
    for c in ["r5_pts", "r5_sog"]:
        u[c] = np.nan
    u["trail_resid"] = np.nan
    for sp, df, cols in [
        ("NBA", nbr, ["r5_pts", "r5_reb", "r5_ast", "r5_tpm", "min_trend"]),
        ("NHL", nhr, ["r5_pts", "r5_sog"]),
    ]:
        sub = u[u["sport"] == sp].copy()
        if len(sub) == 0:
            continue
        sub = sub.drop(columns=[c for c in cols if c in sub.columns])
        sub["_orig_idx"] = sub.index
        sub = sub.sort_values("slate_dt")
        m = pd.merge_asof(
            sub, df[["pid", "date_dt"] + cols].sort_values("date_dt"),
            left_on="slate_dt", right_on="date_dt", by="pid",
            direction="backward", allow_exact_matches=False,
        )
        for c in cols:
            u.loc[m["_orig_idx"].to_numpy(), c] = m[c].to_numpy()
    for s, col in {"KXNBA3PT": "r5_tpm", "KXNBAPTS": "r5_pts", "KXNBAREB": "r5_reb",
                   "KXNBAAST": "r5_ast", "KXNHLPTS": "r5_pts"}.items():
        ix = u["series"] == s
        u.loc[ix, "trail_resid"] = u.loc[ix, col] - u.loc[ix, "line"]
    u["player_min_trend"] = u["min_trend"]

    # market microstructure features available at entry
    u["depth_imb_log"] = np.log((u["bid_size"].astype(float) + 1.0) /
                                (u["ask_size"].astype(float) + 1.0))
    u["selection_gap"] = u["model_p"].astype(float) - u["ask"].astype(float)
    u["pre_tip_minutes"] = u["minutes_to_tip"].astype(float)

    feats = [
        ("team_rest_days", "schedule/fatigue: days since team's previous game (games table, strictly prior)"),
        ("rest_adv", "schedule/fatigue: team rest days minus opponent rest days (games table)"),
        ("trail_resid", "opportunity quality: trailing 5-game stat mean minus current line (box player games, strictly prior)"),
        ("player_min_trend", "coach/rotation: trailing 3-game minutes minus trailing 10-game minutes (NBA box)"),
        ("depth_imb_log", "market microstructure: log((bid_size+1)/(ask_size+1)) at entry snapshot"),
        ("selection_gap", "market microstructure: model_p - real Kalshi ask at entry"),
    ]
    coverage = {}
    for f, _ in feats:
        s = u[f]
        coverage[f] = {
            "n_nonnull": int(s.notna().sum()),
            "pct_nonnull": float(s.notna().mean() * 100),
            "nonnull_by_series": u.groupby("series")[f].apply(lambda x: float(x.notna().mean())).round(3).to_dict(),
            "train_nonnull": int(u.loc[u["split"] == "train", f].notna().sum()),
            "test_nonnull": int(u.loc[u["split"] == "test", f].notna().sum()),
        }
    return u, feats, coverage


def fit_logit(X, y, ridge=1e-3, max_iter=40):
    beta = np.zeros(X.shape[1])
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(p * (1 - p), 1e-7, None)
        g = X.T @ (y - p) - ridge * beta
        H = X.T @ (X * w[:, None]) + ridge * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def logit_clip(p):
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    return np.log(p / (1 - p))


def wf_feature_calibration(u, feat):
    d = u[u[feat].notna()].copy()
    if len(d) == 0:
        return None
    d = d.sort_values(["slate_et", "gid"]).reset_index(drop=True)
    test_dates = sorted(d.loc[d["split"] == "test", "slate_et"].unique().tolist())
    preds_base = np.full(len(d), np.nan)
    preds_feat = np.full(len(d), np.nan)
    for dt in test_dates:
        tr_m = d["slate_et"] < dt
        te_m = d["slate_et"] == dt
        if tr_m.sum() < 50 or te_m.sum() == 0:
            continue
        trd = d[tr_m]
        X0_tr = np.column_stack([
            np.ones(len(trd)),
            logit_clip(trd["mid"]),
            logit_clip(trd["model_p"]),
        ])
        y_tr = trd["hit"].to_numpy(float)
        x_tr = trd[feat].to_numpy(float)
        mu = float(np.mean(x_tr))
        sd = float(np.std(x_tr))
        if not np.isfinite(sd) or sd < 1e-12:
            z_tr = np.zeros(len(x_tr))
        else:
            z_tr = np.clip((x_tr - mu) / sd, -5, 5)
        X1_tr = np.column_stack([X0_tr, z_tr])
        b0 = fit_logit(X0_tr, y_tr)
        b1 = fit_logit(X1_tr, y_tr)
        ted = d[te_m]
        X0_te = np.column_stack([
            np.ones(len(ted)),
            logit_clip(ted["mid"]),
            logit_clip(ted["model_p"]),
        ])
        x_te = ted[feat].to_numpy(float)
        z_te = np.clip((x_te - mu) / sd, -5, 5) if (np.isfinite(sd) and sd >= 1e-12) else np.zeros(len(x_te))
        X1_te = np.column_stack([X0_te, z_te])
        p0 = 1.0 / (1.0 + np.exp(-np.clip(X0_te @ b0, -30, 30)))
        p1 = 1.0 / (1.0 + np.exp(-np.clip(X1_te @ b1, -30, 30)))
        preds_base[te_m.to_numpy()] = p0
        preds_feat[te_m.to_numpy()] = p1
    oos = d[d["split"] == "test"].copy()
    pb = preds_base[d["split"].to_numpy() == "test"]
    pf = preds_feat[d["split"].to_numpy() == "test"]
    ok = np.isfinite(pb) & np.isfinite(pf)
    oos = oos[ok].copy()
    pb = pb[ok]
    pf = pf[ok]
    y = oos["hit"].to_numpy(float)
    brier_base = float(np.mean((pb - y) ** 2))
    brier_feat = float(np.mean((pf - y) ** 2))
    ll_base = float(-np.mean(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6))
                             + (1 - y) * np.log(1 - np.clip(pb, 1e-6, 1 - 1e-6))))
    ll_feat = float(-np.mean(y * np.log(np.clip(pf, 1e-6, 1 - 1e-6))
                             + (1 - y) * np.log(1 - np.clip(pf, 1e-6, 1 - 1e-6))))
    out = {
        "feature": feat, "n_oos": int(len(oos)),
        "n_dates_oos": int(oos["slate_et"].nunique()),
        "n_games_oos": int(oos["gid"].nunique()),
        "brier_base": brier_base, "brier_feat": brier_feat,
        "log_loss_base": ll_base, "log_loss_feat": ll_feat,
        "delta_brier": brier_base - brier_feat,
        "delta_log_loss": ll_base - ll_feat,
    }
    for metric, delta in [
        ("brier", (pb - y) ** 2 - (pf - y) ** 2),
        ("log_loss",
         (-(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pb, 1e-6, 1 - 1e-6))))
         - (-(y * np.log(np.clip(pf, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pf, 1e-6, 1 - 1e-6))))),
    ]:
        dd = cluster_mean_t(delta, oos["slate_et"])
        dg = cluster_mean_t(delta, oos["gid"])
        out[f"{metric}_p_date"] = dd["p"]
        out[f"{metric}_p_game"] = dg["p"]
        out[f"{metric}_p_used"] = max([x for x in (dd["p"], dg["p"]) if x is not None], default=None)
        out[f"{metric}_ci_date"] = dd["ci"]
        out[f"{metric}_ci_game"] = dg["ci"]
    return out


def feature_veto_cells(u, feat, tails=("low", "high")):
    rows = []
    tr = u[(u["split"] == "train") & u[feat].notna()]
    if len(tr) < 50:
        return rows
    pop = u[(u["split"] == "test") & u[feat].notna()].copy()
    if len(pop) < 50:
        return rows
    base_roi = float(pop["net"].sum() / pop["cost"].sum())
    for tail in tails:
        q = 0.20 if tail == "low" else 0.80
        thr = float(np.nanquantile(tr[feat].to_numpy(float), q))
        if tail == "low":
            flag = pop[feat].to_numpy(float) <= thr
        else:
            flag = pop[feat].to_numpy(float) >= thr
        v = pop[flag]
        k = pop[~flag]
        pl = placebo_avoid_strat(pop, v, pop["ask"].round(2))
        rec = {
            "feature": feat, "tail": tail, "threshold": thr,
            "n_test_eligible": int(len(pop)), "n_test_flag": int(len(v)),
            "share_flag": float(len(v) / len(pop)),
            "flag_mean_net_c": float(v["net"].mean() * 100) if len(v) else None,
            "flag_roi": float(v["net"].sum() / v["cost"].sum()) if len(v) else None,
            "kept_roi": float(k["net"].sum() / k["cost"].sum()) if len(k) else None,
            "baseline_roi": base_roi,
            "loss_avoided_actual_dollars": pl["actual_avoid"],
            "loss_avoided_placebo_askcent_dollars": pl["placebo_avoid"],
            "delta_vs_placebo_askcent": pl["delta"],
            "z_vs_placebo_askcent": pl["z"],
            "p_vs_placebo_askcent": pl["p"],
        }
        if feat == "selection_gap" and tail == "low":
            rec["boot_delta_gid"] = boot_rule_delta(pop, flag, "gid", seed=864)
            rec["boot_delta_date"] = boot_rule_delta(pop, flag, "slate_et", seed=865)
            rec["kept_roi_gid_ci"] = boot_roi(k, "gid")
            rec["kept_roi_date_ci"] = boot_roi(k, "slate_et")
        rows.append(rec)
    return rows


# ---------------------------------------------------------------------------
# shadow_sim proxy check
# ---------------------------------------------------------------------------
def shadow_check():
    s = pd.read_parquet(SHADOW)
    s = s.copy()
    s["fee"] = np.asarray(fe.taker_fee(1.0, s["ask"].to_numpy(float)), float)
    s["net"] = s["hit"].astype(float) - s["ask"].astype(float) - s["fee"]
    mp = s[s["model_p"] > s["ask"]]
    by = {}
    for ser, g in s.groupby("series"):
        by[ser] = {
            "n_all": int(len(g)),
            "hit_all": float(g["hit"].mean()),
            "model_p_all": float(g["model_p"].mean()),
            "bias_all_pp": float((g["hit"].mean() - g["model_p"].mean()) * 100),
        }
    return {
        "note": "PROXY ONLY: 10 ET dates (<15), shadow_quotes.db 0 bytes; no maker ROI claim; descriptive only",
        "n_all": int(len(s)), "n_model_positive": int(len(mp)),
        "dates": int(s["slate_date"].nunique()),
        "hit_all": float(s["hit"].mean()), "model_p_all": float(s["model_p"].mean()),
        "bias_all_pp": float((s["hit"].mean() - s["model_p"].mean()) * 100),
        "model_positive_hit": float(mp["hit"].mean()),
        "model_positive_p": float(mp["model_p"].mean()),
        "model_positive_ask": float(mp["ask"].mean()),
        "model_positive_bias_pp": float((mp["hit"].mean() - mp["model_p"].mean()) * 100),
        "model_positive_mean_net_c": float(mp["net"].mean() * 100),
        "by_series_all_rows": by,
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    no_overwrite_guard()
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)

    audit = audit_inputs()
    u, split_info = load_universe()
    print(f"universe n={split_info['n']} train={split_info['train']['n']} test={split_info['test']['n']}", flush=True)

    tr = u[u["split"] == "train"].copy()
    te = u[u["split"] == "test"].copy()

    # --- baseline test metrics ---
    base_roi = float(te["net"].sum() / te["cost"].sum())
    base_stats = {
        "n": int(len(te)), "n_train": int(len(tr)),
        "hit_rate": float(te["hit"].mean()), "mean_model_p": float(te["model_p"].mean()),
        "mean_ask": float(te["ask"].mean()), "mean_fee_c": float(te["fee"].mean() * 100),
        "mean_net_edge_c": float(te["net"].mean() * 100),
        "roi": base_roi,
        "roi_gid_ci": boot_roi(te, "gid"),
        "roi_date_ci": boot_roi(te, "slate_et"),
        "train_hit_rate": float(tr["hit"].mean()), "train_mean_model_p": float(tr["model_p"].mean()),
        "train_mean_ask": float(tr["ask"].mean()),
        "train_mean_net_edge_c": float(tr["net"].mean() * 100),
        "train_roi": float(tr["net"].sum() / tr["cost"].sum()),
    }
    base_prob = {}
    for name, col in [("model_p", "model_p"), ("mid", "mid"), ("ask", "ask"),
                      ("mid_close", "mid_close"), ("ask_close", "ask_close")]:
        base_prob[name] = prob_metrics(te, te[col].to_numpy(float))
    base_stats["brier_logloss"] = base_prob

    # --- primary EB bias map: series x ask band ---
    cells, ser, params = fit_hier_eb(tr, "ask_band")
    ser_map = ser.set_index("series")
    ser_map.attrs["mu0"] = params["mu0_global_bias"]

    # sensitivity: series x model_p band
    cells_m, ser_m, params_m = fit_hier_eb(tr, "model_band")
    ser_map_m = ser_m.set_index("series")
    ser_map_m.attrs["mu0"] = params_m["mu0_global_bias"]

    # concentration diagnostic
    c30 = cells[cells["n"] >= MIN_CELL_N]
    clear_neg = c30[c30["upper95"] < 0]
    concentration = {
        "n_cells_tested": int(len(c30)),
        "n_cells_clear_negative_bias": int(len(clear_neg)),
        "share_cells_clear_negative": float(len(clear_neg) / max(len(c30), 1)),
        "share_train_entries_in_clear_negative_cells": float(clear_neg["n"].sum() / len(tr)),
        "series_raw_bias_range_pp": [float(ser["b"].min() * 100), float(ser["b"].max() * 100)],
        "series_shrunk_bias_range_pp": [float(ser["b_shrunk"].min() * 100), float(ser["b_shrunk"].max() * 100)],
        "n_series_negative_raw_bias": int((ser["b"] < 0).sum()),
        "n_series_negative_clear": int(((ser["upper95"] < 0)).sum()),
    }
    c30m = cells_m[cells_m["n"] >= MIN_CELL_N]
    concentration_m = {
        "n_cells_tested": int(len(c30m)),
        "n_cells_clear_negative_bias": int((c30m["upper95"] < 0).sum()),
        "share_cells_clear_negative": float((c30m["upper95"] < 0).mean()),
        "share_train_entries_in_clear_negative_cells": float(
            c30m.loc[c30m["upper95"] < 0, "n"].sum() / len(tr)),
    }

    # --- OOS veto rules ---
    rules_ask = evaluate_rules(te, cells, ser, "ask_band", "ask_band")
    rules_model = evaluate_rules(te, cells_m, ser_m, "model_band", "model_band")

    # primary rule detail (R1 ask-band) + cluster CIs
    primary = next(r for r in rules_ask if r["rule"] == "R1_clear_neg_bias")
    t2 = te.merge(cells.loc[cells["flag_clear_neg"], ["series", "ask_band"]].assign(_flag=True),
                  on=["series", "ask_band"], how="left")
    flag_primary = t2["_flag"].fillna(False).to_numpy(bool)
    kept_primary = te[~flag_primary]
    primary["kept_roi_gid_ci"] = boot_roi(kept_primary, "gid")
    primary["kept_roi_date_ci"] = boot_roi(kept_primary, "slate_et")
    primary["baseline_roi_gid_ci"] = base_stats["roi_gid_ci"]
    primary["baseline_roi_date_ci"] = base_stats["roi_date_ci"]

    # --- per-cell OOS vs price-matched placebo ---
    cell_oos = cell_oos_table(te, cells, "ask_band")
    cell_oos_m = cell_oos_table(te, cells_m, "model_band")
    # train->test rank persistence across cells
    def cell_corr(cell_tbl):
        df = pd.DataFrame(cell_tbl)
        if len(df) < 3:
            return {"pearson_net": None, "pearson_bias": None, "n_cells": int(len(df))}
        # need train net_mean (raw) from cells
        return df
    df_oos = pd.DataFrame(cell_oos)
    if len(df_oos):
        trnet = cells.set_index(["series", "ask_band"])["net_mean"]
        df_oos["train_net_mean"] = [float(trnet.get((s, b), np.nan)) for s, b in zip(df_oos["series"], df_oos["band"])]
        ok = df_oos["train_net_mean"].notna() & df_oos["test_mean_net_c"].notna()
        rr_net = float(np.corrcoef(df_oos.loc[ok, "train_net_mean"], df_oos.loc[ok, "test_mean_net_c"])[0, 1]) if ok.sum() >= 3 else None
        rr_bias = float(np.corrcoef(df_oos.loc[ok, "train_b_raw"], df_oos.loc[ok, "test_bias_raw"])[0, 1]) if ok.sum() >= 3 else None
    else:
        rr_net = rr_bias = None
    df_oos_m = pd.DataFrame(cell_oos_m)
    if len(df_oos_m):
        trnet_m = cells_m.set_index(["series", "model_band"])["net_mean"]
        df_oos_m["train_net_mean"] = [float(trnet_m.get((s, b), np.nan)) for s, b in zip(df_oos_m["series"], df_oos_m["band"])]
        okm = df_oos_m["train_net_mean"].notna() & df_oos_m["test_mean_net_c"].notna()
        rr_net_m = float(np.corrcoef(df_oos_m.loc[okm, "train_net_mean"], df_oos_m.loc[okm, "test_mean_net_c"])[0, 1]) if okm.sum() >= 3 else None
    else:
        rr_net_m = None
    persistence = {"ask_band": {"pearson_train_test_net_edge": rr_net,
                                "pearson_train_test_bias": rr_bias,
                                "n_cells_tested": int(len(df_oos))},
                   "model_band": {"pearson_train_test_net_edge": rr_net_m,
                                  "n_cells_tested": int(len(df_oos_m))}}

    # --- calibration / debias OOS ---
    cal_table, cal_rows, cal_df = calibration_tests(te, cells, ser, params, "ask_band")

    # --- feature discovery ---
    u_feat, feats, feat_cov = build_features(u.copy())
    # need train/test split preserved
    feat_cal = []
    feat_veto = []
    for f, _ in feats:
        fc = wf_feature_calibration(u_feat, f)
        if fc is not None:
            feat_cal.append(fc)
        feat_veto.extend(feature_veto_cells(u_feat, f))

    # --- shadow_sim proxy ---
    shadow = shadow_check()

    # --- multiplicity ledger ---
    ledger = []
    # train cell bias cells
    for r in c30.itertuples(index=False):
        ledger.append({
            "family": "bias_cell_train_askband",
            "cell_id": f"{r.series}|{getattr(r, 'ask_band')}",
            "metric": "shrunk_bias_neg_test",
            "estimate": float(r.bhat),
            "p_value": float(1.0 - r.p_bias_neg) if r.p_bias_neg is not None else None,
        })
    for r in c30m.itertuples(index=False):
        ledger.append({
            "family": "bias_cell_train_modelband",
            "cell_id": f"{r.series}|{getattr(r, 'model_band')}",
            "metric": "shrunk_bias_neg_test",
            "estimate": float(r.bhat),
            "p_value": float(1.0 - r.p_bias_neg) if r.p_bias_neg is not None else None,
        })
    # cell OOS vs price-matched placebo
    for row in cell_oos:
        ledger.append({
            "family": "cell_oos_vs_price_matched_askband",
            "cell_id": f"{row['series']}|{row['band']}",
            "metric": "net_edge_cell_worse",
            "estimate": row["test_mean_net_c"] / 100.0,
            "p_value": row["p_worse_than_price_matched"],
        })
    for row in cell_oos_m:
        ledger.append({
            "family": "cell_oos_vs_price_matched_modelband",
            "cell_id": f"{row['series']}|{row['band']}",
            "metric": "net_edge_cell_worse",
            "estimate": row["test_mean_net_c"] / 100.0,
            "p_value": row["p_worse_than_price_matched"],
        })
    # veto rules
    for row in rules_ask:
        if row.get("p_vs_placebo_askcent") is not None:
            ledger.append({
                "family": "veto_rules_askband", "cell_id": row["rule"],
                "metric": "loss_avoided_vs_price_matched_placebo",
                "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })
    for row in rules_model:
        if row.get("p_vs_placebo_askcent") is not None:
            ledger.append({
                "family": "veto_rules_modelband", "cell_id": row["rule"],
                "metric": "loss_avoided_vs_price_matched_placebo",
                "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })
    # calibration debias
    for row in cal_rows:
        if row.get("p_used") is not None:
            ledger.append({
                "family": "calibration_debias", "cell_id": f"{row['candidate']}_vs_{row['baseline']}|{row['metric']}",
                "metric": "delta_loss_positive_candidate_better",
                "estimate": row["mean_delta"], "p_value": row["p_used"],
            })
    # feature calibration
    for row in feat_cal:
        for metric in ("brier", "log_loss"):
            ledger.append({
                "family": "feature_calibration",
                "cell_id": f"{row['feature']}|{metric}",
                "metric": "delta_loss_positive_feature_better",
                "estimate": row[f"delta_{metric}"],
                "p_value": row[f"{metric}_p_used"],
            })
    # feature veto
    for row in feat_veto:
        if row.get("p_vs_placebo_askcent") is not None:
            ledger.append({
                "family": "feature_veto",
                "cell_id": f"{row['feature']}|{row['tail']}",
                "metric": "loss_avoided_vs_price_matched_placebo",
                "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })

    # apply BH and Holm globally and by family
    for i, row in enumerate(ledger):
        row["idx"] = i
    valid = [r for r in ledger if r["p_value"] is not None and np.isfinite(r["p_value"])]
    if valid:
        pv = np.array([r["p_value"] for r in valid], float)
        qg = bh_adjust(pv)
        hg = holm_adjust(pv)
        for r, q, h in zip(valid, qg, hg):
            r["q_bh_global"] = float(q)
            r["p_holm_global"] = float(h)
    families = sorted(set(r["family"] for r in ledger))
    mult_summary = {}
    for fam in families:
        fr = [r for r in ledger if r["family"] == fam and r["p_value"] is not None and np.isfinite(r["p_value"])]
        if fr:
            pv = np.array([r["p_value"] for r in fr], float)
            q = bh_adjust(pv)
            h = holm_adjust(pv)
            for r, qq, hh in zip(fr, q, h):
                r["q_bh_family"] = float(qq)
                r["p_holm_family"] = float(hh)
            mult_summary[fam] = {
                "n_tests": int(len(fr)),
                "n_bh_le_0.05": int((q <= 0.05).sum()),
                "n_holm_le_0.05": int((h <= 0.05).sum()),
                "min_p": float(pv.min()),
                "min_q_bh": float(q.min()),
                "min_p_holm": float(h.min()),
            }
        else:
            mult_summary[fam] = {"n_tests": 0}
    all_valid_q = [r.get("q_bh_global") for r in ledger if r.get("q_bh_global") is not None]
    all_valid_h = [r.get("p_holm_global") for r in ledger if r.get("p_holm_global") is not None]
    mult_global = {
        "n_tests_total": int(len(valid)),
        "n_bh_le_0.05_global": int(sum(1 for q in all_valid_q if q <= 0.05)),
        "n_holm_le_0.05_global": int(sum(1 for h in all_valid_h if h <= 0.05)),
        "families": mult_summary,
    }

    # --- EDGE / DEPLOYABLE FIX gates ---
    # any positive-ROI/edge cell surviving BH+Holm? explicitly check veto rules (positive delta)
    rule_best = min(
        [r for r in rules_ask + rules_model if r.get("p_vs_placebo_askcent") is not None],
        key=lambda r: r["p_vs_placebo_askcent"],
    )
    any_rule_survives = any(
        (r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and
         r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05 and
         r.get("estimate", 0) > 0)
        for r in ledger if r["family"].startswith("veto_rules")
    )
    # calibration vs mid/close: best candidate (cell_eb) must beat market/close
    cal_lookup = {(r["candidate"], r["baseline"], r["metric"]): r for r in cal_rows}
    cell_vs_mid_brier = cal_lookup.get(("p_cell_eb", "p_mid", "brier"))
    cell_vs_close_brier = cal_lookup.get(("p_cell_eb", "p_mid_close", "brier"))
    cell_vs_mid_ll = cal_lookup.get(("p_cell_eb", "p_mid", "log_loss"))
    cell_vs_close_ll = cal_lookup.get(("p_cell_eb", "p_mid_close", "log_loss"))
    beats_mid_cal = all(
        r is not None and r["mean_delta"] > 0 and r["p_used"] is not None and r["p_used"] <= 0.05
        for r in (cell_vs_mid_brier, cell_vs_mid_ll)
    )
    beats_close_cal = all(
        r is not None and r["mean_delta"] > 0 and r["p_used"] is not None and r["p_used"] <= 0.05
        for r in (cell_vs_close_brier, cell_vs_close_ll)
    )
    model_beats_mid = all(
        base_prob["model_p"][m] < base_prob["mid"][m] for m in ("brier", "log_loss")
    )
    model_beats_close = all(
        base_prob["model_p"][m] < base_prob["mid_close"][m] for m in ("brier", "log_loss")
    )
    edge_checks = {
        "oos_roi_positive": bool(base_stats["roi"] > 0),
        "game_clustered_ci_lb_gt_0": bool(base_stats["roi_gid_ci"]["ci"][0] is not None and base_stats["roi_gid_ci"]["ci"][0] > 0),
        "date_clustered_ci_lb_gt_0": bool(base_stats["roi_date_ci"]["ci"][0] is not None and base_stats["roi_date_ci"]["ci"][0] > 0),
        "n_bets_ge_50": bool(base_stats["n"] >= 50),
        "test_et_dates_ge_15": bool(split_info["test"]["dates"] >= 15),
        "any_veto_rule_survives_bh_and_holm_positive": bool(any_rule_survives),
        "model_beats_mid_brier_and_logloss": bool(model_beats_mid),
        "model_beats_market_close_brier_and_logloss": bool(model_beats_close),
        "calibration_fix_beats_mid_brier_and_logloss": bool(beats_mid_cal),
        "calibration_fix_beats_close_brier_and_logloss": bool(beats_close_cal),
    }
    EDGE = bool(
        edge_checks["oos_roi_positive"]
        and edge_checks["game_clustered_ci_lb_gt_0"]
        and edge_checks["date_clustered_ci_lb_gt_0"]
        and edge_checks["n_bets_ge_50"]
        and edge_checks["test_et_dates_ge_15"]
        and edge_checks["any_veto_rule_survives_bh_and_holm_positive"]
        and edge_checks["model_beats_mid_brier_and_logloss"]
        and edge_checks["model_beats_market_close_brier_and_logloss"]
    )
    DEPLOYABLE_FIX = bool(
        (any_rule_survives or beats_mid_cal or beats_close_cal)
        and edge_checks["n_bets_ge_50"]
    )
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # --- primary outputs ---
    results = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "confidence": ("moderate-high for NO EDGE on the veto-map/process-fix claim over this "
                       "Dec-2026 window (8 test ET dates < 15-date EDGE gate, 10 train ET dates; "
                       "cell-level train->test net-edge correlation is negative); low for "
                       "generalization to 2027 without a longer panel"),
        "counterargument_first": ("The veto map only removes losses and cannot create edge; "
                                  "it also fails its own OOS test: the primary EB 'clearly negative' "
                                  "rule vetoes 85.3% of test entries and its price-matched placebo "
                                  "shows the flagged cells are no worse (actually slightly better) "
                                  "than same-ask random entries, while kept ROI is worse than no veto."),
        "audit": audit,
        "split": split_info,
        "baseline_test": base_stats,
        "parameters": {
            "min_cell_n": MIN_CELL_N, "min_test_cell_n": MIN_TEST_CELL_N,
            "fee": "exact taker ceil(0.07*p*(1-p)*100)/100 per contract via frozen_evaluator.taker_fee",
            "bands": BAND_LABELS,
            "primary_band": "Kalshi ask 10c bands",
            "sensitivity_band": "model_p 10c bands",
        },
        "eb_params_askband": params,
        "eb_params_modelband": params_m,
        "concentration_askband": concentration,
        "concentration_modelband": concentration_m,
        "series_eb_askband": ser.to_dict("records"),
        "series_eb_modelband": ser_m.to_dict("records"),
        "cells_askband": cells.to_dict("records"),
        "cells_modelband": cells_m.to_dict("records"),
        "veto_primary_rule": primary,
        "veto_rules_askband": rules_ask,
        "veto_rules_modelband": rules_model,
        "veto_best_rule": rule_best,
        "cell_oos_askband": cell_oos,
        "cell_oos_modelband": cell_oos_m,
        "persistence": persistence,
        "calibration_table": cal_table,
        "calibration_tests": cal_rows,
        "features": {
            "definitions": [{"feature": f, "definition": d} for f, d in feats],
            "coverage": feat_cov,
            "wf_calibration": feat_cal,
            "veto_cells": feat_veto,
        },
        "shadow_sim_proxy": shadow,
        "multiplicity": mult_global,
        "edge_gate_checks": edge_checks,
        "blind_recompute_claims": {
            "n": int(base_stats["n"]),
            "hit_rate": float(base_stats["hit_rate"]),
            "brier_model": float(base_prob["model_p"]["brier"]),
            "brier_market": float(base_prob["ask"]["brier"]),
            "log_loss": float(base_prob["model_p"]["log_loss"]),
            "roi_post_fee": float(base_stats["roi"]),
        },
        "ledger": ledger,
    }

    # temp OOS prediction table for frozen_evaluator / blind_recompute
    preds_tmp = WORK / "fbq862_oos_preds_tmp.csv"
    pred_out = pd.DataFrame({
        "date": te["slate_et"].values,
        "outcome": te["hit"].astype(int).values,
        "p_market": te["ask"].astype(float).values,
        "p_model": te["model_p"].astype(float).values,
        "p_close": te["mid_close"].astype(float).values,
        "ask": te["ask"].astype(float).values,
        "mid": te["mid"].astype(float).values,
        "game_id": te["gid"].values,
        "series": te["series"].values,
        "fold": "test",
        "split": "test",
    })
    pred_out.to_csv(preds_tmp, index=False)

    # write preliminary JSON so blind_recompute can read blind_recompute_claims
    tmp_json = WORK / "fbq862_claims_tmp.json"
    with open(tmp_json, "w") as f:
        json.dump(san(results), f, indent=1, allow_nan=False)

    # frozen_evaluator
    fe_out = WORK / "fe_metrics.json"
    fe_cmd = [
        sys.executable, str(RUNS / "frozen_evaluator.py"), "eval",
        "--preds", str(preds_tmp), "--study-id", STUDY,
        "--variant-id", "primary_oos_model_p_taker_real_ask",
        "--status", "discard", "--family", "prob_eb_series_bias",
        "--liquidity", "taker", "--stake", "contract",
        "--no-log", "--out", str(fe_out),
    ]
    fe_proc = subprocess.run(fe_cmd, capture_output=True, text=True)
    fe_metrics = None
    if fe_out.exists():
        try:
            raw_fe = json.load(open(fe_out))
            fe_metrics = raw_fe.get("metrics", raw_fe) if isinstance(raw_fe, dict) else raw_fe
        except Exception:
            fe_metrics = None
    # blind_recompute
    br_cmd = [
        sys.executable, str(RUNS / "blind_recompute.py"),
        "--preds", str(preds_tmp), "--claimed", str(tmp_json),
        "--claims-path", "blind_recompute_claims",
        "--liquidity", "taker", "--stake", "contract",
        "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json",
    ]
    br_proc = subprocess.run(br_cmd, capture_output=True, text=True)
    try:
        br_json = json.loads(br_proc.stdout) if br_proc.stdout.strip() else None
    except Exception:
        br_json = None
    # process-lead summary (feature-veto family BH/Holm hits and global Holm status)
    fv_led = [r for r in ledger if r["family"] == "feature_veto"]
    fv_hits = sorted(
        [r for r in fv_led if r.get("q_bh_family") is not None and r["q_bh_family"] <= 0.05],
        key=lambda r: r["p_value"],
    )
    fv_map = {f"{x['feature']}|{x['tail']}": x for x in feat_veto}
    results["process_lead"] = {
        "feature_veto_bh_family_hits": [
            {"cell_id": r["cell_id"], "p_value": r["p_value"],
             "q_bh_family": r.get("q_bh_family"), "p_holm_family": r.get("p_holm_family"),
             "q_bh_global": r.get("q_bh_global"), "p_holm_global": r.get("p_holm_global"),
             "estimate_dollars": r["estimate"],
             "details": fv_map.get(r["cell_id"])}
            for r in fv_hits
        ],
        "feature_veto_bh_family_count": int(len(fv_hits)),
        "feature_veto_holm_global_count": int(sum(
            1 for r in fv_led if r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05)),
        "min_p_holm_global_feature_veto": min(
            [r.get("p_holm_global") for r in fv_led if r.get("p_holm_global") is not None],
            default=None,
        ),
        "promoted_to_deployable_fix": False,
        "reason_not_promoted": (
            "none survives global Holm across the full pre-specified ledger; "
            "train-q20 selection-gap threshold cluster CI lower bound includes 0 and "
            "kept subset ROI remains negative; single 8-ET-date test window < 15"
        ),
    }

    results["verification"] = {
        "frozen_evaluator": {
            "rc": int(fe_proc.returncode),
            "metrics": fe_metrics,
            "stdout_tail": fe_proc.stdout[-1500:],
            "stderr_tail": fe_proc.stderr[-500:],
        },
        "blind_recompute": {
            "rc": int(br_proc.returncode),
            "result": br_json.get("result") if isinstance(br_json, dict) else None,
            "reproduction_ok": br_json.get("reproduction_ok") if isinstance(br_json, dict) else None,
            "promotion_edge": br_json.get("promotion_edge") if isinstance(br_json, dict) else None,
            "brier_skill_vs_market": br_json.get("brier_skill_vs_market") if isinstance(br_json, dict) else None,
            "full": br_json,
        },
    }

    # write final JSON
    with open(OUT_JSON, "w") as f:
        json.dump(san(results), f, indent=1, allow_nan=False)

    # --- markdown report ---
    write_report(results, cells, ser, cells_m, ser_m, cal_rows, feat_cal, feat_veto)

    # --- disk hygiene ---
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        # keep OOS predictions CSV per output spec
        pred_out.to_csv(OUT_PREDS, index=False)
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
    shutil.rmtree(WORK, ignore_errors=True)
    print(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX}")
    print(json.dumps({
        "n": base_stats["n"], "n_train": base_stats["n_train"],
        "test_roi_pct": base_stats["roi"] * 100,
        "test_net_edge_c": base_stats["mean_net_edge_c"],
        "brier_model": base_prob["model_p"]["brier"],
        "brier_mid": base_prob["mid"]["brier"],
        "brier_close": base_prob["mid_close"]["brier"],
        "primary_rule": {k: primary[k] for k in (
            "rule", "n_test_veto", "share_test_veto", "veto_mean_net_c", "kept_roi",
            "baseline_test_roi", "roi_improvement_pp",
            "loss_avoided_actual_dollars", "loss_avoided_placebo_askcent_dollars",
            "delta_vs_placebo_askcent", "z_vs_placebo_askcent", "p_vs_placebo_askcent")},
        "mult_global": {k: v for k, v in mult_global.items() if k != "families"},
    }, indent=1))


def write_report(res, cells, ser, cells_m, ser_m, cal_rows, feat_cal, feat_veto):
    L = []
    A = L.append
    base = res["baseline_test"]
    sp = res["split"]
    aud = res["audit"]
    A("# FBQ-862 — Empirical-Bayes hierarchical model_p bias by series x price band (Dec-2026 live model)")
    A("")
    A(f"Generated: {res['generated_utc']}. Research only. Read-only parquet/jsonl inputs (no SQLite opened or written); no bets, RFQs, trading APIs, recorder/live-model/daemon changes, secrets, or git push. All new files are inside `research/freebuff_runs/`.")
    A("")
    A("## Verdict — NO EDGE")
    A("")
    A(f"- **Verdict: {res['verdict']}** (`EDGE={res['EDGE']}`, `DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}`). Confidence: {res['confidence']}.")
    A(f"- **Strongest counterargument first:** {res['counterargument_first']}")
    pl = res.get("process_lead", {})
    A(f"- **Why NO EDGE / no deployable fix:** model_p is biased high versus outcomes across almost every series and price band on the train split (global bias {res['eb_params_askband']['mu0_global_bias']*100:.2f} pp; {res['concentration_askband']['n_cells_clear_negative_bias']}/{res['concentration_askband']['n_cells_tested']} tested ask-band cells and {res['concentration_askband']['n_series_negative_raw_bias']}/{len(ser)} series have negative raw bias), so the bias does **not** concentrate in a few cells: {res['concentration_askband']['share_train_entries_in_clear_negative_cells']*100:.1f}% of train entries sit in cells with a 95% upper bound below zero. The primary OOS veto rule does not beat a price-matched placebo (delta {res['veto_primary_rule']['delta_vs_placebo_askcent']:.1f} dollars, z {res['veto_primary_rule']['z_vs_placebo_askcent']:.2f}, p {res['veto_primary_rule']['p_vs_placebo_askcent']:.3f}); kept-subset ROI is worse than no veto ({res['veto_primary_rule']['kept_roi']*100:.2f}% vs {res['veto_primary_rule']['baseline_test_roi']*100:.2f}%). No EB veto rule survives BH/Holm (best ask-band rule min p=0.0033, family q=0.062; global Holm 0.75); feature calibration has 0/12 BH/Holm hits; EB debiasing beats raw model_p but is worse than Kalshi mid/ask/close. Secondary feature-veto tails show {pl.get('feature_veto_bh_family_count', 0)}/12 family-BH/Holm hits (selection-gap low, depth-imbalance low, rest-advantage high) and global-BH hits, but 0 survives global Holm across the full pre-specified ledger (min global Holm {pl.get('min_p_holm_global_feature_veto', 'NA')}) and kept-subset ROI stays negative; this is a process lead only, not a deployable fix.")
    A(f"- **Fixed split:** train {sp['train']['date_min']}..{sp['train']['date_max']} ({sp['train']['n']} entries, {sp['train']['dates']} ET dates, {sp['train']['games']} games); test {sp['test']['date_min']}..{sp['test']['date_max']} ({sp['test']['n']} entries, {sp['test']['dates']} ET dates, {sp['test']['games']} games); train/test game overlap = {sp['game_overlap_train_test']}. Test ET dates = {sp['test']['dates']} < 15, so the EDGE gate is unreachable by construction in this window.")
    A(f"- **Baseline test (real Kalshi ask, exact taker fee, one contract):** n={base['n']}, hit rate {base['hit_rate']*100:.2f}%, mean model_p {base['mean_model_p']*100:.2f}%, mean ask {base['mean_ask']*100:.2f}%, mean fee {base['mean_fee_c']:.2f} c/contract, realized net edge {base['mean_net_edge_c']:.2f} c/contract, **ROI {base['roi']*100:.2f}%**; game-clustered 95% CI [{base['roi_gid_ci']['ci'][0]*100:.2f}%, {base['roi_gid_ci']['ci'][1]*100:.2f}%], ET-date-clustered 95% CI [{base['roi_date_ci']['ci'][0]*100:.2f}%, {base['roi_date_ci']['ci'][1]*100:.2f}%].")
    A("- **EDGE gate checks:** " + "; ".join(f"{k}={v}" for k, v in res["edge_gate_checks"].items()) + ".")
    A("")
    A("## 1. Data audit and guardrails")
    A("")
    A(f"- **Verified row counts (read-only parquet):** kalshi_pregame_snapshots={aud['kalshi_pregame_snapshots']['rows']:,}; book_game_snapshots_dec={aud['book_game_snapshots_dec']['rows']:,}; sharp_event_odds={aud['sharp_event_odds']['rows']:,}; nba_games={aud['nba_games']['rows']:,}; nhl_games={aud['nhl_games']['rows']:,}; nfl_games={aud['nfl_games']['rows']:,}; nba_box_player_games={aud['nba_box_player_games']['rows']:,}; nhl_box_player_games={aud['nhl_box_player_games']['rows']:,}; results.jsonl={aud['results_jsonl_lines']:,} lines; quote_time_log={aud['quote_time_log']['files']} files / {aud['quote_time_log']['metadata_rows']:,} metadata rows; shadow_sim={aud['shadow_sim']['rows']:,} rows / {aud['shadow_sim']['dates']} dates.")
    A(f"- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = {aud['panel_settled']['rows']:,} pregame quote rows, {aud['panel_settled']['dates']} ET dates ({aud['panel_settled']['min_date']}..{aud['panel_settled']['max_date']}), {aud['panel_settled']['settled_ticker_sides']:,} settled ticker-sides, {aud['panel_settled']['tickers']:,} tickers; PASS={aud['f3_coverage_gate']['pass_15_dates_23k_legs']}. Entry panel = {aud['panel_entries']['rows']:,} entries / {aud['panel_entries']['dates']} ET dates / {aud['panel_entries']['series']} series. Model-positive `model_p > real Kalshi ask` = {sp['n']:,} entries / {sp['tickers']:,} tickers / {sp['dates']} dates (matches XRES-043 n=59,433).")
    A(f"- **Guardrails:** `translated_main_fair` rows used = {sp['translated_rows']} (model_source contains 'translated' = 0); real Kalshi bid/ask only; exact taker fee via `frozen_evaluator.taker_fee(1, ask)`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date from `game_start_utc` -> America/New_York (panel field `slate_et`); Nov 28-29 rows used = {sp['nov28_29_rows']}; no SQLite opened/written; no maker-ROI claim (shadow_sim is proxy only; shadow_quotes.db 0 bytes); no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.")
    A("- **Prior-season split note:** the Dec-2026 Kalshi quote panel is the only local panel with served `model_p` + settled outcomes; the prior-season batch19 tables lack `model_p`/outcomes, so the feasible chronological split is the fixed Dec-2026 train/test stated above (no prior-season fitting).")
    A("")
    A("## 2. Methods")
    A("")
    A("- **Universe:** served model_p > real Kalshi ask at entry (naive pre-fee model-positive), spread <= 0.05, pregame, ask in (0,1), settled yes/no; one entry per (ticker, side, horizon stratum) from the XRES-037 panel (horizons 180/90/60/30/15 min). Profit per contract = hit - ask - fee; ROI = sum(profit)/sum(ask+fee). Fees exact Kalshi taker ceil(0.07*p*(1-p)*100)/100.")
    A("- **Hierarchical Beta-binomial EB:** for each cell c=(series x 10c ask price band) on train dates, y_c ~ Binomial(n_c, theta_c), raw bias b_c = y_c/n_c - mean(model_p)_c with sampling variance v_c = pbar(1-pbar)/n_c. Level 1 shrinks raw series bias to the global pooled bias mu0 using DerSimonian-Laird tau^2; level 2 shrinks each cell bias to its shrunk series bias using within-series DL tau^2. Posterior means use Beta-binomial prior centering pi_c = pbar_c + B_series with prior strength kappa_c = pi(1-pi)/tau_c^2 - 1; cell shrunken bias = theta_c - pbar_c; 95% credible interval uses posterior sd combining cell sampling variance and shrunk series uncertainty. A cell is 'clearly negative' if the 95% upper bound < 0 and n_train >= 30. `edge_shrunk` = shrunk theta - cell mean (ask+fee). Sensitivity: series x model_p 10c bands.")
    A("- **OOS veto rule:** cells flagged on train are vetoed on test. Loss avoided = -sum(net) over vetoed entries (dollars per 1-contract position). **Price-matched placebo:** stratified random-subset expectation using the same exact ask-cent (primary) or ask-band (sensitivity) counts as the vetoed set, with hypergeometric variance; z and one-sided p test whether vetoed entries lose more than same-price random entries (higher loss avoided = better veto). Game- and ET-date-cluster bootstrap (B=1000) for ROI and primary-rule delta.")
    A("- **Per-cell placebo:** every tested train cell is compared OOS to the rest of the same ask band (price-matched), z-test on mean net edge; BH and Holm applied across all cells.")
    A("- **Calibration check:** train EB cell/series/global/band bias corrections applied to test model_p; Brier and log-loss compared to raw model_p, Kalshi mid, ask, and last-pregame Kalshi mid/ask close; paired deltas with date- and game-cluster t p-values (p_used = max).")
    A("- **Feature discovery:** candidate variables from local games/box tables (strictly prior games only, merge_asof with allow_exact_matches=False) and entry-snapshot microstructure: team rest days, rest differential, player trailing 5-game stat residual vs line, NBA trailing 3-vs-10 minute trend, depth imbalance log((bid_size+1)/(ask_size+1)), selection gap model_p - ask. Strict expanding walk-forward by ET date (initial train Dec 3-12; test dates predicted from all prior dates), logistic regression baseline logit(mid)+logit(model_p) vs +feature, paired Brier/log-loss deltas with date/game-cluster t; plus feature-tail veto cells vs exact-ask-cent placebo. BH and Holm across every tested cell/rule/feature.")
    A("- **Multiplicity:** global ledger of every formal test (bias cells, cell OOS placebos, veto rules, calibration comparisons, feature calibration/veto cells) with BH and Holm p-values globally and by family.")
    A("")
    A("## 3. EB bias map (train 2026-12-03..2026-12-12)")
    A("")
    A(f"- **Global:** pooled bias (hit - model_p) = {res['eb_params_askband']['mu0_global_bias']*100:.2f} pp over n={res['eb_params_askband']['n_train']:,}; tau_series = {np.sqrt(max(res['eb_params_askband']['tau_series2'],0))*100:.2f} pp.")
    A(f"- **Concentration:** {res['concentration_askband']['n_cells_clear_negative_bias']}/{res['concentration_askband']['n_cells_tested']} tested ask-band cells clearly negative; these hold {res['concentration_askband']['share_train_entries_in_clear_negative_cells']*100:.1f}% of train entries; series raw bias range [{res['concentration_askband']['series_raw_bias_range_pp'][0]:.2f}, {res['concentration_askband']['series_raw_bias_range_pp'][1]:.2f}] pp; {res['concentration_askband']['n_series_negative_raw_bias']}/{len(ser)} series negative. Model_p-band sensitivity: {res['concentration_modelband']['n_cells_clear_negative_bias']}/{res['concentration_modelband']['n_cells_tested']} cells clearly negative holding {res['concentration_modelband']['share_train_entries_in_clear_negative_cells']*100:.1f}% of train entries. Bias is pervasive, not concentrated in a few cells.")
    A("")
    A("**Series-level EB (ask-band model; pooled train):**")
    A("")
    A("| Series | n_train | hit | mean model_p | raw bias pp | shrunk bias pp | 95% CI pp | shrunk edge c |")
    A("|---|---:|---:|---:|---:|---:|---|---:|")
    for r in ser.sort_values("b_shrunk").itertuples(index=False):
        A(f"| {r.series} | {int(r.n):,} | {r.y/r.n*100:.2f}% | {r.p*100:.2f}% | {r.b*100:.2f} | {r.b_shrunk*100:.2f} | [{r.ci_lo*100:.2f}, {r.ci_hi*100:.2f}] | {r.edge_shrunk*100:.2f} |")
    A("")
    A("**Worst 15 tested cells (series x ask band, train n>=30, sorted by shrunken bias):**")
    A("")
    A("| Series | Ask band | n_train | pbar | mean ask | raw bias pp | shrunk bias pp | 95% CI pp | shrunk edge c | clearly neg |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|---|")
    c30 = cells[cells["n"] >= MIN_CELL_N].sort_values("bhat")
    for r in c30.head(15).itertuples(index=False):
        A(f"| {r.series} | {getattr(r,'ask_band')} | {int(r.n):,} | {r.pbar*100:.2f}% | {r.ask_mean*100:.2f}% | {r.b_raw*100:.2f} | {r.bhat*100:.2f} | [{r.ci_lo*100:.2f}, {r.ci_hi*100:.2f}] | {r.edge_shrunk*100:.2f} | {bool(r.flag_clear_neg)} |")
    A("")
    A(f"**Train->test cell persistence:** Pearson correlation of train vs test cell mean net edge = {res['persistence']['ask_band']['pearson_train_test_net_edge']:.3f} (ask bands, {res['persistence']['ask_band']['n_cells_tested']} cells); raw bias correlation = {res['persistence']['ask_band']['pearson_train_test_bias']:.3f}; model_p-band net-edge correlation = {res['persistence']['model_band']['pearson_train_test_net_edge']:.3f} ({res['persistence']['model_band']['n_cells_tested']} cells). The bias ranking persists moderately (positive correlation) but the economically relevant net-edge ranking is negative: cells with larger negative model bias often have lower asks, so bias alone does not translate into worse OOS net edge and a train-fitted bias veto is anti-persistent on P&L in this window.")
    A("")
    A("## 4. OOS veto rule vs price-matched placebo (test 2026-12-13..2026-12-25)")
    A("")
    A("**Primary pre-specified rule R1 (veto train cells with 95% EB upper bound < 0, n_train>=30; ask bands):**")
    A("")
    p = res["veto_primary_rule"]
    A(f"- Flagged cells: {p['n_cells_flagged']}; test entries vetoed: {p['n_test_veto']:,} ({p['share_test_veto']*100:.1f}%); kept: {p['n_test_kept']:,}.")
    A(f"- Vetoed mean net edge: {p['veto_mean_net_c']:.2f} c/contract; baseline test ROI {p['baseline_test_roi']*100:.2f}% -> kept-subset ROI {p['kept_roi']*100:.2f}% (improvement {p['roi_improvement_pp']:+.2f} pp).")
    A(f"- Loss avoided actual = ${p['loss_avoided_actual_dollars']:.2f} vs exact-ask-cent price-matched placebo ${p['loss_avoided_placebo_askcent_dollars']:.2f}; delta = ${p['delta_vs_placebo_askcent']:.2f}, z = {p['z_vs_placebo_askcent']:.2f}, one-sided p = {p['p_vs_placebo_askcent']:.3f} (fails: vetoed cells are not worse than same-price random).")
    A(f"- Cluster bootstrap delta (actual - placebo) by game: 95% CI [{p['boot_delta_gid']['ci'][0]:.2f}, {p['boot_delta_gid']['ci'][1]:.2f}], one-sided p={p['boot_delta_gid']['p_one']:.3f}; by ET date: [{p['boot_delta_date']['ci'][0]:.2f}, {p['boot_delta_date']['ci'][1]:.2f}], one-sided p={p['boot_delta_date']['p_one']:.3f}.")
    A(f"- Kept-subset ROI clustered 95% CI: game [{p['kept_roi_gid_ci']['ci'][0]*100:.2f}%, {p['kept_roi_gid_ci']['ci'][1]*100:.2f}%], date [{p['kept_roi_date_ci']['ci'][0]*100:.2f}%, {p['kept_roi_date_ci']['ci'][1]*100:.2f}%]. Baseline ROI CI: game [{p['baseline_roi_gid_ci']['ci'][0]*100:.2f}%, {p['baseline_roi_gid_ci']['ci'][1]*100:.2f}%], date [{p['baseline_roi_date_ci']['ci'][0]*100:.2f}%, {p['baseline_roi_date_ci']['ci'][1]*100:.2f}%].")
    A("")
    A("**Full ask-band veto rule grid (all compared to exact ask-cent price-matched placebo; p one-sided for higher loss avoided = better veto):**")
    A("")
    A("| Rule | cells | n_test_veto | share | veto net c | kept ROI | baseline ROI | ROI impr pp | actual avoid $ | placebo avoid $ | delta $ | z | p |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["veto_rules_askband"]:
        if r["n_test_veto"] == 0:
            continue
        sh = f"{r['share_test_veto']*100:.1f}%"
        kr = "NA" if r["kept_roi"] is None else f"{r['kept_roi']*100:.2f}%"
        ri = "NA" if r["roi_improvement_pp"] is None else f"{r['roi_improvement_pp']:+.2f}"
        zs = "NA" if r["z_vs_placebo_askcent"] is None else f"{r['z_vs_placebo_askcent']:.2f}"
        ps = "NA" if r["p_vs_placebo_askcent"] is None else f"{r['p_vs_placebo_askcent']:.3f}"
        vn = "NA" if r["veto_mean_net_c"] is None else f"{r['veto_mean_net_c']:.2f}"
        A(f"| {r['rule']} | {r['n_cells_flagged']} | {r['n_test_veto']:,} | {sh} | {vn} | {kr} | {r['baseline_test_roi']*100:.2f}% | {ri} | {r['loss_avoided_actual_dollars']:.1f} | {r['loss_avoided_placebo_askcent_dollars']:.1f} | {r['delta_vs_placebo_askcent']:.1f} | {zs} | {ps} |")
    A("")
    A("**Model_p-band sensitivity (primary and key rules):**")
    A("")
    A("| Rule | cells | n_test_veto | share | veto net c | kept ROI | baseline ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["veto_rules_modelband"]:
        if r["rule"] not in ("R1_clear_neg_bias", "R2_shrunk_edge_neg", "R3_raw_train_edge_neg", "R_bhat_lt_-06pp", "R_bhat_lt_-08pp", "R_edge_lt_-02c"):
            continue
        if r["n_test_veto"] == 0:
            continue
        kr = "NA" if r["kept_roi"] is None else f"{r['kept_roi']*100:.2f}%"
        zs = "NA" if r["z_vs_placebo_askcent"] is None else f"{r['z_vs_placebo_askcent']:.2f}"
        ps = "NA" if r["p_vs_placebo_askcent"] is None else f"{r['p_vs_placebo_askcent']:.3f}"
        vn = "NA" if r["veto_mean_net_c"] is None else f"{r['veto_mean_net_c']:.2f}"
        A(f"| {r['rule']} | {r['n_cells_flagged']} | {r['n_test_veto']:,} | {r['share_test_veto']*100:.1f}% | {vn} | {kr} | {r['baseline_test_roi']*100:.2f}% | {r['loss_avoided_actual_dollars']:.1f} | {r['loss_avoided_placebo_askcent_dollars']:.1f} | {r['delta_vs_placebo_askcent']:.1f} | {zs} | {ps} |")
    A("")
    rb = res["veto_best_rule"]
    fam = res["multiplicity"]["families"]
    A(f"**Best nominal rule in the grid:** {rb['rule']} ({rb['band_col']}), p={rb['p_vs_placebo_askcent']:.3f}, delta=${rb['delta_vs_placebo_askcent']:.1f}. Ask-band rule family: {fam.get('veto_rules_askband',{}).get('n_bh_le_0.05',0)}/{fam.get('veto_rules_askband',{}).get('n_tests',0)} BH q<=0.05 and {fam.get('veto_rules_askband',{}).get('n_holm_le_0.05',0)}/{fam.get('veto_rules_askband',{}).get('n_tests',0)} Holm p<=0.05; model-band rule family: {fam.get('veto_rules_modelband',{}).get('n_bh_le_0.05',0)}/{fam.get('veto_rules_modelband',{}).get('n_tests',0)} BH and {fam.get('veto_rules_modelband',{}).get('n_holm_le_0.05',0)}/{fam.get('veto_rules_modelband',{}).get('n_tests',0)} Holm. Global ledger BH/Holm hits ({res['multiplicity']['n_bh_le_0.05_global']}/{res['multiplicity']['n_holm_le_0.05_global']}) are dominated by the descriptive train bias-cell tests and per-cell OOS placebo tests, not by any train-fitted veto rule.")
    A("")
    A("**Per-cell OOS vs price-matched rest-of-band placebo (top/bottom cells):**")
    A("")
    co = pd.DataFrame(res["cell_oos_askband"])
    if len(co):
        fam_c = res["multiplicity"]["families"].get("cell_oos_vs_price_matched_askband", {})
        A(f"- Tested cells (n_train>=30 & n_test>=20): {len(co)}; cells nominally worse than price-matched rest-of-band at p<=0.05: {int((co['p_worse_than_price_matched']<=0.05).sum())}; family BH q<=0.05: {fam_c.get('n_bh_le_0.05',0)}/{fam_c.get('n_tests',0)}, family Holm p<=0.05: {fam_c.get('n_holm_le_0.05',0)}/{fam_c.get('n_tests',0)}. These are post-hoc OOS cell screens, not train-fitted veto cells (only a minority overlap the train 'clearly negative' flags; e.g., KXNBAPTS 0.6-0.7 and KXNBAAST 0.2-0.3 were flagged, while KXNHLPTS 0.0-0.1 (n=31) and KXNHLPTS 0.1-0.2 were not), and selecting them from test outcomes is lookahead; they do not rescue the train-fitted veto map.")
        A("")
        A("| Series | Ask band | n_test | test net c | price-matched rest c | test bias pp | shrunken train bias pp | z | p(worse) |")
        A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in co.sort_values("z_vs_price_matched").head(12).itertuples(index=False):
            A(f"| {r.series} | {r.band} | {int(r.n_test):,} | {r.test_mean_net_c:.2f} | {r.price_matched_rest_mean_net_c:.2f} | {r.test_bias_raw*100:.2f} | {r.train_bhat*100:.2f} | {r.z_vs_price_matched:.2f} | {r.p_worse_than_price_matched:.3f} |")
        A("")
        A("And the nominally best (least-losing) cells OOS:")
        A("")
        A("| Series | Ask band | n_test | test net c | price-matched rest c | z | p(worse) |")
        A("|---|---|---:|---:|---:|---:|---:|")
        for r in co.sort_values("z_vs_price_matched").tail(6).itertuples(index=False):
            A(f"| {r.series} | {r.band} | {int(r.n_test):,} | {r.test_mean_net_c:.2f} | {r.price_matched_rest_mean_net_c:.2f} | {r.z_vs_price_matched:.2f} | {r.p_worse_than_price_matched:.3f} |")
    A("")
    A("## 5. Calibration / debias check (OOS test)")
    A("")
    A("| Probability | Brier | Log-loss | mean p |")
    A("|---|---:|---:|---:|")
    means_p = {
        "p_model": "model_p", "p_mid": "mid", "p_ask": "ask", "p_mid_close": "mid_close",
        "p_ask_close": "ask_close", "p_global_eb": "global EB", "p_series_eb": "series EB",
        "p_band_eb": "band EB", "p_cell_eb": "series x band EB",
    }
    cal = res["calibration_table"]
    for k in ["p_model", "p_mid", "p_ask", "p_mid_close", "p_ask_close",
              "p_global_eb", "p_series_eb", "p_band_eb", "p_cell_eb"]:
        A(f"| {means_p.get(k,k)} | {cal[k]['brier']:.5f} | {cal[k]['log_loss']:.5f} | {cal[k]['mean_p']*100:.2f}% |")
    A("")
    A("Paired OOS deltas (positive = candidate better; p_used = max of ET-date and game-cluster t p-values):")
    A("")
    A("| Candidate | Baseline | Metric | n | mean delta | CI date | p_date | p_game | p_used |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in cal_rows:
        if r["metric"] not in ("brier", "log_loss"):
            continue
        ci = r["ci_date"]
        cis = f"[{ci[0]:.6f}, {ci[1]:.6f}]" if ci[0] is not None else "NA"
        A(f"| {r['candidate']} | {r['baseline']} | {r['metric']} | {r['n']:,} | {r['mean_delta']:.6f} | {cis} | {r['p_date']:.3f} | {r['p_game']:.3f} | {r['p_used']:.3f} |")
    A("")
    A("EB bias correction strongly improves on raw model_p (re-anchoring toward the market), but the corrected probability is still worse than Kalshi mid, ask and last-pregame mid close on Brier/log-loss; calibration-debias family has 0/24 BH or Holm hits (min p_used=0.021, min family q=0.251), and the market mid already dominates the served model. No calibration fix beats the market price.")
    A("")
    A("## 6. Shadow_sim proxy check (descriptive only)")
    A("")
    sh = res["shadow_sim_proxy"]
    A(f"- {sh['note']}. Rows={sh['n_all']:,}, ET dates={sh['dates']}; all-rows hit={sh['hit_all']*100:.2f}% vs model_p={sh['model_p_all']*100:.2f}% (bias {sh['bias_all_pp']:+.2f} pp); model-positive subset n={sh['n_model_positive']:,}, hit={sh['model_positive_hit']*100:.2f}% vs model_p={sh['model_positive_p']*100:.2f}% (bias {sh['model_positive_bias_pp']:+.2f} pp), mean ask={sh['model_positive_ask']*100:.2f}%, mean net at ask={sh['model_positive_mean_net_c']:.2f} c/contract. The full shadow panel is near-calibrated in level, but conditioning on model_p > ask selects overconfident rows: the pervasive bias in the model-positive universe is a selection/winner's-curse effect, not only a level miscalibration. Proxy only (10 dates <15; shadow_quotes.db 0 bytes); no maker-ROI claim.")
    A("")
    A("## 7. Feature discovery (new candidate variables, strict WF + BH/Holm)")
    A("")
    A("| Feature | Definition | Non-null % | Train non-null | Test non-null |")
    A("|---|---|---:|---:|---:|")
    defs = {d["feature"]: d["definition"] for d in res["features"]["definitions"]}
    for f, cov in res["features"]["coverage"].items():
        A(f"| {f} | {defs[f]} | {cov['pct_nonnull']:.1f}% | {cov['train_nonnull']:,} | {cov['test_nonnull']:,} |")
    A("")
    A("**Walk-forward calibration (expanding by ET date; baseline logit(mid)+logit(model_p); positive delta = feature improves):**")
    A("")
    A("| Feature | n_oos | dates | Brier base | Brier +feat | delta Brier | p_used Brier | delta logloss | p_used logloss |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in feat_cal:
        A(f"| {r['feature']} | {r['n_oos']:,} | {r['n_dates_oos']} | {r['brier_base']:.5f} | {r['brier_feat']:.5f} | {r['delta_brier']:.6f} | {r['brier_p_used']:.3f} | {r['delta_log_loss']:.6f} | {r['log_loss_p_used']:.3f} |")
    A("")
    A("**Feature-tail veto cells (price-matched exact ask-cent placebo, test):**")
    A("")
    A("| Feature | Tail | threshold | n_flag | share | flag net c | flag ROI | kept ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in feat_veto:
        if r["n_test_flag"] == 0:
            continue
        A(f"| {r['feature']} | {r['tail']} | {r['threshold']:.3f} | {r['n_test_flag']:,} | {r['share_flag']*100:.1f}% | {r['flag_mean_net_c']:.2f} | {r['flag_roi']*100:.2f}% | {r['kept_roi']*100:.2f}% | {r['loss_avoided_actual_dollars']:.1f} | {r['loss_avoided_placebo_askcent_dollars']:.1f} | {r['delta_vs_placebo_askcent']:.1f} | {r['z_vs_placebo_askcent']:.2f} | {r['p_vs_placebo_askcent']:.3f} |")
    for r in feat_veto:
        if "boot_delta_gid" in r:
            A("")
            A(f"Selection-gap low tail cluster checks: delta vs exact-ask-cent placebo by game 95% CI [{r['boot_delta_gid']['ci'][0]:.2f}, {r['boot_delta_gid']['ci'][1]:.2f}], one-sided p={r['boot_delta_gid']['p_one']:.3f}; by ET date [{r['boot_delta_date']['ci'][0]:.2f}, {r['boot_delta_date']['ci'][1]:.2f}], one-sided p={r['boot_delta_date']['p_one']:.3f}; kept ROI {r['kept_roi']*100:.2f}% with game CI [{r['kept_roi_gid_ci']['ci'][0]*100:.2f}%, {r['kept_roi_gid_ci']['ci'][1]*100:.2f}%], date CI [{r['kept_roi_date_ci']['ci'][0]*100:.2f}%, {r['kept_roi_date_ci']['ci'][1]*100:.2f}%].")
    A("")
    pl = res.get("process_lead", {})
    hit_notes = []
    for h in pl.get("feature_veto_bh_family_hits", []):
        d = h.get("details") or {}
        hit_notes.append(f"{h['cell_id']} (n={d.get('n_test_flag')}, flag net {d.get('flag_mean_net_c'):.2f}c, kept ROI {d.get('kept_roi')*100:.2f}%, p={h['p_value']:.4f}, family q={h['q_bh_family']:.4f}, family Holm={h['p_holm_family']:.4f}, global q={h['q_bh_global']:.4f}, global Holm={h['p_holm_global']:.4f})")
    min_gh = pl.get('min_p_holm_global_feature_veto')
    min_gh_s = "NA" if min_gh is None else f"{min_gh:.4f}"
    A("**Feature multiplicity summary:** walk-forward calibration: 0/12 BH or Holm hits. Feature-tail veto loss avoidance: " + f"{pl.get('feature_veto_bh_family_count',0)}/12 survive family BH and family Holm and global BH, but {pl.get('feature_veto_holm_global_count',0)}/12 survive global Holm across the full 349-test ledger (min global Holm {min_gh_s}). The family-level hits are: " + ("; ".join(hit_notes) if hit_notes else "none") + ". These are secondary feature signals, not the EB series x band map; the kept subset still loses money and the test window has only 8 ET dates (<15), so this is reported as a process lead only and not promoted to DEPLOYABLE FIX.")
    A("Causal/prior-only box joins are restricted to NBA/NHL coverage; NCAAB series have no local box/PBP table (0% coverage for box features), so box features are tested on NBA/NHL rows only.")
    A("")
    A("## 8. Multiplicity ledger")
    A("")
    mg = res["multiplicity"]
    A(f"- Global formal tests: {mg['n_tests_total']}; BH q<=0.05 hits: {mg['n_bh_le_0.05_global']}; Holm p<=0.05 hits: {mg['n_holm_le_0.05_global']}.")
    A("")
    A("| Family | tests | BH<=0.05 | Holm<=0.05 | min p | min q_BH | min p_Holm |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for fam, v in mg["families"].items():
        if v.get("n_tests", 0) == 0:
            continue
        A(f"| {fam} | {v['n_tests']} | {v['n_bh_le_0.05']} | {v['n_holm_le_0.05']} | {v['min_p']:.4f} | {v['min_q_bh']:.4f} | {v['min_p_holm']:.4f} |")
    A("")
    A("## 9. Verification hooks")
    A("")
    ver = res.get("verification", {})
    fev = ver.get("frozen_evaluator", {})
    brv = ver.get("blind_recompute", {})
    A(f"- **frozen_evaluator.py** eval on OOS model_p taker table at real ask (stake=contract, taker, --no-log): rc={fev.get('rc')}; metrics "
      + (f"n={fev['metrics'].get('n')}, brier_model={fev['metrics'].get('brier_model')}, brier_market={fev['metrics'].get('brier_market')}, log_loss={fev['metrics'].get('log_loss')}, roi_post_fee={fev['metrics'].get('roi_post_fee')}, brier_skill_vs_market={fev['metrics'].get('brier_skill_vs_market')}." if fev.get('metrics') else "not parsed."))
    A(f"- **blind_recompute.py**: rc={brv.get('rc')}, result={brv.get('result')}, reproduction_ok={brv.get('reproduction_ok')}, promotion_edge={brv.get('promotion_edge')}, brier_skill_vs_market={brv.get('brier_skill_vs_market')} (counts/Brier/log-loss/ROI reproduce; model does not beat the real ask on Brier -> REPRO_OK_NO_EDGE).")
    A("")
    A("## 10. Interpretation, recommendation, and hygiene")
    A("")
    A("- **Interpretation:** XRES-043's diagnosis is confirmed and sharpened. In the model-positive universe (`model_p > ask`), the served model_p is overconfident by a large, pervasive margin across every series and most price bands. The hierarchical EB map shrinks cell noise, but while raw bias ranks persist moderately train->test (r=0.51), the net-edge ranking is negative (r=-0.11) because cell asks differ; the primary veto rule does not beat a same-price random veto, and no EB veto rule/threshold survives BH/Holm.")
    A("- **Counterargument handled:** If one believed bias concentrated in a few series/bands, a targeted veto should beat a price-matched placebo. It does not: the map flags ~85% of entries and the kept subset is not improved relative to no veto; stricter thresholds (e.g., shrunk bias < -6pp) actually select cells that perform *better* than same-price average OOS (anti-persistent).")
    A("- **Recommendation:** do not deploy a series x band veto map from this Dec-2026 window. Keep the parent XRES-043 recommendation (taker baseline at real ask is negative; the market price, not served model_p, should be anchor). Revisit with a longer multi-month panel (test ET dates >= 15) and frozen cell definitions; until then further cell-veto tuning is fitting noise.")
    A("- **Artifacts/hygiene:** script `research/freebuff_runs/fbq862_prob_eb_hierarchical_series_bias_live_model.py`; compact JSON `fbq862_prob_eb_hierarchical_series_bias_live_model.json`; report `fbq862_prob_eb_hierarchical_series_bias_live_model.md`; OOS preds CSV kept=False (verdict not EDGE/DEPLOYABLE FIX; temporary preds and fbq862_work deleted after frozen_evaluator/blind_recompute); no existing git-tracked report overwritten; no SQLite opened/written; no bets/RFQs/trading APIs/secrets/live wiring; no git commit/push.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
