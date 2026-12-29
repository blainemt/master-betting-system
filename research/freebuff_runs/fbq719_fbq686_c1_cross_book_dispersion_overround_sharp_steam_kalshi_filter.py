#!/usr/bin/env python3
"""FBQ-719 / FBQ-686 Child #1: cross-book dispersion, overround and sharp-steam
filter for entry into tight Kalshi quote-to-close lag windows.

Research only. Local parquet/DuckDB reads; no live APIs/orders, no SQLite
writes, no secrets, no git commit/push. F1/F2 use real-vig consensus_main or
real book_contract quotes; F3 uses real Dec-2026 Kalshi asks. The banned
fs_parlay_legs translated_main_fair rows are audited and never used.
"""
import importlib.util
import json
import math
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-719"
STEM = "fbq719_fbq686_c1_cross_book_dispersion_overround_sharp_steam_kalshi_filter"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
OUT_CSV = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SLQ037 = HERE / "slq037_pools.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NFL = HERE / "fs_nfl_contracts_features.parquet"
FS_NHL = HERE / "fs_nhl_contracts_features.parquet"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
CBB_CLOSE = ROOT / "data/cbb/closing_all_books.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
WORK = HERE / "_fbq719_work"

SEED = 7192026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_TRAIN = 50
NOV_EXCL = ["2026-11-28", "2026-11-29"]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
NBA_MKT = {"ast": "player_assists", "pts": "player_points",
           "reb": "player_rebounds", "tpm": "player_threes"}
SERIES_MARKET = {
    "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm",
    "KXNHLPTS": "player_points",
    "KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread", "KXNCAAMBGAME": "moneyline",
    "KXNFLGAME": "moneyline", "KXNFLSPREAD": "spread", "KXNFLTOTAL": "total",
    "KXNBAGAME": "moneyline", "KXNBASPREAD": "spread", "KXNBATOTAL": "total",
    "KXNHLGAME": "moneyline", "KXNHLSPREAD": "spread", "KXNHLTOTAL": "total",
}
WINDOWS = [("T12_6", 360.0, 720.0, 540.0), ("T6_2", 120.0, 360.0, 240.0),
           ("T2_30", 30.0, 120.0, 75.0), ("T30_0", 0.0, 30.0, 15.0)]
WINDOW_NAMES = [w[0] for w in WINDOWS]
PRIMARY_WINDOW = "T2_30"

HIST_CORE = ["logit_entry", "disp_std", "disp_iqr", "ovr", "ovr_std", "ss_gap",
             "abs_ss_gap", "has_prev", "cons_move_prev", "sharp_move_prev",
             "soft_move_prev", "has_soft", "log_n_books", "log_mt", "abs_d50",
             "disp_x_absd50", "ssgap_x_absd50"]
HIST_CRE = HIST_CORE + ["xline_p_std", "ss_ovr_gap", "steam_recent"]
HIST_CV = [("H_CV1_XLINE", "xline_p_std"), ("H_CV2_OVRGAP", "ss_ovr_gap"),
           ("H_CV3_STEAMREC", "steam_recent")]
F3_CORE = ["spread", "log_mt", "abs_d50", "overround", "kal_steam", "kal_move_open",
           "has_prev_snap", "has_model", "model_resid", "has_xline", "log_n_snap"]
F3_CRE = F3_CORE + ["xline_mid_std", "overround_excess", "steam_recent"]
F3_CV = [("M_KAL_CV1_XLINE", "xline_mid_std"),
         ("M_KAL_CV2_OVRGAP", "overround_excess"),
         ("M_KAL_CV3_STEAMREC", "steam_recent")]
NCAAB_FEATS = ["logit_close", "log_n_books", "p_std", "p_iqr", "ovr_med", "ovr_std",
               "abs_d50", "line_abs10", "neutral", "tempo10", "min_games_log",
               "home_games_log", "away_games_log", "cont_diff", "home_conf", "away_conf"]
