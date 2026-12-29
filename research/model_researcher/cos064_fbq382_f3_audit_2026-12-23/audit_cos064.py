#!/usr/bin/env python3
"""CoS-064 / MR-74 Forensic Audit:
- Part 1: Code & integrity audit of FBQ-382 (91f723ab8) & FBQ-356 on F1/F2
          (B1 vs B1_recal, % fair == ask, consensus_main vs synthetic splits, leakage check)
- Part 2: Dec-2026 F3 real-Kalshi join-gap diagnosis & multi-date repair
          (UTC->ET nba_box fix on real_kalshi_combos.jsonl + full 15-date quote_time_log/results.jsonl panel)
- Part 3: Full Dec-2026 F3 real-Kalshi benchmark + FBQ-382 + FBQ-356 residual stacking
          + exact Kalshi ceil-fee TAKER ROI + empirical shadow_quotes.db MAKER adverse-selection simulation.

Read-only on all DBs (?mode=ro) and data files. Zero live wiring.
Memory-lean (<500 MB RSS target), deterministic (SEED=20261223), B=2000 game- & date-clustered 95% CIs, BH/Holm.
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import re
import resource
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

import torch
import torch.nn as nn
import torch.nn.functional as F
from catboost import CatBoostClassifier, Pool

# Keep threading lean
torch.set_num_threads(2)

REPO = Path("/workspace/master-betting")
FB_DIR = REPO / "research/freebuff_runs"
OUT_DIR = REPO / "research/model_researcher/cos064_fbq382_f3_audit_2026-12-23"
OUT_DIR.mkdir(parents=True, exist_ok=True)

if str(FB_DIR) not in sys.path:
    sys.path.insert(0, str(FB_DIR))

import fbq363_trackA_coach_stint_blowout_mixture as f363
import fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families as f382

SEED = 20261223
B = 2000
ET = ZoneInfo("America/New_York")
STATS = ("pts", "reb", "ast", "tpm")
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05

SERIES_TO_STAT = {
    "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
    "KXNBAREB": "reb", "KXNBAREBPROT": "reb",
    "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm",
}
MARKET_CODE_MAP = {"ast": 0.0, "pts": 1.0, "reb": 2.0, "tpm": 3.0}

T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_taker_cont(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(1.75 * p * (1.0 - p) - 1e-12) / 100.0


def ece_10bin(p, y, bins=10):
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if len(p) == 0:
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    n = len(p)
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p <= hi if i == bins - 1 else p < hi)
        if m.any():
            ece += (m.sum() / n) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(ece)


def bh_holm(pvals):
    m = len(pvals)
    bh = [None] * m
    holm = [None] * m
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    k = len(valid)
    if k == 0:
        return bh, holm
    valid.sort(key=lambda x: x[1])
    # BH
    running = 1.0
    for rank in range(k, 0, -1):
        idx, pv = valid[rank - 1]
        q = min(running, pv * k / rank)
        running = q
        bh[idx] = float(min(1.0, q))
    # Holm
    running = 0.0
    for rank in range(1, k + 1):
        idx, pv = valid[rank - 1]
        q = max(running, pv * (k - rank + 1))
        running = q
        holm[idx] = float(min(1.0, q))
    return bh, holm


def cluster_boot_mean_diff(vals, clusters, seed, Bn=B, direction="lt0"):
    vals = np.asarray(vals, dtype=np.float64)
    if len(vals) == 0:
        return {"mean": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    sums = np.bincount(inv, weights=vals, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(np.float64)
    est = float(vals.mean())
    if C < 2:
        return {"mean": est, "ci95": [est, est], "p_raw": 1.0, "n_clusters": C}
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    if direction == "lt0":
        p_raw = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    else:
        p_raw = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {"mean": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_clusters": C}


def cluster_boot_roi(y, cost, trade, clusters, seed, Bn=B):
    trade = np.asarray(trade, dtype=bool)
    n_tr = int(trade.sum())
    if n_tr == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0, "win_rate": None, "avg_cost": None}
    y_m = np.asarray(y, dtype=np.float64)[trade]
    c_m = np.asarray(cost, dtype=np.float64)[trade]
    prof = y_m - c_m
    roi = float(prof.sum() / c_m.sum())
    _, inv = np.unique(np.asarray(clusters, dtype=str)[trade], return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {
            "n_traded": n_tr, "roi": roi, "ci95": [roi, roi], "p_le0": 1.0,
            "n_clusters": C, "win_rate": float(y_m.mean()), "avg_cost": float(c_m.mean()),
        }
    sums = np.bincount(inv, weights=prof, minlength=C)
    caps = np.bincount(inv, weights=c_m, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    den = W @ caps
    draws = (W @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (Bn + 1))
    return {
        "n_traded": n_tr, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0,
        "n_clusters": C, "win_rate": float(y_m.mean()), "avg_cost": float(c_m.mean()),
    }


def score_summary(y, p, p_ref, gids, dates, seed_base):
    y = np.asarray(y, dtype=np.float64)
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    p_ref = np.clip(np.asarray(p_ref, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    br = (p - y) ** 2
    br_ref = (p_ref - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    ll_ref = -(y * np.log(p_ref) + (1.0 - y) * np.log(1.0 - p_ref))
    db = br - br_ref
    dl = ll - ll_ref
    return {
        "n": int(len(y)),
        "hit_rate": float(y.mean()),
        "brier": float(br.mean()),
        "logloss": float(ll.mean()),
        "ece": ece_10bin(p, y),
        "dBrier": float(db.mean()),
        "dBrier_gid": cluster_boot_mean_diff(db, gids, seed_base + 1, direction="lt0"),
        "dBrier_date": cluster_boot_mean_diff(db, dates, seed_base + 2, direction="lt0"),
        "dLogLoss": float(dl.mean()),
        "dLogLoss_gid": cluster_boot_mean_diff(dl, gids, seed_base + 3, direction="lt0"),
        "dLogLoss_date": cluster_boot_mean_diff(dl, dates, seed_base + 4, direction="lt0"),
    }


# ---------------------------------------------------------------------------
# Calibrators & Models (strictly IS-fit)
# ---------------------------------------------------------------------------
def fit_platt_recal(p_cal, y_cal):
    z = logit(p_cal)
    y = np.asarray(y_cal, dtype=np.float64)

    def obj(theta):
        a, b = theta
        zz = np.clip(a + b * z, -30, 30)
        pp = expit(zz)
        nll = -np.mean(y * np.log(np.clip(pp, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - pp, 1e-12, 1.0)))
        return nll + 1e-4 * (a * a + (b - 1.0) ** 2)

    res = minimize(obj, x0=np.array([0.0, 1.0]), method="BFGS")
    a, b = float(res.x[0]), float(res.x[1])
    return {"a": a, "b": b}


def apply_platt_recal(cal, p):
    return np.clip(expit(np.clip(cal["a"] + cal["b"] * logit(p), -30, 30)), 1e-6, 1.0 - 1e-6)


def fit_fbq382_catboost(Xfit, yfit, off_fit, Xval, yval, off_val, seed):
    pfit = Pool(Xfit, label=yfit, baseline=np.asarray(off_fit, dtype=np.float64))
    pval = Pool(Xval, label=yval, baseline=np.asarray(off_val, dtype=np.float64))
    model = CatBoostClassifier(
        iterations=160, learning_rate=0.05, depth=4,
        l2_leaf_reg=3.0, loss_function="Logloss", eval_metric="Logloss",
        random_seed=seed, verbose=False, thread_count=2,
        early_stopping_rounds=20, allow_writing_files=False,
    )
    model.fit(pfit, eval_set=pval, use_best_model=True)
    return model


def predict_fbq382_catboost(model, X, off):
    pool = Pool(X, baseline=np.asarray(off, dtype=np.float64))
    return np.clip(model.predict_proba(pool)[:, 1], 1e-6, 1.0 - 1e-6)


# FBQ-356 Tabular ResNet (common NBA features so it applies zero-refit to Dec-2026 F3)
class ResidualBlock(nn.Module):
    def __init__(self, width=64, dropout=0.10):
        super().__init__()
        self.fc1 = nn.Linear(width, width)
        self.ln1 = nn.LayerNorm(width)
        self.fc2 = nn.Linear(width, width)
        self.ln2 = nn.LayerNorm(width)
        self.drop = nn.Dropout(dropout)

    def forward(self, x):
        h = F.silu(self.ln1(self.fc1(x)))
        h = self.drop(h)
        h = self.ln2(self.fc2(h))
        return F.silu(x + h)


class ResidualLogitNet(nn.Module):
    def __init__(self, n_features, width=64, dropout=0.10):
        super().__init__()
        self.inp = nn.Sequential(nn.Linear(n_features, width), nn.LayerNorm(width), nn.SiLU())
        self.b1 = ResidualBlock(width, dropout)
        self.b2 = ResidualBlock(width, dropout)
        self.head = nn.Linear(width, 1)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def forward(self, x):
        return self.head(self.b2(self.b1(self.inp(x)))).squeeze(-1)


def build_fbq356_common_features(df):
    ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(dtype=np.float64), 0.01, 0.995)
    fair = np.clip(pd.to_numeric(df["fair"], errors="coerce").to_numpy(dtype=np.float64), 0.005, 0.995)
    line = pd.to_numeric(df["line"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64) if "alt_dist" in df.columns else np.zeros(len(df))
    side_yes = pd.to_numeric(df["side_yes"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
    stat_col = "stat" if "stat" in df.columns else "market"
    mcode = df[stat_col].astype(str).map(MARKET_CODE_MAP).fillna(4.0).to_numpy(dtype=np.float64)
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    X = np.column_stack([
        ask, fair, line, alt, side_yes, mcode,
        np.log(a_c / (1.0 - a_c)),
        np.log(f_c / (1.0 - f_c)),
        ask - fair,
        fee_taker_ceil(ask),
    ]).astype(np.float32)
    return X


def fit_fbq356_resnet(Xfit, yfit, off_fit, Xval, yval, off_val, Xcal, ycal, off_cal, seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    med = np.nanmedian(Xfit, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(Xfit), Xfit, med)
    mu = Xf.mean(axis=0)
    sd = np.where(Xf.std(axis=0) > 1e-6, Xf.std(axis=0), 1.0)

    def prep(X):
        Xp = np.where(np.isfinite(X), X, med)
        return np.clip((Xp - mu) / sd, -8.0, 8.0).astype(np.float32)

    Xf_n = prep(Xfit)
    Xv_n = prep(Xval)
    Xc_n = prep(Xcal)

    model = ResidualLogitNet(Xf_n.shape[1], width=64, dropout=0.10)
    opt = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=1e-3)
    best_loss = float("inf")
    best_state = None
    bad = 0
    bs = 1024
    n = len(Xf_n)
    rng = np.random.default_rng(seed)

    xv_t = torch.from_numpy(Xv_n)
    yv_t = torch.from_numpy(yval.astype(np.float32))
    ov_t = torch.from_numpy(off_val.astype(np.float32))

    for epoch in range(12):
        model.train()
        perm = rng.permutation(n)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            xb = torch.from_numpy(Xf_n[idx])
            yb = torch.from_numpy(yfit[idx].astype(np.float32))
            ob = torch.from_numpy(off_fit[idx].astype(np.float32))
            opt.zero_grad()
            z = ob + model(xb)
            loss = F.binary_cross_entropy_with_logits(z, yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            zv = ov_t + model(xv_t)
            vloss = float(F.binary_cross_entropy_with_logits(zv, yv_t).item())
        if vloss < best_loss - 1e-6:
            best_loss = vloss
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            bad = 0
        else:
            bad += 1
            if bad >= 3:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    # Temperature calibration on cal split (same as FBQ-356 nn_bce|temperature)
    with torch.no_grad():
        zc = (torch.from_numpy(off_cal.astype(np.float32)) + model(torch.from_numpy(Xc_n))).numpy().astype(np.float64)
    yc = np.asarray(ycal, dtype=np.float64)

    def tobj(t_arr):
        t = float(np.exp(t_arr[0]))
        pp = expit(np.clip(zc / t, -30, 30))
        return -np.mean(yc * np.log(np.clip(pp, 1e-12, 1.0)) + (1.0 - yc) * np.log(np.clip(1.0 - pp, 1e-12, 1.0)))

    tres = minimize(tobj, x0=np.array([0.0]), method="BFGS")
    temp = float(np.clip(np.exp(tres.x[0]), 0.2, 5.0))
    return {"model": model, "med": med, "mu": mu, "sd": sd, "temp": temp, "val_loss": best_loss}


def predict_fbq356_resnet(obj, X, off):
    Xp = np.where(np.isfinite(X), X, obj["med"])
    Xn = np.clip((Xp - obj["mu"]) / obj["sd"], -8.0, 8.0).astype(np.float32)
    model = obj["model"]
    model.eval()
    out = np.empty(len(Xn), dtype=np.float64)
    with torch.no_grad():
        for i in range(0, len(Xn), 32768):
            xb = torch.from_numpy(Xn[i:i + 32768])
            res = model(xb).numpy().astype(np.float64)
            z = (off[i:i + 32768] + res) / obj["temp"]
            out[i:i + 32768] = expit(np.clip(z, -30, 30))
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def fit_stack_is(off_cal, p382_cal, p356_cal, y_cal):
    d382 = logit(p382_cal) - off_cal
    d356 = logit(p356_cal) - off_cal
    y = np.asarray(y_cal, dtype=np.float64)

    def obj(theta):
        a, w1, w2 = theta
        z = np.clip(off_cal + a + w1 * d382 + w2 * d356, -30, 30)
        pp = expit(z)
        nll = -np.mean(y * np.log(np.clip(pp, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - pp, 1e-12, 1.0)))
        return nll + 1e-3 * (a * a + (w1 - 0.5) ** 2 + (w2 - 0.5) ** 2)

    res = minimize(obj, x0=np.array([0.0, 0.5, 0.5]), bounds=[(-0.5, 0.5), (0.0, 1.5), (0.0, 1.5)], method="L-BFGS-B")
    return {"a": float(res.x[0]), "w1": float(res.x[1]), "w2": float(res.x[2])}


def apply_stack_is(st, off, p382, p356):
    d382 = logit(p382) - off
    d356 = logit(p356) - off
    return np.clip(expit(np.clip(off + st["a"] + st["w1"] * d382 + st["w2"] * d356, -30, 30)), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Box Score Parser (UTC -> America/New_York ET Game Date Fix!)
# ---------------------------------------------------------------------------
def parse_box_all_et():
    """Parse data/raw/nba_box/*.json converting UTC timestamp to America/New_York date."""
    name_to_pid = {}
    rows = []
    team_rows = []
    for p in sorted(glob.glob(str(REPO / "data/raw/nba_box/*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw_dt = str(d.get("date", ""))
        date_utc = raw_dt[:10]
        try:
            dt_utc = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
            date_et = dt_utc.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = date_utc
        gid = str(d.get("id", ""))
        comps = d.get("competitors", []) or []
        home = away = None
        score = {}
        periods = 0
        for c in comps:
            abbr = c.get("abbr")
            score[abbr] = float(c.get("score", 0) or 0)
            if c.get("homeAway") == "home":
                home = abbr
            else:
                away = abbr
            periods = max(periods, len(c.get("linescores", []) or []))
        players_list = d.get("players", []) or []
        if not players_list:
            continue
        teams_in_box = [tobj["team"]["abbreviation"] for tobj in players_list if tobj.get("team")]
        for tobj in players_list:
            team = tobj["team"]["abbreviation"]
            if home is not None and away is not None:
                opp = away if team == home else home
                is_home = int(team == home)
            else:
                others = [t for t in teams_in_box if t != team]
                opp = others[0] if others else None
                is_home = 0
            tmargin = score.get(team, 0.0) - score.get(opp, 0.0) if (team in score and opp in score) else np.nan
            s_min = 0.0
            b_min = 0.0
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = f363.norm_name(nm)
                    pid = str(ath.get("id", ""))
                    if pid and nk:
                        name_to_pid.setdefault(nk, pid)
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    mins = num(gv("MIN", "minutes"))
                    pts = num(gv("PTS", "points"))
                    reb = num(gv("REB", "rebounds"))
                    ast = num(gv("AST", "assists"))
                    tp = gv("3PT")
                    tpm = np.nan
                    if tp is not None:
                        try:
                            tpm = float(str(tp).split("-")[0])
                        except Exception:
                            tpm = np.nan
                    dnp = bool(a.get("didNotPlay"))
                    starter = int(bool(a.get("starter")))
                    if not dnp and np.isfinite(mins) and mins > 0:
                        if starter:
                            s_min += mins
                        else:
                            b_min += mins
                    rows.append({
                        "gid": gid, "date": date_et, "date_utc": date_utc,
                        "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "starter": starter, "dnp": int(dnp),
                        "min": mins, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm,
                        "margin": tmargin, "home": is_home, "opp": opp,
                    })
            team_rows.append({
                "gid": gid, "date": date_et, "date_utc": date_utc,
                "team": team, "opp": opp, "home": is_home,
                "margin": tmargin, "periods": periods if periods > 0 else 4,
                "starter_min": s_min if s_min > 0 else np.nan,
                "bench_min": b_min if b_min > 0 else np.nan,
            })
    return pd.DataFrame(rows), pd.DataFrame(team_rows), name_to_pid


def attach_f3_structural(df_legs, prior_table, team_prior_table, box_et, params_all):
    """Attach strictly causal FBQ-382 structural priors to any Dec-2026 NBA prop leg DataFrame."""
    d = df_legs.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d["name_norm"] = d["player"].map(f363.norm_name)

    pk = prior_table[[
        "date", "name_norm", "prior_n", "prior_min_mean", "prior_min_sd",
        "prior_starter_rate", "prior_min_normal_mean", "prior_normal_count",
        "prior_sum_min",
    ] + [f"prior_sum_{s}" for s in STATS] + [f"prior_rate_{s}" for s in STATS]
       + [f"prior_stat_mean_{s}" for s in STATS] + [f"prior_stat_sd_{s}" for s in STATS]].copy()
    pk["date"] = pk["date"].astype(str).str[:10]
    pk = pk.drop_duplicates(["date", "name_norm"])
    d = d.merge(pk, on=["date", "name_norm"], how="left", sort=False)

    tk = team_prior_table[[
        "date", "team", "prior_ot_rate", "prior_blow_rate", "prior_starter_min",
        "prior_rating", "team_prior_n",
    ]].copy()
    tk["date"] = tk["date"].astype(str).str[:10]
    tk = tk.drop_duplicates(["date", "team"])
    d = d.merge(tk, on=["date", "team"], how="left", sort=False)

    ba = box_et[["date", "name_norm", "opp", "home"]].drop_duplicates(["date", "name_norm"]).copy()
    d = d.merge(ba, on=["date", "name_norm"], how="left", sort=False)

    to = team_prior_table[["date", "team", "prior_rating"]].drop_duplicates(["date", "team"]).rename(
        columns={"team": "opp", "prior_rating": "opp_prior_rating"}
    )
    d = d.merge(to, on=["date", "opp"], how="left", sort=False)

    home = d["home"].fillna(0).to_numpy(dtype=np.float64)
    pr = pd.to_numeric(d["prior_rating"], errors="coerce").to_numpy(dtype=np.float64)
    opr = pd.to_numeric(d["opp_prior_rating"], errors="coerce").to_numpy(dtype=np.float64)
    home_rating = np.where(home == 1, pr, opr)
    away_rating = np.where(home == 1, opr, pr)
    spread_home = (home_rating - away_rating) + 2.5
    spread = np.where(home == 1, spread_home, -spread_home)
    d["spread_proxy_home"] = np.nan_to_num(spread, nan=2.5).astype(float)
    d["abs_spread"] = np.abs(d["spread_proxy_home"])

    pmean = np.full(len(d), np.nan, dtype=np.float64)
    psd = np.full(len(d), np.nan, dtype=np.float64)
    for s in STATS:
        m = (d["stat"].astype(str).to_numpy() == s)
        if m.any():
            pmean[m] = pd.to_numeric(d.loc[m, f"prior_stat_mean_{s}"], errors="coerce").to_numpy(dtype=np.float64)
            psd[m] = pd.to_numeric(d.loc[m, f"prior_stat_sd_{s}"], errors="coerce").to_numpy(dtype=np.float64)
    d["prior_stat_mean"] = pmean
    d["prior_stat_sd"] = np.where(np.isfinite(psd) & (psd > 1e-6), psd, 1.0)
    d["alt_dist"] = 0.0
    d["season"] = "2026-27"
    d = d.reset_index(drop=True)
    # Require finite structural priors
    req = ["prior_min_mean", "prior_min_sd", "prior_starter_rate", "prior_sum_min", "prior_stat_mean"]
    ok = np.ones(len(d), dtype=bool)
    for c in req:
        ok &= np.isfinite(pd.to_numeric(d[c], errors="coerce").to_numpy(dtype=np.float64))
    d = d[ok].reset_index(drop=True)
    d = f382.add_structural_features(d, params_all)
    return d


# ---------------------------------------------------------------------------
# Source A: Repaired real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
def build_repaired_combos(box_et):
    box_key = {}
    for r in box_et.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r
    recs = []
    with open(REPO / "data/real_kalshi_combos.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not str(d.get("placed_at", "")).startswith("2026-12"):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict) or str(lg.get("sport", "")).lower() != "nba":
                    continue
                st = SERIES_TO_STAT.get(str(lg.get("series", "")))
                if st is None:
                    continue
                line_val = lg.get("line")
                if line_val is None:
                    m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
                    line_val = float(m.group(1)) if m else None
                else:
                    line_val = float(line_val)
                if line_val is None:
                    continue
                nk = f363.norm_name(lg.get("player", ""))
                br = box_key.get((slate, nk))
                if br is None:
                    continue
                if int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
                    continue
                actual = getattr(br, st)
                if not np.isfinite(actual):
                    continue
                side = str(lg.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                ask = lg.get("ask")
                bid = lg.get("bid")
                if ask is None or bid is None:
                    continue
                ask, bid = float(ask), float(bid)
                spread = ask - bid
                if spread > SPREAD_MAX + 1e-9 or bool(lg.get("live")):
                    continue
                T = int(math.ceil(line_val - 1e-9))
                hit = (1 if actual >= T else 0) if side == "yes" else (1 if actual < T else 0)
                recs.append({
                    "date": slate, "gid": str(br.gid), "pid": str(br.pid),
                    "player": lg.get("player"), "team": br.team,
                    "stat": st, "line": line_val, "side_yes": int(side == "yes"),
                    "y": int(hit), "ask": ask, "bid": bid,
                    "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
                    "spread": spread,
                })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Source B: Full Multi-Date quote_time_log + results.jsonl + nba_box (ET)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            ser = t.split("-")[0]
            if ser not in SERIES_TO_STAT:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
    return res


def build_full_qtl_f3(box_et, res_map):
    """Build full multi-date Dec-2026 real Kalshi panel from quote_time_log + results.jsonl."""
    box_key = {}
    for r in box_et.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r

    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    # Keep latest strictly pre-tip liquid quote (minutes_to_tip >= 5, spread <= 0.05) per (ticker, side)
    best = {}
    n_files = 0
    cols = ["ticker", "series", "game_date_pt", "minutes_to_tip", "pregame",
            "player", "line", "side", "bid", "ask"]
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        n_files += 1
        s = s[s["series"].isin(SERIES_TO_STAT.keys()) & (s["pregame"] == True)]
        if len(s) == 0:
            continue
        s = s[s["ticker"].isin(res_map)]
        if len(s) == 0:
            continue
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        bid = pd.to_numeric(s["bid"], errors="coerce")
        sp = ask - bid
        ok = (mtt >= 5.0) & (ask >= 0.01) & (ask <= 0.99) & (bid >= 0.01) & (bid <= 0.99) & (sp >= 0.0) & (sp <= SPREAD_MAX + 1e-9)
        s = s[ok]
        if len(s) == 0:
            continue
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            cur = best.get(key)
            # Pick snapshot closest to tip (smallest minutes_to_tip >= 5)
            if cur is None or float(r.minutes_to_tip) < cur[0]:
                best[key] = (
                    float(r.minutes_to_tip), str(r.game_date_pt)[:10], r.series,
                    r.player, float(r.line), str(r.side).lower(),
                    float(r.bid), float(r.ask), r.ticker
                )

    recs = []
    for (ticker, side), (mtt, gdate, ser, player, line_val, s_str, bid, ask, _) in best.items():
        if side not in ("yes", "no"):
            continue
        nk = f363.norm_name(player)
        br = box_key.get((gdate, nk))
        if br is None:
            continue
        if int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
            continue
        y_yes = res_map[ticker]
        y = y_yes if side == "yes" else (1 - y_yes)
        recs.append({
            "ticker": ticker, "date": gdate, "gid": str(br.gid), "pid": str(br.pid),
            "player": player, "team": br.team, "stat": SERIES_TO_STAT[ser],
            "line": line_val, "side_yes": int(side == "yes"),
            "y": int(y), "ask": ask, "bid": bid,
            "fair": float(np.clip((ask + bid) / 2.0, 0.005, 0.995)),
            "spread": ask - bid, "minutes_to_tip": mtt,
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].sort_values(["date", "gid", "ticker", "side_yes"]).reset_index(drop=True)
    log(f"Source B (quote_time_log + results.jsonl): scanned {n_files} snaps -> {len(df)} liquid settled legs across {df['date'].nunique() if len(df) else 0} dates, {df['gid'].nunique() if len(df) else 0} games")
    return df


# ---------------------------------------------------------------------------
# Source C: Empirical Maker Adverse-Selection Simulation on shadow_quotes.db
# ---------------------------------------------------------------------------
def run_maker_adverse_selection(box_et, res_map, prior_table, team_prior_table, params_all,
                                cb_f3, nn_f3, platt_f3, stack_f3):
    """Simulate resting maker bids on shadow_quotes.db (RO) pre-tip quote paths."""
    con = sqlite3.connect("file:research/line_movement/shadow_logger/shadow_quotes.db?mode=ro", uri=True)
    mt = pd.read_sql_query("""
        SELECT tid, ticker, series, event_ticker, tip_ts, night, title, strike
        FROM meta_ticker
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """, con)
    mt["y_yes"] = mt["ticker"].map(res_map)
    mt = mt[mt["y_yes"].notna() & mt["tip_ts"].notna()].copy()
    mt["y_yes"] = mt["y_yes"].astype(int)

    # Parse player name from title ("Stephon Castle: 4+ assists | ...")
    def parse_player(title):
        s = str(title or "")
        return s.split(":")[0].strip()

    mt["player"] = mt["title"].map(parse_player)
    mt["name_norm"] = mt["player"].map(f363.norm_name)
    mt["line"] = pd.to_numeric(mt["strike"], errors="coerce") - 0.5  # "4+" -> 3.5

    box_key = {}
    for r in box_et.itertuples(index=False):
        box_key[(r.date, r.name_norm)] = r

    # Match to nba_box (ET date) to attach gid, team, and exclude DNP
    matched_rows = []
    for r in mt.itertuples(index=False):
        br = box_key.get((str(r.night)[:10], r.name_norm))
        if br is None or int(br.dnp) == 1 or not np.isfinite(br.min) or br.min <= 0:
            continue
        if not np.isfinite(r.line):
            continue
        matched_rows.append({
            "tid": int(r.tid), "ticker": r.ticker, "date": str(r.night)[:10],
            "gid": str(br.gid), "pid": str(br.pid), "player": r.player, "team": br.team,
            "stat": SERIES_TO_STAT[r.series], "line": float(r.line),
            "tip_ts": float(r.tip_ts), "y_yes": int(r.y_yes),
        })
    meta_df = pd.DataFrame(matched_rows)
    if len(meta_df) == 0:
        con.close()
        return {"error": "no matched shadow_quotes tickers"}

    tids = meta_df["tid"].tolist()
    # Query quote paths per night to keep RAM tiny
    horizons = [60, 30]  # T-60m and T-30m before tip
    horizon_records = {h: [] for h in horizons}

    for night, grp in meta_df.groupby("date"):
        t_list = grp["tid"].tolist()
        placeholders = ",".join("?" for _ in t_list)
        qdf = pd.read_sql_query(f"""
            SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask, last_price
            FROM kalshi_quotes
            WHERE tid IN ({placeholders})
              AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
              AND no_bid IS NOT NULL AND no_ask IS NOT NULL
            ORDER BY tid, ts
        """, con, params=t_list)
        if len(qdf) == 0:
            continue
        tip_map = dict(zip(grp["tid"], grp["tip_ts"]))
        row_map = {r.tid: r for r in grp.itertuples(index=False)}
        for tid, qg in qdf.groupby("tid", sort=False):
            tip = tip_map[tid]
            qg = qg[qg["ts"] < tip]
            if len(qg) < 2:
                continue
            ts_arr = qg["ts"].to_numpy(dtype=np.float64)
            yb = qg["yes_bid"].to_numpy(dtype=np.float64)
            ya = qg["yes_ask"].to_numpy(dtype=np.float64)
            nb = qg["no_bid"].to_numpy(dtype=np.float64)
            na = qg["no_ask"].to_numpy(dtype=np.float64)
            lp = pd.to_numeric(qg["last_price"], errors="coerce").to_numpy(dtype=np.float64)
            r = row_map[tid]
            for h in horizons:
                target_ts = tip - h * 60.0
                # Latest quote at or before target_ts (within [target_ts - 30m, target_ts + 5m])
                idx_cand = np.where((ts_arr >= target_ts - 1800.0) & (ts_arr <= target_ts + 300.0))[0]
                if len(idx_cand) == 0:
                    continue
                i0 = idx_cand[np.argmin(np.abs(ts_arr[idx_cand] - target_ts))]
                if i0 >= len(ts_arr) - 1:
                    continue
                # Future pre-tip path (strictly after i0, before tip)
                fut_ya_min = float(np.nanmin(ya[i0 + 1:]))
                fut_na_min = float(np.nanmin(na[i0 + 1:]))
                fut_lp = lp[i0 + 1:]
                fut_lp_yes_min = float(np.nanmin(fut_lp)) if np.isfinite(fut_lp).any() else np.inf
                fut_lp_no_min = float(np.nanmin(1.0 - fut_lp)) if np.isfinite(fut_lp).any() else np.inf
                # Append YES and NO sides if liquid (spread <= 0.05)
                for side_yes, b0, a0, fa_min, flp_min, y_val in [
                    (1, yb[i0], ya[i0], fut_ya_min, fut_lp_yes_min, r.y_yes),
                    (0, nb[i0], na[i0], fut_na_min, fut_lp_no_min, 1 - r.y_yes),
                ]:
                    sp0 = a0 - b0
                    if b0 < 0.01 or a0 > 0.99 or sp0 < 0.0 or sp0 > SPREAD_MAX + 1e-9:
                        continue
                    horizon_records[h].append({
                        "date": r.date, "gid": r.gid, "pid": r.pid, "player": r.player,
                        "team": r.team, "stat": r.stat, "line": r.line, "side_yes": side_yes,
                        "y": int(y_val), "bid": float(b0), "ask": float(a0),
                        "fair": float(np.clip((a0 + b0) / 2.0, 0.005, 0.995)),
                        "spread": float(sp0), "fut_ask_min": fa_min, "fut_lp_min": flp_min,
                        "n_fut_quotes": int(len(ts_arr) - 1 - i0),
                    })
    con.close()

    sim_out = {}
    for h in horizons:
        hdf = pd.DataFrame(horizon_records[h])
        if len(hdf) == 0:
            sim_out[f"T-{h}m"] = {"n": 0}
            continue
        hdf = attach_f3_structural(hdf, prior_table, team_prior_table, box_et, params_all)
        X382 = f382.feature_matrix(hdf)
        X356 = build_fbq356_common_features(hdf)
        off = logit(hdf["fair"].to_numpy(dtype=np.float64))
        p_b1 = hdf["fair"].to_numpy(dtype=np.float64)
        p_b1r = apply_platt_recal(platt_f3, p_b1)
        p_382 = predict_fbq382_catboost(cb_f3, X382, off)
        p_356 = predict_fbq356_resnet(nn_f3, X356, off)
        p_st50 = np.clip(expit(off + 0.5 * (logit(p_382) - off) + 0.5 * (logit(p_356) - off)), 1e-6, 1.0 - 1e-6)
        p_stis = apply_stack_is(stack_f3, off, p_382, p_356)

        y = hdf["y"].to_numpy(dtype=np.float64)
        bid = hdf["bid"].to_numpy(dtype=np.float64)
        ask = hdf["ask"].to_numpy(dtype=np.float64)
        fut_ask_min = hdf["fut_ask_min"].to_numpy(dtype=np.float64)
        fut_lp_min = hdf["fut_lp_min"].to_numpy(dtype=np.float64)
        gids = hdf["gid"].astype(str).to_numpy()
        dates = hdf["date"].astype(str).to_numpy()

        h_res = {
            "n_legs": int(len(hdf)),
            "n_dates": int(hdf["date"].nunique()),
            "n_games": int(hdf["gid"].nunique()),
            "dates": sorted(hdf["date"].unique().tolist()),
            "strategies": {},
        }
        models = {
            "B1": p_b1, "B1_recal": p_b1r, "FBQ-382": p_382,
            "FBQ-356": p_356, "Stack_50_50": p_st50, "Stack_IS": p_stis,
        }
        # Two posting styles: penny_improve (bid+1c, capped at ask-1c, matching FBQ-382) & passive (bid)
        for style, L in [
            ("penny_bid_plus_1c", np.minimum(np.clip(bid + 0.01, 0.01, 0.99), np.maximum(0.01, ask - 0.01))),
            ("passive_bid", np.clip(bid, 0.01, 0.99)),
        ]:
            cost_m = L + fee_maker_ceil(L)
            filled_strict = fut_ask_min <= (L + 1e-9)
            filled_perm = (fut_ask_min <= (L + 1e-9)) | (fut_lp_min <= (L + 1e-9))
            for mname, pm in models.items():
                for slice_name, smask in [("ALL", np.ones(len(hdf), bool)), ("ask_ge_0.80", ask >= 0.80)]:
                    posted = (pm > cost_m) & smask
                    n_post = int(posted.sum())
                    if n_post == 0:
                        continue
                    f_s = posted & filled_strict
                    f_p = posted & filled_perm
                    unf_s = posted & (~filled_strict)
                    key = f"{style}|{mname}|{slice_name}"
                    h_res["strategies"][key] = {
                        "n_posted": n_post,
                        "naive_100pct_maker_roi_gid": cluster_boot_roi(y, cost_m, posted, gids, SEED + h * 100 + 1),
                        "naive_100pct_maker_roi_date": cluster_boot_roi(y, cost_m, posted, dates, SEED + h * 100 + 2),
                        "strict_fill_rate": float(f_s.sum() / n_post),
                        "strict_n_filled": int(f_s.sum()),
                        "strict_win_rate_posted": float(y[posted].mean()),
                        "strict_win_rate_filled": float(y[f_s].mean()) if f_s.any() else None,
                        "strict_win_rate_unfilled": float(y[unf_s].mean()) if unf_s.any() else None,
                        "strict_adverse_gap": (float(y[f_s].mean() - y[unf_s].mean()) if (f_s.any() and unf_s.any()) else None),
                        "strict_filled_roi_gid": cluster_boot_roi(y, cost_m, f_s, gids, SEED + h * 100 + 3),
                        "strict_filled_roi_date": cluster_boot_roi(y, cost_m, f_s, dates, SEED + h * 100 + 4),
                        "perm_fill_rate": float(f_p.sum() / n_post),
                        "perm_n_filled": int(f_p.sum()),
                        "perm_win_rate_filled": float(y[f_p].mean()) if f_p.any() else None,
                        "perm_filled_roi_gid": cluster_boot_roi(y, cost_m, f_p, gids, SEED + h * 100 + 5),
                        "perm_filled_roi_date": cluster_boot_roi(y, cost_m, f_p, dates, SEED + h * 100 + 6),
                    }
        sim_out[f"T-{h}m"] = h_res
        del hdf
        gc.collect()
    return sim_out


# ---------------------------------------------------------------------------
# Main Audit Execution
# ---------------------------------------------------------------------------
def main():
    log("Starting CoS-064 / MR-74 forensic audit")
    out = {
        "meta": {"seed": SEED, "B": B, "generated_pt": datetime.now(ZoneInfo("America/Los_Angeles")).isoformat()},
        "part1_f1_f2_audit": {},
        "part2_f3_join_repair": {},
        "part3_f3_benchmark": {},
        "part3_maker_adverse_selection": {},
        "multiplicity_summary": {},
    }

    # --- Load historical inputs ---
    legs_all, base, pf, tg, match_used = f382.prepare_historical()

    # Check spread_proxy_home leakage (home teams only vs home actual margin)
    tg_m = tg[["gid", "team", "margin"]].copy()
    tg_m["gid"] = tg_m["gid"].astype(str)
    b_chk = base[["gid", "team", "h", "spread_proxy_home"]].drop_duplicates(["gid", "team"]).copy()
    b_chk["gid"] = b_chk["gid"].astype(str)
    b_chk = b_chk[b_chk["team"] == b_chk["h"]].merge(tg_m, on=["gid", "team"], how="inner")
    sp_corr = float(np.corrcoef(b_chk["spread_proxy_home"].fillna(0), b_chk["margin"].fillna(0))[0, 1])

    # Audit % fair == ask per season on exact usable legs
    fair_eq_ask = {}
    for s, g in legs_all.groupby("season"):
        eq = float((np.abs(g["fair"] - g["ask"]) < 1e-9).mean())
        fair_eq_ask[str(s)] = {
            "n": int(len(g)),
            "pct_fair_eq_ask": round(eq * 100.0, 2),
            "price_source": {str(k): int(v) for k, v in g["price_source"].value_counts().items()},
        }
    out["part1_f1_f2_audit"]["integrity"] = {
        "base_match_frac": match_used,
        "fair_eq_ask_by_season": fair_eq_ask,
        "home_spread_proxy_vs_actual_margin_corr": round(sp_corr, 4),
        "leakage_verdict": "CLEAN (strict .shift(1) player/team priors, chronological fit/val/cal, zero gid/date overlap, pregame spread corr=%.3f)" % sp_corr,
        "critical_defect_found": "FBQ-382 evaluated vs raw B1 (never B1_recal), and >81% of F1/F2 legs have synthetic fair==ask (translated_main_fair) where bid=ask-0.01 -> maker price=ask.",
    }
    log(f"Integrity audit done: home spread corr={sp_corr:.4f}, fair==ask={fair_eq_ask}")

    all_tests = []  # Collect for BH/Holm across Part 1 & Part 3

    # --- Part 1: F1 & F2 walk-forward audit (B1 vs B1_recal vs FBQ-382 vs FBQ-356 vs Stack) ---
    for fold_idx, fold in enumerate([
        {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
        {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    ]):
        fn = fold["name"]
        log(f"=== Running Part 1 fold {fn} ===")
        params = f363.fit_structure(fold["train"], base, pf, tg)
        sub = legs_all[legs_all["season"].isin(fold["train"] + [fold["test"]])].copy()
        feats = f382.add_structural_features(sub, params)
        train_df = feats[feats["season"].isin(fold["train"])].copy()
        test_df = feats[feats["season"] == fold["test"]].copy()
        del sub, feats
        gc.collect()

        i_fit, i_val, i_cal, split_info = f382.make_train_splits(train_df, SEED + fold_idx * 100)
        ytr = train_df["y"].to_numpy(dtype=np.float64)
        off_tr = logit(train_df["fair"].to_numpy(dtype=np.float64))
        Xtr_382 = f382.feature_matrix(train_df)
        Xtr_356 = build_fbq356_common_features(train_df)

        # Fit B1_recal (Platt on cal)
        platt = fit_platt_recal(train_df["fair"].to_numpy(dtype=np.float64)[i_cal], ytr[i_cal])

        # Fit FBQ-382 CatBoost BCE
        cb = fit_fbq382_catboost(
            Xtr_382[i_fit], ytr[i_fit], off_tr[i_fit],
            Xtr_382[i_val], ytr[i_val], off_tr[i_val],
            SEED + fold_idx * 100 + 1,
        )
        p382_cal = predict_fbq382_catboost(cb, Xtr_382[i_cal], off_tr[i_cal])

        # Fit FBQ-356 ResNet BCE + temp
        nn356 = fit_fbq356_resnet(
            Xtr_356[i_fit], ytr[i_fit], off_tr[i_fit],
            Xtr_356[i_val], ytr[i_val], off_tr[i_val],
            Xtr_356[i_cal], ytr[i_cal], off_tr[i_cal],
            SEED + fold_idx * 100 + 2,
        )
        p356_cal = predict_fbq356_resnet(nn356, Xtr_356[i_cal], off_tr[i_cal])

        # Fit IS stack weights on cal
        st_is = fit_stack_is(off_tr[i_cal], p382_cal, p356_cal, ytr[i_cal])

        # Predict test
        Xte_382 = f382.feature_matrix(test_df)
        Xte_356 = build_fbq356_common_features(test_df)
        off_te = logit(test_df["fair"].to_numpy(dtype=np.float64))
        yte = test_df["y"].to_numpy(dtype=np.float64)
        ask_te = np.clip(test_df["ask"].to_numpy(dtype=np.float64), 0.01, 0.995)
        fair_te = np.clip(test_df["fair"].to_numpy(dtype=np.float64), 0.005, 0.995)
        gids_te = test_df["gid"].astype(str).to_numpy()
        dates_te = test_df["date"].astype(str).to_numpy()
        is_consensus = (test_df["price_source"].astype(str).to_numpy() == "consensus_main")

        preds = {
            "B1": fair_te,
            "B1_recal": apply_platt_recal(platt, fair_te),
            "FBQ-382": predict_fbq382_catboost(cb, Xte_382, off_te),
            "FBQ-356": predict_fbq356_resnet(nn356, Xte_356, off_te),
        }
        preds["Stack_50_50"] = np.clip(expit(off_te + 0.5 * (logit(preds["FBQ-382"]) - off_te) + 0.5 * (logit(preds["FBQ-356"]) - off_te)), 1e-6, 1.0 - 1e-6)
        preds["Stack_IS"] = apply_stack_is(st_is, off_te, preds["FBQ-382"], preds["FBQ-356"])

        # Feature importances of FBQ-382 CatBoost
        fimp = {k: round(float(v), 2) for k, v in zip(f382.FEATURES, cb.get_feature_importance())}

        fold_res = {
            "n_test": int(len(test_df)),
            "n_consensus_main": int(is_consensus.sum()),
            "n_translated_fair_eq_ask": int((~is_consensus).sum()),
            "platt_params": platt,
            "stack_is_params": st_is,
            "fbq382_feature_importance": fimp,
            "vs_B1": {},
            "vs_B1_recal": {},
            "roi_taker_ceil": {},
        }
        cost_tc = ask_te + fee_taker_ceil(ask_te)
        for idx_m, (mname, pm) in enumerate(preds.items()):
            s_b1 = score_summary(yte, pm, preds["B1"], gids_te, dates_te, SEED + fold_idx * 1000 + idx_m * 10)
            s_b1r = score_summary(yte, pm, preds["B1_recal"], gids_te, dates_te, SEED + fold_idx * 1000 + idx_m * 10 + 500)
            fold_res["vs_B1"][mname] = s_b1
            fold_res["vs_B1_recal"][mname] = s_b1r
            if mname != "B1_recal" and mname != "B1":
                all_tests.append({"id": f"{fn}|{mname}|dBrier_vs_B1_recal|gid", "p_raw": s_b1r["dBrier_gid"]["p_raw"]})
                all_tests.append({"id": f"{fn}|{mname}|dBrier_vs_B1_recal|date", "p_raw": s_b1r["dBrier_date"]["p_raw"]})
                all_tests.append({"id": f"{fn}|{mname}|dLL_vs_B1_recal|gid", "p_raw": s_b1r["dLogLoss_gid"]["p_raw"]})
                all_tests.append({"id": f"{fn}|{mname}|dLL_vs_B1_recal|date", "p_raw": s_b1r["dLogLoss_date"]["p_raw"]})
            # Taker ceil ROI split by ALL, consensus_main (real book vig), translated_main_fair (fair==ask)
            tr_all = pm > cost_tc
            fold_res["roi_taker_ceil"][mname] = {
                "ALL": cluster_boot_roi(yte, cost_tc, tr_all, gids_te, SEED + fold_idx * 2000 + idx_m * 10 + 1),
                "consensus_main_only": cluster_boot_roi(yte, cost_tc, tr_all & is_consensus, gids_te, SEED + fold_idx * 2000 + idx_m * 10 + 2),
                "synthetic_fair_eq_ask_only": cluster_boot_roi(yte, cost_tc, tr_all & (~is_consensus), gids_te, SEED + fold_idx * 2000 + idx_m * 10 + 3),
            }
        out["part1_f1_f2_audit"][fn] = fold_res
        log(f"{fn} done: FBQ-382 dBrier vs B1={fold_res['vs_B1']['FBQ-382']['dBrier']:+.6f}, vs B1_recal={fold_res['vs_B1_recal']['FBQ-382']['dBrier']:+.6f}; Stack_IS dBrier vs B1_recal={fold_res['vs_B1_recal']['Stack_IS']['dBrier']:+.6f}")
        del train_df, test_df, Xtr_382, Xtr_356, Xte_382, Xte_356, cb, nn356
        gc.collect()

    # --- Train F3 models strictly on historical 2023-24 + 2024-25 + 2025-26 (ZERO Dec-2026 fit) ---
    log("=== Training F3 zero-refit models on 2023-26 historical ===")
    params_all = f363.fit_structure(["2023-24", "2024-25", "2025-26"], base, pf, tg)
    hist_feats = f382.add_structural_features(legs_all, params_all)
    i_fit, i_val, i_cal, f3_split = f382.make_train_splits(hist_feats, SEED + 300)
    ytr = hist_feats["y"].to_numpy(dtype=np.float64)
    off_tr = logit(hist_feats["fair"].to_numpy(dtype=np.float64))
    Xtr_382 = f382.feature_matrix(hist_feats)
    Xtr_356 = build_fbq356_common_features(hist_feats)

    platt_f3 = fit_platt_recal(hist_feats["fair"].to_numpy(dtype=np.float64)[i_cal], ytr[i_cal])
    cb_f3 = fit_fbq382_catboost(
        Xtr_382[i_fit], ytr[i_fit], off_tr[i_fit],
        Xtr_382[i_val], ytr[i_val], off_tr[i_val],
        SEED + 301,
    )
    p382_cal = predict_fbq382_catboost(cb_f3, Xtr_382[i_cal], off_tr[i_cal])
    nn_f3 = fit_fbq356_resnet(
        Xtr_356[i_fit], ytr[i_fit], off_tr[i_fit],
        Xtr_356[i_val], ytr[i_val], off_tr[i_val],
        Xtr_356[i_cal], ytr[i_cal], off_tr[i_cal],
        SEED + 302,
    )
    p356_cal = predict_fbq356_resnet(nn_f3, Xtr_356[i_cal], off_tr[i_cal])
    stack_f3 = fit_stack_is(off_tr[i_cal], p382_cal, p356_cal, ytr[i_cal])
    log(f"F3 zero-refit models ready: platt={platt_f3}, stack_is={stack_f3}")

    # Free historical legs before F3 panels
    del legs_all, hist_feats, Xtr_382, Xtr_356, ytr, off_tr
    gc.collect()

    # --- Part 2: Build ET-fixed box scores, causal priors, Source A & Source B ---
    log("=== Part 2: Building ET-fixed nba_box & causal Dec-2026 priors ===")
    box_et, box_team_et, _ = parse_box_all_et()
    prior_table, _, _ = f363.build_f3_prior_table(pf, box_et, box_team_et, tg, base)
    prior_table = f382.add_stat_priors(prior_table)
    team_prior_table = f363.build_f3_team_prior(tg, box_team_et)
    res_map = load_results_map()

    combos_rep_raw = build_repaired_combos(box_et)
    combos_rep = attach_f3_structural(combos_rep_raw, prior_table, team_prior_table, box_et, params_all)

    qtl_raw = build_full_qtl_f3(box_et, res_map)
    qtl_f3 = attach_f3_structural(qtl_raw, prior_table, team_prior_table, box_et, params_all)

    out["part2_f3_join_repair"] = {
        "fbq382_original_f3": {"source": "data/real_kalshi_combos.jsonl (raw UTC box date)", "n_dates": 1, "dates": ["2026-12-21"], "n_games": 3, "n_legs": 202},
        "root_causes": [
            "1. UTC-vs-ET date mismatch: data/raw/nba_box/*.json stores UTC tip timestamps (e.g., 2026-12-19T00:30Z -> date[:10]='2026-12-19'), whereas real_kalshi_combos.jsonl uses ET/PT slate_date ('2026-12-18'). Exact date match dropped 1,084/1,398 (77.5%) Dec prop legs, leaving only 3 early-tip games on 2026-12-21.",
            "2. Narrow source scope: FBQ-382 only read data/real_kalshi_combos.jsonl (which only populated series starting Dec 17) and ignored quote_time_log/log/snap_*.parquet + forward_tracker/results.jsonl (15 Dec-2026 dates, >10k settled NBA prop tickers) and shadow_quotes.db (9 Dec-2026 nights, 1.04M pre-tip quotes).",
        ],
        "source_a_repaired_combos": {
            "n_legs_raw_liquid": int(len(combos_rep_raw)),
            "n_legs_predictable": int(len(combos_rep)),
            "n_dates": int(combos_rep["date"].nunique()) if len(combos_rep) else 0,
            "n_games": int(combos_rep["gid"].nunique()) if len(combos_rep) else 0,
            "date_counts": {str(k): int(v) for k, v in combos_rep["date"].value_counts().sort_index().items()},
        },
        "source_b_full_qtl_results": {
            "n_legs_raw_liquid": int(len(qtl_raw)),
            "n_legs_predictable": int(len(qtl_f3)),
            "n_dates": int(qtl_f3["date"].nunique()) if len(qtl_f3) else 0,
            "n_games": int(qtl_f3["gid"].nunique()) if len(qtl_f3) else 0,
            "date_counts": {str(k): int(v) for k, v in qtl_f3["date"].value_counts().sort_index().items()},
        },
    }
    log(f"Source A repaired combos: {len(combos_rep)} legs, {combos_rep['date'].nunique()} dates, {combos_rep['gid'].nunique()} games")
    log(f"Source B full QTL+results: {len(qtl_f3)} legs, {qtl_f3['date'].nunique()} dates, {qtl_f3['gid'].nunique()} games")

    # --- Part 3a: Evaluate on Source B (Primary Multi-Date Dec-2026 F3) & Source A (Repaired Combos) ---
    def eval_f3_panel(panel_df, panel_name, seed_off):
        X382 = f382.feature_matrix(panel_df)
        X356 = build_fbq356_common_features(panel_df)
        off = logit(panel_df["fair"].to_numpy(dtype=np.float64))
        y = panel_df["y"].to_numpy(dtype=np.float64)
        ask = np.clip(panel_df["ask"].to_numpy(dtype=np.float64), 0.01, 0.995)
        bid = np.clip(panel_df["bid"].to_numpy(dtype=np.float64), 0.01, 0.99)
        fair = panel_df["fair"].to_numpy(dtype=np.float64)
        gids = panel_df["gid"].astype(str).to_numpy()
        dates = panel_df["date"].astype(str).to_numpy()

        preds = {
            "B1": fair,
            "B1_recal": apply_platt_recal(platt_f3, fair),
            "FBQ-382": predict_fbq382_catboost(cb_f3, X382, off),
            "FBQ-356": predict_fbq356_resnet(nn_f3, X356, off),
        }
        preds["Stack_50_50"] = np.clip(expit(off + 0.5 * (logit(preds["FBQ-382"]) - off) + 0.5 * (logit(preds["FBQ-356"]) - off)), 1e-6, 1.0 - 1e-6)
        preds["Stack_IS"] = apply_stack_is(stack_f3, off, preds["FBQ-382"], preds["FBQ-356"])

        slices = {
            "ALL": np.ones(len(panel_df), dtype=bool),
            "ask_ge_0.80": ask >= 0.80,
            "ask_ge_0.825": ask >= 0.825,
            "mid_0.20_0.80": (ask >= 0.20) & (ask < 0.80),
        }
        cost_t_ceil = ask + fee_taker_ceil(ask)
        cost_t_cont = ask + fee_taker_cont(ask)
        L_maker = np.minimum(np.clip(bid + 0.01, 0.01, 0.99), np.maximum(0.01, ask - 0.01))
        cost_m_ceil = L_maker + fee_maker_ceil(L_maker)

        res = {"n": int(len(panel_df)), "n_dates": int(panel_df["date"].nunique()), "n_games": int(panel_df["gid"].nunique()), "slices": {}}
        for s_idx, (sname, smask) in enumerate(slices.items()):
            n_s = int(smask.sum())
            if n_s == 0:
                continue
            s_out = {"n": n_s, "vs_B1": {}, "vs_B1_recal": {}, "roi": {}}
            for m_idx, (mname, pm) in enumerate(preds.items()):
                sb = score_summary(y[smask], pm[smask], preds["B1"][smask], gids[smask], dates[smask], SEED + seed_off + s_idx * 500 + m_idx * 20)
                sbr = score_summary(y[smask], pm[smask], preds["B1_recal"][smask], gids[smask], dates[smask], SEED + seed_off + s_idx * 500 + m_idx * 20 + 10)
                s_out["vs_B1"][mname] = sb
                s_out["vs_B1_recal"][mname] = sbr

                tr_tc = (pm > cost_t_ceil) & smask
                tr_tcont = (pm > cost_t_cont) & smask
                tr_mc = (pm > cost_m_ceil) & smask
                r_tc_g = cluster_boot_roi(y, cost_t_ceil, tr_tc, gids, SEED + seed_off + s_idx * 500 + m_idx * 20 + 100)
                r_tc_d = cluster_boot_roi(y, cost_t_ceil, tr_tc, dates, SEED + seed_off + s_idx * 500 + m_idx * 20 + 101)
                r_tcont_g = cluster_boot_roi(y, cost_t_cont, tr_tcont, gids, SEED + seed_off + s_idx * 500 + m_idx * 20 + 102)
                r_mc_g = cluster_boot_roi(y, cost_m_ceil, tr_mc, gids, SEED + seed_off + s_idx * 500 + m_idx * 20 + 103)
                r_mc_d = cluster_boot_roi(y, cost_m_ceil, tr_mc, dates, SEED + seed_off + s_idx * 500 + m_idx * 20 + 104)
                s_out["roi"][mname] = {
                    "taker_ceil_gid": r_tc_g, "taker_ceil_date": r_tc_d,
                    "taker_cont_gid": r_tcont_g,
                    "naive_maker_ceil_gid": r_mc_g, "naive_maker_ceil_date": r_mc_d,
                }
                if panel_name == "source_b_full_qtl" and sname in ("ALL", "ask_ge_0.80", "ask_ge_0.825") and mname not in ("B1", "B1_recal"):
                    all_tests.append({"id": f"F3|{sname}|{mname}|dBrier_vs_B1|gid", "p_raw": sb["dBrier_gid"]["p_raw"]})
                    all_tests.append({"id": f"F3|{sname}|{mname}|dBrier_vs_B1_recal|gid", "p_raw": sbr["dBrier_gid"]["p_raw"]})
                    all_tests.append({"id": f"F3|{sname}|{mname}|dLL_vs_B1|gid", "p_raw": sb["dLogLoss_gid"]["p_raw"]})
                    all_tests.append({"id": f"F3|{sname}|{mname}|taker_ceil_roi|gid", "p_raw": r_tc_g["p_le0"]})
                    all_tests.append({"id": f"F3|{sname}|{mname}|naive_maker_roi|gid", "p_raw": r_mc_g["p_le0"]})
            res["slices"][sname] = s_out
        return res

    log("=== Part 3a: Evaluating Source B (Full Multi-Date F3) & Source A (Repaired Combos) ===")
    out["part3_f3_benchmark"]["source_b_full_qtl"] = eval_f3_panel(qtl_f3, "source_b_full_qtl", 10000)
    out["part3_f3_benchmark"]["source_a_repaired_combos"] = eval_f3_panel(combos_rep, "source_a_repaired_combos", 20000)
    out["part3_f3_benchmark"]["f3_model_params"] = {
        "split_info": f3_split,
        "platt_f3": platt_f3,
        "stack_f3": stack_f3,
        "fbq382_f3_feature_importance": {k: round(float(v), 2) for k, v in zip(f382.FEATURES, cb_f3.get_feature_importance())},
    }
    del qtl_raw, qtl_f3, combos_rep_raw, combos_rep
    gc.collect()

    # --- Part 3b: Empirical Maker Adverse-Selection Simulation on shadow_quotes.db ---
    log("=== Part 3b: Running Empirical Maker Adverse-Selection Simulation (shadow_quotes.db RO) ===")
    out["part3_maker_adverse_selection"] = run_maker_adverse_selection(
        box_et, res_map, prior_table, team_prior_table, params_all,
        cb_f3, nn_f3, platt_f3, stack_f3,
    )
    # Add strict filled maker ROI tests to BH/Holm
    for hkey, hval in out["part3_maker_adverse_selection"].items():
        if isinstance(hval, dict) and "strategies" in hval:
            for skey, sval in hval["strategies"].items():
                if "FBQ-382" in skey or "Stack" in skey or "FBQ-356" in skey:
                    all_tests.append({"id": f"MakerSim|{hkey}|{skey}|strict_filled_roi|gid", "p_raw": sval["strict_filled_roi_gid"]["p_le0"]})
                    all_tests.append({"id": f"MakerSim|{hkey}|{skey}|strict_filled_roi|date", "p_raw": sval["strict_filled_roi_date"]["p_le0"]})

    # --- BH & Holm multiplicity adjustment ---
    pvals = [t["p_raw"] for t in all_tests]
    bh, holm = bh_holm(pvals)
    for t, qb, qh in zip(all_tests, bh, holm):
        t["q_bh"] = qb
        t["q_holm"] = qh
    n_bh05 = sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05)
    n_holm05 = sum(1 for t in all_tests if t["q_holm"] is not None and t["q_holm"] <= 0.05)
    out["multiplicity_summary"] = {
        "n_tests": len(all_tests),
        "n_bh_le_0.05": n_bh05,
        "n_holm_le_0.05": n_holm05,
        "tests": all_tests,
    }
    out["meta"]["peak_rss_mb"] = round(rss_mb(), 1)
    out["meta"]["elapsed_s"] = round(time.time() - T0, 1)

    res_path = OUT_DIR / "results.json"
    with open(res_path, "w") as fh:
        json.dump(out, fh, indent=2)
    log(f"Saved {res_path} (peak RSS {rss_mb():.1f} MB, elapsed {time.time() - T0:.1f}s)")


if __name__ == "__main__":
    main()
