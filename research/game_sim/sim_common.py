#!/usr/bin/env python3
"""Shared metrics, fees, ROI cells, and stage-path helpers for game-sim evaluation."""
import os, math, json
import numpy as np
import pandas as pd

def log(*a):
    print("[gamesim]", *a, flush=True)

def find_stage():
    cands = []
    base = os.environ.get("AGENT37_INPUT_DIR", "")
    if base:
        cands += [os.path.join(base, "stage"), base]
    cands += [os.path.join(os.getcwd(), "stage"), "/workspace/master-betting/research/game_sim/stage"]
    for c in cands:
        if os.path.exists(os.path.join(c, "f3_game_legs.parquet")):
            return c
    for root, dirs, files in os.walk(base or "."):
        if "f3_game_legs.parquet" in files:
            return root
        if root.count(os.sep) > 4:
            dirs[:] = []
    raise FileNotFoundError("stage dir with f3_game_legs.parquet not found")

def out_dir():
    d = os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/game_sim/agent37_out")
    os.makedirs(d, exist_ok=True)
    return d

def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    # Kalshi taker fee 0.07*P*(1-P), rounded up to the next cent per contract
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def auc_score(y, score):
    y = np.asarray(y, dtype=float)
    score = np.asarray(score, dtype=float)
    m = np.isfinite(y) & np.isfinite(score)
    y = y[m]; score = score[m]
    n1 = (y == 1).sum(); n0 = (y == 0).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    order = np.argsort(score, kind="mergesort")
    s = score[order]
    ranks = np.empty(len(s), dtype=float)
    ranks[order] = np.arange(1, len(s) + 1, dtype=float)
    # average ranks for ties
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        if j > i:
            avg = 0.5 * (i + 1 + j + 1)
            ranks[order[i:j + 1]] = avg
        i = j + 1
    r1 = ranks[y == 1].sum()
    return float((r1 - n1 * (n1 + 1) / 2.0) / (n1 * n0))

def calib_metrics(y, p):
    y = np.asarray(y, dtype=float); p = np.asarray(p, dtype=float)
    m = np.isfinite(y) & np.isfinite(p)
    y = y[m]; p = p[m]
    if len(y) == 0:
        return {"n": 0}
    p = np.clip(p, 1e-6, 1 - 1e-6)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    for i in range(10):
        lo, hi = bins[i], bins[i + 1]
        mask = (p >= lo) & (p < hi if i < 9 else p <= hi)
        if mask.sum() > 0:
            ece += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    out = {"n": int(len(y)), "mean_p": float(p.mean()), "hit_rate": float(y.mean()),
           "brier": brier, "logloss": ll, "ece": float(ece), "auc": auc_score(y, p)}
    # high-probability floor bands
    def band(lo, hi, name):
        if hi is None:
            mask = p >= lo
        else:
            mask = (p >= lo) & (p < hi)
        if mask.sum() == 0:
            return {"n": 0}
        yy = y[mask]; pp = p[mask]
        bust = 1 - yy
        return {"n": int(mask.sum()), "mean_p": float(pp.mean()), "hit_rate": float(yy.mean()),
                "gap": float(yy.mean() - pp.mean()), "brier": float(np.mean((pp - yy) ** 2)),
                "tail_bust_auc": auc_score(bust, 1 - pp)}
    out["floor_85_95"] = band(0.85, 0.95, "85_95")
    out["floor_95p"] = band(0.95, None, "95p")
    out["floor_85p"] = band(0.85, None, "85p")
    return out

def _date_boot_roi(dates, profit, cost, n_boot=600, seed=12345):
    dates = np.asarray(dates)
    ud = np.unique(dates)
    if len(ud) < 3:
        return [float("nan"), float("nan")], float("nan")
    rng = np.random.default_rng(seed)
    # aggregate by date
    df = pd.DataFrame({"d": dates, "p": profit, "c": cost})
    agg = df.groupby("d")[["p", "c"]].sum()
    P = agg["p"].to_numpy(); C = agg["c"].to_numpy()
    idx = rng.integers(0, len(P), size=(n_boot, len(P)))
    roi = P[idx].sum(1) / np.maximum(C[idx].sum(1), 1e-9)
    ci = [float(np.quantile(roi, 0.025)), float(np.quantile(roi, 0.975))]
    # cluster-robust approximate p-value on total profit per contract
    n = len(dates)
    mean_profit = profit.mean()
    # date cluster SE of mean profit
    sd = df.groupby("d")["p"].mean()
    # variance of total = sum_d n_d^2 var_d? use simple cluster SE of total profit / total cost
    tot_p = P.sum(); tot_c = C.sum()
    per_date_roi = P / np.maximum(C, 1e-9)
    se = per_date_roi.std(ddof=1) / math.sqrt(len(per_date_roi)) if len(per_date_roi) > 1 else float("nan")
    if se and se > 0 and np.isfinite(se):
        z = np.mean(per_date_roi) / se
        pv = float(math.erfc(abs(z) / math.sqrt(2.0)))
    else:
        pv = float("nan")
    return ci, pv

