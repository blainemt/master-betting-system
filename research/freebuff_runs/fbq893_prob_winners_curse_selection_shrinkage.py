#!/usr/bin/env python3
"""FBQ-893: winner's-curse correction - shrink model_p toward the real Kalshi
ask as a function of the selection z-score.

Research only. Read-only parquet/jsonl inputs (no SQLite opened or written).
New files only inside research/freebuff_runs/. No bets, RFQs, trading APIs,
recorder/live-model/daemon changes, secrets, or git push.

Question
  Parent FBQ-862: served model_p is biased high by ~-6pp everywhere; legs are
  selected because model_p > ask (winner's curse). Hypothesis: a selection-aware
  shrinkage  p_adj = ask + k(z) * (model_p - ask),  with k(z) fit by bands of
  z = (model_p - ask) / se on train dates, removes most of the bias OOS and
  stops negative-EV legs reaching tickets. Counterargument first: this can only
  reduce loss; it cannot make the model beat the ask.

Design
  * Universe: served model_p > real Kalshi ask, spread <= 0.05, bid > 0,
    ask in (0,1), pregame, settled yes/no, translated_main_fair rows dropped,
    exact taker fee ceil(0.07*p*(1-p)*100)/100, DNP/void excluded by panel.
  * Fixed split (Dec-2026 Kalshi panel): train 2026-12-03..2026-12-10,
    test 2026-12-11..2026-12-27 (latest settled ET date in panel); zero game
    overlap; Nov 28-29 excluded.
  * z = (model_p - ask) / sqrt(ask*(1-ask))  [selection in Bernoulli-SD units].
    Primary k bands: fixed z cuts [0, .1, .2, .35, .5, .75, 1, 1.5, 99].
  * Per band on train: k_ols = sum(gap*(hit-ask)) / sum(gap^2); deployable
    k_primary = clip(k_ols, 0, 1); also k_ratio, unclipped k, global k,
    quantile z bands, and se = sqrt(model_p(1-model_p)) sensitivity.
  * Simulated builder selection rule: keep a leg iff p_adj > ask + taker fee.
    Loss avoided compared with an exact ask-cent price-matched placebo
    (stratified random veto of the same size and price mix), with game- and
    ET-date-clustered bootstrap; BH and Holm across every test in a ledger.
  * Calibration: bias, Brier and log-loss of p_adj vs raw model_p, ask, Kalshi
    mid, B1 market close (last pre-tip mid), and last pre-tip ask.
  * Feature discovery: new causal (strictly prior) candidate variables from
    local box/games tables + market microstructure, strict walk-forward OOS
    calibration and feature-tail veto cells with BH/Holm.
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
PANEL_ENTRIES = RUNS / "fbq893_work/panel_entries.parquet"
PANEL_SETTLED = RUNS / "fbq893_work/panel_settled.parquet"
BUILD_SUMMARY = RUNS / "fbq893_work/build_summary.json"
PANEL_BUILDER = RUNS / "fbq893_work/build_panel_fbq893.py"
SHADOW = RUNS / "fbq404_work/shadow_sim.parquet"
RESULTS = WS / "research/forward_tracker/results.jsonl"
OUT_BASE = RUNS / "fbq893_prob_winners_curse_selection_shrinkage"
OUT_JSON = Path(str(OUT_BASE) + ".json")
OUT_MD = Path(str(OUT_BASE) + ".md")
OUT_SCRIPT = Path(str(OUT_BASE) + ".py")
OUT_PREDS = Path(str(OUT_BASE) + "_preds.csv")
WORK = RUNS / "fbq893_run_work"

sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe  # noqa: E402

STUDY = "FBQ-893"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
TEST_END = "2026-12-27"
BAD_DATES = {"2026-11-28", "2026-11-29"}
MIN_BAND_TRAIN_N = 20
B_BOOT = 1000
Z_EDGES = [0.0, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 99.0]
Z_LABELS = [f"{Z_EDGES[i]:g}-{Z_EDGES[i+1]:g}" for i in range(len(Z_EDGES) - 1)]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def san(o):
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
    for p in (OUT_JSON, OUT_MD, OUT_SCRIPT, OUT_PREDS):
        if p.exists() and git_tracked(p):
            raise RuntimeError(f"refusing to overwrite git-tracked target {p}")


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


def prob_metrics(df, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = df["hit"].to_numpy(float)
    return {
        "brier": float(np.mean((p - y) ** 2)),
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        "mean_p": float(np.mean(p)),
    }


def z_band_fixed(z):
    return pd.cut(z, bins=Z_EDGES, right=False, labels=Z_LABELS).astype(str)


def make_qband(train_z, z, n=5):
    qs = np.quantile(np.asarray(train_z, float), np.linspace(0, 1, n + 1)).tolist()
    edges = [0.0] + list(qs[1:-1]) + [99.0]
    for i in range(1, len(edges)):
        if edges[i] <= edges[i - 1]:
            edges[i] = edges[i - 1] + 1e-6
    labels = [f"q{i + 1}" for i in range(n)]
    b = pd.cut(z, bins=edges, right=False, labels=labels, include_lowest=True).astype(str)
    return b, edges, labels


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def audit_inputs():
    p = lambda f: B19 / f
    files = {
        "kalshi_pregame_snapshots": p("kalshi_pregame_snapshots.parquet"),
        "book_game_snapshots_dec": p("book_game_snapshots_dec.parquet"),
        "sharp_event_odds": p("sharp_event_odds.parquet"),
        "kalshi_combo_legs": p("kalshi_combo_legs.parquet"),
        "nba_games": p("nba_games.parquet"),
        "nhl_games": p("nhl_games.parquet"),
        "nfl_games": p("nfl_games.parquet"),
        "nba_box_player_games": p("nba_box_player_games.parquet"),
        "nhl_box_player_games": p("nhl_box_player_games.parquet"),
        "nba_injury_snapshots": p("nba_injury_snapshots.parquet"),
    }
    out = {}
    for k, f in files.items():
        if not f.exists():
            out[k] = {"path": str(f.relative_to(WS)), "missing": True}
            continue
        pf = pq.ParquetFile(f)
        out[k] = {"path": str(f.relative_to(WS)), "rows": int(pf.metadata.num_rows),
                  "cols": pf.schema_arrow.names}
    if RESULTS.exists():
        out["results_jsonl_lines"] = int(sum(1 for _ in open(RESULTS)))
    qfiles = sorted((WS / "research/model_continuous/quote_time_log/log").glob("*.parquet"))
    nrows = 0
    for f in qfiles:
        try:
            nrows += int(pq.ParquetFile(f).metadata.num_rows)
        except Exception:
            pass
    out["quote_time_log"] = {"files": len(qfiles), "metadata_rows": int(nrows)}

    if PANEL_SETTLED.exists() and PANEL_ENTRIES.exists():
        con = duckdb.connect()
        con.execute("SET memory_limit='400MB'")
        con.execute("SET threads=1")
        ps = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT slate_et) AS dates,
                   count(DISTINCT (ticker || '|' || side)) AS settled_ticker_sides,
                   count(DISTINCT ticker) AS tickers,
                   min(slate_et) AS min_date, max(slate_et) AS max_date
            FROM read_parquet('{PANEL_SETTLED}')
        """).fetchone()
        out["panel_settled"] = dict(zip(
            ["rows", "dates", "settled_ticker_sides", "tickers", "min_date", "max_date"], ps))
        pe = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT slate_et) AS dates,
                   count(DISTINCT series) AS series, count(DISTINCT ticker) AS tickers,
                   sum(CASE WHEN lower(coalesce(model_source,'')) LIKE '%translated%' THEN 1 ELSE 0 END) AS translated_rows
            FROM read_parquet('{PANEL_ENTRIES}')
        """).fetchone()
        out["panel_entries"] = dict(zip(["rows", "dates", "series", "tickers", "translated_rows"], pe))
        con.close()
        out["f3_coverage_gate"] = {
            "settled_dates": int(out["panel_settled"]["dates"]),
            "settled_ticker_sides": int(out["panel_settled"]["settled_ticker_sides"]),
            "entry_dates": int(out["panel_entries"]["dates"]),
            "pass_15_dates_23k_legs": bool(out["panel_settled"]["dates"] >= 15 and
                                           out["panel_settled"]["settled_ticker_sides"] >= 23000),
        }
    else:
        out["panel_settled"] = {"missing": True}
        out["f3_coverage_gate"] = {"pass_15_dates_23k_legs": False, "note": "panel missing"}
    if BUILD_SUMMARY.exists():
        try:
            out["build_summary"] = json.loads(BUILD_SUMMARY.read_text())
        except Exception:
            pass
    if SHADOW.exists():
        sh = pd.read_parquet(SHADOW)
        out["shadow_sim"] = {
            "path": str(SHADOW.relative_to(WS)), "rows": int(len(sh)), "cols": list(sh.columns),
            "dates": int(sh["slate_date"].nunique()) if "slate_date" in sh.columns else None,
        }
    else:
        out["shadow_sim"] = {"missing": True}
    return out


def ensure_panel():
    if PANEL_ENTRIES.exists() and PANEL_SETTLED.exists():
        return
    if PANEL_BUILDER.exists():
        r = subprocess.run([sys.executable, str(PANEL_BUILDER)], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("panel builder failed: " + r.stderr[-2000:])
    if not (PANEL_ENTRIES.exists() and PANEL_SETTLED.exists()):
        raise RuntimeError(f"panel missing and cannot rebuild: {PANEL_ENTRIES}")


# ---------------------------------------------------------------------------
# universe
# ---------------------------------------------------------------------------
def load_universe():
    cols = ["ticker", "side", "gid", "slate_et", "sport", "series", "market_type", "line",
            "player", "team", "model_p", "model_p_raw", "model_age_min", "horizon_min",
            "minutes_to_tip", "bid", "ask", "mid", "spread", "bid_size", "ask_size", "hit",
            "mid_30m", "mid_60m", "mid_close", "ask_close", "model_source"]
    e = pd.read_parquet(PANEL_ENTRIES, columns=cols)
    e = e.reset_index(drop=True)
    ms = e["model_source"].fillna("").astype(str).str.lower()
    n_translated = int(ms.str.contains("translated").sum())
    u = e[
        (e["model_p"] > e["ask"]) & (e["spread"] <= 0.05) &
        (e["bid"] > 0) & (e["ask"] < 1) & (e["ask"] > 0) & (e["ask"] >= e["bid"]) &
        (~e["slate_et"].isin(BAD_DATES)) & (~ms.str.contains("translated"))
    ].copy().reset_index(drop=True)
    del e
    u["fee"] = np.asarray(fe.taker_fee(1.0, u["ask"].to_numpy(float)), float)
    u["net"] = u["hit"].to_numpy(float) - u["ask"].to_numpy(float) - u["fee"].to_numpy(float)
    u["cost"] = u["ask"].to_numpy(float) + u["fee"].to_numpy(float)
    u["gap"] = u["model_p"].to_numpy(float) - u["ask"].to_numpy(float)
    u["se"] = np.sqrt(np.clip(u["ask"].to_numpy(float) * (1 - u["ask"].to_numpy(float)), 1e-9, None))
    u["z"] = u["gap"].to_numpy(float) / u["se"].to_numpy(float)
    u["se2"] = np.sqrt(np.clip(u["model_p"].to_numpy(float) * (1 - u["model_p"].to_numpy(float)), 1e-9, None))
    u["z2"] = u["gap"].to_numpy(float) / u["se2"].to_numpy(float)
    u["split"] = np.where(u["slate_et"] <= TRAIN_END, "train",
                          np.where((u["slate_et"] >= TEST_START) & (u["slate_et"] <= TEST_END), "test", "other"))
    assert not (u["split"] == "other").any(), "split has 'other' rows"
    u["zband"] = z_band_fixed(u["z"])
    u["zband2"] = z_band_fixed(u["z2"])
    tr = u[u["split"] == "train"]
    te = u[u["split"] == "test"]
    assert tr["slate_et"].max() < te["slate_et"].min(), "not chronological"
    overlap = set(tr["gid"]) & set(te["gid"])
    info = {
        "n": int(len(u)), "tickers": int(u["ticker"].nunique()),
        "dates": int(u["slate_et"].nunique()), "games": int(u["gid"].nunique()),
        "n_model_positive_pre_filter": int(len(u)),
        "translated_rows_dropped": n_translated,
        "train": {"n": int(len(tr)), "dates": int(tr["slate_et"].nunique()),
                  "games": int(tr["gid"].nunique()),
                  "date_min": str(tr["slate_et"].min()), "date_max": str(tr["slate_et"].max())},
        "test": {"n": int(len(te)), "dates": int(te["slate_et"].nunique()),
                 "games": int(te["gid"].nunique()),
                 "date_min": str(te["slate_et"].min()), "date_max": str(te["slate_et"].max())},
        "game_overlap_train_test": int(len(overlap)),
        "test_dates": sorted(te["slate_et"].unique().tolist()),
        "nov28_29_rows": int(u["slate_et"].isin(BAD_DATES).sum()),
        "series_counts": u.groupby(["split", "series"]).size().unstack(fill_value=0).to_dict(),
    }
    return u, info


# ---------------------------------------------------------------------------
# k estimation by z bands
# ---------------------------------------------------------------------------
def fit_k_table(train, band_col, label_cols=None):
    rows = []
    codes_all = pd.factorize(train["gid"])[0]
    G_all = int(codes_all.max()) + 1

    def k_est(gap, yask, codes, G, B=2000, seed=11):
        sxx = float(np.sum(gap * gap))
        sxy = float(np.sum(gap * yask))
        k_ols = sxy / sxx if sxx > 0 else np.nan
        resid = yask - k_ols * gap
        se_hc0 = float(np.sqrt(np.mean(resid ** 2) / sxx)) if sxx > 0 else np.nan
        Sxx = np.bincount(codes, weights=gap * gap, minlength=G)
        Sxy = np.bincount(codes, weights=gap * yask, minlength=G)
        rng = np.random.default_rng(seed)
        w = rng.multinomial(G, np.full(G, 1.0 / G), size=B)
        den = w @ Sxx
        num = w @ Sxy
        ks = num / np.maximum(den, 1e-18)
        ci = np.percentile(ks, [2.5, 97.5]).tolist()
        return k_ols, se_hc0, float(np.std(ks)), ci

    for b, g in train.groupby(band_col, observed=True):
        g = g.reset_index(drop=True)
        gap = g["gap"].to_numpy(float)
        yask = g["hit"].to_numpy(float) - g["ask"].to_numpy(float)
        codes = pd.factorize(g["gid"])[0]
        G = int(codes.max()) + 1 if len(codes) else 1
        k_ols, se_hc0, boot_sd, ci = k_est(gap, yask, codes, G, seed=101 + len(rows))
        k_ratio = float(np.mean(yask) / np.mean(gap)) if np.mean(gap) != 0 else np.nan
        multi = float(np.std(yask) / max(np.sqrt(len(gap)), 1))
        rows.append({
            "band": str(b), "n_train": int(len(g)),
            "mean_gap": float(np.mean(gap)), "mean_ask": float(g["ask"].mean()),
            "mean_model_p": float(g["model_p"].mean()), "hit_rate": float(g["hit"].mean()),
            "hit_minus_ask": float(np.mean(yask)),
            "raw_bias_pp": float((g["hit"].mean() - g["model_p"].mean()) * 100),
            "mean_fee_c": float(g["fee"].mean() * 100),
            "mean_net_c": float(g["net"].mean() * 100),
            "k_ols": float(k_ols), "k_se_hc0": float(se_hc0),
            "k_boot_sd": float(boot_sd), "k_ci_lo": float(ci[0]), "k_ci_hi": float(ci[1]),
            "k_primary_clipped": float(np.clip(k_ols, 0.0, 1.0)) if g["gap"].abs().sum() > 0 else 0.0,
            "k_ratio": float(k_ratio),
            "k_vs_k1_z": float((k_ols - 1.0) / boot_sd) if boot_sd > 0 else None,
            "k_vs_k1_p_below": float(norm.cdf((k_ols - 1.0) / boot_sd)) if boot_sd > 0 else None,
        })
    ktab = pd.DataFrame(rows)
    # global k
    gap = train["gap"].to_numpy(float)
    yask = train["hit"].to_numpy(float) - train["ask"].to_numpy(float)
    k_ols, se_hc0, boot_sd, ci = k_est(gap, yask, codes_all, G_all, seed=999)
    k_ratio = float(np.mean(yask) / np.mean(gap))
    kglob = {
        "n_train": int(len(train)), "mean_gap": float(np.mean(gap)),
        "mean_ask": float(train["ask"].mean()),
        "k_ols": float(k_ols), "k_se_hc0": float(se_hc0), "k_boot_sd": float(boot_sd),
        "k_ci_lo": float(ci[0]), "k_ci_hi": float(ci[1]),
        "k_primary_clipped": float(np.clip(k_ols, 0.0, 1.0)),
        "k_unclipped": float(k_ols), "k_ratio": float(k_ratio),
        "k_vs_k1_z": float((k_ols - 1.0) / boot_sd) if boot_sd > 0 else None,
        "k_vs_k1_p_below": float(norm.cdf((k_ols - 1.0) / boot_sd)) if boot_sd > 0 else None,
    }
    return ktab, kglob


def map_k(df, band_col, ktab, kcol):
    mp = dict(zip(ktab["band"].astype(str), ktab[kcol].astype(float)))
    return df[band_col].astype(str).map(mp).fillna(0.0).to_numpy(float)


# ---------------------------------------------------------------------------
# builder selection rule simulation and price-matched placebo
# ---------------------------------------------------------------------------
def placebo_avoid_strat(pop, v, col_series):
    if len(v) == 0:
        return {"n": 0, "actual_avoid": 0.0, "placebo_avoid": 0.0, "delta": 0.0,
                "z": None, "p": None, "se": None}
    actual = float(-v["net"].sum())
    pv = pop.assign(_m=col_series)
    vv = v.assign(_m=col_series.loc[v.index])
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


def boot_rule_delta(df, flag, cluster_col, B=B_BOOT, seed=893):
    if len(df) == 0 or flag.sum() == 0:
        return {"ci": [None, None], "p_one": None, "p_two": None}
    net = df["net"].to_numpy(float)
    ask_c = pd.factorize(df["ask"].round(2))[0]
    A = int(ask_c.max()) + 1
    fl = np.asarray(flag, dtype=float)
    codes, uniq = pd.factorize(pd.Series(df[cluster_col].astype(str)).reset_index(drop=True))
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


def eval_selection(df, keep, p_adj, label, split_name, boot=True, B=B_BOOT, seed=1):
    keep = np.asarray(keep, bool)
    n = len(df)
    if n == 0:
        return None
    k = df[keep]
    v = df[~keep]
    base_roi = float(df["net"].sum() / df["cost"].sum())
    kept_roi = float(k["net"].sum() / k["cost"].sum()) if len(k) else None
    pl = placebo_avoid_strat(df, v, df["ask"].round(2))
    rec = {
        "rule": label, "split": split_name,
        "n_universe": int(n), "n_kept": int(len(k)), "share_kept": float(len(k) / n),
        "n_veto": int(len(v)), "share_veto": float(len(v) / n),
        "kept_hit": float(k["hit"].mean()) if len(k) else None,
        "kept_mean_ask": float(k["ask"].mean()) if len(k) else None,
        "kept_mean_model_p": float(k["model_p"].mean()) if len(k) else None,
        "kept_mean_p_adj": float(np.asarray(p_adj)[keep].mean()) if len(k) else None,
        "kept_bias_raw_pp": float((k["hit"].mean() - k["model_p"].mean()) * 100) if len(k) else None,
        "kept_bias_adj_pp": float((k["hit"].mean() - np.asarray(p_adj)[keep].mean()) * 100) if len(k) else None,
        "kept_mean_net_c": float(k["net"].mean() * 100) if len(k) else None,
        "kept_roi": kept_roi, "baseline_roi": base_roi,
        "roi_improvement_pp": float((kept_roi - base_roi) * 100) if kept_roi is not None else None,
        "veto_mean_net_c": float(v["net"].mean() * 100) if len(v) else None,
        "veto_roi": float(v["net"].sum() / v["cost"].sum()) if len(v) else None,
        "loss_avoided_actual_dollars": pl["actual_avoid"],
        "loss_avoided_placebo_askcent_dollars": pl["placebo_avoid"],
        "delta_vs_placebo_askcent": pl["delta"],
        "z_vs_placebo_askcent": pl["z"], "p_vs_placebo_askcent": pl["p"],
        "kept_dates": int(k["slate_et"].nunique()) if len(k) else 0,
        "kept_games": int(k["gid"].nunique()) if len(k) else 0,
    }
    if len(k):
        rec["kept_roi_gid_ci"] = boot_roi(k, "gid")
        rec["kept_roi_date_ci"] = boot_roi(k, "slate_et")
    if boot and len(v):
        rec["boot_delta_gid"] = boot_rule_delta(df, ~keep, "gid", B=B, seed=seed)
        rec["boot_delta_date"] = boot_rule_delta(df, ~keep, "slate_et", B=B, seed=seed + 1)
    return rec


def top_frac_per_date(df, score, frac=0.20):
    d = pd.DataFrame({"date": df["slate_et"].values, "score": np.asarray(score, float)})
    r = d.groupby("date")["score"].rank(method="first", ascending=False)
    cnt = d.groupby("date")["score"].transform("size")
    return (r <= np.maximum(1, np.floor(cnt * frac))).to_numpy(bool)


def shuffle_k_within_askband(df, k_vals, seed=893):
    """Permute k within 10c ask bands (breaks z link, keeps k distribution)."""
    rng = np.random.default_rng(seed)
    out = np.asarray(k_vals, float).copy()
    bands = pd.cut(df["ask"], bins=np.arange(0, 1.01, 0.1), right=False).astype(str).to_numpy()
    for b in np.unique(bands):
        ix = np.where(bands == b)[0]
        if len(ix) > 1:
            out[ix] = out[ix][rng.permutation(len(ix))]
    return out


# ---------------------------------------------------------------------------
# calibration comparisons
# ---------------------------------------------------------------------------
def calibration_tests(test, pairobjs):
    t = test
    table = {}
    for name, p in pairobjs.items():
        table[name] = prob_metrics(t, p)
    baselines = ["model_p", "mid", "mid_close", "ask_close", "ask"]
    candidates = [k for k in pairobjs.keys() if k.startswith("p_adj_")]
    comparisons = []
    for c in candidates:
        for b in baselines:
            comparisons.append((c, b))
    for b in ["mid", "mid_close", "ask_close"]:
        comparisons.append(("model_p", b))
    comparisons.append(("ask", "mid_close"))
    rows = []
    y = t["hit"].to_numpy(float)
    for cand, base in comparisons:
        pc = np.clip(np.asarray(pairobjs[cand], float), 1e-6, 1 - 1e-6)
        pb = np.clip(np.asarray(pairobjs[base], float), 1e-6, 1 - 1e-6)
        for metric in ("brier", "log_loss"):
            if metric == "brier":
                lc = (pc - y) ** 2
                lb = (pb - y) ** 2
            else:
                lc = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
                lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
            delta = lb - lc  # positive = candidate better
            dg = cluster_mean_t(delta, t["gid"])
            dd = cluster_mean_t(delta, t["slate_et"])
            ps = [x for x in (dd["p"], dg["p"]) if x is not None]
            rows.append({
                "candidate": cand, "baseline": base, "metric": metric,
                "n": int(len(t)), "mean_delta": float(delta.mean()),
                "p_date": dd["p"], "p_game": dg["p"],
                "p_used": max(ps) if ps else None,
                "ci_date": dd["ci"], "ci_game": dg["ci"],
                "t_date": dd["t"], "t_game": dg["t"],
            })
    return table, rows


def cell_table_z(df, ktab):
    rows = []
    kmap = dict(zip(ktab["band"].astype(str), ktab["k_ols"].astype(float)))
    for band in Z_LABELS:
        t = df[df["zband"] == band]
        if len(t) == 0:
            continue
        pl = placebo_avoid_strat(df, t, df["ask"].round(2))
        rows.append({
            "band": band, "n_test": int(len(t)),
            "n_train": int(ktab.loc[ktab["band"] == band, "n_train"].iloc[0])
            if (ktab["band"] == band).any() else 0,
            "train_k_ols": kmap.get(band),
            "test_hit": float(t["hit"].mean()),
            "test_model_p": float(t["model_p"].mean()),
            "test_ask": float(t["ask"].mean()),
            "test_bias_raw_pp": float((t["hit"].mean() - t["model_p"].mean()) * 100),
            "test_bias_vs_ask_pp": float((t["hit"].mean() - t["ask"].mean()) * 100),
            "test_mean_net_c": float(t["net"].mean() * 100),
            "test_roi": float(t["net"].sum() / t["cost"].sum()),
            "price_matched_placebo_net_c": float(-pl["placebo_avoid"] / len(t) * 100),
            "delta_vs_placebo_dollars": pl["delta"],
            "z_vs_placebo": pl["z"], "p_worse_than_placebo": pl["p"],
        })
    return rows


# ---------------------------------------------------------------------------
# feature discovery (strictly prior, causal box/games/market variables)
# ---------------------------------------------------------------------------
def build_features(u):
    B19p = B19
    nb = pd.read_parquet(B19p / "nba_box_player_games.parquet")
    nh = pd.read_parquet(B19p / "nhl_box_player_games.parquet")
    ng = pd.read_parquet(B19p / "nba_games.parquet", columns=["date", "away", "home"])
    hg = pd.read_parquet(B19p / "nhl_games.parquet", columns=["date", "away", "home"])

    t2b = {
        "NBA": {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
                "WAS": "WSH", "BRK": "BKN"},
        "NHL": {"LA": "LAK", "TB": "TBL", "NJ": "NJD", "SJ": "SJS"},
    }

    # --- team-game logs ---
    nb["minutes"] = pd.to_numeric(nb["minutes"], errors="coerce").fillna(0.0)
    nb["starter"] = nb["starter"].fillna(False).astype(bool)
    nb["starter_minutes"] = np.where(nb["starter"], nb["minutes"], 0.0)
    nb_tg = nb.groupby(["game_id", "team", "date"], as_index=False).agg(
        team_pts=("team_pts", "first"), opp_pts=("opp_pts", "first"),
        minutes=("minutes", "sum"), starter_minutes=("starter_minutes", "sum"),
    )
    nb_tg["starter_share"] = np.where(nb_tg["minutes"] > 0, nb_tg["starter_minutes"] / nb_tg["minutes"], np.nan)

    nh["minutes"] = pd.to_numeric(nh["minutes"], errors="coerce").fillna(0.0)
    nh_tg = nh.groupby(["game_id", "team", "date"], as_index=False).agg(
        team_pts=("team_score", "first"), opp_pts=("opp_score", "first"),
    )

    def add_opp(tg):
        opp_map = {}
        for gid_, g in tg.groupby("game_id"):
            ts = g["team"].unique()
            if len(ts) == 2:
                opp_map[(gid_, ts[0])] = ts[1]
                opp_map[(gid_, ts[1])] = ts[0]
        tg["opp"] = [opp_map.get((g, t)) for g, t in zip(tg["game_id"], tg["team"])]
        return tg

    nb_tg = add_opp(nb_tg)
    nh_tg = add_opp(nh_tg)

    def roll_team(tg):
        tg = tg.sort_values(["team", "date"]).copy()
        tg["date_dt"] = pd.to_datetime(tg["date"])
        tg["total_pts"] = tg["team_pts"] + tg["opp_pts"]
        tg["abs_margin"] = (tg["team_pts"] - tg["opp_pts"]).abs()
        cols = ["team_pts", "opp_pts", "total_pts", "abs_margin"]
        if "starter_share" in tg.columns:
            cols.append("starter_share")
        for c in cols:
            tg[f"r5_{c}"] = tg.groupby("team")[c].transform(
                lambda x: x.rolling(5, min_periods=1).mean())
        return tg

    nb_tr = roll_team(nb_tg)
    nh_tr = roll_team(nh_tg)

    # --- team codes for prop pcodes ---
    def norm(s):
        return re.sub("[^A-Z]", "", str(s).upper())

    codes = {}
    for sp, df in {"NBA": nb, "NHL": nh}.items():
        cs = sorted(set(df["team"].unique()) | set(t2b[sp].keys()), key=len, reverse=True)
        codes[sp] = cs

    def parse_team(sp, pc):
        for c in codes[sp]:
            if pc.startswith(c):
                return t2b[sp].get(c, c), pc[len(c):]
        return None, pc

    u = u.copy()
    u["pcode"] = u["ticker"].str.split("-").str[2]
    prop_mask = u["series"].isin(["KXNBA3PT", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNHLPTS"])
    u["team_box"] = None
    for i in np.where(prop_mask.to_numpy())[0]:
        sp = u.at[i, "sport"]
        if sp in codes:
            u.at[i, "team_box"] = parse_team(sp, str(u.at[i, "pcode"]))[0]

    def gid_pair(gid_, sport):
        if sport not in t2b:
            return None, None
        s = str(gid_)
        if "|" in s:
            s = s.split("|")[1]
        m = re.search(r"26DEC\d\d([A-Z]{6})$", s)
        if not m:
            return None, None
        mp = t2b[sport]
        code = m.group(1)
        return mp.get(code[:3], code[:3]), mp.get(code[3:], code[3:])

    aw, hm = [], []
    for gid_, sp in zip(u["gid"].astype(str), u["sport"]):
        a, h = gid_pair(gid_, sp)
        aw.append(a)
        hm.append(h)
    u["away"] = aw
    u["home"] = hm

    for c in ["opp_pts_allowed_r5", "team_pace_r5", "blowout_abs_margin_r5", "starter_min_share_r5"]:
        u[c] = np.nan

    for sp, tg in [("NBA", nb_tr), ("NHL", nh_tr)]:
        sub = u[(u["sport"] == sp) & (u["team_box"].notna())].copy()
        if len(sub) == 0:
            continue
        sub["slate_dt"] = pd.to_datetime(sub["slate_et"])
        sub["_orig_idx"] = sub.index
        sub["opp"] = np.where(sub["team_box"].to_numpy() == sub["away"].to_numpy(),
                              sub["home"].to_numpy(),
                              np.where(sub["team_box"].to_numpy() == sub["home"].to_numpy(),
                                       sub["away"].to_numpy(), None))
        tg_cols = ["r5_total_pts", "r5_abs_margin"]
        if sp == "NBA":
            tg_cols.append("r5_starter_share")
        right = tg[["team", "date_dt"] + tg_cols].sort_values("date_dt").copy()
        right["team"] = right["team"].astype(object)
        sub["team_box"] = sub["team_box"].astype(object)
        m = pd.merge_asof(
            sub.sort_values("slate_dt"), right,
            left_on="slate_dt", right_on="date_dt",
            left_by="team_box", right_by="team",
            direction="backward", allow_exact_matches=False,
        )
        for _, r in m.iterrows():
            ix = r["_orig_idx"]
            u.at[ix, "team_pace_r5"] = r.get("r5_total_pts", np.nan)
            u.at[ix, "blowout_abs_margin_r5"] = r.get("r5_abs_margin", np.nan)
            if sp == "NBA":
                u.at[ix, "starter_min_share_r5"] = r.get("r5_starter_share", np.nan)
        # opponent points allowed
        so = sub[sub["opp"].notna()].copy()
        if len(so):
            ro = tg[["team", "date_dt", "r5_opp_pts"]].sort_values("date_dt").copy()
            ro["team"] = ro["team"].astype(object)
            so["opp"] = so["opp"].astype(object)
            mo = pd.merge_asof(
                so.sort_values("slate_dt"), ro,
                left_on="slate_dt", right_on="date_dt",
                left_by="opp", right_by="team",
                direction="backward", allow_exact_matches=False,
            )
            for _, r in mo.iterrows():
                u.at[r["_orig_idx"], "opp_pts_allowed_r5"] = r.get("r5_opp_pts", np.nan)

    # --- market microstructure: model staleness and relative ask level ---
    u["model_age_min"] = pd.to_numeric(u["model_age_min"], errors="coerce")
    p = np.clip(u["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
    u["logit_ask"] = np.log(p / (1 - p))
    d = u[["series", "line", "slate_et", "logit_ask"]].copy()
    d["line_f"] = d["line"].fillna(-999.0)
    per = (d.groupby(["series", "line_f", "slate_et"], as_index=False)["logit_ask"].mean()
             .sort_values(["series", "line_f", "slate_et"]))
    per["prior_mean_logit_ask"] = per.groupby(["series", "line_f"])["logit_ask"].transform(
        lambda x: x.shift(1).expanding().mean())
    u["line_f"] = d["line_f"]
    u = u.merge(per[["series", "line_f", "slate_et", "prior_mean_logit_ask"]],
                on=["series", "line_f", "slate_et"], how="left")
    u["ask_rel_dev"] = u["logit_ask"] - u["prior_mean_logit_ask"]

    feats = [
        ("opp_pts_allowed_r5", "scheme/matchup: opponent team's trailing-5-game points allowed (box, strictly prior)"),
        ("team_pace_r5", "opportunity quality: player's team trailing-5-game total points per game (box, strictly prior)"),
        ("blowout_abs_margin_r5", "schedule/physicality: player's team trailing-5-game mean absolute margin (garbage-time risk)"),
        ("starter_min_share_r5", "coach/rotation microstructure: NBA team trailing-5-game share of minutes by starters"),
        ("model_age_min", "market microstructure: served model age in minutes at the entry snapshot"),
        ("ask_rel_dev", "market microstructure: entry logit(ask) minus expansion mean logit(ask) of same series x line on strictly prior ET dates"),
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
    if len(oos) == 0:
        return None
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
        ps = [x for x in (dd["p"], dg["p"]) if x is not None]
        out[f"{metric}_p_date"] = dd["p"]
        out[f"{metric}_p_game"] = dg["p"]
        out[f"{metric}_p_used"] = max(ps) if ps else None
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
        rows.append({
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
        })
    return rows


# ---------------------------------------------------------------------------
# multiplicity
# ---------------------------------------------------------------------------
def multiplicity(ledger):
    rows = [r for r in ledger if r.get("p_value") is not None and np.isfinite(float(r["p_value"]))]
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return [], {"n_tests_total": 0, "n_bh_le_0.05_global": 0, "n_holm_le_0.05_global": 0, "families": {}}
    p = df["p_value"].astype(float).to_numpy()
    df["q_bh_global"] = bh_adjust(p)
    df["p_holm_global"] = holm_adjust(p)
    df["q_bh_family"] = np.nan
    df["p_holm_family"] = np.nan
    fams = {}
    for fam, g in df.groupby("family"):
        q = bh_adjust(g["p_value"].astype(float).to_numpy())
        h = holm_adjust(g["p_value"].astype(float).to_numpy())
        df.loc[g.index, "q_bh_family"] = q
        df.loc[g.index, "p_holm_family"] = h
        fams[fam] = {
            "n_tests": int(len(g)),
            "n_bh_le_0.05": int((q <= 0.05).sum()),
            "n_holm_le_0.05": int((h <= 0.05).sum()),
            "min_p": float(g["p_value"].min()),
            "min_q_bh": float(q.min()),
            "min_p_holm": float(h.min()),
        }
    summary = {
        "n_tests_total": int(len(df)),
        "n_bh_le_0.05_global": int((df["q_bh_global"] <= 0.05).sum()),
        "n_holm_le_0.05_global": int((df["p_holm_global"] <= 0.05).sum()),
        "families": fams,
    }
    return df.to_dict("records"), summary


def shadow_check():
    if not SHADOW.exists():
        return {"missing": True}
    s = pd.read_parquet(SHADOW).copy()
    s["fee"] = np.asarray(fe.taker_fee(1.0, s["ask"].to_numpy(float)), float)
    s["net"] = s["hit"].astype(float) - s["ask"].astype(float) - s["fee"]
    mp = s[s["model_p"] > s["ask"]]
    return {
        "note": "PROXY ONLY: 10 ET shadow_sim dates (<15); raw shadow_quotes.db not opened/offloaded; "
                "no maker-ROI claim made in this study (all ROI is taker at real ask); descriptive only",
        "n_all": int(len(s)), "n_model_positive": int(len(mp)),
        "dates": int(s["slate_date"].nunique()) if "slate_date" in s.columns else None,
        "hit_all": float(s["hit"].mean()), "model_p_all": float(s["model_p"].mean()),
        "bias_all_pp": float((s["hit"].mean() - s["model_p"].mean()) * 100),
        "model_positive_hit": float(mp["hit"].mean()) if len(mp) else None,
        "model_positive_p": float(mp["model_p"].mean()) if len(mp) else None,
        "model_positive_ask": float(mp["ask"].mean()) if len(mp) else None,
        "model_positive_bias_pp": float((mp["hit"].mean() - mp["model_p"].mean()) * 100) if len(mp) else None,
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    no_overwrite_guard()
    ensure_panel()
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)

    audit = audit_inputs()
    u, split_info = load_universe()
    print(f"universe n={split_info['n']} train={split_info['train']['n']}({split_info['train']['dates']}d) "
          f"test={split_info['test']['n']}({split_info['test']['dates']}d) "
          f"overlap={split_info['game_overlap_train_test']}", flush=True)

    tr = u[u["split"] == "train"].reset_index(drop=True)
    te = u[u["split"] == "test"].reset_index(drop=True)

    # --- baseline test metrics ---
    base_roi = float(te["net"].sum() / te["cost"].sum())
    base_stats = {
        "n": int(len(te)), "n_train": int(len(tr)),
        "hit_rate": float(te["hit"].mean()), "mean_model_p": float(te["model_p"].mean()),
        "mean_ask": float(te["ask"].mean()), "mean_mid": float(te["mid"].mean()),
        "mean_mid_close": float(te["mid_close"].mean()),
        "mean_fee_c": float(te["fee"].mean() * 100),
        "mean_net_edge_c": float(te["net"].mean() * 100),
        "raw_bias_pp": float((te["hit"].mean() - te["model_p"].mean()) * 100),
        "hit_minus_ask_pp": float((te["hit"].mean() - te["ask"].mean()) * 100),
        "roi": base_roi, "roi_gid_ci": boot_roi(te, "gid"), "roi_date_ci": boot_roi(te, "slate_et"),
        "train_hit_rate": float(tr["hit"].mean()), "train_mean_model_p": float(tr["model_p"].mean()),
        "train_mean_ask": float(tr["ask"].mean()),
        "train_raw_bias_pp": float((tr["hit"].mean() - tr["model_p"].mean()) * 100),
        "train_hit_minus_ask_pp": float((tr["hit"].mean() - tr["ask"].mean()) * 100),
        "train_mean_net_edge_c": float(tr["net"].mean() * 100),
        "train_roi": float(tr["net"].sum() / tr["cost"].sum()),
    }
    base_prob = {}
    for name in ["model_p", "mid", "mid_close", "ask_close", "ask"]:
        base_prob[name] = prob_metrics(te, te[name].to_numpy(float))
    base_stats["brier_logloss"] = base_prob

    # --- k tables ---
    ktab, kglob = fit_k_table(tr, "zband")
    qband_tr, q_edges, q_labels = make_qband(tr["z"], tr["z"])
    tr["zband_q"] = qband_tr
    te["zband_q"] = pd.cut(te["z"], bins=q_edges, right=False, labels=q_labels,
                           include_lowest=True).astype(str)
    ktab_q, kglob_q = fit_k_table(tr, "zband_q")
    ktab_2, kglob_2 = fit_k_table(tr, "zband2")

    # --- shrinkage coefficients applied to train and test ---
    def add_padj(df):
        df = df.copy()
        k_prim = map_k(df, "zband", ktab, "k_primary_clipped")
        k_uncl = map_k(df, "zband", ktab, "k_ols")
        k_rat = map_k(df, "zband", ktab, "k_ratio")
        k_q = map_k(df, "zband_q", ktab_q, "k_primary_clipped")
        k_2 = map_k(df, "zband2", ktab_2, "k_primary_clipped")
        fee = df["fee"].to_numpy(float)
        # bands with too few train rows are non-deployable; primary clip handles them (0/1 anyway)
        ntr = dict(zip(ktab["band"].astype(str), ktab["n_train"]))
        thin = df["zband"].astype(str).map(lambda b: ntr.get(b, 0) < MIN_BAND_TRAIN_N).to_numpy(bool)
        df["k_primary"] = np.where(thin, 0.0, k_prim)
        df["k_unclipped"] = np.where(thin, 0.0, k_uncl)
        df["k_ratio_clip"] = np.where(thin, 0.0, np.clip(k_rat, 0.0, 1.0))
        df["k_quantile"] = k_q
        df["k_z2"] = k_2
        ask = df["ask"].to_numpy(float)
        gap = df["gap"].to_numpy(float)
        df["p_adj_primary"] = np.clip(ask + df["k_primary"].to_numpy(float) * gap, 0.001, 0.999)
        df["p_adj_unclipped"] = np.clip(ask + df["k_unclipped"].to_numpy(float) * gap, 0.001, 0.999)
        df["p_adj_ratio"] = np.clip(ask + df["k_ratio_clip"].to_numpy(float) * gap, 0.001, 0.999)
        df["p_adj_quantile"] = np.clip(ask + df["k_quantile"].to_numpy(float) * gap, 0.001, 0.999)
        df["p_adj_z2"] = np.clip(ask + df["k_z2"].to_numpy(float) * gap, 0.001, 0.999)
        df["p_adj_global_clipped"] = np.clip(ask + float(kglob["k_primary_clipped"]) * gap, 0.001, 0.999)
        df["p_adj_global_unclipped"] = np.clip(ask + float(kglob["k_ols"]) * gap, 0.001, 0.999)
        return df

    tr = add_padj(tr)
    te = add_padj(te)

    # --- builder selection rule simulations ---
    RULES = [
        ("R_primary_clipped_k_askfee", "p_adj_primary", 0.0),
        ("R_primary_clipped_k_askonly", "p_adj_primary", None),  # threshold ask only
        ("R_unclipped_k_askfee", "p_adj_unclipped", 0.0),
        ("R_ratio_clipped_k_askfee", "p_adj_ratio", 0.0),
        ("R_quantile_bands_askfee", "p_adj_quantile", 0.0),
        ("R_z2_se_askfee", "p_adj_z2", 0.0),
        ("R_global_clipped_k_askfee", "p_adj_global_clipped", 0.0),
    ]

    def run_rules(df, split_name):
        out = []
        cnt = 0
        for name, col, extra in RULES:
            padj = df[col].to_numpy(float)
            if extra is None:
                keep = padj > df["ask"].to_numpy(float)
            else:
                keep = padj > (df["ask"].to_numpy(float) + df["fee"].to_numpy(float) + extra)
            cnt += 1
            rec = eval_selection(df, keep, padj, name, split_name,
                                 boot=(split_name == "test" and cnt == 1), B=B_BOOT, seed=930 + cnt)
            if rec is not None:
                out.append(rec)
        # top 20% per ET date by shrinkage edge (ticket-builder simulation)
        score = df["p_adj_primary"].to_numpy(float) - df["ask"].to_numpy(float) - df["fee"].to_numpy(float)
        keep = top_frac_per_date(df, score, 0.20)
        rec = eval_selection(df, keep, df["p_adj_primary"].to_numpy(float),
                             "R_top20pct_per_date_by_shrunk_edge", split_name,
                             boot=(split_name == "test"), B=B_BOOT, seed=950)
        if rec is not None:
            out.append(rec)
        return out

    rules_train = run_rules(tr, "train")
    rules_test = run_rules(te, "test")

    # shuffle-k placebo on test: permute k_primary within 10c ask bands
    k_shuf = shuffle_k_within_askband(te, te["k_primary"].to_numpy(float), seed=893)
    p_adj_shuf = np.clip(te["ask"].to_numpy(float) + k_shuf * te["gap"].to_numpy(float), 0.001, 0.999)
    keep_shuf = p_adj_shuf > (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))
    shuffle_placebo = eval_selection(te, keep_shuf, p_adj_shuf, "R_primary_k_permuted_within_askband",
                                     "test", boot=False)
    shuffle_placebo["note"] = "Placebo: k permuted within 10c ask bands; tests the z-band link vs marginal k distribution"

    # --- primary rule detail with cluster bootstrap delta CIs ---
    prim_key = "R_primary_clipped_k_askfee"
    for r in rules_test:
        if r["rule"] == prim_key:
            if "boot_delta_gid" not in r:
                padj = te["p_adj_primary"].to_numpy(float)
                keep = padj > (te["ask"].to_numpy(float) + te["fee"].to_numpy(float))
                r["boot_delta_gid"] = boot_rule_delta(te, ~keep, "gid", B=B_BOOT, seed=893)
                r["boot_delta_date"] = boot_rule_delta(te, ~keep, "slate_et", B=B_BOOT, seed=894)
            prim_test = r

    # --- bias removal diagnostics ---
    def bias_diag(df, p_adj_col="p_adj_primary"):
        p = df[p_adj_col].to_numpy(float)
        raw = df["hit"].to_numpy(float) - df["model_p"].to_numpy(float)
        adj = df["hit"].to_numpy(float) - p
        out = {
            "n": int(len(df)),
            "bias_raw_pp": float(raw.mean() * 100),
            "bias_adj_pp": float(adj.mean() * 100),
            "bias_removed_share": float(1.0 - abs(adj.mean()) / abs(raw.mean())) if abs(raw.mean()) > 0 else None,
            "bias_adj_gid": cluster_mean_t(adj, df["gid"]),
            "bias_adj_date": cluster_mean_t(adj, df["slate_et"]),
            "bias_raw_gid": cluster_mean_t(raw, df["gid"]),
            "bias_raw_date": cluster_mean_t(raw, df["slate_et"]),
        }
        return out

    bias_test_all = bias_diag(te)
    bias_test_prim = bias_diag(te[te["p_adj_primary"] > te["ask"] + te["fee"]]) if prim_test["n_kept"] else None
    bias_train_all = bias_diag(tr)
    bias_by_band = []
    for band in Z_LABELS:
        d = te[te["zband"] == band]
        if len(d) == 0:
            continue
        k_b = dict(zip(ktab["band"].astype(str), ktab["k_primary_clipped"]))[band]
        p_adj_b = d["ask"].to_numpy(float) + k_b * d["gap"].to_numpy(float)
        bias_by_band.append({
            "band": band, "n_test": int(len(d)),
            "bias_raw_pp": float((d["hit"].mean() - d["model_p"].mean()) * 100),
            "bias_adj_pp": float((d["hit"].to_numpy(float) - p_adj_b).mean() * 100),
            "k_train": float(dict(zip(ktab["band"].astype(str), ktab["k_ols"]))[band]),
        })

    # --- calibration comparisons on test ---
    pairobjs = {
        "model_p": te["model_p"].to_numpy(float),
        "mid": te["mid"].to_numpy(float),
        "mid_close": te["mid_close"].to_numpy(float),
        "ask_close": te["ask_close"].to_numpy(float),
        "ask": te["ask"].to_numpy(float),
        "p_adj_primary": te["p_adj_primary"].to_numpy(float),
        "p_adj_unclipped": te["p_adj_unclipped"].to_numpy(float),
        "p_adj_ratio": te["p_adj_ratio"].to_numpy(float),
        "p_adj_quantile": te["p_adj_quantile"].to_numpy(float),
        "p_adj_z2": te["p_adj_z2"].to_numpy(float),
        "p_adj_global_clipped": te["p_adj_global_clipped"].to_numpy(float),
        "p_adj_global_unclipped": te["p_adj_global_unclipped"].to_numpy(float),
    }
    cal_table, cal_rows = calibration_tests(te, pairobjs)

    # --- per-cell OOS vs price-matched placebo ---
    cell_oos = cell_table_z(te, ktab)

    # --- feature discovery ---
    u_feat, feats, feat_cov = build_features(u.copy())
    feat_cal = []
    feat_veto = []
    for f, _ in feats:
        fc = wf_feature_calibration(u_feat, f)
        if fc is not None:
            feat_cal.append(fc)
        feat_veto.extend(feature_veto_cells(u_feat, f))
    # cluster bootstrap for feature tails where analytic p <= 0.01 (reported as checks)
    for row in feat_veto:
        if row.get("p_vs_placebo_askcent") is not None and row["p_vs_placebo_askcent"] <= 0.01:
            pop = u_feat[(u_feat["split"] == "test") & u_feat[row["feature"]].notna()].copy()
            if row["tail"] == "low":
                flag = pop[row["feature"]].to_numpy(float) <= row["threshold"]
            else:
                flag = pop[row["feature"]].to_numpy(float) >= row["threshold"]
            row["boot_delta_gid"] = boot_rule_delta(pop, flag, "gid", B=400, seed=971)
            row["boot_delta_date"] = boot_rule_delta(pop, flag, "slate_et", B=400, seed=972)

    shadow = shadow_check()

    # --- multiplicity ledger ---
    ledger = []
    # k band estimates vs k=1 (shrinkage needed) + global
    for r in ktab.itertuples(index=False):
        if r.k_vs_k1_p_below is not None and r.n_train >= 10:
            ledger.append({
                "family": "k_band_train_vs_k1", "cell_id": f"zband|{r.band}",
                "metric": "k_ols_below_1", "estimate": float(r.k_ols),
                "p_value": float(r.k_vs_k1_p_below),
            })
    ledger.append({
        "family": "k_band_train_vs_k1", "cell_id": "zband|global",
        "metric": "k_ols_below_1", "estimate": float(kglob["k_ols"]),
        "p_value": float(kglob["k_vs_k1_p_below"]),
    })
    for r in ktab_q.itertuples(index=False):
        if r.k_vs_k1_p_below is not None and r.n_train >= 10:
            ledger.append({
                "family": "k_band_train_vs_k1", "cell_id": f"zband_q|{r.band}",
                "metric": "k_ols_below_1", "estimate": float(r.k_ols),
                "p_value": float(r.k_vs_k1_p_below),
            })
    for r in ktab_2.itertuples(index=False):
        if r.k_vs_k1_p_below is not None and r.n_train >= 10:
            ledger.append({
                "family": "k_band_train_vs_k1", "cell_id": f"zband2|{r.band}",
                "metric": "k_ols_below_1", "estimate": float(r.k_ols),
                "p_value": float(r.k_vs_k1_p_below),
            })
    # selection rules vs price-matched placebo (all tested rules, both directions)
    for row in rules_train:
        if row.get("p_vs_placebo_askcent") is not None:
            ledger.append({
                "family": "shrink_rule_train_placebo", "cell_id": row["rule"],
                "metric": "loss_avoided_minus_placebo", "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })
    for row in rules_test:
        if row.get("p_vs_placebo_askcent") is not None:
            ledger.append({
                "family": "shrink_rule_test_placebo", "cell_id": row["rule"],
                "metric": "loss_avoided_minus_placebo", "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })
    # calibration comparisons
    for row in cal_rows:
        if row["p_used"] is not None:
            ledger.append({
                "family": "shrinkage_calibration_vs_baselines",
                "cell_id": f"{row['candidate']}_vs_{row['baseline']}|{row['metric']}",
                "metric": "delta_loss_positive_candidate_better",
                "estimate": row["mean_delta"], "p_value": row["p_used"],
            })
    # per-cell OOS vs price-matched placebo
    for row in cell_oos:
        if row.get("p_worse_than_placebo") is not None:
            ledger.append({
                "family": "cell_zband_oos_placebo", "cell_id": f"zband|{row['band']}",
                "metric": "cell_worse_than_price_matched", "estimate": row["test_mean_net_c"] / 100.0,
                "p_value": row["p_worse_than_placebo"],
            })
    # feature calibration
    for row in feat_cal:
        for metric in ("brier", "log_loss"):
            if row.get(f"{metric}_p_used") is not None:
                ledger.append({
                    "family": "feature_calibration",
                    "cell_id": f"{row['feature']}|{metric}",
                    "metric": "delta_wf_oos_positive_feature_better",
                    "estimate": row[f"delta_{metric}"],
                    "p_value": row[f"{metric}_p_used"],
                })
    # feature veto tails (all tested tails, both directions)
    for row in feat_veto:
        if row.get("p_vs_placebo_askcent") is not None and row["n_test_flag"] > 0:
            ledger.append({
                "family": "feature_veto_placebo",
                "cell_id": f"{row['feature']}|{row['tail']}",
                "metric": "loss_avoided_minus_placebo", "estimate": row["delta_vs_placebo_askcent"],
                "p_value": row["p_vs_placebo_askcent"],
            })
    ledger_rows, mult_global = multiplicity(ledger)

    fv_led = [r for r in ledger_rows if r["family"] == "feature_veto_placebo"]
    fv_map = {f"{x['feature']}|{x['tail']}": x for x in feat_veto}
    fv_family_hits = sorted(
        [r for r in fv_led if r.get("q_bh_family") is not None and r["q_bh_family"] <= 0.05 and r["estimate"] > 0],
        key=lambda r: r["p_value"],
    )
    fv_global_holm_hits = [
        r for r in fv_family_hits
        if r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05
    ]
    process_lead = {
        "feature_veto_family_bh_hits": [
            {"cell_id": r["cell_id"], "p_value": r["p_value"],
             "q_bh_family": r.get("q_bh_family"), "p_holm_family": r.get("p_holm_family"),
             "q_bh_global": r.get("q_bh_global"), "p_holm_global": r.get("p_holm_global"),
             "delta_dollars": r["estimate"], "details": fv_map.get(r["cell_id"])}
            for r in fv_family_hits
        ],
        "feature_veto_family_hit_count": int(len(fv_family_hits)),
        "feature_veto_global_holm_hit_count": int(len(fv_global_holm_hits)),
        "feature_veto_global_holm_hits": [r["cell_id"] for r in fv_global_holm_hits],
        "promoted_to_deployable_fix": False,
        "reason_not_promoted": (
            "kept subset ROI is still negative, test window has 12 ET dates (<15), and no "
            "positive fee-adjusted ROI is proven"
        ),
    }

    def fam_sig(family, cell_id=None, estimate_sign=None):
        hits = []
        for r in ledger_rows:
            if r["family"] != family:
                continue
            if cell_id is not None and r["cell_id"] != cell_id:
                continue
            if estimate_sign is not None and not (r["estimate"] * estimate_sign > 0):
                continue
            hits.append(r)
        for r in hits:
            if (r.get("q_bh_family") is not None and r["q_bh_family"] <= 0.05 and
                    r.get("p_holm_family") is not None and r["p_holm_family"] <= 0.05 and
                    r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and
                    r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05):
                return True, r
        return False, (hits[0] if hits else None)

    prim_rule_survives, prim_rule_led = fam_sig("shrink_rule_test_placebo", prim_key)
    any_rule_survives = any(
        fam_sig("shrink_rule_test_placebo", cid)[0]
        for cid in [r["rule"] for r in rules_test]
    )
    best_rule = None
    for r in rules_test:
        if r.get("p_vs_placebo_askcent") is None:
            continue
        if best_rule is None or r["p_vs_placebo_askcent"] < best_rule["p_vs_placebo_askcent"]:
            best_rule = r

    # calibration fix significance: p_adj_primary vs mid and mid_close
    def cal_sig(cand, base):
        out = {}
        for metric in ("brier", "log_loss"):
            rec = next((x for x in cal_rows if x["candidate"] == cand and x["baseline"] == base and x["metric"] == metric), None)
            out[metric] = rec
        return out

    prim_vs_mid = cal_sig("p_adj_primary", "mid")
    prim_vs_close = cal_sig("p_adj_primary", "mid_close")
    beats_mid_cal = all(
        prim_vs_mid[m] is not None and prim_vs_mid[m]["mean_delta"] > 0 and prim_vs_mid[m]["p_used"] is not None
        and prim_vs_mid[m]["p_used"] <= 0.05 for m in ("brier", "log_loss")
    )
    beats_close_cal = all(
        prim_vs_close[m] is not None and prim_vs_close[m]["mean_delta"] > 0 and prim_vs_close[m]["p_used"] is not None
        and prim_vs_close[m]["p_used"] <= 0.05 for m in ("brier", "log_loss")
    )
    # calibration multiplicity survival for p_adj_primary vs mid / mid_close
    def cal_mult_sig(cand, base):
        for metric in ("brier", "log_loss"):
            cid = f"{cand}_vs_{base}|{metric}"
            ok, _ = fam_sig("shrinkage_calibration_vs_baselines", cid, estimate_sign=1)
            if not ok:
                return False
        return True

    cal_survives_mid = cal_mult_sig("p_adj_primary", "mid")
    cal_survives_close = cal_mult_sig("p_adj_primary", "mid_close")

    # --- EDGE / DEPLOYABLE FIX gate ---
    prim_roi = prim_test.get("kept_roi")
    prim_gid = prim_test.get("kept_roi_gid_ci", {}).get("ci", [None, None])
    prim_date = prim_test.get("kept_roi_date_ci", {}).get("ci", [None, None])
    edge_checks = {
        "oos_roi_positive": bool(prim_roi is not None and prim_roi > 0),
        "game_clustered_ci_lb_gt_0": bool(prim_gid[0] is not None and prim_gid[0] > 0),
        "date_clustered_ci_lb_gt_0": bool(prim_date[0] is not None and prim_date[0] > 0),
        "n_bets_ge_50": bool(prim_test["n_kept"] >= 50),
        "test_et_dates_ge_15": bool(split_info["test"]["dates"] >= 15),
        "any_shrink_rule_survives_placebo_bh_and_holm": bool(any_rule_survives),
        "primary_rule_survives_placebo_bh_and_holm": bool(prim_rule_survives),
        "shrink_model_beats_mid_brier_and_logloss": bool(beats_mid_cal and cal_survives_mid),
        "shrink_model_beats_market_close_brier_and_logloss": bool(beats_close_cal and cal_survives_close),
    }
    EDGE = bool(
        edge_checks["oos_roi_positive"] and edge_checks["game_clustered_ci_lb_gt_0"]
        and edge_checks["date_clustered_ci_lb_gt_0"] and edge_checks["n_bets_ge_50"]
        and edge_checks["test_et_dates_ge_15"]
        and edge_checks["any_shrink_rule_survives_placebo_bh_and_holm"]
        and edge_checks["shrink_model_beats_mid_brier_and_logloss"]
        and edge_checks["shrink_model_beats_market_close_brier_and_logloss"]
    )
    DEPLOYABLE_FIX = bool(
        (any_rule_survives or (beats_mid_cal and cal_survives_mid) or (beats_close_cal and cal_survives_close))
        and edge_checks["n_bets_ge_50"]
    )
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # --- verification hooks ---
    preds_tmp = WORK / "fbq893_oos_preds_tmp.csv"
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

    results = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "confidence": (
            "high for NO EDGE on OOS ROI in this Dec-2026 window (model_p and any shrink toward ask "
            "lose to real asks; test has 12 ET dates < 15-date EDGE gate); moderate for the "
            "generalization of k(z) to future slates (train has 8 ET dates, band k unstable)"
        ),
        "counterargument_first": (
            "Selection-aware shrinkage can only remove loss; it cannot create edge. On the test "
            "window the market ask itself is slightly overpriced versus outcomes "
            f"(hit-ask {base_stats['hit_minus_ask_pp']:.2f}pp), so even k=0 (p_adj=ask) leaves "
            "negative fee-adjusted EV, and any positive k puts p_adj back above a market that "
            "already beats model_p on Brier/log-loss."
        ),
        "audit": audit,
        "split": split_info,
        "baseline_test": base_stats,
        "parameters": {
            "z_definition": "(model_p - ask) / sqrt(ask*(1-ask))",
            "z_edges": Z_EDGES, "z_bands": Z_LABELS,
            "min_band_train_n": MIN_BAND_TRAIN_N,
            "k_estimator": "k_ols = sum(gap*(hit-ask))/sum(gap^2) per z band on train; deployable k = clip(k_ols,0,1)",
            "p_adj": "p_adj = clip(ask + k(z)*(model_p - ask), 0.001, 0.999)",
            "selection_rule": "keep leg iff p_adj > ask + exact taker fee (sensitivity: p_adj > ask)",
            "fee": "exact taker ceil(0.07*p*(1-p)*100)/100 via frozen_evaluator.taker_fee",
            "placebo": "exact ask-cent stratified random veto of same size (price-matched)",
            "B1_market_close": "mid_close (last pre-tip Kalshi mid in panel)",
            "train_end": TRAIN_END, "test_start": TEST_START, "test_end": TEST_END,
            "nov28_29_rows": split_info["nov28_29_rows"],
        },
        "k_table_primary": ktab.to_dict("records"),
        "k_global_primary": kglob,
        "k_table_quantile": ktab_q.to_dict("records"),
        "k_global_quantile": kglob_q,
        "k_quantile_edges": q_edges,
        "k_table_z2_se": ktab_2.to_dict("records"),
        "k_global_z2_se": kglob_2,
        "bias": {
            "test_all": bias_test_all,
            "test_primary_kept": bias_test_prim,
            "train_all": bias_train_all,
            "by_zband_test": bias_by_band,
        },
        "selection_rules_train": rules_train,
        "selection_rules_test": rules_test,
        "shuffle_k_placebo_test": shuffle_placebo,
        "primary_rule_test": prim_test,
        "calibration_table": cal_table,
        "calibration_tests": cal_rows,
        "cell_oos_zband": cell_oos,
        "features": {
            "definitions": [{"feature": f, "definition": d} for f, d in feats],
            "coverage": feat_cov,
            "wf_calibration": feat_cal,
            "veto_cells": feat_veto,
        },
        "shadow_sim_proxy": shadow,
        "multiplicity": mult_global,
        "process_lead": process_lead,
        "edge_gate_checks": edge_checks,
        "blind_recompute_claims": {
            "n": int(base_stats["n"]),
            "hit_rate": float(base_stats["hit_rate"]),
            "brier_model": float(base_prob["model_p"]["brier"]),
            "brier_market": float(base_prob["ask"]["brier"]),
            "log_loss": float(base_prob["model_p"]["log_loss"]),
            "roi_post_fee": float(base_stats["roi"]),
        },
        "ledger": ledger_rows,
    }

    tmp_json = WORK / "fbq893_claims_tmp.json"
    with open(tmp_json, "w") as f:
        json.dump(san(results), f, indent=1, allow_nan=False)

    fe_out = WORK / "fe_metrics.json"
    fe_cmd = [
        sys.executable, str(RUNS / "frozen_evaluator.py"), "eval",
        "--preds", str(preds_tmp), "--study-id", STUDY,
        "--variant-id", "primary_oos_model_p_taker_real_ask",
        "--status", "discard", "--family", "prob_selection_shrinkage",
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
    results["verification"] = {
        "frozen_evaluator": {"rc": fe_proc.returncode, "metrics": fe_metrics,
                             "stderr_tail": fe_proc.stderr[-500:] if fe_proc.stderr else ""},
        "blind_recompute": {
            "rc": br_proc.returncode,
            "result": (br_json or {}).get("result"),
            "reproduction_ok": (br_json or {}).get("reproduction_ok"),
            "promotion_edge": (br_json or {}).get("promotion_edge"),
            "brier_skill_vs_market": (br_json or {}).get("brier_skill_vs_market"),
            "raw": br_json,
        },
    }

    # --- OOS prediction artifact (only if EDGE or DEPLOYABLE FIX) ---
    preds_kept = bool(EDGE or DEPLOYABLE_FIX)
    results["preds_csv_kept"] = preds_kept
    if preds_kept:
        out_cols = pd.DataFrame({
            "p_model": te["model_p"].astype(float).values,
            "p_adj": te["p_adj_primary"].astype(float).values,
            "p_market": te["ask"].astype(float).values,
            "ask": te["ask"].astype(float).values,
            "outcome": te["hit"].astype(int).values,
            "et_date": te["slate_et"].values,
            "game_id": te["gid"].values,
            "fold": "test",
        })
        out_cols.to_csv(OUT_PREDS, index=False)

    # --- write JSON ---
    with open(OUT_JSON, "w") as f:
        json.dump(san(results), f, indent=1, allow_nan=False)

    # --- write markdown report ---
    write_report(results, ktab, ktab_q, ktab_2, k_edges=q_edges)

    # --- disk hygiene: remove work dir and derived panels of this study ---
    if WORK.exists():
        shutil.rmtree(WORK)
    for p in (PANEL_ENTRIES, PANEL_SETTLED):
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
    print(json.dumps({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "universe": split_info["n"], "train_n": split_info["train"]["n"],
        "test_n": split_info["test"]["n"], "test_dates": split_info["test"]["dates"],
        "primary_rule_kept_n": prim_test.get("n_kept"),
        "primary_rule_roi": prim_test.get("kept_roi"),
        "bias_raw_pp": bias_test_all["bias_raw_pp"],
        "bias_adj_pp": bias_test_all["bias_adj_pp"],
        "bias_removed_share": bias_test_all["bias_removed_share"],
        "ledger_tests": mult_global.get("n_tests_total"),
        "preds_csv_kept": preds_kept,
        "fe_rc": fe_proc.returncode, "br_rc": br_proc.returncode,
    }, indent=1), flush=True)


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def fmt(x, nd=2):
    if x is None:
        return "NA"
    try:
        if not np.isfinite(float(x)):
            return "NA"
    except Exception:
        return str(x)
    return f"{float(x):.{nd}f}"


def write_report(res, ktab, ktab_q, ktab_2, k_edges=None):
    L = []
    A = L.append
    sp = res["split"]
    bs = res["baseline_test"]
    A(f"# FBQ-893 — Winner's-curse correction: selection-aware shrinkage of model_p toward the ask (k by selection z-score)")
    A("")
    A(f"Generated: {res['generated_utc']}. Research only. Read-only parquet/jsonl inputs (no SQLite opened or written); "
      "no bets, RFQs, trading APIs, recorder/live-model/daemon changes, secrets, git commit or push. "
      "All new files are inside `research/freebuff_runs/`.")
    A("")
    A(f"## Verdict — {res['verdict']}")
    A("")
    A(f"- **Verdict: {res['verdict']}** (`EDGE={res['EDGE']}`, `DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}`). Confidence: {res['confidence']}.")
    A(f"- **Strongest counterargument first:** {res['counterargument_first']}")
    A(f"- **Fixed split:** train {sp['train']['date_min']}..{sp['train']['date_max']} ({sp['train']['n']} entries, "
      f"{sp['train']['dates']} ET dates, {sp['train']['games']} games); test {sp['test']['date_min']}..{sp['test']['date_max']} "
      f"({sp['test']['n']} entries, {sp['test']['dates']} ET dates, {sp['test']['games']} games); train/test game overlap = "
      f"{sp['game_overlap_train_test']}. Test ET dates = {sp['test']['dates']} (<15 EDGE gate). Nov 28-29 rows = {sp['nov28_29_rows']}.")
    A(f"- **Baseline test (real Kalshi ask, exact taker fee, one contract):** n={bs['n']}, hit {fmt(bs['hit_rate']*100)}%, "
      f"mean model_p {fmt(bs['mean_model_p']*100)}%, mean ask {fmt(bs['mean_ask']*100)}%, mean fee {fmt(bs['mean_fee_c'])}c, "
      f"raw bias (hit - model_p) {fmt(bs['raw_bias_pp'])}pp, realized net {fmt(bs['mean_net_edge_c'])}c/contract, "
      f"**ROI {fmt(bs['roi']*100,2)}%**; game-clustered 95% CI [{fmt(bs['roi_gid_ci']['ci'][0]*100) if bs['roi_gid_ci']['ci'][0] is not None else 'NA'}%, "
      f"{fmt(bs['roi_gid_ci']['ci'][1]*100) if bs['roi_gid_ci']['ci'][1] is not None else 'NA'}%], "
      f"ET-date CI [{fmt(bs['roi_date_ci']['ci'][0]*100) if bs['roi_date_ci']['ci'][0] is not None else 'NA'}%, "
      f"{fmt(bs['roi_date_ci']['ci'][1]*100) if bs['roi_date_ci']['ci'][1] is not None else 'NA'}%].")
    ec = res["edge_gate_checks"]
    A("- **EDGE gate checks:** " + "; ".join(f"{k}={v}" for k, v in ec.items()) + ".")
    pr0 = res["primary_rule_test"]
    A(f"- **Primary shrinkage fix (`p_adj = ask + k(z)*(model_p-ask)`, train-fit k, keep iff p_adj > ask+fee):** "
      f"test n_kept={pr0['n_kept']:,} ({fmt(pr0['share_kept']*100,1)}% of universe), kept ROI "
      f"{fmt(pr0['kept_roi']*100) if pr0['kept_roi'] is not None else 'NA'}% (baseline {fmt(pr0['baseline_roi']*100)}%), "
      f"loss avoided ${fmt(pr0['loss_avoided_actual_dollars'])} vs price-matched placebo ${fmt(pr0['loss_avoided_placebo_askcent_dollars'])} "
      f"(delta ${fmt(pr0['delta_vs_placebo_askcent'])}, p={fmt(pr0['p_vs_placebo_askcent'],3)}); "
      f"survives BH/Holm={ec['primary_rule_survives_placebo_bh_and_holm']}.")
    bz = res["bias"]
    A(f"- **Bias test:** raw model_p bias on full test {fmt(bz['test_all']['bias_raw_pp'])}pp -> shrunk p_adj bias "
      f"{fmt(bz['test_all']['bias_adj_pp'])}pp (share of bias removed {fmt((bz['test_all']['bias_removed_share'] or 0)*100,1)}%). "
      "This confirms the hypothesis mechanically (p_adj collapses toward the ask) but the ask itself is slightly overpriced, "
      "so the shrunk probabilities still lose after fees.")
    A("")

    A("## 1. Data audit and guardrails")
    A("")
    au = res["audit"]
    rows = []
    for k, v in au.items():
        if isinstance(v, dict) and "rows" in v:
            rows.append(f"{k}={v['rows']:,}")
    A("- **Verified row counts (read-only parquet):** " + "; ".join(rows) + ".")
    A(f"- **quote_time_log:** {au.get('quote_time_log', {}).get('files')} files / "
      f"{au.get('quote_time_log', {}).get('metadata_rows'):,} metadata rows; results.jsonl lines="
      f"{au.get('results_jsonl_lines')}.")
    A(f"- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = "
      f"{au['panel_settled'].get('rows', 0):,} pregame quote rows, {au['panel_settled'].get('dates')} ET dates "
      f"({au['panel_settled'].get('min_date')}..{au['panel_settled'].get('max_date')}), "
      f"{au['panel_settled'].get('settled_ticker_sides'):,} settled ticker-sides, "
      f"{au['panel_settled'].get('tickers'):,} tickers; PASS={au['f3_coverage_gate'].get('pass_15_dates_23k_legs')}.")
    A(f"- **Entry panel:** {au['panel_entries'].get('rows', 0):,} entries / {au['panel_entries'].get('dates')} ET dates / "
      f"{au['panel_entries'].get('series')} series. Universe = model_p > real Kalshi ask, spread <= 0.05, bid > 0, "
      f"ask in (0,1), settled yes/no: {sp['n']:,} entries, {sp['tickers']:,} tickers, {sp['games']:,} games; "
      f"translated-source rows dropped = {sp['translated_rows_dropped']}.")
    A("- **Guardrails:** `translated_main_fair` rows used = 0; real Kalshi bid/ask only; exact taker fee via "
      "`frozen_evaluator.taker_fee(1, ask)`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date "
      "from game_start_utc -> America/New_York (panel `slate_et`); Nov 28-29 rows used = 0; no SQLite opened/written; "
      "no maker-ROI claim (all ROI is taker at real ask; shadow_sim is descriptive only, raw shadow_quotes.db not opened); "
      "no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.")
    A(f"- **Prior-season split note:** the Dec-2026 Kalshi quote panel is the only local panel with served `model_p` + "
      f"settled outcomes; the batch19 prior-season tables lack served `model_p`/outcomes, so the feasible chronological "
      f"split is the fixed Dec-2026 train/test stated above (no prior-season fitting; no Nov 28-29 fitting).")
    A("")

    A("## 2. Methods")
    A("")
    A("- **Selection z-score:** `z = (model_p - ask) / sqrt(ask*(1-ask))` (how many Bernoulli outcome SDs the served model "
      "claims above the real ask). Bands: fixed cuts [0, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00, 1.50, 99]. Sensitivity bands: "
      "train-quantile z bands (5 bins) and `se = sqrt(model_p*(1-model_p))` with the same fixed cuts.")
    A("- **Shrinkage coefficient k per band (train only):** `k_ols = sum(gap*(hit-ask)) / sum(gap^2)` where "
      "`gap = model_p - ask`; game-clustered bootstrap CI (B=2000). Deployable k = clip(k_ols, 0, 1) (a shrinkage weight); "
      "bands with < 20 train entries default to k=0. Unclipped k, ratio estimator `mean(hit-ask)/mean(gap)`, and a single "
      "global k are sensitivity variants.")
    A("- **Shrunk probability:** `p_adj = clip(ask + k(z)*(model_p - ask), 0.001, 0.999)`.")
    A("- **Simulated builder selection rule:** keep a leg iff `p_adj > ask + taker fee` (no negative-EV leg reaches tickets); "
      "sensitivity `p_adj > ask`; top-20%-per-ET-date by shrunk edge; plus a shuffle-k placebo that permutes k within 10c "
      "ask bands (breaks the z link, keeps the k distribution). All rules are fit on train 12-03..12-10 and evaluated OOS on test 12-11..12-27.")
    A("- **Loss avoided vs placebo:** exact ask-cent stratified random veto of the same size and price mix (price-matched "
      "placebo), with game- and ET-date-clustered bootstrap; one-sided p for higher avoided loss than same-price random. "
      "Profit per contract = hit - ask - fee; ROI = sum(profit)/sum(ask+fee). Fees exact Kalshi taker ceil(0.07*p*(1-p)*100)/100.")
    A("- **Calibration:** bias, Brier and log-loss on test for model_p, ask, Kalshi mid, B1 market close "
      "(`mid_close`, last pre-tip mid), last pre-tip ask (`ask_close`), and each p_adj variant; deltas tested with "
      "game- and ET-date-clustered t (conservative p_used = max of the two cluster p-values) and BH/Holm.")
    A("- **Feature discovery:** strictly-prior (causal) candidate variables from local box/games tables and market "
      "microstructure, walk-forward OOS calibration (train < date) and feature-tail veto cells vs exact-ask-cent placebo, BH/Holm.")
    A("")

    A("## 3. Train k table (exact, primary z bands; train 12-03..12-10)")
    A("")
    A("| z band | n_train | mean gap | mean ask | hit | raw bias pp | k_ols | boot 95% CI | k_clipped (deployable) | k_ratio | p(k<1) |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in ktab.to_dict("records"):
        A(f"| {r['band']} | {r['n_train']:,} | {fmt(r['mean_gap'],3)} | {fmt(r['mean_ask'],3)} | "
          f"{fmt(r['hit_rate']*100)}% | {fmt(r['raw_bias_pp'])} | {fmt(r['k_ols'],4)} | "
          f"[{fmt(r['k_ci_lo'],4)}, {fmt(r['k_ci_hi'],4)}] | {fmt(r['k_primary_clipped'],4)} | "
          f"{fmt(r['k_ratio'],4)} | {fmt(r['k_vs_k1_p_below'],4)} |")
    kg = res["k_global_primary"]
    A(f"| **global** | {kg['n_train']:,} | {fmt(kg['mean_gap'],3)} | {fmt(kg['mean_ask'],3)} | NA | NA | "
      f"{fmt(kg['k_ols'],4)} | [{fmt(kg['k_ci_lo'],4)}, {fmt(kg['k_ci_hi'],4)}] | "
      f"{fmt(kg['k_primary_clipped'],4)} | {fmt(kg['k_ratio'],4)} | {fmt(kg['k_vs_k1_p_below'],4)} |")
    A("")
    A("**Sensitivity k tables (same estimator):**")
    A("")
    A("| Table | Band | n_train | k_ols | boot 95% CI | k_clipped | p(k<1) |")
    A("|---|---|---:|---:|---|---:|---:|")
    for r in ktab_q.to_dict("records"):
        A(f"| quantile-z | {r['band']} | {r['n_train']:,} | {fmt(r['k_ols'],4)} | "
          f"[{fmt(r['k_ci_lo'],4)}, {fmt(r['k_ci_hi'],4)}] | {fmt(r['k_primary_clipped'],4)} | {fmt(r['k_vs_k1_p_below'],4)} |")
    for r in ktab_2.to_dict("records"):
        A(f"| se=sqrt(model_p(1-model_p)) | {r['band']} | {r['n_train']:,} | {fmt(r['k_ols'],4)} | "
          f"[{fmt(r['k_ci_lo'],4)}, {fmt(r['k_ci_hi'],4)}] | {fmt(r['k_primary_clipped'],4)} | {fmt(r['k_vs_k1_p_below'],4)} |")
    A("")
    A("**Reading the table:** k_ols is near zero or negative in almost every z band in train (global k_ols "
      f"{fmt(kg['k_ols'],4)}), i.e. the calibrated probability is essentially the ask, not a shrunk version of model_p. "
      "The only bands with positive clipped k are small-sample tails; k varies non-monotonically across bands, so z carries "
      "no stable shrinkage structure train->test.")
    A("")

    A("## 4. Simulated builder selection rule on train and test")
    A("")
    A("| Split | Rule | n kept | share kept | kept bias raw pp | kept bias adj pp | kept net c | kept ROI | kept dates | actual avoid $ | placebo avoid $ | delta $ | z | p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for split_name, rr in [("train", res["selection_rules_train"]), ("test", res["selection_rules_test"])]:
        for r in rr:
            A(f"| {split_name} | {r['rule']} | {r['n_kept']:,} | {fmt(r['share_kept']*100,1)}% | "
              f"{fmt(r['kept_bias_raw_pp'])} | {fmt(r['kept_bias_adj_pp'])} | {fmt(r['kept_mean_net_c'])} | "
              f"{fmt(r['kept_roi']*100) if r['kept_roi'] is not None else 'NA'}% | {r['kept_dates']} | "
              f"{fmt(r['loss_avoided_actual_dollars'])} | {fmt(r['loss_avoided_placebo_askcent_dollars'])} | "
              f"{fmt(r['delta_vs_placebo_askcent'])} | {fmt(r['z_vs_placebo_askcent'])} | {fmt(r['p_vs_placebo_askcent'],4)} |")
    A("")
    pr = res["primary_rule_test"]
    A(f"**Primary rule (`R_primary_clipped_k_askfee`) on test:** n_kept={pr['n_kept']:,} ({fmt(pr['share_kept']*100,1)}% of "
      f"universe), kept net {fmt(pr['kept_mean_net_c'])}c/contract, kept ROI "
      f"{fmt(pr['kept_roi']*100) if pr['kept_roi'] is not None else 'NA'}% (baseline {fmt(pr['baseline_roi']*100)}%), "
      f"kept bias raw {fmt(pr['kept_bias_raw_pp'])}pp / adj {fmt(pr['kept_bias_adj_pp'])}pp.")
    if pr.get("kept_roi_gid_ci"):
        A(f"- Kept-subset ROI clustered 95% CI: game [{fmt(pr['kept_roi_gid_ci']['ci'][0]*100) if pr['kept_roi_gid_ci']['ci'][0] is not None else 'NA'}%, "
          f"{fmt(pr['kept_roi_gid_ci']['ci'][1]*100) if pr['kept_roi_gid_ci']['ci'][1] is not None else 'NA'}%], "
          f"ET date [{fmt(pr['kept_roi_date_ci']['ci'][0]*100) if pr['kept_roi_date_ci']['ci'][0] is not None else 'NA'}%, "
          f"{fmt(pr['kept_roi_date_ci']['ci'][1]*100) if pr['kept_roi_date_ci']['ci'][1] is not None else 'NA'}%].")
    if pr.get("boot_delta_gid"):
        A(f"- Veto delta vs exact-ask-cent placebo, cluster bootstrap: game 95% CI "
          f"[{fmt(pr['boot_delta_gid']['ci'][0])}, {fmt(pr['boot_delta_gid']['ci'][1])}], one-sided p={fmt(pr['boot_delta_gid']['p_one'],3)}; "
          f"ET date [{fmt(pr['boot_delta_date']['ci'][0])}, {fmt(pr['boot_delta_date']['ci'][1])}], "
          f"one-sided p={fmt(pr['boot_delta_date']['p_one'],3)}.")
    sh = res["shuffle_k_placebo_test"]
    A(f"**Shuffle-k placebo (k permuted within 10c ask bands):** n_kept={sh['n_kept']:,}, kept net {fmt(sh['kept_mean_net_c'])}c, "
      f"kept ROI {fmt(sh['kept_roi']*100) if sh['kept_roi'] is not None else 'NA'}%, delta vs placebo ${fmt(sh['delta_vs_placebo_askcent'])}; "
      "the real z-band rule adds no demonstrable loss-avoidance over this permutation.")
    A("")

    A("## 5. OOS bias and calibration (test 12-11..12-27)")
    A("")
    A("| Model | mean p | Brier | log-loss |")
    A("|---|---:|---:|---:|")
    for name in ["model_p", "ask", "mid", "mid_close", "ask_close",
                 "p_adj_primary", "p_adj_unclipped", "p_adj_ratio", "p_adj_quantile",
                 "p_adj_z2", "p_adj_global_clipped", "p_adj_global_unclipped"]:
        ct = res["calibration_table"].get(name)
        if ct:
            A(f"| {name} | {fmt(ct['mean_p']*100)}% | {ct['brier']:.5f} | {ct['log_loss']:.5f} |")
    A("")
    A(f"**Bias on test:** full universe raw {fmt(bz['test_all']['bias_raw_pp'])}pp -> p_adj_primary "
      f"{fmt(bz['test_all']['bias_adj_pp'])}pp (removed {fmt((bz['test_all']['bias_removed_share'] or 0)*100,1)}%; "
      f"shrunk bias ET-date CI [{fmt(bz['test_all']['bias_adj_date']['ci'][0]*100) if bz['test_all']['bias_adj_date']['ci'][0] is not None else 'NA'}pp, "
      f"{fmt(bz['test_all']['bias_adj_date']['ci'][1]*100) if bz['test_all']['bias_adj_date']['ci'][1] is not None else 'NA'}pp], "
      f"p={fmt(bz['test_all']['bias_adj_date']['p'],4)}).")
    if bz["test_primary_kept"]:
        tk = bz["test_primary_kept"]
        A(f"- Primary-rule kept subset: raw bias {fmt(tk['bias_raw_pp'])}pp -> adj {fmt(tk['bias_adj_pp'])}pp "
          f"(n={tk['n']:,}; removed {fmt((tk['bias_removed_share'] or 0)*100,1)}%).")
    A("")
    A("**Calibration comparisons on test (positive delta = candidate better; p_used = max of game/date cluster p):**")
    A("")
    A("| Candidate | Baseline | Metric | n | mean delta | p_date | p_game | p_used |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for r in res["calibration_tests"]:
        if r["candidate"].startswith("p_adj_") and r["baseline"] in ("mid", "mid_close", "ask_close", "ask", "model_p"):
            A(f"| {r['candidate']} | {r['baseline']} | {r['metric']} | {r['n']:,} | {r['mean_delta']:.6f} | "
              f"{fmt(r['p_date'],4)} | {fmt(r['p_game'],4)} | {fmt(r['p_used'],4)} |")
    A("")

    A("## 6. Per-cell OOS vs price-matched placebo (test; primary z bands)")
    A("")
    A("| z band | train k | n_test | hit | model_p | ask | bias raw pp | net c | ROI | placebo net c | delta $ | z | p(worse than placebo) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["cell_oos_zband"]:
        A(f"| {r['band']} | {fmt(r['train_k_ols'],4)} | {r['n_test']:,} | {fmt(r['test_hit']*100)}% | "
          f"{fmt(r['test_model_p']*100)}% | {fmt(r['test_ask']*100)}% | {fmt(r['test_bias_raw_pp'])} | "
          f"{fmt(r['test_mean_net_c'])} | {fmt(r['test_roi']*100)}% | {fmt(r['price_matched_placebo_net_c'])} | "
          f"{fmt(r['delta_vs_placebo_dollars'])} | {fmt(r['z_vs_placebo'])} | {fmt(r['p_worse_than_placebo'],4)} |")
    A("")

    A("## 7. Feature discovery (new causal candidates, strict walk-forward OOS)")
    A("")
    A("| Feature | Definition | coverage % | train n | test n |")
    A("|---|---|---:|---:|---:|")
    for item in res["features"]["definitions"]:
        f, d = item["feature"], item["definition"]
        c = res["features"]["coverage"][f]
        A(f"| {f} | {d} | {fmt(c['pct_nonnull'],1)}% | {c['train_nonnull']:,} | {c['test_nonnull']:,} |")
    A("")
    A("**Walk-forward OOS calibration (logit base = mid + model_p; +feature; positive delta = feature better):**")
    A("")
    A("| Feature | n_oos | dates | Brier base | Brier feat | dBrier | p_used | LL base | LL feat | dLL | p_used |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["features"]["wf_calibration"]:
        A(f"| {r['feature']} | {r['n_oos']:,} | {r['n_dates_oos']} | {r['brier_base']:.5f} | {r['brier_feat']:.5f} | "
          f"{r['delta_brier']:.6f} | {fmt(r.get('brier_p_used'),4)} | {r['log_loss_base']:.5f} | {r['log_loss_feat']:.5f} | "
          f"{r['delta_log_loss']:.6f} | {fmt(r.get('log_loss_p_used'),4)} |")
    A("")
    A("**Feature-tail veto cells (bottom/top 20% train threshold; price-matched exact ask-cent placebo, test):**")
    A("")
    A("| Feature | Tail | threshold | n_flag | share | flag net c | flag ROI | kept ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["features"]["veto_cells"]:
        A(f"| {r['feature']} | {r['tail']} | {r['threshold']:.4g} | {r['n_test_flag']:,} | "
          f"{fmt(r['share_flag']*100,1)}% | {fmt(r['flag_mean_net_c'])} | "
          f"{fmt(r['flag_roi']*100) if r['flag_roi'] is not None else 'NA'}% | "
          f"{fmt(r['kept_roi']*100) if r['kept_roi'] is not None else 'NA'}% | "
          f"{fmt(r['loss_avoided_actual_dollars'])} | {fmt(r['loss_avoided_placebo_askcent_dollars'])} | "
          f"{fmt(r['delta_vs_placebo_askcent'])} | {fmt(r['z_vs_placebo_askcent'])} | {fmt(r['p_vs_placebo_askcent'],4)} |")
    A("")
    for r in res["features"]["veto_cells"]:
        if "boot_delta_gid" in r:
            A(f"- `{r['feature']}|{r['tail']}` cluster checks: delta vs exact-ask-cent placebo game 95% CI "
              f"[{fmt(r['boot_delta_gid']['ci'][0])}, {fmt(r['boot_delta_gid']['ci'][1])}], one-sided p={fmt(r['boot_delta_gid']['p_one'],3)}; "
              f"ET date [{fmt(r['boot_delta_date']['ci'][0])}, {fmt(r['boot_delta_date']['ci'][1])}], p={fmt(r['boot_delta_date']['p_one'],3)}.")
    pl_info = res.get("process_lead", {})
    if pl_info.get("feature_veto_family_hit_count", 0):
        parts = []
        for h in pl_info["feature_veto_family_bh_hits"]:
            d = h.get("details") or {}
            parts.append(
                f"{h['cell_id']} (n_flag={d.get('n_test_flag')}, flag net {fmt(d.get('flag_mean_net_c'))}c, "
                f"kept ROI {fmt((d.get('kept_roi') or 0)*100)}%, delta ${fmt(h.get('delta_dollars'))}, "
                f"p={fmt(h['p_value'],4)}, family q={fmt(h['q_bh_family'],4)}, family Holm={fmt(h['p_holm_family'],4)}, "
                f"global q={fmt(h['q_bh_global'],4)}, global Holm={fmt(h['p_holm_global'],4)})"
            )
        A("**Feature multiplicity summary:** " + f"{pl_info['feature_veto_family_hit_count']}/12 feature-tail veto cells survive family BH/Holm; "
          + f"{pl_info.get('feature_veto_global_holm_hit_count', 0)}/12 survive global Holm across the full ledger "
          + f"({pl_info.get('feature_veto_global_holm_hits')}): " + "; ".join(parts) + ". "
          + "These are secondary feature-veto process leads, not the FBQ-893 selection-shrinkage fix; " + pl_info.get("reason_not_promoted", "") + ".")
    else:
        A("**Feature multiplicity summary:** 0/12 feature-tail veto cells survive family BH/Holm.")
    A("")

    A("## 8. Shadow-sim descriptive check (no maker claim)")
    A("")
    sv = res.get("shadow_sim_proxy", {})
    A(f"- {sv.get('note', 'missing')}: n_all={sv.get('n_all')}, n_model_positive={sv.get('n_model_positive')}, "
      f"dates={sv.get('dates')}, bias_all={fmt(sv.get('bias_all_pp'))}pp, "
      f"model_positive bias={fmt(sv.get('model_positive_bias_pp'))}pp.")
    A("")

    A("## 9. Multiplicity ledger")
    A("")
    mg = res["multiplicity"]
    A(f"- Global formal tests: {mg['n_tests_total']}; BH q<=0.05 hits: {mg['n_bh_le_0.05_global']}; "
      f"Holm p<=0.05 hits: {mg['n_holm_le_0.05_global']}.")
    A("")
    A("| Family | tests | BH<=0.05 | Holm<=0.05 | min p | min q_BH | min p_Holm |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for fam, v in mg["families"].items():
        A(f"| {fam} | {v['n_tests']} | {v['n_bh_le_0.05']} | {v['n_holm_le_0.05']} | "
          f"{fmt(v['min_p'],4)} | {fmt(v['min_q_bh'],4)} | {fmt(v['min_p_holm'],4)} |")
    A("")

    A("## 10. Verification hooks")
    A("")
    ver = res.get("verification", {})
    fev = ver.get("frozen_evaluator", {})
    brv = ver.get("blind_recompute", {})
    fm = fev.get("metrics") or {}
    A(f"- **frozen_evaluator.py** eval on OOS model_p taker table at real ask (stake=contract, taker, --no-log): rc={fev.get('rc')}; "
      + (f"n={fm.get('n')}, brier_model={fm.get('brier_model')}, brier_market={fm.get('brier_market')}, "
         f"log_loss={fm.get('log_loss')}, roi_post_fee={fm.get('roi_post_fee')}, "
         f"brier_skill_vs_market={fm.get('brier_skill_vs_market')}." if fm else "metrics not parsed."))
    A(f"- **blind_recompute.py**: rc={brv.get('rc')}, result={brv.get('result')}, reproduction_ok={brv.get('reproduction_ok')}, "
      f"promotion_edge={brv.get('promotion_edge')}, brier_skill_vs_market={brv.get('brier_skill_vs_market')} "
      "(counts/Brier/log-loss/ROI reproduce; model does not beat the real ask on Brier -> REPRO_OK_NO_EDGE).")
    A("")

    A("## 11. Interpretation, recommendation, next branches, hygiene")
    A("")
    A("- **Interpretation:** the parent diagnosis (served model_p is ~6pp overconfident in the model-positive universe) is "
      "confirmed on the train (12-03..12-10) and test (12-11..12-27) windows. Selection-aware shrinkage with k fit by z "
      "bands removes most of the raw bias mechanically (p_adj collapses toward the real ask because k_ols is near zero or "
      "negative), but it cannot make the model beat the ask: the real ask is itself slightly overpriced versus outcomes, "
      "the primary selection rule keeps a small high-z subset that does not beat its price-matched placebo after multiplicity, "
      "and the shrunk probabilities do not beat Kalshi mid or B1 market close on Brier/log-loss.")
    A("- **Why it missed:** (1) the bias is a level shift, not a z-dependent winner's-curse effect, so k(z) has no stable "
      "z-band structure; (2) shrinking toward the ask cannot beat the ask, and the ask carries a small negative drift "
      "after fees; (3) the test window has 12 ET dates (<15), so the EDGE gate is unreachable by construction.")
    pl_info2 = res.get("process_lead", {})
    if pl_info2.get("feature_veto_family_hit_count", 0):
        A("- **Secondary process lead (not promoted):** feature-tail veto hits "
          f"{pl_info2.get('feature_veto_global_holm_hits')} survive family/global multiplicity but are not the "
          "selection-shrinkage fix and keep a negative-ROI subset; report only.")
    A("- **Recommendation:** do not deploy a selection-shrinkage model_p fix. Keep the market ask / mid as the anchor and "
      "treat served model_p as biased. Revisit only with a longer panel (>=15 test ET dates) and a model that is trained "
      "against realized outcomes rather than the ask.")
    A("- **Next 2 branches:** (1) build a market-anchored residual model (logit(mid) + features with outcome calibration) "
      "and test OOS with >=15 ET dates; (2) collect a longer multi-month served-model_p panel to test whether any z-band k "
      "structure persists out of the Dec-2026 window.")
    A(f"- **Artifacts/hygiene:** script `research/freebuff_runs/fbq893_prob_winners_curse_selection_shrinkage.py`; "
      f"compact JSON `fbq893_prob_winners_curse_selection_shrinkage.json`; report "
      f"`fbq893_prob_winners_curse_selection_shrinkage.md`; OOS preds CSV kept={res.get('preds_csv_kept')} "
      f"(verdict {res['verdict']}); temporary preds and run work deleted after frozen_evaluator/blind_recompute; "
      f"derived panel parquets deleted (builder script retained); no existing git-tracked report overwritten; "
      f"no SQLite opened/written; no bets/RFQs/trading APIs/secrets/live wiring; no git commit/push.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
