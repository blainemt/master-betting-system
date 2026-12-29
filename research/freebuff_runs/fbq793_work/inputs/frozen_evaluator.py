#!/usr/bin/env python3
# FROZEN EVALUATOR — DO NOT EDIT FROM RESEARCH WORKERS
"""XRES-004: frozen, canonical evaluation module for Freebuff/OpenCode research studies.

Research workers may IMPORT this module and run its CLI. They must not edit it: every study is
graded with the same splits, the same Kalshi fee schedule and the same metric definitions, so
numbers are comparable across studies and future-data leakage is structurally prevented.
Changes to this file are made only by the harness/coordinator owner; bump HARNESS_VERSION.

What it owns
- Temporal walk-forward splits (strict chronological by date/time column). Raises LookaheadError if
  any train timestamp >= any test/eval timestamp, if split labels are not chronological, or if the
  same game/group id appears in both train and test.
- Exact Kalshi fee schedule (per order, rounded UP to the next cent):
      fee = ceil(rate * C * P * (1 - P) * 100) / 100   dollars
      taker rate 0.07; maker rate 0.0 (standard series), 0.0175 (maker-fee series),
      0.035 (combo / RFQ maker series).
- Core metrics: Brier, Brier skill vs market price, log-loss, ECE (10 equal-width bins),
  flat-$1 net ROI pre-fee and post-fee (and one-contract ROI), Wilson 95% CI on hit rate,
  bootstrap 95% CI on ROI (row bootstrap, plus game/date cluster bootstrap when a cluster column
  exists), one-sided bootstrap p-value for ROI <= 0, average CLV (if a closing price is present),
  n and effective sample size.
- Multiple-testing correction from the append-only log: number of variants tried per study/family,
  Bonferroni and Benjamini-Hochberg adjusted p-values / thresholds.
- Append-only experiment log: every evaluation appends one compact JSONL row (timestamp PT,
  study_id, variant_id, family, status keep|discard|crash, n, brier, roi_post_fee, p_value,
  predictions sha256, ...) to research/freebuff_runs/experiment_log.jsonl under fcntl.flock.
  Crashed evaluations are logged too, so the multiplicity count includes failures.

Canonical prediction table (CSV / JSON list-of-records / {"rows": [...]} / parquet)
  required : outcome (aliases hit, y, won, result, label) in {0,1}
  dates    : date (aliases game_date, event_date, event_time, start_time, ts, timestamp)
  price    : p_market (aliases price, ask, entry_price, p_entry) = price of the side bought
  model    : p_model (aliases pred, prediction, p_pred, model_prob) = P(side bought wins)
  optional : p_close, fee_type (taker|maker|maker_series|combo_maker), fee_series, contracts,
             split (train/test/...), group/game id (gid, game_id, cluster, event_id)
  Use --col canonical=actual to map other column names, e.g. --col p_model=pred_logistic.

CLI
  python3 frozen_evaluator.py eval --preds FILE --study-id ID --variant-id V [--status keep|discard]
        [--family F] [--p-value P] [--liquidity taker|maker] [--fee-series standard|maker_fee|combo]
        [--stake dollar|contract] [--col p_model=...] [--log PATH] [--no-log] [--out metrics.json]
  python3 frozen_evaluator.py check-split --train FILE --test FILE [--date-col date] [--group-col gid]
  python3 frozen_evaluator.py walk-forward --preds FILE [--n-folds 3] [--date-col date]
  python3 frozen_evaluator.py multiplicity --study-id ID [--family F] [--scope study|family|all] [--log PATH]
  python3 frozen_evaluator.py log --study-id ID --variant-id V --status crash [--note TEXT]
  python3 frozen_evaluator.py version
"""
# FROZEN EVALUATOR — DO NOT EDIT FROM RESEARCH WORKERS
import argparse
import datetime as _dt
import fcntl
import hashlib
import json
import math
import os
import sys

HARNESS_VERSION = "frozen_evaluator/1.0.1"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LOG = os.path.join(HERE, "experiment_log.jsonl")

TAKER_RATE = 0.07
MAKER_RATES = {"standard": 0.0, "maker_fee": 0.0175, "combo": 0.035, "combo_maker": 0.035}
VALID_STATUS = ("keep", "discard", "crash")
MIN_N = 50

