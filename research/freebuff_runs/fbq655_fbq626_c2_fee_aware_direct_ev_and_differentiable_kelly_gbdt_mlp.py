#!/usr/bin/env python3
"""FBQ-655 (FBQ-626 Child #2): Direct Fee-Adjusted EV & Differentiable Kelly
Log-Wealth Custom Loss for Residual-Over-Market-Logit GBDT & Tabular MLP.

Research only. Zero live wiring, zero API/bets/secrets, no DB writes.
Reads local parquet/JSONL read-only (no SQLite opened). Writes only under
research/freebuff_runs/. All heavy compute runs locally in Python/NumPy/
SciPy/DuckDB; temp dumps are deleted at the end.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair rows banned (used=0).
     Historical F1/F2 use real-vig consensus_main (NBA) / book_contract
     (NHL/NFL) / book_game_contract (NCAAB); F3 uses real Kalshi asks
     (spread<=0.05, exact ceil taker fee, DNP/scalar excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; full 15+ ET
     date Dec-2026 quote_time_log + results.jsonl coverage; Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic only: 10 shadow dates < 15).

Models (residual over logit market):
  Standard log-loss GBDT (LGBM_BCE) vs fee-aware asymmetric EV custom loss
  (LGBM_FEE_EV) vs differentiable fractional Kelly log-wealth loss
  (LGBM_KELLY), and PyTorch residual-over-market-logit tabular MLP with
  the same three objectives (MLP_BCE / MLP_FEE_EV / MLP_KELLY).
Features: base causal pregame stats + t2735u causal families (hidden box luck,
backup-center rim drop, injury return ramp, ref-crew whistle, custom) +
quote-microstructure (spread, ask_distance_from_fee_cliff,
book_vs_kalshi_basis).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-655"
STEM = "fbq655_fbq626_c2_fee_aware_direct_ev_and_differentiable_kelly_gbdt_mlp"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq655_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ643_PY = HERE / "fbq643_ml_double_ml_orthogonalized_residual_over_market_logit.py"
FBQ486_PY = HERE / "fbq486_creative_t2735u_hidden_luck_rim_dropoff_injury_ramp_ref_sweeper.py"
FS_NBA = HERE / "fs_nba_base.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")

SMOKE = os.environ.get("FBQ655_SMOKE") == "1"
SEED = 6552026
B_BOOT = 200 if SMOKE else 2000
MIN_N = 50
MIN_ARM = 30
MLP_EPOCHS = 2 if SMOKE else 16
NOV_EXCL = ("11-28", "11-29")


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return str(obj)


# ---------------------------------------------------------------------------
# Import tested read-only loaders/helpers from FBQ-643 and t2735u builder
# from FBQ-486 (both have main guards; no execution of their pipelines).
# ---------------------------------------------------------------------------
def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m643 = _load_mod("fbq643_mod_fbq655", FBQ643_PY)
m486 = _load_mod("fbq486_mod_fbq655", FBQ486_PY)

fee_arr = m643.fee_arr
logit = m643.logit
sigmoid = m643.sigmoid


def score_pair(y, p_mod, p_base, gid, date, seed=SEED):
    return m643.score_pair(y, p_mod, p_base, gid, date, seed=seed, B=B_BOOT)


def boot_roi(pnl, cost, gid, date, seed=SEED):
    return m643.boot_roi(pnl, cost, gid, date, seed=seed, B=B_BOOT)


def add_test(tests, **kw):
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("metric", "")
    kw.setdefault("direction", "-")
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p_raw", None)
    kw.setdefault("n", None)
    kw.setdefault("extra", {})
    tests.append(kw)
    return kw


def apply_multiplicity(tests):
    p = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    qbh = m643.bh_adjust(p)
    pholm = m643.holm_adjust(p)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["p_holm"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
        ok = (t.get("p_raw") is not None and np.isfinite(float(t["p_raw"])) and
              t.get("n") is not None and int(t["n"]) >= MIN_N)
        cg, cd = t.get("ci_gid"), t.get("ci_date")
        if t.get("direction") == "+":
            good = bool(cg is not None and cd is not None and cg[0] is not None and
                        cd[0] is not None and cg[0] > 0 and cd[0] > 0)
        else:
            good = bool(cg is not None and cd is not None and cg[1] is not None and
                        cd[1] is not None and cg[1] < 0 and cd[1] < 0)
        t["pass_bh"] = bool(ok and t["q_bh"] is not None and t["q_bh"] <= 0.05 and good)
        t["pass_holm"] = bool(ok and t["p_holm"] is not None and t["p_holm"] <= 0.05 and good)


# ---------------------------------------------------------------------------
# t2735u causal feature frame (FBQ-486 builder, strictly prior dates)
# ---------------------------------------------------------------------------
T2735U_FEATS = []
T2735U_META = {}


def load_t2735u_frame():
    global T2735U_FEATS, T2735U_META
    log("building t2735u causal feature frame via FBQ-486 builder (box/shot/crew/gh011) ...")
    fs_base = pd.read_parquet(FS_NBA)
    box = m486.load_box_all(force=False)
    shot = m486.load_shot_features()
    crew, crew_cov = m486.build_crew_causal()
    gh011 = m486.build_gh011_features()
    frame, cov = m486.build_feature_frame(box, fs_base, shot, crew, gh011)
    b1 = list(dict.fromkeys(m486.FEAT_GROUPS.get("B1_box", [])))
    extra = [c for c in m486.ALL_CREATIVE if c not in b1]
    T2735U_FEATS = list(dict.fromkeys(b1 + extra))
    T2735U_META = {
        "n_features": len(T2735U_FEATS),
        "families": {k: v for k, v in m486.FAMILY_FEATS.items()},
        "b1_box": b1,
        "feature_coverage": cov,
        "crew_coverage": crew_cov,
        "frame_rows": int(len(frame)),
        "seasons": {str(k): int(v) for k, v in frame.groupby("season_label").size().items()},
    }
    log(f"t2735u frame rows={len(frame):,} feats={len(T2735U_FEATS)} seasons={T2735U_META['seasons']}")
    return frame


def attach_t2735u_hist(df, frame, name_col="entity"):
    if frame is None or len(frame) == 0 or len(df) == 0:
        return df
    keep = [c for c in T2735U_FEATS if c in frame.columns]
    f = frame[["gid", "nk"] + keep].dropna(subset=["gid", "nk"]).copy()
    f["gid"] = f["gid"].astype(str)
    f = f.drop_duplicates(["gid", "nk"], keep="last")
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["_nk"] = d[name_col].map(m486.norm_name)
    d = d.merge(f, left_on=["gid", "_nk"], right_on=["gid", "nk"], how="left")
    d = d.drop(columns=["_nk", "nk"], errors="ignore")
    return d


def attach_t2735u_f3(nba_f3, frame):
    if frame is None or len(frame) == 0 or len(nba_f3) == 0:
        return nba_f3
    f26 = frame[frame["season_label"] == "2026-27"].copy()
    keep = [c for c in T2735U_FEATS if c in f26.columns]
    f26 = f26[["gid", "nk"] + keep].dropna(subset=["gid", "nk"]).copy()
    f26["gid"] = f26["gid"].astype(str)
    f26 = f26.drop_duplicates(["gid", "nk"], keep="last")
    d = nba_f3.copy()
    d["_nk"] = d["player"].map(m486.norm_name)
    d["_gid"] = d["game_id"].astype(str)
    d = d.merge(f26, left_on=["_gid", "_nk"], right_on=["gid", "nk"], how="left")
    d = d.drop(columns=["_nk", "_gid", "nk", "gid_y"], errors="ignore")
    if "gid_x" in d.columns:
        d = d.rename(columns={"gid_x": "gid"})
    if "gid" not in d.columns:
        d["gid"] = d["game_key"].astype(str)
    return d


# ---------------------------------------------------------------------------
# Quote-microstructure features
# ---------------------------------------------------------------------------
_GRID = np.round(np.arange(0.005, 1.0, 0.005), 4)
_FEE_GRID = np.ceil(7.0 * _GRID * (1.0 - _GRID) * 100.0 - 1e-12) / 100.0
_CHG = np.where(np.diff(_FEE_GRID) != 0)[0]
_CLIFFS = ((_GRID[_CHG] + _GRID[_CHG + 1]) / 2.0) if len(_CHG) else np.array([])


def fee_cliff_dist(ask):
    a = np.asarray(ask, float)
    out = np.full(len(a), np.nan)
    if len(_CLIFFS) == 0:
        return out
    ok = np.isfinite(a)
    pos = np.searchsorted(_CLIFFS, a[ok])
    d = np.full(int(ok.sum()), np.inf)
    ok1 = pos < len(_CLIFFS)
    if ok1.any():
        d[ok1] = np.minimum(d[ok1], np.abs(_CLIFFS[pos[ok1]] - a[ok][ok1]))
    ok2 = pos > 0
    if ok2.any():
        d[ok2] = np.minimum(d[ok2], np.abs(a[ok][ok2] - _CLIFFS[pos[ok2] - 1]))
    out[ok] = d
    return out


def add_micro(df, is_f3):
    d = df.copy()
    ask = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
    d["ask_dist_fee_cliff"] = fee_cliff_dist(ask)
    if is_f3:
        bid = pd.to_numeric(d["bid"], errors="coerce").to_numpy(float)
        d["micro_spread"] = np.clip(ask - bid, 0.0, None)
        mp = pd.to_numeric(d.get("model_p"), errors="coerce").to_numpy(float)
        mid = pd.to_numeric(d["mid"], errors="coerce").to_numpy(float)
        d["book_vs_kalshi_basis"] = mp - mid
    else:
        ag = pd.to_numeric(d.get("ask_gap"), errors="coerce").to_numpy(float)
        if not np.isfinite(ag).any():
            ag = ask - pd.to_numeric(d["fair"], errors="coerce").to_numpy(float)
        d["micro_spread"] = np.clip(2.0 * ag, 0.0, None)
        d["book_vs_kalshi_basis"] = np.nan
    return d


def add_f3_extras(f3):
    d = f3.copy()
    d["is_yes"] = (d["side"].astype(str).str.lower() == "yes").astype(float)
    for tag, series_list in [("is_pts", ["KXNBAPTS"]), ("is_reb", ["KXNBAREB"]),
                             ("is_ast", ["KXNBAAST"]), ("is_tpm", ["KXNBA3PT"]),
                             ("is_nhlpts", ["KXNHLPTS"])]:
        d[tag] = d["series"].astype(str).isin(series_list).astype(float)
    return d


MICRO_FEATS = ["micro_spread", "ask_dist_fee_cliff", "book_vs_kalshi_basis"]

NBA_CANDIDATES = m643.NBA_CANDIDATES
NHL_CANDIDATES = m643.NHL_CANDIDATES
NFL_CANDIDATES = m643.NFL_CANDIDATES
NCAAB_CANDIDATES = m643.NCAAB_CANDIDATES


def _cands(base, t2735u=False):
    lst = list(dict.fromkeys(list(base) + MICRO_FEATS + (T2735U_FEATS if t2735u else [])))
    return lst


# ---------------------------------------------------------------------------
# Models: LightGBM (BCE / fee-aware EV / Kelly) + PyTorch residual MLP
# ---------------------------------------------------------------------------
def _select_features(train, test, features):
    out = []
    any_ok = []
    for f in features:
        if f not in train.columns or f not in test.columns:
            continue
        x = pd.to_numeric(train[f], errors="coerce").to_numpy(float)
        ok = np.isfinite(x)
        if not ok.any():
            continue
        if ok.mean() >= 0.05 and float(np.nanstd(x)) > 1e-12:
            out.append(f)
        elif ok.sum() >= 10 and float(np.nanstd(x)) > 1e-12:
            any_ok.append(f)
    if not out:
        out = any_ok[:10]
    return out[:220]


def _prep_matrix(train, test, feats):
    med, mu, sd = {}, {}, {}
    ntr, nte, d = len(train), len(test), len(feats)
    Xtr = np.empty((ntr, d), dtype=np.float32)
    Xte = np.empty((nte, d), dtype=np.float32)
    for j, f in enumerate(feats):
        xtr = pd.to_numeric(train[f], errors="coerce").to_numpy(float)
        xte = pd.to_numeric(test[f], errors="coerce").to_numpy(float)
        mv = float(np.nanmedian(xtr)) if np.isfinite(xtr).any() else 0.0
        xtr = np.where(np.isfinite(xtr), xtr, mv)
        xte = np.where(np.isfinite(xte), xte, mv)
        muv = float(xtr.mean())
        sdv = float(xtr.std())
        sdv = sdv if sdv > 1e-9 else 1.0
        Xtr[:, j] = np.clip((xtr - muv) / sdv, -8.0, 8.0)
        Xte[:, j] = np.clip((xte - muv) / sdv, -8.0, 8.0)
        med[f], mu[f], sd[f] = mv, muv, sdv
    return Xtr, Xte


def _cost_vec(df):
    ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float), 0.01, 0.99)
    return np.clip(ask + fee_arr(ask), 0.01, 0.995), ask


def _lgb_fee_obj(c):
    c = np.asarray(c, float)

    def obj(z, dset):
        y = np.asarray(dset.get_label(), float)
        p = sigmoid(z)
        w1 = 1.0 - c
        w0 = c
        a = w0 + y * (w1 - w0)
        grad = p * a - w1 * y
        hess = np.maximum(p * (1.0 - p) * a, 1e-6)
        return grad, hess
    return obj


def _kelly_loss_np(z, y, c):
    p = sigmoid(np.clip(z, -30, 30))
    edge = np.clip((p - c) / np.maximum(1.0 - c, 1e-6), 0.0, 0.25)
    f = 0.5 * edge
    r = np.clip((y - c) / np.maximum(c, 1e-6), -1.0, 20.0)
    lw = np.log(np.clip(1.0 + f * r, 0.05, None))
    bce = np.logaddexp(0.0, z) - y * z
    return -lw + 0.1 * bce


def _lgb_kelly_obj(c):
    c = np.asarray(c, float)

    def obj(z, dset):
        y = np.asarray(dset.get_label(), float)
        eps = 1e-3
        L0 = _kelly_loss_np(z, y, c)
        Lp = _kelly_loss_np(z + eps, y, c)
        Lm = _kelly_loss_np(z - eps, y, c)
        grad = (Lp - Lm) / (2.0 * eps)
        hess = np.clip((Lp - 2.0 * L0 + Lm) / (eps * eps), 1e-3, 5.0)
        return grad, hess
    return obj


class ResMLP(nn.Module):
    def __init__(self, d, h=48):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d, h), nn.LayerNorm(h), nn.SiLU(), nn.Dropout(0.1),
            nn.Linear(h, h // 2), nn.SiLU(), nn.Linear(h // 2, 1),
        )
        self.alpha_raw = nn.Parameter(torch.tensor(-0.45))

    def forward(self, x):
        alpha = F.softplus(self.alpha_raw) + 0.05
        return torch.tanh(self.net(x)) * alpha


def _train_mlp(Xtr, mtr, ytr, ctr, Xte, mte, kind, seed):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    n, d = Xtr.shape
    model = ResMLP(d)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    xt = torch.from_numpy(Xtr)
    mt = torch.from_numpy(mtr.astype(np.float32))
    yt = torch.from_numpy(ytr.astype(np.float32))
    ct = torch.from_numpy(np.clip(ctr, 0.01, 0.99).astype(np.float32))
    batch = 2048 if n > 2048 else max(64, n // 4)
    for _ in range(MLP_EPOCHS):
        perm = rng.permutation(n)
        model.train()
        for i in range(0, n, batch):
            idx = torch.from_numpy(perm[i:i + batch])
            z = mt[idx] + model(xt[idx]).squeeze(-1)
            y = yt[idx]
            if kind == "bce":
                loss = F.binary_cross_entropy_with_logits(z, y)
            elif kind == "fee_ev":
                c = ct[idx]
                p = torch.sigmoid(z)
                loss = -((y * (1.0 - c) * torch.log(p.clamp_min(1e-6)) +
                          (1.0 - y) * c * torch.log((1.0 - p).clamp_min(1e-6))).mean()) * 2.0
            else:
                c = ct[idx]
                p = torch.sigmoid(z)
                edge = ((p - c) / (1.0 - c).clamp_min(1e-6)).clamp(0.0, 0.25)
                f = 0.5 * edge
                r = ((y - c) / c.clamp_min(1e-6)).clamp(-1.0, 20.0)
                lw = torch.log((1.0 + f * r).clamp_min(0.05))
                loss = -lw.mean() + 0.1 * F.binary_cross_entropy_with_logits(z, y)
            opt.zero_grad()
            loss.backward()
            opt.step()
    model.eval()
    with torch.no_grad():
        zte = mte + model(torch.from_numpy(Xte)).squeeze(-1).numpy()
    return np.clip(sigmoid(zte), 1e-6, 1.0 - 1e-6)


def fit_predict_models(train, test, candidates, seed=SEED, run_mlp=True):
    tr = train.copy()
    te = test.copy()
    if SMOKE:
        if len(tr) > 4000:
            tr = tr.sample(4000, random_state=seed).reset_index(drop=True)
    feats = _select_features(tr, te, candidates)
    info = {"features_used": feats, "n_features": len(feats)}
    m_tr = np.where(np.isfinite(pd.to_numeric(tr["logit_mkt"], errors="coerce").to_numpy(float)),
                    pd.to_numeric(tr["logit_mkt"], errors="coerce").to_numpy(float), 0.0).astype(np.float32)
    m_te = np.where(np.isfinite(pd.to_numeric(te["logit_mkt"], errors="coerce").to_numpy(float)),
                    pd.to_numeric(te["logit_mkt"], errors="coerce").to_numpy(float), 0.0).astype(np.float32)
    y_tr = pd.to_numeric(tr["y"], errors="coerce").fillna(0.0).to_numpy(float)
    c_tr, _ = _cost_vec(tr)
    if not feats:
        bp = np.clip(sigmoid(m_te), 1e-6, 1 - 1e-6)
        info["fallback_no_features"] = True
        return {k: bp for k in ["LGBM_BCE", "LGBM_FEE_EV", "LGBM_KELLY",
                                "MLP_BCE", "MLP_FEE_EV", "MLP_KELLY"]}, feats, info
    Xtr, Xte = _prep_matrix(tr, te, feats)
    out = {}
    base = {
        "learning_rate": 0.03, "num_leaves": 15, "max_depth": 4,
        "min_data_in_leaf": 300, "feature_fraction": 0.8, "bagging_fraction": 0.8,
        "bagging_freq": 1, "lambda_l2": 25.0, "verbose": -1, "seed": int(seed),
        "num_threads": 2, "metric": "none",
    }
    n_rounds = 40 if SMOKE else 120
    # LGBM BCE (standard log-loss)
    try:
        params = dict(base, objective="binary")
        dtr = lgb.Dataset(Xtr, label=y_tr, init_score=m_tr, free_raw_data=False)
        b = lgb.train(params, dtr, num_boost_round=n_rounds)
        out["LGBM_BCE"] = np.clip(sigmoid(b.predict(Xte, raw_score=True) + m_te), 1e-6, 1 - 1e-6)
    except Exception as e:
        info["lgbm_bce_error"] = str(e)
    # LGBM fee-aware asymmetric EV (fallback to BCE preds on tiny early folds)
    try:
        if len(tr) < 800:
            out["LGBM_FEE_EV"] = out.get("LGBM_BCE", np.clip(sigmoid(m_te), 1e-6, 1 - 1e-6)).copy()
        else:
            params = dict(base, objective=_lgb_fee_obj(c_tr))
            dtr = lgb.Dataset(Xtr, label=y_tr, init_score=m_tr, free_raw_data=False)
            b = lgb.train(params, dtr, num_boost_round=n_rounds)
            out["LGBM_FEE_EV"] = np.clip(sigmoid(b.predict(Xte, raw_score=True) + m_te), 1e-6, 1 - 1e-6)
    except Exception as e:
        info["lgbm_fee_ev_error"] = str(e)
    # LGBM differentiable Kelly log-wealth
    try:
        if len(tr) < 800:
            out["LGBM_KELLY"] = out.get("LGBM_BCE", np.clip(sigmoid(m_te), 1e-6, 1 - 1e-6)).copy()
        else:
            params = dict(base, objective=_lgb_kelly_obj(c_tr))
            dtr = lgb.Dataset(Xtr, label=y_tr, init_score=m_tr, free_raw_data=False)
            b = lgb.train(params, dtr, num_boost_round=n_rounds)
            out["LGBM_KELLY"] = np.clip(sigmoid(b.predict(Xte, raw_score=True) + m_te), 1e-6, 1 - 1e-6)
    except Exception as e:
        info["lgbm_kelly_error"] = str(e)
    if run_mlp and len(feats):
        # train on 90% (chronological order retained in train frame), predict full test
        n = len(Xtr)
        k = max(int(n * 0.9), 50)
        Xfit, Xval = Xtr[:k], Xtr[k:]
        mfit, mval = m_tr[:k], m_tr[k:]
        yfit, yval = y_tr[:k], y_tr[k:]
        cfit, cval = c_tr[:k], c_tr[k:]
        if len(Xval) < 50:
            Xfit, mfit, yfit, cfit = Xtr, m_tr, y_tr, c_tr
        for kind, nm in [("bce", "MLP_BCE"), ("fee_ev", "MLP_FEE_EV"), ("kelly", "MLP_KELLY")]:
            try:
                p = _train_mlp(Xfit, mfit, yfit, cfit, Xte, m_te, kind, seed + (11 if kind == "bce" else 23 if kind == "fee_ev" else 37))
                out[nm] = p
            except Exception as e:
                info[f"{nm}_error"] = str(e)
    if not out:
        base_p = np.clip(sigmoid(m_te), 1e-6, 1 - 1e-6)
        out["MARKET_FALLBACK"] = base_p
    return out, feats, info


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (ET slate_date, real asks, DNP excluded, game_id kept)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    ticker_meta = {}
    with open(ROOT / "research/forward_tracker/results.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            ticker_meta[tk] = r
            if v in ("yes", "no"):
                res_map[tk] = v
                counts[v] += 1
            elif v == "scalar":
                counts["scalar"] += 1
            else:
                counts["other"] += 1
    return res_map, counts, ticker_meta


def build_f3_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_fbq655", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_yesno_fbq655 r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base
    ),
    picks AS (
      SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1
    ),
    snaprows AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.game_id, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
             t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid, t.model_p, t.yes_p_raw, t.main_line_rank,
             t.proj_minutes, t.injury_status, t.game_start_utc, t.volume, t.open_interest,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN picks p ON t.game_key=p.game_key AND upper(t.sport)=p.sport
                  AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0
    )
    SELECT sr.*, r.result
    FROM snaprows sr JOIN res_yesno_fbq655 r USING(ticker)
    """
    df = con.execute(q).fetchdf()
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["series"] = df["series"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["y"] = (df["result"].astype(str).str.lower() == df["side"].astype(str).str.lower()).astype(float)
    for c in ["ask", "bid", "mid", "line", "model_p", "minutes_to_tip", "volume", "open_interest"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = df["ask"] - df["bid"]
    df["date"] = df["slate_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["side_no"] = (df["side"] == "no").astype(float)
    df["logit_mkt"] = logit(df["mid"])
    df["ask_gap"] = df["ask"] - df["mid"]
    df = df.dropna(subset=["ask", "bid", "mid"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Historical F1/F2 evaluation (real-vig only, zero translated_main_fair)
# ---------------------------------------------------------------------------
def eval_historical(panels, tests, out):
    sport_cfg = {
        "NBA": ([("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")], True),
        "NHL": ([("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")], False),
        "NFL": ([("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")], False),
        "NCAAB": ([("F1", [], "2024-25"), ("F2", ["2024-25"], "2025-26")], False),
    }
    for sport, (folds, use_t2735u) in sport_cfg.items():
        df = panels[sport].copy()
        cand = _cands({"NBA": NBA_CANDIDATES, "NHL": NHL_CANDIDATES, "NFL": NFL_CANDIDATES,
                       "NCAAB": NCAAB_CANDIDATES}[sport], t2735u=use_t2735u)
        sd = {
            "rows": int(len(df)),
            "games": int(df["gid"].nunique()) if len(df) else 0,
            "seasons": sorted(df["season"].astype(str).unique().tolist()) if len(df) else [],
            "date_range": [str(df["date"].min()), str(df["date"].max())] if len(df) else None,
            "folds": {},
            "kalshi_mid_available_f1f2": False,
            "kalshi_mid_note": ("Historical 2023-26 real-vig legs carry close fair only; "
                                "quote_time_log Kalshi mid starts 2026-12-03."),
        }
        out["historical"][sport] = sd
        for fname, tr_seasons, te_season in folds:
            if not tr_seasons:
                sd["folds"][fname] = {"available": False, "reason": "no prior season in local real-vig panel"}
                continue
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            if len(tr) < MIN_N or len(te) < MIN_N:
                sd["folds"][fname] = {"available": False, "reason": "insufficient rows",
                                      "n_train": int(len(tr)), "n_test": int(len(te))}
                continue
            overlap = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
            if overlap:
                tr = tr[~tr["gid"].astype(str).isin(overlap)].copy()
            fold = {
                "available": True, "train_seasons": tr_seasons, "test_season": te_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
                "gid_overlap": int(len(overlap)), "test_dates": int(te["date"].nunique()),
                "test_hit_rate": float(te["y"].mean()), "models": {},
            }
            log(f"hist {sport} {fname}: train={len(tr)} test={len(te)} feats_cand={len(cand)}")
            preds, feats, info = fit_predict_models(
                tr, te, cand, seed=SEED + abs(hash((sport, fname))) % 10000, run_mlp=True)
            fold["features_used"] = feats
            fold["n_features"] = len(feats)
            fold["model_info"] = {k: v for k, v in info.items() if k.endswith("error")}
            y = te["y"].to_numpy(float)
            base = te["fair"].to_numpy(float)
            gids = te["gid"].astype(str).to_numpy()
            dates = te["date"].astype(str).to_numpy()
            ask = te["ask"].to_numpy(float)
            fee = fee_arr(ask)
            cost = ask + fee
            for mname, p in preds.items():
                m = score_pair(y, p, base, gids, dates,
                               seed=SEED + abs(hash((sport, fname, mname))) % 8000)
                fold["models"][mname] = m
                add_test(tests, id=f"HIST|{sport}|{fname}|{mname}|brier",
                         family="hist_f1f2", hypothesis="beats B1_market_close OOS Brier",
                         metric="brier", delta=m["delta_brier"], direction="-",
                         ci_gid=m["ci_brier_gid"], ci_date=m["ci_brier_date"],
                         p_raw=m["p_brier"], n=m["n"],
                         extra={"sport": sport, "fold": fname, "model": mname,
                                "baseline": "B1_market_close", "kalshi_mid_available": False,
                                "delta_ll": m["delta_ll"], "p_ll": m["p_ll"]})
                add_test(tests, id=f"HIST|{sport}|{fname}|{mname}|logloss",
                         family="hist_f1f2", hypothesis="beats B1_market_close OOS log-loss",
                         metric="logloss", delta=m["delta_ll"], direction="-",
                         ci_gid=m["ci_ll_gid"], ci_date=m["ci_ll_date"],
                         p_raw=m["p_ll"], n=m["n"],
                         extra={"sport": sport, "fold": fname, "model": mname,
                                "baseline": "B1_market_close", "kalshi_mid_available": False,
                                "delta_brier": m["delta_brier"], "p_brier": m["p_brier"]})
                for thr_name, thr in [("edge0", 0.0), ("edge1c", 0.01)]:
                    mask = (p - cost) >= thr
                    ntake = int(mask.sum())
                    if ntake >= MIN_ARM:
                        r = boot_roi(y[mask] - cost[mask], cost[mask], gids[mask], dates[mask],
                                     seed=SEED + 9100 + len(tests))
                        arm = {"sport": sport, "fold": fname, "model": mname, "arm": thr_name,
                               "n": ntake, "n_games": r["n_games"], "n_dates": r["n_dates"],
                               "roi": r["roi"], "ci_roi_gid": r["ci_roi_gid"],
                               "ci_roi_date": r["ci_roi_date"], "p_roi": r["p_roi"],
                               "mean_ask": float(ask[mask].mean()), "hit_rate": float(y[mask].mean())}
                        out["hist_roi"].append(arm)
                        add_test(tests, id=f"HIST_ROI|{sport}|{fname}|{mname}|{thr_name}",
                                 family="hist_roi", hypothesis="positive F1/F2 real-vig post-fee taker ROI",
                                 metric="roi_taker", delta=r["roi"], direction="+",
                                 ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                                 p_raw=r["p_roi"], n=r["n"],
                                 extra={"sport": sport, "fold": fname, "model": mname,
                                        "threshold": thr, "dates": r["n_dates"],
                                        "mean_ask": arm["mean_ask"], "hit_rate": arm["hit_rate"]})
                log(f"  {sport} {fname} {mname}: n={m['n']} dBrier={m['delta_brier']:+.5f} "
                    f"dLL={m['delta_ll']:+.5f} pB={m['p_brier']:.4f} pL={m['p_ll']:.4f}")
            sd["folds"][fname] = fold


# ---------------------------------------------------------------------------
# F3 evaluation helpers
# ---------------------------------------------------------------------------
def eval_f3_scores(te, preds, label, sport, tests, out, seed_base=0):
    y = te["y"].to_numpy(float)
    gids = te["gid"].astype(str).to_numpy()
    dates = te["date"].astype(str).to_numpy()
    mid = te["mid"].to_numpy(float)
    ask = te["ask"].to_numpy(float)
    fee = fee_arr(ask)
    cost = ask + fee
    scores, rois = {}, []
    for mname, p in preds.items():
        m_mid = score_pair(y, p, mid, gids, dates, seed=SEED + 700 + seed_base + len(scores))
        m_ask = score_pair(y, p, ask, gids, dates, seed=SEED + 720 + seed_base + len(scores))
        scores[mname] = {"vs_Kalshi_mid": m_mid, "vs_B1_real_ask": m_ask,
                         "mean_p": float(np.mean(p)), "mean_mid": float(mid.mean()),
                         "mean_ask": float(ask.mean())}
        for base_name, mm in [("Kalshi_mid", m_mid), ("B1_real_ask", m_ask)]:
            fam = "f3_score_kalshi_mid" if base_name == "Kalshi_mid" else "f3_score_b1_ask"
            add_test(tests, id=f"F3|{sport}|{label}{mname}|{base_name}|brier",
                     family=fam, hypothesis=f"F3 beats {base_name} OOS Brier",
                     metric="brier", delta=mm["delta_brier"], direction="-",
                     ci_gid=mm["ci_brier_gid"], ci_date=mm["ci_brier_date"],
                     p_raw=mm["p_brier"], n=mm["n"],
                     extra={"sport": sport, "model": f"{label}{mname}", "baseline": base_name,
                            "dates": int(te["date"].nunique()),
                            "dates_ge_15": bool(te["date"].nunique() >= 15),
                            "delta_ll": mm["delta_ll"]})
            add_test(tests, id=f"F3|{sport}|{label}{mname}|{base_name}|logloss",
                     family=fam, hypothesis=f"F3 beats {base_name} OOS log-loss",
                     metric="logloss", delta=mm["delta_ll"], direction="-",
                     ci_gid=mm["ci_ll_gid"], ci_date=mm["ci_ll_date"],
                     p_raw=mm["p_ll"], n=mm["n"],
                     extra={"sport": sport, "model": f"{label}{mname}", "baseline": base_name,
                            "dates": int(te["date"].nunique()),
                            "dates_ge_15": bool(te["date"].nunique() >= 15),
                            "delta_brier": mm["delta_brier"]})
        for edge_name, thr in [("edge0", 0.0), ("edge1c", 0.01)]:
            mask = (p - cost) >= thr
            ntake = int(mask.sum())
            cell = {"model": f"{label}{mname}", "threshold": thr, "n": ntake}
            if ntake >= MIN_ARM:
                r = boot_roi(y[mask] - cost[mask], cost[mask], gids[mask], dates[mask],
                             seed=SEED + 750 + seed_base + len(out["f3_roi"]))
                cell.update(r)
                cell["mean_ask"] = float(ask[mask].mean())
                cell["hit_rate"] = float(y[mask].mean())
                out["f3_roi"].append({"sport": sport, "model": f"{label}{mname}",
                                      "arm": edge_name, **cell})
                add_test(tests, id=f"F3_ROI|{sport}|{label}{mname}|{edge_name}",
                         family="f3_roi", hypothesis="positive F3 real-ask ceil taker ROI",
                         metric="roi_taker", delta=r["roi"], direction="+",
                         ci_gid=r["ci_roi_gid"], ci_date=r["ci_roi_date"],
                         p_raw=r["p_roi"], n=r["n"],
                         extra={"sport": sport, "model": f"{label}{mname}", "threshold": thr,
                                "dates": r["n_dates"], "dates_ge_15": bool(r["n_dates"] >= 15),
                                "mean_ask": cell["mean_ask"], "hit_rate": cell["hit_rate"]})
            rois.append(cell)
    return scores, rois


def run_f3_wf(te, cand, sport, tests, out, label="F3WF_", seed_base=300):
    te = te.reset_index(drop=True)
    dates = sorted(te["date"].astype(str).unique().tolist())
    parts = []
    for start in range(2, len(dates), 3):
        test_dates = dates[start:start + 3]
        if not test_dates:
            continue
        tr = te[te["date"].astype(str) < min(test_dates)].copy()
        sub = te[te["date"].astype(str).isin(test_dates)].copy()
        if len(tr) < 300 or len(sub) < MIN_N:
            continue
        pr, feats, info = fit_predict_models(
            tr, sub, cand, seed=SEED + seed_base + start, run_mlp=False)
        errs = {k: v for k, v in info.items() if k.endswith("error")}
        log(f"  F3WF {sport} test {min(test_dates)}..{max(test_dates)} tr={len(tr)} "
            f"te={len(sub)} feats={len(feats)} models={list(pr.keys())} errs={errs}")
        for m, p in pr.items():
            sub["p_" + m] = p
        parts.append(sub)
    if not parts:
        return None, None, {"available": False}
    oos = pd.concat(parts, ignore_index=True)
    mkt_oos = np.clip(sigmoid(pd.to_numeric(oos["logit_mkt"], errors="coerce").fillna(0.0).to_numpy(float)), 1e-6, 1 - 1e-6)
    preds = {}
    for m in ["LGBM_BCE", "LGBM_FEE_EV", "LGBM_KELLY"]:
        if ("p_" + m) in oos.columns:
            arr = pd.to_numeric(oos["p_" + m], errors="coerce").to_numpy(float)
            preds[m] = np.where(np.isfinite(arr), arr, mkt_oos)
        else:
            preds[m] = mkt_oos
    scores, rois = eval_f3_scores(oos, preds, label, sport, tests, out, seed_base=seed_base)
    info = {"available": True, "n_oos": int(len(oos)), "n_dates": int(oos["date"].nunique()),
            "n_games": int(oos["gid"].nunique()),
            "date_min": str(oos["date"].min()), "date_max": str(oos["date"].max()),
            "models": scores, "roi_arms": rois}
    return oos, preds, info


def eval_f3(f3, panels, tests, out, con, frame):
    f3_models = out["f3_models"]
    f3_score = out["f3_score"]
    f3_pred_frames = out["_f3_pred_frames"]
    f3 = add_f3_extras(add_micro(f3, is_f3=True))

    # ---- NBA props unified model (train 2025-26 real-vig -> F3) ----
    nba_f3, nba_match, nba_total = m643.add_f3_nba_features(f3, con)
    nba_f3 = nba_f3.reset_index(drop=True)
    # keep game_id on nba_f3 through the prior merge
    gid_map = f3[["ticker", "side", "game_id"]].drop_duplicates(["ticker", "side"])
    nba_f3 = nba_f3.merge(gid_map, on=["ticker", "side"], how="left")
    if "game_id" not in nba_f3.columns:
        nba_f3["game_id"] = nba_f3["gid"]
    nba_f3 = attach_t2735u_f3(nba_f3, frame)
    log(f"F3 NBA props rows={len(nba_f3)} prior_matched={nba_match} total_before_match={nba_total}")
    if len(nba_f3) >= MIN_N:
        tr = panels["NBA"][panels["NBA"]["season"] == "2025-26"].copy()
        te = nba_f3.reset_index(drop=True)
        cand = _cands(NBA_CANDIDATES, t2735u=True)
        preds, feats, info = fit_predict_models(tr, te, cand, seed=SEED + 701, run_mlp=True)
        sp = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()), "n_dates": int(te["date"].nunique()),
            "date_min": str(te["date"].min()), "date_max": str(te["date"].max()),
            "prior_matched": nba_match, "total_before_match": nba_total,
            "features_used": feats, "n_features": len(feats),
            "model_info": {k: v for k, v in info.items() if k.endswith("error")},
            "models": {}, "roi_arms": [],
        }
        scores, rois = eval_f3_scores(te, preds, "", "NBA", tests, out, seed_base=0)
        sp["models"] = scores
        sp["roi_arms"] = rois
        f3_models["NBA"] = sp
        f3_score["NBA"] = scores
        for mname, p in preds.items():
            f3_pred_frames.append(te.assign(p_model=p, model_name=mname, sport_key="NBA"))
        # F3 chronological WF micro+full model
        oos, wf_preds, wf_info = run_f3_wf(te, cand, "NBA", tests, out, label="F3WF_", seed_base=300)
        out["f3_wf"]["NBA"] = wf_info
        if oos is not None:
            for mname, p in (wf_preds or {}).items():
                f3_pred_frames.append(oos.assign(p_model=p, model_name="WF_" + mname, sport_key="NBA"))
    # ---- NHL PTS unified model ----
    nhl_f3, nhl_match, nhl_total = m643.add_f3_nhl_features(f3, con)
    nhl_f3 = nhl_f3.reset_index(drop=True)
    if "game_id" not in nhl_f3.columns:
        nhl_f3["game_id"] = nhl_f3["gid"]
    log(f"F3 NHL pts rows={len(nhl_f3)} prior_matched={nhl_match} total_before_match={nhl_total}")
    if len(nhl_f3) >= MIN_N:
        tr = panels["NHL"][(panels["NHL"]["season"] == "2025-26") &
                           (panels["NHL"]["market"] == "player_points")].copy()
        te = nhl_f3.reset_index(drop=True)
        cand = _cands(NHL_CANDIDATES, t2735u=False)
        preds, feats, info = fit_predict_models(tr, te, cand, seed=SEED + 801, run_mlp=True)
        sp = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()), "n_dates": int(te["date"].nunique()),
            "date_min": str(te["date"].min()), "date_max": str(te["date"].max()),
            "prior_matched": nhl_match, "total_before_match": nhl_total,
            "features_used": feats, "n_features": len(feats),
            "model_info": {k: v for k, v in info.items() if k.endswith("error")},
            "models": {}, "roi_arms": [],
        }
        scores, rois = eval_f3_scores(te, preds, "", "NHL", tests, out, seed_base=100)
        sp["models"] = scores
        sp["roi_arms"] = rois
        f3_models["NHL"] = sp
        f3_score["NHL"] = scores
        oos, wf_preds, wf_info = run_f3_wf(te, cand, "NHL", tests, out, label="F3WF_", seed_base=500)
        out["f3_wf"]["NHL"] = wf_info

    out["f3_coverage_by_sport"] = []
    for sp_name in ["NBA", "NHL", "NCAAB", "NFL"]:
        sub = f3[f3["sport"] == sp_name]
        out["f3_coverage_by_sport"].append({
            "sport": sp_name, "rows": int(len(sub)), "games": int(sub["gid"].nunique()),
            "dates": int(sub["date"].nunique()), "series": int(sub["series"].nunique()),
        })


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files only, deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_pred_frames):
    fsum = {"ran": False}
    blind = None
    try:
        WORK.mkdir(exist_ok=True)
        cand = [d for d in f3_pred_frames if d["sport_key"].iloc[0] == "NBA" and
                d["model_name"].iloc[0] == "LGBM_KELLY"]
        if not cand:
            cand = [d for d in f3_pred_frames if d["sport_key"].iloc[0] == "NBA" and
                    d["model_name"].iloc[0] == "LGBM_BCE"]
        if not cand:
            return fsum, blind
        te = cand[-1].copy()
        te = te[np.isfinite(te["p_model"]) & (te["p_model"] > 0) & (te["p_model"] < 1) &
                np.isfinite(te["ask"]) & (te["ask"] > 0) & (te["ask"] < 1)].copy()
        if len(te) < 50:
            fsum["reason"] = "primary slice <50"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": te["ask"].astype(float).to_numpy(),
            "p_model": te["p_model"].astype(float).to_numpy(),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": te["ticker"].astype(str).to_numpy(),
            "series": te["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "fbq655_f3_primary_preds.csv"
        outj = WORK / "fbq655_frozen_eval.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_NBA_PROPS_LGBM_KELLY_T60"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq655_fee_aware_kelly", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj), "--bootstrap", str(B_BOOT)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        fsum = {"ran": True, "primary_slice": "F3 NBA props LGBM_KELLY nearest-T60 all sides",
                "n": int(len(pdf)), "dates": int(te["date"].nunique()),
                "games": int(te["gid"].nunique()),
                "frozen_eval_returncode": int(r.returncode)}
        if outj.exists():
            raw = json.loads(outj.read_text())
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "log_loss", "brier_market", "brier_skill_vs_market",
                    "ece_10bin", "roi_post_fee", "roi_post_fee_boot95_cluster",
                    "p_value_roi_post_fee_le0", "hit_rate", "date_min", "date_max"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if met.get(k) is not None}
            cpath = WORK / "fbq655_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "code": br.returncode,
                    "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            for k in list(bj.keys()):
                if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                    bj.pop(k, None)
            blind = bj
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


