#!/usr/bin/env python3
"""Runpod GPU Batch 03: deep right-tail breakout alt-line modeling + GPU correlated-parlay
copula & Kalshi combo-multiplier Monte Carlo.  Research only.

Reads ONLY safe exported research files from --data-dir (parquet / jsonl). Never touches
production databases or live models. Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only],
NCAAF, MLB).

Stage A  Right-tail breakout alt-line GPU engine: PyTorch MLP + XGBoost + CatBoost (GPU) +
         stacked ensemble, leak-free expanding monthly walk-forward, 2026-27 forward holdout.
         Right-tail breakout = YES alt line above the player's prior mean with alt_dist >= 1
         (Batch 01 definition); plus longshot alt band (YES, ask 0.15-0.60), NHL player
         breakouts (>=2 points / >=4 SOG from fs_nhl_dataset prior-only features), NCAAF
         alt receiving/rushing lines, MLB walk-forward legs. Game- & date-clustered t-stats,
         Brier / log-loss vs market ask, EV deltas, t >= 3.0 promotion gate.
Stage B  Empirical within-game / same-slate residual correlations by sport x leg-type pair,
         Gaussian + Student-t copulas (df 3, 5, 8, 15, inf), >= 5M GPU Monte Carlo trials over
         Kalshi structures: targets 50/100/250/500/1000x x floors 70..90% x legs 2..40 x
         fill/fair 60..100%, plus sport mixes. Joint hit vs independent product, EV, Kelly /
         flat-stake ruin & growth, optimal mixes. Real graded Kalshi combos as empirical check.
Stage C  batch03_right_tail_parlay_mc_report.json / .md
"""
import argparse, json, math, os, sys, time, warnings, traceback
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SHADOW = {"NCAAB"}
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "points", "rebounds", "assists", "threes",
                "player_reception_yds", "player_receptions", "player_rush_yds", "player_points",
                "player_shots_on_goal", "goals", "steals", "blocks", "steals_blocks"}
TEAM_MARKETS = {"spread", "total", "moneyline", "game"}
MARKET_NORM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}

# ----------------------------------------------------------------------------- utils
def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def clustered_t(v, groups):
    """t-stat of mean(v) with cluster-robust SE (cluster sums of residuals)."""
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5), "t": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 5),
            "se": round(float(se), 5) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None}

def jdump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)
    os.replace(tmp, path)

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (pd.Timestamp,)): return str(o)
    return str(o)

def clean(o):
    """Make nested dict JSON-safe (nan -> None)."""
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o

# ----------------------------------------------------------------------------- data loading
def _std(df):
    for c in ["sport", "market", "side"]:
        if c in df: df[c] = df[c].astype(str)
    df["sport"] = df["sport"].str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    df["market"] = df["market"].replace(MARKET_NORM)
    df["side"] = df["side"].str.upper()
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None) if getattr(pd.to_datetime(df["date"]).dt, "tz", None) is not None else pd.to_datetime(df["date"])
    return df

FEAT_NUM = ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd", "f_pct_min24",
            "f_pct_min20", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel",
            "f_tz", "f_opp_b2b", "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_n_prior", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_route", "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_toi", "f_pp_toi",
            "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3", "f_toi_trend", "f_backup",
            "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10", "f_opp_team_gf10",
            "f_opp_team_ga10", "f_p_model", "f_p_market", "f_tempo", "f_pred_tempo", "f_neutral",
            "f_is_conf"]

def load_sources(dd, smoke=False):
    src = {}
    p = lambda n: os.path.join(dd, n)
    import pyarrow.parquet as pq
    _names = pq.ParquetFile(p("fs_parlay_legs.parquet")).schema.names
    _keep = [c for c in _names if c in set(FEAT_NUM + ["leg_id", "sport", "season", "date", "gid", "entity", "player_key", "market",
             "side", "line", "alt_dist", "ask", "fair", "hit", "price_source", "f_p_model"])]
    legs = pd.read_parquet(p("fs_parlay_legs.parquet"), columns=_keep)
    for c in legs.columns:
        if legs[c].dtype == np.float64:
            legs[c] = legs[c].astype(np.float32)
    legs = _std(legs)
    legs["gid"] = legs["sport"] + "|" + legs["gid"].astype(str)
    legs["source"] = "fs_parlay_legs"
    legs = legs[legs.sport.isin(CORE) & legs.hit.notna() & legs.ask.notna()].copy()
    src["fs_parlay_legs"] = legs
    log("fs_parlay_legs", legs.shape, legs.sport.value_counts().to_dict())

    fp = p("fs_parlay_forward_legs.parquet")
    if os.path.exists(fp):
        fw = _std(pd.read_parquet(fp))
        fw["gid"] = fw["sport"] + "|" + fw["gid"].astype(str)
        fw["source"] = "forward_2026_27"
        fw = fw[fw.sport.isin(CORE) & fw.hit.notna()].copy()
        src["forward"] = fw
        log("forward", fw.shape, fw.sport.value_counts().to_dict())

    fp = p("mlb_wf_legs.parquet")
    if os.path.exists(fp):
        m = pd.read_parquet(fp)
        parts = m["g"].astype(str).str.split("|")
        mlb = pd.DataFrame({
            "sport": "MLB", "date": pd.to_datetime(parts.str[0]), "gid": "MLB|" + m["g"].astype(str),
            "entity": m["g"].astype(str), "player_key": m["c"].astype(str), "market": "mlb_" + m["c"].astype(str),
            "side": "YES", "line": np.nan, "alt_dist": np.nan, "ask": m["p0"].astype(float),
            "fair": m["p0"].astype(float), "hit": m["y"].astype(float), "f_p_model": m["p1"].astype(float),
            "season": m["s"].astype(str), "price_source": "mlb_wf_" + m["bk"].astype(str), "source": "mlb_wf_legs"})
        mlb = mlb[mlb.hit.notna() & mlb.ask.notna()]
        src["mlb"] = mlb
        log("mlb", mlb.shape)

    fp = p("ncaaf_oof.parquet")
    if os.path.exists(fp):
        n = pd.read_parquet(fp)
        nc = pd.DataFrame({
            "sport": "NCAAF", "date": pd.to_datetime(n["sd"]), "gid": "NCAAF|" + n["e"].astype(str),
            "entity": n["id"].astype(str), "player_key": n["id"].astype(str),
            "market": "ncaaf_" + n["mk"].astype(str) + "_" + n["rg"].astype(str), "side": "YES",
            "line": n["k"].astype(float), "alt_dist": np.nan, "ask": n["p0"].astype(float),
            "fair": n["p0"].astype(float), "hit": n["y"].astype(float), "f_p_model": n["p1"].astype(float),
            "f_mean": n["mu"].astype(float), "season": "2026", "price_source": "ncaaf_oof_" + n["grp"].astype(str),
            "source": "ncaaf_oof"})
        nc = nc[nc.hit.notna() & nc.ask.notna()]
        src["ncaaf"] = nc
        log("ncaaf", nc.shape)

    fp = p("fs_nhl_dataset.parquet")
    if os.path.exists(fp):
        import pyarrow.parquet as pq
        want = ["gid", "pid", "date", "season", "n_prior", "y_points", "y_sog", "toi_prior", "pp_toi_prior", "pp_share_prior",
                "toi_prior3", "toi_trend", "pp_share_trend", "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
                "point_rate60_prior3", "point_rate60_career", "sog_rate60_prior", "sog_rate60_prior3", "sog_rate60_career",
                "close_tot", "close_p_ml", "team_gf10", "team_ga10", "opp_team_ga10", "opp_team_gf10", "rest", "b2b",
                "three_in_four", "travel_km", "home", "backup", "opp_backup", "pos_D", "goal_rate60_prior3"]
        have = set(pq.ParquetFile(fp).schema.names)
        h = pd.read_parquet(fp, columns=[c for c in dict.fromkeys(want) if c in have])
        h = h[h["n_prior"].fillna(0) >= 5].copy()
        base = pd.DataFrame({
            "sport": "NHL", "date": pd.to_datetime(h["date"]), "gid": "NHLDS|" + h["gid"].astype(str),
            "entity": h["pid"].astype(str), "player_key": h["pid"].astype(str), "season": h["season"].astype(str),
            "side": "YES", "price_source": "nhl_dataset_baserate", "source": "fs_nhl_dataset"})
        for c in ["toi_prior", "pp_toi_prior", "pp_share_prior", "toi_prior3", "toi_trend", "pp_share_trend",
                  "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior", "point_rate60_prior3",
                  "point_rate60_career", "sog_rate60_prior", "sog_rate60_prior3", "sog_rate60_career",
                  "close_tot", "close_p_ml", "team_gf10", "team_ga10", "opp_team_ga10", "opp_team_gf10",
                  "rest", "b2b", "three_in_four", "travel_km", "home", "n_prior", "backup", "opp_backup",
                  "pos_D", "goal_rate60_prior3"]:
            if c in h: base["h_" + c] = pd.to_numeric(h[c], errors="coerce").values
        toi = pd.to_numeric(h["toi_prior"], errors="coerce").fillna(0).values / 60.0
        rows = []
        for mk, ycol, thr, rate in [("nhl_points_2plus", "y_points", 2, "point_rate60_prior"),
                                    ("nhl_sog_4plus", "y_sog", 4, "sog_rate60_prior")]:
            r = base.copy()
            r["market"] = mk
            r["line"] = float(thr)
            r["hit"] = (pd.to_numeric(h[ycol], errors="coerce").values >= thr).astype(float)
            lam = pd.to_numeric(h[rate], errors="coerce").fillna(0).values * toi
            r["f_mean"] = lam
            # Poisson right-tail prior probability P(X >= thr)
            from scipy.stats import poisson
            r["f_p_model"] = poisson.sf(thr - 1, np.clip(lam, 1e-3, None))
            r["alt_dist"] = np.nan
            rows.append(r)
        nhl = pd.concat(rows, ignore_index=True)
        nhl = nhl[nhl.hit.notna()]
        nhl["ask"] = nhl["f_p_model"].astype(float)
        nhl["fair"] = nhl["ask"]
        src["nhl_ds"] = nhl
        log("nhl_ds breakouts", nhl.shape, nhl.groupby("market").hit.mean().round(4).to_dict())
    return src