ALIASES = {
    "date": ["date", "game_date", "event_date", "event_time", "start_time", "tip_time", "ts", "timestamp", "datetime"],
    "outcome": ["outcome", "hit", "y", "won", "result", "label", "win"],
    "p_market": ["p_market", "price", "ask", "entry_price", "p_entry", "market_prob", "p_ask"],
    "p_model": ["p_model", "pred", "prediction", "p_pred", "model_prob", "p_hat", "prob_model"],
    "p_close": ["p_close", "close", "closing_price", "p_closing", "close_price"],
    "fee_type": ["fee_type", "liquidity", "order_type", "fill_type"],
    "fee_series": ["fee_series", "series_fee_type"],
    "contracts": ["contracts", "count", "qty", "quantity"],
    "split": ["split", "set", "fold_split", "partition"],
    "group": ["gid", "game_id", "group", "cluster", "event_id", "event_ticker"],
}


class LookaheadError(ValueError):
    """Raised when a split is not strictly chronological (train data at/after test data)."""


class InputError(ValueError):
    """Raised when the prediction table is missing required columns or has invalid values."""


# ----------------------------------------------------------------------------------------------
# Kalshi fees
# ----------------------------------------------------------------------------------------------
def _ceil_cent(x):
    """Round a dollar amount UP to the next cent, robust to float noise."""
    import numpy as np
    cents = np.asarray(x, dtype=float) * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def fee_rate(liquidity="taker", fee_series="standard"):
    liq = str(liquidity or "taker").strip().lower()
    if liq in ("taker", "take"):
        return TAKER_RATE
    if liq in ("maker", "resting", "limit", "maker_series", "combo_maker"):
        if liq == "maker_series":
            return MAKER_RATES["maker_fee"]
        if liq == "combo_maker":
            return MAKER_RATES["combo"]
        fs = str(fee_series or "standard").strip().lower()
        if fs not in MAKER_RATES:
            raise InputError("unknown fee_series %r (standard|maker_fee|combo)" % fee_series)
        return MAKER_RATES[fs]
    raise InputError("unknown liquidity/fee_type %r (taker|maker|maker_series|combo_maker)" % liquidity)


def kalshi_fee(contracts, price, liquidity="taker", fee_series="standard"):
    """Exact Kalshi fee in dollars for one order: ceil(rate*C*P*(1-P)*100)/100."""
    import numpy as np
    c = np.asarray(contracts, dtype=float)
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    rate = fee_rate(liquidity, fee_series)
    if rate == 0.0:
        z = np.zeros(np.broadcast(c, p).shape)
        return float(z) if z.ndim == 0 else z
    return _ceil_cent(rate * c * p * (1.0 - p))


def taker_fee(contracts, price):
    return kalshi_fee(contracts, price, "taker")


def maker_fee(contracts, price, fee_series="standard"):
    return kalshi_fee(contracts, price, "maker", fee_series)


# ----------------------------------------------------------------------------------------------
# Loading / column mapping
# ----------------------------------------------------------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_table(path):
    import pandas as pd
    low = str(path).lower()
    if low.endswith(".parquet") or low.endswith(".pq"):
        return pd.read_parquet(path)
    if low.endswith(".jsonl"):
        return pd.read_json(path, lines=True)
    if low.endswith(".json"):
        with open(path) as f:
            obj = json.load(f)
        if isinstance(obj, dict):
            for k in ("rows", "predictions", "preds", "data", "records", "legs"):
                if isinstance(obj.get(k), list):
                    return pd.DataFrame(obj[k])
            if obj and all(isinstance(v, list) for v in obj.values()):
                return pd.DataFrame(obj)
            raise InputError("JSON predictions must be a list of records or contain a rows/predictions list")
        return pd.DataFrame(obj)
    sep = "\t" if low.endswith(".tsv") else ","
    return pd.read_csv(path, sep=sep)


def resolve_columns(df, overrides=None):
    overrides = overrides or {}
    lower = {}
    for c in df.columns:
        lower.setdefault(str(c).lower(), c)
    mapping = {}
    for canon, names in ALIASES.items():
        if canon in overrides:
            want = overrides[canon]
            if want not in df.columns:
                raise InputError("--col %s=%s: column not found (have: %s)" % (canon, want, ", ".join(map(str, df.columns))))
            mapping[canon] = want
            continue
        for nm in names:
            if nm in lower:
                mapping[canon] = lower[nm]
                break
    return mapping


