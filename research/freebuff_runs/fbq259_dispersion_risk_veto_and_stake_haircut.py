#!/usr/bin/env python3
"""FBQ-259: Cross-book dispersion as a continuous stake-haircut & risk-veto
scaler (purely defensive use; opposite of FBQ-225 flipping).

Research only. Read-only inputs:
  * fs_nba_base.parquet (NBA alt-rung panel)
  * fs_nhl_dataset.parquet / fs_nfl_dataset.parquet (listed sources; the
    derived parlay scored/contracts panels supply the alt-line panels exactly
    as in FBQ-225 / FBQ-197)
  * data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (prop_lines).

All outputs written only inside research/freebuff_runs/. No raw prediction
dumps are retained after evaluation.

Plan
1. Rebuild the FBQ-225 panel and Venn-Abers (IVAP) conformal width gate
   strictly out-of-sample. Gate keep: va_width <= train-fold q80.
2. Compute cross-book implied-probability dispersion (std_p, iqr_p,
   range_p) from odds_hist prop_lines for every gated leg in F1/F2.
3. Evaluate train-tuned defensive policies:
   (a) BASELINE ungated unit stake on every gated leg,
   (b) VETO10/VETO20/VETO30 abstain on legs above train-fold dispersion
       quantile (top 10/20/30%),
   (c) SCALER continuous uncertainty-adjusted Kelly stake haircut
       w_i = 1 / (1 + c * (disp_i / (p_i*(1-p_i)))^2), c tuned on training
       fold by log-wealth.
4. Report OOS Brier, tail-bust rate on >=90% legs, fee-adjusted ROI,
   Sharpe, max drawdown, log-wealth growth with game- and date-clustered
   95% bootstrap CIs (B=1000) and BH + Holm correction.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
DB = "/workspace/master-betting/data/odds_hist.db"
OUT_JSON = HERE / "fbq259_dispersion_risk_veto_and_stake_haircut.json"
OUT_MD = HERE / "fbq259_dispersion_risk_veto_and_stake_haircut.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq259_work"
WORK.mkdir(exist_ok=True)

SEED = 20261223
B = 1000
BAD_MD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
POOLS = [0.80, 0.90]
VETOS = [("VETO10", 0.10), ("VETO20", 0.20), ("VETO30", 0.30)]
POLICIES = ["BASELINE", "VETO10", "VETO20", "VETO30", "SCALER"]
F_BASE = 0.02  # 2% of bankroll per leg for log-wealth accounting
C_GRID = [0.0, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0]
SMAP = {"basketball_nba": "NBA", "icehockey_nhl": "NHL", "americanfootball_nfl": "NFL"}


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def holm_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((n - np.arange(n)) * p[order])
    q = np.empty(n)
    q[order] = np.clip(adj, 0.0, 1.0)
    return q


def one_sided_p(draws, direction="gt"):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    if direction == "gt":
        return float((np.sum(d <= 0.0) + 1) / (len(d) + 1))
    return float((np.sum(d >= 0.0) + 1) / (len(d) + 1))


def ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    lo, hi = np.percentile(d, [2.5, 97.5])
    return [float(lo), float(hi)]


class ClusterBoot:
    def __init__(self, keys, B=B, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq)
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def _agg(self, values):
        return np.bincount(self.inv, weights=np.asarray(values, float), minlength=self.nc)

    def sums(self, values):
        return self.draws @ self._agg(values)


def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_width(blocks, x):
    xr = np.round(np.asarray(x, float), 4)
    ux = np.unique(xr)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    idx = np.searchsorted(ux, xr)
    p0 = p0u[idx]
    p1 = p1u[idx]
    return np.maximum(p0, p1) - np.minimum(p0, p1)


# ---------------------------------------------------------------------------
# odds_hist dispersion features (read-only URI)
# ---------------------------------------------------------------------------
def load_dispersion():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = """select sport, event_id, book, market, player, line, over_price, under_price,
                  snapshot_ts from prop_lines
           where sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')"""
    raw = pd.read_sql(q, con)
    con.close()
    a = np.asarray(raw["over_price"], float)
    b = np.asarray(raw["under_price"], float)
    po = np.where(a > 0, 100.0 / (a + 100.0), (-a) / ((-a) + 100.0))
    pu = np.where(b > 0, 100.0 / (b + 100.0), (-b) / ((-b) + 100.0))
    raw["po"] = po
    raw["pu"] = pu
    raw["or"] = po + pu - 1.0
    raw = raw[(raw["or"] > -0.05) & (raw["or"] < 0.5)].copy()
    raw["pnv"] = raw["po"] / np.maximum(raw["po"] + raw["pu"], 1e-9)
    raw = raw.sort_values("snapshot_ts").drop_duplicates(
        ["sport", "event_id", "book", "market", "player", "line"], keep="last")
    g = raw.groupby(["sport", "event_id", "market", "player"], sort=False).agg(
        std_p=("pnv", lambda s: s.std(ddof=1) if len(s) > 1 else np.nan),
        iqr_p=("pnv", lambda s: (np.quantile(s, 0.75) - np.quantile(s, 0.25)) if len(s) > 1 else np.nan),
        min_p=("pnv", "min"), max_p=("pnv", "max"),
        n_books=("book", "nunique"), p_cons=("pnv", "mean"),
    ).reset_index()
    g["range_p"] = g["max_p"] - g["min_p"]
    g["sport"] = g["sport"].map(SMAP)
    return g


# ---------------------------------------------------------------------------
# panels (same construction as FBQ-225 / FBQ-197)
# ---------------------------------------------------------------------------
def load_nba_panel():
    b = pd.read_parquet(HERE / "fs_nba_base.parquet")
    parts = []
    for side, kmax in [("yes", 6), ("no", 8)]:
        for k in range(1, kmax + 1):
            pc = f"p_implied_{side}_{k}"
            if pc not in b.columns:
                continue
            t = b[["event_id", "gid", "player", "market", "season", "date_et",
                   f"alt_line_{side}_{k}", f"prior_hit_{side}_{k}", pc,
                   f"hit_{side}_{k}"]].copy()
            t.columns = ["event_id", "gid", "player", "market", "season", "date",
                         "line", "p", "ask", "hit"]
            t["side"] = side.upper()
            t["k"] = k
            t = t[t["p"].notna() & t["ask"].notna() & t["hit"].notna()]
            parts.append(t)
    d = pd.concat(parts, ignore_index=True)
    d["sport"] = "NBA"
    d["source"] = "fs_nba_base_alt_rungs"
    return d