def roi_cells(df, prob_col, ask_col="ask", hit_col="hit", date_col="game_date_pt",
              edges=(0.02, 0.04, 0.07, 0.10), p_bands=((0.0, 1.01), (0.85, 0.95), (0.95, 1.01)),
              label="", min_n=1):
    """Evaluate taker ROI at real side asks after Kalshi ceil fee. Returns compact cells."""
    d = df.copy()
    d = d[np.isfinite(d[prob_col]) & np.isfinite(d[ask_col]) & np.isfinite(d[hit_col])]
    d = d[(d[ask_col] > 0.001) & (d[ask_col] < 0.999)]
    cells = []
    if len(d) == 0:
        return cells
    p = d[prob_col].to_numpy(dtype=float)
    ask = d[ask_col].to_numpy(dtype=float)
    hit = d[hit_col].to_numpy(dtype=float)
    fee = fee_taker(ask)
    cost = ask + fee
    profit = hit - cost
    dates = d[date_col].astype(str).to_numpy()
    for lo, hi in p_bands:
        for edge in edges:
            mask = (p >= lo) & (p < hi) & ((p - ask) >= edge)
            n = int(mask.sum())
            if n < min_n:
                continue
            pp = p[mask]; cc = cost[mask]; pr = profit[mask]; aa = ask[mask]
            ci, pv = _date_boot_roi(dates[mask], pr, cc, n_boot=400)
            cells.append({
                "label": label, "p_lo": lo, "p_hi": hi, "edge": edge, "n": n,
                "n_dates": int(len(np.unique(dates[mask]))),
                "mean_p": float(pp.mean()), "ask": float(aa.mean()),
                "mean_cost": float(cc.mean()), "hit_rate": float(hit[mask].mean()),
                "edge_realized": float(hit[mask].mean() - aa.mean() - fee[mask].mean()),
                "roi": float(pr.sum() / cc.sum()), "roi_ci95": ci, "p_value": pv,
            })
    return cells

def bh_qvalues(cells, pkey="p_value", qkey="q_value"):
    pv = np.array([c.get(pkey, np.nan) for c in cells], dtype=float)
    ok = np.isfinite(pv)
    q = np.full(len(cells), np.nan)
    if ok.sum() == 0:
        return cells
    idx = np.where(ok)[0]
    order = idx[np.argsort(pv[idx])]
    m = len(order)
    qs = np.empty(m)
    prev = 1.0
    for k in range(m - 1, -1, -1):
        i = order[k]
        val = pv[i] * m / (k + 1)
        prev = min(prev, val)
        qs[k] = min(prev, 1.0)
    for k, i in enumerate(order):
        cells[i][qkey] = float(qs[k])
    return cells

def save_json(obj, path):
    def conv(x):
        if isinstance(x, dict):
            return {str(k): conv(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [conv(v) for v in x]
        if isinstance(x, (np.floating,)):
            return float(x)
        if isinstance(x, (np.integer,)):
            return int(x)
        if isinstance(x, (np.bool_,)):
            return bool(x)
        if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
            return None
        return x
    with open(path, "w") as f:
        json.dump(conv(obj), f, indent=1, default=str)

def parse_team_suffix(suffix, codes):
    """Parse suffix like UTA9 / LAR8 / TIE. Returns (team_code or 'TIE' or None, int digits or None)."""
    if pd.isna(suffix):
        return None, None
    s = str(suffix)
    if s.upper() == "TIE":
        return "TIE", None
    m = None
    for c in sorted(codes, key=len, reverse=True):
        if s.startswith(c):
            rest = s[len(c):]
            if rest.isdigit():
                m = (c, int(rest)); break
    if m is not None:
        return m
    # fallback: strip trailing digits
    import re
    mm = re.match(r"^([A-Za-z]+)(\d+)?$", s)
    if mm:
        return mm.group(1), (int(mm.group(2)) if mm.group(2) else None)
    return None, None

def event_key(date_str, away_alias, home_alias):
    # date_str like 2026-12-03 -> 26DEC03
    import datetime as _dt
    dt = pd.Timestamp(date_str)
    return dt.strftime("%y%b%d").upper() + str(away_alias) + str(home_alias)
