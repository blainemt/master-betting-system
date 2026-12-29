"""FBQ-183: Season-phase calibration drift across early, mid and late season.

PREREGISTRATION (fixed before any test-season score is computed; sha256 written to
the output JSON):
  Hypothesis: the mapping from a fair/model probability to the binary outcome
  drifts across the season (early-season uncertainty, late-season rest/fatigue),
  so phase-specific recalibration improves OOS proper scores over a single
  global calibrator.

  Raw signal: `fair` (the per-side fair probability supplied with each leg).
  p_market: `ask` (the side price; executable Kalshi ask only on the 2026-27
  forward panel, historical prices are translated main fair / consensus / book
  contract proxies and can never earn EDGE).
  Outcome: `hit` in {0,1}.

  Phase definition (calendar-based, fixed from TRAINING seasons only):
    For each sport, use the EARLIEST training season available
    (NBA/NFL/NHL 2023-24, NCAAB 2024-25 because NCAAB has no 2023-24 rows):
      anchor = first game date month/day of that season
      span   = (last date - first date) days
      cut1 = span/3, cut2 = 2*span/3
    day_of_season = days from the sport anchor (Jan dates use year-1).
    phase = early if day < cut1, mid if day < cut2, else late.
    These thresholds are calendar-only and fixed before any test fold is scored.

  Folds (strict season walk-forward, zero gid overlap, strict chronology):
    F1: train 2023-24              -> test 2024-25  (NBA, NFL, NHL; NCAAB absent
        from 2023-24 so it starts at F2)
    F2: train 2023-24 + 2024-25    -> test 2025-26  (NBA, NCAAB, NFL, NHL)
    F3: train 2023-24..2025-26     -> test 2026-27 YTD forward-legs panel
        (NBA/NCAAB/NHL real Kalshi asks; NFL has no 2026-27 forward rows)
    Pooled primary = F1 test rows + F2 test rows (fold-specific calibrators).
    Dec 1-16 2026 real-ask subset of F3 is a secondary zero-refit sanity check.
    Rows dated 2026-11-28 or 2026-11-29 are excluded from fitting and scoring.

  Panel / unit: every valid leg row (sport, season, date, gid, side, line) in
  fs_parlay_legs.parquet + fs_parlay_forward_legs.parquet. Baseline and every
  challenger fit on IDENTICAL train rows and predict IDENTICAL test rows.

  Calibrator: logistic recalibration on x = logit(clip(fair, 1e-4, 1-1e-4)),
  Newton/IRLS with tiny L2 (1e-6, intercept unpenalised). Hyperparameters fixed.
  Variants:
    base           single global logistic calibrator (HEADLINE BASELINE)
    v_phase        separate logistic calibrator per phase (HEADLINE CHALLENGER)
    v_phase_shift  separate intercept per phase, shared slope
    v_sport_base   separate logistic calibrator per sport
    v_sport_phase  separate logistic calibrator per (sport, phase)
    Fallback when a sport or (sport, phase) is absent from train: sport global
    if present else the pooled base calibrator.
  Secondary panel (robustness only): fs_nba_base main-line props expanded to
  over/under sides with `fair` = nv_over / 1-nv_over, p_market = best_po /
  best_pu (sportsbook proxies), F1/F2, same base vs v_phase comparison.

  Metrics: paired (challenger - baseline) dBrier and dLogLoss on identical rows;
  negative is better. 95% CIs from game-clustered (sport::gid) AND date-clustered
  (sport::date) bootstrap, B=1000, fixed seed. One-sided p = P(boot diff >= 0).
  BH and Holm over EVERY test (paired differences, per-phase/per-sport breakdowns,
  frozen-evaluator ROI tests, secondary panel tests). Kalshi taker fee
  ceil(7*a*(1-a))/100 per $1-face contract; ROI = sum(y-a-fee)/sum(a+fee).

  DEPLOYABLE FIX gate: challenger improves Brier AND log-loss vs baseline in EVERY
    walk-forward fold (F1, F2, F3) AND pooled, both game- and date-clustered 95%
    CI upper bounds < 0, and BH q <= 0.05.
  EDGE gate: additionally fee-adjusted ROI on EXECUTABLE real Kalshi asks (2026-27
    forward panel) > 0 with 95% CI lower bound > 0, n >= 50, BH q <= 0.05, and
    blind_recompute.py returns PROMOTE_OK.
  Otherwise NO EDGE; INCONCLUSIVE if sample is too small (report n).
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import gc
import hashlib
import json
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
BASE_DIR = HERE
LEGS = HERE / "fs_parlay_legs.parquet"
FWD = HERE / "fs_parlay_forward_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
WORK = HERE / "fbq183_work"
EVAL_DIR = HERE / "fbq183_eval"
WORK.mkdir(exist_ok=True)
EVAL_DIR.mkdir(exist_ok=True)

STUDY = "FBQ-183"
SEED = 20261221
B = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
VARIANTS = ["base", "v_phase", "v_phase_shift", "v_sport_base", "v_sport_phase"]
HEADLINE = "v_phase"
BASELINE = "base"
PHASES = ["early", "mid", "late"]
FOLDS = [
    ("F1", ["2023-24"], "2024-25", "hist"),
    ("F2", ["2023-24", "2024-25"], "2025-26", "hist"),
    ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27", "fwd"),
]
SCRIPT_SHA = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
START = time.time()
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(f"[{time.time()-START:7.1f}s] {s}")
    print(s, flush=True)


def json_clean(o):
    if isinstance(o, dict):
        return {k: json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def save_json(obj, path):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(json_clean(obj), indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def kalshi_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else np.clip(float(v), 0.0, 1.0)
                    for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0.0, 1.0)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0.0, 1.0)
    return h, q


def boot_mean_diff(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, float)
    point = float(np.mean(vals)) if len(vals) else None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": point, "ci95": [None, None], "p_le0": None, "p_ge0": None,
                "n": int(len(vals)), "clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / den
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": point, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0) + 1) / (Bn + 1)),
            "p_ge0": float((np.sum(draws >= 0) + 1) / (Bn + 1)),
            "n": int(len(vals)), "clusters": int(C)}


def boot_ratio(num, den, clusters, seed, Bn=B):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(num) == 0:
        return {"estimate": point, "ci95": [None, None], "p_le0": None, "clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    draws = (counts @ sn) / np.maximum(counts @ sd, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": point, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0) + 1) / (Bn + 1)), "clusters": int(C)}


# ---------------------------------------------------------------------------
# Calibration fits (Newton / IRLS logistic regression)
# ---------------------------------------------------------------------------
def fit_logistic(X, y, l2=1e-6):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, p = X.shape
    Xd = np.concatenate([np.ones((n, 1)), X], axis=1)
    beta = np.zeros(p + 1)
    m = float(np.clip(y.mean(), 1e-6, 1 - 1e-6))
    beta[0] = np.log(m / (1 - m))
    pen = np.concatenate([[0.0], np.ones(p)])
    for _ in range(60):
        eta = nll = Xd @ beta
        mu = expit(eta)
        w = np.maximum(mu * (1 - mu), 1e-9)
        g = Xd.T @ (mu - y) + l2 * pen * beta
        H = (Xd * w[:, None]).T @ Xd + l2 * np.diag(pen) + 1e-9 * np.eye(p + 1)
        step = np.linalg.solve(H, g)
        beta -= step
        if float(np.max(np.abs(step))) < 1e-9:
            break
    return beta


def predict_logistic(beta, X):
    X = np.asarray(X, float)
    Xd = np.concatenate([np.ones((len(X), 1)), X], axis=1)
    return expit(Xd @ beta)


def design_phase_shift(df):
    p = df.phase.to_numpy(int)
    return np.column_stack([df.x.to_numpy(float),
                            (p == 1).astype(float),
                            (p == 2).astype(float)])


def fit_predict_variant(train, test, variant):
    """Fit on train (columns: x, phase, sport, outcome) and predict test."""
    xtr = train[["x"]].to_numpy(float)
    xte = test[["x"]].to_numpy(float)
    ytr = train.outcome.to_numpy(float)
    if variant == "base":
        beta = fit_logistic(xtr, ytr)
        return predict_logistic(beta, xte)
    if variant == "v_phase_shift":
        Xtr = design_phase_shift(train)
        Xte = design_phase_shift(test)
        beta = fit_logistic(Xtr, ytr)
        return predict_logistic(beta, Xte)
    if variant == "v_sport_base":
        return _fit_grouped(train, test, "sport")
    if variant == "v_sport_phase":
        tr = train.assign(_grp=train.sport.astype(str) + "|" + train.phase.astype(str))
        te = test.assign(_grp=test.sport.astype(str) + "|" + test.phase.astype(str))
        return _fit_grouped_generic(tr, te, "_grp")
    if variant == "v_phase":
        return _fit_grouped(train, test, "phase")
    raise ValueError(variant)


def _fit_grouped(train, test, col):
    return _fit_grouped_generic(train, test, col)


def _fit_grouped_generic(train, test, col):
    """Fit per-group calibrator; fall back to sport-global then pooled base."""
    base_beta = fit_logistic(train[["x"]].to_numpy(float), train.outcome.to_numpy(float))
    sport_beta = {}
    for sp, g in train.groupby("sport", sort=False):
        if len(g) >= 30 and g.outcome.nunique() == 2:
            sport_beta[sp] = fit_logistic(g[["x"]].to_numpy(float), g.outcome.to_numpy(float))
    grp_beta = {}
    for key, g in train.groupby(col, sort=False):
        if len(g) >= 30 and g.outcome.nunique() == 2:
            grp_beta[key] = fit_logistic(g[["x"]].to_numpy(float), g.outcome.to_numpy(float))
    out = np.empty(len(test), dtype=float)
    xte = test[["x"]].to_numpy(float)
    keys = test[col].to_numpy()
    sports = test.sport.to_numpy()
    # default: pooled base
    out[:] = predict_logistic(base_beta, xte)
    # sport-level fallback
    for sp, beta in sport_beta.items():
        m = sports == sp
        if m.any():
            out[m] = predict_logistic(beta, xte[m])
    # group level
    for key, beta in grp_beta.items():
        m = keys == key
        if m.any():
            out[m] = predict_logistic(beta, xte[m])
    return out


# ---------------------------------------------------------------------------
# Data loading and phase assignment
# ---------------------------------------------------------------------------
def assign_phase(df, phase_params):
    """Calendar day-of-season phase using fixed per-sport anchor and cutoffs."""
    day = np.zeros(len(df), dtype=float)
    phase = np.zeros(len(df), dtype=np.int8)
    dates = pd.to_datetime(df.date)
    for sp, pp in phase_params.items():
        m = (df.sport.values == sp)
        if not m.any():
            continue
        d = dates[m]
        am, ad = pp["anchor_month"], pp["anchor_day"]
        season_year = np.where((d.dt.month.values > am) |
                               ((d.dt.month.values == am) & (d.dt.day.values >= ad)),
                               d.dt.year.values, d.dt.year.values - 1)
        anchor = pd.to_datetime(pd.DataFrame({"year": season_year, "month": am, "day": ad}))
        dos = (d.reset_index(drop=True) - anchor.reset_index(drop=True)).dt.days.to_numpy(float)
        day[m] = dos
        ph = np.where(dos < pp["cut1"], 0, np.where(dos < pp["cut2"], 1, 2)).astype(np.int8)
        phase[m] = ph
    return day, phase


def compute_phase_params(hist):
    """Fix anchors/cutoffs from the earliest training season per sport only."""
    params = {}
    for sp, g in hist.groupby("sport"):
        seasons = sorted(g.season.unique())
        s0 = seasons[0]
        dates = pd.to_datetime(g.loc[g.season == s0, "date"])
        first, last = dates.min(), dates.max()
        span = float((last - first).days)
        params[sp] = {
            "earliest_season": s0, "first_date": str(first.date()), "last_date": str(last.date()),
            "anchor_month": int(first.month), "anchor_day": int(first.day),
            "span_days": span, "cut1": span / 3.0, "cut2": 2.0 * span / 3.0,
            "n_rows_earliest": int(len(dates)),
        }
    return params


def load_panel():
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"]
    hist = pd.read_parquet(LEGS, columns=cols)
    fwd = pd.read_parquet(FWD)
    fwd_cols = ["sport", "season", "raw_season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"]
    fwd = fwd[[c for c in fwd_cols if c in fwd.columns]].copy()
    fwd["season"] = fwd["raw_season"].astype(str)
    fwd["panel"] = "fwd"
    hist["panel"] = "hist"
    hist = hist[cols + ["panel"]]
    fwd = fwd[cols + ["panel"]]
    full = pd.concat([hist, fwd], ignore_index=True)
    n_raw = len(full)
    full["date"] = full["date"].astype(str).str.slice(0, 10)
    for c in ["ask", "fair", "hit"]:
        full[c] = pd.to_numeric(full[c], errors="coerce")
    valid = (full.hit.isin([0, 1]) & full.ask.between(0.001, 0.999) &
             full.fair.between(0.001, 0.999) & full.date.notna() &
             ~full.date.isin(BAD_DATES) & full.gid.notna())
    d = full[valid].copy()
    d["sport"] = d.sport.astype(str)
    d["season"] = d.season.astype(str)
    d["gid"] = d.sport.astype(str) + "::" + d.gid.astype(str)
    d["outcome"] = d.hit.astype(np.int8)
    d["x"] = logit(np.clip(d.fair.to_numpy(float), 1e-4, 1 - 1e-4))
    audit = {
        "rows_raw": int(n_raw),
        "rows_valid": int(len(d)),
        "rows_dropped": int(n_raw - len(d)),
        "bad_dates_dropped": int(full.date.isin(BAD_DATES).sum()),
        "by_panel": {str(k): int(v) for k, v in d.panel.value_counts().items()},
        "by_sport": {str(k): int(v) for k, v in d.sport.value_counts().items()},
        "by_season": {str(k): int(v) for k, v in d.season.value_counts().sort_index().items()},
        "by_sport_season": {
            f"{sp}|{se}": int(n) for (sp, se), n in
            d.groupby(["sport", "season"]).size().items()},
        "date_range_hist": [str(d.loc[d.panel == "hist", "date"].min()),
                            str(d.loc[d.panel == "hist", "date"].max())],
        "date_range_fwd": [str(d.loc[d.panel == "fwd", "date"].min()),
                           str(d.loc[d.panel == "fwd", "date"].max())],
        "price_note": ("historical ask is translated_main_fair/consensus_main/book_contract "
                       "proxy; only forward-legs ask is an executable Kalshi ask"),
        "fair_note": ("fair supplied per side; NBA consensus_main rows have fair=0.5 by "
                      "construction; recalibrated signal is logit(fair)"),
    }
    return d, audit


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def paired_metrics(df, p_base, p_var, seed):
    y = df.outcome.to_numpy(float)
    pm = np.clip(np.asarray(p_var, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    bm = (pm - y) ** 2
    bb = (pb - y) ** 2
    lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    db, dl = bm - bb, lm - lb
    g = df.gid.astype(str).to_numpy()
    d = (df.sport.astype(str) + "::" + df.date.astype(str)).to_numpy()
    out = {
        "n": int(len(df)),
        "brier_model": float(bm.mean()), "brier_base": float(bb.mean()),
        "dBrier_model_minus_base": float(db.mean()),
        "log_loss_model": float(lm.mean()), "log_loss_base": float(lb.mean()),
        "dLogLoss_model_minus_base": float(dl.mean()),
    }
    for name, vals, off in (("dBrier", db, 0), ("dLogLoss", dl, 10)):
        rg = boot_mean_diff(vals, g, seed + off)
        rd = boot_mean_diff(vals, d, seed + off + 1)
        out[f"{name}_ci95_game"] = rg["ci95"]
        out[f"{name}_ci95_date"] = rd["ci95"]
        out[f"{name}_p_ge0_game"] = rg["p_ge0"]
        out[f"{name}_p_ge0_date"] = rd["p_ge0"]
        out[f"{name}_clusters_game"] = rg["clusters"]
        out[f"{name}_clusters_date"] = rd["clusters"]
    return out, {"dBrier": (db, g, d, seed), "dLogLoss": (dl, g, d, seed + 10)}


def frozen_eval(pred_frame, variant_id, out_json, tag="", log_flag=True):
    tmp = WORK / f"_tmp_{variant_id}_{tag}.csv"
    pred_frame[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(tmp, index=False)
    cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval", "--preds", str(tmp),
           "--study-id", STUDY, "--variant-id", variant_id, "--family", "calibration",
           "--status", "discard", "--stake", "contract", "--bootstrap", str(B),
           "--out", str(out_json)]
    if not log_flag:
        cmd.append("--no-log")
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    if not out_json.exists():
        return {"rc": p.returncode, "error": (p.stderr or p.stdout)[:800]}
    met = json.loads(out_json.read_text())
    return {"rc": p.returncode, "metrics": met.get("metrics", {})}


def run_folds(panel):
    """Fit every variant per fold, collect test frames and per-variant predictions."""
    preds = {}   # variant -> fold_id -> np.array
    test_frames = {}
    fold_audit = {}
    for fi, (fid, train_seasons, test_season, src) in enumerate(FOLDS):
        tr_mask = (panel.panel == "hist") & panel.season.isin(train_seasons)
        te_mask = (panel.panel == src) & (panel.season == test_season)
        train = panel[tr_mask].copy()
        test = panel[te_mask].copy()
        # Keep only sports present in both train and test (NCAAB absent in F1 train)
        common = sorted(set(train.sport.unique()) & set(test.sport.unique()))
        train = train[train.sport.isin(common)].copy()
        test = test[test.sport.isin(common)].copy()
        overlap_gid = set(train.gid.unique()) & set(test.gid.unique())
        train_max = str(train.date.max())
        test_min = str(test.date.min())
        if overlap_gid:
            raise RuntimeError(f"{fid}: gid overlap {len(overlap_gid)}")
        if not (train_max < test_min):
            raise RuntimeError(f"{fid}: chronology violated {train_max} >= {test_min}")
        fold_audit[fid] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "source": "forward_legs_2026-27" if src == "fwd" else "parlay_legs_hist",
            "sports": common, "n_train": int(len(train)), "n_test": int(len(test)),
            "train_max_date": train_max, "test_min_date": test_min,
            "gid_overlap": int(len(overlap_gid)),
            "train_phase_counts": {PHASES[k]: int(v) for k, v in
                                   train.phase.value_counts().sort_index().items()},
            "test_phase_counts": {PHASES[k]: int(v) for k, v in
                                  test.phase.value_counts().sort_index().items()},
            "train_sport_counts": {str(k): int(v) for k, v in train.sport.value_counts().items()},
            "test_sport_counts": {str(k): int(v) for k, v in test.sport.value_counts().items()},
        }
        log(f"{fid}: train={len(train)} test={len(test)} sports={common} "
            f"{train_max} < {test_min} gid_overlap=0")
        test_frames[fid] = test.reset_index(drop=True)
        for v in VARIANTS:
            pv = fit_predict_variant(train, test, v)
            preds.setdefault(v, {})[fid] = pv
        gc.collect()
    return test_frames, preds, fold_audit


def compute_results(test_frames, preds, fold_audit):
    """Paired metrics for every fold, pooled slices, phase and sport breakdowns."""
    tests = []  # {id, p, estimate, family}
    slices = {}

    def add_paired(slice_name, frame, p_base, p_var, variant, seed, family="paired", record=True):
        met, raw = paired_metrics(frame, p_base, p_var, seed)
        slices.setdefault(slice_name, {})[variant] = met
        if record:
            for metric_name in ("dBrier", "dLogLoss"):
                for cl in ("game", "date"):
                    tests.append({
                        "id": f"{family}|{slice_name}|{variant}|{metric_name}|{cl}",
                        "p": met[f"{metric_name}_p_ge0_{cl}"],
                        "estimate": met[f"{metric_name}_model_minus_base"],
                        "family": family, "slice": slice_name, "variant": variant,
                        "metric": metric_name, "cluster": cl,
                    })
        return met, raw

    # Per fold
    for fi, (fid, _, _, _) in enumerate(FOLDS):
        fr = test_frames[fid]
        for v in VARIANTS:
            if v == BASELINE:
                continue
            add_paired(fid, fr, preds[BASELINE][fid], preds[v][fid], v, SEED + 1000 * (fi + 1))

    # Pooled primary (F1+F2) and pooled all (F1+F2+F3), using fold-specific preds
    for pname, fids in (("pooled_primary", ["F1", "F2"]), ("pooled_all", ["F1", "F2", "F3"])):
        fr = pd.concat([test_frames[f] for f in fids], ignore_index=True)
        for v in VARIANTS:
            if v == BASELINE:
                continue
            pv = np.concatenate([preds[v][f] for f in fids])
            pb = np.concatenate([preds[BASELINE][f] for f in fids])
            add_paired(pname, fr, pb, pv, v, SEED + 5000 + (1 if pname == "pooled_all" else 0) * 77)
        # Phase breakdown on pooled_all for headline vs base (and pooled_primary)
        if pname == "pooled_primary":
            pb = np.concatenate([preds[BASELINE][f] for f in fids])
            ph_v = np.concatenate([preds[HEADLINE][f] for f in fids])
            for k, ph in enumerate(PHASES):
                m = (fr.phase.values == k)
                sub = fr[m].reset_index(drop=True)
                add_paired(f"pooled_primary|phase={ph}", sub, pb[m], ph_v[m], HEADLINE,
                           SEED + 6000 + k * 13, family="phase_breakdown")
            # Per-sport breakdown on pooled_primary for headline vs base
            for sp in sorted(fr.sport.unique()):
                m = (fr.sport.values == sp)
                sub = fr[m].reset_index(drop=True)
                add_paired(f"pooled_primary|sport={sp}", sub, pb[m], ph_v[m], HEADLINE,
                           SEED + 7000 + abs(hash(sp)) % 100, family="sport_breakdown")
    return slices, tests


def run_nba_base_secondary(phase_params):
    """Secondary robustness panel: NBA main-line props expanded to over/under sides."""
    cols = ["date_et", "season", "gid", "stat", "nv_over", "best_po", "best_pu", "over"]
    d = pd.read_parquet(NBA_BASE, columns=cols)
    d["date"] = d.date_et.astype(str).str.slice(0, 10)
    d["sport"] = "NBA"
    d["season"] = d.season.astype(str)
    yes = d.copy()
    yes["outcome"] = yes.over.astype(int)
    yes["fair"] = yes.nv_over.astype(float)
    yes["ask"] = yes.best_po.astype(float)
    no = d.copy()
    no["outcome"] = (1 - no.over).astype(int)
    no["fair"] = 1.0 - no.nv_over.astype(float)
    no["ask"] = no.best_pu.astype(float)
    r = pd.concat([yes, no], ignore_index=True)
    r = r[r.outcome.isin([0, 1]) & r.ask.between(0.001, 0.999) & r.fair.between(0.001, 0.999)]
    r = r[~r.date.isin(BAD_DATES)].copy()
    r["gid"] = "NBA::" + r.gid.astype(str)
    r["x"] = logit(np.clip(r.fair.to_numpy(float), 1e-4, 1 - 1e-4))
    _, ph = assign_phase(r, phase_params)
    r["phase"] = ph
    r = r[r.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
    out = {}
    tests = []
    for fi, (fid, train_seasons, test_season) in enumerate([
            ("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]):
        train = r[r.season.isin(train_seasons)].copy()
        test = r[r.season == test_season].copy()
        overlap = set(train.gid.unique()) & set(test.gid.unique())
        pb = fit_predict_variant(train, test, "base")
        pv = fit_predict_variant(train, test, "v_phase")
        met, raw = paired_metrics(test, pb, pv, SEED + 9000 + fi * 31)
        met["n_train"] = int(len(train))
        met["gid_overlap"] = int(len(overlap))
        out[fid] = met
        for metric_name in ("dBrier", "dLogLoss"):
            for cl in ("game", "date"):
                tests.append({"id": f"nba_base_secondary|{fid}|m{metric_name}|{cl}",
                              "p": met[f"{metric_name}_p_ge0_{cl}"],
                              "estimate": met[f"{metric_name}_model_minus_base"],
                              "family": "nba_base_secondary", "slice": fid,
                              "variant": "v_phase", "metric": metric_name, "cluster": cl})
    # pooled
    tr = r[r.season.isin(["2023-24", "2024-25"])]
    # fold-specific pooled: F1 on 2024-25 + F2 on 2025-26
    trF1 = r[r.season == "2023-24"]
    teF1 = r[r.season == "2024-25"]
    trF2 = r[r.season.isin(["2023-24", "2024-25"])]
    teF2 = r[r.season == "2025-26"]
    pb1 = fit_predict_variant(trF1, teF1, "base"); pv1 = fit_predict_variant(trF1, teF1, "v_phase")
    pb2 = fit_predict_variant(trF2, teF2, "base"); pv2 = fit_predict_variant(trF2, teF2, "v_phase")
    te = pd.concat([teF1.reset_index(drop=True), teF2.reset_index(drop=True)], ignore_index=True)
    met, raw = paired_metrics(te, np.concatenate([pb1, pb2]), np.concatenate([pv1, pv2]),
                              SEED + 9500)
    out["pooled_primary"] = met
    for metric_name in ("dBrier", "dLogLoss"):
        for cl in ("game", "date"):
            tests.append({"id": f"nba_base_secondary|pooled_primary|m{metric_name}|{cl}",
                          "p": met[f"{metric_name}_p_ge0_{cl}"],
                          "estimate": met[f"{metric_name}_model_minus_base"],
                          "family": "nba_base_secondary", "slice": "pooled_primary",
                          "variant": "v_phase", "metric": metric_name, "cluster": cl})
    return out, tests


def main():
    panel, audit = load_panel()
    log("panel", audit["rows_valid"], "valid rows;", audit["by_sport"])
    phase_params = compute_phase_params(panel[panel.panel == "hist"])
    log("phase params (fixed from earliest training season per sport):", json.dumps(json_clean(phase_params)))
    day, phase = assign_phase(panel, phase_params)
    panel["day_of_season"] = day
    panel["phase"] = phase
    log("phase counts:", panel.phase.value_counts().sort_index().to_dict())

    test_frames, preds, fold_audit = run_folds(panel)
    slices, tests = compute_results(test_frames, preds, fold_audit)

    # Frozen evaluator runs: every variant on pooled primary OOS
    fr_pool = pd.concat([test_frames["F1"], test_frames["F2"]], ignore_index=True)
    eval_summary = {}
    for v in VARIANTS:
        pv = np.concatenate([preds[v]["F1"], preds[v]["F2"]])
        frame = fr_pool[["outcome", "date", "gid"]].copy()
        frame["p_market"] = fr_pool.ask.to_numpy(float)
        frame["p_model"] = pv
        oj = EVAL_DIR / f"fbq183_{v}_pooled_primary.json"
        res = frozen_eval(frame, f"{v}_pooled_primary", oj, tag="pool")
        met = res.get("metrics", {})
        eval_summary[f"pooled_primary|{v}"] = {
            "rc": res.get("rc"), "n": met.get("n"), "brier": met.get("brier"),
            "log_loss": met.get("log_loss"), "ece_10bin": met.get("ece_10bin"),
            "brier_market": met.get("brier_market"), "brier_skill_vs_market": met.get("brier_skill_vs_market"),
            "roi_pre_fee": met.get("roi_pre_fee"), "roi_post_fee": met.get("roi_post_fee"),
            "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
            "date_min": met.get("date_min"), "date_max": met.get("date_max"),
        }
        if met.get("p_value_roi_post_fee_le0") is not None:
            tests.append({"id": f"frozen_eval|pooled_primary|{v}|roi_post_fee",
                          "p": met.get("p_value_roi_post_fee_le0"),
                          "estimate": met.get("roi_post_fee"),
                          "family": "frozen_eval_roi", "slice": "pooled_primary",
                          "variant": v, "metric": "roi_post_fee", "cluster": "gid"})
        log(f"frozen_eval pooled_primary {v}: rc={res.get('rc')} brier={met.get('brier')} "
            f"logloss={met.get('log_loss')} roi_post={met.get('roi_post_fee')}")

    # Frozen evaluator on forward F3 (real asks) for every variant + Dec subset
    fr_fwd = test_frames["F3"]
    fwd_eval = {}
    for v in VARIANTS:
        frame = fr_fwd[["outcome", "date", "gid"]].copy()
        frame["p_market"] = fr_fwd.ask.to_numpy(float)
        frame["p_model"] = preds[v]["F3"]
        oj = EVAL_DIR / f"fbq183_{v}_f3_forward.json"
        res = frozen_eval(frame, f"{v}_f3_forward", oj, tag="fwd")
        met = res.get("metrics", {})
        fwd_eval[v] = {
            "rc": res.get("rc"), "n": met.get("n"), "brier": met.get("brier"),
            "log_loss": met.get("log_loss"), "ece_10bin": met.get("ece_10bin"),
            "roi_pre_fee": met.get("roi_pre_fee"), "roi_post_fee": met.get("roi_post_fee"),
            "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
            "date_min": met.get("date_min"), "date_max": met.get("date_max"),
        }
        if met.get("p_value_roi_post_fee_le0") is not None:
            tests.append({"id": f"frozen_eval|f3_forward|{v}|roi_post_fee",
                          "p": met.get("p_value_roi_post_fee_le0"),
                          "estimate": met.get("roi_post_fee"),
                          "family": "frozen_eval_roi", "slice": "f3_forward",
                          "variant": v, "metric": "roi_post_fee", "cluster": "gid"})

    # Dec 1-16 2026 secondary zero-refit sanity slice (headline + base)
    dec_mask = (fr_fwd.date >= "2026-12-01") & (fr_fwd.date <= "2026-12-16")
    dec_frame = fr_fwd[dec_mask].reset_index(drop=True)
    dec_eval = {}
    for v in [BASELINE, HEADLINE, "v_phase_shift", "v_sport_phase"]:
        frame = dec_frame[["outcome", "date", "gid"]].copy()
        frame["p_market"] = dec_frame.ask.to_numpy(float)
        frame["p_model"] = preds[v]["F3"][dec_mask.to_numpy()]
        oj = EVAL_DIR / f"fbq183_{v}_dec_forward.json"
        res = frozen_eval(frame, f"{v}_dec_forward", oj, tag="dec")
        met = res.get("metrics", {})
        dec_eval[v] = {
            "rc": res.get("rc"), "n": met.get("n"), "brier": met.get("brier"),
            "log_loss": met.get("log_loss"), "roi_pre_fee": met.get("roi_pre_fee"),
            "roi_post_fee": met.get("roi_post_fee"),
            "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
        }
        if met.get("p_value_roi_post_fee_le0") is not None:
            tests.append({"id": f"frozen_eval|dec_forward|{v}|roi_post_fee",
                          "p": met.get("p_value_roi_post_fee_le0"),
                          "estimate": met.get("roi_post_fee"),
                          "family": "frozen_eval_roi", "slice": "dec_forward",
                          "variant": v, "metric": "roi_post_fee", "cluster": "gid"})

    # Preregistered forward value-bet subset for headline: p_model > ask + fee
    fee = kalshi_fee(dec_frame.ask.to_numpy(float))
    pm = preds[HEADLINE]["F3"][dec_mask.to_numpy()]
    sel = pm > (dec_frame.ask.to_numpy(float) + fee)
    value_eval = {"rule": "p_model_headline > ask + kalshi_fee_taker", "n": int(sel.sum())}
    if sel.sum() >= 50:
        frame = dec_frame.loc[sel, ["outcome", "date", "gid"]].copy()
        frame["p_market"] = dec_frame.loc[sel, "ask"].to_numpy(float)
        frame["p_model"] = pm[sel]
        oj = EVAL_DIR / "fbq183_v_phase_dec_value_bet.json"
        res = frozen_eval(frame, "v_phase_dec_value_bet", oj, tag="valbet")
        met = res.get("metrics", {})
        value_eval.update({
            "rc": res.get("rc"), "brier": met.get("brier"), "log_loss": met.get("log_loss"),
            "roi_pre_fee": met.get("roi_pre_fee"), "roi_post_fee": met.get("roi_post_fee"),
            "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
        })
        if met.get("p_value_roi_post_fee_le0") is not None:
            tests.append({"id": "frozen_eval|dec_value_bet|v_phase|roi_post_fee",
                          "p": met.get("p_value_roi_post_fee_le0"),
                          "estimate": met.get("roi_post_fee"),
                          "family": "frozen_eval_roi", "slice": "dec_value_bet",
                          "variant": HEADLINE, "metric": "roi_post_fee", "cluster": "gid"})
    else:
        value_eval["note"] = "n < 50; ROI not tested"

    # Secondary NBA main-line panel
    nba_secondary, nba_tests = run_nba_base_secondary(phase_params)
    tests.extend(nba_tests)

    # Multiplicity over EVERY test
    pvals = [t["p"] for t in tests]
    holm, bh = bh_holm(pvals)
    for t, h, q in zip(tests, holm, bh):
        t["holm_p"] = float(h)
        t["bh_q"] = float(q)
    multiplicity = {
        "n_tests": int(len(tests)),
        "n_brier_logloss_paired_tests": int(sum(1 for t in tests if t["family"] in
                                               ("paired", "phase_breakdown", "sport_breakdown"))),
        "n_roi_tests": int(sum(1 for t in tests if t["family"] == "frozen_eval_roi")),
        "n_secondary_tests": int(sum(1 for t in tests if t["family"] == "nba_base_secondary")),
        "min_bh_q": float(np.min(bh)) if len(bh) else None,
        "min_holm_p": float(np.min(holm)) if len(holm) else None,
        "n_bh_le_005": int(np.sum(bh <= 0.05)),
        "n_holm_le_005": int(np.sum(holm <= 0.05)),
        "tests": tests,
    }
    log(f"multiplicity: {multiplicity['n_tests']} tests, min BH q={multiplicity['min_bh_q']}, "
        f"BH<=0.05: {multiplicity['n_bh_le_005']}")

    # Gate evaluation
    def test_q(slice_name, variant, metric, cl):
        tid = f"paired|{slice_name}|{variant}|{metric}|{cl}"
        for t in tests:
            if t["id"] == tid:
                return t.get("bh_q")
        return None

    gate = {}
    for v in VARIANTS:
        if v == BASELINE:
            continue
        detail = {}
        ok = True
        for slice_name in ["F1", "F2", "F3", "pooled_primary"]:
            met = slices.get(slice_name, {}).get(v)
            if met is None:
                ok = False
                continue
            good = True
            for metric in ["dBrier", "dLogLoss"]:
                cg = met.get(f"{metric}_ci95_game")
                cd = met.get(f"{metric}_ci95_date")
                qg = test_q(slice_name, v, metric, "game")
                qd = test_q(slice_name, v, metric, "date")
                good_g = (cg is not None and cg[1] is not None and cg[1] < 0)
                good_d = (cd is not None and cd[1] is not None and cd[1] < 0)
                good_q = True  # checked separately below
                detail[f"{slice_name}|{metric}"] = {
                    "diff": met.get(f"{metric}_model_minus_base"),
                    "ci_game": cg, "ci_date": cd,
                    "upper_game_lt0": bool(good_g), "upper_date_lt0": bool(good_d),
                    "bh_q_game": qg, "bh_q_date": qd,
                }
                if not (good_g and good_d):
                    good = False
            # BH q <= 0.05 for both metrics and both clusters at this slice
            qs = [test_q(slice_name, v, m, c) for m in ("dBrier", "dLogLoss")
                  for c in ("game", "date")]
            q_ok = all(q is not None and q <= 0.05 for q in qs)
            detail[f"{slice_name}|bh_q_ok"] = bool(q_ok)
            ok = ok and good and q_ok
        gate[v] = {"deployable_fix": bool(ok), "detail": detail}
    any_fix = any(g["deployable_fix"] for g in gate.values())

    # Edge: real-ask forward/dec executable ROI for headline (and value-bet subset)
    edge_roi = {
        "headline_f3_forward_all_rows": fwd_eval[HEADLINE],
        "headline_dec_forward_all_rows": dec_eval[HEADLINE],
        "headline_dec_value_bet": value_eval,
        "historical_prices": "proxy/derived, not executable; cannot earn EDGE",
    }
    # forward p/q for headline
    fwd_roi_q = None
    for t in tests:
        if t["id"] == f"frozen_eval|f3_forward|{HEADLINE}|roi_post_fee":
            fwd_roi_q = t.get("bh_q")
    dec_roi_q = None
    for t in tests:
        if t["id"] == f"frozen_eval|dec_forward|{HEADLINE}|roi_post_fee":
            dec_roi_q = t.get("bh_q")

    def roi_pass(block):
        if not block or block.get("n", 0) < 50:
            return False
        ci = block.get("roi_post_fee_boot95_cluster")
        roi = block.get("roi_post_fee")
        return bool(roi is not None and roi > 0 and ci is not None and ci[0] is not None and ci[0] > 0)

    # blind_recompute will be run externally after this script; we record placeholder
    # and allow a rerun to pass blind status via env/file.
    blind_path = WORK / "fbq183_blind_recompute.json"
    blind_ok = False
    if blind_path.exists():
        try:
            blind_ok = json.loads(blind_path.read_text()).get("result") == "PROMOTE_OK"
        except Exception:
            blind_ok = False

    edge = bool(any_fix and roi_pass(fwd_eval[HEADLINE]) and fwd_roi_q is not None and
                fwd_roi_q <= 0.05 and blind_ok)

    if audit["rows_valid"] < 1000:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif any_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    res = {
        "study_id": STUDY, "script_sha256": SCRIPT_SHA,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": ("Season-phase calibration drift: phase-specific recalibration "
                       "(early/mid/late defined by fixed calendar day-of-season) improves "
                       "OOS Brier and log-loss vs a single global calibrator across sports."),
        "preregistration": {
            "panel": "fs_parlay_legs.parquet + fs_parlay_forward_legs.parquet",
            "raw_signal": "logit(fair)", "p_market": "ask", "outcome": "hit",
            "phase_params": phase_params,
            "folds": [{"fold": f[0], "train_seasons": f[1], "test_season": f[2],
                       "source": f[3]} for f in FOLDS],
            "bad_dates": sorted(BAD_DATES), "variants": VARIANTS,
            "headline_variant": HEADLINE, "baseline": BASELINE,
            "calibrator": "logistic regression on logit(fair), Newton/IRLS, L2=1e-6",
            "seed": SEED, "bootstrap_draws": B,
            "ci": "game(sport::gid)- and date(sport::date)-clustered 95% bootstrap, B=1000",
            "multiplicity": "BH and Holm over every test including frozen-evaluator ROI and secondary panel",
            "fee_formula": "ceil(7*a*(1-a))/100 per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee)",
            "deployable_gate": "Brier and log-loss improve in F1,F2,F3 and pooled; both clustered CI upper<0; BH q<=0.05",
            "edge_gate": "additionally executable real-ask ROI>0 CI lower>0 n>=50 BH q<=0.05 and blind_recompute PROMOTE_OK",
        },
        "data_audit": audit,
        "fold_audit": fold_audit,
        "slices": slices,
        "frozen_evaluator": {"pooled_primary": eval_summary, "f3_forward": fwd_eval,
                             "dec_forward": dec_eval},
        "forward_value_bet": value_eval,
        "secondary_nba_mainline": nba_secondary,
        "multiplicity": multiplicity,
        "gate": gate,
        "edge_roi": edge_roi,
        "blind_recompute_promote_ok": bool(blind_ok),
        "verdict": verdict,
        "log": LOG,
    }
    out_json = HERE / "fbq183_season_phase_calibration_drift.json"
    save_json(res, out_json)
    log("wrote", out_json)

    # Canonical headline predictions CSV (pooled primary OOS: F1+F2, fold-specific)
    pv = np.concatenate([preds[HEADLINE]["F1"], preds[HEADLINE]["F2"]])
    canon = fr_pool[["outcome", "date", "gid"]].copy()
    canon["p_market"] = fr_pool.ask.to_numpy(float)
    canon["p_model"] = pv
    canon = canon[["outcome", "date", "gid", "p_market", "p_model"]]
    canon_path = HERE / "fbq183_season_phase_calibration_drift_preds.csv"
    canon.to_csv(canon_path, index=False)
    log("wrote", canon_path, len(canon), "rows")
    return res


if __name__ == "__main__":
    main()
