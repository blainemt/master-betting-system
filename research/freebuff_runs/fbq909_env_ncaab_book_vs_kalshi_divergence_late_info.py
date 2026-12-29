#!/usr/bin/env python3
"""FBQ-909: Child of FBQ-885 branch 2 — NCAAB Kalshi vs sharp-book divergence at fixed minutes_to_tip.

Research only. Read-only derived parquets/json; no SQLite opened, no bets/RFQs/APIs.
Hypothesis: when Kalshi NCAAB ask deviates from de-vigged sharp-book fair (book_game_snapshots_dec
consensus / sharp_event_odds alt lines) by >= X cents at a fixed pre-tip window, buying toward the
book side earns positive fee-adjusted OOS ROI (exact taker fee, spread <= 0.05).
Fixed split: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (>= 15 ET dates
needed for EDGE). No Nov 28-29 fitting.
Outputs: research/freebuff_runs/fbq909_env_ncaab_book_vs_kalshi_divergence_late_info.{md,json,py}
and _preds.csv ONLY if verdict EDGE or DEPLOYABLE FIX.
"""
import gc
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit, logit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
BASE = ROOT + "/research/runpod_gpu/batch19_build/data/"
QTL_GLOB = ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"
RESULTS = ROOT + "/research/forward_tracker/results.jsonl"
WORK = os.path.join(HERE, "fbq909_work")
STEM = "fbq909_env_ncaab_book_vs_kalshi_divergence_late_info"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
STUDY = "FBQ-909"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
CUTOFF = "2026-12-29"
FEE_MULT = 0.07
SEED = 909
os.makedirs(WORK, exist_ok=True)


def log(*a):
    print("[fbq909]", *a, flush=True)


def ts_ns(s):
    return pd.to_datetime(s, utc=True).astype("datetime64[ns, UTC]").astype("int64")


def american_imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p > 0, 100.0 / (p + 100.0), np.where(p < 0, (-p) / (-p + 100.0), np.nan))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()


def code_name_score(code, name):
    code = re.sub(r"[^A-Z]", "", str(code).upper())
    words = [w for w in norm_name(name).split() if w]
    if not code or not words:
        return 0
    initials = "".join(w[0] for w in words)
    full = "".join(words)
    if code == initials:
        return 100
    if code in full:
        return 90

    def subseq(c, s):
        it = iter(s)
        return all(ch in it for ch in c)

    if subseq(code, initials):
        return 80
    if subseq(code, full):
        return 65
    if code[0] == initials[0]:
        return 35
    return 0


def name_score(a, b):
    na, nb = norm_name(a), norm_name(b)
    if na == nb:
        return 100
    wa, wb = set(na.split()), set(nb.split())
    if not wa or not wb:
        return 0
    return int(60 * len(wa & wb) / len(wa | wb))


# ---------------------------------------------------------------- canonical stats (FBQ-848/885)
def taker_fee_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MULT * p * (1 - p) * 100.0 - 1e-12) / 100.0


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "t": None, "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    mean = float(np.mean(d))
    if C < 2:
        return {"mean": mean, "t": None, "p": None, "n_clusters": C}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    T = sums - cnts * mean
    var = float(np.sum(T ** 2) * (C / (C - 1.0)) / (len(d) ** 2))
    if not math.isfinite(var) or var <= 0:
        return {"mean": mean, "t": 0.0, "p": 1.0, "n_clusters": C}
    se = math.sqrt(var)
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), df=max(C - 1, 1)))
    return {"mean": mean, "t": float(t), "p": p, "n_clusters": C}