def append_master_summary(summary_text):
    with open(MASTER, "a") as fh:
        fh.write("\n" + summary_text.rstrip() + "\n")


def _fd(v):
    return "NA" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:+.5f}"


def _fp(v):
    return "NA" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:.4f}"


def _fr(v):
    return "NA" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:+.4f}"


def build_markdown(o):
    g = o.get("gates", {})
    lines = []
    lines.append("# FBQ-655 — FBQ-626 Child #2: Direct Fee-Adjusted EV & Differentiable Kelly Log-Wealth Loss for Residual-Over-Market-Logit GBDT & MLP")
    lines.append("")
    lines.append(f"**Verdict: {g.get('verdict')}** (EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')})")
    lines.append("")
    lines.append(f"- Generated: {o.get('generated_utc')} | Seed: {o.get('seed')} | Bootstrap B={o.get('B')}")
    lines.append("- Research only: zero API calls, zero SQLite opened, zero live wiring/bets; "
                 "`translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; "
                 "H29 1.0854 RFQ cut N/A for single-leg taker arms; Nov 28-29 excluded.")
    lines.append("")
    lines.append("## 1. Data & Fixed Split")
    cov = o.get("coverage", {})
    hist = o.get("historical", {})
    lines.append(f"- Real-vig historical rows used (both sides, main line, played rows): "
                 f"NBA={hist.get('NBA', {}).get('rows', 0):,}, NHL={hist.get('NHL', {}).get('rows', 0):,}, "
                 f"NFL={hist.get('NFL', {}).get('rows', 0):,}, NCAAB={hist.get('NCAAB', {}).get('rows', 0):,}. "
                 f"`translated_main_fair` audited={cov.get('translated_main_fair_rows_audited', 0):,}, used=0.")
    f3c = cov.get("f3_quote_time_log", {}).get("global", {})
    lines.append(f"- F3 Dec-2026 `quote_time_log` + `results.jsonl` real Kalshi asks "
                 f"(spread<=0.05, pregame, valid, ET `slate_date`): **{f3c.get('legs', 0):,} ticker-sides** "
                 f"over **{f3c.get('dates', 0)} ET dates** ({f3c.get('date_min')}..{f3c.get('date_max')}); "
                 f"gate 15 dates / 23k legs = **{cov.get('f3_quote_time_log', {}).get('gate_15_dates_23k_legs')}**.")
    f3p = o.get("f3_panel", {})
    lines.append(f"- F3 nearest-T-60 panel: {f3p.get('rows', 0):,} rows, {f3p.get('games')} games, "
                 f"{f3p.get('dates')} ET dates; by sport: {f3p.get('by_sport')}.")
    lines.append("- Models: residual-over-market-logit LightGBM and PyTorch tabular MLP with three objectives: "
                 "standard log-loss (BCE), fee-aware asymmetric EV (`w_win=1-c, w_loss=c`, c=ask+ceil fee), "
                 "and differentiable fractional Kelly log-wealth `-log(1+f*r) + 0.1*BCE` (frac=0.5, cap=0.25).")
    lines.append("- Features: base causal pregame stats + t2735u causal families (box luck, backup-center rim drop, "
                 "injury return ramp, ref-crew whistle, custom) + quote-microstructure (`micro_spread`, "
                 "`ask_dist_fee_cliff`, `book_vs_kalshi_basis`; book basis available F3-only because historical "
                 "Kalshi mid is absent).")
    lines.append("")
    lines.append("## 2. Historical F1/F2 OOS vs `B1_market_close` (real-vig; negative delta = better)")
    lines.append("")
    lines.append("| sport | fold | model | n | dBrier | dLogLoss | p_Brier | p_LL | pass_BH_B | pass_BH_LL |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|")
    tests = o.get("formal_tests", [])
    by_id = {t.get("id"): t for t in tests}
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in hist.get(sport, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname, m in fd.get("models", {}).items():
                b = by_id.get(f"HIST|{sport}|{fname}|{mname}|brier", {})
                l = by_id.get(f"HIST|{sport}|{fname}|{mname}|logloss", {})
                lines.append(f"| {sport} | {fname} | {mname} | {m.get('n')} | "
                             f"{_fd(m.get('delta_brier'))} | {_fd(m.get('delta_ll'))} | "
                             f"{_fp(m.get('p_brier'))} | {_fp(m.get('p_ll'))} | "
                             f"{b.get('pass_bh')} | {l.get('pass_bh')} |")
    lines.append("")
    lines.append("Note: historical 2023-26 real-vig legs carry close fair only; Kalshi mid quote_time_log starts "
                 "2026-12-03. Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be "
                 "certified locally (same structural gap as FBQ-596/598/600/619/626/629/631/643).")
    lines.append("")
    lines.append("## 3. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)")
    lines.append("")
    lines.append("| sport | model | n | dBrier_vs_mid | dLL_vs_mid | dBrier_vs_ask | dLL_vs_ask |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for sport in ["NBA", "NHL"]:
        for mname, m in o.get("f3_score", {}).get(sport, {}).items():
            mm = m.get("vs_Kalshi_mid", {})
            ma = m.get("vs_B1_real_ask", {})
            lines.append(f"| {sport} | {mname} | {mm.get('n')} | {_fd(mm.get('delta_brier'))} | "
                         f"{_fd(mm.get('delta_ll'))} | {_fd(ma.get('delta_brier'))} | "
                         f"{_fd(ma.get('delta_ll'))} |")
    lines.append("")
    lines.append("## 4. F3 chronological WF (fee-aware + micro + t2735u features, expanding ET dates)")
    lines.append("")
    lines.append("| sport | n_oos | dates | model | dBrier_vs_mid | dLL_vs_mid | dBrier_vs_ask | dLL_vs_ask |")
    lines.append("|---|---:|---:|---|---:|---:|---:|---:|")
    for sport in ["NBA", "NHL"]:
        wf = o.get("f3_wf", {}).get(sport, {})
        if not wf.get("available"):
            continue
        for mname, m in wf.get("models", {}).items():
            mm = m.get("vs_Kalshi_mid", {})
            ma = m.get("vs_B1_real_ask", {})
            lines.append(f"| {sport} | {wf.get('n_oos')} | {wf.get('n_dates')} | {mname} | "
                         f"{_fd(mm.get('delta_brier'))} | {_fd(mm.get('delta_ll'))} | "
                         f"{_fd(ma.get('delta_brier'))} | {_fd(ma.get('delta_ll'))} |")
    lines.append("")
    lines.append("## 5. F3 real-ask taker ROI arms (exact ceil fees; BH over all formal cells)")
    lines.append("")
    lines.append("| sport | model | arm | n | dates | ROI | gid CI | date CI | p | BH q | pass_BH |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---|")
    for a in o.get("f3_roi", []):
        t = next((x for x in tests if x.get("id") ==
                  f"F3_ROI|{a['sport']}|{a['model'].replace('F3WF_', 'F3WF_')}|{a['arm']}"), {})
        lines.append(f"| {a['sport']} | {a['model']} | {a['arm']} | {a.get('n')} | {a.get('n_dates')} | "
                     f"{_fr(a.get('roi'))} | {a.get('ci_roi_gid')} | {a.get('ci_roi_date')} | "
                     f"{_fp(a.get('p_roi'))} | {t.get('q_bh')} | {t.get('pass_bh')} |")
    lines.append("")
    lines.append("## 6. Maker fill-conditional simulation (diagnostic; shadow cache <15 ET dates)")
    mk = o.get("maker_sim", {})
    lines.append(f"- available={mk.get('available')}, shadow cache rows={mk.get('shadow_cache_rows')}, "
                 f"dates={mk.get('n_shadow_dates')} ({mk.get('date_min')}..{mk.get('date_max')}), "
                 f"maker_claim_allowed={mk.get('maker_claim_allowed')}, arms={len(mk.get('arms', []))}.")
    if mk.get("arms"):
        best = max(mk["arms"], key=lambda a: (a.get("adverse_vs_all") or -9))
        lines.append(f"- Most adverse-selected arm: {best.get('arm')} n_fill={best.get('n_fill')} "
                     f"adverse_vs_all={best.get('adverse_vs_all')} ≤? ({best.get('adverse_vs_all_ci_gid')}).")
    lines.append("")
    lines.append("## 7. Gates, Multiplicity, Frozen Evaluator")
    lines.append(f"- EDGE={g.get('EDGE')}, DEPLOYABLE_FIX={g.get('DEPLOYABLE_FIX')}, verdict={g.get('verdict')}.")
    lines.append(f"- Formal tests={o.get('multiplicity', {}).get('n_tests')}, "
                 f"p available={o.get('multiplicity', {}).get('n_tested')}, "
                 f"BH<=0.05={o.get('multiplicity', {}).get('n_pass_bh')}, "
                 f"Holm<=0.05={o.get('multiplicity', {}).get('n_pass_holm')}.")
    for r in g.get("reasons", []):
        lines.append(f"- {r}")
    fe = o.get("frozen_evaluator", {})
    lines.append(f"- frozen_evaluator ran={fe.get('ran')} n={fe.get('n')} dates={fe.get('dates')} "
                 f"returncode={fe.get('frozen_eval_returncode')} metrics={fe.get('metrics')}; "
                 f"blind_recompute_result={(o.get('blind_recompute') or {}).get('result')}.")
    lines.append("")
    lines.append("## 8. Limitations & Next Hypothesis")
    for lim in o.get("limitations", []):
        lines.append(f"- {lim}")
    for nx in o.get("next_hypothesis", []):
        lines.append(f"- {nx}")
    lines.append("")
    lines.append(f"Runtime: {o.get('runtime_sec')}s | JSON: `{OUT_JSON.name}` | Script: `{Path(__file__).name}`")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
def main():
    log(f"starting {STUDY} smoke={SMOKE}")
    for p in [OUT_JSON, OUT_MD]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    WORK.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    con.execute("set threads=2")
    con.execute("set memory_limit='2GB'")

    frame = load_t2735u_frame()
    res_map, res_counts, ticker_meta = load_results_map()
    log(f"results map: {res_counts}")
    f3_cov = m643.audit_f3_coverage(con, res_map)
    log(f"F3 coverage: {f3_cov['global']} gate={f3_cov['gate_15_dates_23k_legs']}")

    scalar_info = {"results_scalar_rows": res_counts.get("scalar", 0)}
    try:
        sv_path = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
        sv = [json.loads(l) for l in open(sv_path) if l.strip()]
        scalar_info["results_scalar_sv_rows"] = len(sv)
        scalar_info["dnp_confirmed"] = sum(
            1 for r in sv if "dnp" in json.dumps(r).lower() or "did not play" in json.dumps(r).lower())
    except Exception as e:
        scalar_info["err"] = str(e)

    tmf_n = 0
    try:
        tmf_n = int(con.execute(
            f"select count(*) from read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
            "where price_source='translated_main_fair'").fetchone()[0])
    except Exception:
        pass
    tmf_used = 0

    # historical panels (real-vig only)
    panels = {}
    panels["NBA"] = m643.load_hist_nba(con)
    panels["NBA"] = add_micro(panels["NBA"], is_f3=False)
    panels["NBA"] = attach_t2735u_hist(panels["NBA"], frame, name_col="entity")
    if SMOKE:
        panels["NBA"] = panels["NBA"].sample(min(len(panels["NBA"]), 24000), random_state=SEED).reset_index(drop=True)
    panels["NHL"] = add_micro(m643.load_hist_nhl(con), is_f3=False)
    panels["NFL"] = add_micro(m643.load_hist_nfl(con), is_f3=False)
    panels["NCAAB"] = add_micro(m643.load_hist_ncaab(con), is_f3=False)
    for sp, df in panels.items():
        log(f"hist {sp}: rows={len(df)} seasons={sorted(df['season'].unique()) if len(df) else []}")

    tests = []
    out = {
        "study_id": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED, "B": B_BOOT,
        "verdict": None,
        "coverage": {
            "results_counts": res_counts,
            "scalar_dnp": scalar_info,
            "translated_main_fair_rows_audited": int(tmf_n),
            "translated_main_fair_rows_used": tmf_used,
            "sqlite_opened": False,
            "f3_quote_time_log": f3_cov,
            "t2735u_feature_meta": T2735U_META,
        },
        "historical": {},
        "hist_roi": [],
        "f3_models": {},
        "f3_score": {},
        "f3_roi": [],
        "f3_wf": {},
        "_f3_pred_frames": [],
    }

    eval_historical(panels, tests, out)
    log("historical models done")

    # F3 panel
    f3 = build_f3_panel(con, res_map)
    f3 = m643.compute_f3_ladder_slope(f3)
    f3["date"] = f3["date"].astype(str)
    f3["gid"] = f3["gid"].astype(str)
    out["f3_panel"] = {
        "rows": int(len(f3)), "games": int(f3["gid"].nunique()),
        "dates": int(f3["date"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "series_count": int(f3["series"].nunique()),
    }
    log(f"F3 T-60 panel: {out['f3_panel']}")

    eval_f3(f3, panels, tests, out, con, frame)
    f3_pred_frames = out.pop("_f3_pred_frames")

    # maker diagnostic
    try:
        maker = m643.run_maker_sim()
    except Exception as e:
        maker = {"available": False, "error": str(e)}
    maker["maker_claim_allowed"] = bool(maker.get("maker_claim_allowed", False))
    out["maker_sim"] = maker

    # frozen evaluator + blind recompute (temp files only)
    if SMOKE:
        fe, blind = {"ran": False, "reason": "smoke"}, None
    else:
        fe, blind = run_frozen_eval(f3_pred_frames)
    out["frozen_evaluator"] = fe
    out["blind_recompute"] = blind

    # multiplicity + gates
    apply_multiplicity(tests)
    out["formal_tests"] = tests
    valid = [t for t in tests if t.get("p_raw") is not None and np.isfinite(float(t["p_raw"]))]
    out["multiplicity"] = {
        "n_tests": len(tests), "n_tested": len(valid),
        "n_pass_bh": sum(1 for t in valid if t.get("pass_bh")),
        "n_pass_holm": sum(1 for t in valid if t.get("pass_holm")),
        "families": sorted(set(t.get("family", "") for t in tests)),
    }

    def hist_model_beats_b1(sp, fold, model):
        b = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|brier"), None)
        l = next((t for t in valid if t.get("id") == f"HIST|{sp}|{fold}|{model}|logloss"), None)
        return bool(b and l and b.get("pass_bh") and l.get("pass_bh"))

    hist_b1_pass = {}
    f1_pass, f2_pass = {}, {}
    for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fname, fd in out["historical"].get(sp, {}).get("folds", {}).items():
            if not fd.get("available"):
                continue
            for mname in fd.get("models", {}):
                key = f"{sp}|{fname}|{mname}"
                ok = hist_model_beats_b1(sp, fname, mname)
                if ok:
                    hist_b1_pass[key] = True
                    if fname == "F1":
                        f1_pass[f"{sp}|{mname}"] = True
                    if fname == "F2":
                        f2_pass[f"{sp}|{mname}"] = True
    matched_hist = sorted(set(k.replace("|F1|", "|").rsplit("|", 1)[0]
                              for k in f1_pass.keys()) & set(k.rsplit("|", 1)[0] for k in f2_pass.keys()))

    # F3 score vs Kalshi mid both metrics pass
    f3_mid_pass, f3_ask_pass = [], []
    for sp in ["NBA", "NHL"]:
        for mname in out["f3_models"].get(sp, {}).get("models", {}):
            b = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|Kalshi_mid|brier"), None)
            l = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|Kalshi_mid|logloss"), None)
            if b and l and b.get("pass_bh") and l.get("pass_bh"):
                f3_mid_pass.append(f"{sp}|{mname}")
            b2 = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|B1_real_ask|brier"), None)
            l2 = next((t for t in valid if t.get("id") == f"F3|{sp}|{mname}|B1_real_ask|logloss"), None)
            if b2 and l2 and b2.get("pass_bh") and l2.get("pass_bh"):
                f3_ask_pass.append(f"{sp}|{mname}")
        for mname in ["LGBM_BCE", "LGBM_FEE_EV", "LGBM_KELLY"]:
            key = f"{sp}|F3WF_{mname}"
            b = next((t for t in valid if t.get("id") == f"F3|{sp}|F3WF_{mname}|Kalshi_mid|brier"), None)
            l = next((t for t in valid if t.get("id") == f"F3|{sp}|F3WF_{mname}|Kalshi_mid|logloss"), None)
            if b and l and b.get("pass_bh") and l.get("pass_bh"):
                f3_mid_pass.append(key)

    f3_roi_pass = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh") and
                   (t.get("extra", {}).get("dates", 0) or 0) >= 15]
    f3_roi_pass_any = [t for t in valid if t.get("family") == "f3_roi" and t.get("pass_bh")]
    hist_roi_pass = [t for t in valid if t.get("family") == "hist_roi" and t.get("pass_bh")]

    # strict dual-baseline on F1/F2 requires historical Kalshi mid (absent locally)
    hist_kalshi_mid_available = False
    strict_f1f2_dual = bool(hist_kalshi_mid_available and matched_hist)
    maker_as_pass = bool(maker.get("maker_claim_allowed") and
                         any(a.get("adverse_vs_all") is not None and a["adverse_vs_all"] > 0
                             for a in maker.get("arms", [])))
    edge = bool(strict_f1f2_dual and f3_roi_pass and maker_as_pass)
    deployable = bool(strict_f1f2_dual and (f3_mid_pass or f3_ask_pass or maker_as_pass))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    reasons = []
    if not hist_kalshi_mid_available:
        reasons.append("Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be "
                       "certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi "
                       "quote_time_log starts 2026-12-03 (same structural gap as prior studies).")
    if not matched_hist:
        reasons.append("Against B1_market_close alone, models passing BH q<=0.05 on both Brier and "
                       "log-loss in BOTH F1 and F2: none.")
    else:
        reasons.append(f"Against B1_market_close alone, F1&F2 matched models (both metrics BH): {matched_hist}.")
    reasons.append(f"F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): "
                   f"{f3_mid_pass if f3_mid_pass else 'none'}; vs B1_real_ask: "
                   f"{f3_ask_pass if f3_ask_pass else 'none'}.")
    reasons.append(f"F3 real-ask taker ROI arms passing BH with 15+ ET dates: {len(f3_roi_pass)} "
                   f"(any dates: {len(f3_roi_pass_any)}); F1/F2 hist taker ROI arms passing BH: "
                   f"{len(hist_roi_pass)}.")
    reasons.append(f"Maker fill-conditional simulation diagnostic only: shadow_sim covers "
                   f"{maker.get('n_shadow_dates', 0)} ET dates (<15); maker_claim_allowed="
                   f"{maker.get('maker_claim_allowed')}; adverse-selection pricing reported separately.")
    out["gates"] = {
        "EDGE": edge, "DEPLOYABLE_FIX": deployable, "NO_EDGE": not (edge or deployable),
        "verdict": verdict,
        "hist_kalshi_mid_available_f1f2": False,
        "strict_f1f2_dual_baseline_certifiable": strict_f1f2_dual,
        "hist_b1_beats_cells": sorted(hist_b1_pass.keys()),
        "matched_hist_f1f2_vs_b1": matched_hist,
        "f3_mid_score_pass": f3_mid_pass,
        "f3_ask_score_pass": f3_ask_pass,
        "f3_roi_pass_bh_ge15dates": len(f3_roi_pass),
        "f3_roi_pass_bh_any_dates": len(f3_roi_pass_any),
        "hist_roi_pass_bh": len(hist_roi_pass),
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "maker_as_reduction_pass": maker_as_pass,
        "f3_coverage_gate": bool(f3_cov.get("gate_15_dates_23k_legs")),
        "reasons": reasons,
    }
    out["verdict"] = verdict
    out["limitations"] = [
        "Strict F1/F2 dual-baseline (BOTH B1_market_close AND Kalshi mid) cannot be certified because "
        "historical 2023-26 Kalshi mid is absent locally; F1/F2 score tests compare against real-vig "
        "B1_market_close only.",
        "book_vs_kalshi_basis is unavailable on historical F1/F2 (no Kalshi mid) and NaN on historical "
        "training; it is exercised only in the F3 chronological WF models.",
        "F3 unified models are trained on 2025-26 historical real-vig panels with the same causal feature "
        "set; t2735u 2026-27 features come from prior box/shot/crew/injury data and are strictly pregame.",
        "Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker "
        "results are diagnostic only and cannot certify a maker ROI/EDGE claim.",
        "Exact ceil taker fee ceil(0.07*p*(1-p)*100)/100 applied to F3 real asks and historical real-vig "
        "book asks; H29 1.0854 RFQ cut does not apply to single-leg taker arms.",
    ]
    out["next_hypothesis"] = [
        "Collect 15+ ET dates of shadow maker quotes to certify fill-conditional adverse-selection "
        "reduction for the fee-aware Kelly arm.",
        "Add historical Kalshi mid snapshots (or a forward shadow lock panel) so the strict dual-baseline "
        "F1/F2 gate can be evaluated.",
        "Test residual feed-forward selection heads over the fee-adjusted EV loss in a forward shadow panel.",
    ]
    out["runtime_sec"] = round(time.time() - T0, 1)

    # write outputs
    out_clean = sanitize(out)
    with open(OUT_JSON, "w") as fh:
        json.dump(out_clean, fh, indent=1)
    md = build_markdown(out_clean)
    with open(OUT_MD, "w") as fh:
        fh.write(md)
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    # best cells for summary
    def best_hist():
        best = None
        for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
            for fname, fd in out["historical"].get(sport, {}).get("folds", {}).items():
                if not fd.get("available"):
                    continue
                for mname, m in fd.get("models", {}).items():
                    score = (m.get("delta_brier", 1e9) + m.get("delta_ll", 1e9))
                    if best is None or score < best[0]:
                        best = (score, f"{sport}|{fname}|{mname}",
                                m.get("delta_brier"), m.get("delta_ll"),
                                m.get("p_brier"), m.get("p_ll"))
        return best
    best_hist = best_hist()
    best_f3_mid = None
    for sport in ["NBA", "NHL"]:
        for mname, m in out["f3_score"].get(sport, {}).items():
            mm = m.get("vs_Kalshi_mid", {})
            score = (mm.get("delta_brier", 1e9) + mm.get("delta_ll", 1e9))
            if best_f3_mid is None or score < best_f3_mid[0]:
                best_f3_mid = (score, f"{sport}|{mname}", mm.get("delta_brier"), mm.get("delta_ll"),
                               mm.get("p_brier"), mm.get("p_ll"))
    summ = []
    summ.append("## FBQ-655 (FBQ-626 Child #2) verified summary")
    summ.append(f"1. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); fee-aware EV & differentiable "
                f"Kelly GBDT/MLP with t2735u causal + quote-microstructure features; formal tests={len(tests)}, "
                f"BH<=0.05={out['multiplicity']['n_pass_bh']}, Holm<=0.05={out['multiplicity']['n_pass_holm']}; "
                f"strict F1/F2 dual-baseline pass=False because historical Kalshi mid is absent locally.")
    summ.append(f"2. Coverage: F1/F2 real-vig rows NBA={len(panels['NBA'])}, NHL={len(panels['NHL'])}, "
                f"NFL={len(panels['NFL'])}, NCAAB={len(panels['NCAAB'])}; translated_main_fair used=0 "
                f"(audited {tmf_n}); F3 real Kalshi legs={f3_cov['global']['legs']:,} over "
                f"{f3_cov['global']['dates']} ET dates (gate15/23k={f3_cov['gate_15_dates_23k_legs']}); "
                f"T-60 panel rows={out['f3_panel']['rows']:,}.")
    if best_hist:
        summ.append(f"3. Historical vs B1_market_close (best OOS cell): {best_hist[1]} "
                    f"dBrier={best_hist[2]:+.5f}, dLL={best_hist[3]:+.5f}, pBrier={best_hist[4]:.4f}, "
                    f"pLL={best_hist[5]:.4f}; matched F1&F2 both-metric BH pass={matched_hist or 'none'}.")
    if best_f3_mid:
        summ.append(f"4. F3 real Kalshi vs mid (best OOS cell): {best_f3_mid[1]} "
                    f"dBrier={best_f3_mid[2]:+.5f}, dLL={best_f3_mid[3]:+.5f}, pBrier={best_f3_mid[4]:.4f}, "
                    f"pLL={best_f3_mid[5]:.4f}; F3 mid BH pass={f3_mid_pass or 'none'}; taker ROI arms="
                    f"{len(out['f3_roi'])}, BH pass (15+ dates)={len(f3_roi_pass)}; maker diagnostic only "
                    f"({maker.get('n_shadow_dates', 0)} shadow dates <15).")
    summ.append(f"5. Artifacts/guardrails: `research/freebuff_runs/{STEM}.py/.json/.md`; B={B_BOOT} gid/ET-date "
                f"clustered bootstrap, exact ceil taker fee, H29 1.0854 RFQ cut N/A for singles; "
                f"frozen_evaluator ran={fe.get('ran')} n={fe.get('n')}; blind_recompute_result="
                f"{(blind or {}).get('result')} (reproduction check only); intermediate dumps deleted; "
                f"zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    append_master_summary("\n".join(summ))
    log("appended 5-line summary to MASTER_FINDINGS.md")

    # disk hygiene: delete intermediate pred dumps/work caches created by this study
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        for pattern in ["fbq655_*preds*.csv", "fbq655_*preds*.parquet", "fbq655_*predictions*"]:
            for p in HERE.glob(pattern):
                p.unlink(missing_ok=True)
        w486 = HERE / "fbq486_work"
        if w486.exists():
            shutil.rmtree(w486)
        log("removed temp work dirs and intermediate prediction dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