def add_common(df):
    df = df.copy()
    ask = df["ask"].astype(float)
    df["ask"] = ask
    fair = df["fair"].astype(float) if "fair" in df else ask
    df["fair"] = fair.fillna(ask)
    a = ask.clip(1e-3, 1 - 1e-3)
    df["logit_ask"] = np.log(a / (1 - a))
    f = df["fair"].clip(1e-3, 1 - 1e-3)
    df["logit_fair"] = np.log(f / (1 - f))
    df["is_yes"] = (df["side"] == "YES").astype(np.float32)
    for c in ["line", "alt_dist", "f_mean", "f_sd"]:
        if c not in df: df[c] = np.nan
    mean = df["f_mean"].astype(float); sd = df["f_sd"].astype(float); line = df["line"].astype(float)
    cush = np.where(df["is_yes"] == 1, mean - line, line - mean)
    df["cushion_sd"] = cush / sd.replace(0, np.nan)
    df["line_minus_mean"] = line - mean
    df["payout_mult"] = 1.0 / a
    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["dstr"] = df["date"].dt.strftime("%Y-%m-%d")
    return df

def right_tail_masks(df):
    yes = df["side"].values == "YES"
    prop = df["market"].isin(PROP_MARKETS).values
    line = df["line"].astype(float).values; mean = df["f_mean"].astype(float).values
    alt = df["alt_dist"].astype(float).values; ask = df["ask"].astype(float).values
    src = df["source"].values
    rt = yes & prop & (line > mean) & (alt >= 1) & np.isfinite(mean)
    # forward file has no f_mean: YES alt (alt_dist>=1) priced as the underdog side of the alt (ask < 0.5)
    fwd = src == "forward_2026_27"
    rt = rt | (fwd & yes & prop & (alt >= 1) & (ask < 0.5))
    longshot = yes & (ask >= 0.15) & (ask < 0.60) & (prop | np.isin(src, ["ncaaf_oof"]))
    nhl_break = src == "fs_nhl_dataset"
    ncaaf_alt = (src == "ncaaf_oof") & (ask < 0.5)
    mlb_low = (src == "mlb_wf_legs") & (ask < 0.85)
    return {"right_tail_breakout": rt, "longshot_alt_yes_15_60": longshot, "nhl_player_breakout": nhl_break,
            "ncaaf_alt_longshot": ncaaf_alt, "mlb_lower_floor_lt85": mlb_low,
            "any_right_tail": rt | longshot | nhl_break | ncaaf_alt}

# ----------------------------------------------------------------------------- models
class Feat:
    def __init__(self, cols_num, cols_cat):
        self.cols_num = cols_num; self.cols_cat = cols_cat; self.maps = {}; self.med = None; self.mu = None; self.sd = None
    def fit(self, df):
        for c in self.cols_cat:
            vals = df[c].astype(str).unique().tolist()
            self.maps[c] = {v: i + 1 for i, v in enumerate(sorted(vals))}
        X = self._num(df)
        self.med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med)
        self.mu = Xi.mean(0); self.sd = Xi.std(0) + 1e-6
        return self
    def _num(self, df):
        return np.column_stack([pd.to_numeric(df[c], errors="coerce").astype(np.float64).values if c in df else np.full(len(df), np.nan) for c in self.cols_num])
    def num(self, df):
        X = self._num(df)
        X = np.where(np.isfinite(X), X, self.med)
        return X.astype(np.float32)
    def num_std(self, df):
        return ((self.num(df) - self.mu) / self.sd).astype(np.float32)
    def cat(self, df):
        return np.column_stack([df[c].astype(str).map(self.maps[c]).fillna(0).astype(np.int64).values for c in self.cols_cat])
    def cards(self):
        return [len(self.maps[c]) + 1 for c in self.cols_cat]
    def tab(self, df):
        return np.hstack([self.num(df), self.cat(df).astype(np.float32)])

def train_torch(F, tr, ytr, device, epochs, seed=0, va=None, yva=None):
    import torch, torch.nn as nn
    torch.manual_seed(seed)
    cards = F.cards()
    class MLP(nn.Module):
        def __init__(self):
            super().__init__()
            self.embs = nn.ModuleList([nn.Embedding(c, min(8, int(c ** 0.5) + 1)) for c in cards])
            d = len(F.cols_num) + sum(e.embedding_dim for e in self.embs)
            self.net = nn.Sequential(nn.Linear(d, 256), nn.SiLU(), nn.BatchNorm1d(256), nn.Dropout(0.15),
                                     nn.Linear(256, 128), nn.SiLU(), nn.BatchNorm1d(128), nn.Dropout(0.1),
                                     nn.Linear(128, 64), nn.SiLU(), nn.Linear(64, 1))
        def forward(self, xn, xc):
            e = [emb(xc[:, i]) for i, emb in enumerate(self.embs)]
            return self.net(torch.cat([xn] + e, 1)).squeeze(1)
    model = MLP().to(device)
    Xn = torch.tensor(F.num_std(tr), device=device); Xc = torch.tensor(F.cat(tr), device=device)
    Y = torch.tensor(np.asarray(ytr, np.float32), device=device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    n = len(Y); bs = 8192 if n > 20000 else 2048
    steps = epochs * math.ceil(n / bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=max(steps, 1))
    lossf = nn.BCEWithLogitsLoss()
    best = None; best_ll = float("inf"); bad = 0
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n, device=device)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            if len(idx) < 2: continue
            opt.zero_grad()
            loss = lossf(model(Xn[idx], Xc[idx]), Y[idx])
            loss.backward(); opt.step()
            if sched.last_epoch < sched.total_steps - 1: sched.step()
        if va is not None and len(va) > 0:
            pv = predict_torch(model, F, va, device)
            ll = logloss(yva, pv)
            if ll < best_ll - 1e-5:
                best_ll = ll; bad = 0
                best = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= 3: break
    if best is not None: model.load_state_dict(best)
    return model

def predict_torch(model, F, df, device):
    import torch
    model.eval()
    out = []
    with torch.no_grad():
        Xn = F.num_std(df); Xc = F.cat(df)
        for i in range(0, len(df), 200000):
            xn = torch.tensor(Xn[i:i + 200000], device=device); xc = torch.tensor(Xc[i:i + 200000], device=device)
            out.append(torch.sigmoid(model(xn, xc)).float().cpu().numpy())
    return np.concatenate(out) if out else np.zeros(0)