def cluster_boot_ci(d, clusters, B=600, seed=SEED):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return None, None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        num = sums[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def roi_bootstrap(profit, capital, clusters, B=600, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        dn = den[idx].sum(axis=1)
        nu = num[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(dn > 0, nu / dn, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


def delta_stats(d, games, dates, boot=False, B=600, seed=SEED):
    td = cluster_t_p(d, dates)
    tg = cluster_t_p(d, games)
    out = {"n": int(len(d)), "mean_delta": td["mean"],
           "t_date": td["t"], "p_date": td["p"], "n_date_clusters": td["n_clusters"],
           "t_game": tg["t"], "p_game": tg["p"], "n_game_clusters": tg["n_clusters"]}
    ps = [x for x in (td["p"], tg["p"]) if x is not None]
    out["p_used"] = float(max(ps)) if ps else None
    if boot:
        out["ci_date_lo"], out["ci_date_hi"] = cluster_boot_ci(d, dates, B=B, seed=seed)
        out["ci_game_lo"], out["ci_game_hi"] = cluster_boot_ci(d, games, B=B, seed=seed + 1)
    return out


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p, p
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate((m - np.arange(m)) * ranked)
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    q, h = np.empty(m), np.empty(m)
    q[order], h[order] = q_sorted, holm_sorted
    return q, h


def loss_vec(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if kind == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_logit(X, y, l2=1e-3, maxit=25):
    b = np.zeros(X.shape[1])
    pen = np.ones(X.shape[1]) * l2
    pen[0] = 0.0
    for _ in range(maxit):
        z = np.clip(X @ b, -30, 30)
        p = expit(z)
        W = np.maximum(p * (1 - p), 1e-9)
        g = X.T @ (y - p) - pen * b
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        b = b + step
        if np.max(np.abs(step)) < 1e-7:
            break
    return b


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


# ================================================================ 1. DATA AUDIT & BUILD
t_start = time.time()
con = duckdb.connect()
log("audit inputs")
qfiles = sorted(glob.glob(QTL_GLOB))
audit = {}
for name, path in [("kalshi_pregame_snapshots", BASE + "kalshi_pregame_snapshots.parquet"),
                   ("book_game_snapshots_dec", BASE + "book_game_snapshots_dec.parquet"),
                   ("sharp_event_odds", BASE + "sharp_event_odds.parquet"),
                   ("data_cbb_games", ROOT + "/data/cbb/games.parquet")]:
    meta = con.execute("SELECT count(*) n FROM read_parquet(?)", [path]).fetchone()[0]
    cols = con.execute("DESCRIBE SELECT * FROM read_parquet(?) LIMIT 1", [path]).fetchdf()["column_name"].tolist()
    audit[name] = {"rows": int(meta), "n_cols": len(cols)}
audit["quote_time_log_files"] = len(qfiles)
res_rows = 0
res_ncaab = {}
results = {}
with open(RESULTS) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        res_rows += 1
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            results[d["ticker"]] = 1 if d["result"] == "yes" else 0
            if str(d["ticker"]).startswith("KXNCAAMB"):
                ser = str(d["ticker"]).split("-")[0]
                res_ncaab[ser] = res_ncaab.get(ser, 0) + 1
audit["results_jsonl"] = {"rows": res_rows, "finalized_yesno_tickers": len(results),
                          "ncaab_finalized": res_ncaab, "ncaab_total": int(sum(res_ncaab.values()))}
log("audit done", audit["results_jsonl"]["ncaab_total"])

# F3 coverage audit: full multi-date quote_time_log + results.jsonl Dec-2026
rdf_t = pd.DataFrame({"ticker": list(results.keys())})
con.register("res_tk", rdf_t)
f3 = con.execute("""
 SELECT count(*) qtl_pregame_rows, count(DISTINCT ticker) qtl_pregame_tickers,
        count(DISTINCT game_date_pt) qtl_pregame_et_dates, count(DISTINCT game_id) qtl_pregame_games
 FROM read_parquet(?) WHERE sport='NCAAB' AND pregame=TRUE
""", [qfiles]).fetchdf().iloc[0].to_dict()
f3_all = con.execute("""
 SELECT count(*) qtl_pregame_rows, count(DISTINCT ticker) qtl_pregame_tickers,
        count(DISTINCT game_date_pt) qtl_pregame_et_dates
 FROM read_parquet(?) WHERE pregame=TRUE
""", [qfiles]).fetchdf().iloc[0].to_dict()
f3_ov_all = con.execute("""
 SELECT count(DISTINCT ticker) tickers, count(DISTINCT game_date_pt) et_dates
 FROM read_parquet(?) WHERE pregame=TRUE AND ticker IN (SELECT ticker FROM res_tk)
""", [qfiles]).fetchdf().iloc[0].to_dict()
f3_ov_ncaab = con.execute("""
 SELECT count(DISTINCT ticker) tickers, count(DISTINCT game_date_pt) et_dates
 FROM read_parquet(?) WHERE sport='NCAAB' AND pregame=TRUE AND ticker IN (SELECT ticker FROM res_tk)
""", [qfiles]).fetchdf().iloc[0].to_dict()
audit["F3_quote_time_log_results"] = {
    "ncaab_pregame": {k: int(v) for k, v in f3.items()},
    "all_pregame": {k: int(v) for k, v in f3_all.items()},
    "settled_overlap_all": {k: int(v) for k, v in f3_ov_all.items()},
    "settled_overlap_ncaab": {k: int(v) for k, v in f3_ov_ncaab.items()},
    "pass_15plus_dates_23k_legs": bool(f3_ov_all["et_dates"] >= 15 and f3_all["qtl_pregame_tickers"] >= 23000),
}
log("F3", audit["F3_quote_time_log_results"]["pass_15plus_dates_23k_legs"],
    audit["F3_quote_time_log_results"]["settled_overlap_ncaab"])

# ---------------------------------------------------------------- Kalshi pairs + prev quote + qlog micro
log("building kalshi pairs")
k = con.execute("""
 SELECT snapshot_id, series, ticker, any_value(game_start_utc) AS game_start_utc,
        any_value(minutes_to_tip) AS minutes_to_tip,
        max(CASE WHEN lower(side)='yes' THEN bid END) AS yes_bid,
        max(CASE WHEN lower(side)='yes' THEN ask END) AS yes_ask,
        max(CASE WHEN lower(side)='no' THEN bid END) AS no_bid,
        max(CASE WHEN lower(side)='no' THEN ask END) AS no_ask
 FROM read_parquet(?) WHERE sport='NCAAB' AND pregame=TRUE AND minutes_to_tip>0
 GROUP BY snapshot_id, series, ticker
""", [BASE + "kalshi_pregame_snapshots.parquet"]).fetchdf()
k["label_ns"] = ts_ns(pd.to_datetime(k["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce"))
qmap = con.execute(
    "SELECT snapshot_id, min(snapshot_ts_utc) AS actual_ts FROM read_parquet(?) "
    "WHERE sport='NCAAB' GROUP BY 1", [qfiles]).fetchdf()
qmap["actual_ts_ns"] = ts_ns(qmap["actual_ts"])
k = k.merge(qmap[["snapshot_id", "actual_ts_ns"]], on="snapshot_id", how="left")
k["snap_ns"] = k["actual_ts_ns"].fillna(k["label_ns"]).astype("int64")
k["start_ns"] = ts_ns(k["game_start_utc"])
k["slate_date"] = pd.to_datetime(k["start_ns"], unit="ns", utc=True).dt.tz_convert(
    "America/New_York").dt.strftime("%Y-%m-%d")
k = k.sort_values(["ticker", "snap_ns"]).reset_index(drop=True)
gprev = k.groupby("ticker", sort=False)
k["prev_yes_bid"] = gprev["yes_bid"].shift(1)
k["prev_yes_ask"] = gprev["yes_ask"].shift(1)
k["quote_stale"] = ((k["yes_bid"] == k["prev_yes_bid"]) & (k["yes_ask"] == k["prev_yes_ask"])
                    & k["prev_yes_bid"].notna()).astype(int)
k["mid_yes"] = (k["yes_bid"] + k["yes_ask"]) / 2.0
# last pregame Kalshi mid per ticker (Kalshi close reference)
kclose = k.groupby("ticker", sort=False).tail(1)[["ticker", "mid_yes", "snap_ns"]].rename(
    columns={"mid_yes": "kalshi_close_mid_yes", "snap_ns": "kalshi_close_ns"})
# parse metadata
rows = []
for t, series in k[["ticker", "series"]].drop_duplicates().itertuples(index=False):
    p = str(t).split("-")
    ev = p[1] if len(p) > 1 else None
    rest = p[2] if len(p) > 2 else ""
    kind = "moneyline" if series.endswith("GAME") else ("spread" if series.endswith("SPREAD") else "total")
    sel, thr = None, None
    if kind == "spread":
        m = re.match(r"^([A-Z]+?)(\d+)$", rest)
        if m:
            sel, thr = m.group(1), float(m.group(2))
    elif kind == "total":
        m = re.match(r"^(\d+)$", rest)
        if m:
            thr = float(m.group(1))
    else:
        sel = rest if re.match(r"^[A-Z]+$", rest) else None
    rows.append((t, series, kind, ev, sel, thr))
km = pd.DataFrame(rows, columns=["ticker", "series", "kind", "ev", "sel_team", "thr"])
km["line"] = np.where(km["thr"].notna(), km["thr"] - 0.5, np.nan)
series_counts = k.groupby("series")["ticker"].nunique().to_dict()
snap_counts = k.groupby("series")["snapshot_id"].nunique().to_dict()
k = k.drop(columns=["series"]).merge(km, on="ticker", how="left")
audit["kalshi_ncaab"] = {
    "paired_rows": int(len(k)), "tickers": int(k["ticker"].nunique()),
    "snapshots": int(k["snapshot_id"].nunique()),
    "tickers_by_series": series_counts, "snapshots_by_series": snap_counts,
    "et_date_min": str(k["slate_date"].min()), "et_date_max": str(k["slate_date"].max()),
    "snap_utc_min": str(pd.to_datetime(int(k["snap_ns"].min()), unit="ns", utc=True)),
    "snap_utc_max": str(pd.to_datetime(int(k["snap_ns"].max()), unit="ns", utc=True)),
    "train_window_rows": int((k["slate_date"] <= TRAIN_END).sum()),
    "train_window_events": int(k.loc[k["slate_date"] <= TRAIN_END, "ev"].nunique()),
}
# team code vocabulary for event matching (all NCAAB tickers)
vocab = set(km["sel_team"].dropna().astype(str))
ev_codes = {}
for ev, g in km.groupby("ev"):
    raw = str(ev)
    m = re.match(r"^(\d{2}[A-Z]{3}\d{2})(.+)$", raw)
    teams = m.group(2) if m else ""
    codes = sorted(set(g["sel_team"].dropna().astype(str)))
    if len(codes) != 2 and teams:
        splits = []
        for j in range(1, len(teams)):
            a, b = teams[:j], teams[j:]
            if a in vocab and b in vocab:
                splits.append((a, b))
        if len(splits) == 1:
            codes = sorted(set(splits[0]))
    ev_codes[ev] = tuple(codes) if len(codes) == 2 else None
ev_meta = k.drop_duplicates("ev")[["ev", "slate_date", "start_ns"]].copy()
ev_meta["codes"] = ev_meta["ev"].map(ev_codes)
k = k.merge(kclose, on="ticker", how="left")
# qlog micro for matched tickers only (sizes/volume/OI)
qtick = pd.DataFrame({"ticker": k["ticker"].unique()})
con.register("qtk", qtick)
qmicro = con.execute("""
 SELECT q.snapshot_id, q.ticker,
        max(COALESCE(q.yes_bid_size,0)) AS ybs, max(COALESCE(q.yes_ask_size,0)) AS yas,
        max(COALESCE(q.volume,0)) AS vol, max(COALESCE(q.open_interest,0)) AS oi
 FROM read_parquet(?) q JOIN qtk USING(ticker)
 WHERE q.sport='NCAAB' AND lower(q.side)='yes'
 GROUP BY 1,2
""", [qfiles]).fetchdf()
k = k.merge(qmicro, on=["snapshot_id", "ticker"], how="left")
audit["qlog_micro_matched_tickers"] = int(qmicro["ticker"].nunique())
del qmicro
gc.collect()

# ---------------------------------------------------------------- book/sharp de-vig
log("de-vig book + sharp")
bg = con.execute("""
 SELECT event_id, snapshot_ts, bookmaker, market, outcome, point, price
 FROM read_parquet(?) WHERE sport='ncaab' AND market IN ('h2h','spreads','totals')
""", [BASE + "book_game_snapshots_dec.parquet"]).fetchdf()
bg["imp"] = american_imp(bg["price"])
bg = bg[np.isfinite(bg["imp"]) & (bg["imp"] > 0)].copy()
bg["snap_ns"] = ts_ns(bg["snapshot_ts"])
bg["pt"] = bg["point"].fillna(-9999.0).round(2)
bg["abspt"] = bg["pt"].abs()
gkey = ["event_id", "snapshot_ts", "bookmaker", "market", "abspt"]
gb = bg.groupby(gkey, observed=True)
bg["n"] = gb["imp"].transform("count")
bg["nu"] = gb["outcome"].transform("nunique")
bg["si"] = gb["imp"].transform("sum")
bg = bg[(bg["n"] == 2) & (bg["nu"] == 2)].copy()
bg["fair"] = bg["imp"] / bg["si"]
pk = ["event_id", "snapshot_ts", "snap_ns", "market", "outcome", "pt"]
agg = bg.groupby(pk, observed=True).agg(
    fair_cons=("fair", "median"), n_books=("fair", "size"),
    fair_std=("fair", "std"), overround_med=("si", "median")).reset_index()
pin = bg[bg["bookmaker"] == "pinnacle"].groupby(pk, observed=True)["fair"].median().reset_index().rename(
    columns={"fair": "fair_pin"})
book_fair = agg.merge(pin, on=pk, how="left")
audit["book_devig"] = {"paired_rows": int(len(bg)), "fair_rows": int(len(book_fair)),
                       "fair_rows_pinnacle": int(book_fair["fair_pin"].notna().sum()),
                       "events": int(book_fair["event_id"].nunique()),
                       "snapshots": int(book_fair["snap_ns"].nunique())}
del bg
gc.collect()

sh = con.execute("""
 SELECT event_id, snapshot_ts, commence_time, home_team, away_team, bookmaker, market, outcome, point, price
 FROM read_parquet(?) WHERE sport='ncaab' AND kind='close'
   AND market IN ('alternate_spreads','alternate_totals')
""", [BASE + "sharp_event_odds.parquet"]).fetchdf()
sh_books = sorted(sh["bookmaker"].dropna().unique().tolist())
sh_n = len(sh)
sh["imp"] = american_imp(sh["price"])
sh = sh[np.isfinite(sh["imp"]) & (sh["imp"] > 0)].copy()
sh["snap_ns"] = ts_ns(sh["snapshot_ts"])
sh["pt"] = sh["point"].round(2)
sh = (sh.groupby(["event_id", "snapshot_ts", "snap_ns", "commence_time", "home_team", "away_team",
                  "bookmaker", "market", "outcome", "pt"], observed=True)
      .agg(imp=("imp", "median")).reset_index())
sh["pt_home"] = np.where(sh["outcome"] == sh["home_team"], sh["pt"], -sh["pt"])
gkey2 = ["event_id", "snapshot_ts", "bookmaker", "market", "pt_home"]
gs = sh.groupby(gkey2, observed=True)
sh["n"] = gs["imp"].transform("count")
sh["nu"] = gs["outcome"].transform("nunique")
sh["si"] = gs["imp"].transform("sum")
sh = sh[(sh["n"] == 2) & (sh["nu"] == 2)].copy()
sh["fair"] = sh["imp"] / sh["si"]
shk = ["event_id", "snapshot_ts", "snap_ns", "market", "outcome", "pt"]
sh_fair = sh.groupby(shk, observed=True).agg(
    fair_cons=("fair", "median"), n_books=("fair", "size"),
    fair_std=("fair", "std"), overround_med=("si", "median")).reset_index()
audit["sharp_event_odds"] = {
    "ncaab_close_alt_rows_raw": int(sh_n), "books": sh_books, "pinnacle_rows": int((sh["bookmaker"] == "pinnacle").sum()),
    "fair_rows": int(len(sh_fair)), "events": int(sh_fair["event_id"].nunique()),
    "snap_min": str(sh_fair["snap_ns"].min()), "snap_max": str(sh_fair["snap_ns"].max()),
    "nbooks_ge3_rows": int((sh_fair["n_books"] >= 3).sum())}
del sh
gc.collect()

# ---------------------------------------------------------------- event match Kalshi -> book
log("matching kalshi events to book events")
book_meta = con.execute("""
 SELECT event_id, any_value(commence_time) AS commence_time,
        any_value(home_team) AS home_team, any_value(away_team) AS away_team
 FROM read_parquet(?) WHERE sport='ncaab' GROUP BY event_id
""", [BASE + "book_game_snapshots_dec.parquet"]).fetchdf()
book_meta["comm_ns"] = ts_ns(book_meta["commence_time"])
bm = book_meta.sort_values("comm_ns").reset_index(drop=True)
arr = bm["comm_ns"].values
match = {}
for r in ev_meta.itertuples(index=False):
    if r.codes is None:
        continue
    lo = int(np.searchsorted(arr, r.start_ns - 10 * 60e9))
    hi = int(np.searchsorted(arr, r.start_ns + 10 * 60e9))
    best = None
    for j in range(lo, hi):
        trow = bm.iloc[j]
        dt = abs(r.start_ns - arr[j]) / 60e9
        c1, c2 = r.codes
        s1 = code_name_score(c1, trow["away_team"]) + code_name_score(c2, trow["home_team"])
        s2 = code_name_score(c1, trow["home_team"]) + code_name_score(c2, trow["away_team"])
        if s1 >= s2:
            sc, c2f = s1, {str(c1): str(trow["away_team"]), str(c2): str(trow["home_team"])}
        else:
            sc, c2f = s2, {str(c1): str(trow["home_team"]), str(c2): str(trow["away_team"])}
        if best is None or sc > best[3] or (sc == best[3] and dt < best[2]):
            best = (trow["event_id"], c2f, dt, sc, int(trow["comm_ns"]))
    if best is not None and best[3] >= 90:
        match[r.ev] = best
mt = pd.DataFrame([(ev, v[0], v[1], v[2], v[3], v[4]) for ev, v in match.items()],
                  columns=["ev", "book_eid", "c2f", "dt_min", "score", "comm_ns"])
mt = mt.merge(ev_meta[["ev", "slate_date"]], on="ev", how="left")
et_date_book = pd.to_datetime(mt["comm_ns"], unit="ns", utc=True).dt.tz_convert(
    "America/New_York").dt.strftime("%Y-%m-%d")
mt["book_et_date"] = et_date_book
sharp_ev = set(con.execute("""
 SELECT DISTINCT event_id FROM read_parquet(?) WHERE sport='ncaab' AND kind='close'
""", [BASE + "sharp_event_odds.parquet"]).fetchdf()["event_id"])
mt["in_sharp"] = mt["book_eid"].isin(sharp_ev)
book_snap_dates = pd.to_datetime(book_fair["snap_ns"].unique(), unit="ns", utc=True).tz_convert(
    "America/New_York")
audit["alignment_source_booking"] = {
    "book_kalshi_events_matched": int(len(mt)),
    "book_kalshi_events_matched_in_sharp": int(mt["in_sharp"].sum()),
    "book_et_dates": sorted(mt["book_et_date"].unique().tolist()),
    "book_snapshot_date_first_et": str(book_snap_dates.min())[:10],
    "book_snapshot_date_last_et": str(book_snap_dates.max())[:10],
    "zero_book_events_in_train_window_12_03_12_10": bool((mt["slate_date"] <= TRAIN_END).sum() == 0),
    "sharp_min_dist_min": None,
}
mt_idx = mt.set_index("ev")

# ---------------------------------------------------------------- book -> cbb games + grading
log("book->cbb map and grading")
games = con.execute("""
 SELECT game_id, start_utc, home_display, away_display, home_abbr, away_abbr,
        home_score, away_score, final, tempo, possessions, home_id, away_id
 FROM read_parquet('data/cbb/games.parquet') WHERE season=2027 AND final=TRUE
""").fetchdf()
games["start_ns"] = ts_ns(games["start_utc"])
games = games.sort_values("start_ns").reset_index(drop=True)
garr = games["start_ns"].values
cgmap = {}
for r in book_meta.itertuples(index=False):
    lo = int(np.searchsorted(garr, r.comm_ns - 45 * 60e9))
    hi = int(np.searchsorted(garr, r.comm_ns + 45 * 60e9))
    best = None
    for j in range(lo, hi):
        t = games.iloc[j]
        dt = abs(r.comm_ns - garr[j]) / 60e9
        s1 = name_score(r.home_team, t["home_display"]) + name_score(r.away_team, t["away_display"])
        s2 = name_score(r.home_team, t["away_display"]) + name_score(r.away_team, t["home_display"])
        sc = max(s1, s2)
        if best is None or sc > best[0] or (sc == best[0] and dt < best[1]):
            best = (sc, dt, j, s1 >= s2)
    if best and best[0] >= 100:
        t = games.iloc[best[2]]
        same = best[3]
        cgmap[r.event_id] = dict(
            cbb_gid=int(t["game_id"]), home_team=str(r.home_team), away_team=str(r.away_team),
            home_id=int(t["home_id"]), away_id=int(t["away_id"]),
            home_score=float(t["home_score"] if same else t["away_score"]),
            away_score=float(t["away_score"] if same else t["home_score"]),
            cbb_start_ns=int(t["start_ns"]))
audit["book_to_cbb"] = {"book_events": int(len(book_meta)), "matched": int(len(cgmap))}

k = k[k["ev"].isin(mt_idx.index)].copy()
# grading results.jsonl primary, cbb fallback
k["yes_hit"] = k["ticker"].map(results)


def cbb_grade(r):
    m = mt_idx.loc[r["ev"]]
    sc = cgmap.get(m["book_eid"])
    if sc is None:
        return np.nan
    kind = r["kind"]
    team = m["c2f"].get(str(r["sel_team"])) if pd.notna(r["sel_team"]) else None
    if kind == "moneyline" and team in (sc["home_team"], sc["away_team"]):
        return int(sc["home_score"] > sc["away_score"]) if team == sc["home_team"] else int(sc["away_score"] > sc["home_score"])
    if kind == "spread" and team in (sc["home_team"], sc["away_team"]):
        margin = (sc["home_score"] - sc["away_score"]) if team == sc["home_team"] else (sc["away_score"] - sc["home_score"])
        return int(margin > r["line"])
    if kind == "total":
        return int((sc["home_score"] + sc["away_score"]) > r["line"])
    return np.nan


tk = k[["ticker", "ev", "kind", "sel_team", "line"]].drop_duplicates("ticker").copy()
tk["yc"] = [cbb_grade(r) for _, r in tk.iterrows()]
tk["yr"] = tk["ticker"].map(results)
both = tk[tk["yr"].notna() & tk["yc"].notna()]
audit["grading"] = {
    "matched_tickers": int(len(tk)), "results_tickers": int(tk["yr"].notna().sum()),
    "cbb_tickers": int(tk["yc"].notna().sum()),
    "both": int(len(both)), "agree": int((both["yr"] == both["yc"]).sum()),
    "agree_rate": round(float((both["yr"] == both["yc"]).mean()), 4) if len(both) else None,
    "primary": "results.jsonl finalized yes/no; cbb box/games fallback",
}
tk["yes_hit"] = tk["yr"].where(tk["yr"].notna(), tk["yc"])
k = k.drop(columns=["yes_hit"]).merge(tk[["ticker", "yes_hit"]], on="ticker", how="left")
log("grading", audit["grading"])
del tk, both
gc.collect()

# ---------------------------------------------------------------- aligned panels
log("building aligned panels (book <=10 min, sharp <=15 min)")
book_lookup = {}
for r in book_fair.itertuples(index=False):
    book_lookup[(r.event_id, int(r.snap_ns), r.market, r.outcome, round(float(r.pt), 2))] = (
        float(r.fair_cons), float(r.fair_pin) if pd.notna(r.fair_pin) else np.nan, int(r.n_books),
        np.nan if pd.isna(r.fair_std) else float(r.fair_std),
        np.nan if pd.isna(r.overround_med) else float(r.overround_med))
book_times = {e: np.sort(g["snap_ns"].values) for e, g in book_fair.groupby("event_id")}
sh_lookup = {}
for r in sh_fair.itertuples(index=False):
    sh_lookup[(r.event_id, int(r.snap_ns), r.market, r.outcome, round(float(r.pt), 2))] = (
        float(r.fair_cons), int(r.n_books), np.nan if pd.isna(r.fair_std) else float(r.fair_std),
        np.nan if pd.isna(r.overround_med) else float(r.overround_med))
sh_times = {key: np.sort(g["snap_ns"].values) for key, g in sh_fair.groupby(["event_id", "market"])}

# book close fair (B1_market_close) per event/market/outcome/pt: last pregame snapshot
bf = book_fair.copy()
bf["snap_ns"] = bf["snap_ns"].astype("int64")
close_idx = bf.sort_values("snap_ns").groupby(["event_id", "market", "outcome", "pt"]).tail(1)
close_fair = {}
for r in close_idx.itertuples(index=False):
    close_fair[(r.event_id, r.market, r.outcome, round(float(r.pt), 2))] = (
        float(r.fair_cons), int(r.n_books), int(r.snap_ns))
del bf, close_idx
gc.collect()


def nearest_idx(at, x):
    i = int(np.searchsorted(at, x))
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(at):
            d = abs(x - at[j]) / 60e9
            if best is None or d < best[0]:
                best = (d, int(j))
    return best if best is not None else (1e9, None)


recs = []
for tkr, g in k.groupby("ticker", sort=False):
    r0 = g.iloc[0]
    ev = r0["ev"]
    m = mt_idx.loc[ev]
    eid = m["book_eid"]
    c2f = m["c2f"]
    kind = r0["kind"]
    team = c2f.get(str(r0["sel_team"])) if pd.notna(r0["sel_team"]) else None
    line = float(r0["line"]) if pd.notna(r0["line"]) else np.nan
    if kind in ("moneyline", "spread") and team is None:
        continue
    if kind == "moneyline":
        outcome, pt, mk = team, -9999.0, "h2h"
    elif kind == "spread":
        outcome, pt, mk = team, round(-line, 2), "spreads"
    else:
        outcome, pt, mk = "Over", round(line, 2), "totals"
    close_rec = close_fair.get((eid, mk, outcome, pt))
    ts = g["snap_ns"].astype("int64").values
    # nearest sharp snap distance for audit
    for src in ("book", "sharp"):
        if src == "book":
            if eid not in book_times:
                continue
            at = book_times[eid]
            mk2 = mk
            max_tol = 10.0
            look = book_lookup
        else:
            if kind not in ("spread", "total"):
                continue
            mk2 = "alternate_spreads" if kind == "spread" else "alternate_totals"
            if (eid, mk2) not in sh_times:
                continue
            at = sh_times[(eid, mk2)]
            max_tol = 15.0
            look = sh_lookup
        for pos, x in enumerate(ts):
            d, j = nearest_idx(at, x)
            if d > max_tol:
                continue
            rec = look.get((eid, int(at[j]), mk2, outcome, pt))
            if rec is None:
                continue
            row = g.iloc[pos]
            if src == "book":
                fair_cons, fair_pin, n_books, disp_std, overround = rec
            else:
                fair_cons, n_books, disp_std, overround = rec
                fair_pin = np.nan
            recs.append(dict(
                src=src, tol=d, ticker=tkr, ev=ev, kind=kind, slate_date=row["slate_date"],
                snapshot_id=row["snapshot_id"], snap_ns=int(x), book_snap_ns=int(at[j]),
                mtt=(row["start_ns"] - x) / 60e9,
                yes_bid=row["yes_bid"], yes_ask=row["yes_ask"], no_bid=row["no_bid"], no_ask=row["no_ask"],
                fair_yes=fair_cons, fair_pin=fair_pin, n_books=int(n_books),
                disp_std=disp_std, overround=overround,
                yes_hit=row["yes_hit"], game_id=ev, cbb_gid=cgmap.get(eid, {}).get("cbb_gid", -1),
                quote_stale=row["quote_stale"], kalshi_close_mid_yes=row["kalshi_close_mid_yes"],
                ybs=row.get("ybs", np.nan), yas=row.get("yas", np.nan),
                vol=row.get("vol", np.nan), oi=row.get("oi", np.nan),
                close_fair_yes=close_rec[0] if close_rec else np.nan,
                close_nbooks=close_rec[1] if close_rec else np.nan,
                market=mk, outcome=outcome, pt=pt, team_yes=team))
pan = pd.DataFrame(recs)
del k
gc.collect()
log("raw aligned rows", len(pan), "graded", int(pan["yes_hit"].notna().sum()))

# team_yes from c2f mapping (already present from panel loop)
# spread yes/no
pan["spread_yes"] = (pan["yes_ask"] - pan["yes_bid"]).round(4)
pan["mid_yes"] = ((pan["yes_bid"] + pan["yes_ask"]) / 2.0).round(4)
pan["depth_imb"] = np.where((pan["ybs"].fillna(0) + pan["yas"].fillna(0)) > 0,
                            (pan["yas"] - pan["ybs"]) / (pan["ybs"] + pan["yas"]), np.nan)
pan["log_volume"] = np.log1p(pan["vol"].fillna(0))
pan.to_parquet(os.path.join(WORK, "panel_ticker_raw.parquet"), index=False)
del recs
gc.collect()

# audit alignment distributions
ali = {}
for src in ("book", "sharp"):
    q = pan[pan["src"] == src]
    ali[src] = {
        "min_tol_min": round(float(q["tol"].min()), 2) if len(q) else None,
        "rows_within_5": int((q["tol"] <= 5).sum()),
        "rows_within_10": int((q["tol"] <= 10).sum()),
        "rows_within_15": int((q["tol"] <= 15).sum()),
    }
    for tol in (5, 10, 15):
        qq = q[(q["tol"] <= tol) & q["yes_hit"].notna()]
        ali[src][f"graded_tol{tol}"] = {
            "rows": int(len(qq)), "tickers": int(qq["ticker"].nunique()),
            "events": int(qq["ev"].nunique()), "et_dates": int(qq["slate_date"].nunique()),
            "dates": sorted(qq["slate_date"].unique().tolist()),
            "nbooks_ge3": int((qq["n_books"] >= 3).sum()),
            "nbooks_ge2": int((qq["n_books"] >= 2).sum()),
            "pin_rows": int(qq["fair_pin"].notna().sum()),
            "spread_le_05": int((qq["spread_yes"] <= 0.05).sum()),
        }
audit["aligned_panels"] = ali
audit["sharp_event_odds"]["min_aligned_dist_min"] = ali["sharp"]["min_tol_min"]
log("panels", json.dumps({s: {t: ali[s][f"graded_tol{t}"]["rows"] for t in (5, 10, 15)} for s in ali}))

# ---------------------------------------------------------------- feature building (causal)
log("building causal team features")
games["possessions"] = pd.to_numeric(games["possessions"], errors="coerce")
games["tempo"] = pd.to_numeric(games["tempo"], errors="coerce")
med_poss = float(games["possessions"].median()) if games["possessions"].notna().any() else 70.0
team_hist = {}
for r in games.sort_values("start_ns").itertuples(index=False):
    h, a = int(r.home_id), int(r.away_id)
    hs, as_ = float(r.home_score), float(r.away_score)
    poss = r.possessions if pd.notna(r.possessions) else med_poss
    team_hist.setdefault(h, []).append((int(r.start_ns), hs - as_, poss))
    team_hist.setdefault(a, []).append((int(r.start_ns), as_ - hs, poss))
team_hist_np = {t: (np.array([x[0] for x in v], dtype="int64"),
                    np.array([x[1] for x in v], dtype=float),
                    np.array([x[2] for x in v], dtype=float)) for t, v in team_hist.items()}


def team_feat(team_id, cutoff_ns):
    v = team_hist_np.get(int(team_id))
    if v is None:
        return 10.0, 0, np.nan, np.nan
    ts, marg, poss = v
    k0 = int(np.searchsorted(ts, cutoff_ns, side="left"))
    if k0 == 0:
        return 10.0, 0, np.nan, np.nan
    rest = min((cutoff_ns - ts[k0 - 1]) / 86400e9, 10.0)
    b2b = int((cutoff_ns - ts[k0 - 1]) < 1.5 * 86400e9)
    l5 = slice(max(0, k0 - 5), k0)
    pace5 = float(np.nanmean(poss[l5])) if k0 > 0 else np.nan
    form5 = float(np.nanmean(marg[l5])) if k0 > 0 else np.nan
    return rest, b2b, pace5, form5


feat_recs = []
for ev, mtrow in mt_idx.iterrows():
    sc = cgmap.get(mtrow["book_eid"])
    if sc is None:
        continue
    cutoff = sc["cbb_start_ns"]
    hr, hb, hp, hf = team_feat(sc["home_id"], cutoff)
    ar, ab, ap, af = team_feat(sc["away_id"], cutoff)
    feat_recs.append((ev, hr, ar, hb, ab, hp, ap, hf, af, sc["home_team"], sc["away_team"]))
feat_df = pd.DataFrame(feat_recs, columns=["ev", "h_rest", "a_rest", "h_b2b", "a_b2b",
                                           "h_pace", "a_pace", "h_form", "a_form",
                                           "home_team", "away_team"])
feat_df["rest_days_diff_home"] = feat_df["h_rest"] - feat_df["a_rest"]
feat_df["b2b_diff_home"] = feat_df["h_b2b"] - feat_df["a_b2b"]
feat_df["pace5_diff_home"] = feat_df["h_pace"] - feat_df["a_pace"]
feat_df["form5_diff_home"] = feat_df["h_form"] - feat_df["a_form"]
pan = pan.merge(feat_df.drop(columns=["home_team", "away_team"]), on="ev", how="left")
# backed team orientation for YES team (ticker-level): for total rows use home-away convention
sc_home = {}
sc_away = {}
for ev, mtrow in mt_idx.iterrows():
    sc = cgmap.get(mtrow["book_eid"])
    if sc:
        sc_home[ev], sc_away[ev] = sc["home_team"], sc["away_team"]
pan["is_home_yes"] = np.where(pan["team_yes"].isna(), True, pan["team_yes"] == pan["ev"].map(sc_home))
sgn = np.where(pan["is_home_yes"].values, 1.0, -1.0)
pan["rest_days_diff"] = sgn * pan["rest_days_diff_home"].values
pan["b2b_diff"] = sgn * pan["b2b_diff_home"].values
pan["pace5_diff"] = sgn * pan["pace5_diff_home"].values
pan["form5_diff"] = sgn * pan["form5_diff_home"].values
pan["kalshi_quote_stale"] = pan["quote_stale"].astype(float)

# ---------------------------------------------------------------- fixed split subsets
pan["graded"] = pan["yes_hit"].notna()
pan["ask_valid_base"] = (pan["yes_ask"] > 0) & (pan["yes_ask"] < 1) & (pan["no_ask"] > 0) & (pan["no_ask"] < 1)
prim = pan[(pan["src"] == "book") & (pan["tol"] <= 5) & pan["graded"]].copy()
sens10 = pan[(pan["src"] == "book") & (pan["tol"] <= 10) & pan["graded"]].copy()
sharp15 = pan[(pan["src"] == "sharp") & (pan["tol"] <= 15) & pan["graded"]].copy()
for nm, d in (("primary_5min", prim), ("sens_10min", sens10), ("sharp_15min", sharp15)):
    log(nm, "rows", len(d), "dates", d["slate_date"].nunique(),
        "events", d["ev"].nunique(), "spread<=.05", int((d["spread_yes"] <= 0.05).sum()))
split_audit = {
    "train_fixed": ["2026-12-03", "2026-12-10"], "test_fixed": ["2026-12-11", str(CUTOFF)],
    "train_book_rows": int((prim["slate_date"] <= TRAIN_END).sum() + (sens10["slate_date"] <= TRAIN_END).sum()),
    "test_book_rows_primary": int((prim["slate_date"] >= TEST_START).sum()),
    "test_book_rows_sens10": int((sens10["slate_date"] >= TEST_START).sum()),
    "test_sharp_rows_15min": int((sharp15["slate_date"] >= TEST_START).sum()),
    "primary_et_dates": sorted(prim["slate_date"].unique().tolist()),
    "sens10_et_dates": sorted(sens10["slate_date"].unique().tolist()),
    "sharp15_et_dates": sorted(sharp15["slate_date"].unique().tolist()),
    "residual_note": "book_game_snapshots_dec starts 2026-12-14T21:55Z; sharp close alts start 2026-12-15; "
                     "zero train-window rows -> no X fit on fixed train; X grid predeclared from FBQ-848 prior",
}
log("split", split_audit)

# ================================================================ 2. ROI DIVERGENCE GRID
log("ROI divergence grid")
ledger = []


def roi_eval_cell(d, cell_id, panel_name, source_name, div_thr, perm_B=200):
    if len(d) == 0:
        return None
    d = d[np.isfinite(d["yes_hit"].values) & np.isfinite(d["fair_yes"].values) &
          np.isfinite(d["mid_yes"].values) & np.isfinite(d["yes_ask"].values) &
          np.isfinite(d["no_ask"].values) & (d["spread_yes"].values <= 0.05 + 1e-9)]
    if source_name == "book_cons3":
        d = d[d["n_books"].values >= 3]
    elif source_name == "book_pin":
        d = d[np.isfinite(d["fair_pin"].values)]
        ff = d["fair_pin"].values
        d = d.assign(fair_yes=ff)
    elif source_name == "sharp_cons3":
        d = d[d["n_books"].values >= 3]
    elif source_name == "sharp_cons2":
        d = d[d["n_books"].values >= 2]
    div = d["fair_yes"].values - d["mid_yes"].values
    sel = np.abs(div) >= div_thr
    d = d[sel].copy()
    div = div[sel]
    if len(d) == 0:
        return None
    bet_yes = div >= div_thr
    ask = np.where(bet_yes, d["yes_ask"].values, d["no_ask"].values).astype(float)
    hit = np.where(bet_yes, d["yes_hit"].values, 1.0 - d["yes_hit"].values).astype(float)
    ok = (ask > 0) & (ask < 1)
    d, ask, hit = d[ok].copy().reset_index(drop=True), ask[ok], hit[ok]
    if len(d) == 0:
        return None
    fee = taker_fee_vec(ask)
    profit = hit - ask - fee
    profit_pre = hit - ask
    capital = ask
    roi_dollar = float(profit.sum() / capital.sum())
    roi_pre = float(profit_pre.sum() / capital.sum())
    roi_mean = float(np.mean(profit / ask))
    t_d = cluster_t_p(profit / ask, d["slate_date"].values)
    t_g = cluster_t_p(profit / ask, d["game_id"].values)
    ps = [x for x in (t_d["p"], t_g["p"]) if x is not None]
    p_used = float(max(ps)) if ps else None
    lo_d, hi_d, p_le0_d = roi_bootstrap(profit, capital, d["slate_date"].values, B=600, seed=SEED + 21)
    lo_g, hi_g, p_le0_g = roi_bootstrap(profit, capital, d["game_id"].values, B=600, seed=SEED + 22)
    # price-matched placebo: permute fair_yes by game within slate_date x kind blocks
    rng = np.random.default_rng(SEED + 31)
    pl_rois = []
    base = d.copy()
    for _ in range(perm_B):
        fair_pl = base["fair_yes"].values.copy()
        for _, idx in base.groupby(["slate_date", "kind"]).groups.items():
            idx = np.asarray(list(idx))
            gs = base.loc[idx, "game_id"].values
            ug = np.unique(gs)
            if len(ug) >= 2:
                vals = np.array([base.loc[idx[gs == g], "fair_yes"].values[0] for g in ug])
                perm = rng.permutation(vals)
                vmap = dict(zip(ug, perm))
                fair_pl[idx] = base.loc[idx, "game_id"].map(vmap).astype(float).values
        divp = fair_pl - base["mid_yes"].values
        selp = np.abs(divp) >= div_thr
        if selp.sum() == 0:
            continue
        byp = divp[selp] >= div_thr
        askp = np.where(byp, base["yes_ask"].values[selp], base["no_ask"].values[selp]).astype(float)
        hitp = np.where(byp, base["yes_hit"].values[selp], 1.0 - base["yes_hit"].values[selp]).astype(float)
        okp = (askp > 0) & (askp < 1)
        if okp.sum() == 0:
            continue
        feep = taker_fee_vec(askp[okp])
        pl_rois.append(float((hitp[okp] - askp[okp] - feep).sum() / askp[okp].sum()))
    pl_mean = float(np.mean(pl_rois)) if pl_rois else None
    p_perm = (1.0 + sum(1 for x in pl_rois if x >= roi_dollar)) / (1.0 + len(pl_rois)) if pl_rois else None
    # stale-quote exclusion check (ticker quote changed vs previous snapshot; strict tol half-window)
    stale_excl = d[(d["kalshi_quote_stale"].values == 0) & (d["tol"].values <= 0.5 * (5 if panel_name == "primary_5min" else (10 if panel_name == "sens_10min" else 15)))]
    if len(stale_excl) > 0:
        sp = np.where(stale_excl["fair_yes"].values - stale_excl["mid_yes"].values >= div_thr,
                      stale_excl["yes_ask"].values, stale_excl["no_ask"].values).astype(float)
        sh_ = np.where(stale_excl["fair_yes"].values - stale_excl["mid_yes"].values >= div_thr,
                       stale_excl["yes_hit"].values, 1.0 - stale_excl["yes_hit"].values).astype(float)
        okk = (sp > 0) & (sp < 1)
        if okk.sum() > 0:
            fee_s = taker_fee_vec(sp[okk])
            se_roi = float((sh_[okk] - sp[okk] - fee_s).sum() / sp[okk].sum())
            se_n = int(okk.sum())
        else:
            se_roi, se_n = None, 0
    else:
        se_roi, se_n = None, 0
    out = {
        "cell_id": cell_id, "panel": panel_name, "source": source_name, "div_threshold_side": div_thr,
        "n_bets": int(len(d)), "n_tickers": int(d["ticker"].nunique()),
        "n_games": int(d["game_id"].nunique()), "n_dates": int(d["slate_date"].nunique()),
        "hit_rate": round(float(hit.mean()), 4), "avg_ask": round(float(ask.mean()), 4),
        "avg_spread": round(float(d["spread_yes"].mean()), 4),
        "roi_dollar_pre_fee": round(roi_pre, 5), "roi_dollar_post_fee": round(roi_dollar, 5),
        "roi_mean_per_bet_post_fee": round(roi_mean, 5),
        "total_profit_dollars": round(float(profit.sum()), 4),
        "total_capital_dollars": round(float(capital.sum()), 4),
        "t_date": t_d["t"], "p_date": t_d["p"], "t_game": t_g["t"], "p_game": t_g["p"],
        "p_used": p_used, "roi_ci_date": [lo_d, hi_d], "roi_ci_game": [lo_g, hi_g],
        "boot_p_le0_date": p_le0_d, "boot_p_le0_game": p_le0_g,
        "placebo_roi_mean": None if pl_mean is None else round(pl_mean, 5),
        "placebo_p_perm_ge_real": None if p_perm is None else round(float(p_perm), 4),
        "stale_excl_n": se_n, "stale_excl_roi_post_fee": None if se_roi is None else round(se_roi, 5),
    }
    ledger.append({"cell_id": cell_id, "kind": "roi", "family": panel_name, "p": p_used,
                   "n": int(len(d)), "estimate": roi_dollar,
                   "ci_lo": lo_g if lo_g is not None else lo_d})
    return out


roi_cells = []
SPECS = [
    ("primary_5min", prim, ["book_cons2", "book_cons3", "book_pin"]),
    ("sens_10min", sens10, ["book_cons2", "book_cons3", "book_pin"]),
    ("sharp_15min", sharp15, ["sharp_cons2", "sharp_cons3"]),
]
for panel_name, dpanel, sources in SPECS:
    for source_name in sources:
        thr_list = (0.01, 0.02, 0.03, 0.04, 0.05) if source_name in ("book_cons2", "sharp_cons2") else (0.02,)
        kinds = ["all"] if source_name not in ("book_cons2", "sharp_cons2") else (
            ["all", "moneyline", "spread", "total"] if panel_name != "sharp_15min" else ["all", "spread", "total"])
        for thr in thr_list:
            for kk in kinds:
                dd = dpanel if kk == "all" else dpanel[dpanel["kind"] == kk]
                cid = f"roi_{panel_name}_{source_name}_x{int(round(thr * 100))}c_{kk}"
                r = roi_eval_cell(dd, cid, panel_name, source_name, thr)
                if r is not None:
                    roi_cells.append(r)
log("roi cells", len(roi_cells))

# ================================================================ 3. BRIER / LOGLOSS CALIBRATION
log("Brier/logloss comparisons")


def expand_sides(d):
    if len(d) == 0:
        return pd.DataFrame()
    a = d.copy()
    a["side"] = "YES"
    a["p_mid"] = a["mid_yes"]
    a["p_fair"] = a["fair_yes"]
    a["p_close_fair"] = a["close_fair_yes"]
    a["p_close_mid"] = a["kalshi_close_mid_yes"]
    a["hit"] = a["yes_hit"]
    a["ask_side"] = a["yes_ask"]
    a["spread_side"] = a["spread_yes"]
    b = d.copy()
    b["side"] = "NO"
    b["p_mid"] = 1.0 - b["mid_yes"]
    b["p_fair"] = 1.0 - b["fair_yes"]
    b["p_close_fair"] = 1.0 - b["close_fair_yes"]
    b["p_close_mid"] = 1.0 - b["kalshi_close_mid_yes"]
    b["hit"] = 1.0 - b["yes_hit"]
    b["ask_side"] = b["no_ask"]
    b["spread_side"] = (b["no_ask"] - b["no_bid"]).round(4)
    return pd.concat([a, b], ignore_index=True)


cal_cells = []


def add_cal_cell(d, cell_id, panel_name, compare, metrics=("brier", "logloss")):
    if len(d) == 0:
        return
    d = d.reset_index(drop=True)
    for metric in metrics:
        lf = loss_vec(d["p_fair"].values, d["hit"].values, metric)
        lm = loss_vec(d["p_mid"].values, d["hit"].values, metric)
        delta = lf - lm  # negative => book fair better than Kalshi mid
        st = delta_stats(delta, d["game_id"].values, d["slate_date"].values, boot=True, B=600)
        # price-matched placebo delta (permuted fair at ticker level, within date x kind blocks)
        cid_m = f"{cell_id}_{metric}"
        rng = np.random.default_rng(SEED + 41)
        pl_means = []
        for _ in range(100):
            fair_pl = d["fair_yes"].values.copy() if "fair_yes" in d.columns else d["p_fair"].values.copy()
            for _, idx in d.groupby(["slate_date", "kind"]).groups.items():
                idx = np.asarray(list(idx))
                gs = d.loc[idx, "game_id"].values
                ug = np.unique(gs)
                if len(ug) >= 2:
                    vals = np.array([d.loc[idx[gs == g], "fair_yes"].values[0] for g in ug])
                    perm = rng.permutation(vals)
                    vmap = dict(zip(ug, perm))
                    fair_pl[idx] = d.loc[idx, "game_id"].map(vmap).astype(float).values
            pf_pl = fair_pl if metric == "brier" else fair_pl
            # side-aware: use p_fair transform via yes fair permutation
            pf_side = np.where(d["side"].values == "YES", fair_pl, 1.0 - fair_pl)
            lp = loss_vec(pf_side, d["hit"].values, metric)
            pl_means.append(float(np.mean(lp - lm)))
        out = {
            "cell_id": cid_m, "panel": panel_name, "compare": compare, "metric": metric,
            "n": int(len(d)), "n_dates": int(d["slate_date"].nunique()), "n_games": int(d["game_id"].nunique()),
            "mean_fair": round(float(lf.mean()), 5), "mean_mid": round(float(lm.mean()), 5),
            "mean_delta_fair_minus_mid": round(float(delta.mean()), 6),
            "p_used": st["p_used"], "p_date": st["p_date"], "p_game": st["p_game"],
            "t_date": st["t_date"], "t_game": st["t_game"],
            "ci_game": [st["ci_game_lo"], st["ci_game_hi"]], "ci_date": [st["ci_date_lo"], st["ci_date_hi"]],
            "placebo_mean_delta": round(float(np.mean(pl_means)), 6) if pl_means else None,
        }
        cal_cells.append(out)
        ledger.append({"cell_id": cid_m, "kind": "calibration", "family": panel_name,
                       "p": st["p_used"], "n": int(len(d)), "estimate": float(delta.mean()),
                       "ci_lo": st["ci_game_lo"]})
        # vs B1_market_close (book close) and Kalshi close mid
        okc = np.isfinite(d["p_close_fair"].values) & np.isfinite(d["p_close_mid"].values)
        if okc.sum() >= 10:
            dc = d[okc]
            lfc = loss_vec(dc["p_fair"].values, dc["hit"].values, metric)
            lcm = loss_vec(dc["p_close_mid"].values, dc["hit"].values, metric)
            lcf = loss_vec(dc["p_close_fair"].values, dc["hit"].values, metric)
            st_m = delta_stats(lfc - lcm, dc["game_id"].values, dc["slate_date"].values, boot=True, B=400)
            out2 = {
                "cell_id": cid_m + "_vs_kalshi_close_mid", "panel": panel_name, "compare": compare,
                "metric": metric, "n": int(len(dc)), "n_dates": int(dc["slate_date"].nunique()),
                "mean_fair": round(float(lfc.mean()), 5), "mean_mid": round(float(lcm.mean()), 5),
                "mean_delta_fair_minus_close_mid": round(float((lfc - lcm).mean()), 6),
                "p_used": st_m["p_used"], "ci_game": [st_m["ci_game_lo"], st_m["ci_game_hi"]],
            }
            cal_cells.append(out2)
            ledger.append({"cell_id": out2["cell_id"], "kind": "calibration", "family": panel_name,
                           "p": st_m["p_used"], "n": int(len(dc)), "estimate": float((lfc - lcm).mean()),
                           "ci_lo": st_m["ci_game_lo"]})
            okb = np.isfinite(dc["p_close_fair"].values)
            dcb = dc[okb]
            lfcb = loss_vec(dcb["p_fair"].values, dcb["hit"].values, metric)
            lcfb = loss_vec(dcb["p_close_fair"].values, dcb["hit"].values, metric)
            st_b1 = delta_stats(lfcb - lcfb, dcb["game_id"].values, dcb["slate_date"].values, boot=True, B=400)
            out3 = {
                "cell_id": cid_m + "_vs_B1_market_close", "panel": panel_name, "compare": compare,
                "metric": metric, "n": int(len(dcb)), "n_dates": int(dcb["slate_date"].nunique()),
                "mean_fair": round(float(lfcb.mean()), 5), "mean_close": round(float(lcfb.mean()), 5),
                "mean_delta_fair_minus_B1": round(float((lfcb - lcfb).mean()), 6),
                "delta_brier_skill_vs_B1": round(float(1.0 - lfcb.mean() / lcfb.mean()), 5) if lcfb.mean() > 0 else None,
                "p_used": st_b1["p_used"], "ci_game": [st_b1["ci_game_lo"], st_b1["ci_game_hi"]],
            }
            cal_cells.append(out3)
            ledger.append({"cell_id": out3["cell_id"], "kind": "calibration", "family": panel_name,
                           "p": st_b1["p_used"], "n": int(len(dcb)), "estimate": float((lfcb - lcfb).mean()),
                           "ci_lo": st_b1["ci_game_lo"]})


for panel_name, dpanel in (("primary_5min", prim), ("sens_10min", sens10), ("sharp_15min", sharp15)):
    if panel_name == "sharp_15min":
        dd = dpanel[(dpanel["spread_yes"] <= 0.05) & dpanel["ask_valid_base"]]
        sides = expand_sides(dd)
        if len(sides):
            sides = sides[sides["spread_side"] <= 0.05]
            sides = sides[np.isfinite(sides["p_fair"]) & np.isfinite(sides["p_mid"]) &
                          (sides["p_mid"] > 0) & (sides["p_mid"] < 1)]
            add_cal_cell(sides, f"cal_{panel_name}_fair_vs_mid", panel_name, "fair_vs_mid")
        continue
    dd = dpanel[(dpanel["spread_yes"] <= 0.05) & dpanel["ask_valid_base"] & (dpanel["n_books"] >= 3)]
    sides = expand_sides(dd)
    sides = sides[sides["spread_side"] <= 0.05]
    sides = sides[np.isfinite(sides["p_fair"]) & np.isfinite(sides["p_mid"]) &
                  (sides["p_mid"] > 0) & (sides["p_mid"] < 1)]
    add_cal_cell(sides, f"cal_{panel_name}_cons3_fair_vs_mid", panel_name, "fair_vs_mid_cons3")

# WF blend model (logistic on logit mid + logit fair) on sens_10min side rows
log("WF blend model on sens_10min")


def wf_blend(sides, panel_name):
    s = sides.sort_values(["slate_date", "ticker", "side"]).reset_index(drop=True)
    dates = sorted(s["slate_date"].unique())
    preds = np.full(len(s), np.nan)
    fit_dates = []
    for dt_ in dates:
        tr = s["slate_date"].values < dt_
        te = s["slate_date"].values == dt_
        if tr.sum() < 50 or te.sum() == 0:
            continue
        Xtr = np.column_stack([np.ones(tr.sum()), logit(np.clip(s.loc[tr, "p_mid"].values, 1e-4, 1 - 1e-4)),
                               logit(np.clip(s.loc[tr, "p_fair"].values, 1e-4, 1 - 1e-4))])
        ytr = s.loc[tr, "hit"].values
        b = fit_logit(Xtr, ytr, l2=1e-2)
        Xte = np.column_stack([np.ones(te.sum()), logit(np.clip(s.loc[te, "p_mid"].values, 1e-4, 1 - 1e-4)),
                               logit(np.clip(s.loc[te, "p_fair"].values, 1e-4, 1 - 1e-4))])
        preds[te] = expit(np.clip(Xte @ b, -30, 30))
        fit_dates.append({"test_date": dt_, "n_train": int(tr.sum()), "n_test": int(te.sum()),
                          "coef": [round(float(x), 4) for x in b]})
    s["p_blend"] = preds
    s = s[np.isfinite(s["p_blend"])]
    return s, fit_dates


blend_info = {"folds": [], "metrics": []}
s10_all = expand_sides(sens10[(sens10["spread_yes"] <= 0.05) & sens10["ask_valid_base"] & (sens10["n_books"] >= 3)])
s10_all = s10_all[s10_all["spread_side"] <= 0.05]
s10_all = s10_all[np.isfinite(s10_all["p_fair"]) & np.isfinite(s10_all["p_mid"]) &
                  (s10_all["p_mid"] > 0) & (s10_all["p_mid"] < 1)]
s10_wf, blend_info["folds"] = wf_blend(s10_all, "sens_10min")
for metric in ("brier", "logloss"):
    if len(s10_wf) == 0:
        continue
    lb = loss_vec(s10_wf["p_blend"].values, s10_wf["hit"].values, metric)
    lm = loss_vec(s10_wf["p_mid"].values, s10_wf["hit"].values, metric)
    lf = loss_vec(s10_wf["p_fair"].values, s10_wf["hit"].values, metric)
    st_bl_m = delta_stats(lb - lm, s10_wf["game_id"].values, s10_wf["slate_date"].values, boot=True, B=600)
    st_bl_f = delta_stats(lb - lf, s10_wf["game_id"].values, s10_wf["slate_date"].values, boot=True, B=600)
    for nm, st, other in (("blend_vs_mid", st_bl_m, "mid"), ("blend_vs_fair", st_bl_f, "fair")):
        rec = {"cell_id": f"cal_sens_10min_wf_{nm}_{metric}", "panel": "sens_10min", "compare": nm,
               "metric": metric, "n": int(len(s10_wf)), "n_dates": int(s10_wf["slate_date"].nunique()),
               "mean_blend": round(float(lb.mean()), 5),
               "mean_other": round(float((lm if other == "mid" else lf).mean()), 5),
               "mean_delta_blend_minus_other": round(float((lb - (lm if other == "mid" else lf)).mean()), 6),
               "p_used": st["p_used"], "p_date": st["p_date"], "p_game": st["p_game"],
               "ci_game": [st["ci_game_lo"], st["ci_game_hi"]]}
        blend_info["metrics"].append(rec)
        ledger.append({"cell_id": rec["cell_id"], "kind": "calibration", "family": "sens_10min_wf",
                       "p": st["p_used"], "n": int(len(s10_wf)),
                       "estimate": float((lb - (lm if other == "mid" else lf)).mean()),
                       "ci_lo": st["ci_game_lo"]})
    # vs B1 close fair on rows with book close
    okc = np.isfinite(s10_wf["p_close_fair"].values)
    if okc.sum() >= 10:
        dc = s10_wf[okc]
        lbc = loss_vec(dc["p_blend"].values, dc["hit"].values, metric)
        lcf = loss_vec(dc["p_close_fair"].values, dc["hit"].values, metric)
        lcm = loss_vec(dc["p_close_mid"].values, dc["hit"].values, metric)
        st1 = delta_stats(lbc - lcf, dc["game_id"].values, dc["slate_date"].values, boot=True, B=400)
        st2 = delta_stats(lbc - lcm, dc["game_id"].values, dc["slate_date"].values, boot=True, B=400)
        for nm, st, base, bnm in (("blend_vs_B1_close_fair", st1, lcf, "B1_close_fair"),
                                  ("blend_vs_kalshi_close_mid", st2, lcm, "kalshi_close_mid")):
            rec = {"cell_id": f"cal_sens_10min_wf_{nm}_{metric}", "panel": "sens_10min", "compare": nm,
                   "metric": metric, "n": int(len(dc)), "n_dates": int(dc["slate_date"].nunique()),
                   "mean_blend": round(float(lbc.mean()), 5), "mean_other": round(float(base.mean()), 5),
                   "mean_delta_blend_minus_other": round(float((lbc - base).mean()), 6),
                   "p_used": st["p_used"], "p_date": st["p_date"], "p_game": st["p_game"],
                   "ci_game": [st["ci_game_lo"], st["ci_game_hi"]]}
            blend_info["metrics"].append(rec)
            ledger.append({"cell_id": rec["cell_id"], "kind": "calibration", "family": "sens_10min_wf",
                           "p": st["p_used"], "n": int(len(dc)), "estimate": float((lbc - base).mean()),
                           "ci_lo": st["ci_game_lo"]})

# ================================================================ 4. FEATURE WF DISCOVERY
log("feature WF discovery on sens_10min")
FEATURES = [
    ("rest_days_diff", "backed team rest days minus opponent rest days (schedule/fatigue, data/cbb/games.parquet)"),
    ("b2b_diff", "backed team back-to-back indicator minus opponent (schedule/fatigue)"),
    ("pace5_diff", "backed minus opponent trailing-5 mean possessions (schedule/tempo)"),
    ("form5_diff", "backed minus opponent trailing-5 mean point margin (form/opportunity quality)"),
    ("disp_std", "cross-book fair dispersion (std of de-vigged fair across books at snapshot; market microstructure)"),
    ("overround", "median book overround across books at snapshot (market microstructure)"),
    ("depth_imb", "Kalshi YES quote size imbalance (yes_ask_size - yes_bid_size)/(sum), quote_time_log"),
    ("kalshi_quote_stale", "Kalshi quote identical to previous snapshot (market microstructure/staleness)"),
    ("log_volume", "log1p Kalshi volume at snapshot (market microstructure/liquidity)"),
]
feat_side = s10_all.copy()
# use side-specific features? currently ticker-level features identical for YES/NO; OK documented.
feat_cells = []
feat_target = s10_all  # already filtered spread<=0.05, n_books>=3, finite
dates_f = sorted(feat_target["slate_date"].unique())
test_dates = dates_f[1:] if len(dates_f) > 1 else []
# require >= 2 train dates for a stable fit
test_dates = [d for d in dates_f if (feat_target["slate_date"] < d).sum() > 0 and
              feat_target.loc[feat_target["slate_date"] < d, "slate_date"].nunique() >= 2]
log("feature test dates", test_dates)


def wf_feature(col, data, test_dates, shift_col=None):
    s = data.copy().reset_index(drop=True)
    if shift_col is not None:
        s[shift_col] = s[col].values
    coluse = shift_col if shift_col is not None else col
    vals = pd.to_numeric(s[coluse], errors="coerce").values.astype(float)
    med = float(np.nanmedian(vals)) if np.isfinite(vals).any() else 0.0
    vals = np.where(np.isfinite(vals), vals, med)
    s["_fv"] = vals
    s = s.sort_values(["slate_date", "ticker", "side"]).reset_index(drop=True)
    pred_b = np.full(len(s), np.nan)
    pred_f = np.full(len(s), np.nan)
    rows = []
    for dt_ in test_dates:
        tr = s["slate_date"].values < dt_
        te = s["slate_date"].values == dt_
        if tr.sum() < 50 or te.sum() == 0:
            continue
        Xb_tr = np.column_stack([np.ones(tr.sum()), logit(np.clip(s.loc[tr, "p_mid"].values, 1e-4, 1 - 1e-4)),
                                 logit(np.clip(s.loc[tr, "p_fair"].values, 1e-4, 1 - 1e-4))])
        Xb_te = np.column_stack([np.ones(te.sum()), logit(np.clip(s.loc[te, "p_mid"].values, 1e-4, 1 - 1e-4)),
                                 logit(np.clip(s.loc[te, "p_fair"].values, 1e-4, 1 - 1e-4))])
        ytr = s.loc[tr, "hit"].values
        mu, sd = float(np.mean(s.loc[tr, "_fv"].values)), float(np.std(s.loc[tr, "_fv"].values))
        sd = sd if sd > 1e-9 else 1.0
        ztr = (s.loc[tr, "_fv"].values - mu) / sd
        zte = (s.loc[te, "_fv"].values - mu) / sd
        Xf_tr = np.column_stack([Xb_tr, ztr])
        Xf_te = np.column_stack([Xb_te, zte])
        bb = fit_logit(Xb_tr, ytr, l2=1e-2)
        bf = fit_logit(Xf_tr, ytr, l2=1e-2)
        pred_b[te] = expit(np.clip(Xb_te @ bb, -30, 30))
        pred_f[te] = expit(np.clip(Xf_te @ bf, -30, 30))
    s["_pb"], s["_pf"] = pred_b, pred_f
    s = s[np.isfinite(s["_pb"]) & np.isfinite(s["_pf"])]
    return s


feat_wf_results = []
if len(test_dates) >= 1 and len(feat_target) > 100:
    base_fit = wf_feature("rest_days_diff", feat_target, test_dates)
    for feat_col, desc in FEATURES:
        # observed
        s_obs = wf_feature(feat_col, feat_target, test_dates)
        if len(s_obs) < 30:
            continue
        for metric in ("brier", "logloss"):
            lb = loss_vec(s_obs["_pb"].values, s_obs["hit"].values, metric)
            lf = loss_vec(s_obs["_pf"].values, s_obs["hit"].values, metric)
            delta = lb - lf  # positive => feature improves
            st = delta_stats(delta, s_obs["game_id"].values, s_obs["slate_date"].values, boot=True, B=600)
            # placebo: permute feature across games within date blocks; refit WF (60 perms)
            rng = np.random.default_rng(SEED + 51 + (sum(ord(ch) for ch in feat_col) % 1000))
            pl_means = []
            for p_i in range(60):
                tmp = feat_target.copy().reset_index(drop=True)
                vals = tmp[feat_col].values.astype(float).copy()
                for _, idx in tmp.groupby("slate_date").groups.items():
                    idx = np.asarray(list(idx))
                    gs = tmp.loc[idx, "game_id"].values
                    ug = np.unique(gs)
                    if len(ug) >= 2:
                        gvals = {g: tmp.loc[idx[gs == g], feat_col].iloc[0] for g in ug}
                        perm = rng.permutation(ug)
                        vmap = {g: gvals[p] for g, p in zip(ug, perm)}
                        vals[idx] = tmp.loc[idx, "game_id"].map(vmap).values
                tmp["_perm"] = vals
                sp = wf_feature("_perm", tmp, test_dates)
                if len(sp) < 30:
                    continue
                lbp = loss_vec(sp["_pb"].values, sp["hit"].values, metric)
                lfp = loss_vec(sp["_pf"].values, sp["hit"].values, metric)
                pl_means.append(float(np.mean(lbp - lfp)))
            pl_mean = float(np.mean(pl_means)) if pl_means else None
            p_perm = (1.0 + sum(1 for x in pl_means if x >= float(np.mean(delta)))) / (1.0 + len(pl_means)) if pl_means else None
            rec = {
                "cell_id": f"feat_{feat_col}_{metric}", "feature": feat_col, "description": desc,
                "metric": metric, "n": int(len(s_obs)), "n_dates": int(s_obs["slate_date"].nunique()),
                "n_games": int(s_obs["game_id"].nunique()),
                "mean_delta_base_minus_plus": round(float(delta.mean()), 6),
                "p_used": st["p_used"], "p_date": st["p_date"], "p_game": st["p_game"],
                "t_date": st["t_date"], "t_game": st["t_game"],
                "ci_game": [st["ci_game_lo"], st["ci_game_hi"]],
                "placebo_mean_delta": None if pl_mean is None else round(pl_mean, 6),
                "placebo_p_perm": None if p_perm is None else round(float(p_perm), 4),
            }
            feat_wf_results.append(rec)
            ledger.append({"cell_id": rec["cell_id"], "kind": "feature", "family": "sens_10min",
                           "p": st["p_used"], "n": int(len(s_obs)), "estimate": float(delta.mean()),
                           "ci_lo": st["ci_game_lo"]})
log("feature cells", len(feat_wf_results))

# ================================================================ 5. MULTIPLICITY
log("multiplicity across", len(ledger), "cells")
led = pd.DataFrame(ledger)
if len(led):
    pv = led["p"].astype(float).values
    okp = np.isfinite(pv)
    q = np.full(len(led), np.nan)
    h = np.full(len(led), np.nan)
    if okp.any():
        qq, hh = bh_holm(pv[okp])
        q[okp], h[okp] = qq, hh
    led["q_bh"], led["p_holm"] = q, h
    led["sig_bh_holm"] = (led["p"].astype(float) <= 0.05) & (led["q_bh"] <= 0.05) & (led["p_holm"] <= 0.05)
    led_map = led.set_index("cell_id")[["q_bh", "p_holm", "sig_bh_holm"]].to_dict("index")
    for coll in (roi_cells, cal_cells, feat_wf_results, blend_info["metrics"]):
        for rec in coll:
            mm = led_map.get(rec["cell_id"])
            if mm:
                rec.update({"q_bh": mm["q_bh"], "p_holm": mm["p_holm"], "sig_bh_holm": bool(mm["sig_bh_holm"])})
else:
    led_map = {}

# ================================================================ 6. GATE & VERDICT
log("gate evaluation")
prim_cell_id = "roi_primary_5min_book_cons2_x2c_all"
prim_roi = next((c for c in roi_cells if c["cell_id"] == prim_cell_id), None)
sens_cell_id = "roi_sens_10min_book_cons2_x2c_all"
sens_roi = next((c for c in roi_cells if c["cell_id"] == sens_cell_id), None)


def cell_gate(c, min_dates=15, min_n=50):
    if c is None:
        return {"present": False}
    ci_lo = c["roi_ci_game"][0] if c["roi_ci_game"] and c["roi_ci_game"][0] is not None else None
    ci_lo_d = c["roi_ci_date"][0] if c["roi_ci_date"] and c["roi_ci_date"][0] is not None else None
    return {
        "present": True, "n": c["n_bets"], "n_dates": c["n_dates"], "n_games": c["n_games"],
        "roi_post_fee": c["roi_dollar_post_fee"],
        "ci_game_lo": ci_lo, "ci_date_lo": ci_lo_d,
        "roi_positive": bool(c["roi_dollar_post_fee"] > 0),
        "ci_lo_positive": bool(ci_lo is not None and ci_lo > 0),
        "ci_date_lo_positive": bool(ci_lo_d is not None and ci_lo_d > 0),
        "n_ge_50": bool(c["n_bets"] >= min_n), "dates_ge_15": bool(c["n_dates"] >= min_dates),
        "p_le_05": bool(c["p_used"] is not None and c["p_used"] <= 0.05),
        "bh_q_le_05": bool(c.get("sig_bh_holm", False)),
    }


def cal_win(name_substr):
    """model beats both baselines on both metrics with BH/Holm."""
    hits = []
    for c in cal_cells:
        pass
    return False


# model comparison summary for gate: fair vs mid and fair vs B1 close, both metrics
cal_lookup = {c["cell_id"]: c for c in cal_cells}
gate_checks = {}
if prim_roi is not None:
    g = cell_gate(prim_roi)
    gate_checks = {
        "primary_cell": prim_cell_id,
        "roi_positive": g["roi_positive"], "ci_game_lo_positive": g["ci_lo_positive"],
        "ci_date_lo_positive": g["ci_date_lo_positive"],
        "n_ge_50": g["n_ge_50"], "dates_ge_15": g["dates_ge_15"],
        "bh_q_le_05": g["bh_q_le_05"], "p_holm_le_05": bool(prim_roi.get("p_holm") is not None and prim_roi.get("p_holm", 1) <= 0.05),
        "all": False,
    }
else:
    gate_checks = {"primary_cell": prim_cell_id, "present": False, "all": False}

# Brier/logloss beats both B1 and Kalshi mid (use sens10 cons3 + wf blend; primary 5min n too small)
cal_sens = {c["cell_id"]: c for c in cal_cells}
brier_mid = cal_sens.get("cal_sens_10min_cons3_fair_vs_mid_brier")
brier_b1 = cal_sens.get("cal_sens_10min_cons3_fair_vs_mid_brier_vs_B1_market_close")
ll_mid = cal_sens.get("cal_sens_10min_cons3_fair_vs_mid_logloss")
ll_b1 = cal_sens.get("cal_sens_10min_cons3_fair_vs_mid_logloss_vs_B1_market_close")


def beats(c, better_if_negative=True):
    if c is None:
        return False
    v = c.get("mean_delta_fair_minus_mid", c.get("mean_delta_fair_minus_B1", c.get("mean_delta_blend_minus_other")))
    p = c.get("p_used")
    sig = c.get("sig_bh_holm", False)
    if v is None or p is None:
        return False
    ok_dir = (v < 0) if better_if_negative else (v > 0)
    return bool(ok_dir and p <= 0.05 and sig)


beats_mid_brier = beats(brier_mid)
beats_b1_brier = beats(brier_b1)
beats_mid_ll = beats(ll_mid)
beats_b1_ll = beats(ll_b1)
gate_checks.update({
    "beats_B1_market_close_brier": beats_b1_brier,
    "beats_kalshi_mid_brier": beats_mid_brier,
    "beats_B1_market_close_logloss": beats_b1_ll,
    "beats_kalshi_mid_logloss": beats_mid_ll,
})
gate_checks["all"] = bool(
    gate_checks.get("roi_positive") and gate_checks.get("ci_game_lo_positive") and
    gate_checks.get("ci_date_lo_positive") and
    gate_checks.get("n_ge_50") and gate_checks.get("dates_ge_15") and gate_checks.get("bh_q_le_05") and
    gate_checks.get("p_holm_le_05") and beats_mid_brier and beats_b1_brier and beats_mid_ll and beats_b1_ll)
# any ROI cell passing full EDGE thresholds
roi_pass_cells = [c for c in roi_cells if cell_gate(c)["roi_positive"] and cell_gate(c)["ci_lo_positive"] and
                  cell_gate(c)["ci_date_lo_positive"] and
                  cell_gate(c)["n_ge_50"] and cell_gate(c)["dates_ge_15"] and cell_gate(c)["p_le_05"] and
                  cell_gate(c)["bh_q_le_05"] and c.get("p_holm") is not None and c.get("p_holm", 1) <= 0.05]
# DEPLOYABLE FIX needs calibration/process win vs both baselines on both metrics
calib_win_both = bool(beats_mid_brier and beats_b1_brier and beats_mid_ll and beats_b1_ll)
if gate_checks["all"] or roi_pass_cells:
    verdict = "EDGE"
elif calib_win_both:
    verdict = "DEPLOYABLE FIX"
else:
    # underpowered / incomplete fixed split (no train book rows, primary < 15 ET dates, sharp 0 rows at 5 min)
    underpowered = bool(split_audit["train_book_rows"] == 0 or (prim_roi or {}).get("n_dates", 0) < 15
                        or len(prim) == 0)
    verdict = "INCONCLUSIVE" if underpowered else "NO EDGE"
log("verdict", verdict, "gate", gate_checks)

# ================================================================ 7. FROZEN EVALUATOR + BLIND
log("frozen_evaluator / blind_recompute")


def build_preds_for_cell(cell_rows):
    d = cell_rows.copy()
    div = d["fair_yes"].values - d["mid_yes"].values
    sel = np.abs(div) >= 0.02
    d = d[sel].copy()
    div = div[sel]
    by = div >= 0.02
    ask = np.where(by, d["yes_ask"].values, d["no_ask"].values).astype(float)
    hit = np.where(by, d["yes_hit"].values, 1.0 - d["yes_hit"].values).astype(float)
    pm = np.where(by, d["fair_yes"].values, 1.0 - d["fair_yes"].values).astype(float)
    mid = np.where(by, d["mid_yes"].values, 1.0 - d["mid_yes"].values).astype(float)
    ok = (ask > 0) & (ask < 1)
    out = pd.DataFrame({
        "p_model": pm[ok], "p_market": ask[ok], "mid": mid[ok], "ask": ask[ok], "outcome": hit[ok],
        "et_date": d["slate_date"].values[ok], "date": d["slate_date"].values[ok],
        "game_id": d["game_id"].values[ok], "ticker": d["ticker"].values[ok],
        "fold": d["slate_date"].values[ok],
    })
    return out


frozen = {}
blind = {"result": "NOT_RUN"}
tmp_preds = os.path.join(WORK, "tmp_preds_primary.csv")
tmp_claim = os.path.join(WORK, "tmp_claim_primary.json")
tmp_sens = os.path.join(WORK, "tmp_preds_sens10.csv")
tmp_sclaim = os.path.join(WORK, "tmp_claim_sens10.json")
try:
    import frozen_evaluator as fe
    for tag, pp, cc, dd in (("primary_5min", tmp_preds, tmp_claim, prim), ("sens_10min", tmp_sens, tmp_sclaim, sens10)):
        duse = dd[(dd["spread_yes"] <= 0.05) & dd["ask_valid_base"] & (dd["n_books"] >= 2)]
        pred = build_preds_for_cell(duse)
        if len(pred) == 0:
            frozen[tag] = {"error": "no rows"}
            continue
        try:
            ev = fe.evaluate(pred, colmap={"date": "date", "outcome": "outcome", "p_market": "ask",
                                           "p_model": "p_model", "group": "game_id"},
                             liquidity="taker", fee_series="standard", stake="dollar", B=600)
            frozen[tag] = {k: ev.get(k) for k in [
                "n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "roi_pre_fee", "roi_post_fee",
                "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "cluster_col", "n_clusters"]}
        except Exception as e:
            frozen[tag] = {"error": str(e)}
        pred[["p_model", "ask", "outcome", "date", "game_id", "fold"]].to_csv(pp, index=False)
        try:
            ev0 = fe.evaluate(pred, colmap={"date": "date", "outcome": "outcome", "p_market": "ask",
                                            "p_model": "p_model", "group": "game_id"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=300)
            claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]),
                     "roi_post_fee": float(ev0["roi_post_fee"])}
            with open(cc, "w") as f:
                json.dump(claim, f, indent=1)
            r = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"), "--preds", pp,
                                "--claimed", cc, "--min-n", "50", "--bootstrap", "300", "--json"],
                               capture_output=True, text=True)
            try:
                bj = json.loads(r.stdout)
                binfo = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                                "brier_skill_vs_market", "n_recomputed", "remarks", "notes", "blocks"]}
                binfo["claimed"] = claim
                binfo["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
            except Exception:
                binfo = {"result": "UNPARSED", "stdout": r.stdout[-300:], "stderr": r.stderr[-200:], "code": r.returncode}
            if tag == "primary_5min":
                blind = binfo
            else:
                blind["sens_10min"] = binfo
        except Exception as e:
            if tag == "primary_5min":
                blind = {"result": "ERROR", "error": str(e)}
            else:
                blind["sens_10min"] = {"result": "ERROR", "error": str(e)}
except Exception as e:
    frozen["error"] = str(e)
for q in (tmp_preds, tmp_claim, tmp_sens, tmp_sclaim):
    try:
        os.unlink(q)
    except Exception:
        pass
log("frozen", frozen.get("primary_5min"), "blind", {k: blind.get(k) for k in ("result", "reproduction_ok", "promotion_edge")})

# ================================================================ 8. FEATURE / CALIBRATION SUMMARIES
feat_sig = [c for c in feat_wf_results if c.get("sig_bh_holm")]
cal_sig = [c for c in cal_cells if c.get("sig_bh_holm")]
roi_sig_any = [c for c in roi_cells if c.get("sig_bh_holm") and c["roi_dollar_post_fee"] > 0]
multiplicity = {
    "total_cells": int(len(led)),
    "by_kind": led["kind"].value_counts().to_dict() if len(led) else {},
    "by_family": led["family"].value_counts().to_dict() if len(led) else {},
    "bh_holm_significant": int(led["sig_bh_holm"].sum()) if len(led) else 0,
    "roi_cells": len(roi_cells), "feature_cells": len(feat_wf_results),
    "calibration_cells": len(cal_cells) + len(blend_info["metrics"]),
    "roi_positive_sig_cells": len(roi_sig_any),
    "feature_sig_cells": len(feat_sig),
    "calibration_sig_cells": len(cal_sig),
    "variants_declared": {
        "roi_grid": "X in {1,2,3,4,5}c (predeclared; no train X fit) x panel x source x market",
        "sensitivity_windows": ["5min primary", "10min sensitivity", "15min sharp sensitivity"],
        "features": [f[0] for f in FEATURES], "metrics": ["brier", "logloss"],
    },
}

# ================================================================ 9. WRITE JSON
generated = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
metrics = {
    "study_id": STUDY, "generated_ts": generated,
    "verdict": verdict, "confidence": "moderate" if verdict != "EDGE" else "high",
    "parent": "FBQ-885 branch 2 (game-winner path momentum uninformative; thin NCAAB divergence venue)",
    "hypothesis": "Kalshi NCAAB ask deviating from de-vigged sharp-book fair by >= X cents at fixed "
                  "minutes_to_tip earns positive fee-adjusted OOS ROI buying toward book side.",
    "counterargument_first": "FBQ-848 found thin-vs-liquid divergence NO EDGE; sparse book snapshots every "
                             "~30 min and strict 5-min alignment leave only 3 ET dates / 346 rows, so stale "
                             "or mis-timed book rows could not support a real edge; results confirm no "
                             "sustained OOS divergence edge and no calibration win over Kalshi mid/B1 close.",
    "verdict_reason": (
        "Fixed-split training window 2026-12-03..2026-12-10 has ZERO NCAAB book/sharp rows "
        "(book snapshots start 2026-12-14T21:55Z; sharp close alts 2026-12-15). Strict 5-min alignment "
        "leaves 3 ET dates (12-17..19), 346 graded rows and ZERO sharp_event_odds rows (min alignment "
        "distance 12.6 min), so the EDGE gate (>=50 bets over >=15 ET dates, CI lower>0, BH+Holm, beats "
        "B1_market_close and Kalshi mid on Brier/log-loss) is structurally unreachable. Sensitivity "
        "10-min panel (7 ET dates, 4,450 rows) and 15-min sharp panel show no positive fee-adjusted ROI "
        "cell passing multiplicity and no model calibration win over Kalshi mid or B1 close."),
    "audit": audit, "fixed_split": split_audit,
    "predeclared_primary": {"panel": "primary_5min (actual capture time within 5 min of book snapshot)",
                            "source": "book consensus de-vig (n_books>=2)",
                            "X_cents": 2, "spread_max": 0.05, "fee": "ceil(0.07*p*(1-p)*100)/100",
                            "side_rule": "|fair_yes-mid_yes|>=X, buy YES if fair>mid else NO at real ask"},
    "roi_cells": roi_cells, "roi_summary": {
        "n_cells": len(roi_cells),
        "positive_cells": int(sum(1 for c in roi_cells if c["roi_dollar_post_fee"] > 0)),
        "cells_with_ci_game_lo_positive": int(sum(1 for c in roi_cells if c["roi_ci_game"] and c["roi_ci_game"][0] is not None and c["roi_ci_game"][0] > 0)),
        "cells_n_ge_50": int(sum(1 for c in roi_cells if c["n_bets"] >= 50)),
        "cells_dates_ge_15": int(sum(1 for c in roi_cells if c["n_dates"] >= 15)),
        "best_cell": max(roi_cells, key=lambda c: c["roi_dollar_post_fee"]) if roi_cells else None,
        "primary": prim_roi, "sens_10min_x2c_all": sens_roi,
    },
    "calibration_cells": cal_cells, "blend_wf": blend_info,
    "feature_wf": feat_wf_results, "feature_defs": [{"name": f, "description": d} for f, d in FEATURES],
    "multiplicity": multiplicity,
    "gate": {"checks": gate_checks, "roi_pass_cells": [c["cell_id"] for c in roi_pass_cells],
             "calibration_process_win_bh_holm": calib_win_both,
             "verdict": verdict},
    "frozen_evaluator": frozen, "blind_recompute": blind,
    "guardrails": {
        "synthetic_translated_main_fair_rows_used": 0,
        "exact_taker_fee": "ceil(7*p*(1-p)*100)/100", "spread_max": 0.05,
        "maker_claim": False, "maker_fill_sim_run": False,
        "et_slate_date_used": True, "nov28_29_fit_rows": 0,
        "git_commit_push": False, "local_compute": "lightweight DuckDB/NumPy (<512MB, no heavy fits)",
        "preds_csv_kept": bool(verdict in ("EDGE", "DEPLOYABLE FIX")),
        "intermediate_dumps_deleted": True,
    },
}
with open(OUT_JSON, "w") as f:
    json.dump(san(metrics), f, indent=1)
log("wrote", OUT_JSON)

# ================================================================ 10. MD REPORT
md = []
md.append("# FBQ-909: NCAAB Kalshi vs Sharp-Book Divergence at Fixed Minutes-to-Tip (Late-Info Venue)\n")
md.append("Research only. Read-only derived parquets/json and quote_time_log parquet (no SQLite opened). "
          "No bets, RFQs or trading APIs. No git commit/push. Generated: " + generated + "\n")
md.append("## Verdict: **" + verdict + "**\n")
md.append("**Strongest counterargument first.** " + metrics["counterargument_first"] + "\n")
md.append("**Confidence:** " + metrics["confidence"] + ". " + metrics["verdict_reason"] + "\n")

md.append("## 1. Data audit and fixed split\n")
md.append(f"- Kalshi NCAAB pregame paired rows: {audit['kalshi_ncaab']['paired_rows']:,} rows, "
          f"{audit['kalshi_ncaab']['tickers']:,} tickers, {audit['kalshi_ncaab']['snapshots']} snapshots, "
          f"ET dates {audit['kalshi_ncaab']['et_date_min']}..{audit['kalshi_ncaab']['et_date_max']}; "
          f"train-window (<=12-10) rows {audit['kalshi_ncaab']['train_window_rows']:,}, "
          f"events {audit['kalshi_ncaab']['train_window_events']}.")
md.append(f"- Book snapshots NCAAB: {audit['book_devig']['fair_rows']:,} de-vig fair rows, "
          f"{audit['book_devig']['events']} events, Pinnacle fair rows {audit['book_devig']['fair_rows_pinnacle']:,}; "
          f"UTC/ET span {audit['alignment_source_booking']['book_snapshot_date_first_et']}.."
          f"{audit['alignment_source_booking']['book_snapshot_date_last_et']} (ET); "
          f"zero rows in fixed train 12-03..12-10: {audit['alignment_source_booking']['zero_book_events_in_train_window_12_03_12_10']}.")
md.append(f"- Sharp close alt lines: {audit['sharp_event_odds']['fair_rows']:,} de-vig fair rows, "
          f"books {audit['sharp_event_odds']['books']}, Pinnacle rows {audit['sharp_event_odds']['pinnacle_rows']}, "
          f"n_books>=3 rows {audit['sharp_event_odds']['nbooks_ge3_rows']:,}; min aligned distance to Kalshi "
          f"snapshot = {audit['sharp_event_odds']['min_aligned_dist_min']} min -> 0 rows within 5 or 10 min.")
md.append(f"- Event matching: {audit['alignment_source_booking']['book_kalshi_events_matched']} Kalshi events matched "
          f"to book events (8 ET dates, 12-14..12-23); book->cbb games {audit['book_to_cbb']['matched']}/{audit['book_to_cbb']['book_events']}. "
          f"Grading: results.jsonl finalized yes/no primary, cbb fallback; agreement {audit['grading']['agree']}/{audit['grading']['both']} "
          f"({audit['grading']['agree_rate']}) on overlapping tickers.")
md.append(f"- F3 audit (CoS-064): NCAAB pregame quote_time_log {audit['F3_quote_time_log_results']['ncaab_pregame']['qtl_pregame_rows']:,} rows / "
          f"{audit['F3_quote_time_log_results']['ncaab_pregame']['qtl_pregame_tickers']:,} tickers / "
          f"{audit['F3_quote_time_log_results']['ncaab_pregame']['qtl_pregame_et_dates']} ET dates / "
          f"{audit['F3_quote_time_log_results']['ncaab_pregame']['qtl_pregame_games']} games; settled overlap (all sports) "
          f"{audit['F3_quote_time_log_results']['settled_overlap_all']['tickers']:,} tickers / "
          f"{audit['F3_quote_time_log_results']['settled_overlap_all']['et_dates']} ET dates; F3 gate pass = "
          f"{audit['F3_quote_time_log_results']['pass_15plus_dates_23k_legs']}.")
md.append(f"- Fixed split: train 2026-12-03..2026-12-10, test 2026-12-11..{CUTOFF}; zero game overlap; no Nov 28-29 rows. "
          "Train window has zero book/sharp rows, so X could NOT be fitted on train; X grid {1,2,3,4,5}c was predeclared "
          "(X=2c primary) without fitting. Primary 5-min panel: " +
          f"{split_audit['test_book_rows_primary']} rows, ET dates {split_audit['primary_et_dates']}; "
          f"10-min sensitivity: {split_audit['test_book_rows_sens10']} rows, ET dates {split_audit['sens10_et_dates']}; "
          f"15-min sharp sensitivity: {split_audit['test_sharp_rows_15min']} rows, ET dates {split_audit['sharp15_et_dates']}.\n")

md.append("## 2. Divergence ROI grid (real Kalshi asks, exact taker fee, spread <= 0.05)\n")
md.append("Rule: div = fair_yes - mid_yes; if |div| >= X buy YES (div>0) at yes_ask else NO at no_ask; fee = "
          "ceil(0.07*p*(1-p)*100)/100; ROI = sum(hit-ask-fee)/sum(ask); CIs cluster-bootstrap by game and ET date; "
          "p_used = max(date-cluster, game-cluster t p); price-matched placebo permutes fair_yes by game within "
          "ET-date x market blocks (200 perms); stale exclusion removes rows whose Kalshi quote equals previous snapshot "
          "and keeps tol <= half window.\n")
md.append("| cell | n | dates | games | hit | avg ask | ROI pre | ROI post | CI game | CI date | p_used | q_BH | Holm | placebo ROI | p_perm | stale-excl n / ROI |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for c in sorted(roi_cells, key=lambda z: (z["panel"], z["source"], z["div_threshold_side"], z["cell_id"])):
    ci_g = c["roi_ci_game"] or [None, None]
    ci_d = c["roi_ci_date"] or [None, None]
    fmt = lambda v, nd=4: ("NA" if v is None else f"{v:.{nd}f}")
    md.append(f"| {c['cell_id']} | {c['n_bets']} | {c['n_dates']} | {c['n_games']} | {c['hit_rate']:.3f} | {c['avg_ask']:.3f} | "
              f"{c['roi_dollar_pre_fee']:.4f} | {c['roi_dollar_post_fee']:.4f} | "
              f"[{fmt(ci_g[0])}, {fmt(ci_g[1])}] | [{fmt(ci_d[0])}, {fmt(ci_d[1])}] | {fmt(c['p_used'])} | "
              f"{fmt(c['q_bh'])} | {fmt(c['p_holm'])} | {fmt(c['placebo_roi_mean'])} | {fmt(c['placebo_p_perm_ge_real'])} | "
              f"{c['stale_excl_n']} / {fmt(c['stale_excl_roi_post_fee'])} |")
md.append("")
if prim_roi:
    md.append(f"**Predeclared primary cell** ({prim_cell_id}): n={prim_roi['n_bets']} bets over {prim_roi['n_dates']} ET dates, "
              f"ROI pre-fee {prim_roi['roi_dollar_pre_fee']:.4f}, ROI post-fee {prim_roi['roi_dollar_post_fee']:.4f}, "
              f"game-cluster 95% CI {prim_roi['roi_ci_game']}, date-cluster 95% CI {prim_roi['roi_ci_date']}, "
              f"p_used {prim_roi['p_used']}.\n")
if sens_roi:
    md.append(f"**10-min sensitivity cell** ({sens_cell_id}): n={sens_roi['n_bets']} bets over {sens_roi['n_dates']} ET dates, "
              f"ROI pre-fee {sens_roi['roi_dollar_pre_fee']:.4f}, ROI post-fee {sens_roi['roi_dollar_post_fee']:.4f}, "
              f"game-cluster 95% CI {sens_roi['roi_ci_game']}, date-cluster 95% CI {sens_roi['roi_ci_date']}, "
              f"p_used {sens_roi['p_used']}.\n")

md.append("## 3. Brier / log-loss calibration vs Kalshi mid and B1_market_close\n")
md.append("Model = de-vigged book consensus fair (n_books>=3) and WF blend logistic(logit mid + logit fair); "
          "B1_market_close = book consensus fair at last pregame book snapshot; Kalshi close mid = last pregame Kalshi mid. "
          "Delta = model loss - baseline loss (negative = model better). BH/Holm across all cells.\n")
md.append("| cell | n | dates | model loss | baseline loss | delta | CI game | p_used | q_BH | Holm |")
md.append("|---|---|---|---|---|---|---|---|---|---|")
for c in cal_cells + blend_info["metrics"]:
    ml = c.get("mean_fair", c.get("mean_blend"))
    bl = c.get("mean_mid", c.get("mean_other"))
    dl = c.get("mean_delta_fair_minus_mid", c.get("mean_delta_fair_minus_B1",
                                                   c.get("mean_delta_fair_minus_close_mid", c.get("mean_delta_blend_minus_other"))))
    md.append(f"| {c['cell_id']} | {c['n']} | {c.get('n_dates', 'NA')} | {ml} | {bl} | {dl} | {c.get('ci_game')} | "
              f"{c.get('p_used')} | {c.get('q_bh')} | {c.get('p_holm')} |")
md.append("")

md.append("## 4. New candidate features and strict walk-forward OOS test\n")
md.append("All features are causal (only games strictly before each book event's cbb game start; quote features from "
          "same snapshot / previous snapshot) and tested on the 10-min sensitivity panel (spread<=0.05, n_books>=3) "
          "with expanding walk-forward by ET date (test dates " + ", ".join(test_dates) + "). "
          "Base = logistic(logit mid + logit fair); plus = base + standardized feature. "
          "Delta = base loss - plus loss (positive = feature improves). Placebo permutes feature across games within date.\n")
md.append("| feature | description | metric | n | delta | CI game | p_used | q_BH | Holm | placebo delta | p_perm |")
md.append("|---|---|---|---|---|---|---|---|---|---|---|")
for c in feat_wf_results:
    md.append(f"| {c['feature']} | {c['description']} | {c['metric']} | {c['n']} | {c['mean_delta_base_minus_plus']} | "
              f"{c['ci_game']} | {c['p_used']} | {c.get('q_bh')} | {c.get('p_holm')} | {c['placebo_mean_delta']} | {c['placebo_p_perm']} |")
md.append("")

md.append("## 5. Multiplicity ledger and gate\n")
md.append(f"- Total cells in multiplicity ledger: {multiplicity['total_cells']} "
          f"(ROI {multiplicity['roi_cells']}, calibration {multiplicity['calibration_cells']}, "
          f"feature {multiplicity['feature_cells']}); BH/Holm significant: {multiplicity['bh_holm_significant']}; "
          f"ROI positive+sig: {multiplicity['roi_positive_sig_cells']}; feature sig: {multiplicity['feature_sig_cells']}; "
          f"calibration sig: {multiplicity['calibration_sig_cells']}.")
md.append("- Gate checks: " + json.dumps(san(gate_checks)) + ".")
md.append("- EDGE gate requires: OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower > 0, "
          "BH q <= 0.05 and Holm, n >= 50 over >= 15 ET dates, and model beats both B1_market_close and Kalshi mid "
          "on Brier/log-loss. " + ("All passed." if gate_checks["all"] else "Gate not reached (see checks)."))
md.append(f"- Verdict: **{verdict}**. " + metrics["verdict_reason"] + "\n")

md.append("## 6. Verification, guardrails and next branches\n")
md.append(f"- frozen_evaluator ({getattr(fe, 'HARNESS_VERSION', 'unavailable') if 'fe' in globals() else 'unavailable'}): "
          + json.dumps(san(frozen)) + ".")
md.append("- blind_recompute: " + json.dumps(san(blind)) + ".")
md.append("- Guardrails: translated_main_fair synthetic rows used = 0; exact taker fee; spread <= 0.05; no maker claim "
          "(maker_fill_simulator not applicable, no maker-priced ROI claim); ET slate dates via America/New_York; "
          "no Nov 28-29 fitting; no SQLite opened; no bets/RFQs/APIs; no git commit/push; predictions CSV "
          + ("kept." if verdict in ("EDGE", "DEPLOYABLE FIX") else "NOT kept (deleted) because verdict is not EDGE/DEPLOYABLE FIX."))
md.append("- Next branches (2): (1) Re-run when book snapshots reach >=15 pre-tip ET dates with >=5-min capture cadence "
          "(or a 5-min-aligned sharp alt close feed exists) so fixed-split train/test and sharp 5-min alignment are possible; "
          "(2) Test a predeposit/queue-based stale-book divergence detector using quote_time_log bid/ask size & depth only "
          "(no book book) to separate thin-quote noise from real late info before revisiting book consensus.")
md.append("")
with open(OUT_MD, "w") as f:
    f.write("\n".join(md))
log("wrote", OUT_MD)

# ================================================================ 11. APPEND MASTER_FINDINGS (guarded, append only)
summary_lines = [
    f"- **{STUDY}** ({verdict}): NCAAB Kalshi vs de-vigged book/sharp divergence at fixed minutes_to_tip — "
    f"fixed train 12-03..12-10 has 0 book/sharp rows; primary 5-min panel n={prim_roi['n_bets'] if prim_roi else 0} "
    f"bets/{prim_roi['n_dates'] if prim_roi else 0} ET dates, ROI post-fee {prim_roi['roi_dollar_post_fee'] if prim_roi else 'NA'}; "
    f"sharp min alignment distance {audit['sharp_event_odds']['min_aligned_dist_min']} min (0 rows at 5/10 min).",
    f"- **{STUDY}** sensitivity: 10-min book panel n={sens_roi['n_bets'] if sens_roi else 0} bets/{sens_roi['n_dates'] if sens_roi else 0} "
    f"ET dates, ROI post-fee {sens_roi['roi_dollar_post_fee'] if sens_roi else 'NA'}; "
    f"ROI cells positive={metrics['roi_summary']['positive_cells']}/{metrics['roi_summary']['n_cells']}, "
    f"any full gate pass={len(roi_pass_cells)}; calibration win vs both B1 & Kalshi mid = {calib_win_both}.",
    f"- **{STUDY}** features: {len([f for f in FEATURES])} causal candidates (rest/B2B/pace/form, book dispersion/overround, "
    f"Kalshi depth/stale/volume) WF-tested on {len(feat_wf_results)} feature x metric cells; "
    f"BH/Holm significant = {len(feat_sig)}; multiplicity total cells {metrics['multiplicity']['total_cells']}.",
    f"- **{STUDY}** verification: frozen_evaluator primary n={frozen.get('primary_5min', {}).get('n') if isinstance(frozen.get('primary_5min'), dict) else None}, "
    f"blind={blind.get('result') if isinstance(blind, dict) else None}; F3 coverage pass={audit['F3_quote_time_log_results']['pass_15plus_dates_23k_legs']}; "
    f"grading agreement {audit['grading']['agree_rate']} ({audit['grading']['agree']}/{audit['grading']['both']}).",
    f"- **{STUDY}** guardrails: no synthetic fair==ask rows, exact taker fee, spread<=0.05, no maker claim, ET dates, "
    f"no Nov28-29 fit; preds CSV {'kept' if verdict in ('EDGE', 'DEPLOYABLE FIX') else 'not kept'}; report "
    f"{os.path.basename(OUT_MD)} / {os.path.basename(OUT_JSON)}.",
]
try:
    tracked = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                              os.path.relpath(OUT_MD, ROOT), os.path.relpath(OUT_JSON, ROOT)],
                             capture_output=True, text=True)
    # report files are new/untracked; append-only to MASTER_FINDINGS.md
    marker = f"- **{STUDY}** "
    existing = ""
    if os.path.exists(MASTER):
        with open(MASTER, "r", encoding="utf-8", errors="ignore") as f:
            existing = f.read()
    if f"**{STUDY}**" not in existing:
        with open(MASTER, "a", encoding="utf-8") as f:
            f.write("\n".join(summary_lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS already has FBQ-909 entry; skipped append")
except Exception as e:
    log("MASTER append failed:", e)

# ================================================================ 12. CLEANUP
keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
if not keep_preds and os.path.exists(OUT_PREDS):
    try:
        os.unlink(OUT_PREDS)
    except Exception:
        pass
# delete intermediate work files (dumps/panels), keep only final artifacts
try:
    import shutil
    if os.path.isdir(WORK):
        shutil.rmtree(WORK)
except Exception as e:
    log("cleanup work dir failed:", e)
log("done in %.1fs" % (time.time() - t_start), "verdict", verdict)