TESTS = []
_SEED_CTR = [0]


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


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    d_br = (pm - y) ** 2 - (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_ll = ll_m - ll_k
    out = {"n": int(len(y)), "hit_rate": float(np.mean(y)),
           "brier_model": float(np.mean((pm - y) ** 2)),
           "brier_market": float(np.mean((pk - y) ** 2)),
           "d_brier": float(np.mean(d_br)),
           "logloss_model": float(np.mean(ll_m)),
           "logloss_market": float(np.mean(ll_k)),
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


class OffsetLogit:
    """L2 logistic regression with fixed offset and free intercept."""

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

        res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.b, self.w = float(res.x[0]), np.asarray(res.x[1:], float)
        return self

    def predict(self, X, offset):
        Xs = self._prep_pred(X)
        off = np.clip(np.asarray(offset, float), -6, 6)
        z = off + self.b + (Xs @ self.w if Xs.shape[1] else 0.0)
        return np.clip(sigmoid(z), 1e-4, 1 - 1e-4)


def norm_name(s):
    s = pd.Series(s).astype(str).str.lower().str.strip()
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


def load_results_map():
    res, counts = {}, {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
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


def load_f3_panel(res_map):
    log("loading F3 quote_time_log ticker-snapshot panel (DuckDB) ...")
    WORK.mkdir(parents=True, exist_ok=True)
    cache = WORK / "f3_raw_cache.parquet"
    if cache.exists():
        log(f"using intermediate cache {cache.name}")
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
        f"ET dates={df['date_et'].nunique()} settled_tickers={df.loc[df['settled'],'ticker'].nunique():,}")
    return df

# ==== PART2: historical real-vig data ====
def prep_hist(oh_path):
    log("preparing historical real-vig odds snapshots ...")
    cols = ["sport_s", "season", "slate_date", "event_id", "market", "line",
            "player_l", "st", "book", "over_price", "under_price", "age_h"]
    oh = pd.read_parquet(oh_path, columns=cols)
    raw_n = len(oh)
    oh["sport_s"] = oh["sport_s"].astype(str)
    oh["season"] = oh["season"].astype(str)
    oh["date_et"] = oh["slate_date"].astype(str)
    oh["event_id"] = oh["event_id"].astype(str)
    oh["market"] = oh["market"].astype(str)
    oh["book"] = oh["book"].astype(str)
    oh["player_l"] = oh["player_l"].astype(str)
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
    x["line_range"] = x["lmax"] - x["lmin"]
    snap = snap.merge(x[xkey + ["xline_n", "line_std", "xline_p_std", "line_range"]],
                      on=xkey, how="left", validate="many_to_one")
    info = dict(raw_rows=int(raw_n), used_book_rows=int(len(book)),
                snapshot_rows=int(len(snap)),
                seasons={str(k): int(v) for k, v in snap["season"].value_counts().sort_index().items()},
                sports={str(k): int(v) for k, v in snap["sport_s"].value_counts().items()},
                excluded_nov28_29=True, et_slate_date_joins=True,
                source="gh018_work/odds_quotes.parquet")
    log(f"historical prep: book_rows={len(book):,} snapshots={len(snap):,} "
        f"seasons={info['seasons']} sports={info['sports']}")
    return book, snap, info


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
        f = pd.read_parquet(path, columns=["event_id", "gid", "market", "player", "line", dcol]).copy()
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
        j = s.merge(f[["date_et", "market_oh", "player_l", "line", "event_id", "gid_map"]],
                    on=["date_et", "market_oh", "player_l", "line"], how="left")
        matched = int(j["event_id"].notna().sum())
        log(f"  outcome map {sport}: slq={len(s):,} mapped={matched:,} "
            f"unmapped={len(s)-matched:,} sources={s['price_source'].value_counts().to_dict()}")
        j = j[j["event_id"].notna()].copy()
        j["gid"] = j["gid_map"].astype(str)
        j["sport"] = sport
        j["market"] = j["market_oh"]
        parts.append(j[["sport", "season", "date_et", "event_id", "gid", "market",
                        "player_l", "line", "hit", "ask", "fair", "price_source"]])
    out = pd.concat(parts, ignore_index=True)
    d = int(out.duplicated(["sport", "date_et", "event_id", "market", "player_l", "line"]).sum())
    if d:
        log(f"  duplicate outcome keys={d}; keeping first")
        out = out.drop_duplicates(["sport", "date_et", "event_id", "market", "player_l", "line"])
    out["y"] = out["hit"].astype(float)
    info = dict(rows=int(len(out)),
                by_sport={str(k): int(v) for k, v in out["sport"].value_counts().items()},
                by_season={str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
                by_source={str(k): int(v) for k, v in out["price_source"].value_counts().items()},
                banned_translated_main_fair_used=0)
    log(f"historical outcomes rows={len(out):,} by_sport={info['by_sport']}")
    return out, info


def book_roles(book, train_seasons):
    z = book[book["season"].isin(train_seasons)]
    med = z.groupby("book")["ovr"].median().sort_values()
    return med.index[:2].tolist(), {str(k): round(float(v), 5) for k, v in med.items()}


def build_hist_fold(base_snap, book, outcomes, sharp_books, fold, train_seasons, test_season):
    s = base_snap.copy()
    b = book[["sid", "book", "p", "ovr"]].copy()
    b["is_sharp"] = b["book"].isin(sharp_books)
    sh = b[b["is_sharp"]].groupby("sid").agg(sharp_p=("p", "median"),
                                             sharp_ovr=("ovr", "median"))
    so = b[~b["is_sharp"]].groupby("sid").agg(soft_p=("p", "median"),
                                              soft_ovr=("ovr", "median"))
    s = s.merge(sh, on="sid", how="left").merge(so, on="sid", how="left")
    s["has_sharp"] = s["sharp_p"].notna().astype(int)
    s["has_soft"] = s["soft_p"].notna().astype(int)
    for c in ["sharp_p", "soft_p"]:
        s[c] = s[c].fillna(s["p_cons"])
    s["sharp_ovr"] = s["sharp_ovr"].fillna(s["ovr_med"])
    s["soft_ovr"] = s["soft_ovr"].fillna(s["ovr_med"])
    s["ss_gap"] = s["sharp_p"] - s["soft_p"]
    s["ss_ovr_gap"] = s["soft_ovr"] - s["sharp_ovr"]
    leg = ["sport_s", "date_et", "event_id", "market", "line", "player_l"]
    s = s.sort_values(leg + ["st"], kind="mergesort").reset_index(drop=True)
    g = s.groupby(leg, sort=False)
    for c in ["p_cons", "sharp_p", "soft_p", "ovr_med", "ss_gap", "ss_ovr_gap", "mt"]:
        s["prev_" + c] = g[c].shift(1)
    prev_st = g["st"].shift(1)
    s["has_prev"] = s["prev_p_cons"].notna().astype(int)
    s["cons_move_prev"] = (s["p_cons"] - s["prev_p_cons"]).fillna(0.0)
    s["sharp_move_prev"] = (s["sharp_p"] - s["prev_sharp_p"]).fillna(0.0)
    s["soft_move_prev"] = (s["soft_p"] - s["prev_soft_p"]).fillna(0.0)
    s["dt_prev_min"] = ((s["st"] - prev_st).dt.total_seconds() / 60.0).fillna(0.0).clip(0, 2880)
    s["steam_recent"] = s["sharp_move_prev"] * np.exp(-s["dt_prev_min"] / 60.0)
    c = s.sort_values(leg + ["mt"], kind="mergesort").drop_duplicates(leg, keep="first")
    e_early = (s[s["mt"] > 60.0].sort_values(leg + ["mt"], kind="mergesort")
               .drop_duplicates(leg, keep="first"))
    E = pd.concat([e_early, c], ignore_index=True).drop_duplicates(leg, keep="first")
    ecols = ["p_cons", "p_std", "p_iqr", "p_range", "n_books", "ovr_mean", "ovr_med",
             "ovr_std", "sharp_p", "soft_p", "sharp_ovr", "soft_ovr", "has_sharp",
             "has_soft", "ss_gap", "ss_ovr_gap", "has_prev", "cons_move_prev",
             "sharp_move_prev", "soft_move_prev", "dt_prev_min", "steam_recent",
             "line_std", "xline_p_std", "xline_n", "line_range", "mt", "st", "sid"]
    ccols = ["p_cons", "p_std", "n_books", "ovr_med", "mt", "st"]
    E2 = E[leg + ecols].copy()
    E2.columns = leg + [x + "_e" for x in ecols]
    C2 = c[leg + ccols].copy()
    C2.columns = leg + [x + "_c" for x in ccols]
    j = E2.merge(C2, on=leg, how="inner", validate="one_to_one")
    j["true_lag"] = (j["st_e"] < j["st_c"]).astype(int)
    out2 = outcomes[["sport", "date_et", "event_id", "gid", "market", "player_l",
                     "line", "y", "ask", "fair", "price_source"]].copy()
    j = j.merge(out2, left_on=["sport_s", "date_et", "event_id", "market", "line", "player_l"],
                right_on=["sport", "date_et", "event_id", "market", "line", "player_l"],
                how="inner", validate="many_to_one")
    j["p_entry"] = j["p_cons_e"]
    j["p_close"] = j["p_cons_c"]
    e_p = np.clip(j["p_entry"].to_numpy(float), 1e-4, 1 - 1e-4)
    j["logit_entry"] = logit_arr(e_p)
    j["disp_std"] = j["p_std_e"].fillna(0.0).clip(lower=0.0)
    j["disp_iqr"] = j["p_iqr_e"].fillna(0.0).clip(lower=0.0)
    j["ovr"] = j["ovr_med_e"].fillna(0.0)
    j["ovr_std"] = j["ovr_std_e"].fillna(0.0)
    j["ss_gap"] = j["ss_gap_e"].fillna(0.0)
    j["abs_ss_gap"] = np.abs(j["ss_gap"].to_numpy(float))
    j["ss_ovr_gap"] = j["ss_ovr_gap_e"].fillna(0.0)
    j["has_soft"] = j["has_soft_e"].fillna(0).astype(float)
    j["has_sharp"] = j["has_sharp_e"].fillna(0).astype(float)
    j["has_prev"] = j["has_prev_e"].fillna(0).astype(float)
    for c in ["cons_move_prev", "sharp_move_prev", "soft_move_prev"]:
        j[c] = j[c + "_e"].fillna(0.0)
    j["log_n_books"] = np.log1p(j["n_books_e"].fillna(0.0))
    j["log_mt"] = np.log1p(np.clip(j["mt_e"].to_numpy(float), 0, None)) / 10.0
    j["abs_d50"] = np.abs(e_p - 0.5)
    j["disp_x_absd50"] = j["disp_std"] * j["abs_d50"]
    j["ssgap_x_absd50"] = j["abs_ss_gap"] * j["abs_d50"]
    j["xline_p_std"] = j["xline_p_std_e"].fillna(0.0)
    j["steam_recent"] = j["steam_recent_e"].fillna(0.0)
    j = j[np.isfinite(j["p_entry"]) & np.isfinite(j["p_close"])
          & j["y"].isin([0.0, 1.0])].copy()
    j["season"] = np.where(j["date_et"] < "2024-07-01", "2023-24",
                    np.where(j["date_et"] < "2025-07-01", "2024-25", "2025-26"))
    tr = j[j["season"].isin(train_seasons)].copy()
    te = j[j["season"] == test_season].copy()
    if len(tr) and len(te):
        assert tr["date_et"].max() < te["date_et"].min(), f"{fold} chronology violation"
    ov = set(tr["event_id"]) & set(te["event_id"])
    if ov:
        te = te[~te["event_id"].isin(ov)].copy()
    meta = dict(fold=fold, train_seasons=list(train_seasons), test_season=test_season,
                sharp_books=list(sharp_books), n_train=int(len(tr)), n_test=int(len(te)),
                train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                test_min_date=str(te["date_et"].min()) if len(te) else None,
                event_id_overlap=int(len(ov)),
                true_lag_share=float(j["true_lag"].mean()) if len(j) else None,
                n_rows=int(len(j)),
                by_sport={str(k): int(v) for k, v in j["sport"].value_counts().items()})
    return tr, te, meta

def hist_design(z, feats, scope, markets):
    cols = [pd.to_numeric(z[f], errors="coerce").to_numpy(float) for f in feats]
    if scope == "ALL":
        for spi in ["NBA", "NFL", "NHL"]:
            cols.append((z["sport"].astype(str) == spi).to_numpy(float))
        for mki in markets:
            cols.append((z["market"].astype(str) == mki).to_numpy(float))
    return np.column_stack(cols) if cols else np.zeros((len(z), 0))


def hist_metrics_rec(label, mname, scope, fold, trs, tes, p_te, extra=None):
    r = boot_two_metrics(tes["y"].to_numpy(float), p_te, tes["p_close"].to_numpy(float),
                         tes["gid"].astype(str).to_numpy(), tes["date_et"].astype(str).to_numpy(),
                         seed=next_seed(), B=B_BOOT)
    pv = max([r["p_cons"]["d_brier"] or 1.0, r["p_cons"]["d_ll"] or 1.0])
    rec = dict(id=label, part="hist", kind="model", family="hist_model", fold=fold,
               sport=scope, model=mname, n=int(len(tes)), n_train=int(len(trs)),
               n_games=int(tes["gid"].nunique()), n_dates=int(tes["date_et"].nunique()),
               brier_model=r["brier_model"], brier_close=r["brier_market"],
               ll_model=r["logloss_model"], ll_close=r["logloss_market"],
               d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
               ci_gid_brier=r["ci_gid"]["d_brier"], ci_date_brier=r["ci_date"]["d_brier"],
               ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
               p_value=float(pv), status="ok")
    if extra:
        rec.update(extra)
    return rec


def evaluate_hist(book, base_snap, outcomes):
    log("running historical F1/F2 chronological folds vs B1_market_close ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    metas, role_info, pred_parts = [], {}, []
    for fname, tr_seasons, te_season in folds:
        sharp, ranking = book_roles(book, tr_seasons)
        role_info[fname] = dict(train_seasons=tr_seasons, sharp_books=sharp,
                                book_median_overround=ranking)
        log(f"{fname} sharp books={sharp}")
        tr, te, meta = build_hist_fold(base_snap, book, outcomes, sharp, fname, tr_seasons, te_season)
        meta["book_roles"] = role_info[fname]
        metas.append(meta)
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            log(f"{fname}: insufficient n_train={len(tr)} n_test={len(te)}")
            continue
        markets_all = sorted(set(tr["market"].astype(str)) | set(te["market"].astype(str)))
        for scope in ["ALL", "NBA", "NFL", "NHL"]:
            trs = tr if scope == "ALL" else tr[tr["sport"] == scope]
            tes = te if scope == "ALL" else te[te["sport"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                log(f"{fname} {scope}: skipped n_train={len(trs)} n_test={len(tes)}")
                continue
            off_tr = logit_arr(trs["p_entry"].to_numpy(float))
            off_te = logit_arr(tes["p_entry"].to_numpy(float))
            p_cre = None
            for mname, feats in [("M_HIST_CORE", HIST_CORE), ("M_HIST_CRE", HIST_CRE)]:
                mdl = OffsetLogit(C=1.0).fit(hist_design(trs, feats, scope, markets_all),
                                             trs["y"].to_numpy(float), off_tr)
                p_te = mdl.predict(hist_design(tes, feats, scope, markets_all), off_te)
                rec = hist_metrics_rec(f"HIST|{scope}|{fname}|{mname}", mname, scope, fname,
                                       trs, tes, p_te)
                TESTS.append(rec)
                if mname == "M_HIST_CRE":
                    p_cre = p_te
                    if scope == "ALL":
                        pred_parts.append(pd.DataFrame({
                            "part": "hist", "fold": fname,
                            "sport": tes["sport"].astype(str).to_numpy(),
                            "season": tes["season"].astype(str).to_numpy(),
                            "date": tes["date_et"].astype(str).to_numpy(),
                            "gid": tes["gid"].astype(str).to_numpy(),
                            "ticker": "", "series": "", "window": "hist_entry_to_close",
                            "model": mname, "market": tes["market"].astype(str).to_numpy(),
                            "line": tes["line"].to_numpy(float),
                            "p_model": np.asarray(p_te, float),
                            "p_market": tes["p_close"].to_numpy(float),
                            "p_mid": tes["p_entry"].to_numpy(float),
                            "p_close": tes["p_close"].to_numpy(float),
                            "outcome": tes["y"].to_numpy(float),
                            "yes_ask": tes["ask"].to_numpy(float),
                            "no_ask": np.nan, "spread": np.nan, "split": "OOS"}))
            # creative individual variables
            if scope in ("ALL", "NBA"):
                for cvname, feat in HIST_CV:
                    fcv = HIST_CORE + [feat]
                    mdl = OffsetLogit(C=1.0).fit(hist_design(trs, fcv, scope, markets_all),
                                                 trs["y"].to_numpy(float), off_tr)
                    p_cv = mdl.predict(hist_design(tes, fcv, scope, markets_all), off_te)
                    r = boot_two_metrics(tes["y"].to_numpy(float), p_cv,
                                         tes["p_close"].to_numpy(float),
                                         tes["gid"].astype(str).to_numpy(),
                                         tes["date_et"].astype(str).to_numpy(),
                                         seed=next_seed(), B=B_BOOT)
                    pv = max([r["p_cons"]["d_brier"] or 1.0, r["p_cons"]["d_ll"] or 1.0])
                    rec = dict(id=f"HCRE|{scope}|{fname}|{cvname}", part="hist", kind="model",
                               family="creative_hist", fold=fname, sport=scope, model=cvname,
                               feature=feat, n=int(len(tes)), n_train=int(len(trs)),
                               n_games=int(tes["gid"].nunique()),
                               n_dates=int(tes["date_et"].nunique()),
                               brier_model=r["brier_model"], brier_close=r["brier_market"],
                               ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                               d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
                               ci_gid_brier=r["ci_gid"]["d_brier"],
                               ci_date_brier=r["ci_date"]["d_brier"],
                               ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                               p_value=float(pv), status="ok")
                    TESTS.append(rec)
            # high-dispersion + sharp-soft-gap filtered model, train-derived thresholds
            tr_fit = trs[trs["has_soft"] >= 1] if (trs["has_soft"] >= 1).sum() >= MIN_TRAIN else trs
            th_disp = float(np.nanquantile(tr_fit["disp_std"].to_numpy(float), 0.70))
            th_gap = float(np.nanquantile(tr_fit["abs_ss_gap"].to_numpy(float), 0.70))
            mtr = ((trs["disp_std"].to_numpy(float) >= th_disp)
                   & (trs["abs_ss_gap"].to_numpy(float) >= th_gap)
                   & (trs["has_soft"].to_numpy(float) >= 1))
            mte = ((tes["disp_std"].to_numpy(float) >= th_disp)
                   & (tes["abs_ss_gap"].to_numpy(float) >= th_gap)
                   & (tes["has_soft"].to_numpy(float) >= 1))
            if mtr.sum() >= MIN_TRAIN and mte.sum() >= MIN_CELL_N:
                trf, tef = trs.loc[mtr].copy(), tes.loc[mte].copy()
                offtr = logit_arr(trf["p_entry"].to_numpy(float))
                offt = logit_arr(tef["p_entry"].to_numpy(float))
                mdl = OffsetLogit(C=1.0).fit(hist_design(trf, HIST_CRE, scope, markets_all),
                                             trf["y"].to_numpy(float), offtr)
                pf = mdl.predict(hist_design(tef, HIST_CRE, scope, markets_all), offt)
                rec = hist_metrics_rec(
                    f"HIST|{scope}|{fname}|M_HIST_FILTER", "M_HIST_FILTER", scope, fname,
                    trf, tef, pf,
                    extra=dict(n_filter_train=int(mtr.sum()), n_filter_test=int(mte.sum()),
                               th_disp=th_disp, th_gap=th_gap,
                               filter="train_q70(disp_std) & q70(abs_ss_gap) & has_soft"))
                TESTS.append(rec)
            else:
                log(f"{fname} {scope} M_HIST_FILTER skipped ntrf={int(mtr.sum())} ntef={int(mte.sum())}")
            # historical descriptive post-fee ROI proxy (not Kalshi executable)
            if scope in ("ALL", "NBA") and p_cre is not None:
                ask = tes["ask"].to_numpy(float)
                yv = tes["y"].to_numpy(float)
                valid = np.isfinite(ask) & (ask > 0) & (ask < 1)
                fee = np.where(valid, taker_fee(np.where(valid, ask, 0.5)), np.nan)
                keep = valid & np.isfinite(fee) & (p_cre - ask - fee > 0)
                if keep.sum() >= MIN_CELL_N:
                    price = ask[keep]
                    profit = yv[keep] - price - fee[keep]
                    cost = price + fee[keep]
                    rr = boot_roi(profit, cost, tes["gid"].astype(str).to_numpy()[keep],
                                  tes["date_et"].astype(str).to_numpy()[keep],
                                  seed=next_seed(), B=B_BOOT)
                    rec = dict(id=f"HIST_ROI_PROXY|{scope}|{fname}", part="hist", kind="roi",
                               family="hist_roi_proxy", fold=fname, sport=scope,
                               model="M_HIST_CRE", arm="YES_ONLY_EDGE>0",
                               price_is_kalshi=False, proxy=True, n=int(keep.sum()),
                               n_games=int(tes.loc[keep, "gid"].nunique()),
                               n_dates=int(tes.loc[keep, "date_et"].nunique()),
                               roi=rr["roi"], hit_rate=float(yv[keep].mean()),
                               avg_price=float(price.mean()), ci_gid=rr["ci_gid"],
                               ci_date=rr["ci_date"], p_value=rr["p_le0_cons"], status="ok",
                               note="descriptive proxy consensus_main/book_contract ask + exact Kalshi ceil fee; never used for EDGE")
                    TESTS.append(rec)
    return dict(folds=metas, book_roles=role_info, pred_parts=pred_parts)


# ==== PART4 ====
def build_ncaab_wf():
    log("building NCAAB multi-season chronological expanding WF ...")
    cb = pd.read_parquet(CBB_CLOSE, columns=[
        "game_id", "season", "book", "home_spread", "away_spread", "home_spread_odds",
        "away_spread_odds", "home_ml", "away_ml", "total", "over_odds", "under_odds"])
    fs = pd.read_parquet(FS_NCAAB, columns=[
        "game_id", "season", "date", "home_score", "away_score", "neutral",
        "predicted_tempo", "min_games", "home_games", "away_games", "home_conference",
        "away_conference", "home_continuity", "away_continuity"])
    fs["date"] = pd.to_datetime(fs["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    rows = []
    for e in fs.itertuples(index=False):
        c = cb[cb["game_id"] == e.game_id]
        if len(c) == 0 or not np.isfinite(e.home_score) or not np.isfinite(e.away_score):
            continue
        hs, as_ = float(e.home_score), float(e.away_score)
        margin, tot = hs - as_, hs + as_
        for mkt in ["total", "spread", "moneyline"]:
            if mkt == "total":
                line = pd.to_numeric(c["total"], errors="coerce").median()
                if not np.isfinite(line):
                    continue
                y = 1.0 if tot > line else (0.0 if tot < line else np.nan)
                po, pu = implied_pair(c["over_odds"], c["under_odds"])
                line_val = float(line)
            elif mkt == "spread":
                line = pd.to_numeric(c["home_spread"], errors="coerce").median()
                if not np.isfinite(line):
                    continue
                y = 1.0 if (margin + line) > 0 else (0.0 if (margin + line) < 0 else np.nan)
                po, pu = implied_pair(c["home_spread_odds"], c["away_spread_odds"])
                line_val = float(line)
            else:
                line_val = 0.0
                y = 1.0 if margin > 0 else (0.0 if margin < 0 else np.nan)
                po, pu = implied_pair(c["home_ml"], c["away_ml"])
            good = np.isfinite(po) & np.isfinite(pu)
            po, pu = po[good], pu[good]
            if len(po) == 0 or not np.isfinite(y):
                continue
            p = po / (po + pu)
            pv = p[np.isfinite(p)]
            if len(pv) == 0:
                continue
            ov = po + pu - 1.0
            pstd = float(np.std(pv, ddof=0)) if len(pv) > 1 else 0.0
            rows.append(dict(gid=str(e.game_id), season=int(e.season), date_et=str(e.date),
                             mkt=mkt, line=line_val, p_close=float(np.median(pv)),
                             n_books=int(len(pv)), p_std=pstd, p_iqr=pstd,
                             ovr_med=float(np.median(ov)), ovr_std=float(np.std(ov, ddof=0)) if len(ov) > 1 else 0.0,
                             y=float(y), neutral=int(bool(e.neutral)),
                             predicted_tempo=float(e.predicted_tempo) if np.isfinite(e.predicted_tempo) else np.nan,
                             min_games=float(e.min_games) if np.isfinite(e.min_games) else np.nan,
                             home_games=float(e.home_games) if np.isfinite(e.home_games) else np.nan,
                             away_games=float(e.away_games) if np.isfinite(e.away_games) else np.nan,
                             home_conference=float(e.home_conference) if np.isfinite(e.home_conference) else np.nan,
                             away_conference=float(e.away_conference) if np.isfinite(e.away_conference) else np.nan,
                             cont_diff=(float(e.home_continuity) - float(e.away_continuity))
                             if np.isfinite(e.home_continuity) and np.isfinite(e.away_continuity) else np.nan))
    d = pd.DataFrame(rows)
    d["logit_close"] = logit_arr(d["p_close"].to_numpy(float))
    d["log_n_books"] = np.log1p(d["n_books"].to_numpy(float))
    d["abs_d50"] = np.abs(np.clip(d["p_close"].to_numpy(float), 1e-4, 1 - 1e-4) - 0.5)
    d["line_abs10"] = np.clip(np.abs(d["line"].to_numpy(float)), 0, 80) / 10.0
    d["tempo10"] = np.clip(d["predicted_tempo"].fillna(d["predicted_tempo"].median()).to_numpy(float), 0, 120) / 10.0
    d["min_games_log"] = np.log1p(np.clip(d["min_games"].fillna(0).to_numpy(float), 0, None))
    d["home_games_log"] = np.log1p(np.clip(d["home_games"].fillna(0).to_numpy(float), 0, None))
    d["away_games_log"] = np.log1p(np.clip(d["away_games"].fillna(0).to_numpy(float), 0, None))
    d["cont_diff"] = d["cont_diff"].fillna(0.0)
    d["home_conf"] = d["home_conference"].fillna(0.0).clip(0, 1)
    d["away_conf"] = d["away_conference"].fillna(0.0).clip(0, 1)
    cov = {}
    for s, z in d.groupby("season"):
        cov[str(int(s))] = dict(rows=int(len(z)), games=int(z["gid"].nunique()),
                                dates=int(z["date_et"].nunique()),
                                mean_books=float(z["n_books"].mean()),
                                pstd_positive_share=float((z["p_std"] > 1e-9).mean()))
    log(f"NCAAB WF panel rows={len(d):,} seasons={cov}")
    folds = [("NCAAB_F1", [2024], 2025), ("NCAAB_F2", [2024, 2025], 2026),
             ("NCAAB_F3_WF", [2024, 2025, 2026], 2027)]
    tests, fold_meta = [], []
    for fname, tr_seasons, te_season in folds:
        tr = d[d["season"].isin(tr_seasons)].copy()
        te = d[d["season"] == te_season].copy()
        if len(tr) and len(te):
            assert tr["date_et"].max() < te["date_et"].min(), f"{fname} chronology violation"
        ov = set(tr["gid"]) & set(te["gid"])
        if ov:
            te = te[~te["gid"].isin(ov)].copy()
        fold_meta.append(dict(fold=fname, train_seasons=list(tr_seasons), test_season=te_season,
                              n_train=int(len(tr)), n_test=int(len(te)),
                              train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                              test_min_date=str(te["date_et"].min()) if len(te) else None,
                              gid_overlap=int(len(ov))))
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            continue
        for scope in ["ALL", "total", "spread", "moneyline"]:
            trs = tr if scope == "ALL" else tr[tr["mkt"] == scope]
            tes = te if scope == "ALL" else te[te["mkt"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                tests.append(dict(id=f"NCAAB|{scope}|{fname}|skipped", part="hist", kind="model",
                                  family="ncaab_wf", fold=fname, sport="NCAAB",
                                  n=int(len(tes)), n_train=int(len(trs)),
                                  status="skipped_n_or_train"))
                continue

            def _X(z):
                cols = [pd.to_numeric(z[f], errors="coerce").to_numpy(float) for f in NCAAB_FEATS]
                if scope == "ALL":
                    for m in ["total", "spread", "moneyline"]:
                        cols.append((z["mkt"].astype(str) == m).to_numpy(float))
                return np.column_stack(cols)

            off_tr = logit_arr(trs["p_close"].to_numpy(float))
            off_te = logit_arr(tes["p_close"].to_numpy(float))
            mdl = OffsetLogit(C=1.0).fit(_X(trs), trs["y"].to_numpy(float), off_tr)
            p_te = mdl.predict(_X(tes), off_te)
            r = boot_two_metrics(tes["y"].to_numpy(float), p_te,
                                 tes["p_close"].to_numpy(float),
                                 tes["gid"].astype(str).to_numpy(),
                                 tes["date_et"].astype(str).to_numpy(),
                                 seed=next_seed(), B=B_BOOT)
            pv = max([r["p_cons"]["d_brier"] or 1.0, r["p_cons"]["d_ll"] or 1.0])
            rec = dict(id=f"NCAAB|{scope}|{fname}", part="hist", kind="model",
                       family="ncaab_wf", fold=fname, sport="NCAAB", model="M_NCAAB_DISP",
                       n=int(len(tes)), n_train=int(len(trs)),
                       n_games=int(tes["gid"].nunique()), n_dates=int(tes["date_et"].nunique()),
                       brier_model=r["brier_model"], brier_close=r["brier_market"],
                       ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                       d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
                       ci_gid_brier=r["ci_gid"]["d_brier"], ci_date_brier=r["ci_date"]["d_brier"],
                       ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                       p_value=float(pv), status="ok")
            tests.append(rec)
            TESTS.append(rec)
    return dict(panel_rows=int(len(d)), season_coverage=cov, folds=fold_meta, tests=tests)

def build_ncaab_wf_fast():
    log("building NCAAB multi-season chronological expanding WF (vectorized) ...")
    cb = pd.read_parquet(CBB_CLOSE, columns=[
        "game_id", "season", "book", "home_spread", "away_spread", "home_spread_odds",
        "away_spread_odds", "home_ml", "away_ml", "total", "over_odds", "under_odds"]).copy()
    fs = pd.read_parquet(FS_NCAAB, columns=[
        "game_id", "season", "date", "home_score", "away_score", "neutral",
        "predicted_tempo", "min_games", "home_games", "away_games", "home_conference",
        "away_conference", "home_continuity", "away_continuity"]).copy()
    cb["game_id"] = cb["game_id"].astype(str)
    fs["game_id"] = fs["game_id"].astype(str)
    fs["date"] = pd.to_datetime(fs["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    num_fs = ["home_score", "away_score", "neutral", "predicted_tempo", "min_games",
              "home_games", "away_games", "home_conference", "away_conference",
              "home_continuity", "away_continuity"]
    for c in num_fs:
        fs[c] = pd.to_numeric(fs[c], errors="coerce")
    fs = fs[np.isfinite(fs["home_score"]) & np.isfinite(fs["away_score"])].copy()
    for c in ["home_spread", "away_spread", "home_spread_odds", "away_spread_odds",
              "home_ml", "away_ml", "total", "over_odds", "under_odds"]:
        cb[c] = pd.to_numeric(cb[c], errors="coerce")

    def _one(mkt, line_ser, odds_a, odds_b):
        po, pu = implied_pair(cb[odds_a].to_numpy(), cb[odds_b].to_numpy())
        p = po / (po + pu)
        ov = po + pu - 1.0
        if np.isscalar(line_ser):
            line = np.full(len(cb), float(line_ser))
        else:
            line = pd.to_numeric(pd.Series(line_ser), errors="coerce").to_numpy(float)
        z = pd.DataFrame({"game_id": cb["game_id"].to_numpy(), "p": p, "ov": ov, "line": line})
        z = z[np.isfinite(z["p"]) & np.isfinite(z["ov"]) & np.isfinite(z["line"])]
        g = z.groupby("game_id", sort=False).agg(
            p_close=("p", "median"), n_books=("p", "size"), p_std=("p", "std"),
            ovr_med=("ov", "median"), ovr_std=("ov", "std"), line=("line", "median")).reset_index()
        g["p_std"] = g["p_std"].fillna(0.0)
        g["ovr_std"] = g["ovr_std"].fillna(0.0)
        g["p_iqr"] = g["p_std"]
        g["mkt"] = mkt
        return g

    d = pd.concat([_one("total", cb["total"], "over_odds", "under_odds"),
                   _one("spread", cb["home_spread"], "home_spread_odds", "away_spread_odds"),
                   _one("moneyline", 0.0, "home_ml", "away_ml")], ignore_index=True)
    d = d.merge(fs, on="game_id", how="inner", validate="many_to_one")
    d["season"] = pd.to_numeric(d["season"], errors="coerce").astype("Int64")
    d = d[d["date"].notna() & d["season"].notna()].copy()
    d["season"] = d["season"].astype(int)
    margin = (d["home_score"] - d["away_score"]).to_numpy(float)
    total_score = (d["home_score"] + d["away_score"]).to_numpy(float)
    linev = d["line"].to_numpy(float)
    d["y"] = np.where(d["mkt"] == "total",
                      np.where(total_score > linev, 1.0, np.where(total_score < linev, 0.0, np.nan)),
                      np.where(d["mkt"] == "spread",
                               np.where(margin + linev > 0, 1.0, np.where(margin + linev < 0, 0.0, np.nan)),
                               np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))))
    d = d[d["y"].isin([0.0, 1.0])].copy()
    d["logit_close"] = logit_arr(d["p_close"].to_numpy(float))
    d["log_n_books"] = np.log1p(d["n_books"].to_numpy(float))
    d["abs_d50"] = np.abs(np.clip(d["p_close"].to_numpy(float), 1e-4, 1 - 1e-4) - 0.5)
    d["line_abs10"] = np.clip(np.abs(d["line"].to_numpy(float)), 0, 80) / 10.0
    med_t = float(d["predicted_tempo"].median()) if d["predicted_tempo"].notna().any() else 70.0
    d["tempo10"] = np.clip(d["predicted_tempo"].fillna(med_t).to_numpy(float), 0, 120) / 10.0
    d["min_games_log"] = np.log1p(np.clip(d["min_games"].fillna(0).to_numpy(float), 0, None))
    d["home_games_log"] = np.log1p(np.clip(d["home_games"].fillna(0).to_numpy(float), 0, None))
    d["away_games_log"] = np.log1p(np.clip(d["away_games"].fillna(0).to_numpy(float), 0, None))
    d["neutral"] = d["neutral"].fillna(0.0)
    d["cont_diff"] = (d["home_continuity"].fillna(0.0) - d["away_continuity"].fillna(0.0))
    d["home_conf"] = d["home_conference"].fillna(0.0).clip(0, 1)
    d["away_conf"] = d["away_conference"].fillna(0.0).clip(0, 1)
    d["gid"] = d["game_id"].astype(str)
    d["date_et"] = d["date"].astype(str)
    cov = {}
    for s, z in d.groupby("season"):
        cov[str(int(s))] = dict(rows=int(len(z)), games=int(z["gid"].nunique()),
                                dates=int(z["date_et"].nunique()),
                                mean_books=float(z["n_books"].mean()),
                                pstd_positive_share=float((z["p_std"] > 1e-9).mean()))
    log(f"NCAAB WF panel rows={len(d):,} seasons={cov}")
    folds = [("NCAAB_F1", [2024], 2025), ("NCAAB_F2", [2024, 2025], 2026),
             ("NCAAB_F3_WF", [2024, 2025, 2026], 2027)]
    tests, fold_meta = [], []
    for fname, tr_seasons, te_season in folds:
        tr = d[d["season"].isin(tr_seasons)].copy()
        te = d[d["season"] == te_season].copy()
        if len(tr) and len(te):
            assert tr["date_et"].max() < te["date_et"].min(), f"{fname} chronology violation"
        ov = set(tr["gid"]) & set(te["gid"])
        if ov:
            te = te[~te["gid"].isin(ov)].copy()
        fold_meta.append(dict(fold=fname, train_seasons=list(tr_seasons), test_season=te_season,
                              n_train=int(len(tr)), n_test=int(len(te)),
                              train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                              test_min_date=str(te["date_et"].min()) if len(te) else None,
                              gid_overlap=int(len(ov))))
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            continue
        for scope in ["ALL", "total", "spread", "moneyline"]:
            trs = tr if scope == "ALL" else tr[tr["mkt"] == scope]
            tes = te if scope == "ALL" else te[te["mkt"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                rec = dict(id=f"NCAAB|{scope}|{fname}|skipped", part="hist", kind="model",
                           family="ncaab_wf", fold=fname, sport="NCAAB", n=int(len(tes)),
                           n_train=int(len(trs)), status="skipped_n_or_train")
                tests.append(rec)
                TESTS.append(rec)
                continue
            def _X(z):
                cols = [pd.to_numeric(z[f], errors="coerce").to_numpy(float) for f in NCAAB_FEATS]
                if scope == "ALL":
                    for m in ["total", "spread", "moneyline"]:
                        cols.append((z["mkt"].astype(str) == m).to_numpy(float))
                return np.column_stack(cols)
            off_tr = logit_arr(trs["p_close"].to_numpy(float))
            off_te = logit_arr(tes["p_close"].to_numpy(float))
            mdl = OffsetLogit(C=1.0).fit(_X(trs), trs["y"].to_numpy(float), off_tr)
            p_te = mdl.predict(_X(tes), off_te)
            r = boot_two_metrics(tes["y"].to_numpy(float), p_te,
                                 tes["p_close"].to_numpy(float),
                                 tes["gid"].astype(str).to_numpy(),
                                 tes["date_et"].astype(str).to_numpy(),
                                 seed=next_seed(), B=B_BOOT)
            pv = max([r["p_cons"]["d_brier"] or 1.0, r["p_cons"]["d_ll"] or 1.0])
            rec = dict(id=f"NCAAB|{scope}|{fname}", part="hist", kind="model",
                       family="ncaab_wf", fold=fname, sport="NCAAB", model="M_NCAAB_DISP",
                       n=int(len(tes)), n_train=int(len(trs)),
                       n_games=int(tes["gid"].nunique()), n_dates=int(tes["date_et"].nunique()),
                       brier_model=r["brier_model"], brier_close=r["brier_market"],
                       ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                       d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
                       ci_gid_brier=r["ci_gid"]["d_brier"], ci_date_brier=r["ci_date"]["d_brier"],
                       ci_gid_ll=r["ci_gid"]["d_ll"], ci_date_ll=r["ci_date"]["d_ll"],
                       p_value=float(pv), status="ok")
            tests.append(rec)
            TESTS.append(rec)
    return dict(panel_rows=int(len(d)), season_coverage=cov, folds=fold_meta, tests=tests)


# ==== PART5: F3 Kalshi quote panel ====
def f3_design(z, feats, scope):
    cols = [pd.to_numeric(z[f], errors="coerce").to_numpy(float) for f in feats]
    if scope == "ALL":
        for s in ["NBA", "NCAAB", "NFL", "NHL"]:
            cols.append((z["sport"].astype(str) == s).to_numpy(float))
        for m in ["pts", "reb", "ast", "tpm", "player_points", "total", "spread", "moneyline"]:
            cols.append((z["market"].astype(str) == m).to_numpy(float))
    return np.column_stack(cols) if cols else np.zeros((len(z), 0))


def _window_stats(p, s, gid, player, line, lo, hi, entry_ts, center):
    z = p[(p["series"] == s) & (p["gid"] == gid) & (p["player"] == player)
          & (p["line"] == line) & (p["ts"] <= entry_ts)
          & (p["mt"] <= hi + 0.5) & (p["mt"] >= lo - 0.5)]
    if len(z) == 0:
        return np.nan, np.nan, np.nan
    w = 1.0 / (1.0 + np.abs(z["mt"].to_numpy(float) - center))
    midv = z["mid"].to_numpy(float)
    midw = float((midv * w).sum() / w.sum())
    lstd = float(z["line"].std(ddof=0)) if z["line"].nunique() > 1 else 0.0
    xpstd = float(z["mid"].std(ddof=0)) if len(z) > 1 else 0.0
    if not np.isfinite(xpstd):
        xpstd = 0.0
    return midw, xpstd, float(lstd)


def series_to_market(s):
    if s in SERIES_MARKET:
        return SERIES_MARKET[s]
    u = str(s).upper()
    if "TOTAL" in u:
        return "total"
    if "SPREAD" in u:
        return "spread"
    if u.endswith("GAME"):
        return "moneyline"
    if u.endswith("3PT"):
        return "tpm"
    if u.endswith("PTS"):
        return "pts"
    if u.endswith("REB"):
        return "reb"
    if u.endswith("AST"):
        return "ast"
    return str(s)


def build_f3_panel(p_raw):
    log("building F3 causal entry features for quote windows ...")
    p = p_raw[p_raw["settled"]].copy()
    p["ticker"] = p["ticker"].astype(str)
    p["sid"] = p["series"].astype(str) + "|" + p["ticker"]
    p["date_str"] = p["date_et"].astype(str)
    p = p.sort_values(["sid", "ts"]).reset_index(drop=True)
    p["prev_mid"] = p.groupby("sid")["mid"].shift(1)
    p["prev_ts"] = p.groupby("sid")["ts"].shift(1)
    p["first_mid"] = p.groupby("sid")["mid"].transform("first")
    p["dt_prev_s"] = (p["ts"] - p["prev_ts"]).dt.total_seconds()
    p["has_prev_snap"] = p["prev_mid"].notna().astype(float)
    p["kal_steam"] = (p["mid"] - p["prev_mid"]).fillna(0.0)
    p["steam_recent"] = p["kal_steam"] * np.exp(-p["dt_prev_s"].fillna(0.0).clip(0, 86400) / 3600.0)
    p["kal_move_open"] = p["mid"] - p["first_mid"]
    # model mapping: sports without a model are NaN and guarded by has_model=0
    p["model_p"] = pd.to_numeric(p.get("model_p"), errors="coerce") if "model_p" in p else np.nan
    p["has_model"] = p["model_p"].notna().astype(float)
    pm = np.clip(p["model_p"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["model_resid"] = np.where(np.isfinite(pm), logit_arr(pm) - logit_arr(p["mid"].to_numpy(float)), 0.0)
    # pre-aggregate cross-alt-line dispersion at each event timestamp (causal only)
    # only numeric-line markets (props/totals/spreads) define alt lines; ML has no line
    p["player_str"] = p["player"].fillna("").astype(str)
    p["line_num"] = pd.to_numeric(p["line"], errors="coerce")
    xs = p[p["line_num"].notna()].copy()
    xg = xs.groupby(["series", "gid", "player_str", "ts"], sort=False).agg(
        xline_mid_std=("mid", "std"), line_std=("line_num", "std"),
        lmin=("line_num", "min"), lmax=("line_num", "max"),
        xline_n=("line_num", "size"), mt=("mt", "mean")).reset_index()
    xg["xline_mid_std"] = xg["xline_mid_std"].fillna(0.0)
    xg["line_std"] = xg["line_std"].fillna(0.0)
    xg["line_range"] = (xg["lmax"] - xg["lmin"]).fillna(0.0)
    xg["xline_n"] = xg["xline_n"].fillna(1.0)
    by_event = {k: g.sort_values("ts") for k, g in
                xg.groupby(["series", "gid", "player_str"], sort=False)}
    rows = []
    for tk, g in p.groupby("ticker", sort=False):
        g = g.sort_values("ts")
        y = float(g["y_yes"].iloc[-1]) if g["y_yes"].notna().any() else np.nan
        if not np.isfinite(y):
            continue
        for wname, lo, hi, center in WINDOWS:
            cand = g[(g["mt"] >= lo) & (g["mt"] <= hi)]
            if len(cand) == 0:
                continue
            er = cand.iloc[-1]
            e_ts = er["ts"]
            prior = g[g["ts"] < e_ts]
            if len(prior) == 0:
                prev_mid = np.nan
                prev_ts = pd.NaT
                dt_prev_s = 0.0
            else:
                prev_mid = float(prior["mid"].iloc[-1])
                prev_ts = prior["ts"].iloc[-1]
                dt_prev_s = max(0.0, float((e_ts - prev_ts).total_seconds()))
            first_mid = float(g["mid"].iloc[0])
            mid = float(er["mid"])
            ya = float(er["ya"])
            spread = float(er["spread"])
            kal_steam = mid - prev_mid if np.isfinite(prev_mid) else 0.0
            # causal cross-alt-line stats at timestamps <= entry and inside window
            player_s = str(er["player_str"])
            xmidstd = lstd = lrange = xn = nsnap = hx = 0.0
            z_ev = by_event.get((str(er["series"]), str(er["gid"]), player_s))
            if z_ev is not None and len(z_ev):
                zw = z_ev[(z_ev["ts"] <= e_ts) & (z_ev["mt"] >= lo) & (z_ev["mt"] <= hi)]
                if len(zw):
                    w = 1.0 / (1.0 + np.abs(zw["mt"].to_numpy(float) - center))
                    def _wa(col):
                        return float((zw[col].to_numpy(float) * w).sum() / w.sum())
                    xmidstd = _wa("xline_mid_std")
                    lstd = _wa("line_std")
                    lrange = _wa("line_range")
                    xn = _wa("xline_n")
                    nsnap = int(zw["ts"].nunique())
                    hx = 1.0 if float(zw["xline_n"].max()) > 1 else 0.0
            rows.append(dict(
                ticker=tk, series=str(er["series"]), sport=str(er["sport"]),
                gid=str(er["gid"]), date_et=str(er["date_et"]), date_str=str(er["date_et"]),
                side="yes", fair=1.0 - float(taker_fee(ya)), ya=ya,
                no_ask=max(1e-4, 1.0 - float(er["yb"])),
                price=ya, entry_st=e_ts, close_mt=float(er["mt"]), mt=float(er["mt"]),
                mid=mid, spread=spread,
                overround=1.0 + ya - max(1e-4, 1.0 - float(er["yb"])),
                p_model=float(er["model_p"]) if np.isfinite(er["model_p"]) else np.nan,
                has_model=1.0 if np.isfinite(er["model_p"]) else 0.0,
                model_resid=float(er["model_resid"]) if np.isfinite(er["model_resid"]) else 0.0,
                has_prev_snap=1.0 if np.isfinite(prev_mid) else 0.0,
                prev_mid=np.nan if not np.isfinite(prev_mid) else prev_mid,
                kal_steam=kal_steam, kal_move_open=mid - first_mid,
                dt_prev_s=dt_prev_s, steam_recent=kal_steam * np.exp(-dt_prev_s / 3600.0),
                log_mt=float(np.log1p(max(0.0, float(er["mt"]))) / 10.0),
                abs_d50=abs(mid - 0.5), window=wname, y=y,
                player=player_s,
                line_str=str(er["line"]) if pd.notna(er["line"]) else "nan",
                market=series_to_market(str(er["series"])),
                line=float(er["line"]) if np.isfinite(er["line"]) else 0.0,
                xline_n=xn, line_std=lstd, xline_mid_std=xmidstd, line_range=lrange,
                n_snap_win=nsnap, has_xline=hx, log_n_snap=float(np.log1p(max(1, nsnap)) / 10.0)))
    ev = pd.DataFrame(rows)
    if len(ev) == 0:
        return ev
    ev = ev[ev["window"].isin(WINDOW_NAMES)].copy()
    ev["overround_excess"] = ev["overround"] - ev["spread"]
    ev["y"] = ev["y"].astype(float)
    ev["yn"] = 1.0 - ev["y"]
    ev["y_model"] = np.where(ev["p_model"].notna(),
                              ev["p_model"].to_numpy(float),
                              ev["mid"].to_numpy(float))
    ev["yn_model"] = 1.0 - ev["y_model"]
    ev["y_mid"] = np.where(ev["mid"].to_numpy(float) > 0.5, 1.0, 0.0)
    ev["yn_mid"] = 1.0 - ev["y_mid"]
    ev["y_fair"] = ev["y"]
    ev["yn_fair"] = ev["yn"]
    ev = ev.reset_index(drop=True)
    log(f"F3 entry features rows={len(ev):,} tickers={ev['ticker'].nunique():,} "
        f"ET dates={ev['date_et'].nunique()} windows={ev['window'].value_counts().to_dict()}")
    return ev


def build_f3_panel_fast(p_raw):
    log("building F3 causal entry features (vectorized) ...")
    p = p_raw[p_raw["settled"]].copy()
    p["ticker"] = p["ticker"].astype(str)
    p["sid"] = p["series"].astype(str) + "|" + p["ticker"]
    p = p.sort_values(["ticker", "ts"]).reset_index(drop=True)
    p["prev_mid"] = p.groupby("ticker", sort=False)["mid"].shift(1)
    p["prev_ts"] = p.groupby("ticker", sort=False)["ts"].shift(1)
    p["first_mid"] = p.groupby("ticker", sort=False)["mid"].transform("first")
    p["dt_prev_s"] = (p["ts"] - p["prev_ts"]).dt.total_seconds()
    p["has_prev_snap"] = p["prev_mid"].notna().astype(float)
    p["kal_steam"] = (p["mid"] - p["prev_mid"]).fillna(0.0)
    p["steam_recent"] = p["kal_steam"] * np.exp(-p["dt_prev_s"].fillna(0.0).clip(0, 86400) / 3600.0)
    p["kal_move_open"] = p["mid"] - p["first_mid"]
    p["model_p"] = pd.to_numeric(p.get("model_p"), errors="coerce") if "model_p" in p else np.nan
    p["has_model"] = p["model_p"].notna().astype(float)
    pm = np.clip(p["model_p"].to_numpy(float), 1e-4, 1 - 1e-4)
    p["model_resid"] = np.where(np.isfinite(pm),
                                logit_arr(pm) - logit_arr(p["mid"].to_numpy(float)), 0.0)
    p["player_str"] = p["player"].fillna("").astype(str)
    p["line_num"] = pd.to_numeric(p["line"], errors="coerce")
    p["series_market"] = p["series"].astype(str).map(series_to_market)
    # cross-alt-line snapshot stats at each event timestamp (numeric-line markets)
    xs = p[p["line_num"].notna()].copy()
    xg = xs.groupby(["series", "gid", "player_str", "ts"], sort=False).agg(
        xline_mid_std=("mid", "std"), line_std=("line_num", "std"),
        lmin=("line_num", "min"), lmax=("line_num", "max"),
        xline_n=("line_num", "size"), mt=("mt", "mean")).reset_index()
    xg["xline_mid_std"] = xg["xline_mid_std"].fillna(0.0)
    xg["line_std"] = xg["line_std"].fillna(0.0)
    xg["line_range"] = (xg["lmax"] - xg["lmin"]).fillna(0.0)
    xg["xline_n"] = xg["xline_n"].fillna(1.0)
    wd = {w[0]: w for w in WINDOWS}
    entries = []
    for wname, lo, hi, center in WINDOWS:
        ew = p[(p["mt"] >= lo) & (p["mt"] <= hi)].sort_values(["ticker", "ts"])
        ew = ew.groupby("ticker", sort=False).tail(1).copy()
        if len(ew) == 0:
            continue
        ew["window"] = wname
        ew["entry_st"] = ew["ts"]
        ew["xline_mid_std"] = 0.0
        ew["line_std"] = 0.0
        ew["line_range"] = 0.0
        ew["xline_n"] = 0.0
        ew["n_snap_win"] = 1.0
        ew["has_xline"] = 0.0
        e = ew[["ticker", "series", "gid", "player_str", "entry_st", "window"]].copy()
        xw = xg[(xg["mt"] >= lo) & (xg["mt"] <= hi)][
            ["series", "gid", "player_str", "ts", "mt", "xline_mid_std",
             "line_std", "line_range", "xline_n"]]
        if len(xw):
            m = e.merge(xw, on=["series", "gid", "player_str"], how="inner")
            m = m[m["ts"] <= m["entry_st"]].copy()
            if len(m):
                ww = 1.0 / (1.0 + np.abs(m["mt"].to_numpy(float) - center))
                m["_w"] = ww
                for c in ["xline_mid_std", "line_std", "line_range", "xline_n"]:
                    m["_w_" + c] = m[c].to_numpy(float) * ww
                g = m.groupby(["ticker", "window"], sort=False).agg(
                    _w=("_w", "sum"), _w_xmid=("_w_xline_mid_std", "sum"),
                    _w_lstd=("_w_line_std", "sum"), _w_lrange=("_w_line_range", "sum"),
                    _w_xn=("_w_xline_n", "sum"), _max_xn=("xline_n", "max"),
                    n_snap_win=("ts", "nunique")).reset_index()
                for cc, out in [("_w_xmid", "xline_mid_std"), ("_w_lstd", "line_std"),
                                ("_w_lrange", "line_range"), ("_w_xn", "xline_n")]:
                    g[out] = g[cc] / g["_w"].replace(0, np.nan)
                g["has_xline"] = (g["_max_xn"] > 1).astype(float)
                ew = ew.drop(columns=["xline_mid_std", "line_std", "line_range", "xline_n",
                                      "n_snap_win", "has_xline"]).merge(
                    g[["ticker", "window", "xline_mid_std", "line_std", "line_range",
                       "xline_n", "n_snap_win", "has_xline"]], on=["ticker", "window"], how="left")
                for c in ["xline_mid_std", "line_std", "line_range", "xline_n", "has_xline"]:
                    ew[c] = ew[c].fillna(0.0)
                ew["n_snap_win"] = ew["n_snap_win"].fillna(1.0)
        entries.append(ew)
    if not entries:
        return pd.DataFrame()
    ev = pd.concat(entries, ignore_index=True)
    ev["player"] = ev["player_str"].astype(str)
    ev["series"] = ev["series"].astype(str)
    ev["sport"] = ev["sport"].astype(str)
    ev["gid"] = ev["gid"].astype(str)
    ev["date_et"] = ev["date_et"].astype(str)
    ev["date_str"] = ev["date_et"]
    ev["line_raw"] = ev["line_num"]
    ev["line"] = pd.to_numeric(ev["line_num"], errors="coerce").fillna(0.0)
    ev["line_str"] = ev["line_raw"].astype(str)
    ev["market"] = ev["series_market"].astype(str)
    ev["ya"] = pd.to_numeric(ev["ya"], errors="coerce")
    ev["yb"] = pd.to_numeric(ev["yb"], errors="coerce")
    ev["mid"] = pd.to_numeric(ev["mid"], errors="coerce")
    ev["spread"] = pd.to_numeric(ev["spread"], errors="coerce")
    ev["y"] = pd.to_numeric(ev["y_yes"], errors="coerce")
    ev = ev[ev["y"].isin([0.0, 1.0]) & np.isfinite(ev["ya"]) & np.isfinite(ev["mid"])
            & np.isfinite(ev["spread"])].copy()
    ev["yn"] = 1.0 - ev["y"]
    ev["no_ask"] = np.maximum(1e-4, 1.0 - ev["yb"].to_numpy(float))
    ev["fair"] = 1.0 - taker_fee(ev["ya"].to_numpy(float))
    ev["overround"] = ev["ya"].to_numpy(float) + ev["no_ask"].to_numpy(float) - 1.0
    ev["overround_excess"] = ev["overround"] - ev["spread"]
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
    ev["log_n_snap"] = np.log1p(np.clip(ev["n_snap_win"].to_numpy(float), 1, None)) / 10.0
    ev["y_model"] = np.where(ev["p_model"].notna(), ev["p_model"].to_numpy(float), ev["mid"].to_numpy(float))
    ev["yn_model"] = 1.0 - ev["y_model"]
    ev["y_mid"] = np.where(ev["mid"].to_numpy(float) > 0.5, 1.0, 0.0)
    ev["yn_mid"] = 1.0 - ev["y_mid"]
    ev["y_fair"] = ev["y"]
    ev["yn_fair"] = ev["yn"]
    ev = ev.reset_index(drop=True)
    log(f"F3 entry features rows={len(ev):,} tickers={ev['ticker'].nunique():,} "
        f"ET dates={ev['date_et'].nunique()} windows={ev['window'].value_counts().to_dict()}")
    return ev


def _app_pred(pred_parts_base, ev_or_te, label, model_name, windows_subset, p_hat):
    z = ev_or_te[ev_or_te["window"].isin(windows_subset)].copy()
    if len(z) == 0:
        return
    p = np.asarray(p_hat, float)
    te = z.reset_index(drop=True)
    pred_parts_base.append(pd.DataFrame({
        "part": "f3", "fold": "F3", "sport": te["sport"].astype(str).to_numpy(),
        "season": "2026-27", "date": te["date_et"].astype(str).to_numpy(),
        "gid": te["gid"].astype(str).to_numpy(),
        "ticker": te["ticker"].astype(str).to_numpy(),
        "series": te["series"].astype(str).to_numpy(),
        "window": te["window"].astype(str).to_numpy(),
        "model": model_name, "market": te["market"].astype(str).to_numpy(),
        "line": te["line"].to_numpy(float), "p_model": p,
        "p_market": te["mid"].to_numpy(float), "p_mid": te["mid"].to_numpy(float),
        "p_close": te["mid"].to_numpy(float), "outcome": te["y"].to_numpy(float),
        "yes_ask": te["ya"].to_numpy(float), "no_ask": np.full(len(te), np.nan),
        "spread": te["spread"].to_numpy(float), "split": "OOS"}))


def f3_metrics_rec(label, model_name, scope, window, te, p_model, family="f3_model", extra=None):
    r_mid = boot_two_metrics(te["y"].to_numpy(float), p_model, te["mid"].to_numpy(float),
                             te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                             seed=next_seed(), B=B_BOOT)
    r_ask = boot_two_metrics(te["y"].to_numpy(float), p_model, te["ya"].to_numpy(float),
                             te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                             seed=next_seed(), B=B_BOOT)
    pv = max([x for r in (r_mid, r_ask) for x in
              [r["p_cons"]["d_brier"], r["p_cons"]["d_ll"]] if x is not None] or [1.0])
    rec = dict(id=label, part="f3", kind="model", family=family, fold="F3", sport=scope,
               model=model_name, window=window, n=int(len(te)),
               n_games=int(te["gid"].nunique()), n_dates=int(te["date_et"].nunique()),
               brier_model=r_mid["brier_model"], brier_mid=r_mid["brier_market"],
               ll_model=r_mid["logloss_model"], ll_mid=r_mid["logloss_market"],
               d_brier_mid=r_mid["d_brier"], d_ll_mid=r_mid["d_ll"],
               brier_ask=r_ask["brier_market"], ll_ask=r_ask["logloss_market"],
               d_brier_ask=r_ask["d_brier"], d_ll_ask=r_ask["d_ll"],
               ci_gid_brier_mid=r_mid["ci_gid"]["d_brier"],
               ci_date_brier_mid=r_mid["ci_date"]["d_brier"],
               ci_gid_ll_mid=r_mid["ci_gid"]["d_ll"],
               ci_date_ll_mid=r_mid["ci_date"]["d_ll"],
               ci_gid_brier_ask=r_ask["ci_gid"]["d_brier"],
               ci_date_brier_ask=r_ask["ci_date"]["d_brier"],
               ci_gid_ll_ask=r_ask["ci_gid"]["d_ll"],
               ci_date_ll_ask=r_ask["ci_date"]["d_ll"],
               p_brier_mid=r_mid["p_cons"]["d_brier"], p_ll_mid=r_mid["p_cons"]["d_ll"],
               p_brier_ask=r_ask["p_cons"]["d_brier"], p_ll_ask=r_ask["p_cons"]["d_ll"],
               p_value=float(pv), status="ok")
    if extra:
        rec.update(extra)
    return rec

def evaluate_f3(p_raw):
    log("fitting F3 OOS models on pre-tip quote-time panel ...")
    ev = build_f3_panel_fast(p_raw)
    empty = dict(panel_rows=int(len(ev)), oos_rows=0, oos_dates=[], train_dates=[],
                 models=[], tests=[], pred_parts=[], roi_arms=[], error=None)
    if len(ev) == 0:
        empty["error"] = "no settled F3 entry rows"
        return empty
    dates = sorted(ev["date_et"].astype(str).unique().tolist())
    if len(dates) < 8:
        empty["error"] = f"insufficient F3 ET dates={len(dates)} need>=8"
        return empty
    train_dates, oos_dates = dates[:-5], dates[-5:]
    train = ev[ev["date_et"].isin(train_dates)].copy()
    oos = ev[ev["date_et"].isin(oos_dates)].copy()
    if len(train) < MIN_TRAIN or len(oos) < MIN_CELL_N:
        empty["error"] = f"insufficient F3 rows train={len(train)} oos={len(oos)}"
        return empty
    log(f"F3 split: train_dates={len(train_dates)} rows={len(train):,}; "
        f"OOS dates={len(oos_dates)} rows={len(oos):,}")
    spec = [("M_KAL_CORE", F3_CORE, "f3_model", WINDOW_NAMES),
            ("M_KAL_CRE", F3_CRE, "f3_model", WINDOW_NAMES),
            ("M_KAL_CV1_XLINE", F3_CORE + ["xline_mid_std"], "f3_creative", [PRIMARY_WINDOW]),
            ("M_KAL_CV2_OVRGAP", F3_CORE + ["overround_excess"], "f3_creative", [PRIMARY_WINDOW]),
            ("M_KAL_CV3_STEAMREC", F3_CORE + ["steam_recent"], "f3_creative", [PRIMARY_WINDOW])]
    off_tr = logit_arr(train["mid"].to_numpy(float))
    off_ev = logit_arr(ev["mid"].to_numpy(float))
    pdict = {}
    models_meta, pred_parts, tests_local, roi_arms = [], [], [], []
    for mname, feats, fam, wins in spec:
        if mname not in pdict:
            m = OffsetLogit(C=1.0)
            try:
                m.fit(f3_design(train, feats, "ALL"), train["y"].to_numpy(float), off_tr)
                p_all = m.predict(f3_design(ev, feats, "ALL"), off_ev)
                pre = float(np.mean((p_all[train.index] > 1e-3) & (p_all[train.index] < 1 - 1e-3)))
                pdict[mname] = p_all
                models_meta.append(dict(model=mname, family=fam, feature_name=("", ""),
                                        n_train=int(len(train)), n_oos=int(len(oos)),
                                        model_prevalence=pre, W=len(m.w)))
            except Exception as e:
                log(f"{mname} fit failed: {e}")
                continue
        p_oos_full = pdict[mname]
        for w in wins:
            for scope in ["ALL", "NBA", "NCAAB", "NFL", "NHL"]:
                smask = (ev["window"] == w) & (np.ones(len(ev), bool) if scope == "ALL"
                                                else (ev["sport"].astype(str) == scope))
                te = ev[smask & ev["date_et"].isin(oos_dates)].copy()
                if len(te) < MIN_CELL_N or te["gid"].nunique() < 2 or te["date_et"].nunique() < 2:
                    tests_local.append(dict(id=f"F3|{scope}|{w}|{mname}", part="f3", kind="model",
                                           family=fam, fold="F3", sport=scope, model=mname,
                                           window=w, n=int(len(te)), status="skipped_low_n"))
                    continue
                p_te = p_oos_full[te.index.to_numpy()]
                rec = f3_metrics_rec(f"F3|{scope}|{w}|{mname}", mname, scope, w, te,
                                     p_te, family=fam,
                                     extra=dict(n_train=int(len(train)),
                                                feature_name=(mname if fam == "f3_creative" else ""),
                                                oos_dates=sorted(oos_dates),
                                                train_max_date=train["date_et"].max()))
                tests_local.append(rec)
                if w == PRIMARY_WINDOW and scope == "ALL" and mname in ("M_KAL_CORE", "M_KAL_CRE"):
                    pred_parts.append(pd.DataFrame({
                        "part": "f3", "fold": "F3", "sport": te["sport"].astype(str).to_numpy(),
                        "season": "2026-27", "date": te["date_et"].astype(str).to_numpy(),
                        "gid": te["gid"].astype(str).to_numpy(),
                        "ticker": te["ticker"].astype(str).to_numpy(),
                        "series": te["series"].astype(str).to_numpy(),
                        "window": te["window"].astype(str).to_numpy(),
                        "model": mname, "market": te["market"].astype(str).to_numpy(),
                        "line": te["line"].to_numpy(float), "p_model": p_te,
                        "p_market": te["mid"].to_numpy(float),
                        "p_mid": te["mid"].to_numpy(float),
                        "p_close": te["mid"].to_numpy(float),
                        "outcome": te["y"].to_numpy(float),
                        "yes_ask": te["ya"].to_numpy(float),
                        "no_ask": te["no_ask"].to_numpy(float),
                        "spread": te["spread"].to_numpy(float),
                        "split": "OOS"}))
        log(f"{mname} evaluated OOS rows={len(oos):,}")
    # F3 ROI arms with real Kalshi asks at exact ceil taker fee
    pcre = pdict.get("M_KAL_CRE")
    if pcre is not None:
        def _f3_roi(label, win, scope, arm, rule):
            t = ev[(ev["window"] == win) & ev["date_et"].isin(oos_dates)].copy()
            if scope != "ALL":
                t = t[t["sport"].astype(str) == scope].copy()
            if len(t) < MIN_CELL_N:
                roi_arms.append(dict(id=label, part="f3", kind="roi", family="f3_roi",
                                     fold="F3", sport=scope, window=win, arm=arm, rule=rule,
                                     n=int(len(t)), status="skipped_low_n"))
                return
            tr = ev[(ev["window"] == win) & ev["date_et"].isin(train_dates) & (ev["spread"] <= 0.03)].copy()
            if len(tr) < MIN_TRAIN:
                tr = ev[(ev["window"] == win) & ev["date_et"].isin(train_dates)].copy()
            steam_thr = float(np.nanquantile(np.abs(tr["kal_steam"].to_numpy(float)), 0.75)) if len(tr) else 0.0
            xtr = tr[(tr["has_xline"] == 1)]
            x_thr = float(np.nanquantile(xtr["xline_mid_std"].to_numpy(float), 0.75)) if len(xtr) >= MIN_CELL_N else 0.0
            p = pcre[t.index.to_numpy()]
            ya = t["ya"].to_numpy(float)
            na = t["no_ask"].to_numpy(float)
            fee_y = taker_fee(ya)
            fee_n = taker_fee(na)
            edge_y = p - ya - fee_y
            edge_n = (1.0 - p) - na - fee_n
            tight = t["spread"].to_numpy(float) <= 0.03
            steam_sig = np.abs(t["kal_steam"].to_numpy(float)) >= steam_thr
            x_sig = (t["has_xline"].to_numpy(float) >= 1) & (t["xline_mid_std"].to_numpy(float) >= x_thr)
            if arm.startswith("STEAM"):
                side_yes = t["kal_steam"].to_numpy(float) > 0 if arm == "STEAM_CONT" else t["kal_steam"].to_numpy(float) <= 0
                cond = tight & steam_sig
            elif arm == "XLINE_CONT":
                side_yes = t["kal_steam"].to_numpy(float) > 0
                cond = tight & steam_sig & x_sig
            else:
                side_yes = edge_y >= edge_n
                cond = tight & steam_sig & x_sig & (np.maximum(edge_y, edge_n) >= 0.03)
            active = cond & np.isfinite(ya) & np.isfinite(na) & (ya > 0) & (ya < 1) & (na > 0) & (na < 1)
            if active.sum() < MIN_CELL_N:
                roi_arms.append(dict(id=label, part="f3", kind="roi", family="f3_roi",
                                     fold="F3", sport=scope, window=win, arm=arm, rule=rule,
                                     n=int(active.sum()), steam_threshold=steam_thr,
                                     xline_threshold=x_thr, status="skipped_low_n"))
                return
            price = np.where(side_yes, ya, na)[active]
            fee = np.where(side_yes, fee_y, fee_n)[active]
            hit = np.where(side_yes, t["y"].to_numpy(float), 1.0 - t["y"].to_numpy(float))[active]
            profit = hit - price - fee
            cost = price + fee
            r = boot_roi(profit, cost, t["gid"].astype(str).to_numpy()[active],
                         t["date_et"].astype(str).to_numpy()[active],
                         seed=next_seed(), B=B_BOOT)
            rec = dict(id=label, part="f3", kind="roi", family="f3_roi", fold="F3",
                       sport=scope, window=win, arm=arm, rule=rule,
                       n=int(active.sum()), n_games=int(t.loc[active, "gid"].nunique()),
                       n_dates=int(t.loc[active, "date_et"].nunique()),
                       steam_threshold=steam_thr, xline_threshold=x_thr,
                       roi=r["roi"], cost_sum=r["cost_sum"], profit_sum=r["profit_sum"],
                       hit_rate=float(hit.mean()), avg_price=float(price.mean()),
                       avg_fee=float(fee.mean()), ci_gid=r["ci_gid"], ci_date=r["ci_date"],
                       p_value=r["p_le0_cons"], price_is_kalshi=True, status="ok",
                       rule_text=(f"{rule}; spread<=0.03; |kal_steam|>=train_q75({steam_thr:.6f}) "
                                  f"({'xline_mid_std>=train_q75(' + format(x_thr, '.6f') + ') & ' if arm in ('XLINE_CONT','MODEL_EDGE_3C') else ''}"
                                  f"post-fee best edge>=0.03 for MODEL_EDGE_3C)"))
            roi_arms.append(rec)
            tests_local.append(rec)
        for win in WINDOW_NAMES:
            _f3_roi(f"F3_STEAM_CONT_{win}", win, "ALL", "STEAM_CONT", "steam_direction YES if move>0 else NO")
            _f3_roi(f"F3_STEAM_FADE_{win}", win, "ALL", "STEAM_FADE", "fade steam YES if move<=0 else NO")
            _f3_roi(f"F3_XLINE_CONT_{win}", win, "ALL", "XLINE_CONT", "steam direction + cross-alt-line dispersion")
            _f3_roi(f"F3_MODEL_EDGE_3C_{win}", win, "ALL", "MODEL_EDGE_3C", "model edge >= 0.03 both sides")
        for sport in ["NBA", "NCAAB", "NHL", "NFL"]:
            _f3_roi(f"F3_STEAM_CONT_{PRIMARY_WINDOW}_{sport}", PRIMARY_WINDOW, sport,
                    "STEAM_CONT", "primary-window per-sport steam continuation")
            _f3_roi(f"F3_MODEL_EDGE_3C_{PRIMARY_WINDOW}_{sport}", PRIMARY_WINDOW, sport,
                    "MODEL_EDGE_3C", "primary-window per-sport model edge")
        log(f"F3 ROI arms evaluated={len(roi_arms)}")
    cov = {}
    for sp, z in ev.groupby("sport"):
        cov[str(sp)] = dict(rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                            games=int(z["gid"].nunique()),
                            dates=int(z["date_et"].nunique()),
                            primary_rows=int((z["window"] == PRIMARY_WINDOW).sum()))
    return dict(panel_rows=int(len(ev)), oos_rows=int(len(oos)), oos_dates=oos_dates,
                train_dates=train_dates, models=models_meta, tests=tests_local,
                pred_parts=pred_parts, roi_arms=roi_arms, coverage=cov, error=None)

def run_maker_sim(B=B_BOOT):
    log("running maker_fill_simulator diagnostics on shadow_sim ...")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", cells=[], shadow_dates=[], diagnostic_only=True,
                    maker_claim_allowed=False)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"maker simulator load failed: {e}")
        return dict(error=str(e), cells=[], shadow_dates=[], diagnostic_only=True,
                    maker_claim_allowed=False)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["gid"] = sh["gid"].astype(str)
    sh["slate_date"] = sh["slate_date"].astype(str)
    cells_out = []
    cell_defs = [("ALL", np.ones(len(sh), bool))]
    for sp in sorted(sh["sport"].astype(str).unique().tolist()):
        cell_defs.append((f"sport:{sp}", (sh["sport"].astype(str) == sp).to_numpy()))
    for side in ["yes", "no"]:
        cell_defs.append((f"side:{side}", (sh["side_l"] == side).to_numpy()))
    for tag, lo, hi in [("spread<=1c", 0.0, 0.011), ("spread:2c", 0.011, 0.021),
                        ("spread:3-5c", 0.021, 0.0501)]:
        cell_defs.append((tag, ((sh["spread"].to_numpy(float) >= lo) &
                                (sh["spread"].to_numpy(float) <= hi))))
    for cname, mask in cell_defs:
        sub = sh[mask].copy()
        if len(sub) < MIN_CELL_N:
            continue
        for lim_col, fill_col, ltag in [("L_bid", "fill_bid", "bid"),
                                        ("L_1c", "fill_1c", "bid1c")]:
            try:
                st = ms.cell_stats(sub, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            except Exception as e:
                log(f"maker cell {cname}/{ltag} failed: {e}")
                continue
            if st is None:
                continue
            pt = st["point"]
            pv = (st.get("ci_gid") or {}).get("p_roi_fill_pos")
            rec = dict(id=f"MAKER|{cname}|{ltag}", part="f3", kind="maker",
                       family="maker_diag", cell=cname, limit=ltag,
                       n=int(pt.get("n", 0)), n_fill=int(pt.get("n_fill", 0) or 0),
                       n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                       fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                       y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                       roi_fill_ceil=pt.get("roi_fill_ceil"),
                       ci_gid_roi=(st.get("ci_gid") or {}).get("roi_fill_ceil"),
                       ci_date_roi=(st.get("ci_date") or {}).get("roi_fill_ceil"),
                       ci_gid_adverse=(st.get("ci_gid") or {}).get("adverse_vs_all"),
                       p_value=float(pv) if pv is not None else None, status="ok")
            cells_out.append(rec)
            if rec["p_value"] is not None:
                TESTS.append(rec)
    sdates = sorted(sh["slate_date"].astype(str).unique().tolist())
    log(f"maker cells={len(cells_out)} shadow_rows={len(sh)} dates={len(sdates)}")
    return dict(cells=cells_out, shadow_cache_rows=int(len(sh)), shadow_dates=sdates,
                diagnostic_only=bool(len(sdates) < 15), maker_claim_allowed=False,
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask<=L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil; shadow cache covers "
                      "10 ET dates (<15) -> diagnostic only, never sole basis for EDGE."))


def run_frozen_eval(primary_preds):
    log("running frozen_evaluator + blind_recompute on primary F3 CRE T2_30 OOS ...")
    fsum = dict(preds_rows=0, variant="F3_M_KAL_CRE_T2_30_ALL_OOS",
                guidance=("F3 Dec-2026 real Kalshi yes asks at entry; p_model=M_KAL_CRE; "
                          "p_market=real yes ask; p_close=quote mid; taker exact fee"))
    blind = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if primary_preds is None or len(primary_preds) < 20:
            fsum["error"] = "insufficient primary OOS rows"
            return fsum, blind
        p = primary_preds.copy()
        final = pd.DataFrame({
            "p_model": pd.to_numeric(p["p_model"], errors="coerce").astype(float),
            "p_market": pd.to_numeric(p["yes_ask"], errors="coerce").astype(float),
            "outcome": pd.to_numeric(p["outcome"], errors="coerce").astype(int),
            "date": p["date"].astype(str), "gid": p["gid"].astype(str),
            "ticker": p["ticker"].astype(str), "series": p["series"].astype(str),
            "market": p["market"].astype(str),
            "line": pd.to_numeric(p["line"], errors="coerce"),
            "window": p["window"].astype(str), "model": p["model"].astype(str),
            "mid_entry": pd.to_numeric(p["p_mid"], errors="coerce").astype(float),
            "p_close": pd.to_numeric(p["p_close"], errors="coerce").astype(float),
            "yes_ask": pd.to_numeric(p["yes_ask"], errors="coerce").astype(float),
            "no_ask": pd.to_numeric(p["no_ask"], errors="coerce").astype(float),
            "split": "F3"})
        final = final[np.isfinite(final["p_model"]) & np.isfinite(final["p_market"])
                      & final["outcome"].isin([0, 1])].reset_index(drop=True)
        fsum["preds_rows"] = int(len(final))
        final.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq719_cross_book_dispersion_filter",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "20", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = (json.loads(br.stdout) if br.stdout.strip().startswith("{") else
                      {"result": "UNPARSED", "stdout": br.stdout[-800:],
                       "stderr": br.stderr[-400:], "code": br.returncode})
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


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
    log(f"global multiplicity applied to {n_fin} finite p-value tests of {len(TESTS)} records")
    return n_fin


def _sig_ci(rec, fields):
    for f in fields:
        ci = rec.get(f)
        if not (isinstance(ci, (list, tuple)) and len(ci) == 2
                and isinstance(ci[0], (int, float)) and isinstance(ci[1], (int, float))
                and ci[1] < 0):
            return False
    return (rec.get("p_value") is not None and rec["p_value"] < 0.05)


def evaluate_gates(hm, f3, maker, frozen, blind):
    byid = {t.get("id"): t for t in TESTS}
    hist_filter = [byid.get(f"HIST|ALL|{f}|M_HIST_FILTER") for f in ["F1", "F2"]]
    hist_f1_ok = bool(hist_filter[0] and _sig_ci(hist_filter[0],
        ["ci_gid_brier", "ci_date_brier", "ci_gid_ll", "ci_date_ll"]))
    hist_f2_ok = bool(hist_filter[1] and _sig_ci(hist_filter[1],
        ["ci_gid_brier", "ci_date_brier", "ci_gid_ll", "ci_date_ll"]))
    hist_filter_pass = bool(hist_f1_ok and hist_f2_ok)
    rec_nba = {f: byid.get(f"HIST|NBA|{f}|M_HIST_FILTER") for f in ["F1", "F2"]}
    hist_nba_ok = bool(all(r and _sig_ci(r, ["ci_gid_brier", "ci_date_brier",
                                             "ci_gid_ll", "ci_date_ll"])
                            for r in rec_nba.values()))
    # NCAAB secondary information
    nrecs = [byid.get(f"NCAAB|ALL|NCAAB_F{i}") for i in (1, 2, 3)]
    ncaab_beats = any(r and _sig_ci(r, ["ci_gid_brier", "ci_date_brier",
                                        "ci_gid_ll", "ci_date_ll"]) for r in nrecs if r)
    # F3 primary strong gate: both market baselines mid and ask, game and date clusters
    f3core = byid.get("F3|ALL|T2_30|M_KAL_CRE")
    f3_primary_pass = bool(f3core and _sig_ci(f3core, [
        "ci_gid_brier_mid", "ci_date_brier_mid", "ci_gid_ll_mid", "ci_date_ll_mid",
        "ci_gid_brier_ask", "ci_date_brier_ask", "ci_gid_ll_ask", "ci_date_ll_ask"]))
    f3_core_pass = bool(byid.get("F3|ALL|T2_30|M_KAL_CORE")
                        and _sig_ci(byid["F3|ALL|T2_30|M_KAL_CORE"], [
                            "ci_gid_brier_mid", "ci_date_brier_mid",
                            "ci_gid_ll_mid", "ci_date_ll_mid",
                            "ci_gid_brier_ask", "ci_date_brier_ask",
                            "ci_gid_ll_ask", "ci_date_ll_ask"]))
    # F3 filtered ROI: primary-window tight-spread filtered arms
    roi_ids = [f"F3_STEAM_CONT_{PRIMARY_WINDOW}", f"F3_XLINE_CONT_{PRIMARY_WINDOW}",
               f"F3_MODEL_EDGE_3C_{PRIMARY_WINDOW}"]
    roi_any, roi_meta = False, []
    for rid in roi_ids:
        r = byid.get(rid)
        if not r or r.get("status") != "ok":
            continue
        ok_ci = all(isinstance(r.get(k), (list, tuple)) and len(r[k]) == 2
                    and isinstance(r[k][0], (int, float)) and r[k][0] > 0
                    for k in ["ci_gid", "ci_date"])
        ok_p = r.get("p_value") is not None and r["p_value"] < 0.05
        ok_q = r.get("q_bh") is not None and r["q_bh"] < 0.05 and r.get("q_holm") is not None and r["q_holm"] < 0.05
        roi_meta.append(dict(id=rid, roi=r.get("roi"), ci_gid=r.get("ci_gid"),
                             ci_date=r.get("ci_date"), p_value=r.get("p_value"),
                             q_bh=r.get("q_bh"), q_holm=r.get("q_holm"),
                             pass_ci_p=bool(ok_ci and ok_p), pass_global=bool(ok_ci and ok_p and ok_q)))
        roi_any = roi_any or bool(ok_ci and ok_p and ok_q)
    f3_filter_roi_pass = bool(roi_any)
    # genuine F3 cross-book dispersion cannot be built: no independent books
    # after 2026-10-21, and NCAAB 2027 has only DraftKings variants.
    direct_f3_available = False
    gates = {
        "hist_filter_F1_ALL_pass": hist_f1_ok,
        "hist_filter_F2_ALL_pass": hist_f2_ok,
        "hist_filter_ALL_pass": hist_filter_pass,
        "hist_filter_NBA_both_pass_info": hist_nba_ok,
        "ncaab_wf_beats_close_info": bool(ncaab_beats),
        "f3_primary_M_KAL_CRE_T2_30_ALL_both_mid_ask_pass": f3_primary_pass,
        "f3_primary_M_KAL_CORE_T2_30_ALL_both_mid_ask_pass_info": f3_core_pass,
        "f3_filtered_ROI_primary_pass": f3_filter_roi_pass,
        "f3_direct_cross_book_dispersion_available": direct_f3_available,
        "frozen_eval_ok": bool(frozen and not frozen.get("error") and frozen.get("metrics")),
        "blind_recompute_ok": bool(blind and (blind.get("reproduction_ok") is True
                                             or str(blind.get("result", "")).lower() in
                                             ("ok", "pass", "passed", "match", "promote_ok"))),
        "maker_claim_allowed": False,
    }
    gates["edge_eligible_all"] = bool(
        hist_filter_pass and f3_primary_pass and f3_filter_roi_pass and direct_f3_available
        and gates["frozen_eval_ok"] and gates["blind_recompute_ok"])
    gates["roi_detail"] = roi_meta
    verdict = "EDGE" if gates["edge_eligible_all"] else "NO EDGE"
    reason = ("Fail-closed NO EDGE: genuine F3 direct cross-book dispersion unavailable "
              "(odds history ends 2026-10-21; Dec-2026 NCAAB has only DraftKings variants)."
              if not direct_f3_available else
              ("Fail-closed NO EDGE: one or more formal gates failed."
               if not gates["edge_eligible_all"] else "All predeclared gates passed."))
    return dict(verdict=verdict, reason=reason, gates=gates,
                hist_filter_records=hist_filter, f3_primary_record=f3core,
                hist_nba_records=list(rec_nba.values()))

def _row_hist(t):
    return [t.get("id"), t.get("fold"), t.get("sport"), t.get("model"), t.get("n"),
            t.get("n_games"), t.get("n_dates"), fmt(t.get("brier_model")),
            fmt(t.get("d_brier_close")), fmt_ci(t.get("ci_gid_brier")),
            fmt_ci(t.get("ci_date_brier")), fmt(t.get("d_ll_close")),
            fmt_ci(t.get("ci_gid_ll")), fmt(t.get("p_value")), fmt(t.get("q_bh"))]


def _row_f3(t):
    return [t.get("id"), t.get("sport"), t.get("window"), t.get("model"), t.get("n"),
            t.get("n_games"), t.get("n_dates"), fmt(t.get("brier_model")),
            fmt(t.get("d_brier_mid")), fmt_ci(t.get("ci_gid_brier_mid")),
            fmt(t.get("d_brier_ask")), fmt_ci(t.get("ci_gid_brier_ask")),
            fmt(t.get("p_value")), fmt(t.get("q_bh"))]


def _row_roi(t):
    return [t.get("id"), t.get("window"), t.get("sport"), t.get("arm"), t.get("n"),
            fmt(t.get("roi")), fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")),
            fmt(t.get("p_value")), fmt(t.get("q_bh")), fmt(t.get("q_holm")),
            t.get("price_is_kalshi")]


def render_report(info):
    gates = info["gates"]
    byid = {t.get("id"): t for t in TESTS}
    f3 = info["f3"]
    hm = info["hist"]
    nc = info["ncaab"]
    mk = info["maker"]
    fz = info["frozen"]
    bl = info["blind"]
    lines = []
    lines.append(f"# {STUDY}: Cross-book dispersion, overround and sharp-steam filter for tight Kalshi entry windows")
    lines.append("")
    lines.append(f"**Verdict: {info['verdict']}.** {info['reason']}")
    lines.append("")
    lines.append("Research-only audit. No live APIs, no orders, no secrets, no database writes, "
                 "no git commit/push. All files were written only inside `research/freebuff_runs/`.")
    lines.append("")
    lines.append("## 1. Executive summary and promotion gate")
    lines.append("")
    lines.append("- The study asked whether conditioning entry on historical cross-book dispersion, "
                 "overround and sharp-vs-soft steam, and then requiring tight Kalshi spreads, "
                 "produces post-fee OOS ROI above market baselines.")
    lines.append("- Historical real-vig F1/F2 models were trained chronologically and compared with "
                 "the no-vig consensus closing baseline `B1_market_close`; F3 used real Dec-2026 "
                 "Kalshi asks with exact taker fee and compared with both mid and ask baselines.")
    lines.append("- The genuine F3 direct cross-book dispersion gate is unavailable: historical odds "
                 "end at `2026-10-21`, while F3 starts at `2026-12-03`, and the 2027 NCAAB overlap "
                 "has only DraftKings / DraftKings Live Odds variants rather than independent books. "
                 "The study therefore fails closed to `NO EDGE`; the F3 cross-alt-line proxy is "
                 "reported only as a Kalshi-internal substitute, not a substitute gate variable.")
    lines.append("- The banned `fs_parlay_legs.parquet` `translated_main_fair` rows were not used "
                 "(audit count `631,421`, used `0`).")
    lines.append(f"- Final verdict from all predeclared gates: **{info['verdict']}**.")
    lines.append("")
    lines.append("### Predeclared gates")
    gfin = "\n".join([f"- `{k}`: `{v}`" for k, v in gates.items()
                      if k != "roi_detail" and not isinstance(v, (dict, list))])
    lines.append(gfin)
    lines.append("")
    lines.append("Gate detail for primary F3 filtered ROI arms:")
    for r in gates.get("roi_detail", []):
        lines.append(f"- `{r['id']}`: ROI={fmt(r['roi'])}, CI gid={fmt_ci(r['ci_gid'])}, "
                     f"CI date={fmt_ci(r['ci_date'])}, p={fmt(r['p_value'])}, "
                     f"q_bh={fmt(r['q_bh'])}, q_holm={fmt(r['q_holm'])}, "
                     f"ci/p pass={r['pass_ci_p']}, global multiplicity pass={r['pass_global']}")
    lines.append("")
    lines.append("## 2. Data, ET alignment, excluded dates and fee convention")
    lines.append("")
    lines.append("- All calendar/date joins were performed after converting UTC timestamps to "
                 "`America/New_York` ET slate date. November 28-29, 2026 (`2026-11-28`, "
                 "`2026-11-29`) were excluded.")
    lines.append("- Exact fee convention: taker rate `0.07`; per-contract fee = "
                 "`ceil(7 * p * (1 - p)) / 100` dollars. All Kalshi ROI is post-fee at real asks.")
    lines.append("- `odds_quotes.parquet` audit: fast real-vig panel has 689,912 rows, zero duplicate "
                 "rows on `(sport_s,event_id,market,line,player_l,st,book)`, `age_h<=0` rows=5,205, "
                 "`age_h` null=0, 13 books; season `2026-27` rows (15,297) are excluded from historical folds.")
    lines.append(f"- Historical real-vig outcomes by sport: `{hm['outcome_info']['by_sport']}`; by season: "
                 f"`{hm['outcome_info']['by_season']}`; by price source: `{hm['outcome_info']['by_source']}`.")
    lines.append(f"- Historical fold panels: `{[(m['fold'], m['n_rows'], m['true_lag_share']) for m in hm['folds']]}`.")
    lines.append("- The NBA market translation maps `ast->player_assists`, `pts->player_points`, "
                 "`reb->player_rebounds`, `tpm->player_threes`; NFL/NHL market names already match. "
                 "After translation NBA joins `73,146/73,146`, NFL `40,766/40,766`, NHL `10,051/10,051`.")
    lines.append("")
    lines.append("### Causal sharp-book roles and overround ranking")
    lines.append("")
    for fname, rr in sorted(hm.get("book_roles", {}).items()):
        top = sorted(rr["book_median_overround"].items(), key=lambda kv: kv[1])[:4]
        lines.append(f"- `{fname}` train seasons `{rr['train_seasons']}`: sharp books "
                     f"`{rr['sharp_books']}`; lowest median overround `{top}`.")
    lines.append("")
    lines.append("### F3 coverage and lead-time windows")
    lines.append("")
    lines.append(f"- F3 quote_time_log panel: total entry rows `{f3.get('panel_rows')}`, "
                 f"OOS rows `{f3.get('oos_rows')}`, train dates `{f3.get('train_dates')}`, "
                 f"OOS dates `{f3.get('oos_dates')}`.")
    lines.append(f"- F3 coverage by sport: `{f3.get('coverage')}`.")
    lines.append("- F3 windows: `T12_6` = [360,720] min, `T6_2` = [120,360], "
                 "`T2_30` = [30,120] (primary), `T30_0` = [0,30]; bid/ask valid and spread <= 0.05.")
    lines.append("- F3 cross-alt-line dispersion is a Kalshi-internal proxy at exact shared snapshot "
                 "timestamps; it is not independent cross-book dispersion.")
    lines.append("")
    lines.append("## 3. Methods")
    lines.append("")
    lines.append("- Historical models use `OffsetLogit` with fixed logit-offset and L2 regularization; "
                 "folds are F1 train `2023-24` -> test `2024-25`, F2 train `2023-24..2024-25` -> "
                 "test `2025-26`, chronological and zero event/gid overlap enforced.")
    lines.append("- Historical entry = last pre-tip snapshot with `mt>60` if one exists, else last "
                 "pre-tip snapshot; historical close = last pre-tip snapshot (`min mt`). This handles "
                 "the 2023-24 sparse early-window limitation; the true entry/close lag share is reported above.")
    lines.append("- Historical core features: `" + ", ".join(HIST_CORE) + "`.")
    lines.append("- Creative historical variables: `xline_p_std` (CV1), `ss_ovr_gap` (CV2), "
                 "`steam_recent` (CV3); each was added alone to `HIST_CORE` and evaluated OOS.")
    lines.append("- `M_HIST_FILTER` filters on train-derived q70 thresholds for `disp_std` and "
                 "`abs_ss_gap` with `has_soft>=1`; thresholds are fit only on the training fold.")
    lines.append("- F3 core features: `" + ", ".join(F3_CORE) + "`; CRE adds "
                 "`xline_mid_std`, `overround_excess`, `steam_recent`.")
    lines.append("- F3 models fit on all pre-tightening windows of chronological training dates and "
                 "are scored OOS on the final five ET dates; all model tests use both mid and ask "
                 "market baselines and both gid and date clustered bootstraps.")
    lines.append("- F3 ROI arms use exact Kalshi ask, exact ceil fee, and chosen YES/NO side; "
                 "`STEAM_CONT` bets the steam direction, `STEAM_FADE` fades it, `XLINE_CONT` "
                 "requires cross-alt-line dispersion, and `MODEL_EDGE_3C` requires tight spread, "
                 "steam, cross-alt-line dispersion and >=0.03 post-fee model edge. All primary-window "
                 "filtered arms are in the global and family BH/Holm adjustments.")
    lines.append("- Inference: `B=2000` clustered bootstrap by game and ET date; global BH and Holm "
                 "across all finite-p tests; frozen evaluator and blind recomputation on the primary "
                 "F3 OOS predictions. No claim is promoted without CI and multiplicity control.")
    lines.append("- NCAAB secondary work uses chronological WF folds `2024->2025`, `2024-25->2026`, "
                 "`2024-25-26->2027`, and reports coverage limitations.")
    lines.append("")
    lines.append("## 4. Results")
    lines.append("")
    lines.append("### 4.1 Historical F1/F2 OOS model results vs B1_market_close")
    lines.append("")
    ht = [t for t in hm["tests"] if t.get("kind") == "model"]
    order = {"M_HIST_CORE": 0, "M_HIST_CRE": 1, "M_HIST_FILTER": 2, "M_HIST_CV1_XLINE": 3,
             "M_HIST_CV2_OVRGAP": 4, "M_HIST_CV3_STEAMREC": 5}
    ht = sorted(ht, key=lambda t: (t.get("fold", ""), t.get("sport", ""),
                                   order.get(t.get("model"), 9)))
    hrows = [[t.get("id"), t.get("fold"), t.get("sport"), t.get("model"), t.get("n"),
              t.get("n_games"), t.get("n_dates"), fmt(t.get("brier_model")),
              fmt(t.get("d_brier_close")), fmt_ci(t.get("ci_gid_brier")),
              fmt_ci(t.get("ci_date_brier")), fmt(t.get("d_ll_close")),
              fmt_ci(t.get("ci_gid_ll")), fmt(t.get("p_value")), fmt(t.get("q_bh"))]
             for t in ht]
    if hrows:
        lines.append(md_table(["id", "fold", "sport", "model", "n", "games", "dates",
                               "Brier model", "dBr close", "CI gid dBr", "CI date dBr",
                               "dLL close", "CI gid dLL", "p", "q_bh"], hrows))
    else:
        lines.append("No historical model rows were available.")
    lines.append("")
    lines.append("Historical post-fee YES-only ROI proxy (consensus_main/book_contract ask + exact "
                 "Kalshi fee; descriptive only, never Kalshi-executable and never used for EDGE):")
    hroi = [t for t in TESTS if t.get("id", "").startswith("HIST_ROI_PROXY")]
    lines.append(md_table(["id", "sport", "n", "ROI", "CI gid", "CI date", "p", "price_is_kalshi"],
                          [_row_roi(t) for t in hroi]) if hroi else "None.")
    lines.append("")
    lines.append("### 4.2 NCAAB chronological WF secondary results")
    lines.append("")
    lines.append(f"Coverage: `{nc.get('season_coverage')}`.")
    nrows = [[t.get("id"), t.get("fold"), t.get("sport"), t.get("n"), t.get("n_games"),
              t.get("n_dates"), fmt(t.get("brier_model")), fmt(t.get("d_brier_close")),
              fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")),
              fmt(t.get("d_ll_close")), fmt_ci(t.get("ci_gid_ll")),
              fmt(t.get("p_value")), fmt(t.get("q_bh"))]
             for t in nc.get("tests", []) if t.get("status") == "ok"]
    if nrows:
        lines.append(md_table(["id", "fold", "sport", "n", "games", "dates", "Brier model",
                               "dBr close", "CI gid dBr", "CI date dBr", "dLL close",
                               "CI gid dLL", "p", "q_bh"], nrows))
    else:
        lines.append("No NCAAB model rows met minimum n.")
    lines.append("")
    lines.append("### 4.3 F3 Kalshi OOS model results")
    lines.append("")
    f3order = {w: i for i, w in enumerate(WINDOW_NAMES)}
    ft = [t for t in f3["tests"] if t.get("kind") == "model" and t.get("status") == "ok"
          and (t.get("window") == PRIMARY_WINDOW or t.get("scope") in ("ALL", "NBA"))]
    ft = sorted(ft, key=lambda t: (t.get("window", ""), t.get("sport", ""), t.get("model", "")))
    if ft:
        lines.append(md_table(["id", "sport", "window", "model", "n", "games", "dates",
                               "Brier model", "dBr mid", "CI gid dBr mid", "dBr ask",
                               "CI gid dBr ask", "p", "q_bh"], [_row_f3(t) for t in ft]))
    else:
        lines.append("No F3 model rows met minimum n.")
    lines.append("")
    lines.append("### 4.4 F3 Kalshi post-fee ROI arms")
    lines.append("")
    roisok = [t for t in f3.get("roi_arms", []) if t.get("status") == "ok"]
    if roisok:
        lines.append(md_table(["id", "window", "sport", "arm", "n", "ROI", "CI gid", "CI date",
                               "p", "q_bh", "q_holm", "price_is_kalshi"],
                              [_row_roi(t) for t in roisok]))
    else:
        lines.append("No F3 ROI arm met minimum n.")
    skipped = [t.get("id") for t in f3.get("roi_arms", []) if t.get("status") != "ok"]
    if skipped:
        lines.append(f"Skipped ROI arms (low n): `{skipped}`.")
    lines.append("")
    lines.append("### 4.5 Frozen evaluator and blind recomputation")
    lines.append("")
    lines.append(f"- Frozen evaluator: `{fz}`.")
    lines.append(f"- Blind recomputation: `{bl}`.")
    lines.append("")
    lines.append("### 4.6 Maker diagnostic")
    lines.append("")
    lines.append(f"- `maker_claim_allowed=False`; shadow dates `{mk.get('shadow_dates')}` "
                 f"(<15 dates) and cache rows `{mk.get('shadow_cache_rows')}`; "
                 f"diagnostic cells `{len(mk.get('cells', []))}`; note: {mk.get('note')}.")
    lines.append("- No maker-priced claim is made and maker diagnostics cannot promote EDGE.")
    lines.append("")
    lines.append("## 5. Interpretation, strongest counterargument and limitations")
    lines.append("")
    lines.append("- Strongest counterargument: a Kalshi-internal cross-alt-line dispersion and steam "
                 "proxy could appear to identify lag windows even without cross-book quotes. This is "
                 "rejected as decisive evidence because the predeclared independent cross-book "
                 "dispersion gate is absent for F3 and the historical entry-to-close window is a "
                 "different microstructure than actual Kalshi quote-to-close trading.")
    lines.append("- The historical models are real-vig `consensus_main` / `book_contract` tests, not "
                 "Kalshi executable ROI: the post-fee historical ROI proxy is descriptive only and "
                 "must not be presented as a Kalshi edge.")
    lines.append("- F3 direct cross-book dispersion is unavailable after `2026-10-21`; only "
                 "Kalshi-internal cross-alt-line dispersion is observed. Therefore this study is "
                 "fail-closed for the full hypothesis.")
    lines.append("- The NCAAB source has genuine multi-book closing quotes only in 2024; 2025 has one "
                 "book, 2026 has DraftKings variants plus one ESPN book, and 2027 has only DraftKings "
                 "variants. NCAAB WF is secondary and cannot rescue the primary gate.")
    lines.append("- The maker simulator shadow cache has fewer than 15 ET dates; any maker result is "
                 "diagnostic only and no maker claim or ROI is promoted.")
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
    lines.append(f"- `{STEM}.json` (machine-readable metrics and audits)")
    lines.append(f"- `{STEM}_preds.csv` (OOS predictions with required columns `p_model,p_market,outcome,date,gid`)")
    lines.append(f"- `{STEM}.md` (this report)")
    lines.append("- `MASTER_FINDINGS.md` (append-only verified summary)")
    lines.append("")
    return "\n".join(lines) + "\n"

def _git_tracked(path):
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                       cwd=str(ROOT), capture_output=True, text=True)
    return r.returncode == 0


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def _master_block(info):
    hm, f3, gates = info["hist"], info["f3"], info["gates"]
    byid = {t.get("id"): t for t in TESTS}
    f1 = byid.get("HIST|ALL|F1|M_HIST_FILTER")
    f2 = byid.get("HIST|ALL|F2|M_HIST_FILTER")
    f3r = byid.get("F3|ALL|T2_30|M_KAL_CRE")
    rois = {r["id"]: r for r in f3.get("roi_arms", []) if r.get("status") == "ok"}
    prim_roi = [r for k, r in rois.items() if k in
                (f"F3_STEAM_CONT_{PRIMARY_WINDOW}", f"F3_XLINE_CONT_{PRIMARY_WINDOW}",
                 f"F3_MODEL_EDGE_3C_{PRIMARY_WINDOW}")]
    def sq(rec):
        return ("missing" if not rec else
                f"n={rec.get('n')}, dBr={fmt(rec.get('d_brier_close'))} "
                f"CIgid={fmt_ci(rec.get('ci_gid_brier'))}, dLL={fmt(rec.get('d_ll_close'))}, "
                f"q_bh={fmt(rec.get('q_bh'))}")
    def sr(r):
        return (f"{r['id']} n={r['n']} ROI={fmt(r['roi'])} "
                f"CIgid={fmt_ci(r['ci_gid'])} CIdate={fmt_ci(r['ci_date'])} "
                f"q_bh={fmt(r.get('q_bh'))}")
    return "\n".join([
        "<!-- FBQ-719 verified summary -->",
        f"## FBQ-719 verified summary (2026-12-26) — FBQ-686 child #1: cross-book dispersion / overround / sharp-steam tight Kalshi entry filter",
        f"1. **OOS metric:** Historical real-vig F1 {sq(f1)}; F2 {sq(f2)}. "
        f"F3 primary M_KAL_CRE T2_30 ALL {('missing' if not f3r else 'n=' + str(f3r.get('n')) + ', dBr mid=' + fmt(f3r.get('d_brier_mid')) + ', CIgid mid=' + fmt_ci(f3r.get('ci_gid_brier_mid')) + ', dBr ask=' + fmt(f3r.get('d_brier_ask')) + ', CIgid ask=' + fmt_ci(f3r.get('ci_gid_brier_ask')))}; "
        f"primary filtered ROI: {'; '.join(sr(r) for r in prim_roi) if prim_roi else 'none/none_ok'}.",
        f"2. **95% CI:** `B=2000` gid/ET-date clustered bootstraps; global BH/Holm across all finite-p tests "
        f"({info['multiplicity_n']} tests); primary F3 ROI q_bh/q_holm included; all gates fail-closed because "
        f"direct F3 cross-book dispersion unavailable (historical odds end 2026-10-21; NCAAB 2027 only DraftKings variants).",
        f"3. **Mechanism:** Real-vig book dispersion/overround/sharp-vs-soft moves tested chronologically in F1/F2 "
        f"(`consensus_main` NBA, `book_contract` NFL/NHL; Kalshi asks only F3), with train-only q70 dispersion/gap filter "
        f"and F3 Kalshi spread/overround/steam/cross-alt-line proxy; direct F3 cross-book gate cannot be built in Dec-2026. "
        f"Maker shadow cache has 10 ET dates (<15), diagnostic only; maker_claim_allowed=False.",
        f"4. **Verdict:** {info['verdict']} (fail-closed; EDGE=False); F3 coverage: panel_rows={f3.get('panel_rows')}, "
        f"oos_rows={f3.get('oos_rows')}, oos_dates={f3.get('oos_dates')}, coverage={f3.get('coverage')}; "
        f"translated_main_fair used=0; ET slate dates via America/New_York; Nov 28-29 excluded; exact ceil taker fees; "
        f"no bets/APIs/secrets/live wiring.",
        f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv` in "
        f"`research/freebuff_runs/`; no tracked report overwritten; no git commit/push.",
    ])


def main():
    log("start FBQ-719")
    for out in [OUT_JSON, OUT_MD, OUT_CSV]:
        if _git_tracked(out):
            raise RuntimeError(f"refusing to overwrite tracked report/artifact: {out}")
        out.parent.mkdir(parents=True, exist_ok=True)
    res_map, res_counts = load_results_map()
    log(f"settled results map n={len(res_map):,} counts={res_counts}")
    book, base_snap, prep_info = prep_hist(HERE / "gh018_work/odds_quotes.parquet")
    outcomes, out_info = build_hist_outcomes()
    hm = evaluate_hist(book, base_snap, outcomes)
    hm["tests"] = [t for t in TESTS if t.get("part") == "hist"]
    hm["outcome_info"] = out_info
    hm["prep_info"] = prep_info
    log(f"historical tests so far={len(hm['tests'])}")
    nc = build_ncaab_wf_fast()
    log(f"NCAAB wf folds={len(nc['folds'])} tests={len(nc['tests'])}")
    p_raw = load_f3_panel(res_map)
    f3 = evaluate_f3(p_raw)
    TESTS.extend(f3.get("tests", []))
    log(f"F3 tests so far={len(f3.get('tests', []))} panel_rows={f3.get('panel_rows')} "
        f"oos_rows={f3.get('oos_rows')}")
    maker = run_maker_sim()
    pred_parts = hm.get("pred_parts", []) + f3.get("pred_parts", [])
    all_preds = (pd.concat(pred_parts, ignore_index=True) if pred_parts else
                 pd.DataFrame(columns=["part", "gid", "date", "p_model", "p_market", "outcome"]))
    if len(all_preds):
        all_preds["gid"] = all_preds["gid"].astype(str)
        all_preds["date"] = all_preds["date"].astype(str)
    prim = all_preds[(all_preds.get("part", pd.Series(dtype=str)) == "f3")
                     & (all_preds.get("model", pd.Series(dtype=str)) == "M_KAL_CRE")
                     & (all_preds.get("window", pd.Series(dtype=str)) == PRIMARY_WINDOW)].copy()
    frozen, blind = run_frozen_eval(prim)
    mult_n = apply_multiplicity()
    gates = evaluate_gates(hm, f3, maker, frozen, blind)
    info = dict(study=STUDY, title="FBQ-719 cross-book dispersion overround sharp-steam Kalshi filter",
                verdict=gates["verdict"], reason=gates["reason"], gates=gates["gates"],
                hist=hm, f3=f3, ncaab=nc, maker=maker, frozen=frozen, blind=blind,
                multiplicity_n=mult_n, ts_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                results_counts=res_counts,
                audit=dict(banned_translated_main_fair_rows=631421,
                           translated_main_fair_used=0,
                           no_git_commit_push=True, no_sqlite_writes=True,
                           no_live_apis_or_secrets=True,
                           maker_claim_allowed=False, maker_shadow_dates=len(maker.get("shadow_dates", [])),
                           excluded_dates_et=NOV_EXCL, exact_taker_fee_rate=TAKER,
                           spread_max=SPREAD_MAX, B_BOOT=B_BOOT,
                           direct_f3_cross_book_available=False),
                preds=dict(rows=int(len(all_preds)), by_part=all_preds["part"].value_counts().to_dict() if len(all_preds) else {},
                           required_columns_present=all(c in all_preds.columns for c in ["p_model","p_market","outcome","date","gid"]),
                           csv=str(OUT_CSV.name)))
    # write OOS predictions only after untracked guard
    all_preds.to_csv(OUT_CSV, index=False, na_rep="")
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    md = render_report(info)
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"artifacts written: preds={len(all_preds):,} rows; tests={len(TESTS)}; verdict={info['verdict']}")
    # verify report before MASTER append
    vr = subprocess.run(["python3", str(VERIFY), str(OUT_MD)], cwd=str(ROOT),
                        capture_output=True, text=True)
    ver = dict(rc=int(vr.returncode), stdout=(vr.stdout or "")[-3000:],
               stderr=(vr.stderr or "")[-1000:], cmd=f"python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/{STEM}.md")
    info["verification"] = ver
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    if vr.returncode != 0:
        log(f"verify_study_evidence FAILED rc={vr.returncode}: {(vr.stdout + vr.stderr)[-2000:]}")
        raise SystemExit(2)
    log("verify_study_evidence passed")
    # append verified 5-line summary to MASTER_FINDINGS.md only once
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
        log("MASTER_FINDINGS.md already contains FBQ-719; no append")
    # final JSON includes verifier + append status (still untracked)
    info["master_appended"] = appended
    _write_json(OUT_JSON, dict(info, tests=TESTS))
    log(f"DONE elapsed={time.time() - T0:.1f}s verdict={info['verdict']}")


if __name__ == "__main__":
    main()







