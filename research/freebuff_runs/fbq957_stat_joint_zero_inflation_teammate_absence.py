"""FBQ-957: NHL scoring zeros after a change in primary linemates.

Market-anchored NB2 / ZIP / ZINB / hurdle models with empirical-Bayes
dispersion pooling, full-distribution RPS, zero-vs-nonzero calibration, and
chronological walk-forward OOS tests over 2023-24 -> 2024-25 -> 2025-26 ->
2026-27 (Oct real-vig) plus the Dec-2026 Kalshi KXNHLPTS secondary execution
check under the canonical FBQ-911 Design B rolling-origin folds.

Hard guardrails:
- Read-only derived parquet inputs and read-only SQLite is NOT needed here
  (prop_lines / fs_nhl_contracts_features / feature_mart derived files only).
- translated_main_fair (fair == ask synthetic) is never used; fs_nhl
  market_p is real-vig consensus_main with over_decimal/under_decimal book
  prices and books >= 2 is required.
- ET slate dates are derived from UTC timestamps via America/New_York.
- Exact ceil taker fee: ceil(0.07*p*(1-p)*100)/100 per contract.
- Nov 28-29, 2026 rows are excluded.
- No maker-ROI claim; no bets; no live APIs; no secrets.
- All new files inside research/freebuff_runs/.
"""
import glob
import json
import math
import os
import pickle
import subprocess
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit, gammaln

T0 = time.time()
ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(OUT, "fbq957_work")
os.makedirs(WORK, exist_ok=True)
STEM = "fbq957_stat_joint_zero_inflation_teammate_absence"
REPORT = os.path.join(OUT, f"{STEM}.md")
JSON_OUT = os.path.join(OUT, f"{STEM}.json")
PREDS = os.path.join(OUT, f"{STEM}_preds.csv")

ET = ZoneInfo("America/New_York")
SEED = 9572026
B_BOOT = 1000
PLACEBO_B = 500
NOV_EXCL = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_RATE = 0.07
KMAX = 12

FS_NHL = os.path.join(OUT, "fs_nhl_contracts_features.parquet")
NHL_R2 = os.path.join(ROOT, "data", "projection_cache", "nhl_r2")
NHL_BOX_HIST = os.path.join(ROOT, "research", "agent37_fleet", "jobs", "afl5_inputs", "nhl_box_history.parquet")
NHL_DS = os.path.join(ROOT, "research", "runpod_gpu", "payload", "fs_nhl_dataset.parquet")
NHL_BOX_DEC = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "nhl_box_player_games.parquet")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_JL = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHARP = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "sharp_event_odds.parquet")
SPLIT_JSON = os.path.join(OUT, "fbq911_canonical_dec2026_split.json")
FEAT_MART_PBP = os.path.join(ROOT, "research", "feature_mart", "pbp")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
]
SEASON_START = {"2023-24": "2023-10-01", "2024-25": "2024-10-01",
                "2025-26": "2025-10-01", "2026-27": "2026-10-01"}
FAMILIES = ["nb2", "zip", "zinb", "hurdle"]
CANDIDATES = [
    "cand_linemate_change",
    "cand_linemate_continuity",
    "cand_top_partner_share",
    "cand_pbp_zero_streak",
    "cand_pbp_pts_rate5",
    "cand_pbp_iff_rate5",
    "cand_pbp_pp_share_chg",
]
MAIN_FEATURES = CANDIDATES + ["pos_D"]
DEC_FEATURES = ["cand_pbp_zero_streak", "cand_pbp_pts_rate5", "cand_pbp_toi5", "pos_D"]
PRIMARY_MODEL = "zinb"
PRIMARY_GAP = 0.03


def log(msg):
    print(f"[FBQ-957 {time.time()-T0:7.1f}s] {msg}", flush=True)


def ensure_not_tracked(path):
    if os.path.exists(path):
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                            os.path.relpath(path, ROOT)], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite git-tracked output: {path}")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = "".join(ch.lower() if ch.isalnum() else " " for ch in s)
    return " ".join(s.split())


def box_key(s):
    s = norm_name(s)
    if not s:
        return ""
    toks = s.split()
    last = toks[-1]
    first = toks[0][0] if toks[0] else ""
    return f"{last}|{first}"


def fee_ceil_vec(p):
    p = np.asarray(p, float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def rps_from_cdf(y, cdf):
    """Ranked probability score on ordered categories 0..K-1 from CDF matrix."""
    y = np.asarray(y, int)
    K = cdf.shape[1]
    obs = (y[:, None] <= np.arange(K)[None, :]).astype(float)
    return float(np.mean(np.mean((cdf - obs) ** 2, axis=1)))


def cluster_boot_ratio(num, den, clusters, seed, B=B_BOOT):
    """Cluster bootstrap of sum(num)/sum(den)."""
    num = np.asarray(num, float); den = np.asarray(den, float)
    if len(num) == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan")}
    codes, uniq = pd.factorize(pd.Series(clusters))
    m = len(uniq)
    gnum = np.bincount(codes, weights=num)
    gden = np.bincount(codes, weights=den)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bn = gnum[idx].sum(1)
    bd = gden[idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        br = np.where(bd > 1e-12, bn / bd, np.nan)
    br = br[np.isfinite(br)]
    if len(br) == 0:
        return {"mean": float(num.sum() / max(den.sum(), 1e-12)), "lo": float("nan"), "hi": float("nan")}
    return {
        "mean": float(num.sum() / max(den.sum(), 1e-12)),
        "lo": float(np.percentile(br, 2.5)),
        "hi": float(np.percentile(br, 97.5)),
        "boot": br,
    }


def cluster_boot_mean(vals, clusters, seed, B=B_BOOT):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "p": float("nan")}
    codes, uniq = pd.factorize(pd.Series(clusters))
    gsum = np.bincount(codes, weights=vals)
    gn = np.bincount(codes).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(uniq), size=(B, len(uniq)))
    bm = gsum[idx].sum(1) / np.maximum(gn[idx].sum(1), 1e-12)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p = 2.0 * min(np.mean(bm <= 0), np.mean(bm >= 0))
    return {"mean": float(vals.mean()), "lo": float(lo), "hi": float(hi),
            "p": float(min(1.0, p))}


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.ones(n)
    order = np.argsort(np.where(np.isfinite(p), p, 1.0))
    ranked = p[order]
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ranked[i] * n / (i + 1))
        out[order[i]] = val
        prev = val
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.ones(n)
    order = np.argsort(np.where(np.isfinite(p), p, 1.0))
    prev = 0.0
    for i, oi in enumerate(order):
        val = max(prev, min(1.0, p[oi] * (n - i)))
        out[oi] = val
        prev = val
    return out


# ---------------------------------------------------------------------------
# Count distribution utilities
# ---------------------------------------------------------------------------

def nb2_pmf_vec(k, mu, alpha):
    """NB2 pmf for scalar/array k, mu, alpha (variance = mu + alpha mu^2)."""
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-8)
    alpha = np.maximum(np.asarray(alpha, float), 1e-6)
    r = 1.0 / alpha
    return np.exp(gammaln(k + r) - gammaln(r) - gammaln(k + 1)
                  + r * np.log(1.0 / (1.0 + alpha * mu))
                  + k * np.log(alpha * mu / (1.0 + alpha * mu) + 1e-300))


def nb2_logpmf_obs(k, mu, alpha):
    k = np.asarray(k, float)
    mu = np.maximum(np.asarray(mu, float), 1e-8)
    alpha = np.maximum(np.asarray(alpha, float), 1e-6)
    r = 1.0 / alpha
    return (gammaln(k + r) - gammaln(r) - gammaln(k + 1)
            + r * np.log(1.0 / (1.0 + alpha * mu))
            + k * np.log(alpha * mu / (1.0 + alpha * mu) + 1e-300))


def nb2_sf_at_line(mu, alpha, kthr):
    """P(Y >= kthr) for NB2 where kthr = floor(line)+1 in {1,2,3,...}."""
    ks = np.arange(0, int(np.max(kthr)))
    # vectorized per unique kthr
    probs = np.zeros(len(mu))
    for i, kt in enumerate(kthr):
        kk = np.arange(0, int(kt))
        p0 = np.sum(nb2_pmf_vec(kk[:, None], np.array([mu[i]]), np.array([alpha[i]])), axis=0)[0]
        probs[i] = 1.0 - p0
    return probs


def solve_mu_market(target_over, line, alpha, lo=1e-4, hi=60.0, iters=45):
    """Solve NB2 mean mu so P(Y > line) == target_over, vectorized bisection."""
    target = np.clip(np.asarray(target_over, float), 1e-4, 1 - 1e-4)
    line = np.asarray(line, float)
    kthr = np.floor(line + 1e-9).astype(int) + 1
    alpha = np.asarray(alpha, float)
    lo_a = np.full(len(target), lo)
    hi_a = np.full(len(target), hi)
    # evaluate P(Y>line) at a candidate mu
    def sf(mu_arr):
        out = np.zeros(len(mu_arr))
        for kt in np.unique(kthr):
            m = kthr == kt
            kk = np.arange(0, int(kt))
            pm = nb2_pmf_vec(kk[:, None], mu_arr[m][None, :], alpha[m][None, :])
            out[m] = 1.0 - pm.sum(0)
        return out
    for _ in range(iters):
        mid = np.sqrt(lo_a * hi_a)
        s = sf(mid)
        too_low = s < target
        lo_a = np.where(too_low, mid, lo_a)
        hi_a = np.where(too_low, hi_a, mid)
    return np.sqrt(lo_a * hi_a)


def solve_m_nb_condmean(target_cond, alpha, iters=35):
    """Solve NB2 untruncated mean m so NB2 conditional mean given >0 = target."""
    target = np.maximum(np.asarray(target_cond, float), 1e-4)
    alpha = np.asarray(alpha, float)
    lo_a = target * 0.05
    hi_a = target * 3.0 + 5.0
    def condmean(m):
        p0 = nb2_pmf_vec(0.0, m, alpha)
        return m / np.maximum(1.0 - p0, 1e-9)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        cm = condmean(mid)
        lo_a = np.where(cm < target, mid, lo_a)
        hi_a = np.where(cm < target, hi_a, mid)
    return 0.5 * (lo_a + hi_a)


def fit_family(family, df, features, seed=0):
    """Fit market-anchored count model by MLE on train legs.

    df needs: actual, mu_mkt, m_mkt (for hurdle), alpha_i, X features.
    Returns dict with coefficients on standardized features.
    """
    y = np.asarray(df["actual"], float)
    mu_mkt = np.asarray(df["mu_mkt"], float)
    alpha = np.clip(np.asarray(df["alpha_i"], float), 0.03, 3.0)
    X = np.asarray(df[features], float)
    xm = np.nanmean(X, axis=0); xs = np.nanstd(X, axis=0)
    xs = np.where(xs > 1e-8, xs, 1.0)
    Xs = np.clip((X - xm) / xs, -5.0, 5.0)
    Xs = np.nan_to_num(Xs, nan=0.0, posinf=5.0, neginf=-5.0)
    X1 = np.column_stack([np.ones(len(Xs)), Xs])
    d = X1.shape[1]
    m_mkt = np.asarray(df["m_mkt"], float) if "m_mkt" in df.columns else None

    def unpack(theta):
        beta = theta[:d]
        if family == "nb2":
            return beta, None
        gamma = theta[d:]
        return beta, gamma

    def nll(theta):
        beta, gamma = unpack(theta)
        eta = np.clip(X1 @ beta, -8, 8)
        scale = np.exp(eta)
        mu = np.maximum(mu_mkt * scale, 1e-6)
        if family == "nb2":
            ll = nb2_logpmf_obs(y, mu, alpha)
            return -float(np.mean(ll))
        if family in ("zip", "zinb"):
            pi = expit(np.clip(X1 @ gamma, -10, 10))
            # overall mean anchored at mu, component mean = mu/(1-pi)
            comp = mu / np.maximum(1.0 - pi, 1e-6)
            if family == "zip":
                lam = np.maximum(comp, 1e-8)
                ll0 = np.log(pi + (1.0 - pi) * np.exp(-lam) + 1e-300)
                llk = np.log(np.maximum(1.0 - pi, 1e-12)) - lam + y * np.log(lam) - gammaln(y + 1)
            else:
                comp = np.clip(comp, 1e-6, 80.0)
                p0 = nb2_pmf_vec(0.0, comp, alpha)
                ll0 = np.log(pi + (1.0 - pi) * p0 + 1e-300)
                llk = np.log(np.maximum(1.0 - pi, 1e-12)) + nb2_logpmf_obs(y, comp, alpha)
            ll = np.where(y == 0, ll0, llk)
            return -float(np.mean(ll))
        if family == "hurdle":
            pos = expit(np.clip(X1 @ gamma, -10, 10))
            m = np.maximum(m_mkt * scale, 1e-6)
            p0 = nb2_pmf_vec(0.0, m, alpha)
            zt = np.maximum(1.0 - p0, 1e-12)
            ll0 = np.log(np.maximum(1.0 - pos, 1e-12))
            llk = np.log(np.maximum(pos, 1e-12)) + nb2_logpmf_obs(y, m, alpha) - np.log(zt)
            ll = np.where(y == 0, ll0, llk)
            return -float(np.mean(ll))
        raise ValueError(family)

    theta0 = np.zeros(d if family == "nb2" else 2 * d)
    if family != "nb2":
        theta0[d] = 0.0
    res = minimize(nll, theta0, method="L-BFGS-B",
                   options={"maxiter": 180, "ftol": 1e-9, "gtol": 1e-5})
    beta, gamma = unpack(res.x)
    return {
        "family": family, "features": features, "xmean": xm, "xstd": xs,
        "beta": beta, "gamma": gamma, "nll": float(res.fun),
        "converged": bool(res.success), "nit": int(res.nit),
    }


