#!/usr/bin/env python3
"""Runpod GPU batch 01: floor / right-tail calibration + correlated parlay Monte Carlo.

Research only. Reads the safe payload files shipped next to this script (parquet/jsonl/json/csv);
never touches production databases or live models.

Part A  Walk-forward (expanding, time-ordered) calibration of leg hit probabilities:
        market ask (baseline), Platt, isotonic, XGBoost-CUDA, LightGBM, CatBoost-GPU,
        distributional multi-quantile neural net (GPU) and a stacked ensemble.
        Evaluated overall, on 80-95%+ safe YES player floors (*PROT style) and on
        right-tail alt-line breakouts (YES alt lines above the player's prior mean).
Part B  1,000,000-trial Gaussian / t copula Monte Carlo for correlated parlays using
        residual correlations estimated from historical graded legs, Kalshi *PROT floor
        + NHL NO Over 9.5 booster tickets (10-65 legs) and Dabble 16-leg slips.
"""
import argparse, json, math, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)

ALL_SWEEP = []
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "player_reception_yds", "player_receptions",
                "player_rush_yds", "player_points", "player_shots_on_goal"}

# ----------------------------------------------------------------------------- metrics
def _clip(p):
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1 - 1e-4)

def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))

def logloss(y, p):
    p = _clip(p); y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def ece(y, p, bins=15):
    y = np.asarray(y); p = np.asarray(p)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)

def reliability(y, p, edges):
    y = np.asarray(y); p = np.asarray(p)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi) if hi < 1 else (p >= lo) & (p <= hi)
        if m.sum() == 0:
            continue
        out.append({"bin": f"{lo:.2f}-{hi:.2f}", "n": int(m.sum()), "mean_pred": round(float(p[m].mean()), 4),
                    "hit_rate": round(float(y[m].mean()), 4), "gap": round(float(y[m].mean() - p[m].mean()), 4)})
    return out

def summarize(y, p):
    y = np.asarray(y)
    if len(y) == 0:
        return {"n": 0}
    return {"n": int(len(y)), "hit_rate": round(float(y.mean()), 4), "mean_pred": round(float(np.mean(p)), 4),
            "brier": round(brier(y, p), 5), "logloss": round(logloss(y, p), 5), "ece": round(ece(y, p), 5)}

# ----------------------------------------------------------------------------- features
def build_features(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    for c in ["sport", "market", "side", "price_source", "season", "player_key"]:
        df[c] = df[c].astype(str)
    ask = df["ask"].astype(float).clip(1e-3, 1 - 1e-3)
    fair = df["fair"].astype(float).clip(1e-3, 1 - 1e-3)
    df["logit_ask"] = np.log(ask / (1 - ask))
    df["logit_fair"] = np.log(fair / (1 - fair))
    df["is_yes"] = (df["side"] == "YES").astype(np.float32)
    mean = df["f_mean"].astype(float); sd = df["f_sd"].astype(float)
    line = df["line"].astype(float)
    # signed cushion: how far the line sits on the favourable side of the prior mean, in sd units
    cushion = np.where(df["is_yes"] == 1, mean - line, line - mean)
    df["cushion_sd"] = (cushion / sd.replace(0, np.nan)).astype(np.float32)
    df["line_minus_mean"] = (line - mean).astype(np.float32)
    cats = {}
    for c in ["sport", "market", "side", "price_source"]:
        codes, uniques = pd.factorize(df[c])
        df[c + "_code"] = codes.astype(np.int32)
        cats[c] = list(uniques)
    feat = ["ask", "fair", "logit_ask", "logit_fair", "line", "alt_dist", "is_yes", "cushion_sd", "line_minus_mean",
            "sport_code", "market_code", "price_source_code"]
    feat += [c for c in df.columns if c.startswith("f_")]
    for c in feat:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32)
    return df, feat, cats

# ----------------------------------------------------------------------------- models
def fit_platt(p_tr, y_tr):
    from sklearn.linear_model import LogisticRegression
    x = np.log(_clip(p_tr) / (1 - _clip(p_tr))).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(x, y_tr)
    return lambda p: lr.predict_proba(np.log(_clip(p) / (1 - _clip(p))).reshape(-1, 1))[:, 1]

def fit_iso(p_tr, y_tr):
    from sklearn.isotonic import IsotonicRegression
    ir = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p_tr, y_tr)
    return lambda p: ir.predict(p)

def fit_xgb(Xtr, ytr, Xva, yva, gpu):
    import xgboost as xgb
    params = dict(n_estimators=3000, learning_rate=0.03, max_depth=6, subsample=0.8, colsample_bytree=0.8,
                  min_child_weight=20, reg_lambda=2.0, objective="binary:logistic", eval_metric="logloss",
                  tree_method="hist", early_stopping_rounds=100, n_jobs=8)
    if gpu:
        params["device"] = "cuda"
    m = xgb.XGBClassifier(**params)
    m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    return m, int(m.best_iteration)

def fit_lgb(Xtr, ytr, Xva, yva, gpu):
    import lightgbm as lgb
    base = dict(n_estimators=3000, learning_rate=0.03, num_leaves=63, min_child_samples=100, subsample=0.8,
                subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0, n_jobs=8, verbose=-1)
    order = (["cuda", "gpu"] if gpu else []) + ["cpu"]
    last = None
    for dev in order:
        try:
            m = lgb.LGBMClassifier(device_type=dev, **base)
            m.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="binary_logloss",
                  callbacks=[lgb.early_stopping(100, verbose=False)])
            return m, dev
        except Exception as e:  # GPU build not available -> next device
            last = e
    raise last

def fit_cat(Xtr, ytr, Xva, yva, gpu):
    from catboost import CatBoostClassifier
    params = dict(iterations=3000, learning_rate=0.04, depth=7, l2_leaf_reg=5, loss_function="Logloss",
                  od_type="Iter", od_wait=100, verbose=False, allow_writing_files=False)
    if gpu:
        params.update(task_type="GPU", devices="0")
    try:
        m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        return m, ("GPU" if gpu else "CPU")
    except Exception:
        params.pop("task_type", None); params.pop("devices", None)
        m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        return m, "CPU"