def parse_times(series):
    import pandas as pd
    s = series
    if pd.api.types.is_numeric_dtype(s):
        vals = pd.to_numeric(s, errors="coerce")
        if vals.dropna().gt(1e11).all():
            return pd.to_datetime(vals, unit="ms", errors="coerce", utc=True)
        if vals.dropna().gt(1e8).all():
            return pd.to_datetime(vals, unit="s", errors="coerce", utc=True)
        return pd.to_datetime(vals.astype("Int64").astype(str), format="%Y%m%d", errors="coerce", utc=True)
    return pd.to_datetime(s.astype(str), errors="coerce", utc=True, format="mixed")


# ----------------------------------------------------------------------------------------------
# Splits
# ----------------------------------------------------------------------------------------------
def assert_chronological(train_times, test_times, train_groups=None, test_groups=None):
    """Raise LookaheadError unless max(train time) < min(test time) (and no shared group ids)."""
    import pandas as pd
    tr_all = pd.Series(list(train_times))
    te_all = pd.Series(list(test_times))
    tr = pd.to_datetime(tr_all, errors="coerce", utc=True).dropna()
    te = pd.to_datetime(te_all, errors="coerce", utc=True).dropna()
    if len(tr) == 0 or len(te) == 0:
        raise LookaheadError("empty train (%d) or test (%d) timestamps" % (len(tr), len(te)))
    bad_parse = int(len(tr_all) - len(tr) + len(te_all) - len(te))
    if bad_parse:
        raise LookaheadError("%d unparseable timestamps in split inputs" % bad_parse)
    tr_max, te_min = tr.max(), te.min()
    if not (tr_max < te_min):
        n_bad_train = int((tr >= te_min).sum())
        raise LookaheadError(
            "lookahead leakage: max train time %s >= min test time %s (%d train rows at/after the first test row)"
            % (tr_max, te_min, n_bad_train))
    if train_groups is not None and test_groups is not None:
        shared = set(pd.Series(list(train_groups)).dropna().astype(str)) & set(pd.Series(list(test_groups)).dropna().astype(str))
        if shared:
            raise LookaheadError("group leakage: %d game/group ids appear in both train and test (e.g. %s)"
                                 % (len(shared), ", ".join(sorted(shared)[:5])))
    return {"train_max": str(tr_max), "test_min": str(te_min), "n_train": int(len(tr)), "n_test": int(len(te))}


TRAIN_LABELS = ("train", "fit", "training")
TEST_LABELS = ("test", "eval", "oos", "holdout", "val", "valid", "validation", "forward")


def check_split_labels(df, date_col, split_col, group_col=None):
    lab = df[split_col].astype(str).str.lower().str.strip()
    tr = df[lab.isin(TRAIN_LABELS)]
    te = df[lab.isin(TEST_LABELS)]
    if len(tr) == 0 or len(te) == 0:
        return {"checked": False, "reason": "split column %r has no recognizable train/test labels (labels seen: %s)"
                % (split_col, ", ".join(sorted(set(lab))[:8]))}
    info = assert_chronological(parse_times(tr[date_col]), parse_times(te[date_col]),
                                tr[group_col] if group_col else None, te[group_col] if group_col else None)
    info["checked"] = True
    return info


def walk_forward_splits(df, date_col="date", n_folds=3, min_train_frac=0.4):
    """Expanding-window walk-forward folds on ordered dates. Every fold is verified chronological."""
    import numpy as np
    t = parse_times(df[date_col])
    if t.isna().any():
        raise InputError("%d unparseable values in date column %r" % (int(t.isna().sum()), date_col))
    tn = t.dt.tz_convert(None) if getattr(t.dt, "tz", None) is not None else t
    dates = np.array(sorted(tn.unique()))
    if len(dates) < n_folds + 1:
        raise InputError("only %d distinct dates; cannot build %d walk-forward folds" % (len(dates), n_folds))
    start = int(math.floor(len(dates) * min_train_frac))
    start = max(1, min(start, len(dates) - n_folds))
    blocks = np.array_split(np.arange(start, len(dates)), n_folds)
    folds = []
    tv = tn.values
    for b in blocks:
        if len(b) == 0:
            continue
        test_dates = dates[b]
        tr_idx = np.where(tv < test_dates[0])[0]
        te_idx = np.where((tv >= test_dates[0]) & (tv <= test_dates[-1]))[0]
        assert_chronological(t.iloc[tr_idx], t.iloc[te_idx])
        folds.append((tr_idx, te_idx))
    return folds


