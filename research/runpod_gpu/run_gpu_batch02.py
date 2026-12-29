#!/usr/bin/env python3
"""Runpod GPU Batch 02: Right-Tail & 80-95%+ Calibration Engine (core 6 sports only).

Research only. Reads ONLY the safe exported parquet/jsonl/csv inputs listed in
batch02_spec_right_tail_calibration.md. Never opens production databases or live models.

Workstreams (each checkpointed to <out>/ckpt so restarts lose zero progress):
  WS1  Sport x Side x Segment 80-95%+ calibrators (Beta, hierarchical shrinkage toward ask,
       temperature, monotone isotonic, XGB/LightGBM/CatBoost residual, PyTorch quantile-NN residual)
       with leak-free past-only prior player f_mean backfill for NBA/NFL/NHL.
  WS2  Right-tail breakout models (normal + extreme alt lines) and the same right-tail score
       tested as a NO-ceiling veto.
  WS3  Extreme tail-total NO boosters: NHL NO Over 9.5/10.5 with empty-net risk, goalie, xG, ref
       features; line-relative tail totals for NBA, NCAAB (shadow), NFL, MLB.
  WS4  Reports: batch02_right_tail_calibration_report.{json,md} with n, hit rate, mean pred, mean ask,
       Brier/log-loss delta vs ask, EV delta, game- and date-clustered t-stats on walk-forward OOS and
       the 2026-27 forward holdout; promotion gate = forward clustered t >= 3 after BH/Bonferroni.

Usage:
  python3 -u run_gpu_batch02.py --data-dir /root/batch02/data --out-dir /root/batch02/out
  python3 -u run_gpu_batch02.py --smoke            # fast CPU dry run on small samples
"""
import argparse, json, math, os, sys, time, traceback, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
def log(*a):
    print(f"[{time.time()-T0:8.1f}s]", *a, flush=True)

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SHADOW_SPORTS = {"NCAAB"}
SPORT_ALIAS = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaaf": "NCAAF",
               "cfb": "NCAAF", "mlb": "MLB"}
PROP_MARKETS = {"pts", "reb", "ast", "tpm", "player_reception_yds", "player_receptions", "player_rush_yds",
                "player_points", "player_shots_on_goal"}
FWD_MARKET_MAP = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
BANDS = [(0.80, 0.85, "0.80-0.85"), (0.85, 0.90, "0.85-0.90"), (0.90, 0.95, "0.90-0.95"), (0.95, 1.01, "0.95+")]
FORBIDDEN = ("master.db", "pm.db", "snapshots.db", "odds_hist.db", "checkpoint.sqlite", "-wal", "-shm")

INPUTS = {
    "legs": "freebuff_runs/fs_parlay_legs.parquet",
    "scored_nfl": "freebuff_runs/fs_parlay_scored_nfl.parquet",
    "scored_nhl": "freebuff_runs/fs_parlay_scored_nhl.parquet",
    "scored_ncaab": "freebuff_runs/fs_parlay_scored_ncaab.parquet",
    "scored_nba2324": "freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet",
    "forward": "freebuff_runs/fs_parlay_forward_legs.parquet",
    "nhl_ds": "freebuff_runs/fs_nhl_dataset.parquet",
    "afl_mlb": "agent37_fleet/jobs/afl1_inputs/mlb_wf_legs.parquet",
    "afl_ncaaf": "agent37_fleet/jobs/afl1_inputs/ncaaf_oof.parquet",
    "loss_legs": "loss_autopsy/legs_all.jsonl",
    "tickets_csv": "claude_handoff/real_ticket_legs_export.csv",
    "cla084_feat": "claude_architect/reports/CLA-084_scripts/feat.jsonl",
    "cla084_ghist": "claude_architect/reports/CLA-084_scripts/g_hist.jsonl",
    "cla085_nba": "claude_architect/reports/CLA-085_scripts/nba_wf_legs.jsonl",
    "cla085_ncaab": "claude_architect/reports/CLA-085_scripts/ncaab_wf_legs.jsonl",
    "cla086_nfl": "claude_architect/reports/CLA-086_scripts/nfl_wf_legs.jsonl",
    "cla086_mlb": "claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl",
}
REQUIRED = ["legs", "forward", "nhl_ds"]

CFG = dict(smoke=False, gpu=False, device="cpu", n_estimators=3000, es=100, nn_epochs=30, nn_width=256,
           min_seg_train=50, seed=7)

# ============================================================================= utils
def safe_path(p):
    b = os.path.basename(p)
    if any(f in b for f in FORBIDDEN) or b.endswith(".db") or b.endswith(".sqlite"):
        raise RuntimeError(f"refusing to open protected file {p}")
    return p

def resolve_inputs(data_dir):
    roots = []
    if data_dir:
        roots += [data_dir, os.path.join(data_dir, "research"), os.path.join(data_dir, "data")]
    here = os.path.dirname(os.path.abspath(__file__))
    roots += [os.path.join(here, "data"), os.path.dirname(here), "/workspace/master-betting/research"]
    found, missing = {}, []
    for k, rel in INPUTS.items():
        hit = None
        for r in roots:
            for c in (os.path.join(r, rel), os.path.join(r, os.path.basename(rel))):
                if os.path.exists(c):
                    hit = c; break
            if hit:
                break
        if hit is None:
            missing.append(rel)
        else:
            found[k] = safe_path(hit)
    return found, missing

def _clip(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), eps, 1 - eps)

def logit(p):
    p = _clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))

def brier_vec(y, p):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2

def ll_vec(y, p):
    p = _clip(p); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def norm_sf2(t):
    return float(math.erfc(abs(t) / math.sqrt(2)))

def r4(x):
    try:
        if x is None:
            return None
        x = float(x)
        return round(x, 5) if np.isfinite(x) else None
    except Exception:
        return None

def clustered_t(d, clusters):
    """Cluster-robust t-stat of mean(d) (CR1)."""
    d = np.asarray(d, float)
    ok = np.isfinite(d)
    d = d[ok]; clusters = np.asarray(clusters)[ok]
    n = len(d)
    if n < 3:
        return None, 0
    codes, uniq = pd.factorize(clusters)
    G = len(uniq)
    if G < 3:
        return None, G
    m = d.mean()
    s = np.bincount(codes, weights=d - m, minlength=G)
    var = (s ** 2).sum() / n ** 2 * (G / (G - 1))
    if var <= 0:
        return None, G
    return float(m / math.sqrt(var)), G

