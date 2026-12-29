#!/usr/bin/env python3
"""FBQ-760: Opening, closing and live prices in thin versus liquid regimes.

Research only. Local parquet/DuckDB/JSON reads; data/odds_hist.db and any
SQLite opened only read-only via URI mode=ro (not needed: derived panel used);
no live APIs/orders, no secrets, no git commit/push. F1/F2 use real-vig
consensus_main/book_contract quotes; F3 uses real Dec-2026 Kalshi asks. The
banned fs_parlay_legs translated_main_fair rows are never used.
"""
import glob
import gzip
import importlib.util
import json
import math
import subprocess
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-760"
STEM = "fbq760_env_open_close_thin_liquid_regimes"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
OUT_CSV = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_Q = HERE / "gh018_work/odds_quotes.parquet"
SLQ037 = HERE / "slq037_pools.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NFL = HERE / "fs_nfl_contracts_features.parquet"
FS_NHL = HERE / "fs_nhl_contracts_features.parquet"
BOX_PKL = HERE / "fbq491_work/box_all.pkl"
RAW_SUMMARY_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
CBB_RAW = ROOT / "data/cbb/raw"
LIVE_FWD = ROOT / "research/live_game/forward"
NCAAB_FWD = ROOT / "research/live_game/ncaab_forward"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
WORK = HERE / "_fbq760_work"

SEED = 7602026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_TRAIN = 50
NOV_EXCL = ["2026-11-28", "2026-11-29"]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
NBA_MKT = {"ast": "player_assists", "pts": "player_points",
           "reb": "player_rebounds", "tpm": "player_threes"}
F3_TRAIN_MAX_ET = "2026-12-16"
LIVE_THRESHOLD_MAX_ET = "2026-12-16"
PRIMARY_WINDOW = "T2_30"
WINDOWS = [("T12_6", 360.0, 720.0, 540.0), ("T6_2", 120.0, 360.0, 240.0),
           ("T2_30", 30.0, 120.0, 75.0), ("T30_0", 0.0, 30.0, 15.0)]
WINDOW_NAMES = [w[0] for w in WINDOWS]
HIST_CORE = ["logit_entry", "disp_std", "disp_iqr", "ovr", "ovr_std", "ss_gap",
             "abs_ss_gap", "has_prev", "cons_move_prev", "sharp_move_prev",
             "soft_move_prev", "has_soft", "log_n_books", "log_mt", "abs_d50",
             "disp_x_absd50", "ssgap_x_absd50"]
H1_FEATS = ["oc_move_e", "oc_agree", "disp_open", "log_n_books_open"]
F3_CORE = ["spread", "log_mt", "abs_d50", "overround", "kal_steam", "kal_move_open",
           "has_prev_snap", "has_model", "model_resid", "has_xline", "log_n_snap"]
F3_H1_FEATS = ["xline_open_std", "oc_agree_kal", "log_n_books_open_kal"]
F3_H2_FEATS = ["h2_resid_open", "h2_resid_high"]
F3_DEPTH_FEATS = ["depth_gap_share", "log_open_vol"]
FD_HIST = [("FD3_EFG_LUCK", "efg_luck"), ("FD4_OPP_PF", "opp_pf_prior5"),
           ("FD5_BREADTH", "open_book_breadth")]
FD_F3 = [("FD1_Q1SUB", "q1_early_sub_prior"), ("FD2_3PAR", "shot_diet_3par_prior"),
         ("FD3_EFG_LUCK", "efg_luck"), ("FD4_OPP_PF", "opp_pf_prior5")]
TESTS = []
_SEED_CTR = [0]
ET = ZoneInfo("America/New_York")


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + _SEED_CTR[0] * 17


def sigmoid(z):
    return expit(z)


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def taker_fee(price):
    p = np.asarray(price, float)
    return np.ceil(TAKER * p * (1 - p) * 100.0) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    order = np.argsort(p)
    q = np.empty(n, float)
    ranked = p[order] * n / np.arange(1, n + 1)
    q[order] = np.clip(np.minimum.accumulate(ranked[::-1])[::-1], 0, 1)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([], float)
    order = np.argsort(p)
    out = np.empty(n, float)
    out[order] = np.maximum.accumulate(np.minimum(1.0, p[order] * (n - np.arange(n))))
    return out


def sanitize(o):
    if isinstance(o, pd.DataFrame):
        return {"dataframe_rows": int(len(o)), "columns": [str(c) for c in o.columns]}
    if isinstance(o, pd.Series):
        return {"series_len": int(len(o))}
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or o is pd.NaT:
        return None
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    return o


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    return f"{v:.{nd}f}" if math.isfinite(v) else "n/a"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(map(str, headers)) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    return "\n".join(out)


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    return [None, None] if len(d) == 0 else [float(np.nanpercentile(d, 2.5)),
                                             float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_base, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_ll = ll_m - ll_k
    out = {"n": int(len(y)), "brier_model": float(np.mean((pm - y) ** 2)),
           "brier_base": float(np.mean((pk - y) ** 2)),
           "d_brier": float(np.mean(d_br)),
           "logloss_model": float(np.mean(ll_m)),
           "logloss_base": float(np.mean(ll_k)),
           "d_ll": float(np.mean(d_ll))}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sb = np.bincount(codes, weights=d_br, minlength=C)
        sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        idx = np.random.default_rng(seed + (11 if tag == "gid" else 23)).integers(0, C, size=(B, C))
        den = np.maximum(cn[idx].sum(axis=1), 1)
        bb = sb[idx].sum(axis=1) / den
        bl = sl[idx].sum(axis=1) / den
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0) + 1) / (B + 1)),
            "d_ll": float((np.sum(bl >= 0) + 1) / (B + 1))}
    out["p_cons"] = {}
    for met in ["d_brier", "d_ll"]:
        vals = [out[f"p_{tag}"][met] for tag in ["gid", "date"] if out[f"p_{tag}"][met] is not None]
        out["p_cons"][met] = float(max(vals)) if vals else None
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)),
           "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        idx = np.random.default_rng(seed + (31 if tag == "gid" else 37)).integers(0, C, size=(B, C))
        pb, cb = sp[idx].sum(axis=1), sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_stat(vals, clusters, seed=0, B=B_BOOT):
    """Cluster bootstrap of a scalar statistic (mean). Returns point, ci95, p_gt0, p_lt0."""
    v = np.asarray(vals, float)
    cl = np.asarray(clusters)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_gt0=None, p_lt0=None, n=0)
    codes, C = _cluster_codes(cl)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_gt0=None, p_lt0=None,
                    n=int(len(v)), n_clusters=int(C))
    sv = np.bincount(codes, weights=v, minlength=C)
    cn = np.bincount(codes, minlength=C).astype(float)
    idx = np.random.default_rng(seed).integers(0, C, size=(B, C))
    den = np.maximum(cn[idx].sum(axis=1), 1)
    draws = sv[idx].sum(axis=1) / den
    return dict(point=float(v.mean()), ci=_ci95(draws),
                p_gt0=float((np.sum(draws >= 0) + 1) / (B + 1)),
                p_lt0=float((np.sum(draws <= 0) + 1) / (B + 1)),
                n=int(len(v)), n_clusters=int(C))