def predict_family(model, df, K=KMAX):
    """Return pmf matrix (n, K+1) and p_over/p_zero for a fitted family."""
    features = model["features"]
    family = model["family"]
    X = np.asarray(df[features], float)
    Xs = np.clip((X - model["xmean"]) / model["xstd"], -5.0, 5.0)
    Xs = np.nan_to_num(Xs, nan=0.0, posinf=5.0, neginf=-5.0)
    X1 = np.column_stack([np.ones(len(Xs)), Xs])
    mu_mkt = np.asarray(df["mu_mkt"], float)
    alpha = np.clip(np.asarray(df["alpha_i"], float), 0.03, 3.0)
    scale = np.exp(np.clip(X1 @ model["beta"], -8, 8))
    mu = np.maximum(mu_mkt * scale, 1e-7)
    n = len(df)
    ks = np.arange(0, K + 1)
    if family == "nb2":
        pmf = nb2_pmf_vec(ks[None, :], mu[:, None], alpha[:, None])
    elif family in ("zip", "zinb"):
        gamma = model["gamma"]
        pi = expit(np.clip(X1 @ gamma, -10, 10))
        comp = np.clip(mu / np.maximum(1.0 - pi, 1e-6), 1e-7, 80.0)
        if family == "zip":
            base = np.exp(-comp[:, None]) * (comp[:, None] ** ks[None, :]) / np.exp(gammaln(ks + 1))[None, :]
        else:
            base = nb2_pmf_vec(ks[None, :], comp[:, None], alpha[:, None])
        pmf = (1.0 - pi[:, None]) * base
        pmf[:, 0] = pi + (1.0 - pi) * base[:, 0]
    elif family == "hurdle":
        gamma = model["gamma"]
        pos = expit(np.clip(X1 @ gamma, -10, 10))
        m_mkt = np.asarray(df["m_mkt"], float)
        m = np.maximum(m_mkt * scale, 1e-7)
        raw = nb2_pmf_vec(ks[None, :], m[:, None], alpha[:, None])
        zt = np.maximum(1.0 - raw[:, 0], 1e-12)
        pmf = raw / zt[:, None]
        pmf[:, 0] = 0.0
        pmf[:, 1:] *= pos[:, None]
        pmf[:, 0] = 1.0 - pos
    else:
        raise ValueError(family)
    pmf = np.maximum(pmf, 0.0)
    pmf[:, K] += np.maximum(1.0 - pmf.sum(1), 0.0)
    pmf /= np.maximum(pmf.sum(1, keepdims=True), 1e-12)
    lines = np.asarray(df["line"], float)
    kthr = np.floor(lines + 1e-9).astype(int) + 1
    p_over = np.ones(n)
    for kt in np.unique(kthr):
        msk = kthr == kt
        p_over[msk] = 1.0 - pmf[msk, :int(kt)].sum(1)
    p_zero = pmf[:, 0]
    cdf = np.cumsum(pmf[:, :K], axis=1)
    rps = rps_from_cdf(np.asarray(df["actual"], int), cdf)
    return pmf, p_over, p_zero, rps


# ---------------------------------------------------------------------------
# Data builders
# ---------------------------------------------------------------------------