def bh_adjust(p):
    p = np.asarray(p, float); m = len(p)
    if m == 0:
        return p
    order = np.argsort(p); ranked = p[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.clip(ranked, 0, 1)
    return out

def band_of(ask):
    ask = np.asarray(ask, float)
    out = np.full(len(ask), "<0.80", dtype=object)
    for lo, hi, name in BANDS:
        out[(ask >= lo) & (ask < hi)] = name
    return out

def atomic_save_df(df, path):
    tmp = path + ".tmp"
    df.to_parquet(tmp, index=False); os.replace(tmp, path)

def atomic_save_json(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)

# ============================================================================= data loading
def norm_sport(s):
    s = s.astype(str)
    return s.map(lambda v: SPORT_ALIAS.get(v.strip().lower(), v.strip().upper()))

def load_legs(paths):
    import pyarrow.parquet as pq
    sch = pq.ParquetFile(paths["legs"]).schema_arrow
    df = pq.read_table(paths["legs"], columns=[c for c in sch.names if c not in ("entity", "raw_season")]).to_pandas(
        split_blocks=True, self_destruct=True)
    df["sport"] = norm_sport(df["sport"])
    df = df[df.sport.isin(CORE)].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["gid"] = df["gid"].astype(str)
    sc_cols = ["p_prior", "p_param", "p_logit", "p_xgb_tail", "p_lgbm_tail", "p_mono_xgb_tail", "p_lgbm_resid", "p_xgb_resid"]
    parts = []
    for k in ["scored_nfl", "scored_nhl", "scored_ncaab", "scored_nba2324"]:
        if k in paths:
            s = pd.read_parquet(paths[k])
            if "leg_id" in s.columns:
                parts.append(s[["leg_id"] + [c for c in sc_cols if c in s.columns]])
    if parts and "leg_id" in df.columns:
        sc = pd.concat(parts, ignore_index=True).drop_duplicates("leg_id")
        df = df.merge(sc, on="leg_id", how="left")
    df["is_prop"] = df.market.isin(PROP_MARKETS)
    df["source"] = "fs_parlay_legs"
    df = df.drop(columns=[c for c in ["entity", "raw_season"] if c in df.columns])
    for c in ["sport", "season", "market", "side", "price_source", "player_key", "gid"]:
        if c in df.columns:
            df[c] = df[c].astype("category")
    for c in df.columns:
        if str(df[c].dtype) == "float64" and c != "leg_id":
            df[c] = df[c].astype(np.float32)
    return df

def backfill_prior_mean(df, window=30, min_prior=3):
    """Strictly past-only prior player mean/sd of the realised stat per (sport, player, market).

    One row per (player, market, gid) so alt lines of the same game are not double counted; only games on
    strictly earlier dates count (same-day games excluded). Rolling window of `window` games, matching the
    ~30-game prior behind the provided NBA f_mean. Vectorised (no per-row Python loops).
    Returns df with bf_* columns and each player's final state (for the forward holdout).
    """
    keys = ["sport", "player_key", "market"]
    p = df.loc[df.is_prop & df.actual.notna(), keys + ["gid", "date", "actual"]].copy()
    p["player_key"] = p.player_key.astype(str)
    g = p.groupby(keys + ["gid"], as_index=False, observed=True).agg(date=("date", "min"), actual=("actual", "first"))
    del p
    g["actual"] = g.actual.astype(float)
    g["a2"] = g.actual ** 2
    dl = g.groupby(keys + ["date"], as_index=False, observed=True).agg(s1=("actual", "sum"), s2=("a2", "sum"), n=("actual", "size"))
    dl = dl.sort_values(keys + ["date"]).reset_index(drop=True)
    grp = dl.groupby(keys, sort=False, observed=True)
    # cumulative totals strictly before each date
    C = {}
    for c in ["s1", "s2", "n"]:
        C[c] = (grp[c].cumsum() - dl[c]).values.astype(float)
    # start index: earliest date in the same group whose 'games before it' >= games_before_current - window
    gid_code = grp.ngroup().values
    target = C["n"] - window
    # within group, C_n is non-decreasing; searchsorted per group via global key = code * BIG + value
    BIG = float(dl.n.sum() + window + 10)
    left_key = gid_code * BIG + C["n"]
    tgt_key = gid_code * BIG + np.maximum(target, 0)
    start = np.searchsorted(left_key, tgt_key, side="left")
    # start must be within same group and <= current row; rows are contiguous by group
    start = np.minimum(start, np.arange(len(dl)))
    def at(arr_c, idx):
        # cumulative strictly before row idx; idx can equal len -> use total; build prefix arrays
        return arr_c[idx]
    pref = {c: np.concatenate([C[c], [grp[c].sum().reindex(pd.MultiIndex.from_frame(dl[keys])).values[-1] if False else 0]]) for c in []}
    # prefix including current row: cumulative up to and including row = C + value
    P = {c: C[c] + dl[c].values.astype(float) for c in ["s1", "s2", "n"]}
    def before(c, idx):
        # total strictly before row idx (idx within same group)
        return np.where(idx <= 0, 0.0, P[c][np.clip(idx - 1, 0, len(dl) - 1)])
    # careful: if start points to first row of group, strictly-before(start) excludes earlier groups automatically
    # because prefix before first row of group includes previous groups; fix by subtracting group's offset.
    first_of_group = np.r_[True, gid_code[1:] != gid_code[:-1]]
    grp_base = {c: np.maximum.accumulate(np.where(first_of_group, C[c], -np.inf)) for c in ["s1", "s2", "n"]}
    # simpler: total strictly before `start` within group = C[start] - C[first]
    base_n = grp_base["n"]
    s_n = C["n"][start] - base_n
    s_1 = C["s1"][start] - grp_base["s1"]
    s_2 = C["s2"][start] - grp_base["s2"]
    n_ = C["n"] - s_n
    sum1 = C["s1"] - s_1
    sum2 = C["s2"] - s_2
    ok = n_ >= min_prior
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.where(ok, sum1 / np.where(n_ > 0, n_, 1), np.nan)
        v = np.maximum(sum2 / np.where(n_ > 0, n_, 1) - m * m, 0.0)
        sd = np.where(ok, np.sqrt(v * n_ / np.maximum(n_ - 1, 1)), np.nan)
    dl["bf_mean"] = m; dl["bf_sd"] = sd; dl["bf_n"] = np.where(ok, n_, 0)
    df = df.copy(); df["player_key"] = df.player_key.astype(str)
    df = df.merge(dl[keys + ["date", "bf_mean", "bf_sd", "bf_n"]], on=keys + ["date"], how="left")
    # final state per player: last `window` games overall
    g = g.sort_values(keys + ["date", "gid"])
    tail = g.groupby(keys, sort=False, observed=True).tail(window)
    fin = tail.groupby(keys, observed=True).agg(m=("actual", "mean"), sd=("actual", "std"), n=("actual", "size"))
    last = g.groupby(keys, observed=True).date.max()
    fin = fin.join(last.rename("last"))
    fin = fin[fin.n >= min_prior]
    finals = {tuple(k) if isinstance(k, tuple) else (k,): (float(r.m), float(r.sd), int(r.n), r.last) for k, r in fin.iterrows()}
    return df, finals

def load_forward(paths, finals):
    fw = pd.read_parquet(paths["forward"])
    fw["sport"] = norm_sport(fw["sport"])
    fw = fw[fw.sport.isin(CORE)].copy()
    fw["date"] = pd.to_datetime(fw["date"]); fw["gid"] = fw["gid"].astype(str)
    fw["player_key"] = fw.player_key.astype(str)
    fw["market_raw"] = fw["market"].astype(str)
    mk = []
    for sp, m in zip(fw.sport, fw.market_raw):
        if sp == "NBA":
            mk.append(FWD_MARKET_MAP.get(m, m))
        elif sp == "NHL" and m in ("points", "goals", "assists"):
            mk.append("player_" + m)
        else:
            mk.append(m)
    fw["market"] = mk
    fw["is_prop"] = fw.market.isin(PROP_MARKETS) | ((fw.sport == "NHL") & fw.market.isin(["player_goals", "player_assists"]))
    # Kalshi integer "N+" lines == over (N-0.5): convert to the historical x.5 convention
    fw["line_eff"] = np.where(fw.is_prop & (fw.line % 1 == 0), fw.line - 0.5, fw.line)
    means, sds, ns = [], [], []
    for sp, pk, m, d in zip(fw.sport, fw.player_key, fw.market, fw.date):
        v = finals.get((sp, pk, m))
        if v is not None and v[3] < d:
            means.append(v[0]); sds.append(v[1]); ns.append(v[2])
        else:
            means.append(np.nan); sds.append(np.nan); ns.append(0)
    fw["bf_mean"] = means; fw["bf_sd"] = sds; fw["bf_n"] = ns
    fw["f_mean"] = np.nan; fw["f_sd"] = np.nan; fw["actual"] = np.nan
    fw["source"] = "fs_parlay_forward_legs"
    return fw

def add_leg_features(df):
    df = df.copy()
    if "line_eff" not in df.columns:
        df["line_eff"] = df["line"].astype(float)
    df["line_eff"] = df["line_eff"].astype(float)
    provided = df["f_mean"].astype(float) if "f_mean" in df.columns else pd.Series(np.nan, index=df.index)
    psd = df["f_sd"].astype(float) if "f_sd" in df.columns else pd.Series(np.nan, index=df.index)
    df["prior_mean"] = provided.where(provided.notna(), df["bf_mean"])
    df["prior_sd"] = psd.where(psd.notna() & provided.notna(), df["bf_sd"])
    df["prior_mean_src"] = np.where(provided.notna(), "provided", np.where(df["bf_mean"].notna(), "backfill", "none"))
    df["is_yes"] = (df.side == "YES").astype(np.float32)
    ask = df.ask.astype(float).clip(1e-3, 1 - 1e-3)
    fair = df.fair.astype(float).fillna(df.ask.astype(float)).clip(1e-3, 1 - 1e-3)
    df["logit_ask"] = logit(ask); df["logit_fair"] = logit(fair)
    df["ask_minus_fair"] = (ask - fair).astype(np.float32)
    pm = df.prior_mean.astype(float); ps = df.prior_sd.astype(float).replace(0, np.nan)
    df["line_minus_prior"] = (df.line_eff - pm).astype(np.float32)
    cushion = np.where(df.is_yes == 1, pm - df.line_eff, df.line_eff - pm)
    df["cushion_sd"] = (cushion / ps).astype(np.float32)
    df["prior_cv"] = (ps / pm.abs().replace(0, np.nan)).astype(np.float32)
    df["month"] = df.date.dt.month.astype(np.float32)
    for c in ["sport", "market", "side", "price_source"]:
        df[c + "_code"] = pd.factorize(df[c].astype(str))[0].astype(np.float32)
    prop = df.is_prop.values.astype(bool); yes = (df.side == "YES").values; no = (df.side == "NO").values
    a = df.ask.values.astype(float)
    floor_yes = prop & yes & (a >= 0.80)
    has_pm = df.prior_mean.notna().values
    is_floor_line = has_pm & (df.line_eff.values <= df.prior_mean.values)
    df["seg_prot_yes_floor"] = floor_yes & is_floor_line
    # non-prop (game-line) YES legs at ask >= 0.80 (e.g. NCAAB moneylines) are non-*PROT YES floors
    df["seg_nonprot_yes_floor"] = (floor_yes & ~is_floor_line) | (~prop & yes & (a >= 0.80))
    df["seg_no_ceiling"] = no & (a >= 0.80)
    z = (df.line_eff.values - df.prior_mean.values) / ps.values
    df["z_line"] = z
    rt = prop & yes & has_pm & (df.line_eff.values > df.prior_mean.values)
    df["rt_normal"] = rt & ~(z >= 1.0)
    df["rt_extreme"] = rt & (z >= 1.0)
    df["rt_any"] = rt
    df["band"] = band_of(a)
    df["hit"] = df.hit.astype(int)
    return df

LEG_FEATS = ["ask", "fair", "logit_ask", "logit_fair", "ask_minus_fair", "line_eff", "alt_dist", "is_yes", "prior_mean",
             "prior_sd", "bf_mean", "bf_sd", "bf_n", "line_minus_prior", "cushion_sd", "prior_cv", "month",
             "sport_code", "market_code", "price_source_code"]

def leg_feature_cols(df):
    cols = [c for c in LEG_FEATS if c in df.columns]
    cols += [c for c in df.columns if c.startswith("f_") and c not in ("f_p_model", "f_p_market", "f_mean", "f_sd") and c not in cols]
    cols += [c for c in df.columns if c.startswith("p_") and c not in cols]
    if "f_p_model" in df.columns:
        cols.append("f_p_model")
    return cols

def X_of(df, cols):
    X = pd.DataFrame(index=df.index)
    for c in cols:
        X[c] = pd.to_numeric(df[c], errors="coerce").astype(np.float32) if c in df.columns else np.float32(np.nan)
    return X

# ============================================================================= models
def fit_beta(p_tr, y_tr):
    from sklearn.linear_model import LogisticRegression
    p = _clip(p_tr)
    if len(np.unique(y_tr)) < 2:
        return lambda q: np.asarray(q, float)
    Z = np.column_stack([np.log(p), -np.log(1 - p)])
    lr = LogisticRegression(C=1e4, max_iter=2000).fit(Z, y_tr)
    def f(q):
        q = _clip(q); Zq = np.column_stack([np.log(q), -np.log(1 - q)])
        return lr.predict_proba(Zq)[:, 1]
    return f

def fit_temperature(p_tr, y_tr):
    from scipy.optimize import minimize_scalar
    lp = logit(p_tr); y = np.asarray(y_tr, float)
    def nll(logT):
        return float(np.mean(ll_vec(y, sigmoid(lp / math.exp(logT)))))
    r = minimize_scalar(nll, bounds=(math.log(0.05), math.log(20)), method="bounded")
    T = math.exp(r.x)
    return (lambda q: sigmoid(logit(q) / T)), T

def fit_iso(p_tr, y_tr):
    from sklearn.isotonic import IsotonicRegression
    ir = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(np.asarray(p_tr, float), y_tr)
    return lambda q: ir.predict(np.asarray(q, float))

def fit_hier_shrink(tr, k_sport=200.0, k_band=100.0):
    """Hierarchical shrinkage toward the market ask: band-level (hit - ask) gap shrunk toward the
    sport x side x segment gap, which is shrunk toward zero (= trust the ask)."""
    d = tr.hit.values.astype(float) - tr.ask.values.astype(float)
    g0 = d.sum() / (len(d) + k_sport) if len(d) else 0.0
    gaps = {}
    for b, idx in tr.groupby("band").indices.items():
        db = d[idx]
        gaps[b] = (db.sum() + k_band * g0) / (len(db) + k_band)
    def f(te):
        adj = np.array([gaps.get(b, g0) for b in te.band.values])
        return np.clip(te.ask.values.astype(float) + adj, 1e-3, 1 - 1e-3)
    return f

def _val_split_by_date(tr, frac=0.15):
    cut = tr.date.quantile(1 - frac)
    a = tr[tr.date < cut]; b = tr[tr.date >= cut]
    if len(a) < 50 or len(b) < 20:
        return tr, tr
    b = b[~b.gid.isin(set(a.gid))]
    if len(b) < 20:
        return tr, tr
    return a, b

def fit_xgb(Xtr, ytr, Xva, yva):
    import xgboost as xgb
    params = dict(n_estimators=CFG["n_estimators"], learning_rate=0.03, max_depth=5, subsample=0.8, colsample_bytree=0.8,
                  min_child_weight=20, reg_lambda=2.0, objective="binary:logistic", eval_metric="logloss",
                  tree_method="hist", early_stopping_rounds=CFG["es"], n_jobs=8, random_state=CFG["seed"])
    if CFG["gpu"]:
        params["device"] = "cuda"
    m = xgb.XGBClassifier(**params)
    try:
        m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    except Exception as e:
        if not CFG["gpu"]:
            raise
        log("  xgb cuda failed, cpu fallback:", str(e)[:120]); params.pop("device", None)
        m = xgb.XGBClassifier(**params); m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    return m

def fit_lgb(Xtr, ytr, Xva, yva):
    import lightgbm as lgb
    base = dict(n_estimators=CFG["n_estimators"], learning_rate=0.03, num_leaves=31, min_child_samples=50, subsample=0.8,
                subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0, n_jobs=8, verbose=-1, random_state=CFG["seed"])
    last = None
    for dev in (["cuda", "gpu"] if CFG["gpu"] else []) + ["cpu"]:
        try:
            m = lgb.LGBMClassifier(device_type=dev, **base)
            m.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="binary_logloss", callbacks=[lgb.early_stopping(CFG["es"], verbose=False)])
            return m
        except Exception as e:
            last = e
    raise last