class QuantileNet:
    """Distributional multi-quantile network.

    Stage 1: pinball-loss MLP predicts conditional quantiles q05..q95 of the realised stat
             (player props) — a full predictive distribution per leg.
    Stage 2: the quantile curve (+ market logits and context) feeds a hit head trained with BCE.
    For non-prop markets (NCAAB game lines) stage-1 inputs are masked.
    """
    QS = np.array([0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95])

    def __init__(self, device, epochs_q=12, epochs_h=10, seed=7):
        import torch
        self.torch = torch
        self.device = device
        self.epochs_q = epochs_q; self.epochs_h = epochs_h
        torch.manual_seed(seed)

    def _prep(self, X, fit=False):
        X = np.asarray(X, dtype=np.float32)
        if fit:
            self.med = np.nanmedian(X, axis=0); self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        X = np.where(np.isfinite(X), X, self.med)
        if fit:
            self.mu = X.mean(0); self.sd = X.std(0) + 1e-6
        return np.clip((X - self.mu) / self.sd, -8, 8).astype(np.float32)

    def _mlp(self, d_in, d_out, width=256):
        nn = self.torch.nn
        return nn.Sequential(nn.Linear(d_in, width), nn.SiLU(), nn.BatchNorm1d(width), nn.Dropout(0.1),
                             nn.Linear(width, width), nn.SiLU(), nn.BatchNorm1d(width), nn.Dropout(0.1),
                             nn.Linear(width, width // 2), nn.SiLU(), nn.Linear(width // 2, d_out)).to(self.device)

    def fit(self, Xtr, ytr, actual_tr, prop_tr, line_tr, yes_tr, Xva, yva):
        torch = self.torch
        Ztr = self._prep(Xtr, fit=True); Zva = self._prep(Xva)
        dev = self.device
        # ---- stage 1: quantiles of the realised stat on player props
        m = prop_tr & np.isfinite(actual_tr)
        # normalise target per row by prior mean/sd so markets with different scales share a net
        self.qnet = self._mlp(Ztr.shape[1], len(self.QS))
        opt = torch.optim.AdamW(self.qnet.parameters(), lr=2e-3, weight_decay=1e-5)
        Zq = torch.tensor(Ztr[m], device=dev); aq = torch.tensor(actual_tr[m].astype(np.float32), device=dev)
        qs = torch.tensor(self.QS, dtype=torch.float32, device=dev)
        n = len(Zq); bs = 8192
        for ep in range(self.epochs_q):
            perm = torch.randperm(n, device=dev)
            self.qnet.train()
            for i in range(0, n, bs):
                idx = perm[i:i + bs]
                if len(idx) < 2: continue
                pred = self.qnet(Zq[idx])
                # monotone quantiles: cumulative softplus
                pred = torch.cat([pred[:, :1], pred[:, :1] + torch.cumsum(torch.nn.functional.softplus(pred[:, 1:]), 1)], 1)
                err = aq[idx][:, None] - pred
                loss = torch.maximum(qs * err, (qs - 1) * err).mean()
                opt.zero_grad(); loss.backward(); opt.step()
        # ---- stage 2: hit head on top of distribution features
        Ftr = self._dist_feats(Ztr, line_tr, yes_tr, prop_tr)
        Fva = self._dist_feats(Zva, self._va_line, self._va_yes, self._va_prop)
        self.hnet = self._mlp(Ftr.shape[1], 1, width=256)
        opt = torch.optim.AdamW(self.hnet.parameters(), lr=1.5e-3, weight_decay=1e-5)
        Ft = torch.tensor(Ftr, device=dev); yt = torch.tensor(ytr.astype(np.float32), device=dev)
        Fv = torch.tensor(Fva, device=dev)
        best = (1e9, None); n = len(Ft)
        for ep in range(self.epochs_h):
            perm = torch.randperm(n, device=dev)
            self.hnet.train()
            for i in range(0, n, bs):
                idx = perm[i:i + bs]
                if len(idx) < 2: continue
                logit = self.hnet(Ft[idx]).squeeze(1)
                loss = torch.nn.functional.binary_cross_entropy_with_logits(logit, yt[idx])
                opt.zero_grad(); loss.backward(); opt.step()
            pv = self._head(Fv)
            l = logloss(yva, pv)
            if l < best[0]:
                best = (l, {k: v.detach().clone() for k, v in self.hnet.state_dict().items()})
        if best[1] is not None:
            self.hnet.load_state_dict(best[1])
        return self

    def set_eval_context(self, line, yes, prop):
        self._va_line, self._va_yes, self._va_prop = line, yes, prop

    def _quantiles(self, Z):
        torch = self.torch
        self.qnet.eval()
        with torch.no_grad():
            pred = self.qnet(torch.tensor(Z, device=self.device))
            pred = torch.cat([pred[:, :1], pred[:, :1] + torch.cumsum(torch.nn.functional.softplus(pred[:, 1:]), 1)], 1)
        return pred.cpu().numpy()

    def _dist_feats(self, Z, line, yes, prop):
        Q = self._quantiles(Z)
        line = np.asarray(line, dtype=np.float32)
        # interpolated CDF at the line: P(actual <= line)
        cdf = np.empty(len(Q), dtype=np.float32)
        for i in range(len(Q)):
            cdf[i] = np.interp(line[i], Q[i], self.QS, left=0.01, right=0.99)
        p_over = 1 - cdf
        p_side = np.where(np.asarray(yes) == 1, p_over, 1 - p_over)
        p_side = np.where(np.asarray(prop), p_side, 0.5)
        spread = Q[:, -1] - Q[:, 0]
        extra = np.column_stack([Q, cdf, p_side, np.log(_clip(p_side) / (1 - _clip(p_side))), spread,
                                 np.asarray(prop, dtype=np.float32)]).astype(np.float32)
        extra = np.where(np.isfinite(extra), extra, 0.0)
        extra = (extra - extra.mean(0)) / (extra.std(0) + 1e-6)
        return np.hstack([Z, np.clip(extra, -8, 8)]).astype(np.float32)

    def predict(self, X, line, yes, prop):
        Z = self._prep(X)
        return self._head(self.torch.tensor(self._dist_feats(Z, line, yes, prop), device=self.device))

    def _head(self, F):
        torch = self.torch
        self.hnet.eval()
        out = []
        with torch.no_grad():
            for i in range(0, len(F), 65536):
                out.append(torch.sigmoid(self.hnet(F[i:i + 65536]).squeeze(1)).cpu().numpy())
        return np.concatenate(out) if out else np.zeros(0)

    def state(self):
        return {"qnet": self.qnet.state_dict(), "hnet": self.hnet.state_dict(), "med": self.med, "mu": self.mu, "sd": self.sd, "qs": self.QS}

    @classmethod
    def from_state(cls, state, device, d_in):
        obj = cls(device)
        obj.med = state["med"]; obj.mu = state["mu"]; obj.sd = state["sd"]
        obj.qnet = obj._mlp(d_in, len(cls.QS))
        obj.qnet.load_state_dict(state["qnet"])
        obj.hnet = obj._mlp(d_in + len(cls.QS) + 5, 1, width=256)
        obj.hnet.load_state_dict(state["hnet"])
        obj.qnet.eval(); obj.hnet.eval()
        return obj


# ----------------------------------------------------------------------------- hyperparameter sweep
XGB_GRID = [
    dict(max_depth=d, learning_rate=lr, min_child_weight=mcw, subsample=ss, colsample_bytree=cs, reg_lambda=rl)
    for d in (4, 6, 8)
    for lr in (0.02, 0.05)
    for mcw in (5, 20, 80)
    for (ss, cs) in ((0.8, 0.8), (0.7, 0.6))
    for rl in (1.0, 5.0)
]  # 72 configs
LGB_GRID = [
    dict(num_leaves=nl, learning_rate=lr, min_child_samples=mcs, colsample_bytree=cs, reg_lambda=rl)
    for nl in (31, 63, 127)
    for lr in (0.02, 0.05)
    for mcs in (50, 200)
    for cs in (0.6, 0.9)
    for rl in (1.0, 5.0)
]  # 48 configs
CAT_GRID = [
    dict(depth=d, learning_rate=lr, l2_leaf_reg=l2)
    for d in (6, 7, 8, 9)
    for lr in (0.03, 0.06)
    for l2 in (3, 7, 12)
]  # 24 configs

def sweep_xgb(Xtr, ytr, Xva, yva, gpu, grid):
    import xgboost as xgb
    rows, best = [], None
    for i, g in enumerate(grid):
        params = dict(n_estimators=4000, objective="binary:logistic", eval_metric="logloss", tree_method="hist",
                      early_stopping_rounds=120, n_jobs=8, **g)
        if gpu:
            params["device"] = "cuda"
        m = xgb.XGBClassifier(**params)
        m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        pv = m.predict_proba(Xva)[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "xgb", "cfg": i, **g, "best_iter": int(m.best_iteration), "val_logloss": round(ll, 6),
                     "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.best_iteration))
    return best, rows

def sweep_lgb(Xtr, ytr, Xva, yva, gpu, grid):
    import lightgbm as lgb
    rows, best = [], None
    dev_used = None
    for i, g in enumerate(grid):
        base = dict(n_estimators=4000, subsample=0.8, subsample_freq=1, n_jobs=8, verbose=-1, **g)
        order = ([dev_used] if dev_used else ((["gpu"] if gpu else []) + ["cpu"]))
        m = None
        for dev in order:
            try:
                mm = lgb.LGBMClassifier(device_type=dev, **base)
                mm.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="binary_logloss",
                       callbacks=[lgb.early_stopping(120, verbose=False)])
                m, dev_used = mm, dev
                break
            except Exception:
                continue
        if m is None:
            continue
        pv = m.predict_proba(Xva)[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "lgbm", "cfg": i, **g, "device": dev_used, "best_iter": int(m.best_iteration_ or 0),
                     "val_logloss": round(ll, 6), "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.best_iteration_ or 0))
    return best, rows, dev_used

def sweep_cat(Xtr, ytr, Xva, yva, gpu, grid):
    from catboost import CatBoostClassifier
    rows, best = [], None
    use_gpu = gpu
    for i, g in enumerate(grid):
        params = dict(iterations=4000, loss_function="Logloss", od_type="Iter", od_wait=120, verbose=False,
                      allow_writing_files=False, **g)
        if use_gpu:
            params.update(task_type="GPU", devices="0")
        try:
            m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        except Exception:
            use_gpu = False
            params.pop("task_type", None); params.pop("devices", None)
            m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        pv = m.predict_proba(Xva.fillna(-999))[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "catboost", "cfg": i, **g, "device": "GPU" if use_gpu else "CPU",
                     "best_iter": int(m.get_best_iteration() or 0), "val_logloss": round(ll, 6), "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.get_best_iteration() or 0))
    return best, rows, ("GPU" if use_gpu else "CPU")

# ----------------------------------------------------------------------------- part A
def part_a(df, feat, outdir, gpu, device, sweep=False, monthly=False):
    import torch
    if monthly:
        # monthly expanding walk-forward: test month m, train on everything before m
        starts = pd.date_range("2025-05-01", "2026-04-01", freq="MS")
        folds = [(f"M{d.strftime('%Y%m')}", str(d.date()), str((d + pd.offsets.MonthBegin(1)).date())) for d in starts]
    else:
        folds = [
            ("F1", "2025-07-01", "2025-11-01"),
            ("F2", "2025-11-01", "2026-01-15"),
            ("F3", "2026-01-15", "2026-04-30"),
        ]
    df = df[df["sport"].isin(CORE)].reset_index(drop=True)
    oos = []
    model_info = {}
    for name, t0, t1 in folds:
        t0 = pd.Timestamp(t0); t1 = pd.Timestamp(t1)
        train_all = df[df["date"] < t0]
        test = df[(df["date"] >= t0) & (df["date"] < t1)]
        if len(test) == 0:
            log(f"{name}: no test rows in window, skipped")
            continue
        # calibration / early-stopping slice = last 15% of training dates
        cut = train_all["date"].quantile(0.85)
        tr = train_all[train_all["date"] < cut]; va = train_all[train_all["date"] >= cut]
        log(f"{name}: train {len(tr)} ({tr.date.min().date()}..{tr.date.max().date()}) val {len(va)} test {len(test)} ({t0.date()}..{(t1 - pd.Timedelta(days=1)).date()})")
        Xtr, Xva, Xte = tr[feat], va[feat], test[feat]
        ytr, yva, yte = tr.hit.values.astype(int), va.hit.values.astype(int), test.hit.values.astype(int)
        preds_va, preds_te = {}, {}
        preds_va["market_ask"] = va.ask.values.astype(float); preds_te["market_ask"] = test.ask.values.astype(float)
        pl = fit_platt(tr.ask.values, ytr); preds_va["platt_ask"] = pl(va.ask.values); preds_te["platt_ask"] = pl(test.ask.values)
        iso = fit_iso(tr.ask.values, ytr); preds_va["iso_ask"] = iso(va.ask.values); preds_te["iso_ask"] = iso(test.ask.values)
        oos_path = os.path.join(outdir, f"oos_{name}.parquet")
        info_path = os.path.join(outdir, f"info_{name}.json")
        sweep_path = os.path.join(outdir, f"sweep_{name}.csv")
        if os.path.exists(oos_path) and os.path.exists(info_path):
            log(f"  {name}: resuming from checkpoint {oos_path}")
            oos.append(pd.read_parquet(oos_path))
            model_info[name] = json.load(open(info_path))
            if os.path.exists(sweep_path):
                ALL_SWEEP.extend(pd.read_csv(sweep_path).to_dict("records"))
            continue
        xgb_p = os.path.join(outdir, f"xgb_{name}.json")
        lgb_p = os.path.join(outdir, f"lgbm_{name}.txt")
        cat_p = os.path.join(outdir, f"catboost_{name}.cbm")
        qnet_p = os.path.join(outdir, f"qnet_{name}.pt")
        sweep_rows = []
        if os.path.exists(xgb_p):
            import xgboost as xgb
            mx = xgb.XGBClassifier(); mx.load_model(xgb_p); bi = int(getattr(mx, "best_iteration", -1) or -1)
            log(f"  xgb loaded cached {xgb_p}")
        elif sweep:
            t = time.time(); (bll, mx, bcfg, bi), rows = sweep_xgb(Xtr, ytr, Xva, yva, gpu, XGB_GRID); sweep_rows += rows
            log(f"  xgb sweep {len(rows)} cfgs best cfg {bcfg} val_ll {bll:.5f} iter {bi} in {time.time()-t:.1f}s")
            mx.save_model(xgb_p)
        else:
            t = time.time(); mx, bi = fit_xgb(Xtr, ytr, Xva, yva, gpu); log(f"  xgb best_iter {bi} in {time.time()-t:.1f}s")
            mx.save_model(xgb_p)
        preds_va["xgb"] = mx.predict_proba(Xva)[:, 1]; preds_te["xgb"] = mx.predict_proba(Xte)[:, 1]
        if os.path.exists(lgb_p):
            import lightgbm as lgb
            bl = lgb.Booster(model_file=lgb_p); dev = "cached"; lgb_bi = int(bl.best_iteration or 0)
            preds_va["lgbm"] = bl.predict(Xva); preds_te["lgbm"] = bl.predict(Xte)
            log(f"  lgbm loaded cached {lgb_p}")
        else:
            if sweep:
                t = time.time(); (bll, ml, bcfg, _), rows, dev = sweep_lgb(Xtr, ytr, Xva, yva, gpu, LGB_GRID); sweep_rows += rows
                log(f"  lgbm sweep {len(rows)} cfgs device {dev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
            else:
                t = time.time(); ml, dev = fit_lgb(Xtr, ytr, Xva, yva, gpu); log(f"  lgbm device {dev} best_iter {ml.best_iteration_} in {time.time()-t:.1f}s")
            preds_va["lgbm"] = ml.predict_proba(Xva)[:, 1]; preds_te["lgbm"] = ml.predict_proba(Xte)[:, 1]
            lgb_bi = int(ml.best_iteration_ or 0)
            ml.booster_.save_model(lgb_p)
        if os.path.exists(cat_p):
            from catboost import CatBoostClassifier
            mc = CatBoostClassifier(); mc.load_model(cat_p); cdev = "cached"
            log(f"  catboost loaded cached {cat_p}")
        else:
            if sweep:
                t = time.time(); (bll, mc, bcfg, _), rows, cdev = sweep_cat(Xtr, ytr, Xva, yva, gpu, CAT_GRID); sweep_rows += rows
                log(f"  catboost sweep {len(rows)} cfgs {cdev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
            else:
                t = time.time(); mc, cdev = fit_cat(Xtr, ytr, Xva, yva, gpu); log(f"  catboost {cdev} best_iter {mc.get_best_iteration()} in {time.time()-t:.1f}s")
            mc.save_model(cat_p)
        if sweep_rows:
            for rr in sweep_rows:
                rr["fold"] = name
            ALL_SWEEP.extend(sweep_rows)
            pd.DataFrame(sweep_rows).to_csv(sweep_path, index=False)
        preds_va["catboost"] = mc.predict_proba(Xva.fillna(-999))[:, 1]; preds_te["catboost"] = mc.predict_proba(Xte.fillna(-999))[:, 1]
        if os.path.exists(qnet_p):
            st_q = torch.load(qnet_p, map_location=device, weights_only=False)
            qn = QuantileNet.from_state(st_q, device, Xtr.shape[1])
            log(f"  quantile net loaded cached {qnet_p}")
        else:
            t = time.time()
            qn = QuantileNet(device, epochs_q=24 if sweep else 12, epochs_h=20 if sweep else 10)
            prop_tr = tr.market.isin(PROP_MARKETS).values & np.isfinite(tr.actual.values.astype(float))
            qn.set_eval_context(va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
            qn.fit(Xtr.values, ytr, tr.actual.values.astype(float), prop_tr, tr.line.values, tr.is_yes.values, Xva.values, yva)
            torch.save(qn.state(), qnet_p)
            log(f"  quantile net trained in {time.time()-t:.1f}s")
        preds_va["qnet"] = qn.predict(Xva.values, va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
        preds_te["qnet"] = qn.predict(Xte.values, test.line.values, test.is_yes.values, test.market.isin(PROP_MARKETS).values)
        # stacked ensemble: logistic stack on validation predictions (incl. market)
        from sklearn.linear_model import LogisticRegression
        members = ["market_ask", "xgb", "lgbm", "catboost", "qnet"]
        def lg(p): p = _clip(p); return np.log(p / (1 - p))
        Sva = np.column_stack([lg(preds_va[m]) for m in members]); Ste = np.column_stack([lg(preds_te[m]) for m in members])
        st = LogisticRegression(C=1.0, max_iter=2000).fit(Sva, yva)
        preds_va["ensemble"] = st.predict_proba(Sva)[:, 1]; preds_te["ensemble"] = st.predict_proba(Ste)[:, 1]
        # ensemble recalibrated with isotonic on validation
        iso_e = fit_iso(preds_va["ensemble"], yva)
        preds_te["ensemble_iso"] = iso_e(preds_te["ensemble"])
        model_info[name] = {"xgb_best_iter": bi, "lgbm_device": dev, "lgbm_best_iter": lgb_bi,
                            "catboost_device": cdev, "stack_members": members,
                            "stack_coef": dict(zip(members, [round(float(c), 4) for c in st.coef_[0]])),
                            "stack_intercept": round(float(st.intercept_[0]), 4),
                            "train_rows": int(len(tr)), "val_rows": int(len(va)), "test_rows": int(len(test)),
                            "test_window": [str(t0.date()), str((t1 - pd.Timedelta(days=1)).date())]}
        o = test[["sport", "season", "date", "gid", "player_key", "market", "side", "line", "alt_dist", "ask", "fair", "hit",
                  "f_mean", "f_sd", "is_yes"]].copy()
        o["fold"] = name
        for k, v in preds_te.items():
            o["p_" + k] = np.asarray(v, dtype=np.float32)
        o.to_parquet(oos_path, index=False)
        json.dump(model_info[name], open(info_path, "w"), indent=1, default=str)
        log(f"  {name}: checkpointed oos={len(o)} rows stack_val_ll={logloss(yva, preds_va['ensemble']):.5f}")
        oos.append(o)
    oos = pd.concat(oos, ignore_index=True)
    oos.to_parquet(os.path.join(outdir, "oos_predictions.parquet"), index=False)
    return oos, model_info

def segment_masks(o):
    prop = o.market.isin(PROP_MARKETS)
    yes = o.side == "YES"
    floor = prop & yes & (o.ask >= 0.80)
    floor_prot = prop & yes & (o.ask >= 0.80) & (o.line <= o.f_mean)  # low alt line at/below prior mean = floor
    z = (o.line - o.f_mean) / o.f_sd.replace(0, np.nan)
    right_tail = prop & yes & (o.line > o.f_mean) & (o.alt_dist >= 1)
    right_tail_deep = prop & yes & (z >= 0.5)
    no_ceiling = prop & ~yes & (o.ask >= 0.80)  # safe NO ceilings for contrast
    return {"all": np.ones(len(o), bool), "player_props": prop.values, "floors_yes_ask80plus": floor.values,
            "floors_prot_style": floor_prot.values, "right_tail_breakouts": right_tail.values,
            "right_tail_deep_z0.5": right_tail_deep.values, "no_ceilings_ask80plus": no_ceiling.values}

def evaluate(o, outdir):
    models = [c[2:] for c in o.columns if c.startswith("p_")]
    segs = segment_masks(o)
    res = {"segments": {}, "by_sport": {}, "by_fold": {}, "reliability": {}}
    for s, m in segs.items():
        res["segments"][s] = {mdl: summarize(o.hit.values[m], o["p_" + mdl].values[m]) for mdl in models}
    for sp in sorted(o.sport.unique()):
        m = (o.sport == sp).values
        res["by_sport"][sp] = {mdl: summarize(o.hit.values[m], o["p_" + mdl].values[m]) for mdl in models}
        for s in ["floors_yes_ask80plus", "right_tail_breakouts"]:
            mm = m & segs[s]
            res["by_sport"][sp][s] = {mdl: summarize(o.hit.values[mm], o["p_" + mdl].values[mm]) for mdl in models}
    for f in sorted(o.fold.unique()):
        m = (o.fold == f).values
        res["by_fold"][f] = {mdl: summarize(o.hit.values[m], o["p_" + mdl].values[m]) for mdl in models}
    edges_all = np.linspace(0, 1, 11)
    edges_hi = np.array([0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0])
    for s, edges in [("all", edges_all), ("floors_yes_ask80plus", edges_hi), ("right_tail_breakouts", edges_all)]:
        m = segs[s]
        res["reliability"][s] = {mdl: reliability(o.hit.values[m], o["p_" + mdl].values[m], edges) for mdl in ["market_ask", "xgb", "qnet", "ensemble", "ensemble_iso"]}
    # floor bands by market ask
    bands = {}
    fl = segs["player_props"] & (o.side == "YES").values
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        m = fl & (o.ask.values >= lo) & (o.ask.values < hi)
        bands[f"{lo:.2f}-{min(hi,1):.2f}"] = {mdl: summarize(o.hit.values[m], o["p_" + mdl].values[m]) for mdl in models}
    res["floor_bands_by_ask"] = bands
    # selection value: among legs the model calls >= threshold, realised hit rate (floors & right tail)
    sel = {}
    for s in ["floors_yes_ask80plus", "right_tail_breakouts", "player_props"]:
        m = segs[s]
        sel[s] = {}
        for thr in [0.80, 0.85, 0.90, 0.95]:
            row = {}
            for mdl in ["market_ask", "xgb", "ensemble_iso"]:
                pick = m & (o["p_" + mdl].values >= thr)
                row[mdl] = {"n": int(pick.sum()), "hit_rate": round(float(o.hit.values[pick].mean()), 4) if pick.any() else None}
            sel[s][f">={thr:.2f}"] = row
    res["selection_hit_rates"] = sel
    # right-tail breakout: legs priced 20-60% (lottery-ish alt overs) calibration
    rt = segs["right_tail_breakouts"]
    res["right_tail_bands_by_ask"] = {}
    for lo, hi in [(0.0, 0.2), (0.2, 0.35), (0.35, 0.5), (0.5, 0.65), (0.65, 1.01)]:
        m = rt & (o.ask.values >= lo) & (o.ask.values < hi)
        res["right_tail_bands_by_ask"][f"{lo:.2f}-{min(hi,1):.2f}"] = {mdl: summarize(o.hit.values[m], o["p_" + mdl].values[m]) for mdl in models}
    with open(os.path.join(outdir, "calibration_metrics.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    return res

# ----------------------------------------------------------------------------- correlations
def residual_corr_pairs(o, pcol="p_ensemble_iso", max_pairs_per_game=4000, seed=3):
    """Pairwise residual correlations of graded legs by relationship type."""
    rng = np.random.default_rng(seed)
    o = o.copy()
    o["resid"] = o.hit.values - o[pcol].values
    o["game"] = o.sport + "|" + o.gid.astype(str)
    groups = {"same_game_same_player_diff_market": [], "same_game_diff_player": [], "same_game_any": [],
              "same_game_both_floors": [], "same_game_floor_vs_ceilingNO": []}
    by_sport = {}
    for g, sub in o.groupby("game"):
        n = len(sub)
        if n < 2:
            continue
        if n > 60:
            sub = sub.iloc[rng.choice(n, 60, replace=False)]
            n = 60
        r = sub.resid.values; pk = sub.player_key.values; mk = sub.market.values; sd = sub.side.values
        ask = sub.ask.values; sp = sub.sport.iloc[0]
        iu = np.triu_indices(n, 1)
        i, j = iu
        same_player = pk[i] == pk[j]
        floor_i = (sd[i] == "YES") & (ask[i] >= 0.8); floor_j = (sd[j] == "YES") & (ask[j] >= 0.8)
        ceil_i = (sd[i] == "NO") & (ask[i] >= 0.8); ceil_j = (sd[j] == "NO") & (ask[j] >= 0.8)
        prod = r[i] * r[j]
        groups["same_game_any"].append(prod)
        groups["same_game_same_player_diff_market"].append(prod[same_player & (mk[i] != mk[j])])
        groups["same_game_diff_player"].append(prod[same_player == False])
        groups["same_game_both_floors"].append(prod[floor_i & floor_j & ~same_player])
        groups["same_game_floor_vs_ceilingNO"].append(prod[(floor_i & ceil_j) | (floor_j & ceil_i)])
        by_sport.setdefault(sp, []).append(prod)
    var_resid = float(np.var(o.resid.values))
    out = {"residual_variance": round(var_resid, 5)}
    for k, v in groups.items():
        v = np.concatenate(v) if v else np.array([])
        out[k] = {"n_pairs": int(len(v)), "corr": round(float(v.mean() / var_resid), 4) if len(v) else None}
    out["same_game_any_by_sport"] = {}
    for sp, v in by_sport.items():
        v = np.concatenate(v)
        sub = o[o.sport == sp]
        out["same_game_any_by_sport"][sp] = {"n_pairs": int(len(v)), "corr": round(float(v.mean() / np.var(sub.resid.values)), 4)}
    # cross-game same-day: correlate game-level mean residuals across games on the same date
    gl = o.groupby(["sport", "date", "game"]).resid.mean().reset_index()
    cross = []
    for (sp, d), sub in gl.groupby(["sport", "date"]):
        v = sub.resid.values; n = len(v)
        if n < 2: continue
        i, j = np.triu_indices(n, 1)
        cross.append(v[i] * v[j])
    cross = np.concatenate(cross) if cross else np.array([0.0])
    gv = float(np.var(gl.resid.values))
    out["cross_game_same_day_game_level"] = {"n_pairs": int(len(cross)), "corr_game_means": round(float(cross.mean() / gv), 4)}
    # convert game-mean correlation to leg-level: rho_leg = rho_game * var(game mean)/... approx via variance decomposition
    # leg residual variance = within-game + between-game; scale by between-game share
    between = gv
    out["cross_game_same_day_leg_level_approx"] = round(float(cross.mean() / gv * between / var_resid), 5)
    return out

# ----------------------------------------------------------------------------- copula MC
def nearest_corr(R):
    w, V = np.linalg.eigh(R)
    w = np.clip(w, 1e-6, None)
    R2 = (V * w) @ V.T
    d = np.sqrt(np.diag(R2))
    return R2 / np.outer(d, d)

def simulate_ticket(p, game_ids, player_ids, rho_same_player, rho_same_game, rho_cross, trials, device, df_t=5, seed=11, chunk=250_000):
    """Gaussian and t copula simulation of a ticket. Returns hit-count distributions."""
    import torch
    n = len(p)
    R = np.full((n, n), rho_cross, dtype=np.float64)
    for i in range(n):
        for j in range(n):
            if i == j: continue
            if game_ids[i] == game_ids[j]:
                R[i, j] = rho_same_player if player_ids[i] == player_ids[j] else rho_same_game
    np.fill_diagonal(R, 1.0)
    R = nearest_corr(R)
    L = torch.tensor(np.linalg.cholesky(R), dtype=torch.float32, device=device)
    pt = torch.tensor(np.asarray(p, dtype=np.float32), device=device)
    from torch.distributions import Normal
    thr = Normal(0, 1).icdf(pt.clamp(1e-5, 1 - 1e-5))
    gen = torch.Generator(device=device).manual_seed(seed)
    res = {}
    from scipy.stats import t as tdist
    thr_t = torch.tensor(tdist.ppf(np.clip(p, 1e-5, 1 - 1e-5), df_t), dtype=torch.float32, device=device)
    chi2_dist = torch.distributions.Chi2(torch.tensor(float(df_t), device=device))
    for kind in ["gaussian", "t"]:
        counts = torch.zeros(n + 1, dtype=torch.float64, device=device)
        thr_k = thr_t if kind == "t" else thr
        done = 0
        while done < trials:
            b = min(chunk, trials - done)
            z = torch.randn(b, n, generator=gen, device=device) @ L.T
            if kind == "t":
                g = chi2_dist.sample((b,)).to(device)
                z = z / torch.sqrt(g / df_t)[:, None]
            hits = (z <= thr_k[None, :]).sum(1)
            counts += torch.bincount(hits, minlength=n + 1).double()
            done += b
        res[kind] = (counts / trials).cpu().numpy()
    # independence reference (Poisson binomial via DP)
    dist = np.zeros(n + 1); dist[0] = 1.0
    for pi in p:
        new = np.zeros(n + 1)
        new[1:] += dist[:-1] * pi
        new += dist * (1 - pi)
        dist = new
    res["independent"] = dist
    return res

def dist_summary(d, n):
    ks = np.arange(n + 1)
    mean = float((ks * d).sum())
    var = float(((ks - mean) ** 2 * d).sum())
    return {"p_all": float(d[n]), "p_miss_le_1": float(d[n] + d[n - 1]), "p_miss_le_2": float(d[max(n - 2, 0):].sum()),
            "mean_hits": round(mean, 3), "sd_hits": round(math.sqrt(var), 3),
            "p_hits_le_n_minus_3": float(d[:max(n - 2, 0)].sum())}

def build_kalshi_like_tickets(o, n_legs, n_boosters, rng, floor_min=0.88):
    """Sample a ticket: NBA/NHL/NFL YES floors (ask>=floor_min) from OOS graded legs, max 3 per game,
    plus n_boosters NHL NO Over 9.5 legs treated as independent games."""
    pool = o[(o.market.isin(PROP_MARKETS)) & (o.side == "YES") & (o.ask >= floor_min)].copy()
    pool["game"] = pool.sport + "|" + pool.gid.astype(str)
    need = n_legs - n_boosters
    legs = []
    per_game = {}; per_player = set()
    idx = rng.permutation(len(pool))
    for k in idx:
        r = pool.iloc[k]
        if r.player_key in per_player: continue
        if per_game.get(r.game, 0) >= 3: continue
        legs.append(r); per_player.add(r.player_key); per_game[r.game] = per_game.get(r.game, 0) + 1
        if len(legs) == need: break
    p = [float(x.p_ensemble_iso) for x in legs]
    games = [x.game for x in legs]; players = [x.player_key for x in legs]
    return p, games, players

def part_b(o, payload, outdir, device, trials):
    rng = np.random.default_rng(2026)
    res = {"trials": trials}
    corr = residual_corr_pairs(o)
    res["correlations_oos"] = corr
    rho_sg = corr["same_game_diff_player"]["corr"] or 0.0
    rho_sp = corr["same_game_same_player_diff_market"]["corr"] or rho_sg
    rho_x = corr.get("cross_game_same_day_leg_level_approx", 0.0) or 0.0
    rho_x = float(np.clip(rho_x, -0.02, 0.05))
    res["copula_params"] = {"rho_same_game_diff_player": rho_sg, "rho_same_player": rho_sp, "rho_cross_game": rho_x, "t_df": 5}

    # ---- NHL game totals: NO Over 9.5 (total goals <= 9)
    nhl = pd.read_parquet(os.path.join(payload, "fs_nhl_dataset.parquet"))
    g = nhl.groupby("gid").agg(goals=("y_goals", "sum"), close_tot=("close_tot", "first"), date=("date", "first"),
                               backup=("backup", "max"), opp_backup=("opp_backup", "max"),
                               gf=("team_gf10", "mean"), ga=("team_ga10", "mean")).reset_index()
    g["no_over_9_5"] = (g.goals <= 9).astype(int)
    nhl_tot = {"games": int(len(g)), "p_total_le_9": round(float(g.no_over_9_5.mean()), 4),
               "p_total_ge_10": round(float(1 - g.no_over_9_5.mean()), 4),
               "by_close_total": {}, "by_backup_goalie": {}}
    for ct, sub in g.groupby("close_tot"):
        if len(sub) >= 30:
            nhl_tot["by_close_total"][str(ct)] = {"games": int(len(sub)), "p_no_over_9_5": round(float(sub.no_over_9_5.mean()), 4)}
    bk = ((g.backup.fillna(0) > 0) | (g.opp_backup.fillna(0) > 0))
    for lab, sub in [("backup_goalie_in_game", g[bk]), ("both_starters", g[~bk])]:
        if len(sub):
            nhl_tot["by_backup_goalie"][lab] = {"games": int(len(sub)), "p_no_over_9_5": round(float(sub.no_over_9_5.mean()), 4)}
    # walk-forward check: rate in last season vs earlier
    g["date"] = pd.to_datetime(g.date)
    nhl_tot["by_period"] = {"before_2025-07": round(float(g[g.date < "2025-07-01"].no_over_9_5.mean()), 4),
                            "after_2025-07": round(float(g[g.date >= "2025-07-01"].no_over_9_5.mean()), 4)}
    p_nhl_no95 = float(g[g.date >= "2025-07-01"].no_over_9_5.mean())
    # conservative booster prob: use the lower of overall and recent, minus nothing; report both
    res["nhl_no_over_9_5"] = nhl_tot

    # ---- Kalshi graded legs (real tickets, Dec 2026) for *PROT floors
    kl = pd.read_json(os.path.join(payload, "kalshi_graded_legs.jsonl"), lines=True)
    kl = kl[kl.result.isin(["hit", "miss"])]
    prot = kl[kl.market.astype(str).str.contains("PROT")]
    res["kalshi_real_prot_legs"] = {"n": int(len(prot)), "hit_rate": round(float((prot.result == "hit").mean()), 4) if len(prot) else None,
                                    "mean_ask": round(float(prot.ask.astype(float).mean()), 4) if len(prot) else None}
    nt = kl[kl.market == "KXNHLTOTAL"]
    res["kalshi_real_nhl_total_legs"] = {"n": int(len(nt)), "hit_rate": round(float((nt.result == "hit").mean()), 4) if len(nt) else None,
                                         "note": "includes live in-game entries"}
    tickets = kl.drop_duplicates("combo")
    res["kalshi_real_tickets"] = {"n": int(len(tickets)), "won": int(tickets.ticket_won.sum()),
                                  "leg_counts": {str(k): int(v) for k, v in tickets.ticket_n_legs.value_counts().sort_index().items()}}

    # ---- effective independent legs
    eff = []
    for N in [10, 16, 20, 32, 45, 50, 65]:
        for rho in sorted(set([0.0, 0.01, 0.02, round(max(rho_x, 0.0), 4), 0.05, round(max(rho_sg, 0.0), 4), 0.10])):
            eff.append({"N": N, "rho": rho, "n_eff": round(N / (1 + (N - 1) * rho), 2)})
    res["effective_independent_legs"] = eff

    # ---- Kalshi *PROT floor tickets with NHL NO 9.5 boosters
    kal = []
    for n_legs in [10, 16, 20, 32, 45, 50, 65]:
        for n_boost in [0, 2, 4]:
            if n_boost >= n_legs: continue
            reps = 6
            acc = {}
            floor_ps = []
            for rep in range(reps):
                p, games, players = build_kalshi_like_tickets(o, n_legs, n_boost, rng)
                for b in range(n_boost):
                    p.append(p_nhl_no95); games.append(f"NHLTOT|{rep}|{b}"); players.append(f"tot{b}")
                floor_ps.extend(p[:n_legs - n_boost])
                d = simulate_ticket(p, games, players, rho_sp, rho_sg, rho_x, trials // reps, device, seed=100 + rep)
                for kind, dist in d.items():
                    s = dist_summary(dist, n_legs)
                    acc.setdefault(kind, []).append(s)
            row = {"n_legs": n_legs, "nhl_boosters": n_boost, "mean_floor_p": round(float(np.mean(floor_ps)), 4),
                   "nhl_booster_p": round(p_nhl_no95, 4)}
            for kind, lst in acc.items():
                row[kind] = {k: float(np.mean([x[k] for x in lst])) for k in ["p_all", "p_miss_le_1", "p_miss_le_2", "mean_hits"]}
                row[kind] = {k: (round(v, 5) if k != "mean_hits" else round(v, 3)) for k, v in row[kind].items()}
            row["indep_ticket_price_fair_cents"] = round(100 * row["independent"]["p_all"], 3)
            row["corr_haircut_gaussian_vs_indep"] = round(row["gaussian"]["p_all"] / max(row["independent"]["p_all"], 1e-12), 4)
            kal.append(row)
            log(f"  kalshi ticket N={n_legs} boost={n_boost}: indep {row['independent']['p_all']:.4f} gauss {row['gaussian']['p_all']:.4f} t {row['t']['p_all']:.4f}")
    res["kalshi_prot_tickets"] = kal
    # booster effect summary
    boost = []
    for n_legs in [10, 16, 20, 32, 45, 50, 65]:
        base = [r for r in kal if r["n_legs"] == n_legs and r["nhl_boosters"] == 0][0]
        for nb in [2, 4]:
            r = [x for x in kal if x["n_legs"] == n_legs and x["nhl_boosters"] == nb][0]
            boost.append({"n_legs": n_legs, "boosters": nb,
                          "p_all_no_boost_gauss": base["gaussian"]["p_all"], "p_all_with_boost_gauss": r["gaussian"]["p_all"],
                          "p_all_ratio": round(r["gaussian"]["p_all"] / max(base["gaussian"]["p_all"], 1e-12), 4),
                          "fair_payout_multiplier_gain": round(base["gaussian"]["p_all"] / max(r["gaussian"]["p_all"], 1e-12), 3),
                          "p_miss_le_1_no_boost": base["gaussian"]["p_miss_le_1"], "p_miss_le_1_with_boost": r["gaussian"]["p_miss_le_1"]})
    res["nhl_booster_effect"] = boost

    # ---- Dabble 16-leg
    dab = json.load(open(os.path.join(payload, "dabble_v21_backtest_results.json")))
    dres = []
    for slip in dab.get("v21", []):
        if slip.get("legs") != 16 or "legs_detail" not in slip:
            continue
        legs = slip["legs_detail"]
        p = [float(l[5]) for l in legs]
        sports = [l[1] for l in legs]
        # game ids not stored in legs_detail -> approximate game clustering by sport blocks is unknown; use player ids unique
        players = [l[0] for l in legs]
        games = [f"g{i}" for i in range(16)]  # placeholder, replaced below
        # Dabble v2.1 caps <= 4 legs per game; simulate with average clustering: assume legs grouped into games of up to 3
        games = [f"{sports[i]}|{i // 3}" for i in range(16)]
        out = {"date": slip["date"], "wins_actual": slip.get("wins"), "avg_market": slip.get("avg_market"),
               "builder_p_ge_15_indep": slip.get("p_ge_15")}
        for label, rr in [("indep_games", 0.0), ("estimated", rho_sg)]:
            gg = games if label == "estimated" else [f"u{i}" for i in range(16)]
            d = simulate_ticket(p, gg, players, rho_sp, rr, rho_x if label == "estimated" else 0.0, trials, device, seed=5)
            for kind in ["independent", "gaussian", "t"]:
                dist = d[kind]
                out[f"{label}_{kind}"] = {"p_16": round(float(dist[16]), 5), "p_15": round(float(dist[15]), 5),
                                          "p_ge_15": round(float(dist[15] + dist[16]), 5), "p_ge_14": round(float(dist[14:].sum()), 5),
                                          "mean_hits": round(float((np.arange(17) * dist).sum()), 3)}
        dres.append(out)
        log(f"  dabble {slip['date']} actual {slip.get('wins')}/16 avg_mkt {slip.get('avg_market')}")
    res["dabble_v21_slips"] = dres
    # generic Dabble 16 profiles
    gen = []
    for pbar in [0.70, 0.75, 0.80, 0.85, 0.88, 0.90]:
        p = [pbar] * 16
        games = [f"g{i // 3}" for i in range(16)]; players = [f"p{i}" for i in range(16)]
        d = simulate_ticket(p, games, players, rho_sp, rho_sg, rho_x, trials, device, seed=9)
        row = {"leg_p": pbar}
        for kind in ["independent", "gaussian", "t"]:
            dist = d[kind]
            row[kind] = {"p_16": round(float(dist[16]), 5), "p_15": round(float(dist[15]), 5), "p_ge_15": round(float(dist[15] + dist[16]), 5),
                         "p_ge_14": round(float(dist[14:].sum()), 5), "mean_hits": round(float((np.arange(17) * dist).sum()), 3)}
        gen.append(row)
    res["dabble_generic_16"] = gen
    led = pd.read_csv(os.path.join(payload, "dabble_results_ledger.csv"))
    res["dabble_real_ledger"] = {"slips": int(len(led)), "mean_hits": round(float((led.picks - led.misses).mean()), 2),
                                 "hits_distribution": {str(k): int(v) for k, v in (led.picks - led.misses).value_counts().sort_index().items()}}
    with open(os.path.join(outdir, "monte_carlo_results.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    return res

# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--payload", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "payload"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts"))
    ap.add_argument("--trials", type=int, default=1_000_000)
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--sweep", action="store_true", help="full hyperparameter sweep (72 XGB + 48 LGBM + 24 CatBoost configs per fold)")
    ap.add_argument("--monthly", action="store_true", help="monthly expanding walk-forward folds (May 2025 - Apr 2026)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not a.cpu
    device = "cuda" if gpu else "cpu"
    env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(),
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
           "device_used": device}
    for mod in ["xgboost", "lightgbm", "catboost", "numpy", "pandas"]:
        try:
            env[mod] = __import__(mod).__version__
        except Exception as e:
            env[mod] = f"missing: {e}"
    try:
        import cupy; env["cupy"] = cupy.__version__
    except Exception:
        env["cupy"] = "not installed"
    log("env", json.dumps(env))
    df = pd.read_parquet(os.path.join(a.payload, "fs_parlay_legs.parquet"))
    df, feat, cats = build_features(df)
    log("legs", df.shape, "features", len(feat))
    ta = time.time()
    oos, info = part_a(df, feat, a.out, gpu, device, sweep=a.sweep, monthly=a.monthly)
    if ALL_SWEEP:
        pd.DataFrame(ALL_SWEEP).to_csv(os.path.join(a.out, "hyperparameter_sweep.csv"), index=False)
    log(f"part A done in {time.time()-ta:.1f}s; OOS rows {len(oos)}")
    metrics = evaluate(oos, a.out)
    tb = time.time()
    mc = part_b(oos, a.payload, a.out, device, a.trials)
    log(f"part B done in {time.time()-tb:.1f}s")
    meta = {"env": env, "folds": info, "features": feat, "runtime_s": round(time.time() - T0, 1),
            "part_a_s": round(tb - ta, 1), "part_b_s": round(time.time() - tb, 1), "oos_rows": int(len(oos)), "sweep": bool(a.sweep), "monthly": bool(a.monthly), "sweep_fits": len(ALL_SWEEP)}
    json.dump(meta, open(os.path.join(a.out, "run_meta.json"), "w"), indent=1, default=str)
    log("DONE")

if __name__ == "__main__":
    main()