# ----------------------------------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------------------------------
def _clip_prob(p):
    import numpy as np
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)


def brier(p, y):
    import numpy as np
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def log_loss(p, y):
    import numpy as np
    p = _clip_prob(p)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(p, y, bins=10):
    import numpy as np
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    table = []
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        conf = float(p[m].mean())
        acc = float(y[m].mean())
        tot += nb / len(p) * abs(acc - conf)
        table.append({"bin": "[%.1f,%.1f%s" % (edges[b], edges[b + 1], "]" if b == bins - 1 else ")"),
                      "n": nb, "mean_pred": round(conf, 6), "hit_rate": round(acc, 6)})
    return float(tot), table


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    ph = k / n
    den = 1 + z * z / n
    centre = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(centre - half), float(centre + half)]


def _roi_components(y, price, contracts, fees):
    profit_pre = contracts * (y - price)
    capital_pre = contracts * price
    return profit_pre, capital_pre, profit_pre - fees, capital_pre + fees


def _ratio(num, den):
    s = den.sum()
    return float(num.sum() / s) if s > 0 else float("nan")


def bootstrap_roi(profit, capital, clusters=None, B=2000, seed=20261216):
    """Percentile bootstrap 95% CI of ROI and one-sided p-value P(ROI<=0). Cluster bootstrap if clusters given."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = len(profit)
    if n == 0:
        return [None, None], None
    if clusters is None:
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, n, n)
            d = capital[ii].sum()
            stats[b] = profit[ii].sum() / d if d > 0 else np.nan
    else:
        import pandas as pd
        codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
        C = len(uniq)
        num = np.bincount(codes, weights=profit, minlength=C)
        den = np.bincount(codes, weights=capital, minlength=C)
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            d = den[ii].sum()
            stats[b] = num[ii].sum() / d if d > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return [None, None], None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return [float(lo), float(hi)], p_le0


def effective_n(clusters):
    """Effective n under perfect within-cluster correlation: (sum n_c)^2 / sum n_c^2."""
    import pandas as pd
    vc = pd.Series(list(clusters)).astype(str).value_counts().values.astype(float)
    return float(vc.sum() ** 2 / (vc ** 2).sum())


def evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=2000,
             cluster_col=None):
    """Compute all canonical metrics for a prediction table. Returns a JSON-serializable dict."""
    import numpy as np
    import pandas as pd
    colmap = colmap or resolve_columns(df)
    if "outcome" not in colmap:
        raise InputError("missing outcome column (expected one of %s)" % ALIASES["outcome"])
    if "p_market" not in colmap and "p_model" not in colmap:
        raise InputError("need a price column (p_market/price/ask) and/or a model probability column (p_model)")
    y_raw = pd.to_numeric(df[colmap["outcome"]], errors="coerce")
    mask = y_raw.notna()
    dropped = {"outcome_missing": int((~mask).sum())}
    work = df[mask].copy()
    y = y_raw[mask].astype(float).values
    bad_y = ~np.isin(y, [0.0, 1.0])
    if bad_y.any():
        raise InputError("%d outcome values are not 0/1 (e.g. %s)" % (int(bad_y.sum()), y[bad_y][:5].tolist()))
    out = {"harness_version": HARNESS_VERSION}

    price = None
    if "p_market" in colmap:
        price = pd.to_numeric(work[colmap["p_market"]], errors="coerce").values.astype(float)
        if len(price) and np.nanmax(price) > 1.0 + 1e-9 and np.nanmax(price) <= 100.0 + 1e-9:
            price = price / 100.0
            out["price_units"] = "converted cents to dollars"
        okp = np.isfinite(price) & (price > 0) & (price < 1)
        dropped["price_invalid"] = int((~okp).sum())
    pm = None
    if "p_model" in colmap:
        pm = pd.to_numeric(work[colmap["p_model"]], errors="coerce").values.astype(float)

    n = int(len(y))
    out["n"] = n
    out["columns_used"] = {k: str(v) for k, v in colmap.items()}
    out["hit_rate"] = float(y.mean()) if n else None
    out["hit_rate_wilson95"] = wilson_ci(float(y.sum()), n)

    p_for_prob = pm if pm is not None else price
    if p_for_prob is not None:
        okm = np.isfinite(p_for_prob)
        yy, pp = y[okm], p_for_prob[okm]
        out["prob_source"] = "p_model" if pm is not None else "p_market"
        out["n_prob"] = int(okm.sum())
        if len(yy):
            out["brier"] = brier(pp, yy)
            out["log_loss"] = log_loss(pp, yy)
            e, table = ece(pp, yy, 10)
            out["ece_10bin"] = e
            out["calibration_bins"] = table
    if pm is not None and price is not None:
        okb = np.isfinite(pm) & np.isfinite(price)
        if okb.any():
            bm = brier(pm[okb], y[okb])
            bk = brier(price[okb], y[okb])
            out["brier_model"] = bm
            out["brier_market"] = bk
            out["brier_skill_vs_market"] = float(1 - bm / bk) if bk > 0 else None
            out["log_loss_market"] = log_loss(price[okb], y[okb])

    if price is not None:
        okp = np.isfinite(price) & (price > 0) & (price < 1)
        yy, pr = y[okp], price[okp]
        if "contracts" in colmap:
            contracts = pd.to_numeric(work[colmap["contracts"]], errors="coerce").values.astype(float)[okp]
            contracts = np.where(np.isfinite(contracts) & (contracts > 0), contracts, 1.0)
            stake_used = "contracts_column"
        elif stake == "dollar":
            contracts = 1.0 / pr
            stake_used = "flat_$1"
        else:
            contracts = np.ones_like(pr)
            stake_used = "one_contract"
        if "fee_type" in colmap:
            liq = work[colmap["fee_type"]].astype(str).str.lower().str.strip().values[okp]
            liq = np.where(np.isin(liq, ["nan", "none", ""]), liquidity, liq)
        else:
            liq = np.array([liquidity] * len(pr), dtype=object)
        if "fee_series" in colmap:
            ser = work[colmap["fee_series"]].astype(str).str.lower().str.strip().values[okp]
            ser = np.where(np.isin(ser, ["nan", "none", ""]), fee_series, ser)
        else:
            ser = np.array([fee_series] * len(pr), dtype=object)
        fees = np.zeros(len(pr))
        fees1 = np.zeros(len(pr))
        one = np.ones_like(pr)
        for L in np.unique(liq):
            for S in np.unique(ser[liq == L]):
                m = (liq == L) & (ser == S)
                fees[m] = np.asarray(kalshi_fee(contracts[m], pr[m], L, S), dtype=float).reshape(-1)
                fees1[m] = np.asarray(kalshi_fee(one[m], pr[m], L, S), dtype=float).reshape(-1)
        pre, cap_pre, post, cap_post = _roi_components(yy, pr, contracts, fees)
        out["stake"] = stake_used
        out["liquidity_default"] = liquidity
        out["fee_series_default"] = fee_series
        out["n_priced"] = int(len(pr))
        out["fees_total_usd"] = float(fees.sum())
        out["capital_pre_fee_usd"] = float(cap_pre.sum())
        out["pnl_pre_fee_usd"] = float(pre.sum())
        out["pnl_post_fee_usd"] = float(post.sum())
        out["roi_pre_fee"] = _ratio(pre, cap_pre)
        out["roi_post_fee"] = _ratio(post, cap_post)
        pre1, cap1, post1, capp1 = _roi_components(yy, pr, one, fees1)
        out["roi_one_contract_pre_fee"] = _ratio(pre1, cap1)
        out["roi_one_contract_post_fee"] = _ratio(post1, capp1)
        clusters = None
        cl_name = cluster_col or colmap.get("group")
        if cl_name is not None and cl_name in work.columns:
            clusters = work[cl_name].values[okp]
        elif "date" in colmap:
            clusters = work[colmap["date"]].astype(str).values[okp]
            cl_name = colmap["date"]
        if len(pr):
            nb = B if len(pr) <= 200000 else max(500, B // 2)
            out["roi_post_fee_boot95_row"], p_row = bootstrap_roi(post, cap_post, None, B=nb)
            out["p_value_roi_post_fee_le0_row"] = p_row
            if clusters is not None:
                out["roi_post_fee_boot95_cluster"], p_cl = bootstrap_roi(post, cap_post, clusters, B=nb)
                out["cluster_col"] = str(cl_name)
                out["n_clusters"] = int(pd.Series(list(clusters)).astype(str).nunique())
                out["n_effective_cluster"] = effective_n(clusters)
                out["p_value_roi_post_fee_le0"] = p_cl
            else:
                out["p_value_roi_post_fee_le0"] = p_row

    if "p_close" in colmap and price is not None:
        pc = pd.to_numeric(work[colmap["p_close"]], errors="coerce").values.astype(float)
        if len(pc) and np.nanmax(pc) > 1.0 + 1e-9:
            pc = pc / 100.0
        okc = np.isfinite(pc) & np.isfinite(price)
        if okc.any():
            clv = pc[okc] - price[okc]
            out["n_clv"] = int(okc.sum())
            out["avg_clv"] = float(clv.mean())
            out["avg_clv_pct_of_price"] = float(np.mean(clv / price[okc]))
            out["clv_positive_frac"] = float(np.mean(clv > 0))

    if "date" in colmap:
        t = parse_times(work[colmap["date"]])
        out["dates_unparseable"] = int(t.isna().sum())
        if t.notna().any():
            out["date_min"] = str(t.min())
            out["date_max"] = str(t.max())
    out["dropped_rows"] = dropped
    return out


# ----------------------------------------------------------------------------------------------
# Append-only experiment log
# ----------------------------------------------------------------------------------------------
def now_pt():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def append_log(row, log_path=None):
    """Append one compact JSON row under an exclusive flock. Never rewrites existing lines."""
    log_path = log_path or DEFAULT_LOG
    line = json.dumps(row, separators=(",", ":"), sort_keys=False, allow_nan=False) + "\n"
    fd = os.open(log_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line.encode("utf-8"))
        os.fsync(fd)
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
    return row


def read_log(log_path=None):
    log_path = log_path or DEFAULT_LOG
    rows = []
    if not os.path.exists(log_path):
        return rows
    with open(log_path) as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        try:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    rows.append({"_corrupt": line[:200]})
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return rows


def _family_of(study_id, family=None):
    if family:
        return family
    s = str(study_id or "")
    return s.split("-")[0] if "-" in s else s


def _jsonable(o):
    import numpy as np
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        o = float(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def _label_sanity_module():
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "label_sanity.py")
    spec = importlib.util.spec_from_file_location("_freebuff_label_sanity", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _check_labels(df, colmap):
    try:
        return _label_sanity_module().check_prediction_labels(df, colmap)
    except Exception as e:
        return {"label_sanity": "FAIL", "label_sanity_code": "LABEL_CHECK_ERROR",
                "promotion": "PROMOTE_BLOCKED",
                "diagnostic": "LABEL_CHECK_ERROR / PROMOTE_BLOCKED: %s: %s" % (type(e).__name__, e)}


def log_evaluation(preds_path, study_id, variant_id, status=None, family=None, p_value=None,
                   liquidity="taker", fee_series="standard", stake="dollar", overrides=None,
                   log_path=None, write_log=True, B=2000, note=None):
    """Evaluate a predictions file and append a ledger row (status crash if evaluation fails)."""
    sha = None
    try:
        sha = sha256_file(preds_path) if os.path.exists(preds_path) else None
        df = load_table(preds_path)
        colmap = resolve_columns(df, overrides)
        metrics = evaluate(df, colmap, liquidity=liquidity, fee_series=fee_series, stake=stake, B=B)
        st = status or "discard"
        if st not in VALID_STATUS:
            raise InputError("status must be keep|discard|crash")
        label_df = df
        if "split" in colmap:
            lab = df[colmap["split"]].astype(str).str.lower().str.strip()
            if lab.isin(TRAIN_LABELS).any() and lab.isin(TEST_LABELS).any():
                label_df = df[lab.isin(TEST_LABELS)]
        label_check = _check_labels(label_df, colmap)
        metrics["label_sanity"] = label_check["label_sanity"]
        metrics["label_sanity_code"] = label_check.get("label_sanity_code")
        metrics["label_check"] = label_check
        if label_check["label_sanity"] == "FAIL":
            st = "discard"
            metrics["promotion"] = "PROMOTE_BLOCKED"
        err = None
    except Exception as e:
        metrics, st, err = {}, "crash", "%s: %s" % (type(e).__name__, e)
    pv = p_value if p_value is not None else metrics.get("p_value_roi_post_fee_le0")
    row = {
        "ts_pt": now_pt(),
        "study_id": study_id,
        "variant_id": variant_id,
        "family": _family_of(study_id, family),
        "status": st,
        "n": metrics.get("n"),
        "brier": metrics.get("brier"),
        "roi_post_fee": metrics.get("roi_post_fee"),
        "p_value": pv,
        "preds_sha256": sha,
        "preds_path": os.path.basename(str(preds_path)) if preds_path else None,
        "harness_version": HARNESS_VERSION,
    }
    if note:
        row["note"] = str(note)[:300]
    if "label_sanity" in metrics:
        row["label_sanity"] = metrics["label_sanity"]
        if metrics["label_sanity"] == "FAIL":
            row["label_sanity_code"] = metrics.get("label_sanity_code")
            row["promotion"] = "PROMOTE_BLOCKED"
            row["label_diagnostic"] = metrics["label_check"]["diagnostic"][:1000]
    if err:
        row["error"] = err[:500]
    row = _jsonable(row)
    if write_log:
        append_log(row, log_path)
    if err:
        raise RuntimeError(err)
    return metrics, row


# ----------------------------------------------------------------------------------------------
# Multiple-testing correction
# ----------------------------------------------------------------------------------------------
def bonferroni(pvals, m=None):
    m = m or len(pvals)
    return [min(1.0, float(p) * m) if p is not None else None for p in pvals]


def benjamini_hochberg(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    out = [None] * len(pvals)
    if m == 0:
        return out
    order = sorted(idx, key=lambda i: pvals[i])
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, float(pvals[i]) * m / rank)
        out[i] = min(1.0, val)
        prev = val
    return out


def multiplicity(study_id=None, family=None, alpha=0.05, log_path=None, scope="study"):
    """Count variants tried (including crashes/discards) and adjust their p-values."""
    rows = read_log(log_path)
    fam = _family_of(study_id, family) if (study_id or family) else None
    sel = []
    for r in rows:
        if "_corrupt" in r:
            continue
        if scope == "all":
            sel.append(r)
        elif scope == "family":
            if r.get("family") == fam:
                sel.append(r)
        elif r.get("study_id") == study_id:
            sel.append(r)
    latest = {}
    for i, r in enumerate(sel):
        latest[r.get("variant_id", "_row%d" % i)] = r
    variants = list(latest.values())
    m = max(1, len(variants))
    # BH/Bonferroni use the number of variants TRIED (>= number with p-values), including failures
    pv = [r.get("p_value") for r in variants]
    bon = bonferroni(pv, m)
    idx = [i for i, p in enumerate(pv) if p is not None]
    bh = [None] * len(pv)
    if idx:
        order = sorted(idx, key=lambda i: pv[i])
        prev = 1.0
        k = len(idx)
        for rank in range(k, 0, -1):
            i = order[rank - 1]
            val = min(prev, float(pv[i]) * m / rank)
            bh[i] = min(1.0, val)
            prev = val
    table = []
    for r, b, q in zip(variants, bon, bh):
        table.append({"variant_id": r.get("variant_id"), "status": r.get("status"), "p_value": r.get("p_value"),
                      "p_bonferroni": b, "q_bh": q,
                      "sig_bonferroni": (b is not None and b <= alpha), "sig_bh": (q is not None and q <= alpha)})
    return {"scope": scope, "study_id": study_id, "family": fam, "alpha": alpha,
            "rows_in_scope": len(sel), "variants_tried": len(variants),
            "status_counts": {s: sum(1 for r in variants if r.get("status") == s) for s in VALID_STATUS},
            "bonferroni_threshold": alpha / m, "variants": table}


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------
def _overrides(items):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise InputError("--col expects canonical=actual, got %r" % it)
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _print(obj):
    print(json.dumps(_jsonable(obj), indent=2, allow_nan=False))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description="Frozen evaluator (XRES-004). Do not edit from research workers.")
    sub = ap.add_subparsers(dest="cmd")
    e = sub.add_parser("eval")
    e.add_argument("--preds", required=True)
    e.add_argument("--study-id", required=True)
    e.add_argument("--variant-id", required=True)
    e.add_argument("--family")
    e.add_argument("--status", choices=["keep", "discard"], default="discard")
    e.add_argument("--p-value", type=float)
    e.add_argument("--liquidity", default="taker")
    e.add_argument("--fee-series", default="standard")
    e.add_argument("--stake", choices=["dollar", "contract"], default="dollar")
    e.add_argument("--col", action="append")
    e.add_argument("--log")
    e.add_argument("--no-log", action="store_true")
    e.add_argument("--out")
    e.add_argument("--bootstrap", type=int, default=2000)
    e.add_argument("--note")
    c = sub.add_parser("check-split")
    c.add_argument("--train", required=True)
    c.add_argument("--test", required=True)
    c.add_argument("--date-col", default="date")
    c.add_argument("--group-col")
    w = sub.add_parser("walk-forward")
    w.add_argument("--preds", required=True)
    w.add_argument("--date-col", default="date")
    w.add_argument("--n-folds", type=int, default=3)
    m = sub.add_parser("multiplicity")
    m.add_argument("--study-id")
    m.add_argument("--family")
    m.add_argument("--scope", choices=["study", "family", "all"], default="study")
    m.add_argument("--alpha", type=float, default=0.05)
    m.add_argument("--log")
    lg = sub.add_parser("log")
    lg.add_argument("--study-id", required=True)
    lg.add_argument("--variant-id", required=True)
    lg.add_argument("--status", choices=list(VALID_STATUS), required=True)
    lg.add_argument("--family")
    lg.add_argument("--note")
    lg.add_argument("--log")
    sub.add_parser("version")
    a = ap.parse_args(argv)
    if a.cmd == "version" or a.cmd is None:
        print(HARNESS_VERSION)
        return 0
    try:
        if a.cmd == "eval":
            try:
                metrics, row = log_evaluation(a.preds, a.study_id, a.variant_id, status=a.status, family=a.family,
                                              p_value=a.p_value, liquidity=a.liquidity, fee_series=a.fee_series,
                                              stake=a.stake, overrides=_overrides(a.col), log_path=a.log,
                                              write_log=not a.no_log, B=a.bootstrap, note=a.note)
            except RuntimeError as ex:
                print(json.dumps({"status": "crash", "error": str(ex),
                                  "logged_to": None if a.no_log else (a.log or DEFAULT_LOG)}))
                return 2
            res = {"metrics": metrics, "log_row": row, "logged_to": None if a.no_log else (a.log or DEFAULT_LOG)}
            if a.out:
                with open(a.out, "w") as f:
                    json.dump(_jsonable(res), f, indent=2, allow_nan=False)
            _print(res)
            return 1 if metrics.get("label_sanity") == "FAIL" else 0
        if a.cmd == "check-split":
            tr, te = load_table(a.train), load_table(a.test)
            for d, nm in ((tr, a.train), (te, a.test)):
                if a.date_col not in d.columns:
                    raise InputError("%s has no column %r" % (nm, a.date_col))
            g = a.group_col
            info = assert_chronological(parse_times(tr[a.date_col]), parse_times(te[a.date_col]),
                                        tr[g] if g else None, te[g] if g else None)
            _print({"split": "CLEAN", **info})
            return 0
        if a.cmd == "walk-forward":
            df = load_table(a.preds)
            folds = walk_forward_splits(df, a.date_col, a.n_folds)
            t = parse_times(df[a.date_col])
            _print({"folds": [{"fold": i + 1, "n_train": len(tr), "n_test": len(te),
                               "train_max": str(t.iloc[tr].max()), "test_min": str(t.iloc[te].min()),
                               "test_max": str(t.iloc[te].max())} for i, (tr, te) in enumerate(folds)]})
            return 0
        if a.cmd == "multiplicity":
            _print(multiplicity(a.study_id, a.family, a.alpha, a.log, a.scope))
            return 0
        if a.cmd == "log":
            row = {"ts_pt": now_pt(), "study_id": a.study_id, "variant_id": a.variant_id,
                   "family": _family_of(a.study_id, a.family), "status": a.status, "n": None, "brier": None,
                   "roi_post_fee": None, "p_value": None, "preds_sha256": None, "harness_version": HARNESS_VERSION}
            if a.note:
                row["note"] = a.note[:300]
            append_log(row, a.log)
            _print(row)
            return 0
    except LookaheadError as ex:
        print(json.dumps({"split": "LEAKAGE", "error": str(ex)}))
        return 3
    except Exception as ex:
        print(json.dumps({"error": "%s: %s" % (type(ex).__name__, ex)}))
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())