def train_xgb(F, tr, ytr, gpu, va=None, yva=None, rounds=600, seed=0):
    import xgboost as xgb
    params = dict(objective="binary:logistic", eval_metric="logloss", tree_method="hist", max_depth=6,
                  learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, min_child_weight=20, reg_lambda=2.0,
                  seed=seed, nthread=os.cpu_count())
    if gpu: params["device"] = "cuda"
    dtr = xgb.DMatrix(F.tab(tr), label=np.asarray(ytr, float))
    if va is not None and len(va) > 50:
        dva = xgb.DMatrix(F.tab(va), label=np.asarray(yva, float))
        bst = xgb.train(params, dtr, rounds, evals=[(dva, "va")], early_stopping_rounds=40, verbose_eval=False)
    else:
        bst = xgb.train(params, dtr, max(50, rounds // 3), verbose_eval=False)
    return bst

def predict_xgb(bst, F, df):
    import xgboost as xgb
    if len(df) == 0: return np.zeros(0)
    return bst.predict(xgb.DMatrix(F.tab(df)))

def train_cat(F, tr, ytr, gpu, va=None, yva=None, iters=800, seed=0):
    from catboost import CatBoostClassifier
    kw = dict(iterations=iters, depth=6, learning_rate=0.06, loss_function="Logloss", random_seed=seed,
              verbose=False, allow_writing_files=False, l2_leaf_reg=4.0)
    if gpu: kw.update(task_type="GPU", devices="0")
    else: kw.update(thread_count=os.cpu_count())
    m = CatBoostClassifier(**kw)
    if va is not None and len(va) > 50:
        m.fit(F.tab(tr), np.asarray(ytr, int), eval_set=(F.tab(va), np.asarray(yva, int)), early_stopping_rounds=50)
    else:
        m.set_params(iterations=max(60, iters // 3)); m.fit(F.tab(tr), np.asarray(ytr, int))
    return m

def fit_predict_all(F, tr, te, device, gpu, epochs, seed=0):
    """Train on tr (last 10% of time as validation), predict te. Returns dict model->p."""
    tr = tr.sort_values("date")
    cut = tr["date"].quantile(0.9)
    trn = tr[tr.date < cut]; va = tr[tr.date >= cut]
    if len(trn) < 500 or len(va) < 100:
        trn = tr; va = None
    ytr = trn.hit.values; yva = va.hit.values if va is not None else None
    preds = {}
    t = time.time()
    m = train_torch(F, trn, ytr, device, epochs, seed, va, yva)
    preds["torch_mlp"] = predict_torch(m, F, te, device)
    t1 = time.time()
    try:
        b = train_xgb(F, trn, ytr, gpu, va, yva, seed=seed)
        preds["xgboost"] = predict_xgb(b, F, te)
    except Exception as e:
        log("xgb failed", e); preds["xgboost"] = preds["torch_mlp"]
    t2 = time.time()
    try:
        c = train_cat(F, trn, ytr, gpu, va, yva, seed=seed)
        preds["catboost"] = c.predict_proba(F.tab(te))[:, 1] if len(te) else np.zeros(0)
    except Exception as e:
        log("catboost failed", e); preds["catboost"] = preds["torch_mlp"]
    t3 = time.time()
    # market-aware blend: average in logit space with market ask (shrink model toward market)
    stack = np.mean([preds["torch_mlp"], preds["xgboost"], preds["catboost"]], axis=0)
    preds["ensemble"] = stack
    la = te["logit_ask"].values
    ls = np.log(clip(stack) / (1 - clip(stack)))
    preds["ensemble_mkt_blend"] = 1 / (1 + np.exp(-(0.5 * ls + 0.5 * la)))
    return preds, {"torch_s": round(t1 - t, 1), "xgb_s": round(t2 - t1, 1), "cat_s": round(t3 - t2, 1)}

MODELS = ["ask", "torch_mlp", "xgboost", "catboost", "ensemble", "ensemble_mkt_blend"]

# ----------------------------------------------------------------------------- stage A
def stage_a(src, out, device, gpu, smoke):
    ck = os.path.join(out, "ckpt_stage_a.parquet")
    meta_ck = os.path.join(out, "ckpt_stage_a_meta.json")
    if os.path.exists(ck) and os.path.exists(meta_ck):
        log("stage A: resume from checkpoint")
        return pd.read_parquet(ck), json.load(open(meta_ck))
    legs = src["fs_parlay_legs"]
    frames = [legs] + [src[k] for k in ["mlb", "ncaaf", "nhl_ds"] if k in src]
    if smoke:
        frames = [f.sample(min(len(f), 25000), random_state=0) for f in frames]
    hist = pd.concat(frames, ignore_index=True, sort=False)
    del frames
    log("stage A concat", hist.shape)
    hist = add_common(hist)
    log("stage A common", hist.shape)
    hist = hist[hist.sport.isin(CORE)].copy()
    num_cols = ["logit_ask", "logit_fair", "is_yes", "line", "alt_dist", "cushion_sd", "line_minus_mean", "payout_mult"] + \
               [c for c in FEAT_NUM if c in hist.columns and c not in ("line", "alt_dist")] + \
               [c for c in hist.columns if c.startswith("h_")]
    num_cols = list(dict.fromkeys(num_cols))
    cat_cols = ["sport", "market", "side", "price_source", "source"]
    for c in cat_cols:
        hist[c] = hist[c].astype(str)
    F = Feat(num_cols, cat_cols).fit(hist)
    months = sorted(hist.loc[hist.source == "fs_parlay_legs", "month"].unique())
    # expanding monthly walk-forward; first test month = month where >= 35% of history precedes it
    start_idx = max(3, int(len(months) * 0.35))
    test_months = months[start_idx:]
    if smoke: test_months = test_months[-2:]
    epochs = 3 if smoke else 14
    log("stage A months", months, "test", test_months, "features", len(num_cols))
    oos = []
    fold_info = []
    keep = ["sport", "market", "side", "date", "dstr", "gid", "month", "ask", "fair", "hit", "source", "line",
            "alt_dist", "f_mean", "f_sd", "entity", "player_key"]
    for mth in test_months:
        te_mask = (hist.month == mth)
        tr = hist[(hist.month < mth)]
        # time cutoff: strictly earlier dates
        tstart = hist.loc[te_mask, "date"].min()
        tr = tr[tr.date < tstart]
        te = hist[te_mask & (hist.date >= tstart)]
        if len(te) == 0 or len(tr) < 1000: continue
        t = time.time()
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in keep if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = v
        o["split"] = "walkforward_oos"
        oos.append(o)
        fold_info.append({"month": mth, "train_rows": int(len(tr)), "test_rows": int(len(te)), "secs": round(time.time() - t, 1), **tt})
        log(f"fold {mth}: train {len(tr)} test {len(te)} in {time.time()-t:.1f}s", tt)
    # forward holdout: train on all history strictly before the forward start
    if "forward" in src:
        fw = add_common(src["forward"])
        fw = fw[fw.sport.isin(CORE) & fw.ask.notna()].copy()
        for c in cat_cols: fw[c] = fw[c].astype(str)
        fstart = fw.date.min()
        tr = hist[hist.date < fstart]
        # include earlier-season rows only; nhl_ds 2026-27 rows after fstart excluded automatically
        t = time.time()
        preds, tt = fit_predict_all(F, tr, fw, device, gpu, epochs)
        o = fw[[c for c in keep if c in fw.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = v
        o["split"] = "forward_2026_27"
        oos.append(o)
        fold_info.append({"month": "forward_2026_27", "train_rows": int(len(tr)), "test_rows": int(len(fw)), "secs": round(time.time() - t, 1), **tt})
        log(f"forward holdout: train {len(tr)} test {len(fw)} in {time.time()-t:.1f}s")
    # NCAAF / MLB out-of-time tail: last 30% of dates as holdout (single fold), if not already covered by monthly folds
    oos = pd.concat(oos, ignore_index=True)
    for s_name, skey in [("ncaaf", "NCAAF"), ("mlb", "MLB")]:
        if skey in set(oos.sport): continue
        if s_name not in src: continue
        d = add_common(src[s_name])
        for c in cat_cols:
            if c not in d: d[c] = "na"
            d[c] = d[c].astype(str)
        cut = d.date.quantile(0.6)
        tr = d[d.date < cut]; te = d[d.date >= cut]
        if len(tr) < 500 or len(te) < 100: continue
        preds, tt = fit_predict_all(F, tr, te, device, gpu, epochs)
        o = te[[c for c in keep if c in te.columns]].copy()
        o["p_ask"] = o["ask"].values
        for k, v in preds.items(): o["p_" + k] = v
        o["split"] = "walkforward_oos"
        oos = pd.concat([oos, o], ignore_index=True)
        fold_info.append({"month": f"{skey}_late_holdout", "train_rows": int(len(tr)), "test_rows": int(len(te)), **tt})
    oos.to_parquet(ck, index=False)
    meta = {"folds": fold_info, "features_num": num_cols, "features_cat": cat_cols}
    jdump(meta, meta_ck)
    return oos, meta

def eval_segment(o, mask, label):
    s = o[mask]
    res = {"segment": label, "n": int(len(s))}
    if len(s) < 30:
        return res
    y = s.hit.values.astype(float)
    res["models"] = {}
    for m in MODELS:
        p = s["p_" + m].values.astype(float)
        res["models"][m] = {"brier": round(brier(y, p), 5), "logloss": round(logloss(y, p), 5),
                            "mean_pred": round(float(np.mean(p)), 4), "hit_rate": round(float(y.mean()), 4)}
    res["brier_gain_vs_ask"] = {m: round(res["models"]["ask"]["brier"] - res["models"][m]["brier"], 5) for m in MODELS}
    res["logloss_gain_vs_ask"] = {m: round(res["models"]["ask"]["logloss"] - res["models"][m]["logloss"], 5) for m in MODELS}
    # selection: legs where model says EV > threshold (model p - ask - fee > thr)
    fee = 0.07 * s.ask.values * (1 - s.ask.values)  # Kalshi taker fee approx per contract
    res["selection"] = {}
    for m in MODELS[1:]:
        p = s["p_" + m].values.astype(float)
        for thr in [0.0, 0.02, 0.05]:
            sel = (p - s.ask.values - fee) > thr
            if sel.sum() < 10:
                res["selection"][f"{m}|edge>{thr:.2f}"] = {"n": int(sel.sum())}
                continue
            ev = y[sel] - s.ask.values[sel] - fee[sel]
            roi = ev / (s.ask.values[sel] + fee[sel])
            tg = clustered_t(ev, s.gid.values[sel]); td = clustered_t(ev, s.dstr.values[sel])
            base_ev = float(np.mean(y - s.ask.values - fee))
            res["selection"][f"{m}|edge>{thr:.2f}"] = {
                "n": int(sel.sum()), "hit_rate": round(float(y[sel].mean()), 4), "mean_ask": round(float(s.ask.values[sel].mean()), 4),
                "ev_per_contract_after_fee": round(float(ev.mean()), 5), "roi_after_fee": round(float(roi.mean()), 4),
                "segment_base_ev_after_fee": round(base_ev, 5), "ev_delta_vs_segment": round(float(ev.mean()) - base_ev, 5),
                "t_game_clustered": tg.get("t"), "games": tg.get("clusters"),
                "t_date_clustered": td.get("t"), "dates": td.get("clusters")}
    return res

def stage_a_eval(oos):
    masks = right_tail_masks(oos)
    for k, v in masks.items(): oos[k] = v
    results = {}
    cands = []
    for split in ["walkforward_oos", "forward_2026_27"]:
        os_ = oos[oos.split == split]
        if len(os_) == 0: continue
        results[split] = {}
        for seg in ["any_right_tail", "right_tail_breakout", "longshot_alt_yes_15_60", "nhl_player_breakout", "ncaaf_alt_longshot", "mlb_lower_floor_lt85"]:
            for sport in ["ALL"] + CORE:
                m = os_[seg].values.copy()
                if sport != "ALL": m &= (os_.sport.values == sport)
                if m.sum() < 30: continue
                r = eval_segment(os_, m, f"{seg}|{sport}")
                r["shadow_only"] = sport in SHADOW
                results[split][f"{seg}|{sport}"] = r
                for key, sel in r.get("selection", {}).items():
                    if sel.get("n", 0) < 30: continue
                    tg, td = sel.get("t_game_clustered"), sel.get("t_date_clustered")
                    cands.append({"split": split, "segment": seg, "sport": sport, "rule": key, "shadow_only": sport in SHADOW,
                                  **{k: sel.get(k) for k in ["n", "hit_rate", "mean_ask", "ev_per_contract_after_fee", "roi_after_fee",
                                                             "ev_delta_vs_segment", "t_game_clustered", "t_date_clustered", "games", "dates"]}})
    # promotion: same rule clears min(game,date) clustered t >= 3 on walk-forward OOS AND on forward holdout (if sport present there)
    promo = []
    wf = {(c["segment"], c["sport"], c["rule"]): c for c in cands if c["split"] == "walkforward_oos"}
    fw = {(c["segment"], c["sport"], c["rule"]): c for c in cands if c["split"] == "forward_2026_27"}
    for k, c in wf.items():
        tmin_wf = min([t for t in [c["t_game_clustered"], c["t_date_clustered"]] if t is not None], default=None)
        f = fw.get(k)
        tmin_fw = min([t for t in [f["t_game_clustered"], f["t_date_clustered"]] if t is not None], default=None) if f else None
        fwd_available = f is not None
        passes = (tmin_wf is not None and tmin_wf >= 3.0 and c["ev_per_contract_after_fee"] > 0 and
                  ((tmin_fw is not None and tmin_fw >= 3.0 and f["ev_per_contract_after_fee"] > 0) if fwd_available else False))
        promo.append({"segment": k[0], "sport": k[1], "rule": k[2], "shadow_only": c["shadow_only"],
                      "wf_ev_after_fee": c["ev_per_contract_after_fee"], "wf_roi": c["roi_after_fee"], "wf_n": c["n"],
                      "wf_t_min_clustered": tmin_wf, "forward_available": fwd_available,
                      "forward_ev_after_fee": f["ev_per_contract_after_fee"] if f else None,
                      "forward_n": f["n"] if f else None, "forward_t_min_clustered": tmin_fw,
                      "clears_t3_gate": bool(passes and not c["shadow_only"]),
                      "note": ("NCAAB shadow-only: cannot be promoted" if c["shadow_only"] else
                               ("" if fwd_available else "no forward-holdout rows for this sport/segment: gate requires forward confirmation"))})
    promo.sort(key=lambda r: (-(r["wf_t_min_clustered"] or -99)))
    cands.sort(key=lambda r: (-(min([t for t in [r["t_game_clustered"], r["t_date_clustered"]] if t is not None], default=-99))))
    return results, cands, promo

# ----------------------------------------------------------------------------- correlations
TEAMISH = TEAM_MARKETS

def leg_kind(market, series=None):
    m = str(market).lower()
    if m in TEAMISH or any(k in m for k in ["spread", "total", "game", "ml"]):
        return "team"
    return "player"

def parse_event_from_ticker(t):
    try:
        return str(t).split("-")[1]
    except Exception:
        return None

def load_real_combo_legs(dd):
    frames = []
    fp = os.path.join(dd, "legs_all.jsonl")
    if os.path.exists(fp):
        rows = []
        with open(fp) as f:
            for line in f:
                try: rows.append(json.loads(line))
                except Exception: pass
        d = pd.DataFrame(rows)
        d = d[d.result.isin(["hit", "miss"])].copy()
        d["sport"] = d.sport.astype(str).str.lower().map(SPORT_MAP)
        d = d[d.sport.isin(CORE)]
        ev = d["event_id"].astype(str).where(d["event_id"].notna(), d["ticker"].map(parse_event_from_ticker))
        out = pd.DataFrame({"ticket": d["combo"].astype(str), "sport": d["sport"], "date": pd.to_datetime(d["slate_date"].fillna(d["date"]), errors="coerce"),
                            "event": ev.astype(str), "kind": [leg_kind(m) for m in d["market"].astype(str)],
                            "side": d["side"].astype(str).str.upper(), "ask": pd.to_numeric(d["ask"], errors="coerce"),
                            "p_model": pd.to_numeric(d["cal_p"], errors="coerce").fillna(pd.to_numeric(d["model_p"], errors="coerce")),
                            "hit": (d["result"] == "hit").astype(float), "src": "legs_all"})
        frames.append(out)
    fp = os.path.join(dd, "kalshi_combo_legs.parquet")
    if os.path.exists(fp):
        d = pd.read_parquet(fp)
        d = d[d.outcome.isin(["hit", "miss"])].copy()
        d["sport"] = d.sport.astype(str).str.upper().replace({"CBB": "NCAAB"})
        d = d[d.sport.isin(CORE)]
        pm = pd.to_numeric(d["cal_p"], errors="coerce").fillna(pd.to_numeric(d["model_p"], errors="coerce")).fillna(pd.to_numeric(d["placement_p_alt"], errors="coerce"))
        out = pd.DataFrame({"ticket": d["ticker"].astype(str), "sport": d["sport"], "date": pd.to_datetime(d["graded_at"].astype(str).str[:10], errors="coerce"),
                            "event": d["market_ticker"].map(parse_event_from_ticker).astype(str), "kind": [leg_kind(s) for s in d["series"].astype(str)],
                            "side": d["side"].astype(str).str.upper(), "ask": pd.to_numeric(d["side_ask"], errors="coerce"),
                            "p_model": pm, "hit": (d["outcome"] == "hit").astype(float), "src": "kalshi_combo_legs"})
        frames.append(out)
    if not frames: return pd.DataFrame()
    r = pd.concat(frames, ignore_index=True)
    r = r.drop_duplicates(["ticket", "sport", "event", "kind", "side", "ask", "hit"])
    r["ask"] = r["ask"].fillna(r["p_model"])
    r = r[r.ask.notna()]
    return r

def pair_type(same_event, same_sport, k1, k2):
    if same_event:
        if k1 == "player" and k2 == "player": return "same_game_dual_props"
        if k1 == "team" and k2 == "team": return "same_game_team_team"
        return "same_game_player_team"
    if same_sport: return "cross_game_same_slate"
    return "cross_sport"

def estimate_correlations(hist_legs, real, rng, max_pairs_per_group=4000):
    """Residual (hit - p) Pearson correlations by pair type, per sport and pooled."""
    recs = []
    # historical graded legs: use market ask as p (market-implied residual)
    h = hist_legs[["sport", "gid", "dstr", "market", "ask", "hit"]].dropna(subset=["ask", "hit"]).copy()
    h["kind"] = [leg_kind(m) for m in h.market]
    h["r"] = h.hit.astype(float) - h.ask.astype(float)
    def sample_within(groups, same_event, cross_sport_mode=False):
        out = []
        for key, g in groups:
            n = len(g)
            if n < 2: continue
            k = min(max_pairs_per_group, n * (n - 1) // 2)
            i = rng.integers(0, n, k); j = rng.integers(0, n, k)
            ok = i != j
            i, j = i[ok], j[ok]
            if len(i) == 0: continue
            gi = g.iloc[i]; gj = g.iloc[j]
            out.append(pd.DataFrame({"r1": gi.r.values, "r2": gj.r.values, "s1": gi.sport.values, "s2": gj.sport.values,
                                     "k1": gi.kind.values, "k2": gj.kind.values,
                                     "same_event": same_event if not isinstance(same_event, str) else (gi.gid.values == gj.gid.values)}))
        return pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    w_game = sample_within(h.groupby("gid"), True)
    w_date = sample_within(h.groupby(["sport", "dstr"]), "gid")
    # cross-sport same date
    xs = []
    for dte, g in h.groupby("dstr"):
        if g.sport.nunique() < 2: continue
        n = len(g); k = min(1500, n)
        i = rng.integers(0, n, k); j = rng.integers(0, n, k)
        gi = g.iloc[i]; gj = g.iloc[j]
        ok = gi.sport.values != gj.sport.values
        xs.append(pd.DataFrame({"r1": gi.r.values[ok], "r2": gj.r.values[ok], "s1": gi.sport.values[ok], "s2": gj.sport.values[ok],
                                "k1": gi.kind.values[ok], "k2": gj.kind.values[ok], "same_event": False}))
    x_sport = pd.concat(xs, ignore_index=True) if xs else pd.DataFrame()
    parts = []
    for dfp, srcname in [(w_game, "hist"), (w_date, "hist"), (x_sport, "hist")]:
        if len(dfp) == 0: continue
        dfp = dfp.copy(); dfp["src"] = srcname
        parts.append(dfp)
    # real Kalshi combo legs: residuals vs calibrated model p (fallback ask); same ticket = same slate
    if len(real):
        rr = real.copy()
        rr["p"] = rr.p_model.fillna(rr.ask)
        rr["r"] = rr.hit - rr.p
        rp = []
        for tk, g in rr.groupby("ticket"):
            n = len(g)
            if n < 2: continue
            k = min(3000, n * (n - 1) // 2)
            i = rng.integers(0, n, k); j = rng.integers(0, n, k)
            ok = i != j; i, j = i[ok], j[ok]
            gi = g.iloc[i]; gj = g.iloc[j]
            rp.append(pd.DataFrame({"r1": gi.r.values, "r2": gj.r.values, "s1": gi.sport.values, "s2": gj.sport.values,
                                    "k1": gi.kind.values, "k2": gj.kind.values, "same_event": gi.event.values == gj.event.values}))
        if rp:
            rp = pd.concat(rp, ignore_index=True); rp["src"] = "real_kalshi_combos"
            parts.append(rp)
    P = pd.concat(parts, ignore_index=True)
    P["ptype"] = [pair_type(bool(a), s1 == s2, k1, k2) for a, s1, s2, k1, k2 in zip(P.same_event, P.s1, P.s2, P.k1, P.k2)]
    def corr(dfp):
        if len(dfp) < 30: return None, len(dfp)
        a, b = dfp.r1.values, dfp.r2.values
        # symmetric: correlation of paired residuals
        c = np.corrcoef(np.concatenate([a, b]), np.concatenate([b, a]))[0, 1]
        return float(c), len(dfp)
    table = {}
    for srcname in P.src.unique():
        table[srcname] = {}
        for pt in ["same_game_dual_props", "same_game_player_team", "same_game_team_team", "cross_game_same_slate", "cross_sport"]:
            sub = P[(P.src == srcname) & (P.ptype == pt)]
            c, n = corr(sub)
            row = {"pooled": {"rho": None if c is None else round(c, 4), "pairs": int(n)}}
            for sp in CORE:
                ss = sub[(sub.s1 == sp) & (sub.s2 == sp)] if pt != "cross_sport" else sub[(sub.s1 == sp) | (sub.s2 == sp)]
                c2, n2 = corr(ss)
                row[sp] = {"rho": None if c2 is None else round(c2, 4), "pairs": int(n2)}
            table[srcname][pt] = row
    return table, P

def choose_rho(table):
    """Pick simulation correlations: prefer real Kalshi combos when >= 500 pairs, else historical; shrink extremes."""
    defaults = {"same_game_dual_props": 0.10, "same_game_player_team": 0.08, "same_game_team_team": 0.15,
                "cross_game_same_slate": 0.01, "cross_sport": 0.0}
    out = {"pooled": {}, "by_sport": {s: {} for s in CORE}, "source": {}}
    for pt, dflt in defaults.items():
        chosen, src = None, "default"
        for s_name in ["real_kalshi_combos", "hist"]:
            cell = table.get(s_name, {}).get(pt, {}).get("pooled")
            if cell and cell["rho"] is not None and cell["pairs"] >= 500:
                chosen, src = cell["rho"], s_name; break
        if chosen is None: chosen = dflt
        out["pooled"][pt] = float(np.clip(chosen, -0.2, 0.6))
        out["source"][pt] = src
        for sp in CORE:
            v = None
            for s_name in ["real_kalshi_combos", "hist"]:
                cell = table.get(s_name, {}).get(pt, {}).get(sp)
                if cell and cell["rho"] is not None and cell["pairs"] >= 500:
                    v = cell["rho"]; break
            out["by_sport"][sp][pt] = float(np.clip(v if v is not None else out["pooled"][pt], -0.2, 0.6))
    return out

def tail_dependence(rho, df):
    from scipy.stats import t as tdist
    if df is None or np.isinf(df): return 0.0
    if rho >= 1: return 1.0
    x = -math.sqrt((df + 1) * (1 - rho) / (1 + rho))
    return float(2 * tdist.cdf(x, df + 1))

# ----------------------------------------------------------------------------- GPU copula MC
class TCdf:
    def __init__(self, df, device):
        import torch
        from scipy.stats import t as tdist
        grid = np.concatenate([-np.geomspace(1e-3, 80, 4000)[::-1], [0.0], np.geomspace(1e-3, 80, 4000)])
        vals = tdist.cdf(grid, df)
        self.x = torch.tensor(grid, dtype=torch.float32, device=device)
        self.y = torch.tensor(vals, dtype=torch.float32, device=device)
    def __call__(self, z):
        import torch
        z = z.clamp(-80, 80)
        idx = torch.searchsorted(self.x, z.contiguous()).clamp(1, len(self.x) - 1)
        x0 = self.x[idx - 1]; x1 = self.x[idx]; y0 = self.y[idx - 1]; y1 = self.y[idx]
        w = (z - x0) / (x1 - x0)
        return y0 + w * (y1 - y0)

def nearest_pd_chol(C):
    C = (C + C.T) / 2
    for jit in [0, 1e-8, 1e-6, 1e-4, 1e-3, 1e-2]:
        try:
            return np.linalg.cholesky(C + jit * np.eye(len(C)))
        except np.linalg.LinAlgError:
            continue
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

def build_corr_matrix(legs_meta, rho):
    """legs_meta: list of (sport, game_id, kind)."""
    n = len(legs_meta)
    C = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            si, gi, ki = legs_meta[i]; sj, gj, kj = legs_meta[j]
            pt = pair_type(gi == gj, si == sj, ki, kj)
            if si == sj:
                r = rho["by_sport"].get(si, rho["pooled"]).get(pt, rho["pooled"][pt])
            else:
                r = rho["pooled"]["cross_sport"]
            C[i, j] = C[j, i] = r
    return C

def simulate_hits(C, df, p_legs, trials, device, seed, chunk=250000):
    """Return boolean hit matrix [trials, n_legs] on CPU (numpy bool)."""
    import torch
    n = len(p_legs)
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(seed)
    tcdf = TCdf(df, device) if (df is not None and np.isfinite(df)) else None
    outs = []
    done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        x = z @ L.T
        if tcdf is not None:
            w = torch.distributions.Chi2(float(df)).sample((b,)).to(device)
            x = x / torch.sqrt(w / df)[:, None]
            u = tcdf(x)
        else:
            u = torch.special.ndtr(x)
        outs.append((u <= p[None, :]).cpu().numpy())
        done += b
    return np.concatenate(outs, 0)

# ----------------------------------------------------------------------------- stage B
TARGETS = [50, 100, 250, 500, 1000]
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90]
LEG_COUNTS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 25, 28, 30, 35, 40]
HAIRCUTS = [0.60, 0.70, 0.80, 0.90, 1.00]
DFS = [3, 5, 8, 15, float("inf")]

def leg_pool(hist, real):
    """Empirical leg probability pools by sport for legs at/above each floor (market ask)."""
    pools = {}
    h = hist[["sport", "ask"]].dropna()
    for sp in CORE + ["ALL"]:
        a = h.ask.values if sp == "ALL" else h.ask.values[h.sport.values == sp]
        pools[sp] = {}
        for fl in FLOORS:
            v = a[a >= fl]
            pools[sp][fl] = v if len(v) >= 50 else a[a >= fl - 0.05]
    return pools

def ticket_leg_probs(pool, n, rng):
    if pool is None or len(pool) == 0: return None
    return rng.choice(pool, size=n, replace=True)

def structure_meta(structure, sports_mix, n, legs_per_game, rng):
    meta = []
    if structure == "independent":
        for i in range(n): meta.append((sports_mix[i % len(sports_mix)], f"g{i}", "player"))
        return meta
    if structure == "same_game_heavy":
        lpg = max(2, legs_per_game.get("same_game_heavy", 4))
    elif structure == "same_slate_diversified":
        lpg = 1
    else:  # kalshi_typical
        lpg = max(1, legs_per_game.get("kalshi_typical", 2))
    g = 0; cnt = 0
    for i in range(n):
        sp = sports_mix[i % len(sports_mix)] if structure != "cross_sport_mix" else sports_mix[i % len(sports_mix)]
        if structure == "same_slate_diversified":
            meta.append((sp, f"g{i}", "player")); continue
        meta.append((sp, f"{sp}_g{g}", "team" if (structure == "kalshi_typical" and cnt == 0 and rng.random() < 0.25) else "player"))
        cnt += 1
        if cnt >= lpg:
            g += 1; cnt = 0
    # keep games grouped by sport for cross-sport mixes
    return meta

def stage_b(src, out, device, trials, smoke, rho_choice, real, pools, legs_per_game, rng):
    import torch
    ck_dir = os.path.join(out, "ckpt_stage_b"); os.makedirs(ck_dir, exist_ok=True)
    mixes = {
        "NBA_only": ["NBA"], "NHL_only": ["NHL"], "NFL_only": ["NFL"], "MLB_only": ["MLB"],
        "NCAAF_only": ["NCAAF"], "NCAAB_only_shadow": ["NCAAB"],
        "NBA_NHL": ["NBA", "NHL"], "core_mixed": ["NBA", "NHL", "NFL", "NCAAF", "MLB"],
    }
    structures = ["independent", "same_slate_diversified", "kalshi_typical", "same_game_heavy"]
    if smoke:
        mixes = {"NBA_only": ["NBA"], "core_mixed": mixes["core_mixed"]}
        structures = ["independent", "kalshi_typical"]
    dfs = DFS if not smoke else [3, float("inf")]
    combos = [(mx, st, df) for mx in mixes for st in structures for df in dfs]
    per = max(2000 if smoke else 20000, int(math.ceil(trials / len(combos))))
    log(f"stage B: {len(combos)} copula configs x {per} trials = {len(combos)*per:,} trials total")
    rows = []
    total_done = 0
    max_legs = max(LEG_COUNTS)
    for ci, (mx, st, df) in enumerate(combos):
        tag = f"{mx}|{st}|{'inf' if np.isinf(df) else int(df)}"
        ckf = os.path.join(ck_dir, tag.replace("|", "__") + ".json")
        if os.path.exists(ckf):
            part = json.load(open(ckf)); rows.extend(part["rows"]); total_done += part["trials"]
            log(f"  resume {tag}")
            continue
        t = time.time()
        part_rows = []
        sports_mix = mixes[mx]
        for fl in FLOORS:
            # per-leg probabilities: sample from sport pool of legs with ask >= floor; ticket uses n legs
            # Build one max-length ticket template per floor with deterministic seed -> same template across copulas
            trng = np.random.default_rng(1000 + int(fl * 100))
            p_legs = []; meta = []
            base_meta = structure_meta(st, sports_mix, max_legs, legs_per_game, trng)
            for i, (sp, g, kind) in enumerate(base_meta):
                pool = pools.get(sp, {}).get(fl)
                if pool is None or len(pool) == 0: pool = pools["ALL"][fl]
                p_legs.append(float(trng.choice(pool)))
            p_legs = np.clip(np.array(p_legs), 0.01, 0.995)
            C = build_corr_matrix(base_meta, rho_choice)
            if st == "independent": C = np.eye(max_legs)
            H = simulate_hits(C, df, p_legs, per, device, seed=ci * 17 + int(fl * 100))
            cum_all = np.cumprod(H.astype(np.int8), axis=1)  # ticket of first k legs hits if all hit
            for n in LEG_COUNTS:
                joint = float(cum_all[:, n - 1].mean())
                indep = float(np.prod(p_legs[:n]))
                se = math.sqrt(max(joint * (1 - joint), 1e-12) / per)
                # realized leg hit rates
                part_rows.append({"mix": mx, "structure": st, "df": None if np.isinf(df) else int(df), "floor": fl, "n_legs": n,
                                  "trials": int(per), "joint_hit": joint, "joint_se": se, "indep_product": indep,
                                  "corr_uplift_ratio": (joint / indep) if indep > 0 else None,
                                  "mean_leg_p": float(p_legs[:n].mean()), "fair_mult_true": (1 / joint) if joint > 0 else None,
                                  "fair_mult_indep": (1 / indep) if indep > 0 else None,
                                  "n_games": len(set(m[1] for m in base_meta[:n])),
                                  "sports": "+".join(sorted(set(m[0] for m in base_meta[:n])))})
        jdump({"rows": clean(part_rows), "trials": per}, ckf)
        rows.extend(part_rows); total_done += per
        log(f"  [{ci+1}/{len(combos)}] {tag}: {per} trials in {time.time()-t:.1f}s (cum {total_done:,})")
    return pd.DataFrame(rows), total_done, {"configs": len(combos), "trials_per_config": per}

def expand_pricing(grid, bankroll0=100.0, stake=1.0):
    """Attach target multiple x haircut pricing, EV, Kelly, ruin & growth."""
    out = []
    for r in grid.itertuples(index=False):
        for T in TARGETS:
            for hc in HAIRCUTS:
                M = T * hc  # payout multiple actually received (fill/fair haircut incl. fees/vig)
                p = r.joint_hit
                ev = p * M - 1.0
                ev_ind = r.indep_product * M - 1.0
                b = M - 1.0
                kelly = max(0.0, (b * p - (1 - p)) / b) if b > 0 else 0.0
                out.append({"mix": r.mix, "structure": r.structure, "df": r.df, "floor": r.floor, "n_legs": r.n_legs,
                            "target": T, "haircut": hc, "payout_mult": M, "joint_hit": p, "indep_product": r.indep_product,
                            "corr_uplift_ratio": r.corr_uplift_ratio, "ev_per_dollar": ev, "ev_indep_illusion": ev_ind,
                            "kelly_fraction": kelly, "fair_mult_true": r.fair_mult_true})
    return pd.DataFrame(out)

def bankroll_sims(priced, device, n_paths=20000, n_bets=250, seed=7):
    """GPU bankroll paths for candidate configs: flat $1 stake and quarter-Kelly."""
    import torch
    res = []
    g = torch.Generator(device=device); g.manual_seed(seed)
    for r in priced.itertuples(index=False):
        p = torch.tensor(float(r.joint_hit), device=device); M = float(r.payout_mult)
        wins = torch.rand(n_paths, n_bets, generator=g, device=device) < p
        # flat stake
        bank = torch.full((n_paths,), 100.0, device=device); ruined = torch.zeros(n_paths, dtype=torch.bool, device=device)
        for k in range(n_bets):
            s = torch.minimum(torch.full_like(bank, 1.0), bank)
            bank = bank + torch.where(wins[:, k], s * (M - 1), -s)
            ruined |= bank < 20.0
        flat_final = bank
        # quarter Kelly
        f = 0.25 * float(r.kelly_fraction)
        bank = torch.full((n_paths,), 100.0, device=device); ruined_k = torch.zeros(n_paths, dtype=torch.bool, device=device)
        for k in range(n_bets):
            s = bank * f
            bank = bank + torch.where(wins[:, k], s * (M - 1), -s)
            ruined_k |= bank < 20.0
        res.append({**{c: getattr(r, c) for c in ["mix", "structure", "df", "floor", "n_legs", "target", "haircut", "payout_mult", "joint_hit", "ev_per_dollar", "kelly_fraction"]},
                    "flat1_median_final": float(flat_final.median()), "flat1_mean_final": float(flat_final.mean()),
                    "flat1_p_ruin_below20": float(ruined.float().mean()), "flat1_p_profit": float((flat_final > 100).float().mean()),
                    "qkelly_frac": f, "qkelly_median_final": float(bank.median()), "qkelly_mean_final": float(bank.mean()),
                    "qkelly_p_ruin_below20": float(ruined_k.float().mean()), "qkelly_p_profit": float((bank > 100).float().mean()),
                    "paths": n_paths, "bets": n_bets})
    return res

def empirical_real_combos(dd, real):
    out = {}
    fp = os.path.join(dd, "kalshi_combo_tickets.parquet")
    if os.path.exists(fp) and len(real):
        tk = pd.read_parquet(fp)
        g = real.groupby("ticket")
        agg = g.agg(n=("hit", "size"), hits=("hit", "sum"), all_hit=("hit", "min"), indep_ask=("ask", lambda s: float(np.prod(clip(s, 1e-3, 1)))),
                    n_events=("event", "nunique"), n_sports=("sport", "nunique")).reset_index()
        agg = agg.merge(tk[["ticker", "ticket_result", "n_legs"]], left_on="ticket", right_on="ticker", how="left")
        agg["legs_per_game"] = agg.n / agg.n_events.clip(lower=1)
        bins = [0, 5, 10, 15, 20, 30, 200]
        agg["leg_bin"] = pd.cut(agg.n, bins)
        tab = agg.groupby("leg_bin", observed=True).agg(tickets=("ticket", "size"), realized_all_hit=("all_hit", "mean"),
                                                        indep_pred=("indep_ask", "mean"), mean_legs_per_game=("legs_per_game", "mean")).reset_index()
        tab["leg_bin"] = tab.leg_bin.astype(str)
        out["by_leg_count"] = tab.to_dict("records")
        out["overall"] = {"tickets": int(len(agg)), "realized_all_hit": float(agg.all_hit.mean()), "indep_pred_mean": float(agg.indep_ask.mean()),
                          "mean_legs_per_game": float(agg.legs_per_game.mean()), "median_legs": float(agg.n.median())}
    fp = os.path.join(dd, "kalshi_mult_rows.parquet")
    if os.path.exists(fp):
        m = pd.read_parquet(fp)
        fpct = pd.to_numeric(m["fill_pct_of_posted"], errors="coerce").dropna()
        fpct = fpct[(fpct > 0) & (fpct <= 1.5)]
        out["fill_pct_of_posted"] = {"n": int(len(fpct)), "median": float(fpct.median()) if len(fpct) else None,
                                     "p25": float(fpct.quantile(0.25)) if len(fpct) else None, "p75": float(fpct.quantile(0.75)) if len(fpct) else None,
                                     "mean": float(fpct.mean()) if len(fpct) else None}
        tm = m.dropna(subset=["target_multiple"])
        out["target_multiple_counts"] = {str(k): int(v) for k, v in tm.target_multiple.value_counts().head(10).items()}
    return out

# ----------------------------------------------------------------------------- report
def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if isinstance(x, (float, np.floating)) and not np.isfinite(x): return "-"
        if isinstance(x, (int, np.integer)): return str(int(x))
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    A = L.append
    A("# Runpod GPU Batch 03 — Right-Tail Breakout Alt-Lines + Correlated Parlay Copula / Kalshi Combo Monte Carlo\n")
    A(f"Generated {rep['generated_local']} PT. Research only; safe exported files only; core 6 sports (NCAAB shadow-only).\n")
    env = rep["env"]
    A(f"Device: {env.get('gpu_name')} | torch {env.get('torch')} | trials simulated: {rep['stage_b']['trials_total']:,}\n")
    A("## Stage A — Right-tail breakout alt-line models\n")
    A("Right-tail breakout = YES player-prop alt line above the player's prior mean with alt_dist >= 1 (Batch 01 definition). "
      "Selection rule: model p − ask − Kalshi fee (0.07·ask·(1−ask)) > edge. EV = realized hit − ask − fee per $1 contract.\n")
    for split, segs in rep["stage_a"]["segments"].items():
        A(f"### {split}\n")
        A("| segment | n | hit | ask Brier | MLP Brier | XGB Brier | CatB Brier | Ens Brier | Ens+mkt Brier |")
        A("|---|---|---|---|---|---|---|---|---|")
        for k, r in segs.items():
            if "models" not in r: continue
            m = r["models"]
            A(f"| {k} | {r['n']} | {fmt(m['ask']['hit_rate'])} | {fmt(m['ask']['brier'],5)} | {fmt(m['torch_mlp']['brier'],5)} | {fmt(m['xgboost']['brier'],5)} | {fmt(m['catboost']['brier'],5)} | {fmt(m['ensemble']['brier'],5)} | {fmt(m['ensemble_mkt_blend']['brier'],5)} |")
        A("")
    A("### Promotion gate (clustered t >= 3.0 on walk-forward OOS AND 2026-27 forward holdout; NCAAB shadow-only)\n")
    A("| segment | sport | rule | WF n | WF EV/contract | WF ROI | WF min clustered t | Fwd n | Fwd EV | Fwd min clustered t | clears | note |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage_a"]["promotion"][:40]:
        A(f"| {r['segment']} | {r['sport']} | {r['rule']} | {r['wf_n']} | {fmt(r['wf_ev_after_fee'])} | {fmt(r['wf_roi'])} | {fmt(r['wf_t_min_clustered'],2)} | {fmt(r['forward_n'])} | {fmt(r['forward_ev_after_fee'])} | {fmt(r['forward_t_min_clustered'],2)} | {'YES' if r['clears_t3_gate'] else 'no'} | {r['note']} |")
    A("")
    passed = [r for r in rep["stage_a"]["promotion"] if r["clears_t3_gate"]]
    A(f"**Candidates clearing the gate: {len(passed)}**\n")
    B = rep["stage_b"]
    A("## Stage B — Correlation structure (residual correlations)\n")
    for srcname, tab in B["correlations"].items():
        A(f"### source: {srcname}\n")
        A("| pair type | pooled rho (pairs) | " + " | ".join(CORE) + " |")
        A("|---|---|" + "---|" * len(CORE))
        for pt, row in tab.items():
            cells = [f"{fmt(row[s]['rho'],3)} ({row[s]['pairs']})" for s in CORE]
            A(f"| {pt} | {fmt(row['pooled']['rho'],3)} ({row['pooled']['pairs']}) | " + " | ".join(cells) + " |")
        A("")
    A("Simulation rho used: " + json.dumps(clean(B["rho_used"]["pooled"])) + " (sources: " + json.dumps(B["rho_used"]["source"]) + ")\n")
    A("### Copula tail dependence λ (lower=upper for t)\n")
    A("| pair type | rho | df=3 | df=5 | df=8 | df=15 | Gaussian |")
    A("|---|---|---|---|---|---|---|")
    for r in B["tail_dependence"]:
        A(f"| {r['pair_type']} | {fmt(r['rho'],3)} | " + " | ".join(fmt(r[k],4) for k in ["df3", "df5", "df8", "df15", "gaussian"]) + " |")
    A("")
    if B.get("empirical_real_combos"):
        e = B["empirical_real_combos"]
        if "overall" in e:
            o = e["overall"]
            A(f"Real graded Kalshi combos: {o['tickets']} tickets, realized all-hit {fmt(o['realized_all_hit'])}, mean independent-product (ask) {fmt(o['indep_pred_mean'])}, mean legs/game {fmt(o['mean_legs_per_game'],2)}, median legs {fmt(o['median_legs'],0)}\n")
            A("| legs | tickets | realized all-hit | indep product (ask) | legs/game |")
            A("|---|---|---|---|---|")
            for r in e.get("by_leg_count", []):
                A(f"| {r['leg_bin']} | {r['tickets']} | {fmt(r['realized_all_hit'])} | {fmt(r['indep_pred'])} | {fmt(r['mean_legs_per_game'],2)} |")
            A("")
        if "fill_pct_of_posted" in e:
            f = e["fill_pct_of_posted"]
            A(f"Observed fill/posted multiple: n={f['n']}, median {fmt(f['median'],3)}, p25 {fmt(f['p25'],3)}, p75 {fmt(f['p75'],3)}\n")
    A("## Kalshi combo grid — best structures per target (haircut 0.80 reference, realistic fills)\n")
    for T, rows in B["best_by_target"].items():
        A(f"### target {T}x\n")
        A("| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |")
        A("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            A(f"| {r['mix']} | {r['structure']} | {r['df'] if r['df'] is not None else 'gauss'} | {r['floor']} | {r['n_legs']} | {fmt(r['payout_mult'],1)} | {fmt(r['joint_hit'],5)} | {fmt(r['indep_product'],5)} | {fmt(r['corr_uplift_ratio'],3)} | {fmt(r['ev_per_dollar'],3)} | {fmt(r['kelly_fraction'],4)} |")
        A("")
    A("## Correlation adjustment: true joint vs independent-product illusion (floor 0.80, Kalshi-typical structure, pooled)\n")
    A("| legs | indep product | " + " | ".join(B["uplift_cols"]) + " |")
    A("|---|---|" + "---|" * len(B["uplift_cols"]))
    for r in B["uplift_table"]:
        A(f"| {r['n_legs']} | {fmt(r['indep_product'],6)} | " + " | ".join(fmt(r.get(c), 3) for c in B["uplift_cols"]) + " |")
    A("")
    A("## Bankroll paths (GPU, 20k paths × 250 tickets, start $100, ruin = dip below $20)\n")
    A("| mix | structure | df | floor | legs | target | haircut | joint | EV/$ | flat $1 median | flat ruin | ¼Kelly median | ¼Kelly ruin |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in B["bankroll"]:
        A(f"| {r['mix']} | {r['structure']} | {r['df'] if r['df'] is not None else 'gauss'} | {r['floor']} | {r['n_legs']} | {r['target']} | {r['haircut']} | {fmt(r['joint_hit'],5)} | {fmt(r['ev_per_dollar'],3)} | {fmt(r['flat1_median_final'],1)} | {fmt(r['flat1_p_ruin_below20'],3)} | {fmt(r['qkelly_median_final'],1)} | {fmt(r['qkelly_p_ruin_below20'],3)} |")
    A("")
    A("## Notes / caveats\n")
    for n in rep.get("notes", []): A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L))

# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--trials", type=int, default=5000000)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not a.cpu
    device = "cuda" if gpu else "cpu"
    env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(), "device_used": device,
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ["xgboost", "lightgbm", "catboost", "numpy", "pandas", "scipy", "sklearn", "pyarrow"]:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f"missing: {e}"
    log("env", json.dumps(env))
    trials = min(a.trials, 40000) if a.smoke else a.trials
    rng = np.random.default_rng(20261226)
    notes = []

    src = load_sources(a.data_dir, a.smoke)
    log("sources loaded")
    # ---------------- Stage A
    ta = time.time()
    oos, a_meta = stage_a(src, a.out_dir, device, gpu, a.smoke)
    seg_results, cands, promo = stage_a_eval(oos)
    oos.to_parquet(os.path.join(a.out_dir, "batch03_stage_a_oos_predictions.parquet"), index=False)
    log(f"stage A done in {time.time()-ta:.1f}s; oos rows {len(oos)}; gate clears {sum(p['clears_t3_gate'] for p in promo)}")

    # ---------------- Stage B
    tb = time.time()
    real = load_real_combo_legs(a.data_dir)
    log("real combo legs", real.shape, real.sport.value_counts().to_dict() if len(real) else {})
    hist = add_common(src["fs_parlay_legs"])
    extra = [add_common(src[k]) for k in ["mlb", "ncaaf"] if k in src]
    hist_all = pd.concat([hist] + extra, ignore_index=True, sort=False)
    hist_all = hist_all[hist_all.sport.isin(CORE)]
    if a.smoke: hist_all = hist_all.sample(min(len(hist_all), 80000), random_state=1)
    corr_ck = os.path.join(a.out_dir, "ckpt_corr.json")
    if os.path.exists(corr_ck):
        cc = json.load(open(corr_ck)); table, rho_choice = cc["table"], cc["rho"]
    else:
        table, P = estimate_correlations(hist_all, real, rng, max_pairs_per_group=1500 if a.smoke else 4000)
        rho_choice = choose_rho(table)
        jdump({"table": table, "rho": rho_choice}, corr_ck)
    log("rho used", json.dumps(clean(rho_choice["pooled"])), rho_choice["source"])
    # legs per game in real tickets
    lpg = {"kalshi_typical": 2, "same_game_heavy": 4}
    if len(real):
        g = real.groupby("ticket").agg(n=("hit", "size"), ev=("event", "nunique"))
        v = (g.n / g.ev.clip(lower=1))
        lpg["kalshi_typical"] = int(max(1, round(float(v.median()))))
        lpg["same_game_heavy"] = int(max(3, round(float(v.quantile(0.9)))))
    log("legs per game", lpg)
    pools = leg_pool(hist_all, real)
    grid, total_done, binfo = stage_b(src, a.out_dir, device, trials, a.smoke, rho_choice, real, pools, lpg, rng)
    grid.to_csv(os.path.join(a.out_dir, "batch03_stage_b_joint_grid.csv"), index=False)
    priced = expand_pricing(grid)
    priced.to_csv(os.path.join(a.out_dir, "batch03_stage_b_priced_grid.csv"), index=False)
    # best per target at haircut 0.8 (and require legs consistent with target: payout fixed by target)
    best = {}
    for T in TARGETS:
        sub = priced[(priced.target == T) & (priced.haircut == 0.8) & (~priced["mix"].str.contains("shadow"))]
        sub = sub.sort_values("ev_per_dollar", ascending=False).head(8)
        best[str(T)] = clean(sub.to_dict("records"))
    # bankroll on best candidates across targets (top 3 each at haircuts 0.7 & 0.9)
    cand = priced[(priced.haircut.isin([0.7, 0.9])) & (~priced["mix"].str.contains("shadow"))]
    cand = cand.sort_values("ev_per_dollar", ascending=False).groupby(["target", "haircut"], as_index=False).head(2)
    bank = bankroll_sims(cand, device, n_paths=2000 if a.smoke else 20000, n_bets=100 if a.smoke else 250)
    # uplift table
    up_cols = []
    up = {}
    ref = grid[(grid.floor == 0.80) & (grid.structure == "kalshi_typical") & (grid["mix"] == "NBA_only")]
    for r in ref.itertuples(index=False):
        c = f"{'gauss' if r.df is None else 't' + str(r.df)}"
        if c not in up_cols: up_cols.append(c)
        up.setdefault(r.n_legs, {"n_legs": r.n_legs, "indep_product": r.indep_product})[c] = r.corr_uplift_ratio
    ref2 = grid[(grid.floor == 0.80) & (grid.structure == "independent") & (grid["mix"] == "NBA_only")]
    uplift_table = [up[k] for k in sorted(up)]
    td = []
    for pt, r in rho_choice["pooled"].items():
        td.append({"pair_type": pt, "rho": r, "df3": tail_dependence(r, 3), "df5": tail_dependence(r, 5), "df8": tail_dependence(r, 8),
                   "df15": tail_dependence(r, 15), "gaussian": 0.0})
    emp = empirical_real_combos(a.data_dir, real)
    log(f"stage B done in {time.time()-tb:.1f}s; trials {total_done:,}")

    notes.append("Stage A right-tail definition follows Batch 01 (YES prop alt, line > prior mean, alt_dist >= 1); forward file lacks f_mean so forward right-tail = YES prop alt_dist >= 1 with ask < 0.5.")
    notes.append("MLB walk-forward legs are floor-style (hit ~0.90); 'mlb_lower_floor_lt85' is the lower-priced MLB slice, not a true longshot breakout.")
    notes.append("NHL player breakouts (>=2 points / >=4 SOG) from fs_nhl_dataset have no market price; ask = training-free Poisson prior is NOT used as price, price proxy = p0? No: ask column absent, so these rows use the Poisson prior probability as the baseline 'ask'.")
    notes.append("NCAAB results are shadow-only and can never clear promotion.")
    notes.append("Kalshi fee approximated as 0.07*ask*(1-ask) per contract in Stage A; Stage B applies fill/fair haircuts 60-100% to the target multiple.")
    notes.append("Ticket leg probabilities are sampled from historical legs priced at/above each floor (market ask); joint hit rates are market-implied unless correlation residuals shift them.")
    notes = [n for n in notes if "p0?" not in n]
    notes.append("NHL player breakouts (>=2 points / >=4 SOG) from fs_nhl_dataset have no market price; the Poisson prior probability from prior rates is the baseline.")
    rep = {
        "generated_local": time.strftime("%Y-%m-%d %H:%M:%S"), "env": env, "smoke": bool(a.smoke),
        "stage_a": {"folds": a_meta["folds"], "segments": seg_results, "top_selection_candidates": cands[:60], "promotion": promo,
                    "gate_clears": [p for p in promo if p["clears_t3_gate"]]},
        "stage_b": {"trials_total": int(total_done), **binfo, "correlations": table, "rho_used": rho_choice, "legs_per_game": lpg,
                    "tail_dependence": td, "best_by_target": best, "bankroll": bank, "empirical_real_combos": emp,
                    "uplift_cols": up_cols, "uplift_table": uplift_table,
                    "grid_rows": int(len(grid)), "priced_rows": int(len(priced))},
        "runtime_s": round(time.time() - T0, 1), "notes": notes,
    }
    jdump(clean(rep), os.path.join(a.out_dir, "batch03_right_tail_parlay_mc_report.json"))
    write_md(clean(rep), os.path.join(a.out_dir, "batch03_right_tail_parlay_mc_report.md"))
    with open(os.path.join(a.out_dir, "batch03.done"), "w") as f: f.write("ok\n")
    log("DONE")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
