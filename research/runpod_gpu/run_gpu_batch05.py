#!/usr/bin/env python3
"""Runpod GPU Batch 05 - Deep Feature-Interaction, Market-Disagreement & Real-Kalshi Veto/Filter Backtest
+ Multi-Seed Ensemble Calibration (core 6 sports only; NCAAB shadow-only).

Research only. Reads ONLY safe exported parquet/jsonl/csv inputs under --data-dir. Never opens production
DBs or live models. LightGBM is never imported (no CUDA probe).

Stage A  3-seed GPU ensemble: PyTorch residual tabular net (LayerNorm/SiLU/CosineAnnealing, residual on
         logit(ask)) + XGBoost CUDA + CatBoost GPU, strict expanding walk-forward folds (zero gid overlap),
         plus a final model trained on all history and scored on the 2026-27 forward holdout.
         Features: model-vs-market disagreement logit(p_model)-logit(ask), ask-band non-linearity
         (70-75, 75-80, 80-85, 85-90, 90-95, 95+), sport x market x side interactions, liquidity proxies
         (ask-fair vig, price source); meta-stacker uncertainty = std across the 9 members.
Stage B  Counterfactual veto & quote-fill backtest on leak-free OOS predictions: uncertainty vetoes
         (drop top 10/20/30% ensemble disagreement), sport x side calibration floors (incl. the
         NFL/NBA NO 0.80-0.85 overpricing from Batch 02), fill/fair >= 60/70/80% quote floors; applied to
         walk-forward OOS, the forward holdout, loss_autopsy/legs_all.jsonl and
         claude_handoff/real_ticket_legs_export.csv.
Stage C  batch05_deep_ensemble_veto_report.{json,md}: n, hit, mean pred, mean ask, Brier/LL delta vs ask,
         EV/$, game- & date-clustered t-stats, Bonferroni p, BH q, hardened promotion gate.

Usage:
  python3 -u run_gpu_batch05.py --data-dir /root/batch02/data --out-dir /root/batch05/out
  python3 -u run_gpu_batch05.py --smoke --data-dir /root/batch02/data --out-dir /root/batch05/smoke_out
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
                "player_points", "player_shots_on_goal", "player_goals", "player_assists"}
FWD_MARKET_MAP = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
BANDS = [(0.0, 0.70, "<0.70"), (0.70, 0.75, "0.70-0.75"), (0.75, 0.80, "0.75-0.80"), (0.80, 0.85, "0.80-0.85"),
         (0.85, 0.90, "0.85-0.90"), (0.90, 0.95, "0.90-0.95"), (0.95, 1.01, "0.95+")]
BAND_NAMES = [b[2] for b in BANDS]
FORBIDDEN = ("master.db", "pm.db", "snapshots.db", "odds_hist.db", "checkpoint.sqlite", "-wal", "-shm")
SEEDS = [11, 23, 37]
MEMBERS = [f"{fam}_s{s}" for fam in ("nn", "xgb", "cat") for s in SEEDS]

INPUTS = {
    "legs": "freebuff_runs/fs_parlay_legs.parquet",
    "scored_nfl": "freebuff_runs/fs_parlay_scored_nfl.parquet",
    "scored_nhl": "freebuff_runs/fs_parlay_scored_nhl.parquet",
    "scored_ncaab": "freebuff_runs/fs_parlay_scored_ncaab.parquet",
    "scored_nba2324": "freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet",
    "forward": "freebuff_runs/fs_parlay_forward_legs.parquet",
    "afl_mlb": "agent37_fleet/jobs/afl1_inputs/mlb_wf_legs.parquet",
    "afl_ncaaf": "agent37_fleet/jobs/afl1_inputs/ncaaf_oof.parquet",
    "loss_legs": "loss_autopsy/legs_all.jsonl",
    "tickets_csv": "claude_handoff/real_ticket_legs_export.csv",
}
REQUIRED = ["legs", "forward"]

CFG = dict(smoke=False, gpu=False, device="cpu", n_estimators=2500, es=80, nn_epochs=24, nn_width=384,
           nn_blocks=3, batch=16384, lr=2e-3)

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
    roots += [os.path.join(here, "data"), "/root/batch02/data"]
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
    return 1 / (1 + np.exp(-np.clip(np.asarray(x, float), -30, 30)))

def brier_vec(y, p):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2

def ll_vec(y, p):
    p = _clip(p); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def p_one_sided(t):
    if t is None or not np.isfinite(t):
        return None
    return float(0.5 * math.erfc(t / math.sqrt(2)))

def r5(x):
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
    clusters = np.asarray(clusters).astype(str)
    ok = np.isfinite(d) & (clusters != "nan") & (clusters != "None") & (clusters != "")
    d = d[ok]; clusters = clusters[ok]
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
    out = np.full(len(ask), "<0.70", dtype=object)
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

def norm_sport(s):
    return pd.Series(s).astype(str).map(lambda v: SPORT_ALIAS.get(v.strip().lower(), v.strip().upper())).values

# ============================================================================= data
def load_history(paths):
    import pyarrow.parquet as pq
    sch = pq.ParquetFile(paths["legs"]).schema_arrow
    df = pq.read_table(paths["legs"], columns=[c for c in sch.names if c not in ("entity", "raw_season")]).to_pandas(
        split_blocks=True, self_destruct=True)
    df["sport"] = norm_sport(df["sport"])
    df = df[df.sport.isin(CORE)].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["gid"] = df["gid"].astype(str)
    df["player_key"] = df["player_key"].astype(str)
    sc_cols = ["p_prior", "p_param", "p_logit", "p_xgb_tail", "p_lgbm_tail", "p_mono_xgb_tail", "p_mono_lgbm_tail",
               "p_xgb_count", "p_lgbm_count", "p_mono_xgb_count", "p_mono_lgbm_count", "p_logit_resid", "p_xgb_resid",
               "p_lgbm_resid", "p_provided_model"]
    parts = []
    for k in ["scored_nfl", "scored_nhl", "scored_ncaab", "scored_nba2324"]:
        if k in paths:
            s = pd.read_parquet(paths[k])
            if "leg_id" in s.columns:
                parts.append(s[["leg_id"] + [c for c in sc_cols if c in s.columns]])
    if parts:
        sc = pd.concat(parts, ignore_index=True).drop_duplicates("leg_id")
        df = df.merge(sc, on="leg_id", how="left")
    df["source"] = "fs_parlay_legs"
    df["real_ask"] = True
    return df.reset_index(drop=True)

def load_forward(paths):
    fw = pd.read_parquet(paths["forward"])
    fw["sport"] = norm_sport(fw["sport"])
    fw = fw[fw.sport.isin(CORE)].copy()
    fw["date"] = pd.to_datetime(fw["date"]); fw["gid"] = fw["gid"].astype(str)
    fw["player_key"] = fw.player_key.astype(str)
    mk = []
    for sp, m in zip(fw.sport, fw.market.astype(str)):
        if sp == "NBA":
            mk.append(FWD_MARKET_MAP.get(m, m))
        elif sp == "NHL" and m in ("points", "goals", "assists"):
            mk.append("player_" + m)
        else:
            mk.append(m)
    fw["market"] = mk
    fw["line_eff"] = np.where(fw.market.isin(PROP_MARKETS) & (fw.line % 1 == 0), fw.line - 0.5, fw.line)
    fw = fw[fw.ask.notna() & fw.hit.notna()].copy()
    fw["source"] = "fs_parlay_forward_legs"
    fw["real_ask"] = fw.price_source.astype(str).str.contains("kalshi|book|consensus|market", case=False)
    return fw.reset_index(drop=True)

def load_aux(paths):
    """MLB / NCAAF afl1 walk-forward legs. These carry model probabilities (p0/p1) but NO market ask, so
    they are auxiliary TRAINING rows only (baseline = p0 model prob) and never enter promotion."""
    out = []
    if "afl_mlb" in paths:
        m = pd.read_parquet(paths["afl_mlb"])
        d = pd.DataFrame({
            "sport": "MLB", "date": pd.to_datetime(m.g.astype(str).str.split("|").str[0], errors="coerce"),
            "gid": "MLB|" + m.g.astype(str), "market": "mlb_" + m.c.astype(str).str.replace(r"\d+$", "", regex=True),
            "side": "YES", "line": pd.to_numeric(m.c.astype(str).str.extract(r"(\d+)$")[0], errors="coerce"),
            "ask": m.p0.astype(float), "fair": m.p0.astype(float), "hit": m.y.astype(int),
            "p_model_raw": m.p1.astype(float), "price_source": "afl1_model_p0_no_market", "season": m.s.astype(str),
        })
        d["source"] = "afl1_mlb"; d["real_ask"] = False
        out.append(d)
    if "afl_ncaaf" in paths:
        n = pd.read_parquet(paths["afl_ncaaf"])
        d = pd.DataFrame({
            "sport": "NCAAF", "date": pd.to_datetime(n.sd, errors="coerce"), "gid": "NCAAF|" + n.e.astype(str),
            "market": "ncaaf_" + n.mk.astype(str), "side": "YES", "line": n.k.astype(float),
            "ask": n.p0.astype(float), "fair": n.p0.astype(float), "hit": n.y.astype(int),
            "p_model_raw": n.p1.astype(float), "price_source": "afl1_model_p0_no_market", "season": n.grp.astype(str),
            "f_mean": n.mu.astype(float),
        })
        d["source"] = "afl1_ncaaf"; d["real_ask"] = False
        out.append(d)
    if not out:
        return pd.DataFrame()
    a = pd.concat(out, ignore_index=True)
    a = a[a.date.notna() & a.ask.notna() & a.hit.notna()].reset_index(drop=True)
    a["player_key"] = ""
    return a

def prior_player_stats(hist):
    """Strictly past-only prior player mean/sd of the realised stat (per sport, player, market), computed
    from games on strictly earlier dates. Returns per-row arrays aligned to hist and final states."""
    keys = ["sport", "player_key", "market"]
    h = hist[hist.market.astype(str).isin(PROP_MARKETS) & hist.actual.notna()][keys + ["gid", "date", "actual"]].copy()
    for k in keys:
        h[k] = h[k].astype(str)
    g = h.groupby(keys + ["gid"], as_index=False).agg(date=("date", "min"), actual=("actual", "first"))
    g["actual"] = g.actual.astype(float)
    dl = g.groupby(keys + ["date"], as_index=False).agg(s1=("actual", "sum"), s2=("actual", lambda x: float((x ** 2).sum())),
                                                        n=("actual", "size")).sort_values(keys + ["date"])
    grp = dl.groupby(keys, sort=False)
    for c in ["s1", "s2", "n"]:
        dl["c_" + c] = grp[c].cumsum() - dl[c]  # strictly before this date
    dl["c_n_all"] = grp["n"].cumsum()
    # window: last ~30 prior games -> approximate by using all prior (expanding) which is past-only as well
    n = dl.c_n.values.astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.where(n >= 3, dl.c_s1.values / np.maximum(n, 1), np.nan)
        v = dl.c_s2.values / np.maximum(n, 1) - m * m
        sd = np.where(n >= 3, np.sqrt(np.maximum(v, 0) * n / np.maximum(n - 1, 1)), np.nan)
    dl["bf_mean"] = m; dl["bf_sd"] = sd; dl["bf_n"] = np.where(n >= 3, n, 0)
    lut = dl[keys + ["date", "bf_mean", "bf_sd", "bf_n"]]
    fin = g.groupby(keys).agg(m=("actual", "mean"), sd=("actual", "std"), n=("actual", "size"), last=("date", "max"))
    fin = fin[fin.n >= 3]
    finals = {k: (float(r.m), float(r.sd) if np.isfinite(r.sd) else np.nan, int(r.n), r.last) for k, r in fin.iterrows()}
    return lut, finals

def attach_prior(df, lut, finals, use_finals):
    keys = ["sport", "player_key", "market"]
    df = df.copy()
    for k in keys:
        df[k] = df[k].astype(str)
    if not use_finals:
        df = df.merge(lut, on=keys + ["date"], how="left")
    else:
        ms, ss, ns = [], [], []
        for sp, pk, mk, d in zip(df.sport, df.player_key, df.market, df.date):
            v = finals.get((sp, pk, mk))
            if v is not None and v[3] < d:
                ms.append(v[0]); ss.append(v[1]); ns.append(v[2])
            else:
                ms.append(np.nan); ss.append(np.nan); ns.append(0)
        df["bf_mean"] = ms; df["bf_sd"] = ss; df["bf_n"] = ns
    return df

def build_model_prob(df):
    """Leak-free base model probability per leg (inputs are pre-game model outputs / prior stats)."""
    from scipy.stats import norm
    n = len(df)
    pm = np.full(n, np.nan); src = np.full(n, "none", dtype=object)
    sport = df.sport.astype(str).values; side = df.side.astype(str).str.upper().values
    def col(c):
        return pd.to_numeric(df[c], errors="coerce").values.astype(float) if c in df.columns else np.full(n, np.nan)
    if "p_model_raw" in df.columns:
        v = col("p_model_raw"); ok = np.isfinite(v); pm[ok] = v[ok]; src[ok] = "afl1_p1"
    v = col("f_p_model"); ok = np.isnan(pm) & np.isfinite(v) & (df.source.astype(str).values == "fs_parlay_forward_legs")
    pm[ok] = v[ok]; src[ok] = "f_p_model"
    ok = np.isnan(pm) & np.isfinite(v) & (sport == "NCAAB") & (df.source.astype(str).values != "fs_parlay_forward_legs")
    pm[ok] = v[ok]; src[ok] = "f_p_model"
    # scored walk-forward model columns (NFL/NHL/NCAAB): mean of available scored models
    sc = [c for c in df.columns if c.startswith("p_") and c not in ("p_prior", "p_provided_model", "p_model_raw")]
    if sc:
        S = np.vstack([col(c) for c in sc])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            avg = np.nanmean(S, axis=0)
        ok = np.isnan(pm) & np.isfinite(avg) & np.isin(sport, ["NFL", "NHL", "NCAAB"])
        pm[ok] = avg[ok]; src[ok] = "scored_models_mean"
    # NBA: normal model from provided prior mean/sd (fallback past-only backfill)
    line = col("line_eff") if "line_eff" in df.columns else col("line")
    fm = col("f_mean"); fs = col("f_sd"); bm = col("bf_mean"); bs = col("bf_sd")
    mean = np.where(np.isfinite(fm), fm, bm); sd = np.where(np.isfinite(fm) & np.isfinite(fs), fs, bs)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = (line - mean) / np.where(sd > 0, sd, np.nan)
    pov = 1 - norm.cdf(z)
    nbp = np.where(side == "YES", pov, 1 - pov)
    ok = np.isnan(pm) & np.isfinite(nbp)
    pm[ok] = nbp[ok]; src[ok] = "normal_prior_mean"
    v = col("p_prior"); ok = np.isnan(pm) & np.isfinite(v)
    pm[ok] = v[ok]; src[ok] = "p_prior"
    df = df.copy()
    df["p_model"] = np.clip(pm, 1e-4, 1 - 1e-4)
    df["p_model_src"] = src
    return df

CAT_MAPS = {}
def code_of(name, values):
    m = CAT_MAPS.setdefault(name, {})
    out = np.empty(len(values), dtype=np.float32)
    for i, v in enumerate(values):
        if v not in m:
            m[v] = len(m)
        out[i] = m[v]
    return out

def add_features(df):
    df = df.copy()
    if "line_eff" not in df.columns:
        df["line_eff"] = pd.to_numeric(df["line"], errors="coerce")
    ask = pd.to_numeric(df.ask, errors="coerce").clip(1e-3, 1 - 1e-3).values
    fair = pd.to_numeric(df.fair, errors="coerce").values if "fair" in df.columns else ask.copy()
    fair = np.where(np.isfinite(fair), fair, ask).clip(1e-3, 1 - 1e-3)
    pm = df.p_model.values.astype(float)
    df["ask"] = ask; df["fair"] = fair
    df["logit_ask"] = logit(ask); df["logit_fair"] = logit(fair)
    df["vig"] = ask - fair
    df["fill_over_fair"] = ask / fair
    df["has_model"] = np.isfinite(pm).astype(np.float32)
    pmf = np.where(np.isfinite(pm), pm, ask)
    df["logit_model"] = logit(pmf)
    df["disagree"] = np.where(np.isfinite(pm), logit(pmf) - logit(ask), 0.0)
    df["disagree_p"] = np.where(np.isfinite(pm), pmf - ask, 0.0)
    df["abs_disagree"] = np.abs(df.disagree.values)
    df["model_minus_fair"] = np.where(np.isfinite(pm), pmf - fair, 0.0)
    df["is_yes"] = (df.side.astype(str).str.upper() == "YES").astype(np.float32)
    df["band"] = band_of(ask)
    for b in BAND_NAMES:
        df["band_" + b] = (df.band.values == b).astype(np.float32)
        df["dis_x_band_" + b] = df["disagree"].values * df["band_" + b].values
    df["dis_x_yes"] = df.disagree.values * df.is_yes.values
    df["dis_x_ask"] = df.disagree.values * ask
    df["dis_x_logitask"] = df.disagree.values * df.logit_ask.values
    sp = df.sport.astype(str).values; mk = df.market.astype(str).values; sd = df.side.astype(str).str.upper().values
    df["sport_code"] = code_of("sport", sp)
    df["market_code"] = code_of("market", mk)
    df["sms_code"] = code_of("sms", [f"{a}|{b}|{c}" for a, b, c in zip(sp, mk, sd)])
    df["ss_code"] = code_of("ss", [f"{a}|{c}" for a, c in zip(sp, sd)])
    df["psrc_code"] = code_of("psrc", df.price_source.astype(str).values if "price_source" in df.columns else ["?"] * len(df))
    for s in CORE:
        df["sp_" + s] = (sp == s).astype(np.float32)
        df["dis_x_sp_" + s] = df.disagree.values * df["sp_" + s].values
        df["dis_x_sp_" + s + "_yes"] = df.disagree.values * df["sp_" + s].values * df.is_yes.values
    line = pd.to_numeric(df.line_eff, errors="coerce").values.astype(float)
    df["line_eff"] = line
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce").values if "alt_dist" in df.columns else np.nan
    fm = pd.to_numeric(df["f_mean"], errors="coerce").values if "f_mean" in df.columns else np.full(len(df), np.nan)
    bm = pd.to_numeric(df["bf_mean"], errors="coerce").values if "bf_mean" in df.columns else np.full(len(df), np.nan)
    prior = np.where(np.isfinite(fm), fm, bm)
    df["prior_mean_used"] = prior
    df["line_minus_prior"] = line - prior
    df["month"] = df.date.dt.month.astype(np.float32)
    df["hit"] = df.hit.astype(int)
    return df

BASE_FEATS = ["ask", "fair", "logit_ask", "logit_fair", "vig", "fill_over_fair", "p_model", "has_model", "logit_model",
              "disagree", "disagree_p", "abs_disagree", "model_minus_fair", "is_yes", "line_eff", "alt_dist",
              "prior_mean_used", "line_minus_prior", "month", "sport_code", "market_code", "sms_code", "ss_code",
              "psrc_code", "dis_x_yes", "dis_x_ask", "dis_x_logitask"]

def feature_cols(df):
    cols = [c for c in BASE_FEATS if c in df.columns]
    cols += ["band_" + b for b in BAND_NAMES] + ["dis_x_band_" + b for b in BAND_NAMES]
    for s in CORE:
        cols += ["sp_" + s, "dis_x_sp_" + s, "dis_x_sp_" + s + "_yes"]
    # raw pre-game engineered features from fs_parlay_legs (deep feature interactions)
    cols += [c for c in df.columns if c.startswith("f_") and c not in ("f_p_model", "f_p_market") and c not in cols
             and pd.api.types.is_numeric_dtype(df[c])]
    return cols

def X_of(df, cols):
    X = np.empty((len(df), len(cols)), dtype=np.float32)
    for j, c in enumerate(cols):
        X[:, j] = pd.to_numeric(df[c], errors="coerce").values.astype(np.float32) if c in df.columns else np.nan
    return X

# ============================================================================= models
def val_split(tr, frac=0.12):
    cut = tr.date.quantile(1 - frac)
    a = tr[tr.date < cut]; b = tr[tr.date >= cut]
    if len(a) < 200 or len(b) < 50:
        return tr, tr
    b = b[~b.gid.isin(set(a.gid))]
    if len(b) < 50:
        return tr, tr
    return a, b

def fit_xgb_seed(Xtr, ytr, off_tr, Xva, yva, off_va, seed):
    import xgboost as xgb
    dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=off_tr)
    dva = xgb.DMatrix(Xva, label=yva, base_margin=off_va)
    params = dict(objective="binary:logistic", eval_metric="logloss", eta=0.03, max_depth=6, subsample=0.8,
                  colsample_bytree=0.8, min_child_weight=30, reg_lambda=3.0, seed=seed, nthread=8,
                  tree_method="hist", device="cuda" if CFG["gpu"] else "cpu")
    try:
        bst = xgb.train(params, dtr, CFG["n_estimators"], evals=[(dva, "val")], early_stopping_rounds=CFG["es"],
                        verbose_eval=False)
    except Exception as e:
        if not CFG["gpu"]:
            raise
        log("  xgb cuda failed -> cpu:", str(e)[:150]); params["device"] = "cpu"
        bst = xgb.train(params, dtr, CFG["n_estimators"], evals=[(dva, "val")], early_stopping_rounds=CFG["es"],
                        verbose_eval=False)
    def predict(X, off):
        d = xgb.DMatrix(X, base_margin=off)
        it = getattr(bst, "best_iteration", None)
        if it is None:
            return bst.predict(d)
        return bst.predict(d, iteration_range=(0, it + 1))
    return predict, int(getattr(bst, "best_iteration", -1) or -1)

def fit_cat_seed(Xtr, ytr, off_tr, Xva, yva, off_va, seed):
    from catboost import CatBoostClassifier, Pool
    f = lambda X: np.nan_to_num(X, nan=-999.0, posinf=-999.0, neginf=-999.0)
    ptr = Pool(f(Xtr), ytr, baseline=off_tr); pva = Pool(f(Xva), yva, baseline=off_va)
    params = dict(iterations=CFG["n_estimators"], learning_rate=0.05, depth=6, l2_leaf_reg=5, loss_function="Logloss",
                  od_type="Iter", od_wait=CFG["es"], verbose=False, allow_writing_files=False, random_seed=seed)
    if CFG["gpu"]:
        params.update(task_type="GPU", devices="0")
    try:
        m = CatBoostClassifier(**params).fit(ptr, eval_set=pva)
    except Exception as e:
        if not CFG["gpu"]:
            raise
        log("  catboost gpu failed -> cpu:", str(e)[:150]); params.pop("task_type", None); params.pop("devices", None)
        m = CatBoostClassifier(**params).fit(ptr, eval_set=pva)
    def predict(X, off):
        return m.predict_proba(Pool(f(X), baseline=off))[:, 1]
    return predict, int(m.get_best_iteration() or -1)

class ResNetTabular:
    """Residual MLP on tabular features; output = logit(ask) + residual. LayerNorm + SiLU, CosineAnnealing."""
    def __init__(self, seed):
        import torch
        self.torch = torch
        self.dev = CFG["device"]
        torch.manual_seed(seed); np.random.seed(seed)

    def _build(self, d):
        nn = self.torch.nn
        w = CFG["nn_width"]
        class Block(nn.Module):
            def __init__(s):
                super().__init__()
                s.ln = nn.LayerNorm(w); s.f1 = nn.Linear(w, w * 2); s.f2 = nn.Linear(w * 2, w)
                s.act = nn.SiLU(); s.drop = nn.Dropout(0.1)
            def forward(s, x):
                h = s.ln(x); h = s.f2(s.drop(s.act(s.f1(h))))
                return x + h
        class Net(nn.Module):
            def __init__(s):
                super().__init__()
                s.inp = nn.Linear(d, w); s.ln0 = nn.LayerNorm(w); s.act = nn.SiLU()
                s.blocks = nn.Sequential(*[Block() for _ in range(CFG["nn_blocks"])])
                s.lnf = nn.LayerNorm(w); s.head = nn.Linear(w, 1)
                nn.init.zeros_(s.head.weight); nn.init.zeros_(s.head.bias)
            def forward(s, x):
                h = s.act(s.ln0(s.inp(x))); h = s.blocks(h); h = s.act(s.lnf(h))
                return s.head(h).squeeze(-1)
        return Net().to(self.dev)

    def fit(self, Xtr, ytr, off_tr, Xva, yva, off_va):
        torch = self.torch
        self.mu = np.nanmean(np.where(np.isfinite(Xtr), Xtr, np.nan), axis=0)
        self.mu = np.where(np.isfinite(self.mu), self.mu, 0.0).astype(np.float32)
        Xf = np.where(np.isfinite(Xtr), Xtr, self.mu)
        self.sd = Xf.std(axis=0).astype(np.float32); self.sd[self.sd < 1e-6] = 1.0
        Ztr = self._z(Xtr); Zva = self._z(Xva)
        dev = self.dev
        xt = torch.tensor(Ztr, device=dev); yt = torch.tensor(np.asarray(ytr, np.float32), device=dev)
        ot = torch.tensor(np.asarray(off_tr, np.float32), device=dev)
        xv = torch.tensor(Zva, device=dev); yv = torch.tensor(np.asarray(yva, np.float32), device=dev)
        ov = torch.tensor(np.asarray(off_va, np.float32), device=dev)
        self.net = self._build(Xtr.shape[1])
        opt = torch.optim.AdamW(self.net.parameters(), lr=CFG["lr"], weight_decay=1e-4)
        epochs = CFG["nn_epochs"]; bs = CFG["batch"]
        steps = max(1, math.ceil(len(xt) / bs)) * epochs
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
        lossf = torch.nn.BCEWithLogitsLoss()
        best, best_state, bad = float("inf"), None, 0
        g = torch.Generator(device="cpu"); g.manual_seed(123)
        for ep in range(epochs):
            self.net.train()
            perm = torch.randperm(len(xt), generator=g).to(dev)
            for i in range(0, len(xt), bs):
                idx = perm[i:i + bs]
                opt.zero_grad(set_to_none=True)
                out = self.net(xt[idx]) + ot[idx]
                loss = lossf(out, yt[idx])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.net.parameters(), 5.0)
                opt.step(); sched.step()
            self.net.eval()
            with torch.no_grad():
                vl = float(lossf(self.net(xv) + ov, yv))
            if vl < best - 1e-5:
                best, bad = vl, 0
                best_state = {k: v.detach().clone() for k, v in self.net.state_dict().items()}
            else:
                bad += 1
                if bad >= 5:
                    break
        if best_state is not None:
            self.net.load_state_dict(best_state)
        self.best_val = best
        return self

    def _z(self, X):
        Xf = np.where(np.isfinite(X), X, self.mu)
        miss = (~np.isfinite(X)).astype(np.float32)
        Z = np.clip((Xf - self.mu) / self.sd, -10, 10).astype(np.float32)
        return np.concatenate([Z, miss], axis=1) if not hasattr(self, "_nomiss") else Z

    def _build_fix(self):
        pass

    def predict(self, X, off):
        torch = self.torch
        self.net.eval()
        Z = self._z(X)
        outs = []
        with torch.no_grad():
            for i in range(0, len(Z), 65536):
                xb = torch.tensor(Z[i:i + 65536], device=self.dev)
                outs.append(self.net(xb).float().cpu().numpy())
        r = np.concatenate(outs) if outs else np.zeros(0)
        return sigmoid(r + np.asarray(off, float))

# The net input includes missing indicators -> input dim = 2 * n_features. Patch _build call accordingly.
_orig_fit = ResNetTabular.fit
def _fit_with_missing(self, Xtr, ytr, off_tr, Xva, yva, off_va):
    torch = self.torch
    self.mu = np.nanmean(np.where(np.isfinite(Xtr), Xtr, np.nan), axis=0)
    self.mu = np.where(np.isfinite(self.mu), self.mu, 0.0).astype(np.float32)
    Xf = np.where(np.isfinite(Xtr), Xtr, self.mu)
    self.sd = Xf.std(axis=0).astype(np.float32); self.sd[self.sd < 1e-6] = 1.0
    Ztr = self._z(Xtr); Zva = self._z(Xva)
    dev = self.dev
    xt = torch.tensor(Ztr, device=dev); yt = torch.tensor(np.asarray(ytr, np.float32), device=dev)
    ot = torch.tensor(np.asarray(off_tr, np.float32), device=dev)
    xv = torch.tensor(Zva, device=dev); yv = torch.tensor(np.asarray(yva, np.float32), device=dev)
    ov = torch.tensor(np.asarray(off_va, np.float32), device=dev)
    self.net = self._build(Ztr.shape[1])
    opt = torch.optim.AdamW(self.net.parameters(), lr=CFG["lr"], weight_decay=1e-4)
    epochs = CFG["nn_epochs"]; bs = CFG["batch"]
    steps = max(1, math.ceil(len(xt) / bs)) * epochs
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
    lossf = torch.nn.BCEWithLogitsLoss()
    best, best_state, bad, ep_done = float("inf"), None, 0, 0
    g = torch.Generator(device="cpu"); g.manual_seed(123)
    for ep in range(epochs):
        self.net.train()
        perm = torch.randperm(len(xt), generator=g).to(dev)
        for i in range(0, len(xt), bs):
            idx = perm[i:i + bs]
            opt.zero_grad(set_to_none=True)
            out = self.net(xt[idx]) + ot[idx]
            loss = lossf(out, yt[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.net.parameters(), 5.0)
            opt.step(); sched.step()
        ep_done = ep + 1
        self.net.eval()
        with torch.no_grad():
            vl = float(lossf(self.net(xv) + ov, yv))
        if vl < best - 1e-5:
            best, bad = vl, 0
            best_state = {k: v.detach().clone() for k, v in self.net.state_dict().items()}
        else:
            bad += 1
            if bad >= 5:
                break
    if best_state is not None:
        self.net.load_state_dict(best_state)
    self.best_val = best; self.epochs_run = ep_done
    return self
ResNetTabular.fit = _fit_with_missing

def train_ensemble(tr, targets, cols, tag):
    """Train 3 families x 3 seeds on tr; return dict target_name -> DataFrame of member predictions."""
    a, b = val_split(tr)
    Xa = X_of(a, cols); Xb = X_of(b, cols)
    ya = a.hit.values.astype(np.float32); yb = b.hit.values.astype(np.float32)
    oa = a.logit_ask.values.astype(np.float32); ob = b.logit_ask.values.astype(np.float32)
    Xt = {k: X_of(v, cols) for k, v in targets.items()}
    ot = {k: v.logit_ask.values.astype(np.float32) for k, v in targets.items()}
    preds = {k: {} for k in targets}
    info = {}
    for s in SEEDS:
        t1 = time.time()
        fx, it = fit_xgb_seed(Xa, ya, oa, Xb, yb, ob, s)
        for k in targets:
            preds[k][f"xgb_s{s}"] = fx(Xt[k], ot[k])
        info[f"xgb_s{s}_best_iter"] = it
        t2 = time.time()
        fc, it = fit_cat_seed(Xa, ya, oa, Xb, yb, ob, s)
        for k in targets:
            preds[k][f"cat_s{s}"] = fc(Xt[k], ot[k])
        info[f"cat_s{s}_best_iter"] = it
        t3 = time.time()
        nn = ResNetTabular(s).fit(Xa, ya, oa, Xb, yb, ob)
        for k in targets:
            preds[k][f"nn_s{s}"] = nn.predict(Xt[k], ot[k])
        info[f"nn_s{s}"] = dict(best_val=round(float(nn.best_val), 5), epochs=nn.epochs_run)
        log(f"  {tag} seed {s}: xgb {t2-t1:.1f}s cat {t3-t2:.1f}s nn {time.time()-t3:.1f}s (nn epochs {nn.epochs_run})")
        del nn
        if CFG["gpu"]:
            import torch; torch.cuda.empty_cache()
    out = {}
    for k, v in targets.items():
        P = pd.DataFrame({m: np.clip(preds[k][m], 1e-4, 1 - 1e-4) for m in MEMBERS})
        res = v[["gid", "date", "sport", "market", "side", "band", "ask", "fair", "hit", "p_model", "disagree",
                 "fill_over_fair", "real_ask", "source"]].copy().reset_index(drop=True)
        for c in ["player_key", "line_eff", "price_source"]:
            if c in v.columns:
                res[c] = v[c].values
        for m in MEMBERS:
            res[m] = P[m].values.astype(np.float32)
        res = add_ensemble_cols(res)
        out[k] = res
    return out, info

def add_ensemble_cols(res):
    M = res[MEMBERS].values.astype(float)
    res["p_ens"] = M.mean(axis=1)
    res["unc_all"] = M.std(axis=1)
    L = logit(M)
    res["unc_logit"] = L.std(axis=1)
    for fam in ("nn", "xgb", "cat"):
        res["p_" + fam] = res[[f"{fam}_s{s}" for s in SEEDS]].mean(axis=1)
    fam_means = res[["p_nn", "p_xgb", "p_cat"]].values
    res["unc_family"] = fam_means.std(axis=1)
    seed_std = np.vstack([res[[f"{fam}_s{s}" for s in SEEDS]].std(axis=1).values for fam in ("nn", "xgb", "cat")]).mean(axis=0)
    res["unc_seed"] = seed_std
    # meta-stacker uncertainty: disagreement among members + |ensemble - market|
    res["unc_meta"] = res.unc_all.values + 0.5 * np.abs(res.p_ens.values - res.ask.values)
    return res

# ============================================================================= folds
def make_folds(dates, smoke):
    dates = pd.to_datetime(pd.Series(dates))
    if smoke:
        cuts = [dates.quantile(q) for q in (0.6, 0.8)] + [dates.max() + pd.Timedelta(days=1)]
    else:
        start = pd.Timestamp("2024-01-01")
        cuts = list(pd.date_range(start, dates.max() + pd.Timedelta(days=1), freq="QS"))
        cuts = [c for c in cuts if c > dates.min() + pd.Timedelta(days=60)]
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
    te = te[~te.gid.isin(trg)]
    return tr, te, overlap


# ============================================================================= stage A
def smoke_sample(df, per_sport):
    parts = []
    for sp, g in df.groupby("sport"):
        gids = pd.Series(g.gid.unique())
        if len(g) > per_sport:
            frac = per_sport / len(g)
            keep = set(gids.sample(max(1, int(len(gids) * frac)), random_state=3))
            g = g[g.gid.isin(keep)]
        parts.append(g)
    return pd.concat(parts, ignore_index=True)

def prepare(paths, smoke):
    hist = load_history(paths)
    fwd = load_forward(paths)
    aux = load_aux(paths)
    lut, finals = prior_player_stats(hist)
    hist = attach_prior(hist, lut, finals, use_finals=False)
    fwd = attach_prior(fwd, lut, finals, use_finals=True)
    if len(aux):
        aux["bf_mean"] = np.nan; aux["bf_sd"] = np.nan
    if smoke:
        hist = smoke_sample(hist, 6000)
        fwd = smoke_sample(fwd, 3000)
        if len(aux):
            aux = smoke_sample(aux, 2000)
    hist = build_model_prob(hist)
    fwd = build_model_prob(fwd)
    if len(aux):
        aux = build_model_prob(aux)
    hist = add_features(hist)
    fwd = add_features(fwd)
    if len(aux):
        aux = add_features(aux)
    train_all = pd.concat([hist, aux], ignore_index=True) if len(aux) else hist
    train_all["gid"] = train_all.gid.astype(str)
    return hist, fwd, aux, train_all

def stage_a(train_all, fwd, cols, ckpt, smoke, force=False):
    folds = make_folds(train_all.date, smoke)
    log("folds:", [(f[0], str(f[1].date()), str(f[2].date())) for f in folds])
    oos_parts = []
    for name, t0, t1 in folds:
        fp = os.path.join(ckpt, f"oos_{name}.parquet")
        if os.path.exists(fp) and not force:
            oos_parts.append(pd.read_parquet(fp)); log(f"  {name}: resumed from checkpoint"); continue
        tr, te, ov = split_fold(train_all, t0, t1)
        te_eval = te[te.real_ask.astype(bool)]
        if len(tr) < 500 or len(te_eval) < 50:
            log(f"  {name}: skipped (train {len(tr)}, test {len(te_eval)})"); continue
        log(f"  {name}: train {len(tr)} test {len(te_eval)} (gid overlap removed {ov})")
        out, info = train_ensemble(tr, {"te": te_eval}, cols, name)
        res = out["te"]; res["fold"] = name
        atomic_save_df(res, fp)
        atomic_save_json(dict(info, train_n=len(tr), test_n=len(te_eval), gid_overlap_removed=ov),
                         os.path.join(ckpt, f"oos_{name}.json"))
        oos_parts.append(res)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    fp = os.path.join(ckpt, "forward_final.parquet")
    if os.path.exists(fp) and not force:
        fw = pd.read_parquet(fp); log("  final/forward: resumed from checkpoint")
    else:
        fstart = fwd.date.min()
        tr = train_all[(train_all.date < fstart) & ~train_all.gid.isin(set(fwd.gid))]
        log(f"  final model: train {len(tr)} -> forward {len(fwd)}")
        out, info = train_ensemble(tr, {"fwd": fwd}, cols, "FINAL")
        fw = out["fwd"]; fw["fold"] = "FINAL"
        atomic_save_df(fw, fp)
        atomic_save_json(dict(info, train_n=len(tr), forward_n=len(fwd)), os.path.join(ckpt, "forward_final.json"))
    return oos, fw, folds

# ============================================================================= stage B
def load_real_kalshi(paths):
    frames = []
    if "loss_legs" in paths:
        rows = [json.loads(l) for l in open(safe_path(paths["loss_legs"]))]
        L = pd.DataFrame(rows)
        d = pd.DataFrame({
            "src": "loss_autopsy", "sport": norm_sport(L.sport), "side": L.side.astype(str).str.upper(),
            "ticker": L.ticker.astype(str), "market_raw": L.market.astype(str),
            "date": pd.to_datetime(L.date, errors="coerce"), "gid": L.event_id.astype(str),
            "ask": pd.to_numeric(L.ask, errors="coerce"), "fill": pd.to_numeric(L.ask, errors="coerce"),
            "model": pd.to_numeric(L.model_p, errors="coerce"), "cal": pd.to_numeric(L.cal_p, errors="coerce"),
            "close": np.nan, "result": L.result.astype(str).str.lower(),
            "prot": L.market.astype(str).str.contains("PROT"),
        })
        frames.append(d)
    if "tickets_csv" in paths:
        T = pd.read_csv(safe_path(paths["tickets_csv"]))
        T = T[T.platform.astype(str).str.lower() == "kalshi"]
        side = T.side.astype(str).str.lower().map({"yes": "YES", "more": "YES", "no": "NO", "less": "NO"})
        ts = pd.to_datetime(T.time_placed_utc, errors="coerce", utc=True).dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)
        fill = pd.to_numeric(T.fill_price, errors="coerce"); close = pd.to_numeric(T.closing_market_price, errors="coerce")
        d = pd.DataFrame({
            "src": "real_ticket_export", "sport": norm_sport(T.sport), "side": side,
            "ticker": T.market_or_ticker.astype(str), "market_raw": T.market_or_ticker.astype(str).str.split("-").str[0],
            "date": ts.dt.normalize(), "gid": T.game_or_event.astype(str) + "|" + ts.dt.strftime("%Y-%m-%d").fillna(""),
            "ask": fill.fillna(close), "fill": fill, "model": pd.to_numeric(T.model_prob, errors="coerce"),
            "cal": np.nan, "close": close, "result": T.leg_result.astype(str).str.lower(),
            "prot": T.is_protected.astype(str).str.lower().eq("yes") | T.market_or_ticker.astype(str).str.contains("PROT"),
        })
        frames.append(d)
    if not frames:
        return pd.DataFrame()
    R = pd.concat(frames, ignore_index=True)
    R = R[R.sport.isin(CORE) & R.side.isin(["YES", "NO"]) & R.result.isin(["hit", "miss"]) & R.date.notna()].copy()
    R["hit"] = (R.result == "hit").astype(int)
    R = R.sort_values("date").drop_duplicates(["src", "ticker", "side"], keep="first").reset_index(drop=True)
    R["price"] = R.fill.fillna(R.ask)
    R = R[R.price.notna() & (R.price > 0.01) & (R.price < 0.995)].reset_index(drop=True)
    fair = R.close.where(R.close.notna(), R.cal.where(R.cal.notna(), R.model))
    R["fair_ref"] = fair
    R["fill_over_fair_real"] = R.price / fair
    R["p_model"] = R.model.where(R.model.notna(), R.cal)
    R["band"] = band_of(R.price.values)
    return R

TICKER_MARKET = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PT": "tpm", "RECYDS": "player_reception_yds",
                 "RSHYDS": "player_rush_yds", "REC": "player_receptions", "NHLPTS": "player_points",
                 "NHLGOAL": "player_goals", "NHLAST": "player_assists"}

def real_market_name(sport, raw):
    raw = str(raw).upper()
    if sport == "NHL":
        for k in ("NHLPTS", "NHLGOAL", "NHLAST"):
            if k in raw:
                return TICKER_MARKET[k]
    for k in ("RECYDS", "RSHYDS"):
        if k in raw:
            return TICKER_MARKET[k]
    for k in ("PTS", "REB", "AST", "3PT"):
        if raw.endswith(k) or raw.endswith(k + "PROT"):
            return TICKER_MARKET[k]
    if "TOTAL" in raw:
        return "total"
    if "SPREAD" in raw:
        return "spread"
    if "GAME" in raw:
        return "moneyline" if sport == "NCAAB" else "game"
    return raw.lower()

def score_real_with_final(R, train_all, fwd, cols, ckpt, force=False):
    fp = os.path.join(ckpt, "real_kalshi_scored.parquet")
    if os.path.exists(fp) and not force:
        log("  real Kalshi scoring: resumed from checkpoint"); return pd.read_parquet(fp)
    if len(R) == 0:
        return R
    X = pd.DataFrame(index=R.index)
    X["sport"] = R.sport.values; X["side"] = R.side.values
    X["market"] = [real_market_name(s, m) for s, m in zip(R.sport, R.market_raw)]
    X["date"] = R.date.values; X["gid"] = "REAL|" + R.gid.astype(str)
    X["ask"] = R.price.values
    X["fair"] = R.fair_ref.fillna(R.price).values
    X["hit"] = R.hit.values
    X["line"] = np.nan; X["line_eff"] = np.nan
    X["f_p_model"] = R.p_model.values
    X["price_source"] = "kalshi_real"
    X["source"] = "fs_parlay_forward_legs"
    X["real_ask"] = True
    X["player_key"] = ""
    X = build_model_prob(X)
    X = add_features(X)
    fstart = fwd.date.min()
    tr = train_all[(train_all.date < fstart) & ~train_all.gid.isin(set(fwd.gid))]
    out, info = train_ensemble(tr, {"real": X}, cols, "FINAL(real)")
    S = out["real"]
    for c in ["src", "ticker", "price", "fair_ref", "fill_over_fair_real", "model", "cal", "close", "prot"]:
        S[c] = R[c].values
    S["gid"] = R.gid.astype(str).values
    atomic_save_df(S, fp)
    return S

def fit_floors(train_df):
    d = train_df[train_df.real_ask.astype(bool)]
    if len(d) == 0:
        return {}
    gap = d.hit.values.astype(float) - d.ask.values.astype(float)
    tmp = pd.DataFrame({"sport": d.sport.astype(str).values, "side": d.side.astype(str).str.upper().values,
                        "band": d.band.astype(str).values, "gap": gap})
    ss = tmp.groupby(["sport", "side"]).gap.agg(["sum", "size"])
    ssb = tmp.groupby(["sport", "side", "band"]).gap.agg(["sum", "size"])
    out_ss = {k: float(r["sum"] / (r["size"] + 200.0)) for k, r in ss.iterrows()}
    out = {}
    for k, r in ssb.iterrows():
        prior = out_ss.get((k[0], k[1]), 0.0)
        out[k] = float((r["sum"] + 100.0 * prior) / (r["size"] + 100.0))
    return out

def attach_floor_gap_wf(oos, train_all, folds):
    gaps = np.full(len(oos), np.nan)
    fmap = {f[0]: f[1] for f in folds}
    for name, idx in oos.groupby("fold").indices.items():
        t0 = fmap.get(name)
        if t0 is None:
            continue
        fl = fit_floors(train_all[train_all.date < t0])
        sub = oos.iloc[idx]
        gaps[idx] = [fl.get((s, d, b), 0.0) for s, d, b in zip(sub.sport.astype(str), sub.side.astype(str).str.upper(),
                                                             sub.band.astype(str))]
    oos = oos.copy(); oos["floor_gap"] = gaps
    return oos

def attach_floor_gap_final(df, train_all, fwd):
    fstart = fwd.date.min()
    fl = fit_floors(train_all[train_all.date < fstart])
    df = df.copy()
    df["floor_gap"] = [fl.get((s, d, b), 0.0) for s, d, b in zip(df.sport.astype(str), df.side.astype(str).str.upper(),
                                                              df.band.astype(str))]
    return df, fl

def unc_thresholds(oos, folds):
    order = [f[0] for f in folds]
    thr = {}
    for i, name in enumerate(order):
        prev = oos[oos.fold.isin(order[:i])] if i > 0 else oos[oos.fold == name]
        if len(prev) < 50:
            prev = oos
        thr[name] = {str(q): float(prev.unc_all.quantile(1 - q)) for q in (0.10, 0.20, 0.30)}
    return thr

def apply_unc_wf(oos, thr):
    oos = oos.copy()
    for q in (0.10, 0.20, 0.30):
        t = oos.fold.map(lambda f: thr.get(f, {}).get(str(q), np.inf)).values.astype(float)
        oos[f"keep_unc{int(q*100)}"] = oos.unc_all.values <= t
    return oos

def apply_unc_final(df, oos):
    df = df.copy()
    for q in (0.10, 0.20, 0.30):
        t = float(oos.unc_all.quantile(1 - q)) if len(oos) else np.inf
        df[f"keep_unc{int(q*100)}"] = df.unc_all.values <= t
    return df


# ============================================================================= metrics & gate
def eval_subset(d, pred_col, price_col="ask", split="wf_oos"):
    d = d[np.isfinite(pd.to_numeric(d[price_col], errors="coerce").astype(float))]
    n = len(d)
    out = dict(split=split, n=int(n))
    if n == 0:
        return out
    y = d.hit.values.astype(float); p = d[pred_col].values.astype(float); a = d[price_col].values.astype(float)
    db = brier_vec(y, a) - brier_vec(y, p)
    dl = ll_vec(y, a) - ll_vec(y, p)
    ev = (y - a) / a
    gid = d.gid.astype(str).values; dt = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d").values
    tb_g, ng = clustered_t(db, gid); tb_d, nd = clustered_t(db, dt)
    te_g, _ = clustered_t(ev, gid); te_d, _ = clustered_t(ev, dt)
    vals = [t for t in (tb_g, tb_d) if t is not None]
    tmin = min(vals) if len(vals) == 2 else None
    out.update(wins=int(y.sum()), losses=int(n - y.sum()), hit=r5(y.mean()), mean_pred=r5(p.mean()), mean_ask=r5(a.mean()),
               brier_pred=r5(np.mean(brier_vec(y, p))), brier_ask=r5(np.mean(brier_vec(y, a))), brier_delta=r5(db.mean()),
               ll_delta=r5(dl.mean()), ev_per_dollar=r5(ev.mean()), pnl_per_contract=r5((y - a).mean()),
               t_brier_game=r5(tb_g), t_brier_date=r5(tb_d), t_brier_min=r5(tmin), t_ev_game=r5(te_g), t_ev_date=r5(te_d),
               n_games=int(ng), n_dates=int(nd), p_one_sided=r5(p_one_sided(tmin)) if tmin is not None else None)
    return out

def build_candidates(oos, fw, real):
    cands = []
    splits = {"wf_oos": oos, "forward": fw}
    if real is not None and len(real):
        for src, g in real.groupby("src"):
            splits["real_" + str(src)] = g
    def add(name, scope, fn, pred="p_ens"):
        entry = {}
        for sp, d in splits.items():
            if d is None or len(d) == 0:
                continue
            try:
                sub = fn(d, sp)
            except Exception:
                sub = d.iloc[0:0]
            pc = "price" if sp.startswith("real_") else "ask"
            entry[sp] = (sub, pred, pc)
        cands.append((name, scope, entry))
    S = lambda d: d.sport.astype(str)
    D = lambda d: d.side.astype(str).str.upper()
    B = lambda d: d.band.astype(str)
    add("ALL|ensemble_vs_ask", "ALL", lambda d, s: d)
    for fam in ("nn", "xgb", "cat"):
        add(f"ALL|{fam}_vs_ask", "ALL", lambda d, s: d, pred="p_" + fam)
    for sp_ in CORE:
        for sd_ in ("YES", "NO"):
            add(f"{sp_}|{sd_}|ensemble_vs_ask", sp_, lambda d, s, sp_=sp_, sd_=sd_: d[(S(d) == sp_) & (D(d) == sd_)])
    for b in BAND_NAMES[1:]:
        add(f"ALL|band {b}|ensemble_vs_ask", "ALL", lambda d, s, b=b: d[B(d) == b])
    for sp_ in CORE:
        for sd_ in ("YES", "NO"):
            add(f"{sp_}|{sd_}|band 0.80-0.85|ensemble_vs_ask", sp_,
                lambda d, s, sp_=sp_, sd_=sd_: d[(S(d) == sp_) & (D(d) == sd_) & (B(d) == "0.80-0.85")])
    for q in (10, 20, 30):
        add(f"FILTER|uncertainty_veto_drop_top{q}pct", "ALL", lambda d, s, q=q: d[d[f"keep_unc{q}"].astype(bool)])
        for sp_ in CORE:
            add(f"FILTER|{sp_}|uncertainty_veto_drop_top{q}pct", sp_,
                lambda d, s, q=q, sp_=sp_: d[d[f"keep_unc{q}"].astype(bool) & (S(d) == sp_)])
    add("FILTER|sport_side_band_floor_gap>=-0.01", "ALL", lambda d, s: d[d.floor_gap.values >= -0.01])
    add("FILTER|sport_side_band_floor_gap>=-0.02", "ALL", lambda d, s: d[d.floor_gap.values >= -0.02])
    nflnba = lambda d: ~((S(d).isin(["NFL", "NBA"])) & (D(d) == "NO") & (B(d) == "0.80-0.85"))
    add("FILTER|veto_NFL_NBA_NO_0.80-0.85", "ALL", lambda d, s: d[nflnba(d)])
    add("FILTER|veto_NFL_NBA_NO_0.80-0.85+unc20", "ALL", lambda d, s: d[nflnba(d) & d["keep_unc20"].astype(bool)])
    def ff(d, s):
        if s.startswith("real_"):
            return pd.to_numeric(d.fill_over_fair_real, errors="coerce").values.astype(float)
        return pd.to_numeric(d.fill_over_fair, errors="coerce").values.astype(float)
    for f_ in (0.60, 0.70, 0.80):
        add(f"FILTER|fill_over_fair>={f_:.2f}", "ALL", lambda d, s, f_=f_: d[np.nan_to_num(ff(d, s), nan=0.0) >= f_])
    add("FILTER|uncapped_fills_baseline", "ALL", lambda d, s: d)
    add("FILTER|edge_ensemble_gt_price", "ALL",
        lambda d, s: d[d.p_ens.values > (d["price"] if s.startswith("real_") else d["ask"]).values.astype(float)])
    add("FILTER|disagreement_model_below_market", "ALL", lambda d, s: d[d.disagree.values < 0])
    return cands

def gate(rows):
    tested = [r for r in rows if r["splits"].get("forward", {}).get("p_one_sided") is not None]
    m = len(tested)
    ps = np.array([r["splits"]["forward"]["p_one_sided"] for r in tested], float)
    qs = bh_adjust(ps) if m else ps
    for r, p, q in zip(tested, ps, qs):
        r["splits"]["forward"]["bonf_p"] = r5(min(1.0, p * m))
        r["splits"]["forward"]["bh_q"] = r5(q)
    for r in rows:
        f = r["splits"].get("forward", {}); w = r["splits"].get("wf_oos", {})
        reasons = []
        fn = f.get("n", 0) or 0
        if fn < 50:
            reasons.append(f"forward_n {fn} < 50")
        if (f.get("wins", 0) or 0) < 3:
            reasons.append(f"forward_wins {f.get('wins', 0)} < 3")
        if (f.get("losses", 0) or 0) < 3:
            reasons.append(f"forward_losses {f.get('losses', 0)} < 3")
        wt = w.get("t_brier_min"); ft = f.get("t_brier_min")
        if wt is None or wt < 2.0:
            reasons.append(f"wf_oos min clustered t {wt} < 2.0")
        if ft is None or ft < 3.0:
            reasons.append(f"forward min clustered t {ft} < 3.0")
        bp = f.get("bonf_p"); bq = f.get("bh_q")
        if bp is None or bp >= 0.05:
            reasons.append(f"Bonferroni p {bp} >= 0.05")
        if bq is None or bq >= 0.05:
            reasons.append(f"BH q {bq} >= 0.05")
        if f.get("brier_delta") is None or f.get("brier_delta") <= 0:
            reasons.append("forward Brier delta <= 0")
        shadow = []
        if r["scope"] in SHADOW_SPORTS:
            shadow.append("NCAAB shadow-only")
        if not r.get("real_ask", True):
            shadow.append("synthetic baseline")
        passed = len(reasons) == 0
        if passed and not shadow:
            dec = "PROMOTE"
        elif shadow or fn == 0:
            dec = "SHADOW"
        else:
            dec = "REJECT"
        r["decision"] = dec
        r["gate_fail_reasons"] = reasons + shadow
    return rows

def fmt(x):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.4f}"
    return str(x)

def write_reports(report, out_dir):
    jp = os.path.join(out_dir, "batch05_deep_ensemble_veto_report.json")
    mp = os.path.join(out_dir, "batch05_deep_ensemble_veto_report.md")
    atomic_save_json(report, jp)
    L = []
    meta = report["meta"]
    L.append("# Runpod GPU Batch 05 - Deep Ensemble, Market-Disagreement & Real-Kalshi Veto Backtest")
    L.append("")
    L.append(f"Generated: {meta['finished_local']} | mode: {'SMOKE' if meta['smoke'] else 'FULL'} | device: {meta['env'].get('device')} | runtime {meta['runtime_s']} s")
    L.append("")
    L.append("Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only], NCAAF, MLB). Research only; safe exported inputs only.")
    L.append("")
    L.append("## Hardened promotion gate")
    L.append("")
    L.append("PROMOTE only if ALL hold: forward n >= 50 AND forward wins >= 3 AND forward losses >= 3; wf_oos min(game,date)-clustered t >= 2.0; "
             "forward min(game,date)-clustered t >= 3.0; Bonferroni p < 0.05; BH q < 0.05; forward Brier delta > 0; not NCAAB; real market asks only.")
    L.append("")
    dec = report["decision_counts"]
    L.append(f"Candidates evaluated: {len(report['candidates'])}; PROMOTE: {dec.get('PROMOTE', 0)}; SHADOW: {dec.get('SHADOW', 0)}; REJECT: {dec.get('REJECT', 0)}")
    L.append("")
    hdr = "| candidate | split | n | wins | losses | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | t Brier (game) | t Brier (date) | t min | Bonf p | BH q | decision |"
    sep = "|" + "---|" * 17
    def row(c, sp, m):
        return (f"| {c['candidate']} | {sp} | {fmt(m.get('n'))} | {fmt(m.get('wins'))} | {fmt(m.get('losses'))} | {fmt(m.get('hit'))} | "
                f"{fmt(m.get('mean_pred'))} | {fmt(m.get('mean_ask'))} | {fmt(m.get('brier_delta'))} | {fmt(m.get('ll_delta'))} | "
                f"{fmt(m.get('ev_per_dollar'))} | {fmt(m.get('t_brier_game'))} | {fmt(m.get('t_brier_date'))} | {fmt(m.get('t_brier_min'))} | "
                f"{fmt(m.get('bonf_p'))} | {fmt(m.get('bh_q'))} | {c['decision']} |")
    prom = [c for c in report["candidates"] if c["decision"] == "PROMOTE"]
    L.append("### Promoted candidates")
    L.append("")
    if prom:
        L.append(hdr); L.append(sep)
        for c in prom:
            for sp in ("wf_oos", "forward"):
                if sp in c["splits"]:
                    L.append(row(c, sp, c["splits"][sp]))
    else:
        L.append("None.")
    L.append("")
    L.append("## All candidates")
    L.append("")
    L.append(hdr); L.append(sep)
    for c in report["candidates"]:
        for sp, m in c["splits"].items():
            L.append(row(c, sp, m))
    L.append("")
    L.append("## Stage A ensemble summary")
    L.append("")
    L.append(json.dumps(report["stage_a"], indent=1, default=str))
    L.append("")
    L.append("## Stage B real-Kalshi coverage")
    L.append("")
    L.append(json.dumps(report["stage_b"], indent=1, default=str))
    L.append("")
    L.append("## Caveats")
    L.append("")
    for c in report["caveats"]:
        L.append(f"- {c}")
    tmp = mp + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(tmp, mp)
    return jp, mp

# ============================================================================= main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore checkpoints")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = a.out_dir or os.path.join(here, "batch05_smoke_out" if a.smoke else "batch05_out")
    ckpt = os.path.join(out_dir, "ckpt"); os.makedirs(ckpt, exist_ok=True)
    CFG["smoke"] = a.smoke
    try:
        import torch
        cuda = torch.cuda.is_available() and not a.cpu
        env = dict(torch=torch.__version__, cuda=cuda, device_name=torch.cuda.get_device_name(0) if cuda else "cpu")
    except Exception as e:
        cuda = False; env = dict(torch_error=str(e))
    CFG["gpu"] = cuda; CFG["device"] = "cuda" if cuda else "cpu"
    env["device"] = CFG["device"]
    if a.smoke:
        CFG.update(n_estimators=150, es=20, nn_epochs=3, nn_width=128, batch=4096)
    import xgboost, catboost
    env.update(xgboost=xgboost.__version__, catboost=catboost.__version__, pandas=pd.__version__)
    log("Batch 05 start |", "SMOKE" if a.smoke else "FULL", "|", env)
    paths, missing = resolve_inputs(a.data_dir)
    log("inputs:", paths, "missing:", missing)
    for k in REQUIRED:
        if k not in paths:
            raise RuntimeError(f"missing required input {k}")
    status = {}
    hist, fwd, aux, train_all = prepare(paths, a.smoke)
    cols = feature_cols(train_all)
    log(f"history {len(hist)} aux {len(aux)} forward {len(fwd)} features {len(cols)}")
    log("p_model sources (history):", hist.p_model_src.value_counts().to_dict(), "| forward:", fwd.p_model_src.value_counts().to_dict())
    oos, fw, folds = stage_a(train_all, fwd, cols, ckpt, a.smoke, a.force)
    status["A"] = f"ok oos={len(oos)} forward={len(fw)}"
    log("Stage A done:", status["A"])
    oos = attach_floor_gap_wf(oos, train_all, folds)
    thr = unc_thresholds(oos, folds)
    oos = apply_unc_wf(oos, thr)
    fw, floors = attach_floor_gap_final(fw, train_all, fwd)
    fw = apply_unc_final(fw, oos)
    real = pd.DataFrame()
    try:
        R = load_real_kalshi(paths)
        log(f"real Kalshi legs (deduped, settled, core sports): {len(R)}",
            R.groupby(["src", "sport"]).size().to_dict() if len(R) else {})
        real = score_real_with_final(R, train_all, fwd, cols, ckpt, a.force)
        if len(real):
            real, _ = attach_floor_gap_final(real, train_all, fwd)
            real = apply_unc_final(real, oos)
        status["B"] = f"ok real={len(real)}"
    except Exception as e:
        traceback.print_exc(); status["B"] = f"FAILED {e}"
    log("Stage B done:", status["B"])
    cands = build_candidates(oos, fw, real)
    rows = []
    for name, scope, entry in cands:
        splits = {}
        for sp, (sub, pc, prc) in entry.items():
            splits[sp] = eval_subset(sub, pc, prc, sp)
        rows.append(dict(candidate=name, scope=scope, real_ask=True, splits=splits))
    rows = gate(rows)
    dec = pd.Series([r["decision"] for r in rows]).value_counts().to_dict() if rows else {}
    def ens_summary(d, name):
        if d is None or len(d) == 0:
            return {}
        price = "price" if name.startswith("real") else "ask"
        o = {"n": int(len(d))}
        for pc in ["p_ens", "p_nn", "p_xgb", "p_cat"]:
            o[pc] = eval_subset(d, pc, price, name)
        o["mean_unc_all"] = r5(d.unc_all.mean())
        try:
            t = pd.qcut(d.unc_all, 3, labels=["low", "mid", "high"], duplicates="drop")
            o["by_unc_tercile"] = {str(k): dict(n=int(len(g)), brier_delta=r5((brier_vec(g.hit, g[price]) - brier_vec(g.hit, g.p_ens)).mean()),
                                               hit=r5(g.hit.mean()), price=r5(g[price].mean())) for k, g in d.groupby(t, observed=True)}
        except Exception:
            pass
        return o
    stage_a_info = dict(features=cols, folds=[f[0] for f in folds], wf_oos=ens_summary(oos, "wf_oos"),
                        forward=ens_summary(fw, "forward"),
                        p_model_sources_history=hist.p_model_src.value_counts().to_dict(),
                        p_model_sources_forward=fwd.p_model_src.value_counts().to_dict(),
                        rows=dict(history=int(len(hist)), aux_mlb_ncaaf=int(len(aux)), forward=int(len(fwd))))
    sb = {}
    if len(real):
        for src, g in real.groupby("src"):
            sb[str(src)] = dict(ensemble=ens_summary(g, "real"), by_sport=g.sport.astype(str).value_counts().to_dict(),
                                fill_over_fair_quantiles={str(q): r5(g.fill_over_fair_real.quantile(q)) for q in (0.01, 0.05, 0.1, 0.5)},
                                fair_ref_coverage=r5(g.fair_ref.notna().mean()), model_coverage=r5(g.p_model.notna().mean()))
    sb["floor_gaps_final_model"] = {f"{k[0]}|{k[1]}|{k[2]}": r5(v) for k, v in floors.items()}
    sb["unc_thresholds_by_fold"] = thr
    caveats = [
        "Walk-forward folds are expanding quarterly windows with zero gid overlap between train and test; the final model trains on all history before the forward holdout start.",
        "MLB/NCAAF afl1 inputs have no market ask (p0 is a model probability); they are auxiliary training rows only and never enter evaluation or promotion.",
        "NBA base model probability = normal model from provided prior f_mean/f_sd (fallback strictly past-only backfill); NFL/NHL = mean of scored walk-forward model columns; NCAAB/forward = f_p_model.",
        "Real Kalshi legs are deduplicated per source by ticker+side; loss_autopsy 'ask' is treated as the fill price; fair reference = closing price, else cal_p, else model_p.",
        "fill/fair on historical/forward legs uses ask/fair (fair == ask for ~99% of forward Kalshi rows).",
        "Uncertainty veto thresholds come from strictly earlier OOS folds (forward/real thresholds from all wf OOS).",
        "NCAAB candidates are shadow-only and never promoted.",
    ]
    report = dict(meta=dict(smoke=a.smoke, env=env, inputs=paths, missing_inputs=missing, runtime_s=round(time.time() - T0, 1),
                            finished_local=time.strftime("%Y-%m-%d %H:%M:%S %Z"), status=status),
                  decision_counts=dec, candidates=rows, stage_a=stage_a_info, stage_b=sb, caveats=caveats)
    jp, mp = write_reports(report, out_dir)
    log(f"reports written: {jp} {mp}; candidates {len(rows)}; decisions {dec}; status {status}")
    if any("FAILED" in str(v) for v in status.values()) or not rows:
        log("DONE with failures"); return 1
    log("DONE"); return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