def fit_cat(Xtr, ytr, Xva, yva):
    from catboost import CatBoostClassifier
    params = dict(iterations=CFG["n_estimators"], learning_rate=0.04, depth=6, l2_leaf_reg=5, loss_function="Logloss",
                  od_type="Iter", od_wait=CFG["es"], verbose=False, allow_writing_files=False, random_seed=CFG["seed"])
    if CFG["gpu"]:
        params.update(task_type="GPU", devices="0")
    try:
        return CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
    except Exception:
        params.pop("task_type", None); params.pop("devices", None)
        return CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))

class QuantileResidualNet:
    """PyTorch residual calibrator.
    Stage 1 (when a realised continuous target is given): pinball-loss MLP predicts conditional quantiles
             q05..q95 -> distribution features incl. interpolated CDF at the line.
    Stage 2: hit head = logit(ask) + MLP residual(features, distribution features), BCE, early-stopped.
    """
    QS = np.array([0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95])

    def __init__(self, seed=7):
        import torch
        self.torch = torch
        self.dev = CFG["device"]
        torch.manual_seed(seed)

    def _prep(self, X, fit=False):
        X = np.asarray(X, dtype=np.float32)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        if fit:
            med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0) if len(X) else np.zeros(X.shape[1])
            self.med = np.where(np.isfinite(med), med, 0.0)
        X = np.where(np.isfinite(X), X, self.med)
        if fit:
            self.mu = X.mean(0); self.sd = X.std(0) + 1e-6
        return np.clip((X - self.mu) / self.sd, -8, 8).astype(np.float32)

    def _mlp(self, d_in, d_out):
        nn = self.torch.nn; w = CFG["nn_width"]
        return nn.Sequential(nn.Linear(d_in, w), nn.SiLU(), nn.Dropout(0.1), nn.Linear(w, w // 2), nn.SiLU(),
                             nn.Linear(w // 2, d_out)).to(self.dev)

    def _mono(self, pred):
        t = self.torch
        return t.cat([pred[:, :1], pred[:, :1] + t.cumsum(t.nn.functional.softplus(pred[:, 1:]), 1)], 1)

    def fit(self, X, ask, y, actual=None, line=None):
        t = self.torch
        Z = self._prep(X, fit=True)
        self.use_q = actual is not None and line is not None and np.isfinite(np.asarray(actual, float)).sum() >= 200
        D = np.zeros((len(Z), 0), np.float32)
        if self.use_q:
            actual = np.asarray(actual, float)
            m = np.isfinite(actual)
            # scale target by median abs so different markets share the net
            self.yscale = float(np.nanmedian(np.abs(actual[m]))) or 1.0
            self.qnet = self._mlp(Z.shape[1], len(self.QS))
            opt = t.optim.AdamW(self.qnet.parameters(), lr=2e-3, weight_decay=1e-5)
            Zq = t.tensor(Z[m], device=self.dev); aq = t.tensor((actual[m] / self.yscale).astype(np.float32), device=self.dev)
            qs = t.tensor(self.QS, dtype=t.float32, device=self.dev)
            bs = 8192
            for ep in range(max(2, CFG["nn_epochs"] // 2)):
                perm = t.randperm(len(Zq), device=self.dev)
                for i in range(0, len(Zq), bs):
                    idx = perm[i:i + bs]
                    if len(idx) < 4: continue
                    pred = self._mono(self.qnet(Zq[idx]))
                    err = aq[idx][:, None] - pred
                    loss = t.maximum(qs * err, (qs - 1) * err).mean()
                    opt.zero_grad(); loss.backward(); opt.step()
            D = self._dist(Z, line)
        F = np.hstack([Z, D]).astype(np.float32)
        n = len(F)
        rng = np.random.RandomState(CFG["seed"]); perm0 = rng.permutation(n)
        nv = max(int(0.15 * n), 1)
        vi, ti = perm0[:nv], perm0[nv:]
        if len(ti) < 10:
            ti = perm0; vi = perm0
        self.hnet = self._mlp(F.shape[1], 1)
        opt = t.optim.AdamW(self.hnet.parameters(), lr=1.5e-3, weight_decay=1e-4)
        Ft = t.tensor(F[ti], device=self.dev); yt = t.tensor(np.asarray(y, np.float32)[ti], device=self.dev)
        at = t.tensor(logit(np.asarray(ask)[ti]).astype(np.float32), device=self.dev)
        bs = 8192; best = (1e9, None); bad = 0
        for ep in range(CFG["nn_epochs"]):
            perm = t.randperm(len(Ft), device=self.dev); self.hnet.train()
            for i in range(0, len(Ft), bs):
                idx = perm[i:i + bs]
                if len(idx) < 4: continue
                out = self.hnet(Ft[idx]).squeeze(1) + at[idx]
                loss = t.nn.functional.binary_cross_entropy_with_logits(out, yt[idx])
                opt.zero_grad(); loss.backward(); opt.step()
            pv = self._head(F[vi], np.asarray(ask)[vi])
            l = float(np.mean(ll_vec(np.asarray(y)[vi], pv)))
            if l < best[0] - 1e-5:
                best = (l, {k: v.detach().clone() for k, v in self.hnet.state_dict().items()}); bad = 0
            else:
                bad += 1
                if bad >= 5: break
        if best[1] is not None:
            self.hnet.load_state_dict(best[1])
        return self

    def _dist(self, Z, line):
        t = self.torch; self.qnet.eval()
        with t.no_grad():
            Q = self._mono(self.qnet(t.tensor(Z, device=self.dev))).cpu().numpy() * self.yscale
        line = np.asarray(line, float)
        cdf = np.array([np.interp(line[i], Q[i], self.QS, left=0.01, right=0.99) if np.isfinite(line[i]) else 0.5 for i in range(len(Q))])
        spread = (Q[:, -1] - Q[:, 0])[:, None]
        return np.hstack([Q, cdf[:, None], spread]).astype(np.float32)

    def _head(self, F, ask):
        t = self.torch; self.hnet.eval()
        with t.no_grad():
            r = self.hnet(t.tensor(F, device=self.dev)).squeeze(1).cpu().numpy()
        return sigmoid(logit(ask) + r)

    def predict(self, X, ask, line=None):
        Z = self._prep(X)
        D = self._dist(Z, line) if self.use_q else np.zeros((len(Z), 0), np.float32)
        return self._head(np.hstack([Z, D]).astype(np.float32), np.asarray(ask))

def fit_predict_gbdt(kind, tr, te, cols, target="hit"):
    a, b = _val_split_by_date(tr)
    Xa, Xb, Xte = X_of(a, cols), X_of(b, cols), X_of(te, cols)
    ya = a[target].values.astype(int)
    if len(np.unique(ya)) < 2:
        return np.full(len(te), float(tr[target].mean()))
    yb = b[target].values.astype(int)
    if len(np.unique(yb)) < 2:
        b = a; Xb = Xa; yb = ya
    if kind == "xgb":
        return fit_xgb(Xa, ya, Xb, yb).predict_proba(Xte)[:, 1]
    if kind == "lgbm":
        return fit_lgb(Xa, ya, Xb, yb).predict_proba(Xte)[:, 1]
    if kind == "catboost":
        return fit_cat(Xa, ya, Xb, yb).predict_proba(Xte.fillna(-999))[:, 1]
    raise ValueError(kind)

# ============================================================================= folds
def make_folds(dates, smoke):
    dates = pd.to_datetime(pd.Series(list(dates)))
    if smoke:
        cuts = [dates.quantile(q) for q in (0.55, 0.78)] + [dates.max() + pd.Timedelta(days=1)]
    else:
        start = (dates.min() + pd.Timedelta(days=150)).to_period("Q").start_time
        cuts = list(pd.date_range(start, dates.max() + pd.Timedelta(days=1), freq="QS"))
        cuts = [c for c in cuts if c > dates.min() + pd.Timedelta(days=60)]
        if len(cuts) < 3:
            cuts = [dates.quantile(q) for q in (0.5, 0.7, 0.85)] + [dates.max() + pd.Timedelta(days=1)]
        else:
            cuts = cuts + [dates.max() + pd.Timedelta(days=1)]
    folds = []
    for i in range(len(cuts) - 1):
        if pd.Timestamp(cuts[i + 1]) <= pd.Timestamp(cuts[i]):
            continue
        folds.append((f"F{i+1}_{pd.Timestamp(cuts[i]).strftime('%Y%m%d')}", pd.Timestamp(cuts[i]), pd.Timestamp(cuts[i + 1])))
    return folds

def split_fold(df, t0, t1):
    tr = df[df.date < t0]
    te = df[(df.date >= t0) & (df.date < t1)]
    trg = set(tr.gid)
    overlap = int(te.gid.isin(trg).sum())
    te = te[~te.gid.isin(trg)]  # enforce zero gid overlap
    return tr, te, overlap

# ============================================================================= evaluation
def candidate_metrics(d, pred_col, base_col="ask", select=None):
    """n, hit rate, mean pred, mean ask, Brier/log-loss delta vs baseline, EV, clustered t-stats.
    EV per $1 stake = hit/ask - 1. EV delta = EV of selected legs - EV of all rows in the segment.
    Clustered t-stats: (a) Brier improvement vs baseline, (b) realised P&L edge (hit - ask), game and date clusters."""
    if d is None or len(d) == 0 or pred_col not in d.columns:
        return {"n": 0}
    d = d[np.isfinite(d[base_col].values.astype(float)) & np.isfinite(d[pred_col].values.astype(float))]
    if len(d) == 0:
        return {"n": 0}
    y_all = d.hit.values.astype(float); a_all = d.ask.values.astype(float)
    ev_all = float(np.mean(y_all / np.clip(a_all, 1e-3, None) - 1))
    n_all = len(d)
    if select is not None:
        d = d[np.asarray(select(d), bool)]
    n = len(d)
    if n == 0:
        return {"n": 0, "n_segment_rows": int(n_all), "ev_all_rows": r4(ev_all)}
    y = d.hit.values.astype(float); p = d[pred_col].values.astype(float); b = d[base_col].values.astype(float)
    ask = d.ask.values.astype(float)
    ev = float(np.mean(y / np.clip(ask, 1e-3, None) - 1))
    out = {"n": int(n), "n_segment_rows": int(n_all), "n_games": int(d.gid.nunique()),
           "n_dates": int(pd.to_datetime(d.date).dt.date.nunique()),
           "hit_rate": r4(y.mean()), "mean_pred": r4(p.mean()), "mean_ask": r4(ask.mean()),
           "brier_model": r4(brier_vec(y, p).mean()), "brier_ask": r4(brier_vec(y, b).mean()),
           "brier_delta_vs_ask": r4(brier_vec(y, b).mean() - brier_vec(y, p).mean()),
           "logloss_model": r4(ll_vec(y, p).mean()), "logloss_ask": r4(ll_vec(y, b).mean()),
           "logloss_delta_vs_ask": r4(ll_vec(y, b).mean() - ll_vec(y, p).mean()),
           "ev_per_dollar": r4(ev), "ev_all_rows": r4(ev_all), "ev_delta": r4(ev - ev_all),
           "edge_hit_minus_ask": r4(y.mean() - ask.mean())}
    dates = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d").values
    imp = brier_vec(y, b) - brier_vec(y, p)
    tg, _ = clustered_t(imp, d.gid.astype(str).values); td, _ = clustered_t(imp, dates)
    out["t_brier_game_clustered"] = r4(tg); out["t_brier_date_clustered"] = r4(td)
    edge = y - ask
    eg, _ = clustered_t(edge, d.gid.astype(str).values); ed, _ = clustered_t(edge, dates)
    out["t_edge_game_clustered"] = r4(eg); out["t_edge_date_clustered"] = r4(ed)
    pnl = y / np.clip(ask, 1e-3, None) - 1 - ev_all
    pg, _ = clustered_t(pnl, d.gid.astype(str).values); pdd, _ = clustered_t(pnl, dates)
    out["t_evdelta_game_clustered"] = r4(pg); out["t_evdelta_date_clustered"] = r4(pdd)
    ts = [t for t in (tg, td) if t is not None]
    out["t_clustered_conservative"] = r4(min(ts)) if len(ts) == 2 else None
    out["p_clustered"] = r4(norm_sf2(min(ts))) if len(ts) == 2 else None
    return out

# ============================================================================= WS1
SEGMENTS = ["prot_yes_floor", "nonprot_yes_floor", "no_ceiling"]
CAL_MODELS = ["beta", "hier_shrink", "temperature", "isotonic", "xgb_resid", "lgbm_resid", "catboost_resid", "qnn_resid"]

def fit_calibrators(tr, cols):
    y = tr.hit.values.astype(int); ask = tr.ask.values.astype(float)
    models = {"market_ask": lambda d: d.ask.values.astype(float)}
    fb = fit_beta(ask, y); models["beta"] = lambda d, f=fb: f(d.ask.values)
    models["hier_shrink"] = fit_hier_shrink(tr)
    tf, _ = fit_temperature(ask, y); models["temperature"] = lambda d, f=tf: f(d.ask.values)
    fi = fit_iso(ask, y); models["isotonic"] = lambda d, f=fi: f(d.ask.values)
    for kind in ["xgb", "lgbm", "catboost"]:
        try:
            a, b = _val_split_by_date(tr)
            Xa, Xb = X_of(a, cols), X_of(b, cols)
            ya, yb = a.hit.values.astype(int), b.hit.values.astype(int)
            if len(np.unique(ya)) < 2:
                continue
            if len(np.unique(yb)) < 2:
                Xb, yb = Xa, ya
            if kind == "xgb":
                m = fit_xgb(Xa, ya, Xb, yb); models["xgb_resid"] = lambda d, m=m: m.predict_proba(X_of(d, cols))[:, 1]
            elif kind == "lgbm":
                m = fit_lgb(Xa, ya, Xb, yb); models["lgbm_resid"] = lambda d, m=m: m.predict_proba(X_of(d, cols))[:, 1]
            else:
                m = fit_cat(Xa, ya, Xb, yb); models["catboost_resid"] = lambda d, m=m: m.predict_proba(X_of(d, cols).fillna(-999))[:, 1]
        except Exception as e:
            log(f"    {kind} failed: {str(e)[:160]}")
    try:
        q = QuantileResidualNet()
        act = tr.actual.values.astype(float) if "actual" in tr.columns else None
        q.fit(X_of(tr, cols).values, ask, y, act, tr.line_eff.values.astype(float))
        models["qnn_resid"] = lambda d, q=q: q.predict(X_of(d, cols).values, d.ask.values, d.line_eff.values.astype(float))
    except Exception as e:
        log(f"    qnn failed: {str(e)[:160]}")
    return models

KEEP1 = ["sport", "date", "gid", "player_key", "market", "side", "line_eff", "ask", "hit", "band"]

def ws1(legs, fwd, ckpt, smoke):
    cols = leg_feature_cols(legs)
    folds = make_folds(legs.date, smoke)
    oos_parts, fwd_parts, info = [], [], {"folds": [], "segments": {}, "features": cols,
                                          "fold_windows": [[f, str(a.date()), str(b.date())] for f, a, b in folds]}
    sports = [s for s in CORE if s in set(legs.sport) | set(fwd.sport)]
    for s in sports:
        for side in ["YES", "NO"]:
            for seg in SEGMENTS:
                if (seg == "no_ceiling") != (side == "NO"):
                    continue
                key = f"{s}|{side}|{seg}"
                cp = os.path.join(ckpt, f"ws1_{s}_{side}_{seg}.parquet")
                fp = os.path.join(ckpt, f"ws1fwd_{s}_{side}_{seg}.parquet")
                if os.path.exists(cp) and os.path.exists(fp):
                    log(f"  WS1 {key}: resume from checkpoint")
                    oos_parts.append(pd.read_parquet(cp)); fwd_parts.append(pd.read_parquet(fp)); continue
                L = legs[legs.sport == s]
                Ls = L[L["seg_" + seg].values]
                Fs = fwd[(fwd.sport == s) & fwd["seg_" + seg].values] if len(fwd) else fwd
                t = time.time(); rows = []
                for fname, t0, t1 in folds:
                    tr_all, te_all, ov = split_fold(L, t0, t1)
                    tr = tr_all[tr_all["seg_" + seg].values]; te = te_all[te_all["seg_" + seg].values]
                    if len(tr) < CFG["min_seg_train"] and seg == "no_ceiling":
                        # segment too thin historically (e.g. NCAAB NO ask>=0.80): train on all same-sport NO legs
                        tr = tr_all[tr_all.side == "NO"]
                    if len(tr) < CFG["min_seg_train"] or len(te) == 0 or tr.hit.nunique() < 2:
                        continue
                    models = fit_calibrators(tr, cols)
                    o = te[KEEP1].copy()
                    o["fold"] = fname; o["segment"] = seg
                    for mn, f in models.items():
                        o["p_" + mn] = np.clip(np.asarray(f(te), float), 1e-4, 1 - 1e-4)
                    rows.append(o)
                    info["folds"].append({"key": key, "fold": fname, "train": int(len(tr)), "test": int(len(te)),
                                          "gid_overlap_removed": ov, "models": [m for m in models if m != "market_ask"]})
                oos = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
                fw_o = pd.DataFrame()
                Lfit = Ls
                if len(Ls) < CFG["min_seg_train"] and seg == "no_ceiling":
                    Lfit = L[L.side == "NO"]
                if len(Fs) and len(Lfit) >= CFG["min_seg_train"] and Lfit.hit.nunique() == 2:
                    models = fit_calibrators(Lfit, cols)
                    fw_o = Fs[KEEP1].copy()
                    fw_o["segment"] = seg; fw_o["fold"] = "forward_2026_27"
                    for mn, f in models.items():
                        fw_o["p_" + mn] = np.clip(np.asarray(f(Fs), float), 1e-4, 1 - 1e-4)
                atomic_save_df(oos, cp); atomic_save_df(fw_o, fp)
                info["segments"][key] = {"hist_rows": int(len(Ls)), "forward_rows": int(len(Fs)), "oos_rows": int(len(oos)),
                                         "forward_scored": int(len(fw_o))}
                log(f"  WS1 {key}: hist {len(Ls)} oos {len(oos)} fwd {len(fw_o)} in {time.time()-t:.1f}s")
                oos_parts.append(oos); fwd_parts.append(fw_o)
    oos = pd.concat([p for p in oos_parts if len(p)], ignore_index=True) if any(len(p) for p in oos_parts) else pd.DataFrame()
    fwp = pd.concat([p for p in fwd_parts if len(p)], ignore_index=True) if any(len(p) for p in fwd_parts) else pd.DataFrame()
    return oos, fwp, info

def _band_groups(d):
    out = {}
    if d is None or len(d) == 0:
        return out
    for (s, side, seg), g in d.groupby(["sport", "side", "segment"]):
        out[(s, side, seg, "all_0.80+")] = g
        for _, _, b in BANDS:
            gb = g[g.band == b]
            if len(gb):
                out[(s, side, seg, b)] = gb
    return out

def eval_ws1(oos, fwp):
    cands = []
    og = _band_groups(oos); fg = _band_groups(fwp)
    for k in sorted(set(fg) | set(og), key=str):
        s, side, seg, b = k
        for mn in CAL_MODELS:
            pc = "p_" + mn
            rec = {"workstream": "WS1_calibration", "candidate": f"{s}|{side}|{seg}|{b}|{mn}", "sport": s, "side": side,
                   "segment": seg, "band": b, "model": mn, "shadow_only": s in SHADOW_SPORTS}
            rec["wf_oos"] = candidate_metrics(og.get(k), pc)
            rec["forward"] = candidate_metrics(fg.get(k), pc)
            if rec["wf_oos"].get("n", 0) == 0 and rec["forward"].get("n", 0) == 0:
                continue
            cands.append(rec)
    return cands

# ============================================================================= WS2
KEEP2 = ["sport", "date", "gid", "player_key", "market", "side", "line_eff", "ask", "hit", "band", "is_prop",
         "rt_normal", "rt_extreme", "rt_any", "seg_no_ceiling", "z_line", "prior_mean"]

def _fit_ws2_models(tr, te, cols):
    preds = {}
    for kind in ["xgb", "lgbm", "catboost"]:
        try:
            preds["p_" + kind] = fit_predict_gbdt(kind, tr, te, cols)
        except Exception as e:
            log(f"    WS2 {kind} failed: {str(e)[:160]}")
    try:
        q = QuantileResidualNet()
        q.fit(X_of(tr, cols).values, tr.ask.values, tr.hit.values.astype(int), tr.actual.values.astype(float),
              tr.line_eff.values.astype(float))
        preds["p_qnn"] = q.predict(X_of(te, cols).values, te.ask.values, te.line_eff.values.astype(float))
    except Exception as e:
        log(f"    WS2 qnn failed: {str(e)[:160]}")
    return preds

def ncaaf_frame(n):
    o = pd.DataFrame()
    o["gid"] = n["e"].astype(str); o["date"] = pd.to_datetime(n["sd"]); o["sport"] = "NCAAF"
    o["player_key"] = n["id"].astype(str); o["market"] = n["mk"].astype(str); o["side"] = "YES"
    o["line_eff"] = n["k"].astype(float); o["hit"] = n["y"].astype(int)
    o["ask"] = n["p0"].astype(float)  # no market ask in file: p0 pooled as-of baseline
    o["p_cla_p1"] = n["p1"].astype(float)
    o["band"] = band_of(o.ask.values)
    o["is_prop"] = True
    o["rt_normal"] = (n["rg"] == "mid").values; o["rt_extreme"] = (n["rg"] == "up").values
    o["rt_any"] = o.rt_normal | o.rt_extreme
    o["seg_no_ceiling"] = False; o["z_line"] = np.nan; o["prior_mean"] = n["mu"].astype(float)
    o["fold"] = "ncaaf_oof_walkforward"
    return o

def ws2(legs, fwd, ncaaf, ckpt, smoke):
    cols = leg_feature_cols(legs)
    folds = make_folds(legs.date, smoke)
    oos_parts, fwd_parts = [], []
    for s in [x for x in CORE if x in set(legs.sport)]:
        cp = os.path.join(ckpt, f"ws2_{s}.parquet"); fp = os.path.join(ckpt, f"ws2fwd_{s}.parquet")
        if os.path.exists(cp) and os.path.exists(fp):
            log(f"  WS2 {s}: resume from checkpoint")
            oos_parts.append(pd.read_parquet(cp)); fwd_parts.append(pd.read_parquet(fp)); continue
        L = legs[legs.sport == s]
        Fw = fwd[fwd.sport == s] if len(fwd) else fwd
        t = time.time(); rows = []
        for fname, t0, t1 in folds:
            tr, te, ov = split_fold(L, t0, t1)
            if len(tr) < CFG["min_seg_train"] or len(te) == 0 or tr.hit.nunique() < 2:
                continue
            o = te[KEEP2].copy(); o["fold"] = fname
            for k, v in _fit_ws2_models(tr, te, cols).items():
                o[k] = v
            rows.append(o)
        oos = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
        fw_o = pd.DataFrame()
        if len(Fw) and len(L) >= CFG["min_seg_train"]:
            fw_o = Fw[KEEP2].copy(); fw_o["fold"] = "forward_2026_27"
            for k, v in _fit_ws2_models(L, Fw, cols).items():
                fw_o[k] = v
        atomic_save_df(oos, cp); atomic_save_df(fw_o, fp)
        log(f"  WS2 {s}: oos {len(oos)} fwd {len(fw_o)} in {time.time()-t:.1f}s")
        oos_parts.append(oos); fwd_parts.append(fw_o)
    if ncaaf is not None and len(ncaaf):
        cp = os.path.join(ckpt, "ws2_NCAAF.parquet")
        if os.path.exists(cp):
            oos_parts.append(pd.read_parquet(cp))
        else:
            o = ncaaf_frame(ncaaf)
            atomic_save_df(o, cp); oos_parts.append(o)
            log(f"  WS2 NCAAF: oof rows {len(o)} (baseline p0, model p1 from ncaaf_oof)")
    oos = pd.concat([p for p in oos_parts if len(p)], ignore_index=True) if any(len(p) for p in oos_parts) else pd.DataFrame()
    fwp = pd.concat([p for p in fwd_parts if len(p)], ignore_index=True) if any(len(p) for p in fwd_parts) else pd.DataFrame()
    return oos, fwp

def add_ensembles(d):
    if not len(d):
        return d
    ms = [c for c in ["p_xgb", "p_lgbm", "p_catboost", "p_qnn"] if c in d.columns]
    d = d.copy()
    if ms:
        d["p_ensemble"] = d[ms].mean(axis=1)
    return d

def eval_ws2(oos, fwp):
    cands = []
    oos = add_ensembles(oos); fwp = add_ensembles(fwp)
    models = ["xgb", "lgbm", "catboost", "qnn", "ensemble", "cla_p1"]
    for s in CORE:
        gs = oos[oos.sport == s] if len(oos) else oos
        fs = fwp[fwp.sport == s] if len(fwp) else fwp
        for segname, col in [("right_tail_normal", "rt_normal"), ("right_tail_extreme", "rt_extreme"), ("right_tail_all", "rt_any")]:
            g = gs[gs[col].astype(bool)] if len(gs) else gs
            f = fs[fs[col].astype(bool)] if len(fs) else fs
            if len(g) == 0 and len(f) == 0:
                continue
            for mn in models:
                pc = "p_" + mn
                g_ok = len(g) > 0 and pc in g.columns and g[pc].notna().any()
                f_ok = len(f) > 0 and pc in f.columns and f[pc].notna().any()
                if not g_ok and not f_ok:
                    continue
                rec = {"workstream": "WS2_right_tail", "candidate": f"{s}|{segname}|{mn}", "sport": s, "segment": segname,
                       "model": mn, "shadow_only": s in SHADOW_SPORTS}
                rec["wf_oos"] = candidate_metrics(g, pc) if g_ok else {"n": 0}
                rec["forward"] = candidate_metrics(f, pc) if f_ok else {"n": 0}
                if s == "NCAAF":
                    rec["baseline_note"] = "baseline is p0 pooled as-of table (ncaaf_oof has no market ask)"
                cands.append(rec)
        # NO-ceiling veto: smash score = 1 - p_model(NO hit); veto the top-20% smash-risk NO ceilings
        for mn in models:
            if mn == "cla_p1":
                continue
            pc = "p_" + mn
            res = {}; thr = None
            for label, d in [("wf_oos", gs), ("forward", fs)]:
                if not len(d) or pc not in d.columns:
                    res[label] = {"n": 0}; continue
                nc = d[d.seg_no_ceiling.astype(bool)].copy()
                nc = nc[np.isfinite(nc[pc].values.astype(float))]
                if len(nc) < 10:
                    res[label] = {"n": 0}; continue
                nc["smash"] = 1 - nc[pc].values.astype(float)
                if label == "wf_oos" or thr is None:
                    thr = float(np.quantile(nc.smash.values, 0.80))
                t_ = thr
                m = candidate_metrics(nc, pc, select=lambda x, t_=t_: x.smash.values < t_)
                m["veto_threshold_smash"] = r4(t_)
                vet = nc[nc.smash.values >= t_]
                m["vetoed_n"] = int(len(vet))
                m["vetoed_hit_rate"] = r4(vet.hit.mean()) if len(vet) else None
                m["vetoed_mean_ask"] = r4(vet.ask.mean()) if len(vet) else None
                m["all_no_ceiling_hit_rate"] = r4(nc.hit.mean()); m["all_no_ceiling_mean_ask"] = r4(nc.ask.mean())
                res[label] = m
            if res["wf_oos"].get("n", 0) == 0 and res["forward"].get("n", 0) == 0:
                continue
            cands.append({"workstream": "WS2_no_ceiling_veto", "candidate": f"{s}|no_ceiling_veto_top20_smash|{mn}", "sport": s,
                          "segment": "no_ceiling_veto", "model": mn, "shadow_only": s in SHADOW_SPORTS, **res})
    return cands

# ============================================================================= WS3
NHL_TEAM_COLS = ["backup", "goalie_b2b", "g_workload", "pull_secs", "en_gf", "en_ga", "pdo10", "sh10", "rest", "b2b",
                 "three_in_four", "travel_km", "close_tot", "close_p_ml", "team_gf10", "team_ga10", "team_sog_f10",
                 "team_sog_a10", "pens_drawn", "block_rate", "comeback", "miss_toi_F", "miss_toi_D"]
NHL_FEAT_COLS = ["ppo", "crew", "crew_pim", "lm", "scS", "sc10", "resth", "resta", "b2bh", "b2ba", "gq", "n1", "gsax",
                 "gsax_has", "nh", "na"]  # eng / eng_x / x6 excluded: realised in-game empty-net outcomes (leakage)

def build_nhl_games(paths):
    n = pd.read_parquet(paths["nhl_ds"])
    n["gid"] = n["gid"].astype(str)
    team_cols = [c for c in NHL_TEAM_COLS if c in n.columns]
    agg = {c: (c, "mean") for c in team_cols}
    tg = n.groupby(["gid", "team"], as_index=False).agg(**agg, home=("home", "first"), date=("date", "first"),
                                                     season=("season", "first"))
    goals = n.groupby("gid", as_index=False).agg(player_goals_sum=("y_goals", "sum"))
    h = tg[tg.home == 1].drop(columns=["home"]); a = tg[tg.home == 0].drop(columns=["home"])
    g = h.merge(a, on="gid", suffixes=("_h", "_a")).merge(goals, on="gid")
    g["date"] = pd.to_datetime(g["date_h"]); g["season"] = g["season_h"].astype(str)
    feat = pd.read_json(paths["cla084_feat"], lines=True) if "cla084_feat" in paths else pd.DataFrame()
    gh = pd.read_json(paths["cla084_ghist"], lines=True) if "cla084_ghist" in paths else pd.DataFrame()
    tots = []
    for src in (feat, gh):
        if len(src) and "tot" in src.columns:
            s2 = src[["gid", "tot"] + [c for c in ["ot", "so"] if c in src.columns]].copy()
            s2["gid"] = s2.gid.astype(str); tots.append(s2)
    if tots:
        g = g.merge(pd.concat(tots, ignore_index=True).drop_duplicates("gid"), on="gid", how="left")
    else:
        g["tot"] = np.nan
    if len(feat):
        feat = feat.copy(); feat["gid"] = feat.gid.astype(str)
        fc = [c for c in NHL_FEAT_COLS if c in feat.columns]
        g = g.merge(feat[["gid"] + fc].drop_duplicates("gid"), on="gid", how="left")
    # official total includes the shootout deciding goal; fall back to summed skater goals if feat missing
    g["total_goals"] = g["tot"].where(g["tot"].notna(), g["player_goals_sum"])
    g = g[g.total_goals.notna()].copy()
    # explicit empty-net risk: as-of team pull seconds and empty-net rates (first game of a season is null => lagged)
    for c in ["pull_secs", "en_gf", "en_ga", "backup", "goalie_b2b", "g_workload"]:
        if c + "_h" in g.columns and c + "_a" in g.columns:
            g["en_risk_" + c + "_sum"] = g[c + "_h"].astype(float) + g[c + "_a"].astype(float)
            g["en_risk_" + c + "_max"] = np.maximum(g[c + "_h"].astype(float), g[c + "_a"].astype(float))
    if "close_p_ml_h" in g.columns:
        g["closeness"] = 1 - 2 * (g["close_p_ml_h"].astype(float) - 0.5).abs()
    if "team_gf10_h" in g.columns:
        g["exp_total_form"] = (g["team_gf10_h"] + g["team_ga10_a"] + g["team_gf10_a"] + g["team_ga10_h"]) / 2
    drop = {"team_h", "team_a", "date_h", "date_a", "season_h", "season_a", "gid", "date", "season", "tot", "ot", "so",
            "total_goals", "player_goals_sum"}
    feats = []
    for c in g.columns:
        if c in drop:
            continue
        g[c] = pd.to_numeric(g[c], errors="coerce")
        if pd.api.types.is_numeric_dtype(g[c]):
            g[c] = g[c].astype(np.float32); feats.append(c)
    g["sport"] = "NHL"
    return g.sort_values("date").reset_index(drop=True), feats

def nhl_baseline_asof(g, thr):
    """Walk-forward baseline probability of NO (total <= thr): league rate over strictly earlier dates,
    shrunk by closing-total bucket (weight 30)."""
    y = (g.total_goals <= thr).astype(float).values
    dates = g.date.values
    ct = g["close_tot_h"].values.astype(float) if "close_tot_h" in g.columns else np.full(len(g), np.nan)
    base = np.full(len(g), np.nan)
    for i in range(len(g)):
        prev = dates < dates[i]
        nprev = prev.sum()
        if nprev < 50:
            continue
        p_all = (y[prev].sum() + 1) / (nprev + 2)
        if np.isfinite(ct[i]):
            same = prev & (ct == ct[i])
            base[i] = (y[same].sum() + 30 * p_all) / (same.sum() + 30)
        else:
            base[i] = p_all
    return base

def _fit_generic_models(tr, te, feats, target_line=None, actual_col=None):
    preds = {}
    for kind in ["xgb", "lgbm", "catboost"]:
        try:
            preds["p_" + kind] = fit_predict_gbdt(kind, tr, te, feats)
        except Exception as e:
            log(f"    model {kind} failed: {str(e)[:160]}")
    try:
        q = QuantileResidualNet()
        act = tr[actual_col].values.astype(float) if actual_col else None
        line = np.full(len(tr), target_line) if target_line is not None else None
        q.fit(X_of(tr, feats).values, tr.ask.values, tr.hit.values.astype(int), act, line)
        preds["p_qnn"] = q.predict(X_of(te, feats).values, te.ask.values,
                                   np.full(len(te), target_line) if target_line is not None else None)
    except Exception as e:
        log(f"    model qnn failed: {str(e)[:160]}")
    return preds

def ws3_nhl(paths, ckpt, smoke):
    cp = os.path.join(ckpt, "ws3_nhl.parquet")
    if os.path.exists(cp):
        log("  WS3 NHL: resume from checkpoint")
        return pd.read_parquet(cp), {}
    g, feats = build_nhl_games(paths)
    if smoke:
        keep_idx = []
        for _, x in g.groupby("season"):
            keep_idx.extend(x.sample(min(len(x), 350), random_state=1).index.tolist())
        g = g.loc[sorted(keep_idx)].sort_values("date").reset_index(drop=True)
    rows = []
    for thr, name in [(9, "NHL_NO_over_9.5"), (10, "NHL_NO_over_10.5")]:
        gg = g.copy()
        gg["hit"] = (gg.total_goals <= thr).astype(int)
        gg["ask"] = nhl_baseline_asof(gg, thr)
        gg = gg[gg.ask.notna()].reset_index(drop=True)
        seasons = sorted(gg.season.unique())
        for i, s in enumerate(seasons):
            if i == 0:
                continue
            tr = gg[gg.season.isin(seasons[:i])]; te = gg[gg.season == s]
            if len(tr) < 200 or len(te) == 0 or tr.hit.nunique() < 2:
                continue
            o = te[["gid", "date", "season", "hit", "ask", "total_goals"]].copy()
            o["sport"] = "NHL"; o["fold"] = f"season_{s}"; o["target_name"] = name
            o["is_forward"] = str(s).startswith("2026")
            for k, v in _fit_generic_models(tr, te, feats, thr + 0.5, "total_goals").items():
                o[k] = v
            rows.append(o)
        log(f"  WS3 {name}: games {len(gg)} seasons {seasons} NO rate {gg.hit.mean():.4f}")
    res = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    atomic_save_df(res, cp)
    cover = {c: r4(g[c].notna().mean()) for c in feats if c.startswith("en_risk") or c in ("gq", "gsax", "crew", "backup_h")}
    return res, {"nhl_games": int(len(g)), "features": feats, "feature_coverage": cover}

def _tail_frame(d, sport, gid_col, season_col, cls_col, band_col, source):
    o = pd.DataFrame()
    o["gid"] = d[gid_col].astype(str)
    o["sport"] = sport
    o["cls"] = d[cls_col].astype(str)
    o["band_src"] = d[band_col].astype(str) if band_col and band_col in d.columns else ""
    o["hit"] = d["y"].astype(int)
    o["ask"] = d["p0"].astype(float)
    o["p_cla_p1"] = d["p1"].astype(float)
    o["season_key"] = d[season_col].astype(str)
    o["source"] = source
    return o

def ws3_tail_totals(paths, ckpt, smoke):
    cp = os.path.join(ckpt, "ws3_tail_totals.parquet")
    if os.path.exists(cp):
        log("  WS3 tail totals: resume from checkpoint")
        return pd.read_parquet(cp)
    frames = []
    for key, sport in [("cla085_nba", "NBA"), ("cla085_ncaab", "NCAAB")]:
        if key not in paths:
            continue
        d = pd.read_json(paths[key], lines=True)
        o = _tail_frame(d, sport, "id", "fold", "fam", "b", key)
        o["cls"] = o.cls + "_k" + d["k"].astype(int).astype(str)
        o["date"] = pd.to_datetime(d["fold"])
        o["is_forward"] = True  # CLA-085 walk-forward blocks are all 2026-27
        frames.append(o)
    if "cla086_nfl" in paths:
        d = pd.read_json(paths["cla086_nfl"], lines=True)
        o = _tail_frame(d, "NFL", "g", "s", "c", "wb", "cla086_nfl")
        wk = pd.to_numeric(d.g.astype(str).str.split("_").str[1], errors="coerce").fillna(0)
        o["date"] = pd.to_datetime(d.s.astype(int).astype(str) + "-09-01") + pd.to_timedelta(wk * 7, unit="D")
        o["is_forward"] = d.s.astype(int) >= 2026
        frames.append(o)
    mlb = None
    if "afl_mlb" in paths:
        mlb = pd.read_parquet(paths["afl_mlb"])
    elif "cla086_mlb" in paths:
        mlb = pd.read_json(paths["cla086_mlb"], lines=True)
    if mlb is not None:
        o = _tail_frame(mlb, "MLB", "g", "s", "c", "bk", "mlb_wf_legs")
        o["date"] = pd.to_datetime(o.gid.str.split("|").str[0], errors="coerce")
        o["is_forward"] = False  # MLB legs end 2025; no 2026-27 MLB forward holdout exists
        frames.append(o)
    if not frames:
        return pd.DataFrame()
    allt = pd.concat(frames, ignore_index=True)
    allt = allt[allt.date.notna()].reset_index(drop=True)
    out = []
    for sport, d in allt.groupby("sport"):
        d = d.reset_index(drop=True)
        if smoke and len(d) > 6000:
            d = d.sample(6000, random_state=2).reset_index(drop=True)
        # features: class/band codes, baseline logit, season progress
        d["cls_code"] = pd.factorize(d.cls)[0].astype(np.float32)
        d["band_code"] = pd.factorize(d.band_src)[0].astype(np.float32)
        d["logit_ask"] = logit(d.ask.values)
        d["cls_family"] = d.cls.str.extract(r"^([A-Za-z_]+?)(?:_k)?\d")[0].fillna(d.cls)
        feats = ["ask", "logit_ask", "cls_code", "band_code", "p_cla_p1"]
        if sport in ("NBA", "NCAAB"):
            # only a few 2026-27 blocks: expanding by fold date
            order = sorted(d.date.unique())
            splits = [(f"fold_{pd.Timestamp(x).date()}", d.date < x, d.date == x) for x in order[1:]]
        else:
            seasons = sorted(d.season_key.unique())
            splits = [(f"season_{s}", d.season_key.isin(seasons[:i]), d.season_key == s) for i, s in enumerate(seasons) if i >= 1]
        for fname, trm, tem in splits:
            tr = d[trm.values]; te = d[tem.values]
            if len(tr) < 200 or len(te) == 0 or tr.hit.nunique() < 2:
                continue
            o = te[["gid", "date", "sport", "cls", "cls_family", "band_src", "hit", "ask", "p_cla_p1", "is_forward", "source"]].copy()
            o["fold"] = fname
            for k, v in _fit_generic_models(tr, te, feats).items():
                o[k] = v
            out.append(o)
        log(f"  WS3 tail totals {sport}: legs {len(d)} splits {len(splits)}")
    res = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    atomic_save_df(res, cp)
    return res

def _split_forward(d):
    if d is None or len(d) == 0:
        return pd.DataFrame(), pd.DataFrame()
    fw = d[d.is_forward.astype(bool)]
    wf = d[~d.is_forward.astype(bool)]
    return wf, fw

def eval_ws3(nhl, tails):
    cands = []
    models = ["xgb", "lgbm", "catboost", "qnn", "ensemble"]
    if nhl is not None and len(nhl):
        nhl = add_ensembles(nhl)
        for name, d in nhl.groupby("target_name"):
            wf, fw = _split_forward(d)
            for mn in models:
                pc = "p_" + mn
                if pc not in d.columns:
                    continue
                cands.append({"workstream": "WS3_nhl_tail_total_no", "candidate": f"{name}|{mn}", "sport": "NHL",
                              "segment": name, "model": mn, "shadow_only": False,
                              "baseline_note": "baseline ask = as-of league NO rate by closing-total bucket (no market price in NHL game files)",
                              "wf_oos": candidate_metrics(wf, pc), "forward": candidate_metrics(fw, pc)})
    if tails is not None and len(tails):
        tails = add_ensembles(tails)
        for (sport, fam), d in tails.groupby(["sport", "cls_family"]):
            wf, fw = _split_forward(d)
            groups = [("family:" + str(fam), wf, fw)]
            for cls, dc in d.groupby("cls"):
                w2, f2 = _split_forward(dc)
                groups.append(("class:" + str(cls), w2, f2))
            for gname, w2, f2 in groups:
                for mn in models + ["cla_p1"]:
                    pc = "p_" + mn
                    if pc not in d.columns:
                        continue
                    cands.append({"workstream": "WS3_line_relative_tail_totals", "candidate": f"{sport}|{gname}|{mn}",
                                  "sport": sport, "segment": gname, "model": mn, "shadow_only": sport in SHADOW_SPORTS,
                                  "baseline_note": "baseline ask = p0 pooled as-of walk-forward table (no market price in booster extracts)",
                                  "wf_oos": candidate_metrics(w2, pc), "forward": candidate_metrics(f2, pc)})
    return cands

# ============================================================================= reference audits (real tickets)
def real_ticket_audit(paths):
    out = {}
    try:
        if "loss_legs" in paths:
            L = pd.read_json(paths["loss_legs"], lines=True)
            L["sport_n"] = norm_sport(L.sport)
            L = L[L.sport_n.isin(CORE) & L.result.isin(["hit", "miss"])].copy()
            L["series"] = L.ticker.astype(str).str.split("-").str[0]
            L["is_prot"] = L.series.str.contains("PROT")
            L["side_n"] = L.side.astype(str).str.upper()
            L["hit"] = (L.result == "hit").astype(int)
            L["ask"] = pd.to_numeric(L.ask, errors="coerce")
            L = L[L.ask.notna()]
            def summ(d):
                return {"n": int(len(d)), "hit_rate": r4(d.hit.mean()) if len(d) else None, "mean_ask": r4(d.ask.mean()) if len(d) else None}
            res = {"rows_core6_graded": int(len(L)), "prot_all": summ(L[L.is_prot])}
            for s, d in L[L.is_prot].groupby("sport_n"):
                res["prot_" + str(s)] = summ(d)
            hi = L[L.ask >= 0.80]
            res["prot_yes_ask80plus"] = summ(hi[hi.is_prot & (hi.side_n == "YES")])
            res["nonprot_yes_props_ask80plus"] = summ(hi[(~hi.is_prot) & (hi.side_n == "YES")])
            res["no_ask80plus"] = summ(hi[hi.side_n == "NO"])
            for lo, hh, b in BANDS:
                m = (L.ask >= lo) & (L.ask < hh)
                res["all_band_" + b] = summ(L[m]); res["prot_band_" + b] = summ(L[m & L.is_prot])
            for s, d in hi[hi.side_n == "NO"].groupby("sport_n"):
                res["no_ask80plus_" + str(s)] = summ(d)
            out["loss_autopsy_legs_all"] = res
    except Exception as e:
        out["loss_autopsy_legs_all"] = {"error": str(e)[:300]}
    try:
        if "tickets_csv" in paths:
            c = pd.read_csv(paths["tickets_csv"])
            c["sport_n"] = norm_sport(c.sport)
            c = c[c.sport_n.isin(CORE) & c.leg_result.isin(["hit", "miss"])].copy()
            c["hit"] = (c.leg_result == "hit").astype(int)
            c["prot"] = c.market_or_ticker.astype(str).str.split("-").str[0].str.contains("PROT") | (c.is_protected.astype(str) == "yes")
            c["price"] = pd.to_numeric(c.fill_price, errors="coerce")
            c["price"] = c.price.fillna(pd.to_numeric(c.closing_market_price, errors="coerce"))
            c["side_n"] = c.side.astype(str).str.lower().map({"yes": "YES", "more": "YES", "no": "NO", "less": "NO"})
            def summ2(d):
                return {"n": int(len(d)), "hit_rate": r4(d.hit.mean()) if len(d) else None,
                        "mean_price": r4(d.price.mean()) if d.price.notna().any() else None}
            res = {"rows_core6_graded": int(len(c)), "protected_all": summ2(c[c.prot]),
                   "protected_yes": summ2(c[c.prot & (c.side_n == "YES")])}
            hp = c[c.price >= 0.80]
            res["protected_price80plus"] = summ2(hp[hp.prot])
            res["no_price80plus"] = summ2(hp[hp.side_n == "NO"])
            for s, d in c[c.prot].groupby("sport_n"):
                res["protected_" + str(s)] = summ2(d)
            out["real_ticket_legs_export"] = res
    except Exception as e:
        out["real_ticket_legs_export"] = {"error": str(e)[:300]}
    return out

# ============================================================================= WS4 reports
def apply_promotion_gate(cands, min_n_forward=30):
    idx = [i for i, c in enumerate(cands) if c.get("forward", {}).get("p_clustered") is not None]
    p = np.array([cands[i]["forward"]["p_clustered"] for i in idx], float)
    q = bh_adjust(p)
    m = max(len(idx), 1)
    for j, i in enumerate(idx):
        cands[i]["forward"]["p_bonferroni"] = r4(min(1.0, p[j] * m))
        cands[i]["forward"]["q_bh"] = r4(q[j])
    for c in cands:
        f = c.get("forward", {}); w = c.get("wf_oos", {})
        t = f.get("t_clustered_conservative")
        reasons = []
        if c.get("shadow_only"):
            reasons.append("shadow_only_sport")
        if f.get("n", 0) < min_n_forward or t is None:
            reasons.append("no_or_small_forward_holdout")
        else:
            if t < 3.0:
                reasons.append("forward_clustered_t<3")
            if (f.get("p_bonferroni") if f.get("p_bonferroni") is not None else 1) >= 0.05:
                reasons.append("bonferroni_p>=0.05")
            if (f.get("q_bh") if f.get("q_bh") is not None else 1) >= 0.05:
                reasons.append("bh_q>=0.05")
            if (f.get("brier_delta_vs_ask") or 0) <= 0:
                reasons.append("no_brier_gain_vs_baseline")
        wt = w.get("t_clustered_conservative")
        if w.get("n", 0) > 0 and (wt is None or wt <= 0):
            reasons.append("wf_oos_not_positive")
        c["promotion"] = "PROMOTE" if not reasons else ("SHADOW" if c.get("shadow_only") or "no_or_small_forward_holdout" in reasons else "REJECT")
        c["promotion_reasons"] = reasons
    return {"n_tests_forward": int(len(idx)), "gate": "forward min(game,date)-clustered t of Brier improvement >= 3.0, Bonferroni p < 0.05, BH q < 0.05, Brier delta > 0, walk-forward OOS t > 0, not shadow-only, forward n >= %d" % min_n_forward}

def _fmt(x):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.4f}"
    return str(x)

def write_reports(report, out_dir):
    jp = os.path.join(out_dir, "batch02_right_tail_calibration_report.json")
    mp = os.path.join(out_dir, "batch02_right_tail_calibration_report.md")
    atomic_save_json(report, jp)
    meta = report["meta"]
    L = []
    L.append("# Runpod GPU Batch 02 - Right-Tail & 80-95%+ Calibration Report")
    L.append("")
    L.append("Generated: " + str(meta.get("finished_local")) + " (box local time, PT)  ")
    L.append("Mode: " + ("SMOKE (small sample, CPU)" if meta.get("smoke") else "FULL") + " | device: " + str(meta.get("env", {}).get("device_used")) + " | runtime: " + str(meta.get("runtime_s")) + " s")
    L.append("")
    L.append("Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only], NCAAF, MLB). Research only; safe exported inputs only.")
    L.append("")
    L.append("## Promotion gate")
    L.append("")
    L.append(report["promotion"]["gate"])
    L.append("")
    cs_all = report["candidates"]
    prom = [c for c in cs_all if c["promotion"] == "PROMOTE"]
    L.append(f"Candidates evaluated: {len(cs_all)}; PROMOTE: {len(prom)}; SHADOW: {sum(c['promotion'] == 'SHADOW' for c in cs_all)}; REJECT: {sum(c['promotion'] == 'REJECT' for c in cs_all)}")
    L.append("")
    hdr = "| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |"
    sep = "|" + "---|" * 17
    def row(c, split):
        m = c.get(split, {})
        vals = [c["candidate"], split, m.get("n"), m.get("hit_rate"), m.get("mean_pred"), m.get("mean_ask"),
                m.get("brier_delta_vs_ask"), m.get("logloss_delta_vs_ask"), m.get("ev_per_dollar"), m.get("ev_delta"),
                m.get("t_brier_game_clustered"), m.get("t_brier_date_clustered"), m.get("t_edge_game_clustered"),
                m.get("t_edge_date_clustered"), m.get("p_bonferroni") if split == "forward" else None,
                m.get("q_bh") if split == "forward" else None, c["promotion"]]
        return "| " + " | ".join(_fmt(v) for v in vals) + " |"
    if prom:
        L.append("### Promoted candidates"); L.append(""); L.append(hdr); L.append(sep)
        for c in prom:
            L.append(row(c, "wf_oos")); L.append(row(c, "forward"))
        L.append("")
    for ws in sorted(set(c["workstream"] for c in cs_all)):
        cs = [c for c in cs_all if c["workstream"] == ws]
        def keyf(c):
            t = c.get("forward", {}).get("t_clustered_conservative")
            if t is None:
                t = c.get("wf_oos", {}).get("t_clustered_conservative")
            return -(t if t is not None else -1e9)
        cs = sorted(cs, key=keyf)
        L.append(f"## {ws} ({len(cs)} candidates; top {min(40, len(cs))} by clustered t)")
        L.append(""); L.append(hdr); L.append(sep)
        for c in cs[:40]:
            L.append(row(c, "wf_oos")); L.append(row(c, "forward"))
        L.append("")
    L.append("## Prior player f_mean coverage (provided vs leak-free backfill)")
    L.append("")
    L.append("| dataset | sport | rows | provided f_mean | backfilled | any prior mean |")
    L.append("|---|---|---|---|---|---|")
    for r in report.get("prior_mean_coverage", []):
        L.append("| " + " | ".join(_fmt(r[k]) for k in ["dataset", "sport", "rows", "provided", "backfill", "any"]) + " |")
    L.append("")
    L.append("## Real-ticket reference audit")
    L.append("")
    L.append("~~~json")
    L.append(json.dumps(report.get("real_ticket_audit", {}), indent=1, default=str))
    L.append("~~~")
    L.append("")
    L.append("## Inputs, caveats")
    L.append("")
    for k, v in meta.get("inputs", {}).items():
        L.append(f"- {k}: {v}")
    for c in report.get("caveats", []):
        L.append(f"- caveat: {c}")
    for k, v in meta.get("workstream_status", {}).items():
        L.append(f"- workstream {k}: {v}")
    tmp = mp + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(tmp, mp)
    return jp, mp

# ============================================================================= main
def smoke_sample_legs(df, per_sport=3500):
    parts = []
    for s, d in df.groupby("sport"):
        if len(d) > per_sport:
            gids = pd.Series(d.gid.unique())
            gids = gids.sample(frac=min(1.0, per_sport / len(d) * 1.2), random_state=CFG["seed"])
            d = d[d.gid.isin(set(gids))]
        parts.append(d)
    return pd.concat(parts, ignore_index=True)

def coverage(df, name):
    rows = []
    for s, d in df.groupby("sport"):
        rows.append({"dataset": name, "sport": s, "rows": int(len(d)),
                     "provided": r4(d.f_mean.notna().mean()) if "f_mean" in d.columns else None,
                     "backfill": r4((d.prior_mean_src == "backfill").mean()), "any": r4(d.prior_mean.notna().mean())})
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None, help="root holding the safe inputs (research/ layout or flat)")
    ap.add_argument("--out-dir", default=None, help="output directory (default <script dir>/batch02_out)")
    ap.add_argument("--smoke", action="store_true", help="fast dry run on small samples (CPU)")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--workstreams", default="1,2,3", help="comma list of workstreams to run")
    ap.add_argument("--force", action="store_true", help="ignore workstream checkpoints")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = a.out_dir or os.path.join(here, "batch02_smoke_out" if a.smoke else "batch02_out")
    ckpt = os.path.join(out_dir, "ckpt")
    os.makedirs(ckpt, exist_ok=True)
    if a.force:
        for f in os.listdir(ckpt):
            os.remove(os.path.join(ckpt, f))
    try:
        import torch
        gpu = torch.cuda.is_available() and not a.cpu
        env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(),
               "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    except Exception as e:
        gpu = False; env = {"torch": f"missing: {e}"}
    CFG.update(smoke=a.smoke, gpu=gpu, device="cuda" if gpu else "cpu")
    if a.smoke:
        CFG.update(n_estimators=150, es=20, nn_epochs=4, nn_width=64, min_seg_train=60)
    for mod in ["xgboost", "lightgbm", "catboost", "sklearn", "scipy", "numpy", "pandas", "pyarrow"]:
        try:
            env[mod] = __import__(mod).__version__
        except Exception as e:
            env[mod] = f"missing: {e}"
    env["device_used"] = CFG["device"]
    log("env", json.dumps(env))
    paths, missing = resolve_inputs(a.data_dir)
    log("inputs found:", json.dumps(paths))
    if missing:
        log("inputs missing:", missing)
    if any(k not in paths for k in REQUIRED):
        log("FATAL: required inputs missing")
        return 2
    caveats = ["missing optional input: " + m for m in missing]
    t_load = time.time()
    legs = load_legs(paths)
    legs, finals = backfill_prior_mean(legs)
    legs = add_leg_features(legs)
    fwd = load_forward(paths, finals)
    fwd = add_leg_features(fwd)
    overlap = len(set(legs.gid) & set(fwd.gid))
    if overlap:
        fwd = fwd[~fwd.gid.isin(set(legs.gid))]
    if a.smoke:
        legs = smoke_sample_legs(legs)
        fwd = smoke_sample_legs(fwd, 2500)
    log(f"legs {legs.shape} forward {fwd.shape} hist/forward gid overlap removed {overlap}; load {time.time()-t_load:.1f}s")
    cov = coverage(legs, "fs_parlay_legs") + coverage(fwd, "fs_parlay_forward_legs")
    ncaaf = pd.read_parquet(paths["afl_ncaaf"]) if "afl_ncaaf" in paths else None
    if a.smoke and ncaaf is not None:
        ncaaf = ncaaf.sample(min(len(ncaaf), 3000), random_state=1)
    want = set(x.strip() for x in a.workstreams.split(","))
    status = {}
    cands = []
    info = {}
    if "1" in want:
        p_oos = os.path.join(ckpt, "ws1_oos_all.parquet"); p_fw = os.path.join(ckpt, "ws1_fwd_all.parquet")
        try:
            if os.path.exists(p_oos) and os.path.exists(p_fw):
                log("WS1: resume combined checkpoint"); ws1_oos = pd.read_parquet(p_oos); ws1_fwd = pd.read_parquet(p_fw)
            else:
                log("WS1 start"); ws1_oos, ws1_fwd, info["ws1"] = ws1(legs, fwd, ckpt, a.smoke)
                atomic_save_df(ws1_oos, p_oos); atomic_save_df(ws1_fwd, p_fw)
            cands += eval_ws1(ws1_oos, ws1_fwd)
            status["WS1"] = f"ok oos={len(ws1_oos)} forward={len(ws1_fwd)}"
        except Exception as e:
            status["WS1"] = f"FAILED: {e}"; log("WS1 FAILED", traceback.format_exc())
    if "2" in want:
        try:
            log("WS2 start"); o2, f2 = ws2(legs, fwd, ncaaf, ckpt, a.smoke)
            cands += eval_ws2(o2, f2)
            status["WS2"] = f"ok oos={len(o2)} forward={len(f2)}"
        except Exception as e:
            status["WS2"] = f"FAILED: {e}"; log("WS2 FAILED", traceback.format_exc())
    if "3" in want:
        nhl = tails = None
        try:
            log("WS3 NHL start"); nhl, info["ws3_nhl"] = ws3_nhl(paths, ckpt, a.smoke)
        except Exception as e:
            status["WS3_NHL"] = "FAILED: " + str(e); log("WS3 NHL FAILED", traceback.format_exc())
        try:
            log("WS3 tail totals start"); tails = ws3_tail_totals(paths, ckpt, a.smoke)
        except Exception as e:
            status["WS3_tails"] = "FAILED: " + str(e); log("WS3 tails FAILED", traceback.format_exc())
        try:
            cands += eval_ws3(nhl, tails)
            status["WS3"] = "nhl_rows=%d tail_rows=%d" % (0 if nhl is None else len(nhl), 0 if tails is None else len(tails))
            for k in ("WS3_NHL", "WS3_tails"):
                if k in status:
                    status["WS3"] += " " + status[k]
        except Exception as e:
            status["WS3"] = "FAILED eval: " + str(e); log("WS3 eval FAILED", traceback.format_exc())
    promo = apply_promotion_gate(cands)
    caveats += [
        "*PROT-style YES floor proxy on historical legs = player-prop YES, ask >= 0.80, line <= prior player mean (same definition as Batch 01); historical legs carry no PROT ticker.",
        "Backfilled prior mean = strictly past-only rolling mean of the player's realised stat over the previous <=30 games (earlier dates only), used where provided f_mean is null (NFL, NHL).",
        "Forward holdout fs_parlay_forward_legs has NBA, NCAAB, NHL only (no NFL/MLB/NCAAF) and no f_mean/actual; NBA forward prior means come from each player's final historical state; NHL forward player_key is a Kalshi id that does not match historical player names, so NHL forward PROT-style split is unavailable (NHL forward YES floors fall in nonprot segment).",
        "Forward Kalshi integer 'N+' lines are converted to N-0.5 to match the historical x.5 line convention.",
        "NHL total uses CLA-084 official total (includes shootout decider) when available.",
        "CLA-084 eng/eng_x/x6 are realised in-game empty-net outcomes and are excluded as features; empty-net risk uses lagged pull_secs/en_gf/en_ga plus goalie and closeness features.",
        "WS3 booster extracts have no market price; baseline 'ask' is the p0 pooled as-of walk-forward probability (NHL: as-of league NO rate by closing-total bucket).",
        "NFL 'close < 38' filter cannot be applied: nfl_wf_legs has no closing total column; NFL TC line-relative ceiling classes are evaluated instead.",
        "MLB total band bk='a' is the lowest total band per CLA-086 ordering (tl <= 7); MLB has no 2026-27 forward holdout.",
        "NCAAB candidates are shadow-only and never promoted.",
    ]
    report = {
        "meta": {"smoke": a.smoke, "env": env, "inputs": paths, "missing_inputs": missing, "runtime_s": round(time.time() - T0, 1),
                 "finished_local": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "workstream_status": status, "info": info,
                 "rows": {"legs": int(len(legs)), "forward": int(len(fwd))}},
        "promotion": promo,
        "prior_mean_coverage": cov,
        "real_ticket_audit": real_ticket_audit(paths),
        "candidates": cands,
        "caveats": caveats,
    }
    jp, mp = write_reports(report, out_dir)
    log(f"reports written: {jp} {mp}; candidates {len(cands)}; status {status}")
    failed = [k for k, v in status.items() if "FAILED" in str(v)]
    if failed or not cands:
        log("DONE with failures:", failed)
        return 1
    log("DONE")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