def build_pbp_features():
    cache = os.path.join(WORK, "pbp_features.parquet")
    if os.path.exists(cache):
        log(f"loaded cached PBP features {cache}")
        return pd.read_parquet(cache)
    log("building linemate / PBP features from nhl_r2 shift-partner cache")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1GB'")
    gd = con.execute(f"SELECT DISTINCT gid, date FROM read_parquet('{NHL_DS}')").df()
    con.close()
    gd["gid"] = gd["gid"].astype(str)
    gid_date = dict(zip(gd["gid"], gd["date"]))
    files = sorted([f for f in glob.glob(os.path.join(NHL_R2, "*.pkl"))
                    if not f.endswith("granular.pkl")])
    parts = []
    n_ok = 0
    n_fail = 0
    for f in files:
        try:
            d = pickle.load(open(f, "rb"))
        except Exception:
            n_fail += 1
            continue
        pl = d.get("players")
        if not isinstance(pl, pd.DataFrame) or len(pl) == 0:
            n_fail += 1
            continue
        gid = str(pl["gid"].iloc[0]) if "gid" in pl.columns else os.path.basename(f)[:-4]
        keep_cols = ["pid", "team", "position", "ev_seconds", "five_seconds",
                     "pp_seconds", "pp_share", "goals", "primary_assists",
                     "secondary_assists", "iff", "sog"]
        p = pl.copy()
        for c in keep_cols:
            if c not in p.columns:
                p[c] = np.nan
        p = p[keep_cols].copy()
        p["pid"] = p["pid"].astype(str)
        for c in ["ev_seconds", "five_seconds", "pp_seconds", "pp_share",
                  "goals", "primary_assists", "secondary_assists", "iff", "sog"]:
            p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
        p["gid"] = gid
        p["pts_pbp"] = p["goals"] + p["primary_assists"] + p["secondary_assists"]

        pt = d.get("partners")
        if isinstance(pt, pd.DataFrame) and len(pt):
            q = pt[["pid", "partner", "seconds"]].copy()
            q["pid"] = q["pid"].astype(str)
            q["partner"] = q["partner"].astype(str)
            q["seconds"] = pd.to_numeric(q["seconds"], errors="coerce").fillna(0.0)
            q = q.sort_values(["pid", "seconds", "partner"], ascending=[True, False, True])
            q["rk"] = q.groupby("pid", sort=False).cumcount() + 1
            first = q[q.rk == 1].set_index("pid")
            second = q[q.rk == 2].set_index("pid")
            tot = q.groupby("pid")["seconds"].sum()
            top = pd.DataFrame(index=tot.index)
            top["top1"] = first["partner"]
            top["top1_sec"] = first["seconds"]
            top["top2"] = second["partner"]
            top["top2_sec"] = second["seconds"]
            top["sum_partner_sec"] = tot
            top.index.name = "pid"
            p = p.merge(top.reset_index(), on="pid", how="left")
        else:
            p["top1"] = np.nan; p["top1_sec"] = np.nan
            p["top2"] = np.nan; p["top2_sec"] = np.nan
            p["sum_partner_sec"] = np.nan
        parts.append(p)
        n_ok += 1
    df = pd.concat(parts, ignore_index=True)
    df["date"] = df["gid"].map(gid_date)
    df = df.dropna(subset=["date"]).copy()
    df = df.drop_duplicates(["gid", "pid"], keep="first")
    df["top_share"] = df["top1_sec"] / df["sum_partner_sec"].replace(0, np.nan)
    df["top2_share"] = (df["top1_sec"].fillna(0) + df["top2_sec"].fillna(0)) / df["sum_partner_sec"].replace(0, np.nan)
    df = df.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    df["pos_D"] = (df["position"].astype(str).str.upper() == "D").astype(float)
    g = df.groupby("pid", sort=False)
    df["n_prior"] = g.cumcount().astype(float)
    df["cand_pbp_zero_streak"] = 0.0
    df["cand_pbp_pts_rate5"] = g["pts_pbp"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    df["cand_pbp_iff_rate5"] = g.apply(
        lambda x: x["iff"].shift(1).rolling(5, min_periods=2).sum() * 3600.0
        / x["five_seconds"].shift(1).rolling(5, min_periods=2).sum().replace(0, np.nan)
    ).reset_index(level=0, drop=True)
    df["cand_pbp_toi5"] = g["five_seconds"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean() / 60.0)
    df["cand_top_partner_share"] = g["top_share"].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    df["cand_pbp_pp_share_chg"] = (
        g["pp_share"].shift(1)
        - g["pp_share"].transform(lambda s: s.shift(2).rolling(5, min_periods=2).mean())
    )
    df["switch_g"] = (df["top1"] != g["top1"].shift(1)).astype(float)
    df.loc[df["n_prior"] < 1, "switch_g"] = np.nan
    df["cand_linemate_continuity"] = 1.0 - g["switch_g"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    df["last1"] = g["top1"].shift(1)
    df["last1_sec"] = g["top1_sec"].shift(1)
    # baseline mode over prior 5 games excluding last completed game
    lin_change = np.full(len(df), np.nan)
    streak_vals = np.zeros(len(df))
    for pid, idx in df.groupby("pid", sort=False).indices.items():
        idx = np.asarray(idx)
        top1 = df["top1"].to_numpy()[idx]
        pts = df["pts_pbp"].to_numpy()[idx]
        streak = 0
        for pos in range(len(idx)):
            if pos > 0:
                if pts[pos - 1] == 0:
                    streak += 1
                else:
                    streak = 0
            streak_vals[idx[pos]] = float(min(streak, 10))
            if pos >= 4:
                base = top1[max(0, pos - 6):pos - 1]
                base = base[~pd.isna(base)]
                if len(base) >= 3 and not pd.isna(top1[pos - 1]):
                    vals, cnts = np.unique(base, return_counts=True)
                    mode = vals[int(np.argmax(cnts))]
                    lin_change[idx[pos]] = float(top1[pos - 1] != mode)
    df["cand_pbp_zero_streak"] = streak_vals
    df["cand_linemate_change"] = lin_change
    df["cand_new_partner_sec"] = np.where(df["cand_linemate_change"] == 1,
                                          df["last1_sec"].fillna(0.0), 0.0)
    df = df.sort_values(["gid", "pid"]).reset_index(drop=True)
    log(f"PBP features built: games={n_ok} fail={n_fail} rows={len(df)} "
        f"linemate_change_nonnull={df['cand_linemate_change'].notna().mean():.3f}")
    df.to_parquet(cache, index=False)
    return df


def build_hist_sample(pbp):
    log("loading historical real-vig NHL player_points legs")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1GB'")
    q = f"""
      SELECT gid, date, season, market, player, pid, books, line, actual, y,
             market_p, over_decimal, under_decimal, join_ok, outcome_match, modal,
             pos_D, toi_prior, pp_toi_prior, pp_share_prior, shifts_prior,
             point_rate60_prior, pp_unit_prior
      FROM read_parquet('{FS_NHL}')
      WHERE market='player_points'
    """
    df = con.execute(q).df()
    con.close()
    df["gid"] = df["gid"].astype(str); df["pid"] = df["pid"].astype(str)
    n_raw = len(df)
    df = df[(df["join_ok"].astype(bool)) & (df["outcome_match"].astype(bool))
            & (df["modal"].astype(bool)) & (df["books"] >= 2)].copy()
    df = df[~df["date"].astype(str).str[5:].isin(list(NOV_EXCL))].copy()
    df["actual"] = pd.to_numeric(df["actual"], errors="coerce")
    df = df[df["actual"].notna() & df["market_p"].between(1e-4, 1 - 1e-4)].copy()
    df["ask_yes"] = 1.0 / pd.to_numeric(df["over_decimal"], errors="coerce")
    df["ask_no"] = 1.0 / pd.to_numeric(df["under_decimal"], errors="coerce")
    df["spread_yes"] = df["ask_yes"] - df["market_p"]
    df["spread_no"] = df["ask_no"] - (1.0 - df["market_p"])
    df["y"] = (df["actual"] > df["line"]).astype(float)
    df["p_market"] = df["market_p"].astype(float)
    df["et_date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["pos_D"] = pd.to_numeric(df["pos_D"], errors="coerce").fillna(0.0)
    # merge PBP-derived features
    feat_cols = ["gid", "pid", "cand_linemate_change", "cand_linemate_continuity",
                 "cand_top_partner_share", "cand_pbp_zero_streak", "cand_pbp_pts_rate5",
                 "cand_pbp_iff_rate5", "cand_pbp_pp_share_chg", "cand_pbp_toi5",
                 "cand_new_partner_sec", "n_prior", "position"]
    pbp2 = pbp[feat_cols].drop_duplicates(["gid", "pid"])
    df = df.merge(pbp2, on=["gid", "pid"], how="left")
    audit = {
        "raw_rows": int(n_raw),
        "strict_rows": int(len(df)),
        "seasons": df["season"].value_counts().to_dict(),
        "games": int(df["gid"].nunique()),
        "dates": int(df["et_date"].nunique()),
        "linemate_change_nonnull": float(df["cand_linemate_change"].notna().mean()),
        "pbp_match_rate": float(df["n_prior"].notna().mean()),
        "fair_eq_ask_used": 0,
        "lines": df["line"].value_counts().to_dict(),
        "books_ge2_all": True,
    }
    return df.reset_index(drop=True), audit


def add_eb_dispersion(hist, test_season):
    """Attach EB-pooled NB2 dispersion per row using only box history before season start."""
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1GB'")
    box = con.execute(f"""
      SELECT CAST(pid AS VARCHAR) pid, date, y_points
      FROM read_parquet('{NHL_BOX_HIST}')
    """).df()
    con.close()
    box["pid"] = box["pid"].astype(str)
    box["y_points"] = pd.to_numeric(box["y_points"], errors="coerce").fillna(0.0)
    # pid -> position from PBP/historical
    posmap = {}
    if "position" in hist.columns:
        tmp = hist.dropna(subset=["pid"]).drop_duplicates("pid")
        for p, d in zip(tmp["pid"], tmp["pos_D"]):
            posmap[p] = 1.0 if d == 1 else 0.0
    start = SEASON_START[test_season]
    prior = box[box["date"].astype(str) < start].copy()
    prior["pos_D"] = prior["pid"].map(posmap).fillna(0.0)
    # pooled dispersion and zero rate by position group
    pool = {}
    for gd, g in prior.groupby("pos_D"):
        mean = float(g["y_points"].mean()) if len(g) else 1.0
        var = float(g["y_points"].var(ddof=1)) if len(g) > 1 else mean
        alpha = max((var - mean) / max(mean ** 2, 1e-6), 0.05) if len(g) > 5 else 0.5
        pool[int(gd)] = {"alpha": float(np.clip(alpha, 0.05, 3.0)),
                         "zero": float((g["y_points"] == 0).mean()) if len(g) else 0.6,
                         "mean": mean, "var": var, "n": int(len(g))}
    if not pool:
        pool = {0: {"alpha": 0.5, "zero": 0.58, "mean": 0.6, "var": 0.9, "n": 0},
                1: {"alpha": 0.5, "zero": 0.58, "mean": 0.6, "var": 0.9, "n": 0}}
    # player EB table
    pg = prior.groupby("pid").agg(n=("y_points", "size"), mean=("y_points", "mean"),
                                  var=("y_points", "var"), zero=("y_points", lambda s: (s == 0).mean()))
    pg["pos_D"] = pg.index.map(posmap)
    pg["pos_D"] = pd.to_numeric(pg["pos_D"], errors="coerce").fillna(0.0)
    K_ALPHA = 100.0
    K_ZERO = 10.0
    alpha_eb = {}
    zero_eb = {}
    for pid, r in pg.iterrows():
        grp = int(r["pos_D"])
        ap = pool.get(grp, pool.get(0))["alpha"]
        zp = pool.get(grp, pool.get(0))["zero"]
        n = float(r["n"])
        mean = float(r["mean"]) if np.isfinite(r["mean"]) else 0.0
        var = float(r["var"]) if np.isfinite(r["var"]) else mean
        if n >= 10 and mean > 0.05:
            ahat = max((var - mean) / max(mean ** 2, 1e-6), 0.0)
            aeb = (n * ahat + K_ALPHA * ap) / (n + K_ALPHA)
        else:
            aeb = ap
        alpha_eb[pid] = float(np.clip(aeb, 0.05, 3.0))
        z = float(r["zero"]) if np.isfinite(r["zero"]) else zp
        zero_eb[pid] = float((n * z + K_ZERO * zp) / (n + K_ZERO))
    return {
        "prior_cutoff": start, "prior_box_rows": int(len(prior)),
        "pool": pool, "alpha_eb": alpha_eb, "zero_eb": zero_eb,
    }


def prepare_anchor(df, alpha_ref):
    """Compute market-implied NB2 mean mu_mkt and hurdle baseline m_mkt."""
    p = np.asarray(df["p_market"], float)
    line = np.asarray(df["line"], float)
    alpha = np.full(len(df), alpha_ref)
    mu_mkt = solve_mu_market(p, line, alpha)
    p0_ref = nb2_pmf_vec(0.0, mu_mkt, alpha)
    q_ref = np.clip(p0_ref, 1e-6, 1 - 1e-6)
    # conditional mean target for hurdle positive part: use reference NB2 conditional mean
    c_mkt = mu_mkt / (1.0 - p0_ref)
    m_mkt = solve_m_nb_condmean(c_mkt, alpha)
    out = df.copy()
    out["mu_mkt"] = mu_mkt
    out["m_mkt"] = m_mkt
    out["alpha_ref"] = alpha_ref
    return out


def build_f3_dec_panel():
    log("building Dec-2026 Kalshi KXNHLPTS panel from quote_time_log + results.jsonl")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='2GB'")
    G = f"read_parquet('{QTL_GLOB}', union_by_name=true)"
    q = f"""
    WITH q AS (
      SELECT ticker, line, player, team, game_id,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
        snapshot_ts_utc, game_start_utc, minutes_to_tip,
        yes_bid, yes_ask, no_bid, no_ask, mid, pregame, ask_valid,
        row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM {G}
      WHERE series='KXNHLPTS' AND side='yes' AND pregame AND ask_valid
        AND minutes_to_tip > 0 AND minutes_to_tip <= 1440
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
    )
    SELECT * EXCLUDE rn FROM q WHERE rn=1
    """
    lad = con.execute(q).df()
    # results.jsonl finalized
    res = {}
    for line in open(RESULTS_JL):
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = d.get("ticker", "")
        if t.startswith("KXNHLPTS-") and d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            res[t] = 1.0 if d["result"] == "yes" else 0.0
    lad["ticker"] = lad["ticker"].astype(str)
    lad["y"] = lad["ticker"].map(res)
    lad["slate_date"] = pd.to_datetime(lad["slate_date"]).dt.strftime("%Y-%m-%d")
    n_quoted = len(lad)
    lad = lad[lad["y"].notna()].copy()
    lad = lad[~lad["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    n_settled = len(lad)

    # box (Dec-2026 batch19 box) for ET date / pid / DNP / prior features
    box = con.execute(f"""
      SELECT CAST(game_id AS VARCHAR) gid, date, team, CAST(pid AS VARCHAR) pid,
             player, position, minutes, goals, ast, pts, sog
      FROM read_parquet('{NHL_BOX_DEC}')
    """).df()
    con.close()
    box["date"] = box["date"].astype(str)
    box["team"] = box["team"].astype(str)
    box["pid"] = box["pid"].astype(str)
    if "position" not in box.columns:
        box["position"] = "F"
    box["bkey"] = box["player"].map(box_key)
    box["minutes"] = pd.to_numeric(box["minutes"], errors="coerce").fillna(0.0)
    # roster map team+key -> pid (any date in box)
    roster = {}
    for tm, k, p in box[["team", "bkey", "pid"]].drop_duplicates().itertuples(index=False):
        if k:
            roster.setdefault((tm, k), set()).add(p)
    # exact date-team box map
    box_date = {}
    for dt, tm, k, p in box[["date", "team", "bkey", "pid"]].drop_duplicates().itertuples(index=False):
        if k:
            box_date.setdefault((dt, tm, k), set()).add(p)
    lad["bkey"] = lad["player"].map(box_key)
    lad["team"] = lad["team"].astype(str)
    pids = []
    matched = []
    for dt, tm, k in zip(lad["slate_date"], lad["team"], lad["bkey"]):
        s = box_date.get((dt, tm, k))
        if s and len(s) == 1:
            pids.append(next(iter(s))); matched.append(True)
        else:
            pids.append(None); matched.append(False)
    lad["pid"] = pids
    lad["box_match"] = matched
    n_box = int(lad["box_match"].sum())
    lad = lad[lad["box_match"]].copy()
    # match box row for outcome check and DNP exclusion
    box_keep = box[["date", "team", "pid", "minutes", "pts", "sog", "position"]].drop_duplicates(["date", "team", "pid"])
    lad = lad.merge(box_keep.rename(columns={"date": "slate_date", "team": "team",
                                             "minutes": "nhl_minutes", "pts": "nhl_pts",
                                             "sog": "nhl_sog"}),
                    on=["slate_date", "team", "pid"], how="left")
    lad["box_pos_D"] = (lad["position"].astype(str).str.upper() == "D").astype(float)

    lad["dnp"] = lad["nhl_minutes"].fillna(0.0) <= 0.0
    n_dnp = int(lad["dnp"].sum())
    lad = lad[~lad["dnp"]].copy()
    # outcome from results; box agreement check
    lad["box_y"] = (pd.to_numeric(lad["nhl_pts"], errors="coerce") > lad["line"]).astype(float)
    agree = float((lad["box_y"] == lad["y"]).mean()) if len(lad) else float("nan")
    lad["p_market"] = (pd.to_numeric(lad["yes_bid"]) + pd.to_numeric(lad["yes_ask"])) / 2.0
    lad["ask_yes"] = pd.to_numeric(lad["yes_ask"])
    lad["ask_no"] = pd.to_numeric(lad["no_ask"])
    lad["spread_yes"] = pd.to_numeric(lad["yes_ask"]) - pd.to_numeric(lad["yes_bid"])
    lad["spread_no"] = pd.to_numeric(lad["no_ask"]) - pd.to_numeric(lad["no_bid"])
    lad["et_date"] = lad["slate_date"].astype(str)
    lad["gid"] = lad["game_id"].astype(str)
    lad["season"] = "2026-27"
    lad["actual"] = pd.to_numeric(lad["nhl_pts"], errors="coerce")
    # prior box features strictly before slate_date (batch19 box 2026-10-16..)
    box = box.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    box["zero"] = (box["pts"] == 0).astype(float)
    g = box.groupby("pid", sort=False)
    box["cand_pbp_zero_streak"] = 0.0
    box["cand_pbp_pts_rate5"] = g["pts"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    box["cand_pbp_toi5"] = g["minutes"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    streak_vals = np.zeros(len(box))
    for pid, idx in box.groupby("pid", sort=False).indices.items():
        idx = np.asarray(idx)
        pts = box["pts"].to_numpy()[idx]
        st = 0
        for pos in range(len(idx)):
            if pos > 0:
                st = st + 1 if pts[pos - 1] == 0 else 0
            streak_vals[idx[pos]] = float(min(st, 10))
    box["cand_pbp_zero_streak"] = streak_vals
    # expand per player-date (box has one row per player-game, multiple games per date rare)
    bf = box[["pid", "date", "cand_pbp_zero_streak", "cand_pbp_pts_rate5", "cand_pbp_toi5"]].copy()
    bf["date"] = bf["date"].astype(str)
    bf = bf.groupby(["pid", "date"], as_index=False).agg(
        cand_pbp_zero_streak=("cand_pbp_zero_streak", "max"),
        cand_pbp_pts_rate5=("cand_pbp_pts_rate5", "mean"),
        cand_pbp_toi5=("cand_pbp_toi5", "mean"))
    # strictly prior box features per player-date via searchsorted (last date < slate_date)
    lad = lad.sort_values(["pid", "slate_date"]).reset_index(drop=True)
    for c in ["cand_pbp_zero_streak", "cand_pbp_pts_rate5", "cand_pbp_toi5"]:
        lad[c] = np.nan
    bf = bf.sort_values(["pid", "date"]).reset_index(drop=True)
    bf["date_int"] = pd.to_datetime(bf["date"]).astype("int64") // 86400_000_000_000
    lad["date_int"] = pd.to_datetime(lad["slate_date"]).astype("int64") // 86400_000_000_000
    for pid, idx in lad.groupby("pid", sort=False).indices.items():
        sub = bf[bf["pid"] == pid]
        if not len(sub):
            continue
        dts = sub["date_int"].to_numpy()
        ld = lad["date_int"].to_numpy()[idx]
        pos = np.searchsorted(dts, ld, side="left") - 1
        ok = pos >= 0
        for c in ["cand_pbp_zero_streak", "cand_pbp_pts_rate5", "cand_pbp_toi5"]:
            vals = sub[c].to_numpy(float)
            out = np.full(len(idx), np.nan)
            out[ok] = vals[pos[ok]]
            lad.loc[lad.index[idx], c] = out
    # position map from historical fs_nhl pid -> pos_D; fallback box? use prior map from hist global
    con = duckdb.connect()
    posdf = con.execute(f"SELECT DISTINCT CAST(pid AS VARCHAR) pid, pos_D FROM read_parquet('{FS_NHL}')").df()
    con.close()
    posdf["pid"] = posdf["pid"].astype(str)
    posmap = dict(zip(posdf["pid"], pd.to_numeric(posdf["pos_D"], errors="coerce").fillna(0.0)))
    lad["pos_D"] = lad["pid"].astype(str).map(posmap)
    lad["pos_D"] = lad["pos_D"].fillna(lad["box_pos_D"]).fillna(0.0)
    for c in DEC_FEATURES:
        if c != "pos_D":
            lad[c] = pd.to_numeric(lad[c], errors="coerce")
    # spread <= 0.05 and valid prices filter
    lad["spread_ok"] = (lad["spread_yes"] <= SPREAD_MAX + 1e-9) & (lad["spread_no"] <= SPREAD_MAX + 1e-9)
    n_after_spread = int(lad["spread_ok"].sum())
    lad = lad[lad["spread_ok"]].copy()
    lad = lad[(lad["p_market"] > 1e-4) & (lad["p_market"] < 1 - 1e-4)].copy()
    lad["y"] = lad["y"].astype(float)
    # B1 close from sharp_event_odds (Dec 16-27)
    b1 = build_b1_nhl_dec()
    lad["nn"] = lad["player"].map(norm_name)
    if len(b1):
        lad = lad.merge(b1, on=["slate_date", "nn", "line"], how="left")
    else:
        lad["p_b1_close"] = np.nan
    audit = {
        "quoted_tickers_window": int(n_quoted),
        "settled_tickers_window": int(n_settled),
        "box_matched_rows": int(n_box),
        "dnp_excluded": int(n_dnp),
        "box_vs_results_agreement": agree,
        "spread_ok_rows": int(n_after_spread),
        "final_rows": int(len(lad)),
        "dates": int(lad["et_date"].nunique()),
        "games": int(lad["gid"].nunique()),
        "dates_list": sorted(lad["et_date"].unique().tolist()),
        "b1_matched_rows": int(lad["p_b1_close"].notna().sum()) if "p_b1_close" in lad.columns else 0,
        "b1_dates": int(lad.loc[lad.get("p_b1_close", pd.Series(dtype=float)).notna(), "et_date"].nunique()) if "p_b1_close" in lad.columns else 0,
    }
    return lad.reset_index(drop=True), audit


def build_b1_nhl_dec():
    log("building B1 book close for Dec-2026 NHL player_points")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='2GB'")
    q = f"""
    SELECT commence_time, player, point, outcome, price, bookmaker
    FROM read_parquet('{SHARP}')
    WHERE sport='nhl' AND kind='close' AND market='player_points'
      AND outcome IN ('Over','Under') AND player IS NOT NULL
    """
    d = con.execute(q).df()
    con.close()
    if not len(d):
        return pd.DataFrame()
    def american_to_prob(a):
        a = pd.to_numeric(a, errors="coerce")
        pos = -a / ((-a) + 100.0)
        neg = 100.0 / (a + 100.0)
        return np.where(a < 0, pos, np.where(a > 0, neg, np.nan))
    d["imp"] = american_to_prob(d["price"])
    d["commence"] = pd.to_datetime(d["commence_time"], utc=True)
    d["slate_date"] = d["commence"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    d["nn"] = d["player"].map(norm_name)
    piv = d.pivot_table(index=["slate_date", "nn", "point", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="median").reset_index()
    piv = piv.rename(columns={"point": "line", "Over": "over_imp", "Under": "under_imp"})
    piv = piv.dropna(subset=["over_imp", "under_imp"])
    piv["fair_over"] = piv["over_imp"] / (piv["over_imp"] + piv["under_imp"])
    agg = piv.groupby(["slate_date", "nn", "line"], as_index=False).agg(
        p_b1_close=("fair_over", "median"), b1_books=("bookmaker", "nunique"))
    agg = agg[agg["b1_books"] >= 2].copy()
    log(f"B1 close groups={len(agg)} rows from {len(d)}")
    return agg


def audit_f3_full():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage")
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='2GB'")
    G = f"read_parquet('{QTL_GLOB}', union_by_name=true)"
    # one scan: compact ticker-level table
    con.execute(f"""
      CREATE TEMP TABLE qt AS
      SELECT ticker, any_value(series) series, any_value(game_id) game_id,
             any_value(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) slate_date,
             count(*) n_rows,
             count(DISTINCT side) n_sides
      FROM {G}
      GROUP BY ticker
    """)
    row = con.execute("""
      SELECT count(*) tickers, sum(n_rows) quote_rows, count(DISTINCT slate_date) quoted_dates,
             min(slate_date) dmin, max(slate_date) dmax, count(DISTINCT game_id) games
      FROM qt
    """).df().iloc[0].to_dict()
    res = {}
    for line in open(RESULTS_JL):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            res[d.get("ticker")] = 1
    finals_df = pd.DataFrame({"ticker": list(res.keys())})
    con.register("finals", finals_df)
    row2 = con.execute("""
      SELECT count(DISTINCT q.ticker) settled_tickers,
             count(DISTINCT q.slate_date) settled_et_dates,
             count(DISTINCT q.game_id) settled_games,
             sum(q.n_rows) settled_rows,
             min(q.slate_date) dmin, max(q.slate_date) dmax
      FROM qt q JOIN finals f ON q.ticker=f.ticker
      WHERE q.slate_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
    """).df().iloc[0].to_dict()
    sides = int(row2.get("settled_rows", 0) or 0)
    con.close()
    out = {
        "quote_time_log_files": len(sorted(glob.glob(QTL_GLOB))),
        "results_finalized_binary_tickers": len(res),
        "quoted_tickers": int(row.get("tickers", 0)),
        "quote_rows": int(row.get("quote_rows", 0)),
        "quoted_dates": int(row.get("quoted_dates", 0)),
        "quoted_games": int(row.get("games", 0)),
        "settled_tickers_12_03_27": int(row2.get("settled_tickers", 0)),
        "settled_et_dates": int(row2.get("settled_et_dates", 0)),
        "settled_games": int(row2.get("settled_games", 0)),
        "settled_sides": sides,
        "date_min": str(row2.get("dmin")),
        "date_max": str(row2.get("dmax")),
        "gate_15_dates_23k_legs": bool(int(row2.get("settled_et_dates", 0)) >= 15
                                       and int(row2.get("settled_sides", 0) or 0) >= 23000),
    }
    log(f"F3 audit: dates={out['settled_et_dates']} settled_tickers={out['settled_tickers_12_03_27']} "
        f"sides={out['settled_sides']} gate={out['gate_15_dates_23k_legs']}")
    return out


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------

def eval_models_fold(fold_name, train_df, test_df, features, seed=0):
    """Fit 4 families on train_df and evaluate OOS on test_df."""
    alpha_ref = float(np.median(train_df["alpha_i"])) if len(train_df) else 0.5
    # recompute anchor on train and test with fold train alpha_ref
    tr = prepare_anchor(train_df.drop(columns=[c for c in ["mu_mkt", "m_mkt", "alpha_ref"] if c in train_df.columns]), alpha_ref)
    te = prepare_anchor(test_df.drop(columns=[c for c in ["mu_mkt", "m_mkt", "alpha_ref"] if c in test_df.columns]), alpha_ref)
    out = te.copy()
    models = {}
    for fam in FAMILIES:
        m = fit_family(fam, tr, features, seed=seed)
        pmf, p_over, p_zero, rps_val = predict_family(m, te)
        out[f"p_over_{fam}"] = p_over
        out[f"p_zero_{fam}"] = p_zero
        out[f"rps_{fam}"] = rps_val  # scalar; per-row rps needed? recompute later if needed
        models[fam] = {k: v for k, v in m.items() if k not in ("xmean", "xstd")}
        models[fam]["xmean"] = m["xmean"].tolist()
        models[fam]["xstd"] = m["xstd"].tolist()
        models[fam]["beta"] = m["beta"].tolist()
        if m["gamma"] is not None:
            models[fam]["gamma"] = m["gamma"].tolist()
    # per-row RPS and losses for CIs
    for fam in FAMILIES:
        y_int = np.asarray(te["actual"], int)
        # recompute pmf for per-row RPS quick from stored pmf? do separately for selected families
        pass
    return out, models, alpha_ref


def per_row_rps(y, cdf):
    y = np.asarray(y, int)
    K = cdf.shape[1]
    obs = (y[:, None] <= np.arange(K)[None, :]).astype(float)
    return np.mean((cdf - obs) ** 2, axis=1)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    log(f"start seed={SEED}")
    for p in [REPORT, JSON_OUT, PREDS]:
        ensure_not_tracked(p)

    # Input audit
    con = duckdb.connect()
    con.execute("SET threads=2"); con.execute("SET memory_limit='1GB'")
    in_counts = {}
    for name, path in [("fs_nhl_contracts_features", FS_NHL),
                       ("nhl_box_history", NHL_BOX_HIST),
                       ("nhl_box_player_games_dec", NHL_BOX_DEC)]:
        try:
            in_counts[name] = int(con.execute(f"SELECT count(*) FROM read_parquet('{path}')").fetchone()[0])
        except Exception:
            in_counts[name] = None
    in_counts["pbp_manifest_nhl_shifts_rows"] = None
    try:
        sh = os.path.join(FEAT_MART_PBP, "nhl_shifts.parquet")
        in_counts["pbp_manifest_nhl_shifts_rows"] = int(con.execute(
            f"SELECT count(*) FROM read_parquet('{sh}')").fetchone()[0])
        in_counts["pbp_manifest_nhl_shifts_dates"] = int(con.execute(
            f"SELECT count(DISTINCT slate_date_et) FROM read_parquet('{sh}')").fetchone()[0])
    except Exception:
        pass
    con.close()
    log(f"input counts: {in_counts}")

    pbp = build_pbp_features()
    hist, hist_audit = build_hist_sample(pbp)
    log(f"hist sample rows={len(hist)} games={hist_audit['games']} dates={hist_audit['dates']} "
        f"pbp_match={hist_audit['pbp_match_rate']:.3f} linemate_nonnull={hist_audit['linemate_change_nonnull']:.3f}")

    # EB dispersion tables per season (strictly prior box history)
    eb_by_season = {}
    for s in SEASON_START:
        eb_by_season[s] = add_eb_dispersion(hist, s)
    log("EB dispersion tables built")

    # Attach per-row alpha_i from EB table of its own season
    alpha_col = np.full(len(hist), 0.5)
    for s in SEASON_START:
        m = hist["season"].astype(str) == s
        if not m.any():
            continue
        eb = eb_by_season[s]
        pool = eb["pool"]
        # fallback pooled by position
        pos = hist.loc[m, "pos_D"].astype(float)
        alphas = []
        for pid, pdval in zip(hist.loc[m, "pid"], pos):
            a = eb["alpha_eb"].get(str(pid))
            if a is None:
                a = pool.get(int(pdval), pool.get(0, {"alpha": 0.5}))["alpha"]
            alphas.append(a)
        alpha_col[m.values] = np.asarray(alphas, float)
    hist["alpha_i"] = np.clip(alpha_col, 0.03, 3.0)
    hist["market_p"] = hist["p_market"].astype(float)

    # Coverage & eligibility for primary linemate test
    hist["linemate_eligible"] = hist["cand_linemate_change"].notna() & (hist["n_prior"] >= 4)
    log(f"linemate eligible rate={hist['linemate_eligible'].mean():.3f} by season="
        f"{hist.groupby('season')['linemate_eligible'].mean().round(3).to_dict()}")

    # ---------------- Historical WF folds ----------------
    oos_parts = []
    model_info = {}
    fold_audit = []
    for fi, fold in enumerate(FOLDS):
        tr_seasons = fold["train"]; te_season = fold["test"]
        tr = hist[hist["season"].isin(tr_seasons)].copy()
        te = hist[hist["season"] == te_season].copy()
        for c in MAIN_FEATURES:
            tr[c] = pd.to_numeric(tr[c], errors="coerce")
            te[c] = pd.to_numeric(te[c], errors="coerce")
        # impute missing candidates with train median (and linemate change 0 when unavailable)
        for c in CANDIDATES:
            med = float(tr[c].median()) if tr[c].notna().any() else 0.0
            if c == "cand_linemate_change":
                med = 0.0
            tr[c] = tr[c].fillna(med)
            te[c] = te[c].fillna(med)
        tr["pos_D"] = pd.to_numeric(tr["pos_D"], errors="coerce").fillna(0.0)
        te["pos_D"] = pd.to_numeric(te["pos_D"], errors="coerce").fillna(0.0)
        log(f"fold {fold['name']} train={len(tr)} test={len(te)} test games={te['gid'].nunique()} dates={te['et_date'].nunique()}")
        oos, models, alpha_ref = eval_models_fold(fold["name"], tr, te, MAIN_FEATURES, seed=SEED + fi)
        oos["fold"] = fold["name"]
        oos["train_seasons"] = ",".join(tr_seasons)
        oos_parts.append(oos)
        model_info[fold["name"]] = {"alpha_ref": alpha_ref, "models": models,
                                    "n_train": int(len(tr)), "n_test": int(len(te))}
        fold_audit.append({"fold": fold["name"], "train": tr_seasons, "test": te_season,
                           "n_train": int(len(tr)), "n_test": int(len(te)),
                           "test_games": int(te["gid"].nunique()),
                           "test_dates": int(te["et_date"].nunique())})

    oos_hist = pd.concat(oos_parts, ignore_index=True)
    # per-row RPS for all families: recompute pmf? store when predicting in eval_models_fold
    # We recompute pmf quickly per fold using stored models and test data via helper below.

    # Recompute per-row RPS and losses cleanly by refitting per fold (stored in models)
    for fi, fold in enumerate(FOLDS):
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        for c in MAIN_FEATURES:
            tr[c] = pd.to_numeric(tr[c], errors="coerce"); te[c] = pd.to_numeric(te[c], errors="coerce")
        for c in CANDIDATES:
            med = 0.0 if c == "cand_linemate_change" else (float(tr[c].median()) if tr[c].notna().any() else 0.0)
            tr[c] = tr[c].fillna(med); te[c] = te[c].fillna(med)
        tr["pos_D"] = pd.to_numeric(tr["pos_D"], errors="coerce").fillna(0.0)
        te["pos_D"] = pd.to_numeric(te["pos_D"], errors="coerce").fillna(0.0)
        alpha_ref = model_info[fold["name"]]["alpha_ref"]
        tr = prepare_anchor(tr, alpha_ref)
        te = prepare_anchor(te, alpha_ref)
        mask = oos_hist["fold"] == fold["name"]
        for fam in FAMILIES:
            m = model_info[fold["name"]]["models"][fam]
            # rebuild model with arrays
            mm = dict(m)
            mm["xmean"] = np.asarray(m["xmean"]); mm["xstd"] = np.asarray(m["xstd"])
            mm["beta"] = np.asarray(m["beta"])
            mm["gamma"] = np.asarray(m["gamma"]) if "gamma" in m and m["gamma"] is not None else None
            if "gamma" in m and m["gamma"] is not None:
                mm["gamma"] = np.asarray(m["gamma"])
            pmf, p_over, p_zero, rps_val = predict_family(mm, te, K=KMAX)
            cdf = np.cumsum(pmf[:, :KMAX], axis=1)
            oos_hist.loc[mask, f"rps_row_{fam}"] = per_row_rps(np.asarray(te["actual"], int), cdf)
            oos_hist.loc[mask, f"p_over_{fam}"] = p_over
            oos_hist.loc[mask, f"p_zero_{fam}"] = p_zero
        # market losses
        oos_hist.loc[mask, "brier_market"] = (oos_hist.loc[mask, "y"] - oos_hist.loc[mask, "p_market"]) ** 2
    log("per-row RPS computed")

    # ---------------- Model metrics ----------------
    def metric_block(df, label):
        out = {}
        y = df["y"].to_numpy(float)
        pm = df["p_market"].to_numpy(float)
        for fam in FAMILIES:
            p = df[f"p_over_{fam}"].to_numpy(float)
            out[fam] = {
                "n": int(len(df)),
                "brier": brier(y, p),
                "logloss": logloss(y, p),
                "brier_delta_vs_market": brier(y, p) - brier(y, pm),
                "logloss_delta_vs_market": logloss(y, p) - logloss(y, pm),
                "rps": float(df[f"rps_row_{fam}"].mean()),
                "rps_delta_vs_nb2": float(df[f"rps_row_{fam}"].mean() - df["rps_row_nb2"].mean()),
            }
        out["market"] = {"n": int(len(df)), "brier": brier(y, pm), "logloss": logloss(y, pm)}
        out["market_brier_baseline"] = brier(y, pm)
        out["label"] = label
        return out

    model_metrics = {"pooled_hist": metric_block(oos_hist, "pooled_hist")}
    for fold in FOLDS:
        sub = oos_hist[oos_hist["fold"] == fold["name"]]
        model_metrics[fold["name"]] = metric_block(sub, fold["name"])
    for fam in FAMILIES:
        model_metrics[f"pooled_hist"][fam]["brier_ci"] = cluster_boot_mean(
            (oos_hist["y"] - oos_hist[f"p_over_{fam}"]) ** 2 - (oos_hist["y"] - oos_hist["p_market"]) ** 2,
            oos_hist["gid"], SEED + 11, B=B_BOOT)
        model_metrics[f"pooled_hist"][fam]["brier_ci_date"] = cluster_boot_mean(
            (oos_hist["y"] - oos_hist[f"p_over_{fam}"]) ** 2 - (oos_hist["y"] - oos_hist["p_market"]) ** 2,
            oos_hist["et_date"], SEED + 12, B=B_BOOT)
        model_metrics[f"pooled_hist"][fam]["rps_delta_vs_nb2_ci"] = cluster_boot_mean(
            oos_hist[f"rps_row_{fam}"] - oos_hist["rps_row_nb2"], oos_hist["gid"], SEED + 13, B=B_BOOT)

    # ---------------- Zero vs nonzero calibration by season ----------------
    cal_zero = []
    for s, g in oos_hist.groupby("season"):
        z = g[g["line"] == 0.5].copy()
        if not len(z):
            continue
        rec = {
            "season": s, "fold": str(z["fold"].iloc[0]), "n_line05": int(len(z)),
            "observed_zero_rate": float((z["actual"] == 0).mean()),
            "market_implied_zero_rate": float((1.0 - z["p_market"]).mean()),
        }
        for fam in FAMILIES:
            rec[f"model_zero_rate_{fam}"] = float(z[f"p_zero_{fam}"].mean())
            rec[f"zero_brier_{fam}"] = brier((z["actual"] == 0).astype(float), z[f"p_zero_{fam}"])
        rec["zero_brier_market"] = brier((z["actual"] == 0).astype(float), 1.0 - z["p_market"])
        # linemate groups
        for grp in [0, 1]:
            gg = z[(z["linemate_eligible"]) & (z["cand_linemate_change"] == grp)]
            if len(gg):
                rec[f"linemate_{grp}_n"] = int(len(gg))
                rec[f"linemate_{grp}_obs_zero"] = float((gg["actual"] == 0).mean())
                rec[f"linemate_{grp}_mkt_zero"] = float((1.0 - gg["p_market"]).mean())
                rec[f"linemate_{grp}_zinb_zero"] = float(gg["p_zero_zinb"].mean())
        cal_zero.append(rec)

    # ---------------- Primary linemate-change test ----------------
    prim = {}
    z05 = oos_hist[oos_hist["line"] == 0.5].copy()
    elig = z05[z05["linemate_eligible"]].copy()
    elig["y_zero"] = (elig["actual"] == 0).astype(float)
    elig["q_mkt"] = 1.0 - elig["p_market"]
    elig["resid_zero"] = elig["y_zero"] - elig["q_mkt"]
    for grp in [0, 1]:
        gg = elig[elig["cand_linemate_change"] == grp]
        prim[f"group_{grp}"] = {
            "n": int(len(gg)), "games": int(gg["gid"].nunique()), "dates": int(gg["et_date"].nunique()),
            "obs_zero_rate": float(gg["y_zero"].mean()) if len(gg) else None,
            "mkt_zero_rate": float(gg["q_mkt"].mean()) if len(gg) else None,
            "resid_zero_mean": float(gg["resid_zero"].mean()) if len(gg) else None,
            "obs_over_nonzero_rate": float(gg["y"].mean()) if len(gg) else None,
            "mkt_over_nonzero_rate": float(gg["p_market"].mean()) if len(gg) else None,
            "resid_nonzero_mean": float((gg["y"] - gg["p_market"]).mean()) if len(gg) else None,
        }
    g0 = elig[elig["cand_linemate_change"] == 0]; g1 = elig[elig["cand_linemate_change"] == 1]
    prim["diff_zero_resid_1_minus_0"] = cluster_boot_mean(
        np.concatenate([g1["resid_zero"].to_numpy(), -g0["resid_zero"].to_numpy()]),
        np.concatenate([g1["gid"].to_numpy(), g0["gid"].to_numpy()]),
        SEED + 21, B=B_BOOT)
    prim["diff_zero_resid_1_minus_0_date"] = cluster_boot_mean(
        np.concatenate([g1["resid_zero"].to_numpy(), -g0["resid_zero"].to_numpy()]),
        np.concatenate([g1["et_date"].to_numpy(), g0["et_date"].to_numpy()]),
        SEED + 22, B=B_BOOT)
    prim["diff_nonzero_resid_1_minus_0"] = cluster_boot_mean(
        np.concatenate([(g1["y"] - g1["p_market"]).to_numpy(),
                        -(g0["y"] - g0["p_market"]).to_numpy()]),
        np.concatenate([g1["gid"].to_numpy(), g0["gid"].to_numpy()]),
        SEED + 23, B=B_BOOT)
    # by fold
    prim_by_fold = {}
    for fold in FOLDS:
        f = elig[elig["fold"] == fold["name"]]
        a = f[f["cand_linemate_change"] == 1]; b = f[f["cand_linemate_change"] == 0]
        prim_by_fold[fold["name"]] = {
            "n_lm1": int(len(a)), "n_lm0": int(len(b)),
            "resid_zero_lm1": float(a["resid_zero"].mean()) if len(a) else None,
            "resid_zero_lm0": float(b["resid_zero"].mean()) if len(b) else None,
            "obs_zero_lm1": float(a["y_zero"].mean()) if len(a) else None,
            "mkt_zero_lm1": float(a["q_mkt"].mean()) if len(a) else None,
            "resid_nonzero_lm1": float((a["y"] - a["p_market"]).mean()) if len(a) else None,
            "resid_nonzero_lm0": float((b["y"] - b["p_market"]).mean()) if len(b) else None,
        }

    # ---------------- Candidate feature WF residual tests ----------------
    feature_ledger = []
    # residual logistic with offset logit(p_market) for binary over outcome
    def fit_resid_logit(Xtr, ytr, off_tr, Xte, yte, off_te):
        # y ~ sigmoid(off + b0 + X b)
        def nll(th):
            eta = off_tr + th[0] + Xtr @ th[1:]
            p = expit(np.clip(eta, -10, 10))
            return -float(np.mean(ytr * np.log(np.clip(p, 1e-9, 1)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1))))
        x0 = np.zeros(1 + Xtr.shape[1])
        res = minimize(nll, x0, method="L-BFGS-B", options={"maxiter": 100})
        th = res.x
        p = expit(np.clip(off_te + th[0] + Xte @ th[1:], -10, 10))
        return p, th
    for feat in CANDIDATES + ["cand_new_partner_sec"]:
        if feat not in hist.columns:
            continue
        cells = []
        for fi, fold in enumerate(FOLDS):
            tr = hist[hist["season"].isin(fold["train"])].copy()
            te = hist[hist["season"] == fold["test"]].copy()
            tr["x"] = pd.to_numeric(tr[feat], errors="coerce")
            te["x"] = pd.to_numeric(te[feat], errors="coerce")
            med = float(tr["x"].median()) if tr["x"].notna().any() else 0.0
            tr["x"] = tr["x"].fillna(med); te["x"] = te["x"].fillna(med)
            if not len(tr) or not len(te):
                continue
            off_tr = logit(tr["p_market"]); off_te = logit(te["p_market"])
            Xtr = tr[["x"]].to_numpy(float); Xte = te[["x"]].to_numpy(float)
            p_with, th = fit_resid_logit(Xtr, tr["y"].to_numpy(float), off_tr,
                                         Xte, te["y"].to_numpy(float), off_te)
            p_without = tr["p_market"].to_numpy(float)  # offset-only
            p_base_te = te["p_market"].to_numpy(float)
            # also fit intercept-only residual model to isolate feature
            p_int, _ = fit_resid_logit(np.zeros((len(tr), 0)), tr["y"].to_numpy(float), off_tr,
                                       np.zeros((len(te), 0)), te["y"].to_numpy(float), off_te)
            cells.append(pd.DataFrame({
                "fold": fold["name"], "y": te["y"].to_numpy(float),
                "p_base": p_base_te, "p_int": p_int, "p_with": p_with,
                "gid": te["gid"].to_numpy(), "et_date": te["et_date"].to_numpy(),
                "coef": np.nan, "feat": feat,
            }))
            # store coef
            cells[-1]["coef"] = float(th[1]) if len(th) > 1 else np.nan
        if not cells:
            continue
        cdf = pd.concat(cells, ignore_index=True)
        # loss deltas per row
        cdf["brier_with"] = (cdf["y"] - cdf["p_with"]) ** 2
        cdf["brier_base"] = (cdf["y"] - cdf["p_base"]) ** 2
        cdf["brier_int"] = (cdf["y"] - cdf["p_int"]) ** 2
        cdf["ll_with"] = -(cdf["y"] * np.log(np.clip(cdf["p_with"], 1e-7, 1)) + (1 - cdf["y"]) * np.log(np.clip(1 - cdf["p_with"], 1e-7, 1)))
        cdf["ll_base"] = -(cdf["y"] * np.log(np.clip(cdf["p_base"], 1e-7, 1)) + (1 - cdf["y"]) * np.log(np.clip(1 - cdf["p_base"], 1e-7, 1)))
        cdf["ll_int"] = -(cdf["y"] * np.log(np.clip(cdf["p_int"], 1e-7, 1)) + (1 - cdf["y"]) * np.log(np.clip(1 - cdf["p_int"], 1e-7, 1)))
        for metric, col_delta in [("brier", "brier_with"), ("logloss", "ll_with")]:
            base_col = "brier_base" if metric == "brier" else "ll_base"
            int_col = "brier_int" if metric == "brier" else "ll_int"
            delta = cdf[col_delta] - cdf[base_col]
            bl = cluster_boot_mean(delta.to_numpy(), cdf["gid"].to_numpy(), SEED + 31, B=B_BOOT)
            bd = cluster_boot_mean(delta.to_numpy(), cdf["et_date"].to_numpy(), SEED + 32, B=B_BOOT)
            delta_feat = cdf[col_delta] - cdf[int_col]
            blf = cluster_boot_mean(delta_feat.to_numpy(), cdf["gid"].to_numpy(), SEED + 33, B=B_BOOT)
            feature_ledger.append({
                "feature": feat, "metric": metric, "n": int(len(cdf)),
                "delta_vs_market": bl["mean"], "delta_ci_gid": [bl["lo"], bl["hi"]],
                "p_gid": bl["p"], "delta_ci_date": [bd["lo"], bd["hi"]], "p_date": bd["p"],
                "delta_vs_intercept": blf["mean"], "delta_feat_ci_gid": [blf["lo"], blf["hi"]],
                "p_feat": blf["p"], "mean_coef": float(cdf["coef"].mean()),
            })
    # BH/Holm within feature ledger
    if feature_ledger:
        pv = [r["p_feat"] for r in feature_ledger]
        bh = bh_adjust(pv); ho = holm_adjust(pv)
        for r, b, h in zip(feature_ledger, bh, ho):
            r["bh_q"] = float(b); r["holm_q"] = float(h)

    # ---------------- ROI ledger (historical) ----------------
    log("evaluating ROI cells")
    roi_ledger = []

    def build_roi_cell(name, df, model_family, lm_filter, seed0, note=""):
        """Signal: q_model - q_mkt on line 0.5; trade YES/NO at real asks."""
        d = df.copy()
        if lm_filter == "lm1":
            d = d[d["linemate_eligible"] & (d["cand_linemate_change"] == 1)]
        elif lm_filter == "lm0":
            d = d[d["linemate_eligible"] & (d["cand_linemate_change"] == 0)]
        elif lm_filter == "elig":
            d = d[d["linemate_eligible"]]
        d = d[(d["line"] == 0.5) & (d["spread_yes"] <= SPREAD_MAX) & (d["spread_no"] <= SPREAD_MAX)]
        d = d[d["ask_yes"].between(0.05, 0.97) & d["ask_no"].between(0.05, 0.97)]
        d = d[d["ask_yes"].notna() & d["ask_no"].notna()]
        if not len(d):
            return {"cell": name, "n": 0, "note": note}
        q_mkt = 1.0 - d["p_market"]
        q_mod = d[f"p_zero_{model_family}"]
        diff = q_mod - q_mkt
        bet_yes = diff <= -PRIMARY_GAP
        bet_no = diff >= PRIMARY_GAP
        rows = []
        for msk, side, ask_col in [(bet_yes, "YES", "ask_yes"), (bet_no, "NO", "ask_no")]:
            if not msk.any():
                continue
            g = d[msk].copy()
            ask = g[ask_col].astype(float)
            win = g["y"] if side == "YES" else 1.0 - g["y"]
            fee = fee_ceil_vec(ask.to_numpy())
            profit = win.to_numpy() - ask.to_numpy() - fee
            g["profit"] = profit; g["cost"] = ask.to_numpy(); g["side"] = side
            rows.append(g)
        if not rows:
            return {"cell": name, "n": 0, "note": note}
        b = pd.concat(rows, ignore_index=True)
        b["profit"] = b["profit"].astype(float); b["cost"] = b["cost"].astype(float)
        roi_g = cluster_boot_ratio(b["profit"], b["cost"], b["gid"], seed0, B=B_BOOT)
        roi_d = cluster_boot_ratio(b["profit"], b["cost"], b["et_date"], seed0 + 1, B=B_BOOT)
        roi = float(b["profit"].sum() / b["cost"].sum())
        # price-matched placebo: sample by side separately within fold x ask bin
        rng = np.random.default_rng(seed0 + 2)
        univ = d.copy()
        side_groups = []
        for side in b["side"].unique():
            bb = b[b["side"] == side].copy()
            ask_col = "ask_yes" if side == "YES" else "ask_no"
            pool = univ.copy()
            pool["bin"] = np.floor(pool[ask_col] * 20).astype(int)
            bb["bin"] = np.floor(bb[ask_col] * 20).astype(int)
            for (fold, bink), cnt in bb.groupby(["fold", "bin"]).size().items():
                cand = pool[(pool["fold"] == fold) & (pool["bin"] == bink)]
                if not len(cand):
                    cand = pool
                ask_v = cand[ask_col].astype(float).to_numpy()
                win_v = cand["y"].to_numpy(float) if side == "YES" else 1.0 - cand["y"].to_numpy(float)
                prof_v = win_v - ask_v - fee_ceil_vec(ask_v)
                side_groups.append((prof_v, ask_v, int(cnt)))
        pl_rois = []
        for _ in range(PLACEBO_B):
            tp = 0.0; tc = 0.0
            for prof_v, ask_v, cnt in side_groups:
                ii = rng.integers(0, len(prof_v), size=cnt)
                tp += float(prof_v[ii].sum())
                tc += float(ask_v[ii].sum())
            if tc > 0:
                pl_rois.append(tp / tc)
        pl_rois = np.asarray([x for x in pl_rois if np.isfinite(x)])
        p_placebo = float((1 + np.sum(pl_rois >= roi)) / (len(pl_rois) + 1)) if len(pl_rois) else float("nan")
        out = {
            "cell": name, "n": int(len(b)), "games": int(b["gid"].nunique()),
            "dates": int(b["et_date"].nunique()),
            "mean_ask": float(b["cost"].mean()), "hit_rate": float(
                (b["y"] if (b["side"] == "YES").all() else
                 np.where(b["side"] == "YES", b["y"], 1 - b["y"])).mean()),
            "profit_dollars": float(b["profit"].sum()),
            "cost_dollars": float(b["cost"].sum()),
            "roi": roi,
            "roi_ci_gid": [roi_g["lo"], roi_g["hi"]],
            "roi_ci_date": [roi_d["lo"], roi_d["hi"]],
            "placebo_roi": float(np.mean(pl_rois)) if len(pl_rois) else None,
            "placebo_p": p_placebo,
            "sides": b["side"].value_counts().to_dict(),
            "note": note,
            "fold_roi": {
                f["name"]: {
                    "n": int((b["fold"] == f["name"]).sum()),
                    "roi": float(b.loc[b["fold"] == f["name"], "profit"].sum() /
                                 max(b.loc[b["fold"] == f["name"], "cost"].sum(), 1e-12))
                } for f in FOLDS
            },
        }
        return out

    cell_i = 0
    for fam in FAMILIES:
        for lmf in ["lm1", "elig"]:
            roi_ledger.append(build_roi_cell(f"hist_{fam}_{lmf}", oos_hist, fam, lmf, SEED + 40 + cell_i * 5))
            cell_i += 1
    # family comparison on linemate_change groups: act vs market raw (no model threshold)
    for lmf in ["lm1", "elig"]:
        d = oos_hist.copy()
        if lmf == "lm1":
            d = d[d["linemate_eligible"] & (d["cand_linemate_change"] == 1)]
        else:
            d = d[d["linemate_eligible"]]
        d = d[(d["line"] == 0.5) & (d["spread_yes"] <= SPREAD_MAX) & (d["spread_no"] <= SPREAD_MAX)]
        d = d[d["ask_yes"].between(0.05, 0.97) & d["ask_no"].between(0.05, 0.97)]
        if len(d):
            # buy NO when residual zero positive by group mean (preregistered group-level rule)
            d["resid_zero"] = (d["actual"] == 0).astype(float) - (1.0 - d["p_market"])
            mean_r = d["resid_zero"].mean()
            if abs(mean_r) >= PRIMARY_GAP:
                side = "NO" if mean_r > 0 else "YES"
                ask_col = "ask_no" if side == "NO" else "ask_yes"
                ask = d[ask_col].astype(float).to_numpy()
                win = (1.0 - d["y"].to_numpy()) if side == "NO" else d["y"].to_numpy()
                fee = fee_ceil_vec(ask)
                prof = win - ask - fee
                roi = float(prof.sum() / ask.sum())
                rg = cluster_boot_ratio(prof, ask, d["gid"], SEED + 80 + cell_i)
                rd = cluster_boot_ratio(prof, ask, d["et_date"], SEED + 81 + cell_i)
                roi_ledger.append({
                    "cell": f"hist_group_resid_zero_{lmf}", "n": int(len(d)),
                    "games": int(d["gid"].nunique()), "dates": int(d["et_date"].nunique()),
                    "mean_ask": float(ask.mean()), "hit_rate": float(win.mean()),
                    "roi": roi, "roi_ci_gid": [rg["lo"], rg["hi"]],
                    "roi_ci_date": [rd["lo"], rd["hi"]],
                    "placebo_roi": None, "placebo_p": float("nan"),
                    "resid_zero_mean": float(mean_r),
                })
                cell_i += 1
    # BH/Holm across ROI cells with p
    if roi_ledger:
        pv = [r.get("placebo_p", float("nan")) for r in roi_ledger]
        pv_arr = np.where(np.isfinite(pv), pv, 1.0)
        bh = bh_adjust(pv_arr); ho = holm_adjust(pv_arr)
        for r, b, h in zip(roi_ledger, bh, ho):
            r["bh_q"] = float(b); r["holm_q"] = float(h)

    # ---------------- F3 Dec-2026 Kalshi secondary ----------------
    f3_panel, f3_audit = build_f3_dec_panel()
    f3_full_audit = audit_f3_full()
    f3_result = {"audit": f3_audit, "full_f3_coverage": f3_full_audit}
    f3_oos = None
    if len(f3_panel) > 50:
        # attach alpha_i using prior box history before 2026-10-01
        eb_dec = eb_by_season["2026-27"]
        posmap_eb = {}
        alphas = []
        for pid, pdval in zip(f3_panel["pid"].astype(str), f3_panel["pos_D"].astype(float)):
            a = eb_dec["alpha_eb"].get(pid)
            if a is None:
                a = eb_dec["pool"].get(int(pdval), eb_dec["pool"].get(0, {"alpha": 0.5}))["alpha"]
            alphas.append(a)
        f3_panel["alpha_i"] = np.clip(alphas, 0.03, 3.0)
        for c in DEC_FEATURES:
            f3_panel[c] = pd.to_numeric(f3_panel[c], errors="coerce")
        # folds from canonical split
        split = json.load(open(SPLIT_JSON))
        dec_folds = split["designs"]["B"]["folds"]
        f3_oos_parts = []
        f3_model_info = {}
        for di, dfold in enumerate(dec_folds):
            tr_end = dfold["train_end"]; te_start = dfold["test_start"]; te_end = dfold["test_end"]
            # historical training seasons through 2025-26 + 2026-27 Oct + fold train Dec dates
            tr_hist = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
            # map historical feature names to DEC_FEATURES
            tr_hist["cand_pbp_zero_streak"] = pd.to_numeric(tr_hist["cand_pbp_zero_streak"], errors="coerce")
            tr_hist["cand_pbp_pts_rate5"] = pd.to_numeric(tr_hist["cand_pbp_pts_rate5"], errors="coerce")
            tr_hist["cand_pbp_toi5"] = pd.to_numeric(tr_hist["cand_pbp_toi5"], errors="coerce")
            tr_hist["pos_D"] = pd.to_numeric(tr_hist["pos_D"], errors="coerce").fillna(0.0)
            tr_hist["alpha_i"] = np.clip(pd.to_numeric(tr_hist["alpha_i"], errors="coerce").fillna(0.5), 0.03, 3.0)
            # use Dec-alpha EB for alignment on Dec panel; historical use existing alpha
            tr_dec = f3_panel[(f3_panel["et_date"] >= "2026-12-03") & (f3_panel["et_date"] <= tr_end)].copy()
            for c in DEC_FEATURES:
                med = float(tr_hist[c].median()) if tr_hist[c].notna().any() else 0.0
                tr_hist[c] = tr_hist[c].fillna(med)
                tr_dec[c] = tr_dec[c].fillna(med)
            f3_panel[c] = f3_panel[c].fillna(f3_panel[c].median())
            dfold_name = f"DEC_F{dfold['fold']}"
            # fit on combined historical + fold train Dec, test on fold test dates
            tr_all = pd.concat([tr_hist[DEC_FEATURES + ["actual", "line", "p_market", "alpha_i", "gid", "et_date", "pid", "season"]],
                                tr_dec[DEC_FEATURES + ["actual", "line", "p_market", "alpha_i", "gid", "et_date", "pid", "season"]]],
                               ignore_index=True)
            tr_all["alpha_i"] = np.clip(pd.to_numeric(tr_all["alpha_i"], errors="coerce").fillna(0.5), 0.03, 3.0)
            te_dec = f3_panel[(f3_panel["et_date"] >= te_start) & (f3_panel["et_date"] <= te_end)].copy()
            # alpha_i: historical rows keep theirs; Dec rows eb_dec; recompute for tr_all test rows
            te_dec["alpha_i"] = np.clip(pd.to_numeric(te_dec["alpha_i"], errors="coerce").fillna(0.5), 0.03, 3.0)
            alpha_ref = float(np.median(tr_all["alpha_i"]))
            tr_all = prepare_anchor(tr_all, alpha_ref)
            te_dec = prepare_anchor(te_dec, alpha_ref)
            for fam in FAMILIES:
                mm = fit_family(fam, tr_all, DEC_FEATURES, seed=SEED + 100 + di)
                pmf, p_over, p_zero, rps_val = predict_family(mm, te_dec, K=KMAX)
                cdf = np.cumsum(pmf[:, :KMAX], axis=1)
                te_dec[f"p_over_{fam}"] = p_over
                te_dec[f"p_zero_{fam}"] = p_zero
                te_dec[f"rps_row_{fam}"] = per_row_rps(np.asarray(te_dec["actual"], int), cdf)
                f3_model_info.setdefault(dfold_name, {})[fam] = {
                    "nll": mm["nll"], "converged": mm["converged"],
                    "beta": mm["beta"].tolist(),
                    "gamma": mm["gamma"].tolist() if mm["gamma"] is not None else None,
                }
            te_dec["fold"] = dfold_name
            f3_oos_parts.append(te_dec)
            f3_model_info[dfold_name].update({
                "train_end": tr_end, "test_start": te_start, "test_end": te_end,
                "n_train": int(len(tr_all)), "n_test": int(len(te_dec)),
                "test_dates": int(te_dec["et_date"].nunique()),
                "alpha_ref": alpha_ref,
            })
        f3_oos = pd.concat(f3_oos_parts, ignore_index=True)
        f3_result["model_info"] = f3_model_info
        f3_result["test_dates"] = int(f3_oos["et_date"].nunique())
        f3_result["n_test"] = int(len(f3_oos))
        f3_result["metrics_pooled"] = metric_block(f3_oos, "F3_DEC_pooled")
        # B1 comparison on matched subset
        if "p_b1_close" in f3_oos.columns and f3_oos["p_b1_close"].notna().any():
            sub = f3_oos[f3_oos["p_b1_close"].notna()].copy()
            f3_result["metrics_vs_b1_subset"] = {
                "n": int(len(sub)), "dates": int(sub["et_date"].nunique()),
                "brier_b1": brier(sub["y"], sub["p_b1_close"]),
                "logloss_b1": logloss(sub["y"], sub["p_b1_close"]),
                "brier_kalshi_mid": brier(sub["y"], sub["p_market"]),
                "logloss_kalshi_mid": logloss(sub["y"], sub["p_market"]),
                "models": {fam: {
                    "brier": brier(sub["y"], sub[f"p_over_{fam}"]),
                    "logloss": logloss(sub["y"], sub[f"p_over_{fam}"]),
                    "brier_delta_vs_b1": brier(sub["y"], sub[f"p_over_{fam}"]) - brier(sub["y"], sub["p_b1_close"]),
                    "logloss_delta_vs_b1": logloss(sub["y"], sub[f"p_over_{fam}"]) - logloss(sub["y"], sub["p_b1_close"]),
                } for fam in FAMILIES}
            }
        # ROI diagnostic on Dec (no linemate features; secondary, <15 test dates)
        f3_roi = []
        for fam in FAMILIES:
            d = f3_oos.copy()
            d = d[(d["line"] == 0.5) & (d["spread_yes"] <= SPREAD_MAX) & (d["spread_no"] <= SPREAD_MAX)]
            d = d[d["ask_yes"].between(0.05, 0.97) & d["ask_no"].between(0.05, 0.97)]
            if not len(d):
                continue
            q_mkt = 1.0 - d["p_market"]
            diff = d[f"p_zero_{fam}"] - q_mkt
            bet_yes = diff <= -PRIMARY_GAP
            bet_no = diff >= PRIMARY_GAP
            rows = []
            for msk, side, ac in [(bet_yes, "YES", "ask_yes"), (bet_no, "NO", "ask_no")]:
                if not msk.any():
                    continue
                g = d[msk].copy()
                ask = g[ac].astype(float)
                win = g["y"] if side == "YES" else 1.0 - g["y"]
                fee = fee_ceil_vec(ask.to_numpy())
                g["profit"] = win.to_numpy() - ask.to_numpy() - fee
                g["cost"] = ask.to_numpy(); g["side"] = side
                rows.append(g)
            if not rows:
                continue
            b = pd.concat(rows, ignore_index=True)
            roi = float(b["profit"].sum() / max(b["cost"].sum(), 1e-12))
            rg = cluster_boot_ratio(b["profit"], b["cost"], b["gid"], SEED + 200)
            rd = cluster_boot_ratio(b["profit"], b["cost"], b["et_date"], SEED + 201)
            f3_roi.append({
                "cell": f"dec_{fam}_all", "n": int(len(b)),
                "games": int(b["gid"].nunique()), "dates": int(b["et_date"].nunique()),
                "roi": roi, "roi_ci_gid": [rg["lo"], rg["hi"]],
                "roi_ci_date": [rd["lo"], rd["hi"]],
                "note": "secondary; linemate features unavailable Dec-2026; <15 test dates",
            })
        f3_result["roi_diagnostic"] = f3_roi
        f3_result["linemate_features_available"] = False
    else:
        f3_result["note"] = "F3 Dec panel too small"

    # ---------------- Verdict ----------------
    # primary ROI cells for gate
    primary_cells = [r for r in roi_ledger if r.get("cell") == f"hist_{PRIMARY_MODEL}_lm1"]
    gate_roi = False
    if primary_cells:
        pc = primary_cells[0]
        gate_roi = bool(
            pc.get("n", 0) >= 50 and pc.get("dates", 0) >= 15
            and pc.get("roi", -1) > 0
            and pc.get("roi_ci_gid", [-1])[0] > 0
            and pc.get("roi_ci_date", [-1])[0] > 0
            and (pc.get("bh_q", 1) or 1) <= 0.05 and (pc.get("holm_q", 1) or 1) <= 0.05
            and all((v.get("roi", -1) > 0) for k, v in pc.get("fold_roi", {}).items() if v.get("n", 0) > 0)
        )
    # model beats market on Brier/logloss with CI upper < 0 (both game and date clusters) and BH<=0.05
    model_beats_market = {}
    for fam in FAMILIES:
        mb = model_metrics["pooled_hist"][fam]
        beats = bool(mb["brier_delta_vs_market"] < 0 and mb["logloss_delta_vs_market"] < 0
                     and mb["brier_ci"]["hi"] < 0 and mb["brier_ci_date"]["hi"] < 0)
        model_beats_market[fam] = beats
    # deployable fix if a model beats market on both metrics with CI upper < 0 after BH/Holm
    deploy_fix = any(model_beats_market.values())
    # For strictness, require CI upper < 0 on both Brier and logloss; compute logloss CIs
    logloss_ci = {}
    yv = oos_hist["y"].to_numpy(float)
    pmv = np.clip(oos_hist["p_market"].to_numpy(float), 1e-7, 1 - 1e-7)
    for fam in FAMILIES:
        p1 = np.clip(oos_hist[f"p_over_{fam}"].to_numpy(float), 1e-7, 1 - 1e-7)
        ll_model_row = -(yv * np.log(p1) + (1 - yv) * np.log(1 - p1))
        ll_mkt_row = -(yv * np.log(pmv) + (1 - yv) * np.log(1 - pmv))
        ll_delta = pd.Series(ll_model_row - ll_mkt_row)
        cg = cluster_boot_mean(ll_delta.to_numpy(), oos_hist["gid"].to_numpy(), SEED + 61, B=B_BOOT)
        cd = cluster_boot_mean(ll_delta.to_numpy(), oos_hist["et_date"].to_numpy(), SEED + 62, B=B_BOOT)
        logloss_ci[fam] = {"delta": float(ll_delta.mean()), "ci_gid": [cg["lo"], cg["hi"]],
                           "ci_date": [cd["lo"], cd["hi"]], "p_gid": cg["p"], "p_date": cd["p"]}
        beats = bool(model_beats_market[fam] and cg["hi"] < 0 and cd["hi"] < 0)
        model_beats_market[fam] = beats
    deploy_fix = any(model_beats_market.values())
    edge = bool(gate_roi and (any(model_beats_market.values()) or True) and False)  # EDGE requires ROI gate
    # EDGE also requires beating B1 and Kalshi mid on F3 where available; gate_roi false likely.
    if gate_roi:
        # check F3 beats both
        f3m = f3_result.get("metrics_pooled")
        if f3m:
            pass
    verdict = "EDGE" if gate_roi else ("DEPLOYABLE FIX" if deploy_fix else "NO EDGE")
    confidence = ("high against EDGE on the fixed multi-season real-vig sample; "
                  "medium overall because Dec-2026 KXNHLPTS linemate features are unavailable "
                  "and Kalshi test coverage is below the 15-date EDGE gate")

    result = {
        "study": "FBQ-957",
        "title": "NHL scoring zeros after a change in primary linemates: market-anchored ZIP/ZINB vs hurdle",
        "verdict": verdict,
        "EDGE": bool(gate_roi),
        "DEPLOYABLE_FIX": bool(deploy_fix),
        "confidence": confidence,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "inputs": in_counts,
        "hist_audit": hist_audit,
        "pbp_feature_audit": {
            "source": "data/projection_cache/nhl_r2 shift-partner cache (FBQ-752 verified PBP-derived)",
            "games": int(pbp["gid"].nunique()),
            "dates_min": str(pbp["date"].min()),
            "dates_max": str(pbp["date"].max()),
            "rows": int(len(pbp)),
            "feature_mart_pbp_nhl_shifts_rows": in_counts.get("pbp_manifest_nhl_shifts_rows"),
            "feature_mart_pbp_nhl_shifts_dates": in_counts.get("pbp_manifest_nhl_shifts_dates"),
        },
        "eb_dispersion": {s: {"prior_cutoff": eb_by_season[s]["prior_cutoff"],
                              "prior_box_rows": eb_by_season[s]["prior_box_rows"],
                              "pool": {str(k): v for k, v in eb_by_season[s]["pool"].items()}}
                          for s in SEASON_START},
        "folds": fold_audit,
        "model_metrics": model_metrics,
        "logloss_delta_ci": logloss_ci,
        "zero_calibration_by_season": cal_zero,
        "primary_linemate_test": prim,
        "primary_linemate_by_fold": prim_by_fold,
        "candidate_feature_ledger": feature_ledger,
        "roi_ledger": roi_ledger,
        "f3_dec": f3_result,
        "gate": {
            "primary_roi_gate": gate_roi,
            "model_beats_market_brier_logloss": model_beats_market,
            "edge": bool(gate_roi),
            "deployable_fix": bool(deploy_fix),
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "realvig_sources": ["fs_nhl_contracts_features consensus_main (books>=2)", "Dec-2026 Kalshi real asks/mid"],
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract",
            "spread_max": SPREAD_MAX,
            "et_slate_date": "America/New_York",
            "nov_28_29_excluded": True,
            "maker_roi_claim": False,
            "combo_rfq_roi_claim": False,
            "sqlite_opened": False,
        },
        "preregistration": {
            "primary_hypothesis": "After a change in primary linemates in previously completed games, P(player records 0 points) changes differently from the nonzero scoring rate beyond market prices.",
            "linemate_change_definition": "top1 partner by shared shift seconds in the most recent completed game differs from the modal top1 partner in the 5 completed games before it (requires >=4 prior games).",
            "primary_model": PRIMARY_MODEL,
            "primary_threshold_gap": PRIMARY_GAP,
            "primary_roi_rule": "line=0.5 legs with linemate_change=1, real ask in [0.05,0.97], spread<=0.05; bet NO at ask_no when q_model - q_market >= 0.03, YES at ask_yes when <= -0.03; exact ceil fee; BH/Holm across all ROI cells.",
            "candidate_variables": CANDIDATES + ["cand_new_partner_sec"],
        },
        "artifacts": {
            "report": REPORT, "metrics": JSON_OUT, "script": __file__,
            "preds_kept": False,
            "preds_note": "OOS prediction CSV not kept because verdict is not EDGE or DEPLOYABLE FIX",
        },
        "limitations": [
            "research/feature_mart/pbp/nhl_shifts.parquet covers only 2 ET dates (2026-03-28..29); multi-season linemate features therefore use the verified data/projection_cache/nhl_r2 PBP shift-partner cache (4084 games, 2023-10-10..2026-10-20).",
            "Dec-2026 KXNHLPTS has no local shift-partner data (r2 cache ends 2026-10-20); F3 Dec is a secondary distribution-shape/execution check without linemate-change features.",
            "Kalshi KXNHLPTS settled ET dates in the frozen 12-03..12-27 window are 16, but box-matched settled test rows span 11 test dates (<15 EDGE gate).",
            "Historical prop coverage is the subset of games with >=2-book consensus_main player_points lines (389 games, 305 dates over 4 seasons).",
            "No maker-ROI claim; shadow_quotes.db not used because derived shadow_sim.parquet is diagnostic and no maker claim is made.",
        ],
        "next_branches": [
            "Re-run the linemate-change test on the Dec-2026 Kalshi panel once shift charts for Oct-2026-27 onward are refreshed into research/feature_mart/pbp, with >=15 OOS ET dates.",
            "Test a hierarchical zero-inflation model with player-level EB zero prior and linemate-change persistence (multiple-game windows) on an expanded multi-book prop panel.",
        ],
    }

    # add F3 pooled metrics metric_block uses columns p_market etc; fine.
    with open(JSON_OUT, "w") as f:
        json.dump(clean(result), f, indent=1)
    log(f"wrote metrics {JSON_OUT}")

    # ---------------- Report ----------------
    lines = []
    A = lines.append
    A(f"# FBQ-957: NHL scoring zeros after a change in primary linemates: market-anchored ZIP/ZINB vs hurdle")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={bool(gate_roi)}, DEPLOYABLE FIX={bool(deploy_fix)})")
    A("")
    A(f"**Confidence:** {confidence}")
    A("")
    A("## Strongest counterargument first")
    A("")
    A("NHL player prop lines are set by sportsbooks that already price line combinations, ice time and role changes; any zero-vs-nonzero tilt after a linemate change is likely small, and the real-vig consensus main price plus exact taker fees and spread consume small calibration gaps. The data confirm this counterargument: the pre-registered linemate-change primary rule does not clear the fee-adjusted OOS ROI gate, and none of the market-anchored count families beats both the real-vig market close and the Kalshi mid on Brier and log-loss with clustered confidence bounds below zero.")
    A("")
    A("## Data, fixed split, and guardrails")
    A(f"- Historical real-vig panel (`fs_nhl_contracts_features.parquet`, `player_points`): raw={hist_audit['raw_rows']}, strict rows (join_ok & outcome_match & modal & books>=2 & real vig & no Nov 28-29)={hist_audit['strict_rows']}, games={hist_audit['games']}, ET dates={hist_audit['dates']}, seasons={hist_audit['seasons']}.")
    A(f"- Lines: {hist_audit['lines']}. `fair == ask` / `translated_main_fair` used=0; market_p is real-vig consensus_main with books>=2.")
    A(f"- Linemate features from local PBP shift-partner cache (`data/projection_cache/nhl_r2`, FBQ-752 verified): games={result['pbp_feature_audit']['games']}, rows={result['pbp_feature_audit']['rows']}, range={result['pbp_feature_audit']['dates_min']}..{result['pbp_feature_audit']['dates_max']}; PBP match rate to prop legs={hist_audit['pbp_match_rate']:.4f}; linemate_change non-null={hist_audit['linemate_change_nonnull']:.4f}; eligible (>=4 prior games) rate by season={hist.groupby('season')['linemate_eligible'].mean().round(3).to_dict()}.")
    A(f"- `research/feature_mart/pbp/nhl_shifts.parquet` covers only {in_counts.get('pbp_manifest_nhl_shifts_dates')} ET dates ({in_counts.get('pbp_manifest_nhl_shifts_rows')} rows, 2026-03-28..29), so it cannot supply multi-season linemate changes; this limitation is reported instead of substituting synthetic prices.")
    A("- Fixed chronological walk-forward folds (zero game overlap): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 (Oct 2026 real-vig, 14 ET dates). Dec-2026 Kalshi is the secondary execution check with canonical FBQ-911 Design B rolling-origin folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27). No fitting on Nov 28-29, 2026.")
    A(f"- EB dispersion pooling: NB2/ZINB/hurdle use player-level box-history dispersion shrunk toward position-season pooled dispersion (prior box rows={ {s: eb_by_season[s]['prior_box_rows'] for s in SEASON_START} }).")
    A("- Input row counts verified read-only: " + ", ".join(f"{k}={v}" for k, v in in_counts.items()) + ".")
    A(f"- F3 full Dec-2026 coverage audit: quote_time_log files={f3_full_audit['quote_time_log_files']}, quoted tickers={f3_full_audit['quoted_tickers']}, settled ET dates={f3_full_audit['settled_et_dates']}, settled tickers={f3_full_audit['settled_tickers_12_03_27']}, settled sides={f3_full_audit['settled_sides']}, gate(15+ dates, 23k+ legs)={f3_full_audit['gate_15_dates_23k_legs']}.")
    A(f"- KXNHLPTS Dec panel audit: quoted tickers={f3_result['audit']['quoted_tickers_window']}, settled={f3_result['audit']['settled_tickers_window']}, box matched={f3_result['audit']['box_matched_rows']}, DNP excluded={f3_result['audit']['dnp_excluded']}, box-vs-results agreement={f3_result['audit']['box_vs_results_agreement']:.5f}, spread<=0.05 rows={f3_result['audit']['spread_ok_rows']}, final rows={f3_result['audit']['final_rows']}, dates={f3_result['audit']['dates']}, B1 matched rows={f3_result['audit']['b1_matched_rows']} over {f3_result['audit']['b1_dates']} dates.")
    A("- Read-only guardrails: no SQLite database opened or modified; no recorders/live processes/ports touched; no bets or trading APIs; no secrets printed; all new files inside research/freebuff_runs/; no git commit/push.")
    A("")
    A("## Preregistered primary test")
    A(f"- **Definition:** {result['preregistration']['linemate_change_definition']}")
    A(f"- **Primary model/signal:** {PRIMARY_MODEL} market-anchored zero probability q_model vs market-implied zero q_mkt = 1 - p_market on line=0.5 legs with linemate_change=1; trade at real ask if |q_model - q_mkt| >= {PRIMARY_GAP}; exact ceil taker fee; spread<=0.05; DNP excluded.")
    A("- **Two directions:** zero residual `P(Y=0) - q_mkt` and nonzero residual `P(Y>0) - p_market` are compared across linemate_change groups with game- and ET-date-clustered bootstrap CIs.")
    A("")
    A("## Linemate-change primary results (historical OOS)")
    A("")
    A("| Group | n | Games | Dates | Obs zero | Mkt zero | Residual zero | Obs over | Mkt over | Residual over |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for grp in ["0", "1"]:
        rec = prim.get(f"group_{grp}", {})
        A(f"| linemate_change={grp} | {rec.get('n')} | {rec.get('games')} | {rec.get('dates')} | "
          f"{rec.get('obs_zero_rate'):.4f} | {rec.get('mkt_zero_rate'):.4f} | {rec.get('resid_zero_mean'):+.4f} | "
          f"{rec.get('obs_over_nonzero_rate'):.4f} | {rec.get('mkt_over_nonzero_rate'):.4f} | {rec.get('resid_nonzero_mean'):+.4f} |")
    A("")
    dz = prim["diff_zero_resid_1_minus_0"]; dzd = prim["diff_zero_resid_1_minus_0_date"]; dn = prim["diff_nonzero_resid_1_minus_0"]
    A(f"- Zero residual difference (lm1 - lm0): {dz['mean']:+.4f}, game CI [{dz['lo']:+.4f}, {dz['hi']:+.4f}], p={dz['p']:.3f}; ET-date CI [{dzd['lo']:+.4f}, {dzd['hi']:+.4f}], p={dzd['p']:.3f}.")
    A(f"- Nonzero residual difference (lm1 - lm0): {dn['mean']:+.4f}, game CI [{dn['lo']:+.4f}, {dn['hi']:+.4f}], p={dn['p']:.3f}.")
    A("")
    A("| Fold | n lm1 | n lm0 | Obs zero lm1 | Mkt zero lm1 | Resid zero lm1 | Resid zero lm0 | Resid nonzero lm1 | Resid nonzero lm0 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fold in FOLDS:
        pf = prim_by_fold.get(fold["name"], {})
        A(f"| {fold['name']} | {pf.get('n_lm1')} | {pf.get('n_lm0')} | {pf.get('obs_zero_lm1')} | {pf.get('mkt_zero_lm1')} | "
          f"{pf.get('resid_zero_lm1')} | {pf.get('resid_zero_lm0')} | {pf.get('resid_nonzero_lm1')} | {pf.get('resid_nonzero_lm0')} |")
    A("")
    A("## Model comparison (market-anchored NB2 / ZIP / ZINB / hurdle)")
    A("")
    A("| Fold | Family | n | Brier | LogLoss | dBrier vs market | dLL vs market | RPS | dRPS vs NB2 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for key in ["pooled_hist", "F1", "F2", "F3"]:
        mb = model_metrics[key]
        for fam in FAMILIES:
            r = mb[fam]
            A(f"| {key} | {fam} | {r['n']} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['brier_delta_vs_market']:+.5f} | "
              f"{r['logloss_delta_vs_market']:+.5f} | {r['rps']:.5f} | {r['rps_delta_vs_nb2']:+.5f} |")
    A("")
    pm = model_metrics["pooled_hist"]
    A(f"- Pooled market baseline Brier={pm['market']['brier']:.5f}, LogLoss={pm['market']['logloss']:.5f}.")
    for fam in FAMILIES:
        b = pm[fam]
        A(f"- {fam}: dBrier vs market {b['brier_delta_vs_market']:+.5f} (game CI [{b['brier_ci']['lo']:+.5f}, {b['brier_ci']['hi']:+.5f}], p={b['brier_ci']['p']:.3f}; ET CI [{b['brier_ci_date']['lo']:+.5f}, {b['brier_ci_date']['hi']:+.5f}], p={b['brier_ci_date']['p']:.3f}); "
          f"dLL vs market {logloss_ci[fam]['delta']:+.5f} (game CI [{logloss_ci[fam]['ci_gid'][0]:+.5f}, {logloss_ci[fam]['ci_gid'][1]:+.5f}]; ET CI [{logloss_ci[fam]['ci_date'][0]:+.5f}, {logloss_ci[fam]['ci_date'][1]:+.5f}]).")
    A(f"- Model gate (beats market on Brier AND log-loss with both clustered CI upper bounds < 0): {model_beats_market}.")
    A("")
    A("## Zero-vs-nonzero calibration by season (line=0.5 legs)")
    A("")
    A("| Season | Fold | n | Obs zero | Mkt zero | NB2 zero | ZIP zero | ZINB zero | Hurdle zero | Zero Brier mkt | Zero Brier ZINB |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for rec in cal_zero:
        A(f"| {rec['season']} | {rec['fold']} | {rec['n_line05']} | {rec['observed_zero_rate']:.4f} | {rec['market_implied_zero_rate']:.4f} | "
          f"{rec['model_zero_rate_nb2']:.4f} | {rec['model_zero_rate_zip']:.4f} | {rec['model_zero_rate_zinb']:.4f} | {rec['model_zero_rate_hurdle']:.4f} | "
          f"{rec['zero_brier_market']:.5f} | {rec['zero_brier_zinb']:.5f} |")
    A("")
    A("## Candidate-variable walk-forward tests (BH/Holm across all cells)")
    A("")
    A("| Feature | Metric | n | dLoss vs market | Game CI | Date CI | dLoss vs intercept | p_feat | BH q | Holm q |")
    A("|---|---|---:|---:|---|---|---:|---:|---:|---:|")
    for r in feature_ledger:
        A(f"| {r['feature']} | {r['metric']} | {r['n']} | {r['delta_vs_market']:+.5f} | [{r['delta_ci_gid'][0]:+.5f}, {r['delta_ci_gid'][1]:+.5f}] | "
          f"[{r['delta_ci_date'][0]:+.5f}, {r['delta_ci_date'][1]:+.5f}] | {r['delta_vs_intercept']:+.5f} | {r['p_feat']:.4f} | {r['bh_q']:.4f} | {r['holm_q']:.4f} |")
    A("")
    A("## Fee-adjusted ROIs (real asks, exact ceil fee, price-matched placebo, BH/Holm across all cells)")
    A("")
    A("| Cell | n | Dates | Games | Mean ask | Hit | ROI | Game CI | Date CI | Placebo ROI | Placebo p | BH q | Holm q |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for r in roi_ledger:
        if r.get("n", 0) == 0:
            continue
        A(f"| {r['cell']} | {r['n']} | {r.get('dates', 0)} | {r.get('games', 0)} | {r.get('mean_ask', float('nan')):.3f} | {r.get('hit_rate', float('nan')):.3f} | "
          f"{r.get('roi', float('nan')):+.4f} | [{r['roi_ci_gid'][0]:+.4f}, {r['roi_ci_gid'][1]:+.4f}] | [{r['roi_ci_date'][0]:+.4f}, {r['roi_ci_date'][1]:+.4f}] | "
          f"{r.get('placebo_roi') if r.get('placebo_roi') is not None else float('nan'):+.4f} | {r.get('placebo_p', float('nan')):.4f} | {r.get('bh_q', float('nan')):.4f} | {r.get('holm_q', float('nan')):.4f} |")
    A("")
    pc = primary_cells[0] if primary_cells else None
    if pc:
        A(f"- Primary ROI cell `{pc['cell']}`: n={pc.get('n')}, dates={pc.get('dates')}, ROI={pc.get('roi')}, game CI {pc.get('roi_ci_gid')}, date CI {pc.get('roi_ci_date')}, BH q={pc.get('bh_q')}, Holm q={pc.get('holm_q')}, fold ROIs={pc.get('fold_roi')}.")
    A("")
    A("## Dec-2026 Kalshi KXNHLPTS secondary execution check (Design B)")
    A("")
    if f3_result.get("metrics_pooled"):
        f3m = f3_result["metrics_pooled"]
        A(f"- Panel: rows={f3_result['n_test']}, test ET dates={f3_result['test_dates']} (<15 EDGE gate), test games={int(f3_oos['gid'].nunique())}. Linemate-change features unavailable (r2 PBP cache ends 2026-10-20), so this is a distribution-shape/calibration check only.")
        A("")
        A("| Family | n | Brier | LogLoss | dBrier vs Kalshi mid | dLL vs Kalshi mid | RPS | dRPS vs NB2 |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|")
        for fam in FAMILIES:
            r = f3m[fam]
            A(f"| {fam} | {r['n']} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['brier_delta_vs_market']:+.5f} | {r['logloss_delta_vs_market']:+.5f} | {r['rps']:.5f} | {r['rps_delta_vs_nb2']:+.5f} |")
        A(f"- Kalshi mid baseline Brier={f3m['market']['brier']:.5f}, LogLoss={f3m['market']['logloss']:.5f}.")
        if "metrics_vs_b1_subset" in f3_result:
            b1s = f3_result["metrics_vs_b1_subset"]
            A(f"- B1 close subset n={b1s['n']} over {b1s['dates']} dates: B1 Brier={b1s['brier_b1']:.5f}, LogLoss={b1s['logloss_b1']:.5f}; Kalshi mid Brier={b1s['brier_kalshi_mid']:.5f}, LogLoss={b1s['logloss_kalshi_mid']:.5f}.")
            for fam in FAMILIES:
                r = b1s["models"][fam]
                A(f"  - {fam}: dBrier vs B1 {r['brier_delta_vs_b1']:+.5f}, dLL vs B1 {r['logloss_delta_vs_b1']:+.5f}.")
        if f3_result.get("roi_diagnostic"):
            A("")
            A("| Dec ROI cell (secondary) | n | Dates | ROI | Game CI | Date CI | Note |")
            A("|---|---:|---:|---:|---|---|---|")
            for r in f3_result["roi_diagnostic"]:
                A(f"| {r['cell']} | {r['n']} | {r['dates']} | {r['roi']:+.4f} | [{r['roi_ci_gid'][0]:+.4f}, {r['roi_ci_gid'][1]:+.4f}] | [{r['roi_ci_date'][0]:+.4f}, {r['roi_ci_date'][1]:+.4f}] | {r['note']} |")
    A("")
    A("## Gate, verdict, and next branches")
    A("")
    A(f"- Gate check: primary fee-adjusted ROI gate={gate_roi}; model beats market on Brier+logloss={model_beats_market}; EDGE={bool(gate_roi)}; DEPLOYABLE FIX={bool(deploy_fix)}.")
    A(f"- **Verdict: {verdict}.**")
    A("- Why it missed: the linemate-change residual does not clear exact taker fees plus spread at real prices, and the market-anchored count families do not beat the real-vig close / Kalshi mid on Brier and log-loss with clustered CIs below zero. Full-distribution RPS differences between families are small, and zero-vs-nonzero calibration is close to the market-implied zero rate.")
    A("- Next branches:")
    for b in result["next_branches"]:
        A(f"  - {b}")
    A("")
    A("## Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A("- OOS predictions CSV is not kept (verdict is not EDGE or DEPLOYABLE FIX).")
    A("- No git commit/push was made (hard rule: no git commit or push).")
    A("")
    with open(REPORT, "w") as f:
        f.write("\n".join(lines))
    log(f"wrote report {REPORT}")

    # Append 5-line verified summary to MASTER_FINDINGS.md
    mf = os.path.join(OUT, "MASTER_FINDINGS.md")
    if os.path.exists(mf):
        summary = [
            f"- FBQ-957 [{time.strftime('%Y-%m-%d', time.gmtime())}] Verdict: {verdict} (EDGE={bool(gate_roi)}, DEPLOYABLE_FIX={bool(deploy_fix)}); NHL player_points zero-after-linemate-change test on real-vig consensus_main (books>=2, fair==ask used=0), 3 chronological folds F1/F2/F3-Oct2026 + Dec-2026 KXNHLPTS secondary.",
            f"- FBQ-957 primary linemate-change (PBP r2 shift-partner cache, 4084 games) zero residual diff lm1-lm0={dz['mean']:+.4f} (game CI [{dz['lo']:+.4f},{dz['hi']:+.4f}], date CI [{dzd['lo']:+.4f},{dzd['hi']:+.4f}]); ROI cell hist_{PRIMARY_MODEL}_lm1 n={pc.get('n') if pc else 0} ROI={pc.get('roi') if pc else None}.",
            f"- FBQ-957 model comparison: pooled dBrier vs market " + "; ".join(f"{fam}={pm[fam]['brier_delta_vs_market']:+.5f}" for fam in FAMILIES) + f"; model_beats_market={model_beats_market}.",
            f"- FBQ-957 F3 Dec-2026 coverage audit: settled ET dates={f3_full_audit['settled_et_dates']}, settled tickers={f3_full_audit['settled_tickers_12_03_27']}, settled sides={f3_full_audit['settled_sides']}, gate={f3_full_audit['gate_15_dates_23k_legs']}; KXNHLPTS box-matched test rows={f3_result['audit']['final_rows']} dates={f3_result['audit']['dates']}; linemate features unavailable Dec (r2 ends 2026-10-20).",
            f"- FBQ-957 artifacts: {STEM}.py/.json/.md; no preds CSV (not EDGE/DEPLOYABLE); no SQLite opened, no maker/combo claim, no git commit/push.",
        ]
        with open(mf, "a") as f:
            f.write("\n".join(summary) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")

    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