def boot_group_diff(vals, group, g1, g0, clusters, seed=0, B=B_BOOT):
    """Cluster bootstrap of mean(g1) - mean(g0). p_gt0 = P(diff>=0) under resample."""
    df = pd.DataFrame({"v": np.asarray(vals, float), "g": np.asarray(group),
                       "c": np.asarray(clusters).astype(str)})
    df = df[df["v"].notna() & df["g"].isin([g1, g0])]
    if len(df) == 0 or df["g"].nunique() < 2:
        return dict(point=None, ci=[None, None], p_gt0=None, p_lt0=None, n1=0, n0=0, n_clusters=0)
    codes, C = _cluster_codes(df["c"])
    df = df.assign(_c=codes)
    g1m = (df["g"] == g1).to_numpy(float)
    g0m = (df["g"] == g0).to_numpy(float)
    v = df["v"].to_numpy(float)
    n1 = np.bincount(codes, weights=g1m, minlength=C)
    n0 = np.bincount(codes, weights=g0m, minlength=C)
    s1 = np.bincount(codes, weights=v * g1m, minlength=C)
    s0 = np.bincount(codes, weights=v * g0m, minlength=C)
    if n1.sum() < 2 or n0.sum() < 2:
        return dict(point=None, ci=[None, None], p_gt0=None, p_lt0=None,
                    n1=int(n1.sum()), n0=int(n0.sum()), n_clusters=int(C))
    point = float(s1.sum() / n1.sum() - s0.sum() / n0.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    a1, b1 = n1[idx].sum(axis=1), n0[idx].sum(axis=1)
    a0, b0 = s1[idx].sum(axis=1), s0[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(a1 > 0, a0 / np.maximum(a1, 1e-12), np.nan) - \
                np.where(b1 > 0, b0 / np.maximum(b1, 1e-12), np.nan)
    return dict(point=point, ci=_ci95(draws),
                p_gt0=float((np.sum(draws >= 0) + 1) / (B + 1)),
                p_lt0=float((np.sum(draws <= 0) + 1) / (B + 1)),
                n1=int(n1.sum()), n0=int(n0.sum()), n_clusters=int(C))


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.b = 0.0
        self.w = np.zeros(0)

    def _prep_fit(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        n, d = X.shape
        if d == 0:
            self.med, self.mu, self.sd = np.zeros(0), np.zeros(0), np.ones(0)
            return np.zeros((n, 0))
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        return (Xi - self.mu) / self.sd

    def _prep_pred(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        if X.shape[1] == 0:
            return np.zeros((X.shape[0], 0))
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        return (Xi - self.mu) / self.sd

    def fit(self, X, y, offset):
        Xs = self._prep_fit(X)
        y = np.asarray(y, float)
        off = np.clip(np.asarray(offset, float), -6, 6)
        reg = 1.0 / max(2.0 * self.C, 1e-6)
        n, d = Xs.shape

        def obj(th):
            w = th[1:]
            z = off + th[0] + (Xs @ w if d else 0.0)
            loss = float(np.sum(np.logaddexp(0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            r = sigmoid(z) - y
            return loss, np.concatenate([[float(np.sum(r))],
                                         (Xs.T @ r + reg * w) if d else np.zeros(0)])

        res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.b, self.w = float(res.x[0]), np.asarray(res.x[1:], float)
        return self

    def predict(self, X, offset):
        Xs = self._prep_pred(X)
        off = np.clip(np.asarray(offset, float), -6, 6)
        z = off + self.b + (Xs @ self.w if Xs.shape[1] else 0.0)
        return np.clip(sigmoid(z), 1e-4, 1 - 1e-4)


def norm_name(s):
    s = pd.Series(s).astype(str).str.lower().str.strip()
    s = s.map(lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode("ascii"))
    s = s.str.replace(".", "", regex=False).str.replace("'", "", regex=False)
    s = s.str.replace("-", " ", regex=False)
    s = s.str.replace(r"[^a-z ]", "", regex=True)
    return s.str.replace(r"\s+", " ", regex=True)


def implied_pair(op, up):
    op = pd.to_numeric(pd.Series(op), errors="coerce").to_numpy(float)
    up = pd.to_numeric(pd.Series(up), errors="coerce").to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        do = np.where(op > 0, 1 + op / 100.0, 1 + 100.0 / np.abs(op))
        du = np.where(up > 0, 1 + up / 100.0, 1 + 100.0 / np.abs(up))
        po, pu = 1.0 / do, 1.0 / du
        p = po / (po + pu)
        ovr = po + pu - 1.0
    valid = np.isfinite(p) & np.isfinite(ovr) & (p > 1e-6) & (p < 1 - 1e-6)
    return np.where(valid, p, np.nan), np.where(valid, ovr, np.nan)


def utc_to_et_date(ts):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return None


def parse_clock_secs(s):
    try:
        parts = str(s).split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        return float(s)
    except Exception:
        return None


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk, rr = str(o.get("ticker", "")), str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr in ("scalar", "void"):
                counts[rr] += 1
            else:
                counts["other"] += 1
    return res, counts


# ======================== PART A: historical open/close ========================
def prep_hist(oh_path):
    log("preparing historical real-vig odds snapshots ...")
    cols = ["sport_s", "season", "slate_date", "event_id", "market", "line",
            "player_l", "st", "book", "over_price", "under_price", "age_h"]
    oh = pd.read_parquet(oh_path, columns=cols)
    raw_n = len(oh)
    for c in ["sport_s", "season", "event_id", "market", "book", "player_l"]:
        oh[c] = oh[c].astype(str)
    oh["date_et"] = oh["slate_date"].astype(str)
    oh["line"] = pd.to_numeric(oh["line"], errors="coerce")
    oh["st"] = pd.to_datetime(oh["st"], utc=True)
    oh["mt"] = pd.to_numeric(oh["age_h"], errors="coerce") * 60.0
    p, ovr = implied_pair(oh["over_price"], oh["under_price"])
    oh["p"], oh["ovr"] = p, ovr
    mask = (oh["season"].isin(HIST_SEASONS) & ~oh["date_et"].isin(NOV_EXCL)
            & (oh["mt"] > 0) & np.isfinite(oh["p"]) & np.isfinite(oh["ovr"])
            & np.isfinite(oh["line"]) & (oh["player_l"] != "nan"))
    book = oh.loc[mask, ["sport_s", "season", "date_et", "event_id", "market",
                         "line", "player_l", "st", "mt", "book", "p", "ovr"]].copy()
    book = book.sort_values(["event_id", "market", "player_l", "line", "st", "book"])
    key = ["sport_s", "season", "date_et", "event_id", "market", "line", "player_l", "st"]
    sk = book[key].drop_duplicates().reset_index(drop=True)
    sk["sid"] = np.arange(len(sk), dtype=np.int64)
    book = book.merge(sk, on=key, how="left", validate="many_to_one")
    gb = book.groupby("sid", sort=False)
    snap = gb.agg(mt=("mt", "mean"), n_books=("book", "nunique"),
                  p_cons=("p", "median"), p_std=("p", "std"),
                  p_min=("p", "min"), p_max=("p", "max"),
                  ovr_mean=("ovr", "mean"), ovr_med=("ovr", "median"),
                  ovr_std=("ovr", "std")).reset_index()
    snap["p_std"] = snap["p_std"].fillna(0.0)
    snap["ovr_std"] = snap["ovr_std"].fillna(0.0)
    snap["p_range"] = snap["p_max"] - snap["p_min"]
    qq = book.groupby("sid", sort=False)["p"].quantile([0.25, 0.75]).unstack()
    snap = snap.merge((qq[0.75] - qq[0.25]).rename("p_iqr").reset_index(), on="sid", how="left")
    snap["p_iqr"] = snap["p_iqr"].fillna(0.0)
    snap = snap.merge(sk, on="sid", how="left", validate="one_to_one")
    xkey = ["sport_s", "date_et", "event_id", "market", "player_l", "st"]
    tmp = snap.assign(_l2=snap["line"] ** 2, _p2=snap["p_cons"] ** 2)
    x = tmp.groupby(xkey, sort=False).agg(
        xline_n=("line", "size"), l_sum=("line", "sum"), l_sq=("_l2", "sum"),
        p_sum=("p_cons", "sum"), p_sq=("_p2", "sum"),
        lmin=("line", "min"), lmax=("line", "max")).reset_index()
    x["line_std"] = np.sqrt(np.maximum(0, x["l_sq"] / x["xline_n"] - (x["l_sum"] / x["xline_n"]) ** 2))
    x["xline_p_std"] = np.sqrt(np.maximum(0, x["p_sq"] / x["xline_n"] - (x["p_sum"] / x["xline_n"]) ** 2))
    x["line_range"] = (x["lmax"] - x["lmin"]).fillna(0.0)
    snap = snap.merge(x[xkey + ["xline_n", "line_std", "xline_p_std", "line_range"]],
                      on=xkey, how="left", validate="many_to_one")
    info = dict(raw_rows=int(raw_n), used_book_rows=int(len(book)),
                snapshot_rows=int(len(snap)),
                seasons={str(k): int(v) for k, v in snap["season"].value_counts().sort_index().items()},
                sports={str(k): int(v) for k, v in snap["sport_s"].value_counts().items()},
                excluded_nov28_29=True, et_slate_date_joins=True,
                source="gh018_work/odds_quotes.parquet (derived from data/odds_hist.db)")
    log(f"historical prep: book_rows={len(book):,} snapshots={len(snap):,} "
        f"seasons={info['seasons']}")
    return book, snap, info


def _read_fs(path, dcol):
    base = pd.read_parquet(path, columns=["event_id", "gid", "market", "player",
                                          "line", dcol])
    try:
        pid = pd.read_parquet(path, columns=["event_id", "gid", "player", "line", "pid"])
        base = base.merge(pid, on=["event_id", "gid", "player", "line"], how="left")
    except Exception:
        base["pid"] = np.nan
    return base


def build_hist_outcomes():
    log("building real-vig historical outcomes from slq037 + event maps ...")
    slq = pd.read_parquet(SLQ037, columns=["sport", "season", "date", "gid", "entity",
                                           "market", "line", "side", "ask", "fair",
                                           "hit", "price_source"])
    slq = slq[(slq["side"] == "YES") & slq["season"].isin(HIST_SEASONS)
              & slq["sport"].isin(["NBA", "NFL", "NHL"]) & slq["price_source"].notna()
              & (slq["price_source"] != "translated_main_fair")].copy()
    slq["player_l"] = norm_name(slq["entity"]).to_numpy()
    for c in ["line", "ask", "fair", "hit"]:
        slq[c] = pd.to_numeric(slq[c], errors="coerce")
    slq["date_et"] = pd.to_datetime(slq["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    slq = slq[slq["hit"].isin([0.0, 1.0]) & np.isfinite(slq["line"])].copy()
    maps = [("NBA", FS_NBA, "date_et", True), ("NFL", FS_NFL, "date", False),
            ("NHL", FS_NHL, "date", False)]
    parts = []
    for sport, path, dcol, is_nba in maps:
        f = _read_fs(path, dcol).copy()
        f = f.rename(columns={dcol: "date_et", "gid": "gid_map"})
        f["date_et"] = pd.to_datetime(f["date_et"]).dt.strftime("%Y-%m-%d")
        f["player_l"] = norm_name(f["player"]).to_numpy()
        f["line"] = pd.to_numeric(f["line"], errors="coerce")
        f["event_id"] = f["event_id"].astype(str)
        f["gid_map"] = f["gid_map"].astype(str)
        f = f.drop_duplicates(["date_et", "market", "player_l", "line"])
        s = slq[slq["sport"] == sport].copy()
        s["market_oh"] = s["market"].map(NBA_MKT) if is_nba else s["market"]
        f = f.rename(columns={"market": "market_oh"})
        j = s.merge(f[["date_et", "market_oh", "player_l", "line", "event_id",
                       "gid_map", "pid"]], on=["date_et", "market_oh", "player_l", "line"],
                    how="left")
        matched = int(j["event_id"].notna().sum())
        log(f"  outcome map {sport}: slq={len(s):,} mapped={matched:,} "
            f"unmapped={len(s) - matched:,}")
        j = j[j["event_id"].notna()].copy()
        j["gid"] = j["gid_map"].astype(str)
        j["sport"] = sport
        j["market"] = j["market_oh"]
        parts.append(j[["sport", "season", "date_et", "event_id", "gid", "market",
                        "player_l", "line", "hit", "ask", "fair", "price_source", "pid"]])
    out = pd.concat(parts, ignore_index=True)
    d = int(out.duplicated(["sport", "date_et", "event_id", "market", "player_l", "line"]).sum())
    if d:
        out = out.drop_duplicates(["sport", "date_et", "event_id", "market", "player_l", "line"])
    out["y"] = out["hit"].astype(float)
    info = dict(rows=int(len(out)),
                by_sport={str(k): int(v) for k, v in out["sport"].value_counts().items()},
                by_season={str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
                by_source={str(k): int(v) for k, v in out["price_source"].value_counts().items()},
                banned_translated_main_fair_rows=631421, translated_main_fair_used=0)
    log(f"historical outcomes rows={len(out):,} by_sport={info['by_sport']}")
    return out, info


def book_roles(book, train_seasons):
    z = book[book["season"].isin(train_seasons)]
    med = z.groupby("book")["ovr"].median().sort_values()
    return med.index[:2].tolist(), {str(k): round(float(v), 5) for k, v in med.items()}


def _leg_aggregate(book, snap, leg):
    """Open/close/entry consensus rows + open-book breadth per leg."""
    s = snap.sort_values(leg + ["mt"], kind="mergesort")
    close = s.groupby(leg, sort=False).head(1).copy()
    openr = s.groupby(leg, sort=False).tail(1).copy()
    e_early = s[s["mt"] > 60.0].groupby(leg, sort=False).head(1)
    entry = pd.concat([e_early, close], ignore_index=True).drop_duplicates(leg, keep="first")
    cols = leg + ["sid", "st", "mt", "p_cons", "p_std", "p_iqr", "n_books",
                  "ovr_med", "ovr_std", "xline_p_std"]
    E = entry[cols].copy()
    E.columns = leg + ["sid_e", "st_e", "mt_e", "p_entry", "disp_entry", "p_iqr_e",
                       "n_books_e", "ovr", "ovr_std_e", "xline_p_std_e"]
    C = close[cols].copy()
    C.columns = leg + ["sid_c", "st_c", "mt_c", "p_close", "disp_close", "p_iqr_c",
                       "n_books_close", "ovr_c", "ovr_std_c", "xline_p_std_c"]
    C = C[leg + ["p_close", "st_c", "mt_c"]]
    O = openr[cols].copy()
    O.columns = leg + ["sid_o", "st_o", "mt_o", "p_open", "disp_open", "p_iqr_o",
                       "n_books_open", "ovr_open", "ovr_std_o", "xline_p_std_open"]
    O = O[leg + ["p_open", "disp_open", "n_books_open", "st_o", "mt_o", "ovr_open"]]
    j = E.merge(C, on=leg, how="inner", validate="one_to_one")
    j = j.merge(O, on=leg, how="inner", validate="one_to_one")
    # per-book open->entry move breadth
    b = book[leg + ["st", "book", "p"]].copy()
    bo = b.merge(O[leg + ["st_o"]], on=leg, how="inner")
    bo = bo[bo["st"] == bo["st_o"]].rename(columns={"p": "p_bo"})[leg + ["book", "p_bo"]]
    be = b.merge(E[leg + ["st_e"]], on=leg, how="inner")
    be = be[be["st"] == be["st_e"]].rename(columns={"p": "p_be"})[leg + ["book", "p_be"]]
    bb = bo.merge(be, on=leg + ["book"], how="inner")
    cons_move = j["p_entry"] - j["p_open"]
    cons_sign = np.sign(cons_move.to_numpy(float))
    bb = bb.merge(j[leg + ["p_entry", "p_open"]], on=leg, how="left")
    book_move = np.sign(bb["p_be"].to_numpy(float) - bb["p_bo"].to_numpy(float))
    cs = np.sign(bb["p_entry"].to_numpy(float) - bb["p_open"].to_numpy(float))
    match = (book_move == cs) & (book_move != 0)
    br = bb.assign(_m=match.astype(float)).groupby(leg, sort=False)["_m"].mean()
    nbook = bb.groupby(leg, sort=False).size()
    br = br.rename("open_book_breadth").reset_index()
    br["n_pair_books"] = nbook.values
    j = j.merge(br, on=leg, how="left")
    j["open_book_breadth"] = j["open_book_breadth"].fillna(0.5)
    j["n_pair_books"] = j["n_pair_books"].fillna(0)
    _ = cons_sign
    return j


def build_hist_h1_panel(book, snap, outcomes):
    log("building historical open/close/entry H1 leg panel ...")
    leg = ["sport_s", "date_et", "event_id", "market", "line", "player_l"]
    j = _leg_aggregate(book, snap, leg)
    out2 = outcomes[["sport", "date_et", "event_id", "gid", "market", "player_l",
                     "line", "y", "ask", "fair", "price_source", "pid"]].copy()
    j = j.merge(out2, left_on=["sport_s", "date_et", "event_id", "market", "line", "player_l"],
                right_on=["sport", "date_et", "event_id", "market", "line", "player_l"],
                how="inner", validate="many_to_one")
    j = j[np.isfinite(j["p_entry"]) & np.isfinite(j["p_close"]) & np.isfinite(j["p_open"])
          & j["y"].isin([0.0, 1.0])].copy()
    j["season"] = np.where(j["date_et"] < "2024-07-01", "2023-24",
                    np.where(j["date_et"] < "2025-07-01", "2024-25", "2025-26"))
    j["oc_move"] = j["p_close"] - j["p_open"]
    j["oc_move_e"] = j["p_entry"] - j["p_open"]
    e_p = np.clip(j["p_entry"].to_numpy(float), 1e-4, 1 - 1e-4)
    j["logit_entry"] = logit_arr(e_p)
    j["disp_std"] = j["disp_entry"].fillna(0.0).clip(lower=0.0)
    j["disp_iqr"] = j["p_iqr_e"].fillna(0.0).clip(lower=0.0)
    j["ovr"] = j["ovr"].fillna(0.0)
    j["ovr_std"] = j["ovr_std_e"].fillna(0.0)
    j["has_soft"] = 1.0
    j["has_sharp"] = 1.0
    j["ss_gap"] = 0.0
    j["abs_ss_gap"] = 0.0
    j["has_prev"] = 1.0
    j["cons_move_prev"] = 0.0
    j["sharp_move_prev"] = 0.0
    j["soft_move_prev"] = 0.0
    j["log_n_books"] = np.log1p(j["n_books_e"].fillna(0.0))
    j["log_n_books_open"] = np.log1p(j["n_books_open"].fillna(0.0))
    j["log_mt"] = np.log1p(np.clip(j["mt_e"].to_numpy(float), 0, None)) / 10.0
    j["abs_d50"] = np.abs(e_p - 0.5)
    j["disp_x_absd50"] = j["disp_std"] * j["abs_d50"]
    j["ssgap_x_absd50"] = 0.0
    j["xline_p_std"] = j["xline_p_std_e"].fillna(0.0)
    j["steam_recent"] = 0.0
    j["ss_ovr_gap"] = 0.0
    j["price_is_kalshi"] = False
    j = j.reset_index(drop=True)
    log(f"H1 leg panel rows={len(j):,} sports={j['sport_s'].value_counts().to_dict()}")
    return j


def hist_design(z, feats, scope, markets):
    cols = [pd.to_numeric(z[f], errors="coerce").to_numpy(float) for f in feats]
    if scope == "ALL":
        for spi in ["NBA", "NFL", "NHL"]:
            cols.append((z["sport"].astype(str) == spi).to_numpy(float))
        for mki in markets:
            cols.append((z["market"].astype(str) == mki).to_numpy(float))
    return np.column_stack(cols) if cols else np.zeros((len(z), 0))


def model_rec(id_, family, part, fold, scope, model, tr, te, p_model, bases, extra=None):
    y = te["y"].to_numpy(float)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date_et"].astype(str).to_numpy()
    rec = dict(id=id_, part=part, kind="model", family=family, fold=fold, sport=scope,
               model=model, n=int(len(te)), n_train=int(len(tr)),
               n_games=int(te["gid"].nunique()), n_dates=int(te["date_et"].nunique()),
               brier_model=float(np.mean((np.clip(p_model, 1e-6, 1 - 1e-6) - y) ** 2)),
               status="ok")
    ps = []
    for bname, bp in bases.items():
        r = boot_two_metrics(y, p_model, bp, gid, date, seed=next_seed(), B=B_BOOT)
        rec[f"brier_{bname}"] = r["brier_base"]
        rec[f"ll_{bname}"] = r["logloss_base"]
        rec[f"d_brier_{bname}"] = r["d_brier"]
        rec[f"d_ll_{bname}"] = r["d_ll"]
        rec[f"ci_gid_brier_{bname}"] = r["ci_gid"]["d_brier"]
        rec[f"ci_date_brier_{bname}"] = r["ci_date"]["d_brier"]
        rec[f"ci_gid_ll_{bname}"] = r["ci_gid"]["d_ll"]
        rec[f"ci_date_ll_{bname}"] = r["ci_date"]["d_ll"]
        rec[f"p_brier_{bname}"] = r["p_cons"]["d_brier"]
        rec[f"p_ll_{bname}"] = r["p_cons"]["d_ll"]
        ps += [x for x in [r["p_cons"]["d_brier"], r["p_cons"]["d_ll"]] if x is not None]
    rec["p_value"] = float(max(ps)) if ps else None
    if extra:
        rec.update(extra)
    return rec


def _beats(rec, base):
    ok = []
    for met in ["brier", "ll"]:
        cg = rec.get(f"ci_gid_{met}_{base}")
        cd = rec.get(f"ci_date_{met}_{base}")
        if (isinstance(cg, (list, tuple)) and isinstance(cd, (list, tuple))
                and None not in cg and None not in cd and cg[1] < 0 and cd[1] < 0):
            ok.append(True)
    return bool(ok)


def evaluate_hist_h1(panel):
    log("running historical F1/F2 H1 walk-forward evaluations ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    metas, preds = [], []
    for fname, tr_seasons, te_season in folds:
        tr = panel[panel["season"].isin(tr_seasons)].copy()
        te = panel[panel["season"] == te_season].copy()
        if len(tr) and len(te):
            assert tr["date_et"].max() < te["date_et"].min(), f"{fname} chronology violation"
        ov = set(tr["event_id"]) & set(te["event_id"])
        if ov:
            te = te[~te["event_id"].isin(ov)].copy()
        meta = dict(fold=fname, train_seasons=list(tr_seasons), test_season=te_season,
                    n_train=int(len(tr)), n_test=int(len(te)),
                    train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                    test_min_date=str(te["date_et"].min()) if len(te) else None,
                    event_id_overlap=int(len(ov)))
        metas.append(meta)
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            log(f"{fname}: insufficient n_train={len(tr)} n_test={len(te)}")
            continue
        q33 = float(np.nanquantile(tr["disp_open"].to_numpy(float), 0.33))
        q60 = float(np.nanquantile(np.abs(tr["oc_move_e"].to_numpy(float)), 0.60))
        for df_ in (tr, te):
            flag = (df_["disp_open"].to_numpy(float) <= q33).astype(float)
            df_["oc_agree"] = df_["oc_move_e"].to_numpy(float) * flag
            df_["agreed_flag"] = flag
            df_["big_move_flag"] = (np.abs(df_["oc_move_e"].to_numpy(float)) >= q60).astype(float)
        markets_all = sorted(set(tr["market"].astype(str)) | set(te["market"].astype(str)))
        for scope in ["ALL", "NBA", "NFL", "NHL"]:
            trs = tr if scope == "ALL" else tr[tr["sport"] == scope]
            tes = te if scope == "ALL" else te[te["sport"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                continue
            off_tr = logit_arr(trs["p_entry"].to_numpy(float))
            off_te = logit_arr(tes["p_entry"].to_numpy(float))
            ptr = {}
            for mname, feats, fam in [("M_HIST_CORE", HIST_CORE, "hist_h1_model"),
                                      ("M_HIST_H1", HIST_CORE + H1_FEATS, "hist_h1_model")]:
                mdl = OffsetLogit(C=1.0).fit(hist_design(trs, feats, scope, markets_all),
                                             trs["y"].to_numpy(float), off_tr)
                p_te = mdl.predict(hist_design(tes, feats, scope, markets_all), off_te)
                ptr[mname] = p_te
                bases = {"close": tes["p_close"].to_numpy(float)}
                if mname == "M_HIST_H1":
                    bases["parent"] = ptr["M_HIST_CORE"]
                rec = model_rec(f"H1|{scope}|{fname}|{mname}", fam, "hist", fname, scope,
                                mname, trs, tes, p_te, bases,
                                extra=dict(threshold_q33_disp=q33, threshold_q60_move=q60))
                TESTS.append(rec)
                if mname == "M_HIST_H1" and scope == "ALL":
                    preds.append(pd.DataFrame({
                        "part": "hist", "fold": fname, "sport": tes["sport"].astype(str).to_numpy(),
                        "season": tes["season"].astype(str).to_numpy(),
                        "date": tes["date_et"].astype(str).to_numpy(),
                        "gid": tes["gid"].astype(str).to_numpy(), "ticker": "",
                        "series": "", "window": "hist_open_to_close",
                        "model": mname, "market": tes["market"].astype(str).to_numpy(),
                        "line": tes["line"].to_numpy(float), "p_model": p_te,
                        "p_market": tes["p_close"].to_numpy(float),
                        "p_mid": tes["p_entry"].to_numpy(float),
                        "p_close": tes["p_close"].to_numpy(float),
                        "outcome": tes["y"].to_numpy(float),
                        "yes_ask": tes["ask"].to_numpy(float), "no_ask": np.nan,
                        "spread": np.nan, "split": "OOS"}))
            # H1 information test: is realized open->close move more informative when books agree?
            for grp, mask in [("low_disp", tes["agreed_flag"].to_numpy(float) >= 1),
                              ("high_disp", tes["disp_open"].to_numpy(float)
                               >= float(np.nanquantile(tr["disp_open"].to_numpy(float), 0.67)))]:
                z = tes[mask]
                if len(z) < MIN_CELL_N:
                    continue
                yv = z["y"].to_numpy(float)
                po = np.clip(z["p_open"].to_numpy(float), 1e-6, 1 - 1e-6)
                pc = np.clip(z["p_close"].to_numpy(float), 1e-6, 1 - 1e-6)
                d_br = (pc - yv) ** 2 - (po - yv) ** 2
                ll_c = -(yv * np.log(pc) + (1 - yv) * np.log(1 - pc))
                ll_o = -(yv * np.log(po) + (1 - yv) * np.log(1 - po))
                d_ll = ll_c - ll_o
                st_b = boot_stat(d_br, z["date_et"].astype(str).to_numpy(), seed=next_seed())
                st_l = boot_stat(d_ll, z["date_et"].astype(str).to_numpy(), seed=next_seed())
                rec = dict(id=f"H1INFO|{scope}|{fname}|{grp}", part="hist", kind="info",
                           family="hist_h1_info", fold=fold if False else fname, sport=scope,
                           model="close_vs_open", group=grp, n=int(len(z)),
                           n_games=int(z["gid"].nunique()), n_dates=int(z["date_et"].nunique()),
                           d_brier=st_b["point"], ci_date_d_brier=st_b["ci"],
                           d_ll=st_l["point"], ci_date_d_ll=st_l["ci"],
                           p_value=float(max(st_b["p_gt0"] or 1.0, st_l["p_gt0"] or 1.0)),
                           status="ok",
                           note="d = brier(close)-brier(open); negative => close more informative")
                TESTS.append(rec)
            # contrast: low vs high dispersion informativeness
            zl = tes[tes["agreed_flag"] >= 1]
            zh = tes[tes["disp_open"].to_numpy(float)
                     >= float(np.nanquantile(tr["disp_open"].to_numpy(float), 0.67))]
            if len(zl) >= MIN_CELL_N and len(zh) >= MIN_CELL_N:
                def _dbr(z):
                    yv = z["y"].to_numpy(float)
                    po = np.clip(z["p_open"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pc = np.clip(z["p_close"].to_numpy(float), 1e-6, 1 - 1e-6)
                    return (pc - yv) ** 2 - (po - yv) ** 2
                v = np.concatenate([_dbr(zl), _dbr(zh)])
                g = np.array(["low"] * len(zl) + ["high"] * len(zh))
                c = np.concatenate([zl["date_et"].astype(str).to_numpy(),
                                    zh["date_et"].astype(str).to_numpy()])
                st = boot_group_diff(v, g, "low", "high", c, seed=next_seed())
                rec = dict(id=f"H1INFO|{scope}|{fname}|contrast", part="hist", kind="info",
                           family="hist_h1_info", fold=fname, sport=scope,
                           model="close_vs_open", group="low_minus_high",
                           n=int(st["n1"] + st["n0"]), d_brier=st["point"],
                           ci_date_d_brier=st["ci"], p_value=float(st["p_gt0"] or 1.0),
                           status="ok",
                           note="mean d(low) - mean d(high); negative => agreed moves more informative")
                TESTS.append(rec)
            # H1 agreed-steam ROI at real-vig consensus_main ask + exact ceil fee
            if scope in ("ALL", "NBA"):
                cmask = ((tes["agreed_flag"] >= 1) & (tes["big_move_flag"] >= 1)
                         & (tes["price_source"].astype(str) == "consensus_main"))
                zt = tes[cmask]
                if len(zt) >= MIN_CELL_N:
                    ask = zt["ask"].to_numpy(float)
                    yv = zt["y"].to_numpy(float)
                    valid = np.isfinite(ask) & (ask > 0) & (ask < 1)
                    fee = np.where(valid, taker_fee(np.where(valid, ask, 0.5)), np.nan)
                    keep = valid & np.isfinite(fee)
                    if keep.sum() >= MIN_CELL_N:
                        side_yes = zt["oc_move_e"].to_numpy(float)[keep] > 0
                        price = ask[keep]
                        hit = np.where(side_yes, yv[keep], 1.0 - yv[keep])
                        profit = hit - price - fee[keep]
                        cost = price + fee[keep]
                        rr = boot_roi(profit, cost,
                                      zt["gid"].astype(str).to_numpy()[keep],
                                      zt["date_et"].astype(str).to_numpy()[keep],
                                      seed=next_seed(), B=B_BOOT)
                        rec = dict(id=f"H1_ROI|{scope}|{fname}|AGREE_STEAM", part="hist",
                                   kind="roi", family="hist_h1_roi", fold=fname, sport=scope,
                                   model="M_HIST_H1", arm="AGREE_STEAM",
                                   price_is_kalshi=False, real_vig_consensus_main=True,
                                   n=int(keep.sum()),
                                   n_games=int(zt.loc[keep, "gid"].nunique()),
                                   n_dates=int(zt.loc[keep, "date_et"].nunique()),
                                   roi=rr["roi"], hit_rate=float(hit.mean()),
                                   avg_price=float(price.mean()), ci_gid=rr["ci_gid"],
                                   ci_date=rr["ci_date"], p_value=rr["p_le0_cons"],
                                   status="ok",
                                   note=("steam direction at consensus_main ask + exact ceil "
                                         "Kalshi fee; book-ask proxy, not Kalshi-executable"))
                        TESTS.append(rec)
    return dict(folds=metas, pred_parts=preds)


# ======================== PART B/C: F3 Kalshi ========================
def load_f3_panel(res_map):
    log("loading F3 quote_time_log ticker-snapshot panel (DuckDB) ...")
    WORK.mkdir(parents=True, exist_ok=True)
    cache = WORK / "f3_raw_cache.parquet"
    if cache.exists():
        df = pd.read_parquet(cache)
    else:
        con = duckdb.connect()
        con.execute("PRAGMA threads=4")
        con.register("res", pd.DataFrame({"ticker": list(res_map.keys()),
                                          "y": list(res_map.values())}))
        q = f"""
        WITH raw AS (
          SELECT ticker, side, series, sport, game_key AS gid, player, team, line,
                 snapshot_ts_utc::timestamptz AS ts, game_start_utc::timestamptz AS gt,
                 minutes_to_tip AS mt, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
                 model_p, injury_status
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
          WHERE side IN ('yes','no') AND pregame AND ask_valid AND minutes_to_tip > 0
            AND bid > 0 AND ask > 0 AND ask < 1 AND (ask - bid) >= 0
            AND (ask - bid) <= {float(SPREAD_MAX)}
        ), g AS (
          SELECT ticker, any_value(series) AS series, any_value(sport) AS sport,
            any_value(gid) AS gid, any_value(player) AS player, any_value(line) AS line,
            ts, any_value(gt) AS gt, any_value(mt) AS mt,
            max(CASE WHEN side='yes' THEN yes_bid END) AS yb,
            max(CASE WHEN side='yes' THEN yes_ask END) AS ya,
            max(CASE WHEN side='no' THEN no_bid END) AS nb,
            max(CASE WHEN side='no' THEN no_ask END) AS na,
            max(CASE WHEN side='yes' THEN model_p END) AS model_p,
            max(CASE WHEN side='yes' THEN injury_status END) AS injury_status
          FROM raw GROUP BY ticker, ts
        )
        SELECT g.*, strftime(g.gt AT TIME ZONE 'America/New_York','%Y-%m-%d') AS date_et,
               r.y AS y_yes
        FROM g LEFT JOIN res r ON g.ticker = r.ticker
        """
        df = con.execute(q).fetchdf()
        con.close()
        df.to_parquet(cache, index=False)
        log(f"cached F3 raw panel to {cache.name}")
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["gt"] = pd.to_datetime(df["gt"], utc=True)
    df = df[~df["date_et"].isin(NOV_EXCL)].copy()
    for c in ["yb", "ya", "nb", "na", "mt", "line", "model_p"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df["yb"] > 0) & (df["ya"] < 1) & (df["ya"] > df["yb"])].copy()
    df["mid"] = 0.5 * (df["yb"] + df["ya"])
    df["spread"] = df["ya"] - df["yb"]
    df["settled"] = df["y_yes"].notna()
    df = df.sort_values(["ticker", "ts"]).reset_index(drop=True)
    log(f"F3 panel rows={len(df):,} tickers={df['ticker'].nunique():,} "
        f"ET dates={df['date_et'].nunique()} settled_tickers="
        f"{df.loc[df['settled'], 'ticker'].nunique():,}")
    return df


def load_f3_depth():
    log("loading F3 per-ticker depth/volume aggregates (DuckDB) ...")
    cache = WORK / "f3_depth_cache.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    q = f"""
    SELECT ticker,
           strftime(max(game_start_utc)::timestamptz AT TIME ZONE 'America/New_York',
                    '%Y-%m-%d') AS date_et,
           count(*) AS n_snap_240,
           sum(CASE WHEN ask_valid AND bid > 0 AND ask > 0 AND ask < 1
                     AND (ask - bid) >= 0 AND (ask - bid) <= {float(SPREAD_MAX)}
                    THEN 1 ELSE 0 END) AS n_valid,
           sum(CASE WHEN yes_ask_size IS NULL OR yes_ask_size = 0 THEN 1 ELSE 0 END)
                     AS n_zero_ask,
           avg(CASE WHEN ask_valid AND bid > 0 AND ask > 0 AND ask < 1
                    THEN ask - bid END) AS avg_spread_240,
           min(volume) AS vol_first,
           max(volume) AS vol_last,
           min(open_interest) AS oi_first
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    WHERE pregame AND minutes_to_tip > 0 AND minutes_to_tip <= 240
    GROUP BY ticker
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["n_snap_240"] = pd.to_numeric(df["n_snap_240"], errors="coerce").fillna(0)
    df["n_valid"] = pd.to_numeric(df["n_valid"], errors="coerce").fillna(0)
    df["n_zero_ask"] = pd.to_numeric(df["n_zero_ask"], errors="coerce").fillna(0)
    df["depth_gap_share"] = np.where(df["n_snap_240"] > 0,
                                     1.0 - df["n_valid"] / df["n_snap_240"], np.nan)
    df["zero_ask_share"] = np.where(df["n_snap_240"] > 0,
                                    df["n_zero_ask"] / df["n_snap_240"], np.nan)
    for c in ["vol_first", "vol_last", "oi_first", "avg_spread_240"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df.to_parquet(cache, index=False)
    log(f"depth aggregates tickers={len(df):,}")
    return df


def loo_line_resid(df):
    """LOO linear mid~line residual per (series,gid,player,ts) row, groups with >=3 lines."""
    d = df[["series", "gid", "player", "ts", "ticker", "line", "mid"]].dropna(
        subset=["line", "mid"]).copy()
    keys = ["series", "gid", "player", "ts"]
    g = d.groupby(keys, sort=False)
    d["_n"] = g["ticker"].transform("size")
    d["_nl"] = g["line"].transform("nunique")
    d = d[(d["_n"] >= 3) & (d["_nl"] >= 3)].copy()
    if len(d) == 0:
        df["xline_resid"] = np.nan
        df["_grp_n"] = 0
        return df
    gg = d.groupby(keys, sort=False)
    d["_sx"] = gg["line"].transform("sum")
    d["_sy"] = gg["mid"].transform("sum")
    d["_sxx"] = gg["line"].transform(lambda s: (s ** 2).sum())
    d["_sxy"] = gg["line"].transform(lambda s: (s * s.shift(0)).sum())
    tmp = d[["line", "mid"]].to_numpy(float)
    d["_xy"] = tmp[:, 0] * tmp[:, 1]
    d["_sxy"] = gg["_xy"].transform("sum")
    n = d["_n"].to_numpy(float)
    sx, sy = d["_sx"].to_numpy(float), d["_sy"].to_numpy(float)
    sxx, sxy = d["_sxx"].to_numpy(float), d["_sxy"].to_numpy(float)
    x, y = d["line"].to_numpy(float), d["mid"].to_numpy(float)
    nm1 = n - 1.0
    mx_o = (sx - x) / nm1
    my_o = (sy - y) / nm1
    sxx_o = sxx - x ** 2 - nm1 * mx_o ** 2
    sxy_o = sxy - x * y - nm1 * mx_o * my_o
    with np.errstate(divide="ignore", invalid="ignore"):
        slope = np.where(np.abs(sxx_o) > 1e-9, sxy_o / np.maximum(np.abs(sxx_o), 1e-12)
                         * np.sign(np.where(sxx_o == 0, 1, sxx_o)), np.nan)
        slope = np.where(np.abs(sxx_o) > 1e-9, sxy_o / np.where(sxx_o == 0, np.nan, sxx_o),
                         np.nan)
        pred = (my_o - slope * mx_o) + slope * x
    resid = y - pred
    resid = np.where(np.isfinite(resid), resid, np.nan)
    d = d.assign(xline_resid=resid)
    out = df.merge(d[keys + ["ticker", "xline_resid", "_n"]].rename(columns={"_n": "_grp_n"}),
                   on=keys + ["ticker"], how="left")
    return out


def build_f3_panel_h12(p_raw, depth):
    log("building F3 entry panel with H1/H2/depth features ...")
    p = p_raw[p_raw["settled"]].copy()
    p["ticker"] = p["ticker"].astype(str)
    p = p.sort_values(["ticker", "ts"]).reset_index(drop=True)
    p["prev_mid"] = p.groupby("ticker", sort=False)["mid"].shift(1)
    p["prev_ts"] = p.groupby("ticker", sort=False)["ts"].shift(1)
    p["first_mid"] = p.groupby("ticker", sort=False)["mid"].transform("first")
    p["dt_prev_s"] = (p["ts"] - p["prev_ts"]).dt.total_seconds()
    p["has_prev_snap"] = p["prev_mid"].notna().astype(float)
    p["kal_steam"] = (p["mid"] - p["prev_mid"]).fillna(0.0)
    p["steam_recent"] = p["kal_steam"] * np.exp(
        -p["dt_prev_s"].fillna(0.0).clip(0, 86400) / 3600.0)
    p["kal_move_open"] = p["mid"] - p["first_mid"]
    p["model_p"] = pd.to_numeric(p.get("model_p"), errors="coerce") if "model_p" in p else np.nan
    p["has_model"] = p["model_p"].notna().astype(float)
    pm = np.clip(p["model_p"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["model_resid"] = np.where(np.isfinite(pm),
                                logit_arr(pm) - logit_arr(p["mid"].to_numpy(float)), 0.0)
    p["player"] = p["player"].fillna("").astype(str)
    p["line_num"] = pd.to_numeric(p["line"], errors="coerce")
    p = loo_line_resid(p)
    xs = p[p["line_num"].notna()].copy()
    xg = xs.groupby(["series", "gid", "player", "ts"], sort=False).agg(
        xline_mid_std=("mid", "std"), line_std=("line_num", "std"),
        lmin=("line_num", "min"), lmax=("line_num", "max"),
        xline_n=("line_num", "size")).reset_index()
    xg["xline_mid_std"] = xg["xline_mid_std"].fillna(0.0)
    xg["xline_n"] = xg["xline_n"].fillna(1.0)
    p = p.merge(xg, on=["series", "gid", "player", "ts"], how="left",
                suffixes=("", "_g"))
    for c in ["xline_mid_std", "line_std", "lmin", "lmax", "xline_n"]:
        if c in p.columns:
            p[c] = p[c].fillna(0.0 if c != "xline_n" else 1.0)
    p["_grp_n"] = p["_grp_n"].fillna(0)
    # per-ticker open/close ladder features
    p = p.sort_values(["ticker", "ts"]).reset_index(drop=True)
    first_any = p.groupby("ticker", sort=False).head(1).set_index("ticker")
    with2 = p[p["_grp_n"] >= 2].groupby("ticker", sort=False).head(1).set_index("ticker")
    with3 = p[p["_grp_n"] >= 3].groupby("ticker", sort=False).head(1).set_index("ticker")
    last_any = p.groupby("ticker", sort=False).tail(1).set_index("ticker")
    with3_last = p[p["_grp_n"] >= 3].groupby("ticker", sort=False).tail(1).set_index("ticker")
    feat = pd.DataFrame(index=first_any.index)
    feat["first_mid"] = first_any["mid"]
    feat["xline_open_std"] = with2["xline_mid_std"].reindex(feat.index).fillna(0.0)
    feat["xline_open_n"] = with2["xline_n"].reindex(feat.index).fillna(1.0)
    feat["has_xline_open"] = feat["xline_open_n"].gt(1).astype(float)
    feat["h2_resid_open"] = with3["xline_resid"].reindex(feat.index)
    feat["h2_resid_close"] = with3_last["xline_resid"].reindex(feat.index)
    feat["mid_close"] = last_any["mid"]
    feat["h2_has_open"] = feat["h2_resid_open"].notna().astype(float)
    feat["h2_has_close"] = feat["h2_resid_close"].notna().astype(float)
    feat = feat.reset_index()
    depth2 = depth.copy()
    depth2["ticker"] = depth2["ticker"].astype(str)
    feat = feat.merge(depth2[["ticker", "depth_gap_share", "zero_ask_share", "vol_first",
                              "vol_last", "oi_first", "avg_spread_240", "n_snap_240"]],
                      on="ticker", how="left")
    feat["log_open_vol"] = np.log1p(np.clip(
        pd.to_numeric(feat["vol_first"], errors="coerce").fillna(0.0), 0, None))
    # entry windows (vectorized, same as parent FBQ-719)
    wd = {w[0]: w for w in WINDOWS}
    entries = []
    for wname, lo, hi, center in WINDOWS:
        ew = p[(p["mt"] >= lo) & (p["mt"] <= hi)].sort_values(["ticker", "ts"])
        ew = ew.groupby("ticker", sort=False).tail(1).copy()
        if len(ew) == 0:
            continue
        ew["window"] = wname
        entries.append(ew)
    if not entries:
        return pd.DataFrame()
    ev = pd.concat(entries, ignore_index=True)
    ev["line"] = pd.to_numeric(ev["line_num"], errors="coerce").fillna(0.0)
    ev["ya"] = pd.to_numeric(ev["ya"], errors="coerce")
    ev["yb"] = pd.to_numeric(ev["yb"], errors="coerce")
    ev["mid"] = pd.to_numeric(ev["mid"], errors="coerce")
    ev["spread"] = pd.to_numeric(ev["spread"], errors="coerce")
    ev["y"] = pd.to_numeric(ev["y_yes"], errors="coerce")
    ev = ev[ev["y"].isin([0.0, 1.0]) & np.isfinite(ev["ya"]) & np.isfinite(ev["mid"])
            & np.isfinite(ev["spread"])].copy()
    ev["date_et"] = ev["date_et"].astype(str)
    ev["no_ask"] = np.maximum(1e-4, 1.0 - ev["yb"].to_numpy(float))
    ev["overround"] = ev["ya"].to_numpy(float) + ev["no_ask"].to_numpy(float) - 1.0
    ev["has_prev_snap"] = ev["has_prev_snap"].fillna(0.0).astype(float)
    ev["dt_prev_s"] = ev["dt_prev_s"].fillna(0.0)
    ev["kal_steam"] = ev["kal_steam"].fillna(0.0)
    ev["steam_recent"] = ev["steam_recent"].fillna(0.0)
    ev["kal_move_open"] = ev["kal_move_open"].fillna(0.0)
    ev["model_resid"] = ev["model_resid"].fillna(0.0)
    ev["has_model"] = ev["has_model"].fillna(0.0)
    ev["p_model"] = ev["model_p"]
    ev["log_mt"] = np.log1p(np.clip(ev["mt"].to_numpy(float), 0, None)) / 10.0
    ev["abs_d50"] = np.abs(ev["mid"].to_numpy(float) - 0.5)
    ev["n_snap_win"] = 1.0
    ev["log_n_snap"] = np.log1p(1.0) / 10.0
    ev["has_xline"] = 1.0
    ev = ev.merge(feat, on="ticker", how="left")
    ev["h2_resid_open"] = ev["h2_resid_open"].fillna(0.0)
    ev["h2_has_open"] = ev["h2_has_open"].fillna(0.0)
    ev["xline_open_std"] = ev["xline_open_std"].fillna(0.0)
    ev["xline_open_n"] = ev["xline_open_n"].fillna(1.0)
    ev["has_xline_open"] = ev["has_xline_open"].fillna(0.0)
    ev["depth_gap_share"] = ev["depth_gap_share"].fillna(
        float(ev["depth_gap_share"].median()) if ev["depth_gap_share"].notna().any() else 0.0)
    ev["log_open_vol"] = ev["log_open_vol"].fillna(0.0)
    ev["log_n_books_open_kal"] = np.log1p(np.clip(
        pd.to_numeric(ev["xline_open_n"], errors="coerce").fillna(1.0), 0, None))
    ev = ev.reset_index(drop=True)
    log(f"F3 entry panel rows={len(ev):,} tickers={ev['ticker'].nunique():,} "
        f"ET dates={ev['date_et'].nunique()} windows={ev['window'].value_counts().to_dict()}")
    return ev


def f3_design(z, feats):
    return np.column_stack([pd.to_numeric(z[f], errors="coerce").to_numpy(float)
                            for f in feats])


def evaluate_f3(ev):
    log("fitting F3 OOS models (H1/H2/depth) on pre-tip quote-time panel ...")
    dates = sorted(ev["date_et"].astype(str).unique().tolist())
    out = dict(error=None, train_dates=[], oos_dates=[], tests=[], pred_parts=[],
               roi_arms=[], coverage={}, panel_rows=int(len(ev)))
    if len(dates) < 8:
        out["error"] = f"insufficient F3 ET dates={len(dates)}"
        return out
    train_dates, oos_dates = dates[:-5], dates[-5:]
    train = ev[ev["date_et"].isin(train_dates)].copy()
    oos = ev[ev["date_et"].isin(oos_dates)].copy()
    out["train_dates"], out["oos_dates"] = train_dates, oos_dates
    if len(train) < MIN_TRAIN or len(oos) < MIN_CELL_N:
        out["error"] = f"insufficient F3 rows train={len(train)} oos={len(oos)}"
        return out
    trp = train[train["window"] == PRIMARY_WINDOW]
    if len(trp) < MIN_TRAIN:
        trp = train
    _gap = trp["depth_gap_share"].to_numpy(float)
    _gap = _gap[np.isfinite(_gap)]
    q75 = float(np.nanquantile(_gap, 0.75)) if len(_gap) else 0.0
    if q75 <= 0.0:
        q75 = float(np.nanquantile(_gap, 0.90)) if len(_gap) else 0.0
    if q75 <= 0.0:
        q75 = 1e-9
    th = dict(
        q33_xopen=float(np.nanquantile(trp.loc[trp["has_xline_open"] >= 1,
                                              "xline_open_std"].to_numpy(float), 0.33))
        if (trp["has_xline_open"] >= 1).sum() >= MIN_CELL_N else 1.0,
        q60_move=float(np.nanquantile(np.abs(trp["kal_move_open"].to_numpy(float)), 0.60)),
        q66_resid=float(np.nanquantile(np.abs(trp.loc[trp["h2_has_open"] >= 1,
                                                     "h2_resid_open"].to_numpy(float)), 0.66))
        if (trp["h2_has_open"] >= 1).sum() >= MIN_CELL_N else 1.0,
        q75_depth=q75,
        q25_vol=float(np.nanquantile(trp["log_open_vol"].to_numpy(float), 0.25)),
    )
    for df_ in (train, oos, ev):
        df_["oc_agree_kal"] = df_["kal_move_open"].to_numpy(float) * (
            df_["xline_open_std"].to_numpy(float) <= th["q33_xopen"]).astype(float)
        df_["h2_resid_high"] = df_["h2_resid_open"].to_numpy(float) * (
            np.abs(df_["h2_resid_open"].to_numpy(float)) >= th["q66_resid"]).astype(float)
        df_["depth_thin_flag"] = (df_["depth_gap_share"].to_numpy(float)
                                  >= th["q75_depth"]).astype(float)
        df_["vol_thin_flag"] = (df_["log_open_vol"].to_numpy(float)
                                <= th["q25_vol"]).astype(float)
    off_tr = logit_arr(train["mid"].to_numpy(float))
    off_ev = logit_arr(ev["mid"].to_numpy(float))
    spec = [("M_KAL_CORE", F3_CORE, "f3_model"),
            ("M_KAL_H1", F3_CORE + F3_H1_FEATS, "f3_h1h2"),
            ("M_KAL_H2", F3_CORE + F3_H2_FEATS, "f3_h1h2"),
            ("M_KAL_H1H2", F3_CORE + F3_H1_FEATS + F3_H2_FEATS, "f3_h1h2"),
            ("M_KAL_DEPTH", F3_CORE + F3_DEPTH_FEATS, "depth_thin")]
    pdict, models_meta = {}, []
    for mname, feats, fam in spec:
        try:
            m = OffsetLogit(C=1.0).fit(f3_design(train, feats), train["y"].to_numpy(float), off_tr)
            pdict[mname] = m.predict(f3_design(ev, feats), off_ev)
            models_meta.append(dict(model=mname, n_train=int(len(train)), W=len(m.w)))
        except Exception as e:
            log(f"{mname} fit failed: {e}")
    for mname, feats, fam in spec:
        if mname not in pdict:
            continue
        p_full = pdict[mname]
        for scope in ["ALL", "NBA"]:
            smask = (np.ones(len(ev), bool) if scope == "ALL"
                     else (ev["sport"].astype(str) == scope).to_numpy())
            te = ev[smask & (ev["window"] == PRIMARY_WINDOW)
                    & ev["date_et"].isin(oos_dates)].copy()
            if len(te) < MIN_CELL_N or te["gid"].nunique() < 2 or te["date_et"].nunique() < 2:
                continue
            trs = train[(train["window"] == PRIMARY_WINDOW)
                        & (np.ones(len(train), bool) if scope == "ALL"
                           else (train["sport"].astype(str) == scope).to_numpy())]
            p_te = p_full[te.index.to_numpy()]
            bases = {"mid": te["mid"].to_numpy(float), "ask": te["ya"].to_numpy(float)}
            if mname != "M_KAL_CORE":
                bases["parent"] = pdict["M_KAL_CORE"][te.index.to_numpy()]
            rec = model_rec(f"F3|{scope}|{PRIMARY_WINDOW}|{mname}", fam, "f3", "F3", scope,
                            mname, trs, te, p_te, bases,
                            extra=dict(train_max_date=str(train["date_et"].max()),
                                       thresholds=th))
            TESTS.append(rec)
            out["tests"].append(rec)
            if mname == "M_KAL_H1H2" and scope == "ALL":
                out["pred_parts"].append(pd.DataFrame({
                    "part": "f3", "fold": "F3", "sport": te["sport"].astype(str).to_numpy(),
                    "season": "2026-27", "date": te["date_et"].astype(str).to_numpy(),
                    "gid": te["gid"].astype(str).to_numpy(),
                    "ticker": te["ticker"].astype(str).to_numpy(),
                    "series": te["series"].astype(str).to_numpy(),
                    "window": te["window"].astype(str).to_numpy(),
                    "model": mname, "market": te["market"].astype(str).to_numpy()
                    if "market" in te else "",
                    "line": te["line"].to_numpy(float), "p_model": p_te,
                    "p_market": te["mid"].to_numpy(float),
                    "p_mid": te["mid"].to_numpy(float),
                    "p_close": te["mid"].to_numpy(float),
                    "outcome": te["y"].to_numpy(float),
                    "yes_ask": te["ya"].to_numpy(float),
                    "no_ask": te["no_ask"].to_numpy(float),
                    "spread": te["spread"].to_numpy(float), "split": "OOS"}))
    # H2 convergence descriptive tests on OOS
    zo = ev[(ev["window"] == PRIMARY_WINDOW) & ev["date_et"].isin(oos_dates)
            & (ev["h2_has_open"] >= 1) & (ev["h2_has_close"] >= 1)].copy()
    if len(zo) >= MIN_CELL_N:
        gap_open = zo["h2_resid_open"].to_numpy(float)
        gap_close = zo["h2_resid_close"].to_numpy(float)
        hi = np.abs(gap_open) >= th["q66_resid"]
        st_abs = boot_stat(np.abs(gap_close[hi]) - np.abs(gap_open[hi]),
                           zo["date_et"].astype(str).to_numpy()[hi], seed=next_seed())
        rec = dict(id="H2|ALL|F3|convergence", part="f3", kind="info", family="f3_h1h2",
                   fold="F3", sport="ALL", model="resid_close_minus_open",
                   n=int(hi.sum()), n_dates=int(zo.loc[hi, "date_et"].nunique()),
                   d=st_abs["point"], ci_date=st_abs["ci"],
                   p_value=float(st_abs["p_gt0"] or 1.0), status="ok",
                   note=("negative => |ladder gap| shrinks after high first-quote "
                         "disagreement (convergence toward main line)"))
        TESTS.append(rec)
        out["tests"].append(rec)
        dmid = zo["mid_close"].to_numpy(float) - zo["mid"].to_numpy(float)
        pred_dir = -np.sign(gap_open)
        hit = np.sign(dmid) == pred_dir
        sel = hi & (np.abs(dmid) > 1e-9) & (pred_dir != 0)
        if sel.sum() >= MIN_CELL_N:
            st_hit = boot_stat(hit[sel].astype(float),
                               zo["date_et"].astype(str).to_numpy()[sel], seed=next_seed())
            rec = dict(id="H2|ALL|F3|move_predict", part="f3", kind="info", family="f3_h1h2",
                       fold="F3", sport="ALL", model="sign(-resid_open) predicts sign(move)",
                       n=int(sel.sum()), hit_rate=st_hit["point"], ci_date=st_hit["ci"],
                       p_value=float((st_hit["p_gt0"] or 1.0)), status="ok",
                       note="p tests hit_rate >= 0.5; main line moves toward alt-implied level")
            TESTS.append(rec)
            out["tests"].append(rec)
    # ROI arms at real Kalshi asks, exact ceil fee, primary window OOS
    if "M_KAL_H1H2" in pdict:
        p_cre = pdict["M_KAL_H1H2"]

        def _arm(label, arm, rule, cond_fn, side_fn):
            t = ev[(ev["window"] == PRIMARY_WINDOW) & ev["date_et"].isin(oos_dates)].copy()
            if len(t) < MIN_CELL_N:
                out["roi_arms"].append(dict(id=label, n=int(len(t)), status="skipped_low_n"))
                return
            cond, side_yes = cond_fn(t, th), side_fn(t, th)
            ya = t["ya"].to_numpy(float)
            na = t["no_ask"].to_numpy(float)
            fee_y, fee_n = taker_fee(ya), taker_fee(na)
            active = (cond & np.isfinite(ya) & np.isfinite(na) & (ya > 0) & (ya < 1)
                      & (na > 0) & (na < 1) & (t["spread"].to_numpy(float) <= 0.03))
            if active.sum() < MIN_CELL_N:
                out["roi_arms"].append(dict(id=label, n=int(active.sum()),
                                            status="skipped_low_n"))
                return
            price = np.where(side_yes, ya, na)[active]
            fee = np.where(side_yes, fee_y, fee_n)[active]
            hit = np.where(side_yes, t["y"].to_numpy(float),
                           1.0 - t["y"].to_numpy(float))[active]
            profit = hit - price - fee
            cost = price + fee
            r = boot_roi(profit, cost, t["gid"].astype(str).to_numpy()[active],
                         t["date_et"].astype(str).to_numpy()[active],
                         seed=next_seed(), B=B_BOOT)
            rec = dict(id=label, part="f3", kind="roi", family="f3_roi", fold="F3",
                       sport="ALL", window=PRIMARY_WINDOW, arm=arm, rule=rule,
                       n=int(active.sum()), n_games=int(t.loc[active, "gid"].nunique()),
                       n_dates=int(t.loc[active, "date_et"].nunique()),
                       roi=r["roi"], cost_sum=r["cost_sum"], profit_sum=r["profit_sum"],
                       hit_rate=float(hit.mean()), avg_price=float(price.mean()),
                       avg_fee=float(fee.mean()), ci_gid=r["ci_gid"], ci_date=r["ci_date"],
                       p_value=r["p_le0_cons"], price_is_kalshi=True, status="ok",
                       thresholds=th)
            TESTS.append(rec)
            out["roi_arms"].append(rec)
            out["tests"].append(rec)

        _arm("F3_H1_AGREE_STEAM_T2_30", "H1_AGREE_STEAM",
             "steam direction when open cross-alt-line dispersion <= train q33 and "
             "|open->entry move| >= train q60; spread<=0.03; real Kalshi ask + exact fee",
             lambda t, th: ((t["xline_open_std"].to_numpy(float) <= th["q33_xopen"])
                            & (t["has_xline_open"].to_numpy(float) >= 1)
                            & (np.abs(t["kal_move_open"].to_numpy(float)) >= th["q60_move"])),
             lambda t, th: t["kal_move_open"].to_numpy(float) > 0)
        _arm("F3_H2_CONV_T2_30", "H2_CONV",
             "bet toward ladder-implied level when |first-quote resid| >= train q66; "
             "YES if main below alt-implied; spread<=0.03; real Kalshi ask + exact fee",
             lambda t, th: (np.abs(t["h2_resid_open"].to_numpy(float)) >= th["q66_resid"])
                            & (t["h2_has_open"].to_numpy(float) >= 1),
             lambda t, th: t["h2_resid_open"].to_numpy(float) < 0)
        p_h = pdict.get("M_KAL_H1H2")

        def _edge_cond(t, th):
            if p_h is None:
                return np.zeros(len(t), bool)
            p = p_h[t.index.to_numpy()]
            ya = t["ya"].to_numpy(float)
            na = t["no_ask"].to_numpy(float)
            e_y = p - ya - taker_fee(ya)
            e_n = (1 - p) - na - taker_fee(na)
            return np.maximum(e_y, e_n) >= 0.03

        def _edge_side(t, th):
            p = p_h[t.index.to_numpy()]
            ya = t["ya"].to_numpy(float)
            na = t["no_ask"].to_numpy(float)
            e_y = p - ya - taker_fee(ya)
            e_n = (1 - p) - na - taker_fee(na)
            return e_y >= e_n

        _arm("F3_MODEL_EDGE_H1H2_T2_30", "MODEL_EDGE_H1H2",
             "M_KAL_H1H2 post-fee best-side edge >= 0.03; spread<=0.03; real Kalshi ask",
             _edge_cond, _edge_side)
    for sp, z in ev.groupby("sport"):
        out["coverage"][str(sp)] = dict(
            rows=int(len(z)), tickers=int(z["ticker"].nunique()),
            games=int(z["gid"].nunique()), dates=int(z["date_et"].nunique()),
            primary_rows=int((z["window"] == PRIMARY_WINDOW).sum()))
    out["oos_rows"] = int(len(oos))
    out["models"] = models_meta
    out["thresholds"] = th
    out["n_tickers_total"] = int(ev["ticker"].nunique())
    out["n_dates_total"] = int(ev["date_et"].nunique())
    log(f"F3 done: oos_rows={out['oos_rows']:,} dates={out['n_dates_total']} "
        f"tickers={out['n_tickers_total']:,}")
    return out


def evaluate_depth_groups(ev, oos_dates, th):
    log("testing DISC-007 H1 depth-thin vs volume-thin calibration ...")
    recs = []
    z = ev[(ev["window"] == PRIMARY_WINDOW) & ev["date_et"].isin(oos_dates)].copy()
    if len(z) < MIN_CELL_N:
        return recs
    depth_thin = z["depth_gap_share"].to_numpy(float) >= th["q75_depth"]
    vol_thin = z["log_open_vol"].to_numpy(float) <= th["q25_vol"]
    z = z.assign(regime=np.where(depth_thin & ~vol_thin, "depth_only",
                  np.where(vol_thin & ~depth_thin, "vol_only",
                  np.where(depth_thin & vol_thin, "both", "liquid"))))
    y = z["y"].to_numpy(float)
    date_c = z["date_et"].astype(str).to_numpy()
    gid_c = z["gid"].astype(str).to_numpy()
    for pname, pcol in [("mid", "mid"), ("ask", "ya")]:
        p = np.clip(z[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
        err = (p - y) ** 2
        st = boot_group_diff(err, z["regime"].to_numpy(), "depth_only", "vol_only",
                             date_c, seed=next_seed())
        rec = dict(id=f"DEPTH|ALL|F3|{pname}|depth_vs_vol", part="f3", kind="calib",
                   family="depth_thin", fold="F3", sport="ALL", price=pname,
                   n1=st["n1"], n0=st["n0"], n_dates=st["n_clusters"],
                   d_brier=st["point"], ci_date=st["ci"],
                   p_value=float(st["p_gt0"] or 1.0), status="ok",
                   note="brier(depth_only) - brier(vol_only); positive => depth-thin worse")
        TESTS.append(rec)
        recs.append(rec)
        st2 = boot_group_diff(err, z["regime"].to_numpy(), "depth_only", "liquid",
                              date_c, seed=next_seed())
        rec = dict(id=f"DEPTH|ALL|F3|{pname}|depth_vs_liquid", part="f3", kind="calib",
                   family="depth_thin", fold="F3", sport="ALL", price=pname,
                   n1=st2["n1"], n0=st2["n0"], n_dates=st2["n_clusters"],
                   d_brier=st2["point"], ci_date=st2["ci"],
                   p_value=float(st2["p_gt0"] or 1.0), status="ok",
                   note="brier(depth_only) - brier(liquid)")
        TESTS.append(rec)
        recs.append(rec)
    return recs


# ======================== PART D: live scoring runs ========================
def _load_json_any(path):
    if str(path).endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return json.load(fh)
    with open(path) as fh:
        return json.load(fh)


def load_nba_manifests():
    games = {}
    for mf in sorted(glob.glob(str(LIVE_FWD / "*" / "manifest.json"))):
        try:
            m = json.load(open(mf))
        except Exception:
            continue
        for gid, v in (m.get("games") or {}).items():
            games[str(gid)] = v
    return games


def load_market_results():
    res = {}
    pats = glob.glob(str(LIVE_FWD / "*" / "kalshi_hist" / "markets" / "*"))
    pats += glob.glob(str(NCAAB_FWD / "kalshi_hist" / "markets" / "*"))
    for f in pats:
        try:
            d = _load_json_any(f)
        except Exception:
            continue
        items = d.get("markets") if isinstance(d, dict) and "markets" in d else d
        if not isinstance(items, list):
            continue
        for mk in items:
            if isinstance(mk, dict) and mk.get("ticker") and mk.get("result") in ("yes", "no"):
                res[mk["ticker"]] = mk["result"]
    return res


def extract_scoring_runs(summary):
    """Return list of (run_end_ts, side, n_points, margin_after) from ESPN summary."""
    hdr = summary.get("header") or {}
    comps = (hdr.get("competitions") or [{}])
    comp = comps[0] if comps else {}
    side_map = {}
    for c in (comp.get("competitors") or []):
        tm = c.get("team") or {}
        ab = (tm.get("abbreviation") or "").upper()
        if ab:
            side_map[str(tm.get("id"))] = (c.get("sideHomeAway") or
                                           c.get("homeAway") or "", ab)
    plays = []
    for pl in (summary.get("plays") or []):
        if not pl.get("scoringPlay"):
            continue
        wc = pl.get("wallclock")
        if not wc:
            continue
        try:
            t = pd.Timestamp(wc)
            if t.tzinfo is None:
                t = t.tz_localize("UTC")
            ts = t.timestamp()
        except Exception:
            continue
        tm = pl.get("team") or {}
        tid = str(tm.get("id") or "")
        sv = float(pl.get("scoreValue") or 0)
        if tid not in side_map or sv <= 0:
            continue
        side, ab = side_map[tid]
        hs, as_ = pl.get("homeScore"), pl.get("awayScore")
        margin = None
        try:
            if hs is not None and as_ is not None:
                margin = float(hs) - float(as_)
        except Exception:
            margin = None
        plays.append((ts, side, ab, sv, margin))
    plays.sort(key=lambda x: x[0])
    runs = []
    cur = None
    for ts, side, ab, sv, margin in plays:
        if cur is not None and side == cur["side"] and ts - cur["last_ts"] <= 60.0:
            cur["last_ts"] = ts
            cur["n"] += 1
            cur["pts"] += sv
            if margin is not None:
                cur["margin"] = margin
        else:
            if cur is not None:
                runs.append(cur)
            cur = dict(side=side, ab=ab, first_ts=ts, last_ts=ts, n=1, pts=sv,
                       margin=margin)
    if cur is not None:
        runs.append(cur)
    return runs, side_map


def load_candle_series(path):
    try:
        bars = _load_json_any(path)
    except Exception:
        return []
    if isinstance(bars, dict):
        out = []
        for tk, arr in bars.items():
            out.append((tk, arr))
        return out
    return [(None, bars)]


def _evt_liq(liq, tk):
    """Event-prefix median liquidity when the exact team ticker is absent."""
    try:
        ev = str(tk).rsplit("-", 1)[0]
        sub = liq[liq.index.astype(str).str.startswith(ev + "-")]
        if len(sub) == 0:
            return None
        med = sub.median(numeric_only=True)
        return med if "vol_first" in med else None
    except Exception:
        return None


def analyze_live():
    log("building live scoring-run reaction panel (NBA + NCAAB candles) ...")
    mres = load_market_results()
    for line in open(RESULTS_JL, encoding="utf-8"):
        try:
            o = json.loads(line)
        except Exception:
            continue
        tk, rr = str(o.get("ticker", "")), str(o.get("result", "")).lower()
        if tk and rr in ("yes", "no"):
            mres.setdefault(tk, rr)
    games = load_nba_manifests()
    # pregame liquidity from depth cache (ticker-level)
    depth = pd.read_parquet(WORK / "f3_depth_cache.parquet")
    depth["ticker"] = depth["ticker"].astype(str)
    liq = depth.set_index("ticker")
    base_tr = depth[depth["date_et"].astype(str) <= F3_TRAIN_MAX_ET]
    gm = base_tr[base_tr["ticker"].astype(str).str.startswith(
        ("KXNBAGAME", "KXNCAAMBGAME", "KXNBASPREAD", "KXNBATOTAL"))]
    sel = gm if len(gm) >= MIN_CELL_N else base_tr
    th = dict(med_vol=float(np.nanmedian(sel["vol_first"].to_numpy(float))),
              med_gap=float(np.nanmedian(sel["depth_gap_share"].to_numpy(float))),
              n_train_liquidity=int(len(sel)),
              scope=("game_markets" if len(gm) >= MIN_CELL_N else "all_markets"))
    rows = []
    n_games_pbp = 0
    n_missing_ticker = 0
    for gid, v in games.items():
        evs = v.get("kalshi_events") or {}
        ev_ticker = evs.get("KXNBAGAME")
        if not ev_ticker:
            continue
        src = v.get("summary_src")
        if not src or not Path(src).exists():
            continue
        try:
            summary = _load_json_any(src)
        except Exception:
            continue
        runs, side_map = extract_scoring_runs(summary)
        if not runs:
            continue
        n_games_pbp += 1
        home_ab = away_ab = ""
        for tid, (sside, ab) in side_map.items():
            if sside in ("home", "homeAway"):
                home_ab = ab
            elif sside in ("away",):
                away_ab = ab
        cand = {home_ab: f"{ev_ticker}-{home_ab}", away_ab: f"{ev_ticker}-{away_ab}"}
        series_cache = {}
        for run in runs:
            side = run["side"]
            ab = run["ab"] if run["ab"] in cand else (home_ab if side == "home" else away_ab)
            tk = cand.get(ab)
            if not tk:
                continue
            if tk not in series_cache:
                fpath = str(LIVE_FWD / "*" / "kalshi_hist" / "candles" / f"{tk}.json")
                hits = glob.glob(fpath)
                if not hits:
                    n_missing_ticker += 1
                    series_cache[tk] = None
                else:
                    arrs = load_candle_series(hits[0])
                    series_cache[tk] = arrs[0][1] if arrs else None
            bars = series_cache[tk]
            if not bars:
                continue
            y = mres.get(tk)
            if y not in ("yes", "no"):
                continue
            yv = 1.0 if y == "yes" else 0.0
            bts, byb, bya = [], [], []
            for b in bars:
                try:
                    t = float(b.get("end_period_ts"))
                    yb = float((b.get("yes_bid") or {}).get("close_dollars"))
                    ya = float((b.get("yes_ask") or {}).get("close_dollars"))
                except Exception:
                    continue
                if not (0.0 < yb <= ya < 1.0):
                    continue
                bts.append(t)
                byb.append(yb)
                bya.append(ya)
            if len(bts) < 5:
                continue
            bts = np.asarray(bts)
            mids = 0.5 * (np.asarray(byb) + np.asarray(bya))
            t_end = run["last_ts"]
            i_pre = np.where(bts <= t_end)[0]
            i_post = np.where(bts >= t_end + 15.0)[0]
            i_rev = np.where(bts >= t_end + 150.0)[0]
            if not len(i_pre) or not len(i_post) or not len(i_rev):
                continue
            pre_i, post_i, rev_i = i_pre[-1], i_post[0], i_rev[0]
            if t_end - bts[pre_i] > 300.0 or bts[post_i] - t_end > 150.0:
                continue
            mid_pre, mid_post, mid_rev = mids[pre_i], mids[post_i], mids[rev_i]
            reaction = mid_post - mid_pre
            reversal = mid_rev - mid_post
            rdir = 1.0 if reaction >= 0 else -1.0
            # pregame entry mid (mt 30-120 closest to 75)
            tk_depth = liq.loc[tk] if tk in liq.index else _evt_liq(liq, tk)
            vol = float(tk_depth["vol_first"]) if tk_depth is not None else np.nan
            gap = float(tk_depth["depth_gap_share"]) if tk_depth is not None else np.nan
            if not np.isfinite(vol):
                vol = np.nan
            rows.append(dict(gid=gid, et_date=str(v.get("et_date")), ticker=tk,
                             side=run["side"], ab=ab, run_pts=run["pts"],
                             run_n=run["n"], t_end=t_end, y=yv,
                             mid_pre=mid_pre, mid_post=mid_post, mid_rev=mid_rev,
                             reaction=reaction, reversal=reversal,
                             rev_against=-rdir * reversal,
                             vol_first=vol, depth_gap=gap, sport="NBA"))
    # NCAAB candles
    ncaab_emap = {}
    p = NCAAB_FWD / "forward_score_rows.jsonl.gz"
    if p.exists():
        with gzip.open(p, "rt") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                tk = r.get("ticker")
                if tk and r.get("espn_id"):
                    ncaab_emap.setdefault(str(tk.rsplit("-", 1)[0]),
                                          str(r.get("espn_id")))
    ncaab_cand = sorted(glob.glob(str(NCAAB_FWD / "kalshi_hist" / "candles" / "*.json.gz")))
    ncaab_games = {}
    for f in ncaab_cand:
        base = Path(f).name
        tk0 = base[:-8] if base.endswith(".json.gz") else base
        ev = tk0
        ncaab_games.setdefault(ev, []).append((tk0, f))
    n_ncaab_games = 0
    for ev, files in ncaab_games.items():
        gid = ncaab_emap.get(ev)
        if not gid:
            continue
        cands = sorted(glob.glob(str(CBB_RAW / f"summary_{gid}" / "*.gz")))
        if not cands:
            continue
        summary = None
        for cp in cands:
            try:
                summary = _load_json_any(cp)
                if summary and summary.get("plays"):
                    break
            except Exception:
                summary = None
        if not summary:
            continue
        runs, side_map = extract_scoring_runs(summary)
        if not runs:
            continue
        n_ncaab_games += 1
        _hdr = summary.get("header") or {}
        _comps = _hdr.get("competitions") or [{}]
        etd = utc_to_et_date((_comps[0] if _comps else {}).get("date"))
        home_ab = away_ab = ""
        for tid, (sside, ab) in side_map.items():
            if sside in ("home", "homeAway"):
                home_ab = ab
            elif sside in ("away",):
                away_ab = ab
        cand = {home_ab: f"{ev}-{home_ab}", away_ab: f"{ev}-{away_ab}"
                if away_ab else None}
        cand = {k: v for k, v in cand.items() if k and v}
        fmap = {Path(f).name[:-8]: f for _, f in files}
        if ev not in fmap:
            continue
        for run in runs:
            ab = run["ab"] if run["ab"] in cand else None
            if ab is None:
                continue
            tk = cand.get(ab)
            if not tk:
                continue
            y = mres.get(tk)
            if y not in ("yes", "no"):
                continue
            yv = 1.0 if y == "yes" else 0.0
            arrs = load_candle_series(fmap[ev])
            bars = None
            if arrs:
                pick = None
                for key, bs in arrs:
                    if str(key) == tk or str(key).endswith("-" + str(ab)):
                        pick = bs
                        break
                bars = pick if pick is not None else arrs[0][1]
            if not bars:
                continue
            bts, byb, bya = [], [], []
            for b in bars:
                try:
                    if isinstance(b, dict):
                        t = float(b.get("end_period_ts"))
                        yb = float((b.get("yes_bid") or {}).get("close_dollars"))
                        ya = float((b.get("yes_ask") or {}).get("close_dollars"))
                    else:
                        t = float(b[0])
                        yb = float(b[1])
                        ya = float(b[2])
                except Exception:
                    continue
                if not (0.0 < yb <= ya < 1.0):
                    continue
                bts.append(t)
                byb.append(yb)
                bya.append(ya)
            if len(bts) < 5:
                continue
            bts = np.asarray(bts)
            mids = 0.5 * (np.asarray(byb) + np.asarray(bya))
            t_end = run["last_ts"]
            i_pre = np.where(bts <= t_end)[0]
            i_post = np.where(bts >= t_end + 15.0)[0]
            i_rev = np.where(bts >= t_end + 150.0)[0]
            if not len(i_pre) or not len(i_post) or not len(i_rev):
                continue
            pre_i, post_i, rev_i = i_pre[-1], i_post[0], i_rev[0]
            if t_end - bts[pre_i] > 300.0 or bts[post_i] - t_end > 150.0:
                continue
            reaction = mids[post_i] - mids[pre_i]
            reversal = mids[rev_i] - mids[post_i]
            rdir = 1.0 if reaction >= 0 else -1.0
            tk_depth = liq.loc[tk] if tk in liq.index else _evt_liq(liq, tk)
            vol = float(tk_depth["vol_first"]) if tk_depth is not None else np.nan
            gap = float(tk_depth["depth_gap_share"]) if tk_depth is not None else np.nan
            rows.append(dict(gid=str(gid), et_date=etd, ticker=tk, side=run["side"],
                             ab=ab, run_pts=run["pts"], run_n=run["n"], t_end=t_end,
                             y=yv, mid_pre=mids[pre_i], mid_post=mids[post_i],
                             mid_rev=mids[rev_i], reaction=reaction, reversal=reversal,
                             rev_against=-rdir * reversal, vol_first=vol,
                             depth_gap=gap, sport="NCAAB"))
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return dict(error="no live run rows", tests=[], rows=0)
    if df["et_date"].isna().any():
        et_map = {}
        for gid, v in games.items():
            et_map[str(gid)] = str(v.get("et_date"))
        df["et_date"] = df.apply(
            lambda r: r["et_date"] if isinstance(r["et_date"], str) else
            et_map.get(str(r["gid"]), None), axis=1)
    df = df[df["et_date"].notna()].copy()
    df["date"] = df["et_date"].astype(str)
    # regime from pregame liquidity with train-window medians
    vol_ok = df["vol_first"].notna() & df["depth_gap"].notna()
    liquid = ((df["vol_first"] > th["med_vol"]) & (df["depth_gap"] <= th["med_gap"]))
    thin = ((df["vol_first"] <= th["med_vol"]) | (df["depth_gap"] > th["med_gap"]))
    df["regime"] = np.where(~vol_ok, "unknown",
                    np.where(liquid, "liquid",
                             np.where(thin, "thin", "mid")))
    df["brier_post"] = (df["mid_post"] - df["y"]) ** 2
    df["brier_rev"] = (df["mid_rev"] - df["y"]) ** 2
    tests = []
    log(f"live regime by sport: "
        f"{df.groupby(['sport', 'regime'], dropna=False).size().to_dict()}")
    _unk = df[df["regime"] == "unknown"]
    log(f"live unknown sample: n={len(_unk)} sport={_unk['sport'].value_counts().to_dict()} "
        f"tickers={_unk['ticker'].head(6).tolist()}")
    z = df[df["regime"].isin(["thin", "liquid"])].copy()
    log(f"live run rows={len(df):,} thin/liquid={len(z):,} "
        f"NBA_games={n_games_pbp} NCAAB_games={n_ncaab_games} dates={z['date'].nunique()}")

    def _add(id_, vcol, g1, g0, note, claim_gt=True):
        st = boot_group_diff(z[vcol].to_numpy(float), z["regime"].to_numpy(), g1, g0,
                             z["date"].to_numpy(), seed=next_seed())
        pv = (st["p_gt0"] if claim_gt else st["p_lt0"]) or 1.0
        rec = dict(id=id_, part="live", kind="live", family="live_regime", fold="F3",
                   sport="ALL", metric=vcol, group1=g1, group0=g0,
                   n1=st["n1"], n0=st["n0"], n_dates=st["n_clusters"],
                   diff=st["point"], ci_date=st["ci"], p_value=float(pv),
                   status="ok", note=note)
        TESTS.append(rec)
        tests.append(rec)
        return st

    _add("LIVE|reaction_abs|thin_vs_liquid", "reaction", "thin", "liquid",
         "placeholder", claim_gt=True)
    tests.pop()
    TESTS.pop()
    z["abs_reaction"] = z["reaction"].abs()
    z["brier_pre"] = np.nan
    _add("LIVE|abs_reaction|thin_vs_liquid", "abs_reaction", "thin", "liquid",
         "mean |post-run mid move| thin - liquid; positive => thin reacts more",
         claim_gt=True)
    _add("LIVE|rev_against|thin_vs_liquid", "rev_against", "thin", "liquid",
         "reversal against run direction thin - liquid; positive => thin overreacts more",
         claim_gt=True)
    _add("LIVE|brier_post|thin_vs_liquid", "brier_post", "thin", "liquid",
         "brier(post-run mid) thin - liquid; positive => thin live prices less calibrated",
         claim_gt=True)
    _add("LIVE|brier_rev|thin_vs_liquid", "brier_rev", "thin", "liquid",
         "brier(+2.5min mid) thin - liquid")
    # pregame vs live calibration within regimes (needs pregame mid from quote_time_log)
    pre = load_pregame_entry_mids()
    if pre is not None:
        z2 = z.merge(pre, on="ticker", how="inner")
        if len(z2) >= MIN_CELL_N:
            z2["brier_pre"] = (z2["mid_pregame"] - z2["y"]) ** 2
            for reg in ["thin", "liquid"]:
                zz = z2[z2["regime"] == reg]
                if len(zz) < MIN_CELL_N:
                    continue
                st = boot_stat(zz["brier_post"].to_numpy(float) - zz["brier_pre"].to_numpy(float),
                               zz["date"].to_numpy(), seed=next_seed())
                rec = dict(id=f"LIVE|pregame_vs_live|{reg}", part="live", kind="live",
                           family="live_regime", fold="F3", sport="ALL",
                           metric="brier_post_minus_pregame", group=reg, n=int(st["n"]),
                           n_dates=st["n_clusters"], diff=st["point"], ci_date=st["ci"],
                           p_value=float(max(st["p_gt0"] or 1.0, st["p_lt0"] or 1.0)),
                           status="ok",
                           note="positive => live (post-run) prices less calibrated than pregame")
                TESTS.append(rec)
                tests.append(rec)
            st = boot_group_diff(z2["brier_pre"].to_numpy(float), z2["regime"].to_numpy(),
                                 "thin", "liquid", z2["date"].to_numpy(), seed=next_seed())
            rec = dict(id="LIVE|pregame_brier|thin_vs_liquid", part="live", kind="live",
                       family="live_regime", fold="F3", sport="ALL", metric="brier_pregame",
                       n1=st["n1"], n0=st["n0"], n_dates=st["n_clusters"],
                       diff=st["point"], ci_date=st["ci"],
                       p_value=float(st["p_gt0"] or 1.0), status="ok",
                       note="pregame T2_30-style mid brier thin - liquid")
            TESTS.append(rec)
            tests.append(rec)
    return dict(error=None, rows=int(len(df)), rows_tz=int(len(z)),
                n_nba_games=n_games_pbp, n_ncaab_games=n_ncaab_games,
                dates=sorted(z["date"].unique().tolist()),
                n_missing_ticker=n_missing_ticker, thresholds=th, tests=tests,
                by_regime=df["regime"].value_counts().to_dict(),
                by_sport=z["sport"].value_counts().to_dict())


def load_pregame_entry_mids():
    cache = WORK / "pregame_entry_mids.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    try:
        con = duckdb.connect()
        con.execute("PRAGMA threads=4")
        q = f"""
        WITH base AS (
          SELECT ticker, minutes_to_tip AS mt, yes_bid AS yb, yes_ask AS ya,
                 snapshot_ts_utc::timestamptz AS ts
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
          WHERE pregame AND ask_valid AND minutes_to_tip >= 30 AND minutes_to_tip <= 120
            AND yes_bid > 0 AND yes_ask < 1 AND yes_ask > yes_bid
        ), pick AS (
          SELECT *, row_number() OVER (PARTITION BY ticker ORDER BY mt ASC, ts DESC) AS rn
          FROM base
        )
        SELECT ticker, 0.5 * (yb + ya) AS mid_pregame, ya AS ask_pregame
        FROM pick WHERE rn = 1
        """
        df = con.execute(q).fetchdf()
        con.close()
        df.to_parquet(cache, index=False)
        return df
    except Exception as e:
        log(f"pregame entry mids failed: {e}")
        return None


# ======================== feature discovery ========================
def build_box_fd_features():
    log("building box-derived FD3/FD4 features ...")
    b = pd.read_pickle(BOX_PKL)
    b = b[b["season_label"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
    b["pid"] = pd.to_numeric(b["pid"], errors="coerce")
    b["date_et"] = b["date_et"].astype(str)
    for c in ["fgm", "fga", "tpm", "pf", "min"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b.dropna(subset=["pid"]).copy()
    b["pid"] = b["pid"].astype(int)
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = b.groupby("pid", sort=False)
    b["_gm"] = g["fgm"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).sum())
    b["_ga"] = g["fga"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).sum())
    b["_g3"] = g["tpm"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).sum())
    b["_gm20"] = g["fgm"].transform(lambda s: s.shift(1).rolling(20, min_periods=8).sum())
    b["_ga20"] = g["fga"].transform(lambda s: s.shift(1).rolling(20, min_periods=8).sum())
    b["_g320"] = g["tpm"].transform(lambda s: s.shift(1).rolling(20, min_periods=8).sum())
    efg5 = (b["_gm"] + 0.5 * b["_g3"]) / b["_ga"].replace(0, np.nan)
    efg20 = (b["_gm20"] + 0.5 * b["_g320"]) / b["_ga20"].replace(0, np.nan)
    b["efg_luck"] = efg5 - efg20
    # team-game total PF, then opponent prior-5 mean
    tg = (b.groupby(["gid", "date_et", "team"], sort=False)["pf"].sum()
          .rename("team_pf").reset_index())
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tg["_pf5"] = (tg.groupby("team", sort=False)["team_pf"]
                  .transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean()))
    tg = tg.rename(columns={"team": "opp"})
    out = b[["pid", "date_et", "gid", "opp", "efg_luck"]].drop_duplicates(
        ["pid", "date_et", "gid"])
    out = out.merge(tg[["gid", "date_et", "opp", "_pf5"]].rename(
        columns={"_pf5": "opp_pf_prior5"}),
        on=["gid", "date_et", "opp"], how="left")
    fd = out[["pid", "date_et", "gid", "efg_luck", "opp_pf_prior5"]].copy()
    fd.to_parquet(WORK / "fd_box.parquet", index=False)
    return fd


def build_pbp_fd_features():
    log("building PBP-derived FD1/FD2 features (raw 2026-27 summaries) ...")
    cache = WORK / "fd_pbp.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    rows = []
    for path in sorted(glob.glob(RAW_SUMMARY_GLOB)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        hdr = d.get("header") or {}
        comps = hdr.get("competitions") or [{}]
        comp = comps[0] if comps else {}
        gdate_utc = comp.get("date")
        gid = str(hdr.get("id") or "")
        if not gid or not gdate_utc:
            continue
        gdate = utc_to_et_date(gdate_utc)
        if not gdate:
            continue
        subs_early = {}
        att = {}
        for pl in (d.get("plays") or []):
            typ = str((pl.get("type") or {}).get("text") or "")
            parts = pl.get("participants") or []

            def _pid(x):
                if isinstance(x, dict):
                    return str((x.get("athlete") or {}).get("id") or "")
                return ""
            if typ == "Substitution":
                out_p = _pid(parts[1]) if len(parts) > 1 else ""
                clk = parse_clock_secs((pl.get("clock") or {}).get("displayValue"))
                per = (pl.get("period") or {}).get("number")
                if out_p and per == 1 and clk is not None and clk > 300:
                    subs_early[out_p] = 1
            if pl.get("shootingPlay"):
                txt = str(pl.get("text") or "").lower()
                if "free throw" in txt:
                    continue
                sh = _pid(parts[0]) if parts else ""
                if not sh:
                    continue
                a = att.setdefault(sh, [0, 0])
                a[0] += 1
                if "three point" in txt:
                    a[1] += 1
        for pid in set(list(subs_early.keys()) + list(att.keys())):
            n_att, n3 = att.get(pid, [0, 0])
            rows.append(dict(pid=int(pid) if pid.isdigit() else None, gid=gid,
                             date_et=gdate, q1_early_sub=float(subs_early.get(pid, 0)),
                             n_att=n_att, n3=n3))
        for pid, v in att.items():
            if pid and pid.isdigit():
                pass
    df = pd.DataFrame([r for r in rows if r["pid"] is not None])
    if len(df) == 0:
        return pd.DataFrame(columns=["pid", "date_et", "q1_early_sub_prior",
                                     "shot_diet_3par_prior"])
    df = df.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = df.groupby("pid", sort=False)
    df["q1_early_sub_prior"] = (g["q1_early_sub"]
                                .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean()))
    df["_a10"] = g["n_att"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).sum())
    df["_310"] = g["n3"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).sum())
    df["shot_diet_3par_prior"] = df["_310"] / df["_a10"].replace(0, np.nan)
    out = df[["pid", "date_et", "q1_early_sub_prior", "shot_diet_3par_prior"]].copy()
    out = out.drop_duplicates(["pid", "date_et"])
    out.to_parquet(cache, index=False)
    return out


def build_name_pid_map():
    cache = WORK / "name_pid.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    pairs = []
    for path in sorted(glob.glob(RAW_SUMMARY_GLOB)):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        for team in ((d.get("boxscore") or {}).get("players") or []):
            for st in (team.get("statistics") or []):
                for a in (st.get("athletes") or []):
                    ath = a.get("athlete") or {}
                    if ath.get("id") and ath.get("displayName"):
                        pairs.append((ath["displayName"], str(ath["id"])))
    fs = pd.read_parquet(FS_NBA, columns=["player", "pid"])
    for _, r in fs.dropna(subset=["pid"]).drop_duplicates().iterrows():
        pairs.append((r["player"], str(int(r["pid"]))))
    df = pd.DataFrame(pairs, columns=["name", "pid"])
    df["name_n"] = norm_name(df["name"])
    df = df[df["name_n"] != ""]
    df = df.groupby("name_n").agg(pid=("pid", lambda s: s.mode().iloc[0]
                                       if len(s.mode()) else s.iloc[0])).reset_index()
    df.to_parquet(cache, index=False)
    return df


def evaluate_feature_disc(hist_panel, f3_ev):
    log("running feature-discovery walk-forward tests (BH/Holm family feat_disc) ...")
    tests = []
    fd_box = build_box_fd_features()
    fd_box = fd_box[["pid", "date_et", "efg_luck", "opp_pf_prior5"]]
    # hist: FD3/FD4/FD5 on NBA scope
    if len(hist_panel):
        p = hist_panel.copy()
        p["pid"] = pd.to_numeric(p["pid"], errors="coerce")
        p = p.merge(fd_box, on=["pid", "date_et"], how="left")
        for fname, tr_seasons, te_season in [("F1", ["2023-24"], "2024-25"),
                                             ("F2", ["2023-24", "2024-25"], "2025-26")]:
            tr = p[(p["season"].isin(tr_seasons)) & (p["sport"] == "NBA")].copy()
            te = p[(p["season"] == te_season) & (p["sport"] == "NBA")].copy()
            if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
                continue
            ov = set(tr["event_id"]) & set(te["event_id"])
            if ov:
                te = te[~te["event_id"].isin(ov)].copy()
            q33 = float(np.nanquantile(tr["disp_open"].to_numpy(float), 0.33))
            for df_ in (tr, te):
                df_["oc_agree"] = df_["oc_move_e"].to_numpy(float) * (
                    df_["disp_open"].to_numpy(float) <= q33).astype(float)
            markets_all = sorted(set(tr["market"].astype(str)) | set(te["market"].astype(str)))
            off_tr = logit_arr(tr["p_entry"].to_numpy(float))
            off_te = logit_arr(te["p_entry"].to_numpy(float))
            mdl_p = OffsetLogit(C=1.0).fit(hist_design(tr, HIST_CORE, "NBA", markets_all),
                                           tr["y"].to_numpy(float), off_tr)
            p_parent = mdl_p.predict(hist_design(te, HIST_CORE, "NBA", markets_all), off_te)
            for fdname, col in FD_HIST:
                feats = HIST_CORE + [col]
                try:
                    mdl = OffsetLogit(C=1.0).fit(hist_design(tr, feats, "NBA", markets_all),
                                                 tr["y"].to_numpy(float), off_tr)
                    p_te = mdl.predict(hist_design(te, feats, "NBA", markets_all), off_te)
                except Exception as e:
                    log(f"FD {fdname} fit failed: {e}")
                    continue
                rec = model_rec(f"FD|NBA|{fname}|{fdname}", "feat_disc", "hist", fname,
                                "NBA", fdname, tr, te, p_te,
                                {"parent": p_parent,
                                 "close": te["p_close"].to_numpy(float)},
                                extra=dict(feature=col,
                                           nonnull_share=float(np.isfinite(
                                               te[col].to_numpy(float)).mean())))
                TESTS.append(rec)
                tests.append(rec)
    # f3: FD1/FD2/FD3/FD4 on NBA T2_30 OOS
    if len(f3_ev):
        name_pid = build_name_pid_map()
        fd_pbp = build_pbp_fd_features()
        e = f3_ev.copy()
        e["name_n"] = norm_name(e["player"].fillna("")).to_numpy()
        e = e.merge(name_pid, on="name_n", how="left")
        e["pid"] = pd.to_numeric(e["pid"], errors="coerce")
        e = e.merge(fd_box, on=["pid", "date_et"], how="left")
        e = e.merge(fd_pbp, on=["pid", "date_et"], how="left")
        dates = sorted(e["date_et"].astype(str).unique().tolist())
        train_dates, oos_dates = dates[:-5], dates[-5:]
        tr = e[(e["date_et"].isin(train_dates)) & (e["window"] == PRIMARY_WINDOW)
               & (e["sport"] == "NBA")].copy()
        te = e[(e["date_et"].isin(oos_dates)) & (e["window"] == PRIMARY_WINDOW)
               & (e["sport"] == "NBA")].copy()
        if len(tr) >= MIN_TRAIN and len(te) >= MIN_CELL_N:
            off_tr = logit_arr(tr["mid"].to_numpy(float))
            off_te = logit_arr(te["mid"].to_numpy(float))
            m0 = OffsetLogit(C=1.0).fit(f3_design(tr, F3_CORE), tr["y"].to_numpy(float), off_tr)
            p_parent = m0.predict(f3_design(te, F3_CORE), off_te)
            for fdname, col in FD_F3:
                feats = F3_CORE + [col]
                try:
                    m1 = OffsetLogit(C=1.0).fit(f3_design(tr, feats),
                                                tr["y"].to_numpy(float), off_tr)
                    p_te = m1.predict(f3_design(te, feats), off_te)
                except Exception as ex:
                    log(f"F3 FD {fdname} fit failed: {ex}")
                    continue
                rec = model_rec(f"FD|NBA_F3|{fdname}", "feat_disc", "f3", "F3", "NBA",
                                fdname, tr, te, p_te,
                                {"parent": p_parent, "mid": te["mid"].to_numpy(float)},
                                extra=dict(feature=col,
                                           nonnull_share=float(np.isfinite(
                                               te[col].to_numpy(float)).mean())))
                TESTS.append(rec)
                tests.append(rec)
    log(f"feature discovery tests={len(tests)}")
    return tests


# ======================== maker diagnostic ========================
def run_maker_sim():
    log("running maker_fill_simulator diagnostics (diagnostic only) ...")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", cells=[], shadow_dates=[],
                    diagnostic_only=True, maker_claim_allowed=False)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return dict(error=str(e), cells=[], diagnostic_only=True,
                    maker_claim_allowed=False)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["gid"] = sh["gid"].astype(str)
    sh["slate_date"] = sh["slate_date"].astype(str)
    cells_out = []
    for cname, mask in [("ALL", np.ones(len(sh), bool))]:
        sub = sh[mask]
        if len(sub) < MIN_CELL_N:
            continue
        for lim_col, fill_col, ltag in [("L_bid", "fill_bid", "bid"),
                                        ("L_1c", "fill_1c", "bid1c")]:
            try:
                st = ms.cell_stats(sub, lim_col, fill_col, B=B_BOOT, seed=next_seed(),
                                   include_date=True)
            except Exception as e:
                log(f"maker cell failed: {e}")
                continue
            if st is None:
                continue
            pt = st["point"]
            cells_out.append(dict(id=f"MAKER|{cname}|{ltag}", part="maker", kind="maker",
                                  family="maker_diag", n=int(pt.get("n", 0)),
                                  n_fill=int(pt.get("n_fill", 0) or 0),
                                  fill_rate=pt.get("fill_rate"),
                                  y_fill=pt.get("y_fill"),
                                  adverse_vs_all=pt.get("adverse_vs_all"),
                                  roi_fill_ceil=pt.get("roi_fill_ceil"),
                                  status="ok"))
    sdates = sorted(sh["slate_date"].astype(str).unique().tolist())
    return dict(cells=cells_out, shadow_cache_rows=int(len(sh)), shadow_dates=sdates,
                diagnostic_only=bool(len(sdates) < 15), maker_claim_allowed=False,
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask<=L at bid and "
                      "bid+1c; diagnostic only, no maker ROI claim."))


# ======================== multiplicity / gates / report ========================
def apply_multiplicity():
    pidx = [i for i, t in enumerate(TESTS) if isinstance(t.get("p_value"), (int, float))
            and math.isfinite(t.get("p_value"))]
    if pidx:
        pv = np.array([TESTS[i]["p_value"] for i in pidx], float)
        qbh, qholm = bh_adjust(pv), holm_adjust(pv)
        for j, i in enumerate(pidx):
            TESTS[i]["q_bh"] = float(qbh[j])
            TESTS[i]["q_holm"] = float(qholm[j])
    for fam in sorted({str(t.get("family", "")) for t in TESTS}):
        idx = [i for i, t in enumerate(TESTS) if str(t.get("family", "")) == fam
               and isinstance(t.get("p_value"), (int, float))
               and math.isfinite(t.get("p_value"))]
        if idx:
            pv = np.array([TESTS[i]["p_value"] for i in idx], float)
            qb, qh = bh_adjust(pv), holm_adjust(pv)
            for k, i in enumerate(idx):
                TESTS[i]["family_bh_q"] = float(qb[k])
                TESTS[i]["family_holm_q"] = float(qh[k])
    n_fin = sum(1 for t in TESTS if "q_bh" in t)
    log(f"multiplicity applied to {n_fin} finite-p tests of {len(TESTS)} records")
    return n_fin


def evaluate_gates(hist, f3, live, depth_recs, maker, fd_tests):
    byid = {t.get("id"): t for t in TESTS}
    h1_f1 = byid.get("H1|ALL|F1|M_HIST_H1")
    h1_f2 = byid.get("H1|ALL|F2|M_HIST_H1")
    f1_ok = bool(h1_f1 and _beats(h1_f1, "close") and _beats(h1_f1, "parent"))
    f2_ok = bool(h1_f2 and _beats(h1_f2, "close") and _beats(h1_f2, "parent"))
    pred_pass = bool(f1_ok and f2_ok)
    f3_rec = byid.get(f"F3|ALL|{PRIMARY_WINDOW}|M_KAL_H1H2")
    f3_pass = bool(f3_rec and _beats(f3_rec, "mid") and _beats(f3_rec, "ask")
                   and _beats(f3_rec, "parent"))
    n_tickers = int(f3.get("n_tickers_raw") or f3.get("n_tickers_total") or 0)
    n_dates = int(f3.get("n_dates_raw") or f3.get("n_dates_total") or 0)
    coverage_ok = bool(n_dates >= 15 and n_tickers >= 23000)
    roi_meta, roi_ok = [], False
    for rid in ["F3_H1_AGREE_STEAM_T2_30", "F3_H2_CONV_T2_30",
                "F3_MODEL_EDGE_H1H2_T2_30"]:
        r = byid.get(rid)
        if not r or r.get("status") != "ok":
            continue
        ok_ci = all(isinstance(r.get(k), (list, tuple)) and len(r[k]) == 2
                    and isinstance(r[k][0], (int, float)) and r[k][0] > 0
                    for k in ["ci_gid", "ci_date"])
        ok_p = r.get("p_value") is not None and r["p_value"] < 0.05
        ok_q = (r.get("q_bh") is not None and r["q_bh"] <= 0.05
                and r.get("q_holm") is not None and r["q_holm"] <= 0.05)
        ok_n = int(r.get("n") or 0) >= 50
        roi_meta.append(dict(id=rid, roi=r.get("roi"), n=r.get("n"),
                             ci_gid=r.get("ci_gid"), ci_date=r.get("ci_date"),
                             p_value=r.get("p_value"), q_bh=r.get("q_bh"),
                             q_holm=r.get("q_holm"),
                             pass_all=bool(ok_ci and ok_p and ok_q and ok_n)))
        roi_ok = roi_ok or bool(ok_ci and ok_p and ok_q and ok_n)
    guard1 = True
    guard2 = bool(coverage_ok and n_dates >= 15)
    guard3 = not bool(maker.get("maker_claim_allowed"))
    fd_sig = sum(1 for t in fd_tests
                 if isinstance(t.get("family_bh_q"), (int, float))
                 and t["family_bh_q"] <= 0.05)
    gates = dict(
        hist_h1_F1_beats_parent_and_market=f1_ok,
        hist_h1_F2_beats_parent_and_market=f2_ok,
        hist_h1_both_folds_pred_pass=pred_pass,
        f3_h1h2_beats_parent_and_mid_ask=f3_pass,
        f3_coverage_ok=coverage_ok,
        f3_n_tickers=n_tickers, f3_n_dates=n_dates,
        roi_kalshi_executable_pass=roi_ok,
        roi_detail=roi_meta,
        guardrail1_no_synthetic_ask_roi=guard1,
        guardrail2_et_and_full_f3_coverage=guard2,
        guardrail3_no_maker_claim=guard3,
        maker_claim_allowed=False,
        feat_disc_tests=len(fd_tests), feat_disc_bh_sig=fd_sig,
        live_rows=live.get("rows_tz", 0),
        depth_tests=len(depth_recs),
    )
    gates["edge_eligible_all"] = bool(pred_pass and roi_ok and coverage_ok
                                      and guard1 and guard2 and guard3)
    pred_fix = bool((pred_pass or f3_pass)
                    and not gates["edge_eligible_all"])
    if gates["edge_eligible_all"]:
        verdict = "EDGE"
        reason = "All predeclared gates passed."
    elif not coverage_ok:
        verdict = "INCONCLUSIVE"
        reason = (f"F3 coverage gate failed (dates={n_dates}<15 or tickers="
                  f"{n_tickers}<23000); insufficient Dec-2026 coverage.")
    elif pred_fix:
        verdict = "DEPLOYABLE FIX"
        reason = ("Significant OOS predictive improvement (parent + market baselines) "
                  "without a profitable fee-adjusted Kalshi ROI.")
    else:
        verdict = "NO EDGE"
        reason = ("Conditional hypotheses did not improve OOS Brier/log-loss over "
                  "parent and market baselines in both F1 and F2 with the required "
                  "CIs, and/or no fee-adjusted ROI arm cleared CI/BH/Holm/n>=50.")
    return dict(verdict=verdict, reason=reason, gates=gates,
                hist_f1=h1_f1, hist_f2=h1_f2, f3_primary=f3_rec)


def _row_model(t, base):
    return [t.get("id"), t.get("n"), t.get("n_games"), t.get("n_dates"),
            fmt(t.get("brier_model")), fmt(t.get(f"d_brier_{base}")),
            fmt_ci(t.get(f"ci_gid_brier_{base}")), fmt_ci(t.get(f"ci_date_brier_{base}")),
            fmt(t.get(f"d_ll_{base}")), fmt_ci(t.get(f"ci_gid_ll_{base}")),
            fmt(t.get("p_value")), fmt(t.get("q_bh"))]


def _row_any(t, base):
    return [t.get("id"), t.get("n"), t.get("n_games"), t.get("n_dates"),
            fmt(t.get("brier_model")), fmt(t.get("d_brier_" + base)),
            fmt_ci(t.get("ci_gid_brier_" + base)), fmt_ci(t.get("ci_date_brier_" + base)),
            fmt(t.get("d_ll_" + base)), fmt_ci(t.get("ci_gid_ll_" + base)),
            fmt(t.get("p_value")), fmt(t.get("q_bh")), fmt(t.get("q_holm"))]


def _row_roi(t):
    return [t.get("id"), t.get("n"), t.get("n_games"), t.get("n_dates"),
            fmt(t.get("roi")), fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
            fmt(t.get("hit_rate")), fmt(t.get("avg_price")), fmt(t.get("p_value")),
            fmt(t.get("q_bh")), fmt(t.get("q_holm")), t.get("price_is_kalshi")]


def _row_info(t):
    return [t.get("id"), t.get("n"), t.get("n_dates"), fmt(t.get("d_brier")),
            fmt_ci(t.get("ci_date_d_brier")), fmt(t.get("d_ll")),
            fmt_ci(t.get("ci_date_d_ll")), fmt(t.get("diff")), fmt_ci(t.get("ci_date")),
            fmt(t.get("p_value")), fmt(t.get("q_bh"))]


def render_report(info):
    g = info["gates"]["gates"]
    hist = info["hist"]
    f3 = info["f3"]
    live = info.get("live") or {}
    depth = info.get("depth") or []
    maker = info.get("maker") or {}
    fd = info.get("fd") or []
    byid = {t.get("id"): t for t in TESTS}
    lines = []
    lines.append(f"# {STUDY}: Opening, closing and live prices in thin versus liquid markets")
    lines.append("")
    lines.append(f"**Verdict: {info['verdict']}.** {info['reason']}")
    lines.append("")
    lines.append("Research-only audit. No live APIs, no orders, no secrets, no database writes, "
                 "no git commit/push. All study files were written only inside "
                 "`research/freebuff_runs/`.")
    lines.append("")
    lines.append("## 1. Executive summary and promotion gate")
    lines.append("")
    lines.append("- FBQ-719 H1: historical opening-to-closing moves made while many books agree "
                 "(low cross-book dispersion) should be more informative than moves made while "
                 "books disagree; tested on real-vig historical odds in F1/F2 and separately with "
                 "a Kalshi-internal cross-alt-line analogue in F3.")
    lines.append("- FBQ-719 H2: within Kalshi, disagreement across adjacent alternate lines at the "
                 "first quote should predict later convergence of the main line toward the "
                 "ladder-implied level; tested on the Dec-2026 quote_time_log panel.")
    lines.append("- DISC-007 H1: thin markets whose quoted depth repeatedly disappears before tip "
                 "should have larger calibration error than thin markets defined only by low "
                 "volume; tested with train-only thresholds on the F3 OOS window.")
    lines.append("- DISC-007 H2: liquid live markets should overreact less than thin live markets "
                 "to a single scoring run; tested with candle mids around extracted scoring runs, "
                 "with pregame vs live calibration reported separately.")
    lines.append(f"- Final verdict from all predeclared gates: **{info['verdict']}**.")
    lines.append("")
    lines.append("### Predeclared gates")
    lines.append("\n".join([f"- `{k}`: `{v}`" for k, v in g.items()
                            if k != "roi_detail" and not isinstance(v, (dict, list))]))
    lines.append("")
    if g.get("roi_detail"):
        lines.append("Gate detail for the predeclared Kalshi-executable ROI arms:")
        for r in g["roi_detail"]:
            lines.append(f"- `{r['id']}`: ROI={fmt(r['roi'])}, CI gid={fmt_ci(r['ci_gid'])}, "
                         f"CI date={fmt_ci(r['ci_date'])}, p={fmt(r['p_value'])}, "
                         f"q_bh={fmt(r['q_bh'])}, q_holm={fmt(r['q_holm'])}, "
                         f"n={r.get('n')}, pass={r['pass_all']}")
        lines.append("")
    lines.append("## 2. Data, ET alignment, excluded dates and fee convention")
    lines.append("")
    lines.append("- All calendar/date joins convert UTC timestamps to `America/New_York` ET slate "
                 "date before grouping. `2026-11-28` and `2026-11-29` are excluded everywhere.")
    lines.append("- Exact fee convention: taker rate `0.07`; per-contract fee = "
                 "`ceil(7 * p * (1 - p)) / 100` dollars. Every Kalshi ROI arm is post-fee at the "
                 "real ask and requires spread <= 0.03 for execution arms and <= 0.05 for panels.")
    lines.append("- CoS-064 guardrail 1: the banned `fs_parlay_legs.parquet` "
                 "`translated_main_fair` rows were never used (audit count `631,421`, used `0`); "
                 "F1/F2 ROI uses real-vig `consensus_main`/`book_contract` asks, F3 ROI uses real "
                 "Kalshi asks.")
    pi = hist.get("prep_info") or {}
    oi = hist.get("outcome_info") or {}
    lines.append(f"- Historical odds panel audit: `{pi}`.")
    lines.append(f"- Historical real-vig outcomes: rows `{oi.get('rows')}`, by sport "
                 f"`{oi.get('by_sport')}`, by season `{oi.get('by_season')}`, by price source "
                 f"`{oi.get('by_source')}`; `translated_main_fair_used="
                 f"{oi.get('translated_main_fair_used')}`.")
    fold_rows = [(m.get("fold"), m.get("n_train"), m.get("n_test"),
                  m.get("event_id_overlap")) for m in hist.get("folds", [])]
    lines.append("- Historical fold panels (train->test, chronology asserted, zero event_id "
                 f"overlap): `{fold_rows}`.")
    lines.append(f"- F3 coverage: raw quote_time_log+results.jsonl panel tickers "
                 f"`{f3.get('n_tickers_raw')}`, ET dates `{f3.get('n_dates_raw')}`; entry-panel "
                 f"tickers `{f3.get('n_tickers_total')}`, ET dates `{f3.get('n_dates_total')}`, "
                 f"panel rows `{f3.get('panel_rows')}`, OOS rows `{f3.get('oos_rows')}`.")
    lines.append(f"- F3 train dates `{f3.get('train_dates')}`; F3 OOS dates "
                 f"`{f3.get('oos_dates')}` (final five ET dates, no Nov 28-29 fitting).")
    lines.append(f"- F3 coverage by sport: `{f3.get('coverage')}`.")
    lines.append("- Lead-time windows: `T12_6`=[360,720] min, `T6_2`=[120,360], "
                 "`T2_30`=[30,120] (primary), `T30_0`=[0,30]; bid/ask valid and spread <= 0.05.")
    lines.append("")
    lines.append("## 3. Methods")
    lines.append("")
    lines.append("- Historical legs are built per `(sport, ET date, event, market, line, player)`: "
                 "`open` = last pre-tip snapshot (max `mt`), `close` = first pre-tip snapshot "
                 "(min `mt`), `entry` = last snapshot with `mt>60` when present else close.")
    lines.append("- H1 features: `" + ", ".join(H1_FEATS) + "` added to core `" +
                 ", ".join(HIST_CORE) + "`; `oc_agree` is the open->entry consensus move "
                 "zeroed unless open cross-book dispersion is at or below the train-fold q33.")
    lines.append("- Models are `OffsetLogit` (fixed logit offset on the entry/close mid, L2) fit "
                 "only on the training fold; thresholds (q33 dispersion, q60 move, q66 ladder "
                 "residual, q75 depth gap, q25 open volume) are always train-derived.")
    lines.append("- F3 models: `" + ", ".join(F3_CORE) + "` core, plus `" +
                 ", ".join(F3_H1_FEATS) + "` for H1, `" + ", ".join(F3_H2_FEATS) +
                 "` for H2, and `" + ", ".join(F3_DEPTH_FEATS) + "` for the depth regime.")
    lines.append("- H2 uses a leave-one-out linear `mid ~ line` residual per "
                 "`(series,gid,player,ts)` group with >=3 distinct alternate lines; "
                 "`h2_resid_open` is the residual at the first quote, `h2_resid_close` at the last.")
    lines.append("- Live H2/DISC-007: scoring runs are extracted from ESPN summaries "
                 "(consecutive same-side scoring plays within 60s), candle mids are read at "
                 "run end, +15s..+150s, and +150s; pregame liquidity thresholds use the "
                 f"train window (`<= {F3_TRAIN_MAX_ET}`) medians of open volume and depth gap.")
    lines.append("- Feature discovery (t2735u): `" + ", ".join(n for n, _ in FD_HIST + FD_F3) +
                 "` tested walk-forward and BH/Holm-corrected inside the `feat_disc` family.")
    lines.append("- Inference: `B=2000` bootstrap, clustered by game and by ET date; global and "
                 "family BH/Holm across all finite-p tests; no claim without CI + multiplicity "
                 "control.")
    lines.append("")
    lines.append("## 4. Results")
    lines.append("")
    lines.append("### 4.1 Historical F1/F2 open/close H1 models (real-vig, OOS)")
    lines.append("")
    ht = sorted([t for t in TESTS if str(t.get("id", "")).startswith("H1|")],
                key=lambda t: (t.get("fold", ""), t.get("sport", ""), t.get("model", "")))
    if ht:
        base = "parent"
        lines.append(md_table(["id", "n", "games", "dates", "Brier", "dBr parent",
                               "CI gid dBr", "CI date dBr", "dLL parent", "CI gid dLL",
                               "p", "q_bh", "q_holm"],
                              [_row_any(t, base) if t.get("model") != "M_HIST_CORE"
                               else _row_any(t, "close") for t in ht]))
    else:
        lines.append("No historical H1 model rows met minimum n.")
    lines.append("")
    lines.append("### 4.2 Historical H1 information tests (is the move informative?)")
    lines.append("")
    it = [t for t in TESTS if str(t.get("id", "")).startswith("H1INFO")]
    if it:
        lines.append(md_table(["id", "n", "dates", "d brier", "CI date", "d logloss",
                               "CI date ll", "diff", "CI date", "p", "q_bh"],
                              [_row_info(t) for t in it]))
    else:
        lines.append("No H1 information rows met minimum n.")
    lines.append("")
    lines.append("Negative `d` means close beats open (the move carried information); "
                 "for `contrast`, negative means agreed moves (low dispersion) are more "
                 "informative than high-dispersion moves, which is the FBQ-719 H1 claim.")
    lines.append("")
    lines.append("### 4.3 Historical H1 post-fee ROI proxy (real-vig consensus_main ask)")
    lines.append("")
    hroi = [t for t in TESTS if str(t.get("id", "")).startswith("H1_ROI")]
    lines.append(md_table(["id", "n", "games", "dates", "ROI", "CI gid", "CI date", "hit",
                           "avg price", "p", "q_bh", "q_holm", "price_is_kalshi"],
                          [_row_roi(t) for t in hroi]) if hroi else
                 "No historical ROI rows met minimum n.")
    lines.append("")
    lines.append("This arm is a real-vig book-ask proxy with the exact Kalshi fee formula; it is "
                 "**not** Kalshi-executable and is never used for the EDGE gate.")
    lines.append("")
    lines.append("### 4.4 F3 Kalshi OOS models (H1 / H2 / depth)")
    lines.append("")
    ft = sorted([t for t in f3.get("tests", []) if t.get("kind") == "model"
                 and t.get("status") == "ok"],
                key=lambda t: (t.get("sport", ""), t.get("model", "")))
    if ft:
        lines.append(md_table(["id", "n", "games", "dates", "Brier", "dBr mid",
                               "CI gid dBr mid", "CI date dBr mid", "dLL mid", "CI gid dLL mid",
                               "p", "q_bh", "q_holm"],
                              [_row_any(t, "mid") for t in ft]))
        lines.append("")
        lines.append("Same rows vs the executable ask baseline:")
        lines.append(md_table(["id", "n", "games", "dates", "Brier", "dBr ask",
                               "CI gid dBr ask", "CI date dBr ask", "dLL ask", "CI gid dLL ask",
                               "p", "q_bh", "q_holm"],
                              [_row_any(t, "ask") for t in ft]))
    else:
        lines.append("No F3 model rows met minimum n.")
    lines.append("")
    lines.append("### 4.5 F3 H1/H2 mechanism tests and post-fee ROI arms")
    lines.append("")
    mech = [t for t in TESTS if str(t.get("id", "")).startswith("H2|")]
    lines.append(md_table(["id", "n", "dates", "d brier", "CI date", "d logloss",
                           "CI date ll", "diff", "CI date", "p", "q_bh"],
                          [_row_info(t) for t in mech]) if mech else
                 "No H2 convergence rows met minimum n.")
    lines.append("")
    roisok = [t for t in f3.get("roi_arms", []) if t.get("status") == "ok"]
    lines.append(md_table(["id", "n", "games", "dates", "ROI", "CI gid", "CI date", "hit",
                           "avg price", "p", "q_bh", "q_holm", "price_is_kalshi"],
                          [_row_roi(t) for t in roisok]) if roisok else
                 "No F3 ROI arm met minimum n.")
    skipped = [t.get("id") for t in f3.get("roi_arms", []) if t.get("status") != "ok"]
    if skipped:
        lines.append(f"Skipped ROI arms (low n): `{skipped}`.")
    lines.append("")
    lines.append("### 4.6 DISC-007 H1: depth-thin vs volume-thin calibration (F3 OOS)")
    lines.append("")
    if depth:
        lines.append(md_table(["id", "n1", "n0", "dates", "d brier", "CI date", "p", "q_bh"],
                              [[t.get("id"), t.get("n1"), t.get("n0"), t.get("n_dates"),
                                fmt(t.get("d_brier")), fmt_ci(t.get("ci_date")),
                                fmt(t.get("p_value")), fmt(t.get("q_bh"))] for t in depth]))
    else:
        lines.append("No depth-group rows met minimum n or F3 thresholds were unavailable.")
    lines.append("")
    lines.append("Positive `d brier` means the depth-disappearing thin group is worse calibrated "
                 "than the volume-thin group (DISC-007 H1).")
    lines.append("")
    lines.append("### 4.7 DISC-007 H2: live scoring-run reaction, thin vs liquid")
    lines.append("")
    if live.get("error"):
        lines.append(f"Live panel unavailable: `{live.get('error')}`.")
    else:
        lines.append(f"- Live run rows `{live.get('rows')}` (thin/liquid `{live.get('rows_tz')}`), "
                     f"NBA games `{live.get('n_nba_games')}`, NCAAB games "
                     f"`{live.get('n_ncaab_games')}`, ET dates `{len(live.get('dates', []))}`, "
                     f"missing ticker `{live.get('n_missing_ticker')}`; regime counts "
                     f"`{live.get('by_regime')}`; by sport `{live.get('by_sport')}`.")
        lv = [t for t in TESTS if str(t.get("id", "")).startswith("LIVE|")]
        lines.append(md_table(["id", "n", "dates", "d brier", "CI date", "d logloss",
                               "CI date ll", "diff", "CI date", "p", "q_bh"],
                              [_row_info(t) for t in lv]) if lv else
                     "No live rows met minimum n.")
        lines.append("")
        lines.append("Positive `diff` means the thin regime is worse (larger |reaction|, larger "
                     "reversal-against, larger brier). `LIVE|pregame_vs_live|*` compares pregame "
                     "T2_30 mid brier with post-run live mid brier inside each regime.")
    lines.append("")
    lines.append("### 4.8 Feature discovery (t2735u)")
    lines.append("")
    if fd:
        lines.append(md_table(["id", "fold", "n", "games", "dates", "Brier", "dBr parent",
                               "CI gid dBr", "CI date dBr", "dLL parent", "CI gid dLL",
                               "p", "q_bh", "q_holm"],
                              [_row_any(t, "parent") for t in fd]))
        sig = [t.get("id") for t in fd
               if isinstance(t.get("family_bh_q"), (int, float)) and t["family_bh_q"] <= 0.05]
        lines.append("")
        lines.append(f"Feature-discovery BH-significant candidates (family q<=0.05): `{sig}`.")
    else:
        lines.append("No feature-discovery rows met minimum n.")
    lines.append("")
    lines.append("### 4.9 Maker diagnostic (no maker claim)")
    lines.append("")
    lines.append(f"- `maker_claim_allowed=False`; shadow cache rows "
                 f"`{maker.get('shadow_cache_rows')}`, ET dates `{len(maker.get('shadow_dates', []))}`, "
                 f"cells `{len(maker.get('cells', []))}`, error `{maker.get('error')}`.")
    lines.append(f"- Note: {maker.get('note', 'n/a')}")
    lines.append("- No maker-priced ROI is claimed anywhere in this study.")
    lines.append("")
    lines.append("## 5. Interpretation, strongest counterargument and limitations")
    lines.append("")
    lines.append("- Strongest counterargument: cross-alt-line disagreement on Kalshi is not "
                 "cross-book dispersion; any apparent H1/H2 signal could be Kalshi microstructure "
                 "(ladder spacing, wide alt books) rather than informed agreement. The historical "
                 "cross-book H1 test is therefore the primary evidence, and F3 is a "
                 "Kalshi-internal analogue only.")
    lines.append("- The historical H1 ROI arm is a real-vig book-ask proxy with Kalshi fees, not an "
                 "executable Kalshi price; it can never satisfy the EDGE gate by itself.")
    lines.append("- Depth (quoted size disappearing) and volume are correlated; the depth-vs-volume "
                 "contrast is identified only in cells where the two definitions disagree "
                 "(`depth_only` vs `vol_only`), so those cells are the binding sample.")
    lines.append("- Live scoring-run reactions are measured on candle mids, not executable prices, "
                 "and are used only for the calibration/overreaction mechanism test.")
    lines.append("- All OOS tests use global BH and Holm control; nominal p-values without that "
                 "control are not claimed as discoveries.")
    lines.append("")
    lines.append("## 6. Reproducibility and artifacts")
    lines.append("")
    lines.append("Run from repository root:")
    lines.append("")
    lines.append("```bash")
    lines.append(f"python3 research/freebuff_runs/{STEM}.py")
    lines.append(f"python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/{STEM}.md")
    lines.append("```")
    lines.append("")
    lines.append("Artifacts:")
    lines.append(f"- `{STEM}.py` (reproducible study script)")
    lines.append(f"- `{STEM}.json` (machine-readable metrics, gates and audits)")
    lines.append(f"- `{STEM}_preds.csv` (OOS predictions with `p_model,p_market,outcome,date,gid`)")
    lines.append(f"- `{STEM}.md` (this report)")
    lines.append("- `MASTER_FINDINGS.md` (append-only verified summary, written only after the "
                 "verifier exits 0)")
    lines.append("")
    lines.append(f"Runtime {time.time() - T0:.0f}s; multiplicity applied to "
                 f"{info.get('multiplicity_n')} finite-p tests; the verifier is run by "
                 f"`{STEM}.py` after this report is written and must exit 0 before the "
                 f"`MASTER_FINDINGS.md` append.")
    lines.append("")
    return "\n".join(lines)


def _git_tracked(path):
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                       cwd=str(ROOT), capture_output=True, text=True)
    return r.returncode == 0


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def _master_block(info):
    g = info["gates"]["gates"]
    byid = {t.get("id"): t for t in TESTS}
    h1f1 = byid.get("H1|ALL|F1|M_HIST_H1")
    h1f2 = byid.get("H1|ALL|F2|M_HIST_H1")
    f3r = byid.get(f"F3|ALL|{PRIMARY_WINDOW}|M_KAL_H1H2")
    depth = info.get("depth") or []
    live = info.get("live") or {}

    def sq(rec, base="parent"):
        return ("missing" if not rec else
                f"n={rec.get('n')}, dBr={fmt(rec.get('d_brier_' + base))}, "
                f"CIgid={fmt_ci(rec.get('ci_gid_brier_' + base))}, "
                f"CIdate={fmt_ci(rec.get('ci_date_brier_' + base))}, "
                f"dLL={fmt(rec.get('d_ll_' + base))}, q_bh={fmt(rec.get('q_bh'))}")

    rois = [r for r in (info.get("f3") or {}).get("roi_arms", []) if r.get("status") == "ok"]
    rois_txt = "; ".join(
        f"{r['id']} n={r['n']} ROI={fmt(r['roi'])} CIgid={fmt_ci(r['ci_gid'])} "
        f"CIdate={fmt_ci(r['ci_date'])} q_bh={fmt(r.get('q_bh'))}" for r in rois) or "none"
    return "\n".join([
        "<!-- FBQ-760 verified summary -->",
        f"## FBQ-760 verified summary (2026-12-26) — opening/closing/live prices in thin vs liquid markets",
        f"1. **OOS metric:** Historical real-vig H1 F1 {sq(h1f1)}; F2 {sq(h1f2)}. "
        f"F3 M_KAL_H1H2 T2_30 {('missing' if not f3r else 'n=' + str(f3r.get('n')) + ', dBr mid=' + fmt(f3r.get('d_brier_mid')) + ', CIgid=' + fmt_ci(f3r.get('ci_gid_brier_mid')) + ', dBr ask=' + fmt(f3r.get('d_brier_ask')))}; "
        f"Kalshi ROI arms: {rois_txt}.",
        f"2. **95% CI:** `B=2000` game- and ET-date clustered bootstraps; global BH/Holm across "
        f"{info.get('multiplicity_n')} finite-p tests; F3 coverage tickers="
        f"{info.get('f3', {}).get('n_tickers_raw')} dates={info.get('f3', {}).get('n_dates_raw')} "
        f"(gate needs 23,000 / 15); depth-vs-volume rows={len(depth)}; live run rows="
        f"{live.get('rows_tz', 0)}.",
        f"3. **Mechanism:** H1 = open->entry consensus move conditioned on train-fold low "
        "cross-book dispersion (historical) and low Kalshi cross-alt-line dispersion (F3); H2 = "
        "leave-one-out `mid~line` ladder residual at first quote predicting convergence; "
        "DISC-007 = depth-gap-thin vs volume-thin calibration and thin-vs-liquid live scoring-run "
        "reaction. `translated_main_fair` used=0; ET slate dates; Nov 28-29 excluded; exact ceil "
        "taker fees; maker_claim_allowed=False.",
        f"4. **Verdict:** {info['verdict']} — {info['reason']} No bets, no APIs, no secrets, "
        "no DB writes, no git commit/push; no tracked report overwritten.",
        f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv` in "
        f"`research/freebuff_runs/`.",
    ])


def _blind_claims(preds):
    y = pd.to_numeric(preds["outcome"], errors="coerce").to_numpy(float)
    pm = pd.to_numeric(preds["p_model"], errors="coerce").to_numpy(float)
    pk = pd.to_numeric(preds["p_market"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pk)
    y, pm, pk = y[ok], pm[ok], pk[ok]
    bm = float(np.mean((pm - y) ** 2))
    bk = float(np.mean((pk - y) ** 2))
    return dict(n=int(len(y)), brier=bm, brier_market=bk,
                brier_skill_vs_market=float(1.0 - bm / bk) if bk > 0 else None)


def _rel(txt):
    return str(txt or "").replace(str(ROOT) + "/", "").replace(str(HERE) + "/", "")


def _run_frozen_and_blind(preds):
    out = dict(frozen=None, blind=None)
    if not len(preds):
        return out
    try:
        r = subprocess.run(
            ["python3", "research/freebuff_runs/frozen_evaluator.py", "eval",
             "--preds", "research/freebuff_runs/" + OUT_CSV.name,
             "--study-id", "FBQ-760", "--variant-id", "M_KAL_H1H2_T2_30_primary",
             "--family", "f3_h1h2", "--status", "keep"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=300)
        out["frozen"] = dict(rc=int(r.returncode),
                             stdout=_rel(r.stdout)[-2000:],
                             stderr=_rel(r.stderr)[-1000:])
    except Exception as e:
        out["frozen"] = dict(rc=-1, error=str(e))
    try:
        r = subprocess.run(
            ["python3", "research/freebuff_runs/blind_recompute.py",
             "--preds", "research/freebuff_runs/" + OUT_CSV.name,
             "--claimed", "research/freebuff_runs/" + OUT_JSON.name,
             "--claims-path", "blind_claims"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=300)
        out["blind"] = dict(rc=int(r.returncode),
                            stdout=_rel(r.stdout)[-2000:],
                            stderr=_rel(r.stderr)[-1000:])
    except Exception as e:
        out["blind"] = dict(rc=-1, error=str(e))
    return out


def main():
    log("start FBQ-760")
    for out in [OUT_JSON, OUT_MD, OUT_CSV]:
        if _git_tracked(out):
            raise RuntimeError(f"refusing to overwrite tracked artifact: {out}")
        out.parent.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    res_map, res_counts = load_results_map()
    log(f"settled results map n={len(res_map):,} counts={res_counts}")
    book, snap, prep_info = prep_hist(ODDS_Q)
    outcomes, out_info = build_hist_outcomes()
    panel = build_hist_h1_panel(book, snap, outcomes)
    hist = evaluate_hist_h1(panel)
    hist["tests"] = [t for t in TESTS if t.get("part") == "hist"]
    hist["prep_info"] = prep_info
    hist["outcome_info"] = out_info
    log(f"hist tests={len(hist['tests'])}")
    depth = load_f3_depth()
    p_raw = load_f3_panel(res_map)
    ev = build_f3_panel_h12(p_raw, depth) if len(p_raw) else pd.DataFrame()
    if len(ev):
        f3 = evaluate_f3(ev)
    else:
        f3 = dict(error="empty_f3_panel")
    for k, v in [("tests", []), ("roi_arms", []), ("coverage", {}), ("pred_parts", []),
                 ("oos_dates", []), ("thresholds", {}), ("panel_rows", 0),
                 ("oos_rows", 0), ("train_dates", [])]:
        f3.setdefault(k, v)
    f3["n_tickers_raw"] = int(p_raw["ticker"].nunique()) if len(p_raw) else 0
    f3["n_dates_raw"] = int(p_raw["date_et"].nunique()) if len(p_raw) else 0
    depth_recs = (evaluate_depth_groups(ev, f3["oos_dates"], f3["thresholds"])
                  if len(ev) and f3["oos_dates"] and f3["thresholds"] else [])
    live = analyze_live()
    maker = run_maker_sim()
    fd_tests = evaluate_feature_disc(panel, ev) if len(ev) else []
    mult_n = apply_multiplicity()
    gates = evaluate_gates(hist, f3, live, depth_recs, maker, fd_tests)
    parts = list(hist.get("pred_parts") or []) + list(f3.get("pred_parts") or [])
    cols = ["part", "fold", "sport", "season", "date", "gid", "ticker", "series",
            "window", "model", "market", "line", "p_model", "p_market", "p_mid",
            "p_close", "outcome", "yes_ask", "no_ask", "spread", "split"]
    all_preds = (pd.concat(parts, ignore_index=True) if parts else
                 pd.DataFrame(columns=cols))
    for c in cols:
        if c not in all_preds.columns:
            all_preds[c] = np.nan
    all_preds = all_preds[cols]
    if len(all_preds):
        all_preds["gid"] = all_preds["gid"].astype(str)
        all_preds["date"] = all_preds["date"].astype(str)
        all_preds["split"] = "OOS"
    info = dict(
        study=STUDY, title="FBQ-760 opening, closing and live prices in thin vs liquid markets",
        verdict=gates["verdict"], reason=gates["reason"], gates=gates,
        hist=hist, f3=f3, live=live, depth=depth_recs, maker=maker, fd=fd_tests,
        multiplicity_n=mult_n,
        ts_utc=pd.Timestamp.now(tz="UTC").isoformat(), results_counts=res_counts,
        audit=dict(banned_translated_main_fair_rows=631421,
                   translated_main_fair_used=0,
                   no_git_commit_push=True, no_sqlite_writes=True,
                   no_live_apis_or_secrets=True, maker_claim_allowed=False,
                   excluded_dates_et=NOV_EXCL, exact_taker_fee_rate=TAKER,
                   spread_max=SPREAD_MAX, B_BOOT=B_BOOT,
                   primary_window=PRIMARY_WINDOW,
                   f3_train_max_et=F3_TRAIN_MAX_ET,
                   et_slate_date_joins=True),
        preds=dict(rows=int(len(all_preds)),
                   by_part=(all_preds["part"].value_counts().to_dict()
                            if len(all_preds) else {}),
                   required_columns_present=all(c in all_preds.columns for c in
                                               ["p_model", "p_market", "outcome",
                                                "date", "gid"]),
                   csv=str(OUT_CSV.name)))
    all_preds.to_csv(OUT_CSV, index=False, na_rep="")
    info["blind_claims"] = _blind_claims(all_preds) if len(all_preds) else {}
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    fb = _run_frozen_and_blind(all_preds)
    info["frozen"] = fb["frozen"]
    info["blind"] = fb["blind"]
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    md = render_report(info)
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"artifacts written: preds={len(all_preds):,} rows; tests={len(TESTS)}; "
        f"verdict={info['verdict']}")
    vr = subprocess.run(["python3", str(HERE / "verify_study_evidence.py"), str(OUT_MD)],
                        cwd=str(ROOT), capture_output=True, text=True)
    ver = dict(rc=int(vr.returncode), stdout=(vr.stdout or "")[-3000:],
               stderr=(vr.stderr or "")[-1000:],
               cmd=f"python3 research/freebuff_runs/verify_study_evidence.py "
                   f"research/freebuff_runs/{STEM}.md")
    info["verification"] = ver
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    if vr.returncode != 0:
        log(f"verify_study_evidence FAILED rc={vr.returncode}: "
            f"{(vr.stdout + vr.stderr)[-2000:]}")
        raise SystemExit(2)
    log("verify_study_evidence passed")
    master_text = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    appended = False
    if STUDY not in master_text:
        block = _master_block(info)
        with open(MASTER, "a", encoding="utf-8") as fh:
            if master_text and not master_text.endswith("\n"):
                fh.write("\n")
            fh.write("\n" + block + "\n")
        appended = True
        log("appended verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-760; no append")
    info["master_appended"] = appended
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    log(f"DONE elapsed={time.time() - T0:.1f}s verdict={info['verdict']}")


if __name__ == "__main__":
    main()