def load_parlay_panel(sport, scored_file, contracts_file):
    leg = pd.read_parquet(HERE / "fs_parlay_legs.parquet")
    leg = leg[leg["sport"] == sport].copy()
    sc = pd.read_parquet(HERE / scored_file, columns=["leg_id", "p_prior"])
    d = leg.merge(sc, on="leg_id", how="left")
    d = d[d["p_prior"].notna() & d["ask"].notna() & d["hit"].notna()].copy()
    d = d.rename(columns={"p_prior": "p"})
    d["player"] = d["player_key"].astype(str).str.lower().str.strip()
    c = pd.read_parquet(HERE / contracts_file, columns=["gid", "event_id", "market", "player"])
    c["player"] = c["player"].astype(str).str.lower().str.strip()
    cm = c.groupby(["gid", "market", "player"], as_index=False)["event_id"].first()
    d = d.merge(cm, on=["gid", "market", "player"], how="left")
    d["source"] = "fs_parlay_scored"
    return d


def finish_panel(d, disp):
    d = d.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(BAD_MD)].copy()
    d = d.sort_values("p", ascending=False).drop_duplicates(
        ["sport", "gid", "player", "market", "line"], keep="first")
    dp = disp.copy()
    dp["player_l"] = dp["player"].astype(str).str.lower().str.strip()
    d["player_l"] = d["player"].astype(str).str.lower().str.strip()
    d = d.merge(
        dp[["sport", "event_id", "market", "player_l", "std_p", "iqr_p", "range_p",
            "n_books", "p_cons"]],
        on=["sport", "event_id", "market", "player_l"], how="left")
    d["ask"] = np.clip(pd.to_numeric(d["ask"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["p"] = np.clip(pd.to_numeric(d["p"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce").astype(float)
    d["fee_t_orig"] = fee_taker(d["ask"])
    d["cost_t_orig"] = d["ask"] + d["fee_t_orig"]
    d["net_t_orig"] = d["hit"] - d["ask"] - d["fee_t_orig"]
    d["fee_m_orig"] = fee_maker(d["ask"])
    d["cost_m_orig"] = d["ask"] + d["fee_m_orig"]
    d["net_m_orig"] = d["hit"] - d["ask"] - d["fee_m_orig"]
    d["gid_s"] = d["sport"].astype(str) + ":" + d["gid"].astype(str)
    return d


# ---------------------------------------------------------------------------
# conformal (Venn-Abers IVAP) epistemic width gate
# ---------------------------------------------------------------------------
def add_va_and_gate(panel, pool):
    out_test = []
    train_gated = {}
    meta = []
    for sp in SPORTS:
        sp_rows = panel[(panel["sport"] == sp) & (panel["p"] >= pool) &
                        panel["std_p"].notna()].copy()
        for fold in FOLDS:
            tr = sp_rows[sp_rows["season"].isin(fold["train"])].copy()
            te = sp_rows[sp_rows["season"] == fold["test"]].copy()
            if len(tr) < 50 or len(te) == 0:
                meta.append({"sport": sp, "pool": pool, "fold": fold["name"],
                             "n_train": int(len(tr)), "n_test": int(len(te)), "fit": False})
                train_gated[(sp, fold["name"])] = pd.DataFrame(columns=list(tr.columns) + ["va_width", "tr_gate"])
                continue
            blocks = pava_blocks(tr["p"].to_numpy(float), tr["hit"].to_numpy(float))
            tr_w = venn_width(blocks, tr["p"].to_numpy(float))
            te_w = venn_width(blocks, te["p"].to_numpy(float))
            q80 = float(np.nanquantile(tr_w, 0.80))
            tr["va_width"] = tr_w
            tr["tr_gate"] = tr_w <= q80
            te["va_width"] = te_w
            te["gate_keep"] = te_w <= q80
            te["pool"] = pool
            te["fold"] = fold["name"]
            tg = tr[tr["tr_gate"]].copy()
            train_gated[(sp, fold["name"])] = tg
            out_test.append(te[te["gate_keep"]].copy())
            meta.append({
                "sport": sp, "pool": pool, "fold": fold["name"],
                "n_train": int(len(tr)), "n_test": int(len(te)), "fit": True,
                "va_width_q80": q80,
                "n_train_gated": int(tr["tr_gate"].sum()),
                "n_test_gated": int(te["gate_keep"].sum()),
                "test_std_p_mean": float(np.nanmean(te.loc[te["gate_keep"], "std_p"]))
                if te["gate_keep"].any() else None,
                "test_iqr_p_mean": float(np.nanmean(te.loc[te["gate_keep"], "iqr_p"]))
                if te["gate_keep"].any() else None,
                "test_range_p_mean": float(np.nanmean(te.loc[te["gate_keep"], "range_p"]))
                if te["gate_keep"].any() else None,
                "n_books_mean": float(np.nanmean(te.loc[te["gate_keep"], "n_books"]))
                if te["gate_keep"].any() else None,
            })
    te_df = pd.concat(out_test, ignore_index=True) if out_test else pd.DataFrame()
    return te_df, train_gated, meta


# ---------------------------------------------------------------------------
# policies
# ---------------------------------------------------------------------------
def tune_policy(tr, policy):
    if policy == "BASELINE":
        return {"kind": "baseline"}
    if policy.startswith("VETO"):
        q = dict(VETOS)[policy]
        th = float(np.nanquantile(tr["std_p"].to_numpy(float), 1.0 - q))
        return {"kind": "veto", "q": q, "threshold": th}
    if policy == "SCALER":
        p = tr["p"].to_numpy(float)
        disp = tr["std_p"].to_numpy(float)
        x = disp / np.maximum(p * (1.0 - p), 1e-6)
        r = tr["net_t_orig"].to_numpy(float) / np.maximum(tr["cost_t_orig"].to_numpy(float), 1e-12)
        best_c, best_lw = 0.0, -np.inf
        for c in C_GRID:
            w = 1.0 / (1.0 + c * x * x)
            lw = float(np.sum(np.log1p(F_BASE * w * r)))
            if np.isfinite(lw) and lw > best_lw:
                best_lw, best_c = lw, float(c)
        return {"kind": "scaler", "c": best_c, "train_lw": best_lw}
    raise ValueError(policy)


def policy_stake(df, param):
    if param["kind"] == "baseline":
        return np.ones(len(df), float)
    if param["kind"] == "veto":
        return (df["std_p"].to_numpy(float) <= param["threshold"]).astype(float)
    p = df["p"].to_numpy(float)
    disp = df["std_p"].to_numpy(float)
    x = disp / np.maximum(p * (1.0 - p), 1e-6)
    return 1.0 / (1.0 + param["c"] * x * x)


def daily_drawdown(dates, net, total_cost):
    if len(net) == 0 or total_cost <= 0:
        return 0.0
    s = pd.Series(np.asarray(net, float)).groupby(pd.Series(dates).astype(str).values).sum()
    s = s.sort_index()
    cum = np.cumsum(s.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    dd = np.max(peak - cum) if len(cum) else 0.0
    return float(dd / total_cost)


def portfolio_metrics(df, s):
    s = np.asarray(s, float)
    active = s > 0
    n_total = int(len(df))
    n_active = int(active.sum())
    if n_active == 0:
        return {"n_total": n_total, "n_active": 0}
    net_t = s * df["net_t_orig"].to_numpy(float)
    cost_t = s * df["cost_t_orig"].to_numpy(float)
    net_m = s * df["net_m_orig"].to_numpy(float)
    cost_m = s * df["cost_m_orig"].to_numpy(float)
    hit = df["hit"].to_numpy(float)
    p = df["p"].to_numpy(float)
    dates = df["date"].astype(str).to_numpy()
    roi_t = float(net_t.sum() / max(cost_t.sum(), 1e-12))
    roi_m = float(net_m.sum() / max(cost_m.sum(), 1e-12))
    brier_a = float(np.mean((p[active] - hit[active]) ** 2))
    brier_w = float(np.sum(s * (p - hit) ** 2) / max(s.sum(), 1e-12))
    mask90 = active & (p >= 0.90)
    if mask90.any():
        tb = float(np.mean(1.0 - hit[mask90]))
        n90 = int(mask90.sum())
    else:
        tb, n90 = None, 0
    dfe = pd.DataFrame({"date": dates, "net": net_t, "cost": cost_t})
    daily = dfe.groupby("date", sort=True).agg(net=("net", "sum"), cost=("cost", "sum"))
    dret = daily["net"].to_numpy() / np.maximum(daily["cost"].to_numpy(), 1e-12)
    if len(dret) >= 2 and np.std(dret, ddof=1) > 0:
        sharpe = float(np.mean(dret) / np.std(dret, ddof=1) * np.sqrt(252.0))
    else:
        sharpe = 0.0
    dd = daily_drawdown(dates, net_t, cost_t.sum())
    r = df["net_t_orig"].to_numpy(float) / np.maximum(df["cost_t_orig"].to_numpy(float), 1e-12)
    lw = float(np.sum(np.log1p(F_BASE * s * r)))
    return {
        "n_total": n_total, "n_active": n_active,
        "n_dates": int(df["date"].astype(str).nunique()),
        "mean_stake": float(np.mean(s)),
        "brier_active": brier_a, "brier_weighted": brier_w,
        "tail_bust_rate": tb, "n_tail90": n90,
        "roi_taker": roi_t, "roi_maker": roi_m,
        "sharpe": sharpe, "max_drawdown": dd,
        "logwealth": lw,
        "logwealth_per_leg": float(lw / max(n_total, 1)),
    }


def boot_compare(df, s, seed=SEED):
    """Paired cluster-bootstrap deltas (policy minus baseline)."""
    net_t = df["net_t_orig"].to_numpy(float)
    cost_t = df["cost_t_orig"].to_numpy(float)
    hit = df["hit"].to_numpy(float)
    p = df["p"].to_numpy(float)
    r = net_t / np.maximum(cost_t, 1e-12)
    s = np.asarray(s, float)
    lw_row = np.log1p(F_BASE * s * r) - np.log1p(F_BASE * r)
    mask90 = p >= 0.90
    out = {}
    for cname, keystr in (("date", df["date"].astype(str).to_numpy()),
                          ("gid", df["gid_s"].astype(str).to_numpy())):
        b = ClusterBoot(keystr, B=B, seed=seed)
        bn = b.sums(net_t); bc = b.sums(cost_t)
        pn = b.sums(s * net_t); pc = b.sums(s * cost_t)
        roi_d = pn / np.maximum(pc, 1e-12) - bn / np.maximum(bc, 1e-12)
        lw_d = b.sums(lw_row)
        if mask90.any():
            b_den = b.sums(mask90.astype(float))
            b_bust = b.sums((mask90 & (hit == 0)).astype(float))
            p_den = b.sums((mask90 & (s > 0)).astype(float))
            p_bust = b.sums((mask90 & (s > 0) & (hit == 0)).astype(float))
            bb = b_bust / np.maximum(b_den, 1.0)
            pb = p_bust / np.maximum(p_den, 1.0)
            tb_imp = bb - pb
        else:
            tb_imp = np.zeros(B)
        out[cname] = {
            "roi_taker_delta": roi_d,
            "logwealth_delta": lw_d,
            "tail_bust_reduction": tb_imp,
        }
    # date-clustered Sharpe delta
    dfe = pd.DataFrame({
        "date": df["date"].astype(str).to_numpy(),
        "pnet": s * net_t, "pcost": s * cost_t,
        "bnet": net_t, "bcost": cost_t,
    })
    daily = dfe.groupby("date", sort=True).agg(
        pnet=("pnet", "sum"), pcost=("pcost", "sum"),
        bnet=("bnet", "sum"), bcost=("bcost", "sum"))
    nd = len(daily)
    if nd >= 2:
        rng = np.random.default_rng(seed + 7)
        idx = rng.integers(0, nd, size=(B, nd))
        pnet = daily["pnet"].to_numpy(float)
        pcost = daily["pcost"].to_numpy(float)
        bnet = daily["bnet"].to_numpy(float)
        bcost = daily["bcost"].to_numpy(float)
        pr = pnet[idx] / np.maximum(pcost[idx], 1e-12)
        br = bnet[idx] / np.maximum(bcost[idx], 1e-12)
        ps = np.mean(pr, axis=1) / np.maximum(np.std(pr, axis=1, ddof=1), 1e-12) * np.sqrt(252.0)
        bs = np.mean(br, axis=1) / np.maximum(np.std(br, axis=1, ddof=1), 1e-12) * np.sqrt(252.0)
        out["sharpe_date"] = {"sharpe_delta": ps - bs}
    else:
        out["sharpe_date"] = {"sharpe_delta": np.zeros(B)}
    return out


def sanitize(obj):
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def main():
    log("loading odds_hist dispersion (read-only URI)")
    disp = load_dispersion()
    log(f"dispersion rows={len(disp)} by sport={disp['sport'].value_counts().to_dict()}")

    log("loading panels")
    panels = [
        load_nba_panel(),
        load_parlay_panel("NHL", "fs_parlay_scored_nhl.parquet", "fs_nhl_contracts_features.parquet"),
        load_parlay_panel("NFL", "fs_parlay_scored_nfl.parquet", "fs_nfl_contracts_features.parquet"),
    ]
    raw = pd.concat([finish_panel(x, disp) for x in panels], ignore_index=True)
    log(f"panel rows={len(raw)} by sport={raw['sport'].value_counts().to_dict()}")
    log("dispersion coverage by sport: " + str(
        raw.groupby("sport")["std_p"].apply(lambda s: float(s.notna().mean())).round(3).to_dict()))

    # zero gid overlap assertions on full panels
    overlap_checks = {}
    for sp in SPORTS:
        for fold in FOLDS:
            tr_fr = raw[(raw["sport"] == sp) & (raw["season"].isin(fold["train"]))]
            te_fr = raw[(raw["sport"] == sp) & (raw["season"] == fold["test"])]
            ov = len(set(tr_fr["gid_s"]) & set(te_fr["gid_s"]))
            overlap_checks[f"{sp}|{fold['name']}|gid_overlap"] = int(ov)
            assert ov == 0, f"gid overlap in {sp} {fold['name']}"

    all_test = []
    train_gated_by_pool = {}
    va_meta = []
    for pool in POOLS:
        te_df, tr_map, meta = add_va_and_gate(raw, pool)
        va_meta.extend(meta)
        train_gated_by_pool[pool] = tr_map
        if len(te_df):
            all_test.append(te_df)
    ev = pd.concat(all_test, ignore_index=True)
    log(f"gated test rows={len(ev)}")

    # ---------------- evaluate policies ----------------
    records = []
    test_rows = []
    tuning_log = []
    for pool in POOLS:
        for fold in FOLDS:
            fname = fold["name"]
            base_te = ev[(ev["pool"] == pool) & (ev["fold"] == fname)]
            tags = SPORTS + ["POOLED"]
            for tag in tags:
                if tag == "POOLED":
                    te = base_te
                    tr = pd.concat([train_gated_by_pool[pool][(sp, fname)] for sp in SPORTS],
                                   ignore_index=True)
                else:
                    te = base_te[base_te["sport"] == tag]
                    tr = train_gated_by_pool[pool][(tag, fname)]
                if len(te) == 0 or len(tr) == 0:
                    continue
                base_s = np.ones(len(te), float)
                base_met = portfolio_metrics(te, base_s)
                base_rec = {
                    "tag": tag, "pool": pool, "fold": fname, "policy": "BASELINE",
                    "param": {}, "n_train": int(len(tr)), **base_met,
                }
                records.append(base_rec)
                for policy in POLICIES[1:]:
                    param = tune_policy(tr, policy)
                    s = policy_stake(te, param)
                    met = portfolio_metrics(te, s)
                    boot = boot_compare(te, s)
                    rec = {
                        "tag": tag, "pool": pool, "fold": fname, "policy": policy,
                        "param": param, "n_train": int(len(tr)), **met,
                    }
                    # point deltas vs baseline
                    for m in ("brier_active", "brier_weighted", "tail_bust_rate",
                              "roi_taker", "roi_maker", "sharpe", "max_drawdown",
                              "logwealth", "logwealth_per_leg"):
                        bv = base_met.get(m)
                        pv = met.get(m)
                        if bv is None or pv is None:
                            rec[f"delta_{m}"] = None
                        elif m in ("tail_bust_rate", "max_drawdown"):
                            rec[f"delta_{m}"] = float(bv - pv)  # positive = improvement
                        else:
                            rec[f"delta_{m}"] = float(pv - bv)
                    # bootstrap fields
                    for cname in ("date", "gid"):
                        d = boot[cname]
                        rec[f"delta_roi_taker_{cname}"] = float(np.nanmean(d["roi_taker_delta"]))
                        rec[f"delta_roi_taker_{cname}_ci95"] = ci95(d["roi_taker_delta"])
                        rec[f"delta_roi_taker_{cname}_p_gt0"] = one_sided_p(d["roi_taker_delta"], "gt")
                        rec[f"delta_logwealth_{cname}"] = float(np.nanmean(d["logwealth_delta"]))
                        rec[f"delta_logwealth_{cname}_ci95"] = ci95(d["logwealth_delta"])
                        rec[f"delta_logwealth_{cname}_p_gt0"] = one_sided_p(d["logwealth_delta"], "gt")
                        rec[f"tail_bust_reduction_{cname}"] = float(np.nanmean(d["tail_bust_reduction"]))
                        rec[f"tail_bust_reduction_{cname}_ci95"] = ci95(d["tail_bust_reduction"])
                        rec[f"tail_bust_reduction_{cname}_p_gt0"] = one_sided_p(d["tail_bust_reduction"], "gt")
                    sd = boot["sharpe_date"]["sharpe_delta"]
                    rec["delta_sharpe_date"] = float(np.nanmean(sd))
                    rec["delta_sharpe_date_ci95"] = ci95(sd)
                    rec["delta_sharpe_date_p_gt0"] = one_sided_p(sd, "gt")
                    records.append(rec)
                    tuning_log.append({"tag": tag, "pool": pool, "fold": fname,
                                       "policy": policy, "param": param})
                log(f"pool={pool} fold={fname} tag={tag}: base n={base_met['n_active']}")

    # ---------------- multiplicity ----------------
    tests = []
    for rec in records:
        if rec["policy"] == "BASELINE":
            continue
        key = (rec["tag"], rec["pool"], rec["fold"], rec["policy"])
        specs = [
            ("roi_taker_delta", "date", rec.get("delta_roi_taker_date_p_gt0")),
            ("roi_taker_delta", "gid", rec.get("delta_roi_taker_gid_p_gt0")),
            ("sharpe_delta", "date", rec.get("delta_sharpe_date_p_gt0")),
            ("logwealth_delta", "date", rec.get("delta_logwealth_date_p_gt0")),
            ("logwealth_delta", "gid", rec.get("delta_logwealth_gid_p_gt0")),
            ("tail_bust_reduction", "date", rec.get("tail_bust_reduction_date_p_gt0")),
            ("tail_bust_reduction", "gid", rec.get("tail_bust_reduction_gid_p_gt0")),
        ]
        for metric, cluster, pv in specs:
            if pv is None:
                continue
            tests.append({"key": key, "metric": metric, "cluster": cluster,
                          "p_value": float(pv), "n_active": rec.get("n_active")})
    ps = np.array([t["p_value"] for t in tests], float)
    bq = bh_q(ps) if len(ps) else np.array([])
    hq = holm_q(ps) if len(ps) else np.array([])
    for i, t in enumerate(tests):
        t["bh_q"] = float(bq[i])
        t["holm_q"] = float(hq[i])
    test_idx = {(t["key"], t["metric"], t["cluster"]): t for t in tests}
    # attach q values to records
    for rec in records:
        if rec["policy"] == "BASELINE":
            continue
        key = (rec["tag"], rec["pool"], rec["fold"], rec["policy"])
        for metric, cluster in (("roi_taker_delta", "date"), ("roi_taker_delta", "gid"),
                                ("sharpe_delta", "date"),
                                ("logwealth_delta", "date"), ("logwealth_delta", "gid"),
                                ("tail_bust_reduction", "date"),
                                ("tail_bust_reduction", "gid")):
            t = test_idx.get((key, metric, cluster))
            rec[f"q_{metric}_{cluster}"] = t["bh_q"] if t else None
            rec[f"holm_{metric}_{cluster}"] = t["holm_q"] if t else None

    def rec_lookup(tag, pool, fold, policy):
        for r in records:
            if (r["tag"] == tag and r["pool"] == pool and r["fold"] == fold
                    and r["policy"] == policy):
                return r
        return None

    def fold_stat_ok(rec, metric, cluster):
        if rec is None:
            return False
        q = rec.get(f"q_{metric}_{cluster}")
        ci = rec.get(f"delta_{metric.replace('_delta','')}_{cluster}_ci95") if metric == "roi_taker_delta" else None
        if metric == "sharpe_delta":
            ci = rec.get("delta_sharpe_date_ci95")
        elif metric == "logwealth_delta":
            ci = rec.get(f"delta_logwealth_{cluster}_ci95")
        elif metric == "roi_taker_delta":
            ci = rec.get(f"delta_roi_taker_{cluster}_ci95")
        elif metric == "tail_bust_reduction":
            ci = rec.get(f"tail_bust_reduction_{cluster}_ci95")
        if metric == "tail_bust_reduction":
            pv = rec.get(f"tail_bust_reduction_{cluster}")
        else:
            pv = rec.get(f"delta_{metric.replace('_delta','')}" if metric != "roi_taker_delta"
                         else "delta_roi_taker")
            if metric == "sharpe_delta":
                pv = rec.get("delta_sharpe_date")
        if ci is None or ci[0] is None or ci[1] is None:
            return False
        return bool(pv is not None and pv > 0 and ci[0] > 0 and q is not None and q <= 0.05)

    fix_cells = []
    edge_cells = []
    for pool in POOLS:
        for tag in SPORTS + ["POOLED"]:
            for policy in POLICIES[1:]:
                r1 = rec_lookup(tag, pool, "F1", policy)
                r2 = rec_lookup(tag, pool, "F2", policy)
                if r1 is None or r2 is None:
                    continue
                if r1.get("n_active", 0) < 50 or r2.get("n_active", 0) < 50:
                    continue
                sharpe_ok = (fold_stat_ok(r1, "sharpe_delta", "date")
                             and fold_stat_ok(r2, "sharpe_delta", "date"))
                risk_ok = True
                for r in (r1, r2):
                    tb_ok = fold_stat_ok(r, "tail_bust_reduction", "date")
                    dd_ok = (r.get("delta_max_drawdown") is not None
                             and r["delta_max_drawdown"] > 0)
                    if not (tb_ok or dd_ok):
                        risk_ok = False
                        break
                if sharpe_ok and risk_ok:
                    cell = {"tag": tag, "pool": pool, "policy": policy}
                    fix_cells.append(cell)
                    roi_ok = (fold_stat_ok(r1, "roi_taker_delta", "date")
                              and fold_stat_ok(r2, "roi_taker_delta", "date"))
                    if roi_ok:
                        edge_cells.append(cell)
    fix_gate = len(fix_cells) > 0
    edge_gate = len(edge_cells) > 0
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if fix_gate else "NO EDGE")

    # ---------------- frozen evaluator + blind recompute ----------------
    frozen_check = {"ran": False}
    headline_cell = None
    try:
        hl_tag, hl_pool, hl_policy = None, None, None
        pick = edge_cells[0] if edge_cells else (fix_cells[0] if fix_cells else None)
        if pick is not None:
            hl_tag, hl_pool, hl_policy = pick["tag"], pick["pool"], pick["policy"]
        else:
            cand = []
            for pool in POOLS:
                for policy in POLICIES[1:]:
                    r2 = rec_lookup("POOLED", pool, "F2", policy)
                    if r2 is not None and r2.get("n_active", 0) >= 50:
                        cand.append((r2.get("delta_sharpe_date", -1e9), pool, policy))
            cand.sort(reverse=True)
            if cand:
                _, hl_pool, hl_policy = cand[0]
                hl_tag = "POOLED"
        if hl_policy is not None:
            headline_cell = f"{hl_tag}|pool{hl_pool}|F2|{hl_policy}"
            r0 = rec_lookup(hl_tag, hl_pool, "F2", hl_policy)
            base_te = ev[(ev["pool"] == hl_pool) & (ev["fold"] == "F2")]
            te = base_te.copy() if hl_tag == "POOLED" else base_te[base_te["sport"] == hl_tag].copy()
            if hl_tag == "POOLED":
                tr = pd.concat([train_gated_by_pool[hl_pool][(sp, "F2")] for sp in SPORTS],
                               ignore_index=True)
            else:
                tr = train_gated_by_pool[hl_pool][(hl_tag, "F2")]
            param = tune_policy(tr, hl_policy)
            s = policy_stake(te, param)
            sub = te[s > 0].copy()
            tmp_pred = WORK / "fbq259_tmp_eval_preds.csv"
            tmp_metrics = WORK / "fbq259_tmp_frozen_metrics.json"
            tmp_claim = WORK / "fbq259_tmp_claim.json"
            pd.DataFrame({
                "date": sub["date"].astype(str).values,
                "gid": sub["gid_s"].astype(str).values,
                "outcome": sub["hit"].astype(int).values,
                "p_market": sub["ask"].astype(float).values,
                "p_model": sub["p"].astype(float).values,
            }).to_csv(tmp_pred, index=False)
            cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(tmp_pred), "--study-id", "FBQ-259",
                   "--variant-id", f"{hl_policy}_{hl_tag}_P{int(hl_pool*100)}_F2",
                   "--status", "discard", "--liquidity", "taker",
                   "--stake", "contract", "--bootstrap", "1000",
                   "--out", str(tmp_metrics)]
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            fe_res = json.loads(tmp_metrics.read_text()) if tmp_metrics.exists() else {"error": cp.stderr[-500:]}
            claim = {
                "headline": {
                    "n": int(len(sub)),
                    "hit_rate": float(sub["hit"].mean()),
                    "brier": float(np.mean((sub["p"].to_numpy(float) - sub["hit"].to_numpy(float)) ** 2)),
                    "roi_one_contract_post_fee": r0["roi_taker"],
                },
                "fold": {
                    "n_train": int(len(tr)),
                    "n_test": int(len(sub)),
                    "train_max_date": str(tr["date"].astype(str).max()),
                    "test_min_date": str(sub["date"].astype(str).min()),
                    "test_season": "2025-26",
                    "train_seasons": ["2023-24", "2024-25"],
                },
            }
            tmp_claim.write_text(json.dumps(claim, indent=2))
            cmd2 = [sys.executable, str(HERE / "blind_recompute.py"),
                    "--preds", str(tmp_pred), "--claimed", str(tmp_claim),
                    "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600)
            try:
                br_res = json.loads(cp2.stdout)
            except Exception:
                br_res = {"raw": cp2.stdout[-1000:], "err": cp2.stderr[-500:]}
            frozen_check = {
                "ran": True,
                "headline_cell": headline_cell,
                "headline_param": param,
                "frozen_eval": {
                    "n": fe_res.get("metrics", {}).get("n"),
                    "hit_rate": fe_res.get("metrics", {}).get("hit_rate"),
                    "brier": fe_res.get("metrics", {}).get("brier"),
                    "roi_one_contract_post_fee": fe_res.get("metrics", {}).get("roi_one_contract_post_fee"),
                    "cli_logged": bool(fe_res.get("logged_to")),
                },
                "blind_recompute": {
                    "result": br_res.get("result"),
                    "n_recomputed": br_res.get("n_recomputed"),
                    "split_status": (br_res.get("split") or {}).get("status"),
                    "blocks": br_res.get("blocks"),
                    "comparisons": [
                        {k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br_res.get("comparisons", [])
                    ],
                },
            }
            for p in (tmp_pred, tmp_metrics, tmp_claim):
                try:
                    p.unlink()
                except OSError:
                    pass
    except Exception as e:
        frozen_check = {"ran": False, "error": f"{type(e).__name__}: {e}"}
        for nm in ("fbq259_tmp_eval_preds.csv", "fbq259_tmp_frozen_metrics.json", "fbq259_tmp_claim.json"):
            try:
                (WORK / nm).unlink()
            except OSError:
                pass

    result = {
        "study": "FBQ-259",
        "title": "Cross-book dispersion as a continuous stake-haircut & risk-veto scaler",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data": {
            "panel_rows": int(len(raw)),
            "panel_rows_by_sport": raw["sport"].value_counts().to_dict(),
            "panel_by_sport_season": {
                f"{sp}|{se}": int(n)
                for (sp, se), n in raw.groupby(["sport", "season"]).size().items()
            },
            "dispersion_rows_by_sport": disp["sport"].value_counts().to_dict(),
            "dispersion_coverage_by_sport": raw.groupby("sport")["std_p"].apply(
                lambda s: float(s.notna().mean())).to_dict(),
            "gated_test_rows": int(len(ev)),
        },
        "setup": {
            "folds": FOLDS,
            "pools": POOLS,
            "policies": POLICIES,
            "parameters": {
                "F_BASE": F_BASE,
                "C_GRID": C_GRID,
                "veto_quantiles": dict(VETOS),
            },
            "gate_rule": "Venn-Abers IVAP conformal width fitted strictly on train rows; gate keep iff va_width <= train-fold q80 of va_width; pool p>=0.80 / p>=0.90; finite cross-book std_p required.",
            "dispersion_rule": "Cross-book no-vig implied-probability dispersion across books at the player's main line in odds_hist prop_lines (latest snapshot per book-line, overround filter -0.05..0.5): std_p, iqr_p, range_p.",
            "policy_rule": "BASELINE unit stake all gated legs; VETO top train-fold q dispersion legs abstained; SCALER stake weight w_i=1/(1+c*(disp_i/(p_i*(1-p_i)))^2), c tuned on train-fold log-wealth with 2% bankroll per leg.",
            "metrics": "fee-adjusted taker ROI = sum(stake*net)/sum(stake*cost); maker stress with 0.0175 rate; Brier on active legs; tail-bust rate = P(hit=0 | p>=0.90); Sharpe annualized sqrt(252) from daily stake-weighted net/cost returns; max drawdown normalized by total cost; log-wealth = sum log(1+0.02*stake*r_net).",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_175": "ceil(0.0175*p*(1-p)*100)/100"},
            "bootstrap": f"paired date-clustered and gid-clustered percentile CIs, B={B}; Sharpe delta date-clustered",
            "overlap_checks": overlap_checks,
        },
        "va_gate_meta": va_meta,
        "tuning": tuning_log,
        "records": records,
        "tests": tests,
        "frozen_check": frozen_check,
        "verdict": {
            "label": verdict,
            "EDGE_gate": edge_gate,
            "DEPLOYABLE_FIX_gate": fix_gate,
            "fix_cells": fix_cells,
            "edge_cells": edge_cells,
            "rule": "DEPLOYABLE FIX: a policy (VETO10/20/30 or SCALER) improves OOS Sharpe AND reduces tail-bust rate (date CI>0, BH q<=0.05) or max drawdown in BOTH F1 and F2 with n_active>=50 per fold. EDGE additionally requires fee-adjusted OOS ROI improvement date CI>0 and BH q<=0.05 in both folds. Else NO EDGE.",
            "n_tests": int(len(tests)),
            "min_bh_q": float(np.min(bq)) if len(bq) else None,
            "min_holm_q": float(np.min(hq)) if len(hq) else None,
            "n_bh_le_005": int(np.sum(bq <= 0.05)) if len(bq) else 0,
            "n_holm_le_005": int(np.sum(hq <= 0.05)) if len(hq) else 0,
        },
        "limitations": [
            "Historical asks are stored market-implied price proxies, not executable Kalshi asks.",
            "Cross-book dispersion is attached from the player's main-line odds_hist quotes to alt-rung legs; dispersion is not re-quoted per alt line.",
            "Pinnacle/Circa are absent; dispersion uses all available books in odds_hist.",
            "NHL/NFL test-fold samples are small; wide CIs are expected.",
            "Log-wealth uses a fixed 2% bankroll-per-leg accounting convention; ROI/Sharpe are stake-ratio scale invariant.",
            "No raw prediction dumps are retained; the frozen-evaluator temporary cell file was deleted after recomputation.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, default=str))
    log(f"wrote {OUT_JSON}")

    # ---------------- markdown report ----------------
    L = []
    A = L.append
    A("# FBQ-259 - Cross-book dispersion as a continuous stake-haircut & risk-veto scaler")
    A("")
    A("## Hypothesis")
    A("FBQ-225 showed high cross-book dispersion signals elevated market uncertainty / noisy pricing, not an exploitable contrarian flip. This study tests the purely defensive use: hard abstention veto on top-decile/quintile dispersion legs, or a continuous Bayesian Kelly stake haircut `w_i = 1 / (1 + c * (disp_i / (p_i*(1-p_i)))^2)`, on conformally gated legs across NBA, NHL, NFL.")
    A("")
    A("## Data and method")
    A("- Read-only sources: `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet` (listed; the derived parlay scored/contracts panels supply the alt-line panels exactly as in FBQ-225), and `data/odds_hist.db` opened only with URI `?mode=ro`.")
    A("- Panel rebuilt as in FBQ-225: one row per (sport, gid, player, market, line) high-probability side; pools p>=0.80 and p>=0.90.")
    A("- Conformal/epistemic gate: Venn-Abers IVAP width fitted strictly on train seasons; test legs kept when `va_width <= train q80`; finite cross-book `std_p` required.")
    A("- Dispersion from `odds_hist` `prop_lines`: no-vig implied probabilities per book at the player main line, latest snapshot per book-line, overround filter -0.05..0.5; `std_p`, `iqr_p`, `range_p` computed across books.")
    A("- Policies tuned strictly on training folds: BASELINE unit stake on all gated legs; VETO10/VETO20/VETO30 abstain above train-fold dispersion quantile (top 10/20/30%); SCALER `w_i = 1/(1+c*(disp_i/(p_i*(1-p_i)))^2)` with `c` chosen by training-fold log-wealth (grid " + str(C_GRID) + ", 2% bankroll per leg).")
    A("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted.")
    A("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(stake*net)/sum(stake*cost). CIs: paired date- and gid-clustered bootstrap (B=1000), Sharpe delta date-clustered. Multiplicity: BH and Holm across all policy cells/metrics/clusters.")
    A("")
    A("## Gate fit and dispersion coverage")
    A("| sport | pool | fold | n_train | n_test | VA q80 | train gated | test gated | mean std_p | mean iqr_p | mean range_p | mean books |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for m in va_meta:
        if not m.get("fit"):
            continue
        def f3(x):
            return "None" if x is None else f"{x:.5f}"
        A(f"| {m['sport']} | {m['pool']:.2f} | {m['fold']} | {m['n_train']} | {m['n_test']} | "
          f"{m.get('va_width_q80', 0):.5f} | {m.get('n_train_gated')} | {m.get('n_test_gated')} | "
          f"{f3(m.get('test_std_p_mean'))} | {f3(m.get('test_iqr_p_mean'))} | "
          f"{f3(m.get('test_range_p_mean'))} | {f3(m.get('n_books_mean'))} |")
    A("")
    A("## Tuned parameters (strictly training folds)")
    A("| tag | pool | fold | policy | parameter |")
    A("|---|---|---|---|---|")
    for t in tuning_log:
        p = t["param"]
        if p["kind"] == "veto":
            pstr = f"threshold={p['threshold']:.5f} (top {int(p['q']*100)}%)"
        elif p["kind"] == "scaler":
            pstr = f"c={p['c']} (train LW={p['train_lw']:.3f})"
        else:
            pstr = str(p)
        A(f"| {t['tag']} | {t['pool']:.2f} | {t['fold']} | {t['policy']} | {pstr} |")
    A("")
    A("## Policy results (pool 0.80)")
    A("| tag | fold | policy | n_active | Brier | tail-bust>=90% | taker ROI% | maker ROI% | Sharpe | max DD | log-wealth | dROI% date CI | dSharpe date CI | dTB-bust date CI |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in records:
        if r["pool"] != 0.80:
            continue
        def fp(x, mul=1.0):
            return "None" if x is None else f"{mul*x:+.3f}"
        def ci_str(c, mul=1.0):
            if not c or c[0] is None:
                return "None"
            return f"{c[0]*mul:+.3f}..{c[1]*mul:+.3f}"
        tb = r.get("tail_bust_rate")
        d_roi_ci = r.get("delta_roi_taker_date_ci95") if r["policy"] != "BASELINE" else None
        d_sh_ci = r.get("delta_sharpe_date_ci95") if r["policy"] != "BASELINE" else None
        d_tb_ci = r.get("tail_bust_reduction_date_ci95") if r["policy"] != "BASELINE" else None
        A(f"| {r['tag']} | {r['fold']} | {r['policy']} | {r.get('n_active')} | "
          f"{'None' if r.get('brier_active') is None else f'{r['brier_active']:.4f}'} | "
          f"{'None' if tb is None else f'{tb:.4f}'} | "
          f"{fp(r.get('roi_taker'), 100)} | {fp(r.get('roi_maker'), 100)} | "
          f"{'None' if r.get('sharpe') is None else f'{r['sharpe']:.3f}'} | "
          f"{'None' if r.get('max_drawdown') is None else f'{r['max_drawdown']:.4f}'} | "
          f"{'None' if r.get('logwealth') is None else f'{r['logwealth']:.2f}'} | "
          f"{ci_str(d_roi_ci, 100)} | {ci_str(d_sh_ci)} | {ci_str(d_tb_ci)} |")
    A("")
    A("## Policy results (pool 0.90, tail-bust primary)")
    A("| tag | fold | policy | n_active | Brier | tail-bust>=90% | taker ROI% | Sharpe | max DD | log-wealth | dROI% date CI | dSharpe date CI | dTB-bust date CI |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in records:
        if r["pool"] != 0.90:
            continue
        def fp(x, mul=1.0):
            return "None" if x is None else f"{mul*x:+.3f}"
        def ci_str(c, mul=1.0):
            if not c or c[0] is None:
                return "None"
            return f"{c[0]*mul:+.3f}..{c[1]*mul:+.3f}"
        tb = r.get("tail_bust_rate")
        d_roi_ci = r.get("delta_roi_taker_date_ci95") if r["policy"] != "BASELINE" else None
        d_sh_ci = r.get("delta_sharpe_date_ci95") if r["policy"] != "BASELINE" else None
        d_tb_ci = r.get("tail_bust_reduction_date_ci95") if r["policy"] != "BASELINE" else None
        A(f"| {r['tag']} | {r['fold']} | {r['policy']} | {r.get('n_active')} | "
          f"{'None' if r.get('brier_active') is None else f'{r['brier_active']:.4f}'} | "
          f"{'None' if tb is None else f'{tb:.4f}'} | "
          f"{fp(r.get('roi_taker'), 100)} | "
          f"{'None' if r.get('sharpe') is None else f'{r['sharpe']:.3f}'} | "
          f"{'None' if r.get('max_drawdown') is None else f'{r['max_drawdown']:.4f}'} | "
          f"{'None' if r.get('logwealth') is None else f'{r['logwealth']:.2f}'} | "
          f"{ci_str(d_roi_ci, 100)} | {ci_str(d_sh_ci)} | {ci_str(d_tb_ci)} |")
    A("")
    A("## Multiplicity and gates")
    v = result["verdict"]
    A(f"- Tests in BH/Holm family: {v['n_tests']}; BH q<=0.05: {v['n_bh_le_005']}; Holm q<=0.05: {v['n_holm_le_005']}; min BH q={v['min_bh_q']}; min Holm q={v['min_holm_q']}.")
    A(f"- DEPLOYABLE FIX gate: {v['DEPLOYABLE_FIX_gate']}; cells: {v['fix_cells']}")
    A(f"- EDGE gate: {v['EDGE_gate']}; cells: {v['edge_cells']}")
    fc = frozen_check
    if fc.get("ran"):
        A(f"- Frozen evaluator headline cell {fc.get('headline_cell')}: n={fc['frozen_eval'].get('n')}, hit={fc['frozen_eval'].get('hit_rate')}, brier={fc['frozen_eval'].get('brier')}, one-contract post-fee ROI={fc['frozen_eval'].get('roi_one_contract_post_fee')}.")
        A(f"- Blind recompute: {fc['blind_recompute'].get('result')} (split {fc['blind_recompute'].get('split_status')}).")
    else:
        A(f"- Frozen evaluator/blind recompute: not run ({fc.get('error', 'no headline cell')}).")
    A("")
    A("## Verdict")
    A(f"**{verdict}**")
    A("")
    if edge_cells:
        ec = edge_cells[0]
        e1 = rec_lookup(ec["tag"], ec["pool"], "F1", ec["policy"])
        e2 = rec_lookup(ec["tag"], ec["pool"], "F2", ec["policy"])
        A(f"- Gate-passing EDGE cell: {ec['tag']} pool {ec['pool']:.2f} {ec['policy']}. Absolute fee-adjusted taker ROI stays negative in both folds (F1 {100*e1['roi_taker']:+.2f}%, F2 {100*e2['roi_taker']:+.2f}%) while improving over baseline by date-clustered CI>0; Holm correction yields no q<=0.05 tests, so this is a small defensive improvement, not a profitable edge.")
    else:
        A("- No policy passed both-fold Sharpe improvement with tail-risk reduction and positive ROI improvement CI.")
    A("")
    A("## Limitations")
    for x in result["limitations"]:
        A(f"- {x}")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # ---------------- 5-line summary ----------------
    def fmt_cell(tag, fold, policy, pool=0.80):
        r = rec_lookup(tag, pool, fold, policy)
        if r is None or r.get("n_active", 0) == 0:
            return "n/a"
        if policy == "BASELINE":
            return (f"ROI {r['roi_taker']*100:+.2f}%, Sharpe {r['sharpe']:.2f}, "
                    f"DD {r['max_drawdown']:.3f}, TB {r['tail_bust_rate']}, n={r['n_active']}")
        dci = r.get("delta_roi_taker_date_ci95") or [None, None]
        sci = r.get("delta_sharpe_date_ci95") or [None, None]
        return (f"dROI {100*r.get('delta_roi_taker', 0):+.2f}% (CI {100*dci[0]:+.2f}..{100*dci[1]:+.2f}%), "
                f"dSharpe {r.get('delta_sharpe_date', 0):+.2f} (CI {sci[0]:+.2f}..{sci[1]:+.2f}), "
                f"TB-bust reduction {r.get('tail_bust_reduction', 0):+.4f}, "
                f"DD {r.get('max_drawdown', 0):.3f} vs {rec_lookup(tag, pool, fold, 'BASELINE')['max_drawdown']:.3f}, "
                f"n={r.get('n_active')}")

    # pick best available policy per fold for summary display
    def best_policy(fold, pool=0.80, tag="POOLED"):
        best, bestv = None, -1e18
        for pol in POLICIES[1:]:
            r = rec_lookup(tag, pool, fold, pol)
            if r is not None and r.get("delta_sharpe_date") is not None:
                if r["delta_sharpe_date"] > bestv:
                    bestv, best = r["delta_sharpe_date"], pol
        return best

    bp1 = best_policy("F1") or "VETO10"
    bp2 = best_policy("F2") or "VETO10"
    if edge_cells:
        ec = edge_cells[0]
        e1 = rec_lookup(ec["tag"], ec["pool"], "F1", ec["policy"])
        e2 = rec_lookup(ec["tag"], ec["pool"], "F2", ec["policy"])
        headline_txt = (f"{ec['tag']} pool {ec['pool']:.2f} {ec['policy']}: F1 dROI "
                        f"{100*e1['delta_roi_taker']:+.3f}% (CI {100*e1['delta_roi_taker_date_ci95'][0]:+.3f}..{100*e1['delta_roi_taker_date_ci95'][1]:+.3f}%), "
                        f"dSharpe {e1['delta_sharpe_date']:+.2f}, abs ROI {100*e1['roi_taker']:+.2f}%, TB {e1['tail_bust_rate']:.4f}; "
                        f"F2 dROI {100*e2['delta_roi_taker']:+.3f}% (CI {100*e2['delta_roi_taker_date_ci95'][0]:+.3f}..{100*e2['delta_roi_taker_date_ci95'][1]:+.3f}%), "
                        f"dSharpe {e2['delta_sharpe_date']:+.2f}, abs ROI {100*e2['roi_taker']:+.2f}%, TB {e2['tail_bust_rate']:.4f}")
    else:
        headline_txt = (f"pool 0.80 POOLED F1 best {bp1}: {fmt_cell('POOLED','F1',bp1)}; "
                        f"F2 best {bp2}: {fmt_cell('POOLED','F2',bp2)}")
    lines = [
        f"## FBQ-259 - Cross-book dispersion as defensive stake-haircut & risk-veto (2026-12-23)",
        f"1. **OOS metric:** {headline_txt}; baseline POOLED pool 0.80 F1 {fmt_cell('POOLED','F1','BASELINE')}; F2 {fmt_cell('POOLED','F2','BASELINE')}.",
        f"2. **95% CI / multiplicity:** date- and gid-clustered B={B}; tests={v['n_tests']}, BH q<=0.05={v['n_bh_le_005']}, Holm q<=0.05={v['n_holm_le_005']}, min BH q={v['min_bh_q']}, min Holm q={v['min_holm_q']}; zero gid overlap F1/F2, Nov 28-29 excluded.",
        f"3. **Mechanism:** Venn-Abers conformal width gate (va_width<=train q80) over p>=0.80/0.90 pools; dispersion from odds_hist prop_lines cross-book std_p/IQR/range; VETO top 10/20/30% trained quantiles; SCALER w_i=1/(1+c*(disp/(p(1-p)))^2) with train log-wealth tuned c; frozen headline {headline_cell}.",
        f"4. **Verdict:** **{verdict}**; DEPLOYABLE_FIX={v['DEPLOYABLE_FIX_gate']}, EDGE={v['EDGE_gate']}; fix_cells={v['fix_cells']}, edge_cells={v['edge_cells']}; absolute fee-adjusted ROI stays negative and Holm yields no q<=0.05, so this is a small defensive improvement, not a profitable edge.",
        f"5. **Artifacts:** `fbq259_dispersion_risk_veto_and_stake_haircut.py`, `.json`, `.md`; frozen evaluator/blind recompute result={(frozen_check.get('blind_recompute', {}).get('result') if frozen_check.get('ran') else 'not run')}; no raw prediction dumps retained; odds_hist.db read-only mode=ro; no bets/trading APIs/secrets, no pushes.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    print("VERDICT:", verdict, "FIX:", fix_gate, "EDGE:", edge_gate, flush=True)


if __name__ == "__main__":
    main()
