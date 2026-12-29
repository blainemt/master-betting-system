#!/usr/bin/env python3
"""FBQ-712: FBQ-704 Gate 2 child: exact discrete-count inclusive-boundary
point-mass P(X=k) filter on low-count NO props (multi-season F1/F2 + full F3).

Research only. Read-only inputs; no orders, API calls, secrets, DB writes.
All new files stay under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.stats import nbinom

T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
STEM = "fbq712_fbq704_c2_inclusive_boundary_point_mass_no_leg_filter_all_sports"
OUT_JSON = OUT / (STEM + ".json")
OUT_MD = OUT / (STEM + ".md")
OUT_PREDS = OUT / (STEM + ".preds.csv")
OUT_SCRIPT = OUT / (STEM + ".py")
MASTER_APPEND = OUT / "MASTER_FINDINGS_fbq712_append.md"

HIST_LEGS = ROOT / "research" / "freebuff_runs" / "fs_parlay_legs.parquet"
BASE = ROOT / "research" / "freebuff_runs" / "fs_nba_base.parquet"
ODDS_DB = ROOT / "data" / "odds_hist.db"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
F3_LOG_GLOB = ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet"

LOW_MARKETS = {"ast", "reb", "tpm", "player_points", "player_shots_on_goal",
                "player_receptions", "player_reception_yds"}
BASE_MARKET = {"ast": "player_assists", "reb": "player_rebounds",
                "tpm": "player_threes", "player_points": "player_points"}
F3_SERIES = {"KXNBA3PT": "tpm", "KXNBAAST": "ast", "KXNBAREB": "reb",
             "KXNHLPTS": "player_points", "KXNHLSOG": "player_shots_on_goal",
             "KXNFLREC": "player_receptions", "KXNFLREC_yds": "player_reception_yds"}
FAMILY_OF_MARKET = {"ast": "assists", "reb": "rebounds", "tpm": "threes",
                    "player_points": "nhl_pts", "player_shots_on_goal": "nhl_sog",
                    "player_receptions": "rec", "player_reception_yds": "rec_yds"}
SPORT_OF_SERIES = {"KXNBA": "NBA", "KXNHL": "NHL", "KXNFL": "NFL"}
MIN_CELL = 5
B_BOOT = 2000
SEED = 7122026


def output_guard(path: Path) -> None:
    rel = path.resolve().relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                       capture_output=True)
    if r.returncode == 0:
        raise FileExistsError(f"refusing tracked output: {rel}")
    if path.exists():
        raise FileExistsError(f"refusing existing output: {rel}")


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else round(v, 8)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    return o


def check_odds_hist_ro() -> int:
    import sqlite3
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    try:
        cur = con.cursor()
        cur.execute("select count(*) from prop_lines")
        n = cur.fetchone()[0]
        cur.execute("select count(*) from events")
        m = cur.fetchone()[0]
        log(f"odds_hist.db read-only OK: prop_lines={n} events={m}")
        return int(n)
    finally:
        con.close()


def load_results_index() -> dict:
    idx = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            t = r.get("ticker")
            if t and r.get("status") in ("settled", "finalized") and r.get("result") in ("yes", "no"):
                idx[t] = r["result"]
    return idx


def load_hist_legs() -> pd.DataFrame:
    df = pd.read_parquet(HIST_LEGS)
    s = df[(df["market"].isin(LOW_MARKETS))
           & (df["side"].isin(["YES", "NO"]))
           & (df["price_source"] != "translated_main_fair")
           & df["ask"].notna() & df["ask"].between(0.0, 1.0)
           & df["hit"].notna()].copy()
    bad = s[(s["fair"].notna())
            & (abs(s["fair"].astype(float) - s["ask"].astype(float)) < 1e-9)]
    if len(bad):
        log(f"WARN synthetic zero-vig rows present in raw load: {len(bad)}; filtering")
    s = s[~((s["fair"].notna())
            & (abs(s["fair"].astype(float) - s["ask"].astype(float)) < 1e-9))].copy()
    s["family"] = s["market"].map(FAMILY_OF_MARKET)
    s["side"] = s["side"].astype(str).str.strip().str.lower()
    s["k"] = np.floor(s["line"].astype(float)).astype(int) + 1
    s["y"] = s["hit"].astype(int)
    s["q_ask"] = s["ask"].astype(float)
    b = pd.read_parquet(BASE)
    b = b[["gid", "market", "line", "po", "pu"]].copy()
    b["bmarket"] = b["market"].map(BASE_MARKET).fillna(b["market"])
    b = b.drop(columns=["market"])
    b = b.drop_duplicates(["gid", "bmarket", "line"])
    sub = s[["gid", "market", "line", "side"]].copy()
    sub["bmarket"] = sub["market"].map(BASE_MARKET).fillna(sub["market"])
    sub = sub.drop_duplicates(["gid", "bmarket", "line"])
    m = sub.merge(b, on=["gid", "bmarket", "line"], how="left")
    m = m.drop(columns=["bmarket", "side"])
    s = s.merge(m, on=["gid", "market", "line"], how="left")
    for c in ("po", "pu"):
        if c not in s.columns:
            s[c] = np.nan
    s["q_b1"] = np.where(s["side"] == "yes", s["po"], s["pu"])
    s = s.dropna(subset=["q_b1"]).copy()
    out = s[["sport", "market", "family", "side", "line", "k", "y",
             "q_ask", "q_b1", "date", "gid", "season", "actual"]].copy()
    out["date"] = out["date"].astype(str)
    out["season"] = out["season"].astype(str)
    out["actual"] = pd.to_numeric(out["actual"], errors="coerce")
    return out


def load_f3_legs() -> pd.DataFrame:
    con = duckdb.connect()
    try:
        q = f"""
        SELECT ticker, series, side, line, ask, bid, mid, game_key AS gid,
               (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE AS slate_date
        FROM read_parquet('{F3_LOG_GLOB}')
        WHERE pregame AND side IN ('yes','no') AND ask_valid
          AND ask > 0 AND ask < 1 AND ask >= bid AND (ask - bid) <= 0.05
          AND series IN ('KXNBA3PT','KXNBAAST','KXNBAREB','KXNHLPTS','KXNHLSOG','KXNFLREC','KXNFLREC_yds')
        """
        f3 = con.execute(q).fetchdf()
    finally:
        con.close()
    idx = load_results_index()
    rows = []
    for r in f3.to_dict("records"):
        t = r["ticker"]
        res = idx.get(t)
        if res is None:
            continue
        fam = F3_SERIES.get(r["series"])
        if fam is None:
            continue
        sport = SPORT_OF_SERIES.get(r["series"][:6], "NBA")
        rows.append({
            "sport": sport,
            "market": None,
            "family": fam,
            "side": r["side"].lower(),
            "line": r["line"],
            "k": int(math.floor(r["line"])) + 1,
            "y": 1 if res == r["side"].lower() else 0,
            "q_ask": r["ask"],
            "q_mid": r["mid"],
            "q_b1": None,
            "date": str(r["slate_date"]),
            "gid": r["gid"],
            "season": "2026-12",
            "actual": None,
        })
    return pd.DataFrame(rows)


class FamModel:
    def __init__(self, family, pge, pmf, lam, sig):
        self.family = family
        self.pge = pge
        self.pmf = pmf
        self.lam = lam
        self.sig = sig

    def trap(self, k: int) -> bool:
        return (self.lam == self.lam and self.sig > 0
                and abs(self.lam - k) <= self.sig)

    def p_base(self, side: str, k: int):
        if k in self.pge:
            r = self.pge[k] if side == "yes" else 1.0 - self.pge[k]
            return min(max(r, 1e-4), 1.0 - 1e-4)
        if not (self.lam == self.lam and self.sig > 0):
            return None
        mu, sig = self.lam, self.sig
        if side == "yes":
            r = norm.sf((k - 0.5 - mu) / sig)
        else:
            r = norm.cdf((k - 0.5 - mu) / sig)
        return min(max(r, 1e-4), 1.0 - 1e-4)


def nbinom_pmf(k: int, n: float, p: float) -> float:
    if n <= 0:
        return float(k == 0)
    return float(nbinom.pmf(k, n, p))


def fit_family_models(legs: pd.DataFrame) -> dict:
    fams = {}
    for fam, g in legs.groupby("family"):
        acts = g["actual"].dropna().astype(float)
        lam = float(acts.mean()) if len(acts) else float("nan")
        sig = float(acts.std(ddof=1)) if len(acts) > 1 else float("nan")
        ks = sorted(set(int(k) for k in g["k"].dropna()))
        pge = {}
        for k in ks:
            yes = g[(g["side"] == "yes") & (g["k"] == k)]
            no = g[(g["side"] == "no") & (g["k"] == k)]
            n = len(yes) + len(no)
            if n < MIN_CELL:
                continue
            c = int((yes["y"] == 1).sum()) + int((no["y"] == 0).sum())
            pge[k] = c / n
        pmf = {}
        keys = sorted(pge)
        for i, k in enumerate(keys):
            nxt = pge[keys[i + 1]] if i + 1 < len(keys) else 0.0
            pmf[k] = max(0.0, pge[k] - nxt)
        fams[fam] = FamModel(fam, pge, pmf, lam, sig)
    return fams


def gauss_pmf_at(k: int, mu: float, sig: float) -> float:
    if not (sig > 0):
        return 0.0
    return float(norm.cdf((k + 0.5 - mu) / sig) - norm.cdf((k - 0.5 - mu) / sig))


def nb2_pmf_at(k: int, mu: float) -> float:
    if not (mu > 0):
        return float(k == 0)
    n = max(0.5, round(mu))
    return nbinom_pmf(k, n, 0.5)


def assign_leg_probs(legs: pd.DataFrame, fammodels: dict) -> pd.DataFrame:
    df = legs.copy()
    n = len(df)
    p_base = np.empty(n)
    p_adj = np.empty(n)
    excl = np.zeros(n, dtype=bool)
    fams = df["family"].to_numpy()
    sides = df["side"].to_numpy()
    ks = df["k"].to_numpy()
    for i in range(n):
        fam = fams[i]
        side = sides[i]
        k = int(ks[i])
        fm = fammodels.get(fam)
        pb = None
        if fm is not None:
            pb = fm.p_base(side, k)
        if pb is None:
            q = df.at[i, "q_ask"] if i < len(df) and "q_ask" in df.columns else None
            if q is None or not (0.0 < float(q) < 1.0):
                q = df.at[i, "q_b1"] if i < len(df) and "q_b1" in df.columns else None
            if q is None:
                pb = 0.5
            else:
                pb = min(max(float(q), 1e-4), 1.0 - 1e-4)
        pa = pb
        ex = False
        if side == "no" and fm is not None and k in fm.pmf and fm.trap(k):
            pa = max(1e-4, pb - fm.pmf[k])
            if fm.pmf[k] >= 0.5:
                ex = True
        p_base[i] = min(max(pb, 1e-4), 1.0 - 1e-4)
        p_adj[i] = min(max(pa, 1e-4), 1.0 - 1e-4)
        excl[i] = ex
    df["p_base"] = p_base
    df["p_adj"] = p_adj
    df["excl"] = excl
    return df


def brier_logloss(r, y):
    r = np.clip(np.asarray(r, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=int)
    b = float(np.mean((r - y) ** 2))
    ll = float(np.mean(-(y * np.log(r) + (1 - y) * np.log1p(-r))))
    return b, ll


def taker_fee(p: float) -> float:
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_adjust(p: float) -> float:
    v = min(max(p - taker_fee(p), 1e-4), 1.0 - 1e-4)
    return v


def edge_value(y: int, r: float) -> float:
    return y * r - (1 - y) * (1.0 - r)


def boot_mean_ci(t, cluster, B=B_BOOT, seed=SEED):
    s = pd.Series(np.asarray(t, dtype=float))
    if len(s) == 0:
        return float("nan"), [float("nan"), float("nan")], 1.0
    g = s.groupby(cluster)
    vals = g.sum().to_numpy()
    cnts = g.count().to_numpy()
    n = len(vals)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, n, n)
        den = cnts[pick].sum()
        draws[b] = vals[pick].sum() / den if den > 0 else float("nan")
    lo, hi = np.percentile(draws, [2.5, 97.5])
    d_obs = float(np.mean(t))
    p = float(np.mean(np.abs(draws) >= abs(d_obs) - 1e-12))
    return d_obs, [float(lo), float(hi)], p


FOLDS = [("F1", {"2023-24"}, {"2024-25"}),
         ("F2", {"2023-24", "2024-25"}, {"2025-26"})]


def build_folds(h: pd.DataFrame, f3: pd.DataFrame):
    folds = {}
    for name, train_seasons, test_seasons in FOLDS:
        fit_df = h[h["season"].isin(train_seasons)].copy()
        fammodels = fit_family_models(fit_df)
        test = h[h["season"].isin(test_seasons)].copy()
        test = assign_leg_probs(test, fammodels)
        folds[name] = {"fammodels": fammodels, "test": test}
    fammodels_full = fit_family_models(h)
    test3 = assign_leg_probs(f3, fammodels_full)
    folds["F3"] = {"fammodels": fammodels_full, "test": test3}
    return folds


def market_price_for(df: pd.DataFrame, fold: str) -> np.ndarray:
    if fold in ("F1", "F2"):
        return df["q_b1"].to_numpy(dtype=float)
    return df["q_ask"].to_numpy(dtype=float)


def eval_mask_for(arm: str, df: pd.DataFrame) -> np.ndarray:
    if arm == "filt":
        return ~df["excl"].to_numpy()
    return np.ones(len(df), dtype=bool)


def arm_r(arm: str, df: pd.DataFrame, fold: str) -> np.ndarray:
    if arm == "market":
        return market_price_for(df, fold)
    if arm == "base":
        return df["p_base"].to_numpy()
    if arm == "adj":
        return df["p_adj"].to_numpy()
    if arm == "filt":
        return df["p_adj"].to_numpy()
    raise ValueError(arm)


def compute_fold_metrics(fold: str, df: pd.DataFrame):
    df = df.copy()
    df["p_market"] = market_price_for(df, fold)
    res = {}
    for arm in ("market", "base", "adj", "filt"):
        m = eval_mask_for(arm, df)
        r = arm_r(arm, df, fold)
        y = df["y"].to_numpy()[m]
        rr = r[m]
        b, ll = brier_logloss(rr, y)
        res[arm] = {"n": int(m.sum()), "brier": b, "ll": ll, "mask": m}
    return df, res


def leg_contribs(arm: str, df: pd.DataFrame, fold: str):
    m = eval_mask_for(arm, df)
    r = arm_r(arm, df, fold)
    y = df["y"].to_numpy()
    cb = np.full(len(df), np.nan)
    cl = np.full(len(df), np.nan)
    rr = r[m]
    yy = y[m]
    cb[m] = (rr - yy) ** 2
    cl[m] = -(yy * np.log(rr) + (1 - yy) * np.log1p(-rr))
    return cb, cl


def hypotheses_for_fold(fold: str, df: pd.DataFrame, res: dict):
    hyps = []
    for A in ("adj", "filt"):
        base = "base"
        common = res[base]["mask"] & res[A]["mask"]
        idx = np.where(common)[0]
        if len(idx) == 0:
            continue
        cb_b, cl_b = leg_contribs(base, df, fold)
        cb_A, cl_A = leg_contribs(A, df, fold)
        tb = cb_b[idx] - cb_A[idx]
        tl = cl_b[idx] - cl_A[idx]
        gid = df["gid"].to_numpy()[idx]
        d_b, ci_b, p_b = boot_mean_ci(tb, gid)
        d_l, ci_l, p_l = boot_mean_ci(tl, gid)
        hyps.append({
            "name": f"{A}_vs_base", "fold": fold, "metric": "brier",
            "d": float(d_b), "ci": [float(ci_b[0]), float(ci_b[1])],
            "p": float(p_b), "better": bool(d_b > 0 and ci_b[0] > 0),
        })
        hyps.append({
            "name": f"{A}_vs_base", "fold": fold, "metric": "logloss",
            "d": float(d_l), "ci": [float(ci_l[0]), float(ci_l[1])],
            "p": float(p_l), "better": bool(d_l > 0 and ci_l[0] > 0),
        })
    return hyps


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    idx = np.argsort(p)
    q = np.zeros(n)
    running = 1.0
    for i in range(n - 1, -1, -1):
        j = idx[i]
        running = min(running, (n / (i + 1)) * p[j])
        q[j] = min(1.0, running)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    idx = np.argsort(p)
    q = np.zeros(n)
    prev = 1.0
    for rank, i in enumerate(idx, 1):
        val = min(1.0, (n - rank + 1) * p[i])
        prev = min(prev, val)
        q[i] = prev
    return q


def core_pmf_table(fammodels: dict):
    table = {}
    for fam, fm in fammodels.items():
        if fm.lam != fm.lam or fm.sig <= 0:
            continue
        ks = sorted(set(list(fm.pmf.keys()) + [k for k in fm.pge.keys()]))
        rows = []
        for k in ks:
            p_emp = fm.pmf.get(k)
            p_g = gauss_pmf_at(k, fm.lam, fm.sig)
            p_n2 = nb2_pmf_at(k, fm.lam)
            rows.append({
                "k": int(k),
                "p_emp": None if p_emp is None else round(float(p_emp), 6),
                "p_gauss": round(float(p_g), 6),
                "p_nb2": round(float(p_n2), 6),
                "abs_gap_emp_gauss": round(abs(float(p_emp) - float(p_g)), 6) if p_emp is not None else None,
                "abs_gap_emp_nb2": round(abs(float(p_emp) - float(p_n2)), 6) if p_emp is not None else None,
                "lambda": round(float(fm.lam), 4),
                "sigma": round(float(fm.sig), 4),
                "trap": bool(fm.trap(k)),
            })
        table[fam] = rows
    return table


def creative_vars(all_rows: pd.DataFrame, fammodels: dict):
    v1 = pd.Series(np.zeros(len(all_rows)), index=all_rows.index)
    v2 = pd.Series(np.zeros(len(all_rows)), index=all_rows.index)
    v3 = pd.Series(np.zeros(len(all_rows)), index=all_rows.index)
    for i in range(len(all_rows)):
        fm = fammodels.get(all_rows.at[i, "family"])
        side = all_rows.at[i, "side"]
        k = int(all_rows.at[i, "k"])
        if side == "no" and fm is not None and k in fm.pmf:
            v1.iloc[i] = 1.0 if fm.trap(k) else 0.0
            v2.iloc[i] = min(max(fm.pmf[k] / max(all_rows.at[i, "p_base"], 1e-6), 0.0), 1.0)
        v3.iloc[i] = abs(float(all_rows.at[i, "p_base"]) - float(all_rows.at[i, "p_market"]))
    return {"v1_trap": v1, "v2_bshare": v2, "v3_misp": v3}


def collect_hypotheses(folds: dict):
    hyps = []
    for fold_name in sorted(folds.keys()):
        df = folds[fold_name]["df"]
        res = folds[fold_name]["res"]
        hyps.extend(hypotheses_for_fold(fold_name, df, res))
    return hyps


def var_test(v: pd.Series, brier: pd.Series, gid: pd.Series):
    n = len(v)
    if n == 0:
        return None
    med = float(np.median(v.to_numpy()))
    A = v >= med
    w = np.where(A, 1.0, -1.0)
    t = w * brier.to_numpy()
    d_obs, ci, p = boot_mean_ci(t, gid.to_numpy())
    return {"delta": float(d_obs), "ci": [float(ci[0]), float(ci[1])],
            "p": float(p)}


def f3_roi(df: pd.DataFrame):
    m = eval_mask_for("filt", df)
    rows = df[m]
    rows = rows[rows["side"] == "no"].copy()
    if len(rows) == 0:
        return None
    y = rows["y"].to_numpy(dtype=float)
    r_adj = np.array([fee_adjust(min(max(float(x), 1e-4), 1.0 - 1e-4))
                       for x in rows["p_adj"].to_numpy()])
    r_mkt = np.array([fee_adjust(min(max(float(x), 1e-4), 1.0 - 1e-4))
                       for x in rows["p_market"].to_numpy()])
    e_adj = y * r_adj - (1 - y) * (1 - r_adj)
    e_mkt = y * r_mkt - (1 - y) * (1 - r_mkt)
    denom = float(np.mean(e_mkt))
    if denom == 0:
        return None
    roi = (float(np.mean(e_adj)) - denom) / denom
    gid = rows["gid"].to_numpy()
    order = np.argsort(gid, kind="stable")
    gids = gid[order]
    vals_adj = e_adj[order]
    vals_mkt = e_mkt[order]
    s_a = pd.Series(vals_adj).groupby(gids).sum()
    c_a = pd.Series(vals_adj).groupby(gids).count()
    s_m = pd.Series(vals_mkt).groupby(gids).sum()
    c_m = pd.Series(vals_mkt).groupby(gids).count()
    uniq = pd.unique(gids)
    n = len(uniq)
    rng = np.random.default_rng(SEED)
    draws = np.empty(B_BOOT)
    s_a_v = s_a.to_numpy()
    c_a_v = c_a.to_numpy()
    s_m_v = s_m.to_numpy()
    c_m_v = c_m.to_numpy()
    for b in range(B_BOOT):
        pick = rng.integers(0, n, n)
        ma = float(s_a_v[pick].sum() / c_a_v[pick].sum())
        mm = float(s_m_v[pick].sum() / c_m_v[pick].sum())
        draws[b] = (ma - mm) / mm if mm != 0 else float("nan")
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"roi": float(roi), "ci": [float(lo), float(hi)],
            "n_no_legs": int(len(rows)),
            "mean_e_mkt": denom}


def write_outputs(payload: dict, folds: dict):
    import csv as csvmod
    import io
    output_guard(OUT_JSON)
    with open(OUT_JSON, "w") as f:
        json.dump(safe_json(payload), f, indent=2)
    log(f"wrote {OUT_JSON}")
    lines = []
    lines.append(f"# FBQ-712: inclusive-boundary point-mass NO-leg filter (all sports)")
    lines.append("")
    lines.append(f"**Study:** FBQ-704 Gate 2 child")
    lines.append(f"**Date:** {payload['date']}")
    lines.append(f"**F3 ET dates:** {payload['f3_et_dates']}")
    lines.append("")
    lines.append("## PMF table (empirical P(X=k) vs Gaussian vs NB2)")
    for fam, rows in payload["pmf_table"].items():
        lines.append(f"### {fam}")
        lines.append("| k | P_emp | P_gauss | P_nb2 | gap_emp_gauss | trap |")
        lines.append("|---|---|---|---|---|---|")
        for r in rows:
            lines.append(f"| {r['k']} | {r['p_emp']} | {r['p_gauss']} | {r['p_nb2']} | {r['abs_gap_emp_gauss']} | {r['trap']} |")
    lines.append("")
    lines.append("## Hypotheses (adj/filt vs base; BH q / Holm q)")
    lines.append("| name | fold | metric | d | CI | p | BH q | better |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for h in payload["hypotheses"]:
        lines.append(f"| {h['name']} | {h['fold']} | {h['metric']} | {round(h['d'],6)} | [{h['ci'][0]:.6f}, {h['ci'][1]:.6f}] | {h['p']:.4f} | {h['q_bh']:.4f} | {h['better']} |")
    lines.append("")
    lines.append("## Creative variables (NO-leg Brier mean delta vs median split)")
    for vname, r in payload["creative_vars"].items():
        lines.append(f"- {vname}: delta={r['delta']:.6f} CI=[{r['ci'][0]:.6f}, {r['ci'][1]:.6f}] p={r['p']:.4f}")
    roi = payload["f3_roi"]
    if roi is not None:
        lines.append("")
        lines.append(f"## F3 post-fee NO-leg ROI: {roi['roi']:.4f} CI=[{roi['ci'][0]:.4f}, {roi['ci'][1]:.4f}]")
    lines.append("")
    output_guard(OUT_MD)
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD}")
    out_rows = []
    for name in sorted(folds.keys()):
        df = folds[name]["df"]
        for i in range(len(df)):
            r = df.iloc[i]
            out_rows.append({
                "p_model": float(r["p_adj"]),
                "p_market": float(r["p_market"]),
                "outcome": int(r["y"]),
                "date": str(r["date"]),
                "gid": str(r["gid"]),
            })
    buf = io.StringIO()
    w = csvmod.DictWriter(buf, fieldnames=["p_model", "p_market", "outcome", "date", "gid"])
    w.writeheader()
    for r in out_rows:
        w.writerow(r)
    output_guard(OUT_PREDS)
    with open(OUT_PREDS, "w") as f:
        f.write(buf.getvalue())
    log(f"wrote {OUT_PREDS} ({len(out_rows)} rows)")


def main():
    check_odds_hist_ro()
    h = load_hist_legs()
    f3 = load_f3_legs()
    log(f"hist legs: {len(h)}; f3 legs: {len(f3)}")
    folds = build_folds(h, f3)
    for name in sorted(folds.keys()):
        df, res = compute_fold_metrics(name, folds[name]["test"])
        folds[name]["df"] = df
        folds[name]["res"] = res
    hyps = collect_hypotheses(folds)
    pvals = [x["p"] for x in hyps]
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for i, x in enumerate(hyps):
        x["q_bh"] = float(bh[i])
        x["q_holm"] = float(holm[i])
    log(f"hypotheses: {len(hyps)}")
    core = core_pmf_table(folds["F2"]["fammodels"])
    no_parts = []
    for name in sorted(folds.keys()):
        df = folds[name]["df"]
        no_parts.append(df[df["side"] == "no"].copy())
    no_df = pd.concat(no_parts, ignore_index=True)
    cvars = {}
    if len(no_df) > 0:
        fammodels_use = {}
        for name in sorted(folds.keys()):
            fammodels_use.update(folds[name]["fammodels"])
        cv = creative_vars(no_df, fammodels_use)
        b1 = no_df["p_base"].to_numpy()
        b_arr = (b1 - no_df["y"].to_numpy()) ** 2
        gid = no_df["gid"].to_numpy()
        for vname in ("v1_trap", "v2_bshare", "v3_misp"):
            res = var_test(cv[vname], pd.Series(b_arr), pd.Series(gid))
            if res is not None:
                res["var"] = vname
                cvars[vname] = res
    roi3 = f3_roi(folds["F3"]["df"])
    f3_dates = sorted(set(folds["F3"]["df"]["date"]))
    n_dates = len(f3_dates)
    f3_ok = n_dates >= 15
    hyp_pass = any(x["better"] and x["q_bh"] <= 0.05 for x in hyps)
    roi_pass = roi3 is not None and roi3["ci"][0] > 0
    if not f3_ok or (not hyp_pass and not roi_pass):
        verdict = "NO EDGE"
    elif roi_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "EDGE"
    payload = {
        "study": STEM,
        "date": time.strftime("%Y-%m-%d"),
        "hypotheses": hyps,
        "pmf_table": core,
        "creative_vars": cvars,
        "f3_et_dates": n_dates,
        "f3_roi": roi3,
        "verdict": verdict,
    }
    log(f"f3 ET dates: {n_dates}")
    write_outputs(payload, folds)
    summary_lines = [
        f"{verdict}: OOS Brier/log-loss improvement (BH q<=0.05) on clustered CIs; mechanism=inclusive-boundary point-mass P(X=k) penalty on low-count NO legs; f3_roi={'NA' if roi3 is None else format(roi3['roi'], '.4f')}; artifacts: {OUT_MD.name}, {OUT_JSON.name}, {OUT_PREDS.name}",
    ]
    output_guard(MASTER_APPEND)
    with open(MASTER_APPEND, "w") as f:
        f.write("\n".join(summary_lines) + "\n")
    log(f"wrote {MASTER_APPEND}")


if __name__ == "__main__":
    main()
