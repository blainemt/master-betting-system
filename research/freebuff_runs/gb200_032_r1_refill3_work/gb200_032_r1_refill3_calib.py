#!/usr/bin/env python3
"""GB200-032-R1 refill pass 3: NFL calibration (H_calibration) NEW families + red-team.

New families (not tested in GB200-032, R1, or refill pass 2):
  N1 hinge/piecewise-linear logit-spline calibration (3-4 knots, ridge logistic)
  N2 probit-link calibration (normal-CDF link, 2-param MLE)
  N3 partial-pooled random-slope group Platt (shared base + ridge group intercept
     and slope deviations; groups mtype2 for A/B, leg_type for C)
  N4 feature-augmented logistic calibration using available context features
     (A/B: lead_h, injury, prot, side, prop flag, mtype one-hot; C: quote minutes
     before start, leg_type; D: abs_spread, snap, position, market)
  N5 Kalshi 85-95 quote-timing and leg-type screens (hit vs ask)
  N6 context screens in the 85-95 band for A/B/D
  RT red-team: split-half/bootstrap of refill2's closest B signal and screen;
     season-holdout replication of D historical fair overconfidence.

Universes (NFL only, never pooled):
  A model:  real_distinct_legs NFL with model_p (disc 478 / 11 ET dates; holdout 18)
  B price:  real_distinct_legs NFL pregame, base=price (disc 901 / 18 dates; holdout 20)
  C ask:    kalshi_legs_85_95 NFL, base=ask (5,910 / 41 dates; no holdout rows)
  D fair:   fs_parlay_legs NFL book_contract real-vig fair only (82,076 / 145 dates;
            synthetic translated_main_fair excluded; no holdout rows)
Schemes: LODO by ET date and WF4 (A/B/C); TB10 + season-holdout (D).
Holdout (placed >= 2026-12-28) never read in --phase discovery; frozen maps applied
once in --phase holdout.
"""
import argparse, json, math, os, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out_r3"))
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-4
SEED = 32
HOLDOUT_START = "2026-12-28"


def find_file(name):
    for p in [HERE / "inputs" / name, HERE / name, HERE.parent / "inputs" / name,
              HERE.parent / "gb200_zero_miss" / "inputs" / name,
              Path("/workspace/master-betting/research/gb200_zero_miss/inputs") / name]:
        if p.exists():
            return p
    raise FileNotFoundError(name)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 0.001, 0.999)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def _nll(p, y):
    q = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def _lr(X, y, C=1.0):
    if len(np.unique(y)) < 2:
        return None
    try:
        m = LogisticRegression(C=C, solver="lbfgs", max_iter=3000).fit(X, y)
        return [float(c) for c in m.coef_[0]], float(m.intercept_[0])
    except Exception:
        return None


# ------------------------------------------------------------------ feature build
def _build_feat_X(df, spec, stats=None):
    """Build design matrix for feature-augmented logistic calibration."""
    z = logit(clip_p(df["p"].values))
    cols = [z]
    newstats = {}
    if spec.get("with_price") and "price" in df:
        cols.append(logit(clip_p(df["price"].values)))
    for f in spec["features"]:
        name, mode = f["name"], f["mode"]
        if mode == "num":
            v = pd.to_numeric(df[f["col"]], errors="coerce").values.astype(float)
            if stats is None:
                med = float(np.nanmedian(v)) if np.isfinite(v).any() else 0.0
                vi = np.where(np.isfinite(v), v, med)
                if f.get("log1p"):
                    vi = np.log1p(np.clip(vi, 0, None))
                mu = float(vi.mean()); sd = float(vi.std()) or 1.0
                st = {"med": med, "mu": mu, "sd": sd}
                newstats[name] = st
            else:
                st = stats[name]
                vi = np.where(np.isfinite(v), v, st["med"])
                if f.get("log1p"):
                    vi = np.log1p(np.clip(vi, 0, None))
                mu, sd = st["mu"], st["sd"]
            cols.append((vi - mu) / sd)
        elif mode == "bin":
            v = df[f["col"]].fillna(False).astype(bool).values.astype(float)
            if f.get("negate"):
                v = 1.0 - v
            cols.append(v)
        elif mode == "cat":
            s = df[f["col"]].fillna("NA").astype(str).values
            if stats is None:
                vc = pd.Series(s).value_counts()
                cats = sorted(vc[vc >= f.get("minn", 20)].index.tolist())
                if not cats:
                    cats = sorted(pd.unique(s))[:1]
                st = {"cats": cats[: f.get("maxcat", 6)]}
                newstats[name] = st
            else:
                st = stats[name]
            for c in st["cats"][1:]:
                cols.append((s == c).astype(float))
    X = np.column_stack(cols)
    return X, newstats


# ------------------------------------------------------------------ specs
def build_specs():
    A = [
        ("hinge3", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0}),
        ("hinge4", {"kind": "fit_hinge", "qs": [0.10, 0.35, 0.65, 0.90], "C": 1.0}),
        ("hinge3_price", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0, "with_price": True}),
        ("probit", {"kind": "fit_probit"}),
        ("pp_mtype_C0.2", {"kind": "fit_pp_slope", "group_col": "mtype2", "min_group": 25, "C": 0.2}),
        ("pp_mtype_C1.0", {"kind": "fit_pp_slope", "group_col": "mtype2", "min_group": 25, "C": 1.0}),
        ("feat_lead_h", {"kind": "fit_featlog", "C": 1.0,
                         "features": [{"name": "lead_h", "mode": "num", "col": "lead_h", "log1p": True}]}),
        ("feat_lead_missing", {"kind": "fit_featlog", "C": 1.0,
                               "features": [{"name": "lead_missing", "mode": "bin", "col": "lead_missing"}]}),
        ("feat_prot", {"kind": "fit_featlog", "C": 1.0,
                       "features": [{"name": "prot", "mode": "bin", "col": "prot"}]}),
        ("feat_side", {"kind": "fit_featlog", "C": 1.0,
                       "features": [{"name": "side_yes", "mode": "bin", "col": "side_yes"}]}),
        ("feat_isprop", {"kind": "fit_featlog", "C": 1.0,
                         "features": [{"name": "is_prop", "mode": "bin", "col": "is_prop"}]}),
        ("feat_multi", {"kind": "fit_featlog", "C": 1.0,
                        "features": [{"name": "lead_h", "mode": "num", "col": "lead_h", "log1p": True},
                                     {"name": "lead_missing", "mode": "bin", "col": "lead_missing"},
                                     {"name": "side_yes", "mode": "bin", "col": "side_yes"},
                                     {"name": "mtype2", "mode": "cat", "col": "mtype2", "minn": 25, "maxcat": 5}]}),
        ("feat_price_lead_h", {"kind": "fit_featlog", "C": 1.0, "with_price": True,
                               "features": [{"name": "lead_h", "mode": "num", "col": "lead_h", "log1p": True}]}),
        ("feat_price_lead_missing", {"kind": "fit_featlog", "C": 1.0, "with_price": True,
                               "features": [{"name": "lead_missing", "mode": "bin", "col": "lead_missing"}]}),
        ("feat_price_isprop", {"kind": "fit_featlog", "C": 1.0, "with_price": True,
                               "features": [{"name": "is_prop", "mode": "bin", "col": "is_prop"}]}),
    ]
    B = [
        ("hinge3", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0}),
        ("hinge4", {"kind": "fit_hinge", "qs": [0.10, 0.35, 0.65, 0.90], "C": 1.0}),
        ("probit", {"kind": "fit_probit"}),
        ("pp_mtype_C0.2", {"kind": "fit_pp_slope", "group_col": "mtype2", "min_group": 25, "C": 0.2}),
        ("pp_mtype_C1.0", {"kind": "fit_pp_slope", "group_col": "mtype2", "min_group": 25, "C": 1.0}),
        ("feat_lead_h", {"kind": "fit_featlog", "C": 1.0,
                         "features": [{"name": "lead_h", "mode": "num", "col": "lead_h", "log1p": True}]}),
        ("feat_lead_missing", {"kind": "fit_featlog", "C": 1.0,
                               "features": [{"name": "lead_missing", "mode": "bin", "col": "lead_missing"}]}),
        ("feat_prot", {"kind": "fit_featlog", "C": 1.0,
                       "features": [{"name": "prot", "mode": "bin", "col": "prot"}]}),
        ("feat_isprop", {"kind": "fit_featlog", "C": 1.0,
                         "features": [{"name": "is_prop", "mode": "bin", "col": "is_prop"}]}),
        ("feat_multi", {"kind": "fit_featlog", "C": 1.0,
                        "features": [{"name": "lead_h", "mode": "num", "col": "lead_h", "log1p": True},
                                     {"name": "lead_missing", "mode": "bin", "col": "lead_missing"},
                                     {"name": "mtype2", "mode": "cat", "col": "mtype2", "minn": 25, "maxcat": 5}]}),
    ]
    C = [
        ("hinge3", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0}),
        ("hinge4", {"kind": "fit_hinge", "qs": [0.10, 0.35, 0.65, 0.90], "C": 1.0}),
        ("probit", {"kind": "fit_probit"}),
        ("pp_legtype_C0.2", {"kind": "fit_pp_slope", "group_col": "leg_type", "min_group": 100, "C": 0.2}),
        ("feat_qmin", {"kind": "fit_featlog", "C": 1.0,
                       "features": [{"name": "qmin", "mode": "num", "col": "quote_minutes_before_start", "log1p": True}]}),
        ("feat_legtype", {"kind": "fit_featlog", "C": 1.0,
                          "features": [{"name": "leg_type", "mode": "cat", "col": "leg_type", "minn": 100}]}),
    ]
    D = [
        ("hinge3", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0}),
        ("hinge4", {"kind": "fit_hinge", "qs": [0.10, 0.35, 0.65, 0.90], "C": 1.0}),
        ("probit", {"kind": "fit_probit"}),
        ("feat_abs_spread", {"kind": "fit_featlog", "C": 1.0,
                             "features": [{"name": "abs_spread", "mode": "num", "col": "f_abs_spread"}]}),
        ("feat_snap", {"kind": "fit_featlog", "C": 1.0,
                       "features": [{"name": "snap", "mode": "num", "col": "f_snap"}]}),
        ("feat_pos", {"kind": "fit_featlog", "C": 1.0,
                      "features": [{"name": "pos", "mode": "cat", "col": "pos", "minn": 100}]}),
    ]
    return A, B, C, D


def fit_params(spec, tr):
    kind = spec["kind"]
    p = clip_p(tr["p"].values)
    y = tr["y"].values.astype(float)
    if len(tr) < 20 or not (0 < y.sum() < len(y)):
        return None
    z = logit(p)
    if kind == "fit_hinge":
        qs = spec["qs"]
        knots = [float(np.quantile(z, q)) for q in qs]
        cols = [z] + [np.maximum(0.0, z - k) for k in knots]
        if spec.get("with_price") and "price" in tr:
            cols.append(logit(clip_p(tr["price"].values)))
        X = np.column_stack(cols)
        r = _lr(X, y, C=spec.get("C", 1.0))
        if r is None:
            return None
        coef, inter = r
        return {"kind": kind, "knots": knots, "coef": coef, "intercept": inter,
                "with_price": bool(spec.get("with_price"))}
    if kind == "fit_probit":
        def obj(b):
            q = ndtr(b[0] + b[1] * ndtri(clip_p(p)))
            return _nll(q, y)
        r = minimize(obj, x0=np.array([0.0, 1.0]), method="L-BFGS-B",
                     bounds=[(-5, 5), (0.05, 5.0)])
        if not r.success or not np.isfinite(r.x).all():
            return None
        return {"kind": kind, "a": float(r.x[0]), "b": float(r.x[1]),
                "with_price": bool(spec.get("with_price"))}
    if kind == "fit_pp_slope":
        gc = tr[spec["group_col"]].fillna("NA").astype(str).values
        vc = pd.Series(gc).value_counts()
        base = str(vc.index[0])
        groups = sorted([str(g) for g in vc[vc >= spec.get("min_group", 25)].index if str(g) != base])
        if not groups:
            groups = []
        cols = [z] + [(gc == g).astype(float) for g in groups] + \
               [z * (gc == g).astype(float) for g in groups]
        X = np.column_stack(cols)
        r = _lr(X, y, C=spec.get("C", 1.0))
        if r is None:
            return None
        coef, inter = r
        return {"kind": kind, "base_group": base, "groups": groups,
                "coef": coef, "intercept": inter}
    if kind == "fit_featlog":
        X, newstats = _build_feat_X(tr.assign(p=p), spec, stats=None)
        r = _lr(X, y, C=spec.get("C", 1.0))
        if r is None:
            return None
        coef, inter = r
        return {"kind": kind, "coef": coef, "intercept": inter, "stats": newstats,
                "with_price": bool(spec.get("with_price"))}
    raise ValueError(kind)


def apply_params(mp, df):
    kind = mp["kind"]
    p = clip_p(df["p"].values)
    z = logit(p)
    if kind == "fit_hinge":
        knots = mp["knots"]
        cols = [z] + [np.maximum(0.0, z - k) for k in knots]
        if mp.get("with_price") and "price" in df:
            cols.append(logit(clip_p(df["price"].values)))
        X = np.column_stack(cols)
        out = sigmoid(X @ np.asarray(mp["coef"], float) + mp["intercept"])
    elif kind == "fit_probit":
        zb = ndtri(p)
        out = ndtr(mp["a"] + mp["b"] * zb)
    elif kind == "fit_pp_slope":
        gc = df.get("_pp_group", pd.Series(["NA"] * len(df))).fillna("NA").astype(str).values
        groups = mp["groups"]
        cols = [z] + [(gc == g).astype(float) for g in groups] + \
               [z * (gc == g).astype(float) for g in groups]
        X = np.column_stack(cols)
        out = sigmoid(X @ np.asarray(mp["coef"], float) + mp["intercept"])
    elif kind == "fit_featlog":
        raise ValueError("use apply_spec for fit_featlog")
    else:
        raise ValueError(kind)
    return np.clip(out, 0.001, 0.999)


def apply_spec(mp, spec, df):
    """Apply a frozen map, supplying spec metadata needed by feature/group maps."""
    kind = mp["kind"]
    if kind == "fit_featlog":
        return _apply_featlog(mp, spec, df)
    if kind == "fit_pp_slope":
        d = df.copy()
        d["_pp_group"] = d[spec["group_col"]].fillna("NA").astype(str)
        return apply_params(mp, d)
    return apply_params(mp, df)


def _apply_featlog(mp, spec, df):
    p = clip_p(df["p"].values)
    dd = df.copy()
    dd["p"] = p
    X, _ = _build_feat_X(dd, spec, stats=mp["stats"])
    out = sigmoid(X @ np.asarray(mp["coef"], float) + mp["intercept"])
    return np.clip(out, 0.001, 0.999)


def is_fixed(spec):
    return not spec["kind"].startswith("fit_")


# ------------------------------------------------------------------ stats
def bh_qvalues(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    idx = np.where(ok)[0]
    ps = p[idx]
    m = len(ps)
    order = np.argsort(ps)
    ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0, 1)
    q[idx] = out
    return q


def cluster_p(delta, clusters):
    delta = np.asarray(delta, float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    g = pd.DataFrame({"d": delta, "c": cl}).groupby("c")["d"].agg(["sum", "size"])
    m = len(g)
    n = int(g["size"].sum())
    mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if abs(mean) < 1e-8:
        return 1.0
    if var <= 1e-18:
        return 0.0 if mean > 0 else 1.0
    return float(1.0 - norm.cdf(mean / math.sqrt(var)))


def cons_p(delta, df):
    if pd.Series(df["game"].values).nunique() < 2 or pd.Series(df["date"].values).nunique() < 2:
        return 1.0
    pg = cluster_p(delta, df["game"].values)
    pd_ = cluster_p(delta, df["date"].values)
    vals = [v for v in (pg, pd_) if np.isfinite(v)]
    return float(max(vals)) if vals else float("nan")


def wf4_folds(dates_series):
    dates = sorted(pd.Series(dates_series).dropna().unique())
    cnt = pd.Series(dates_series).value_counts()
    total = cnt.sum()
    cum = 0
    fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[d])
    return fmap


def tb_folds(dates_series, K=10):
    dates = sorted(pd.Series(dates_series).dropna().unique())
    cnt = pd.Series(dates_series).value_counts()
    total = cnt.sum()
    cum = 0
    bmap = {}
    for d in dates:
        bmap[d] = int(K * cum / total)
        cum += int(cnt[d])
    return bmap


def fold_stability(pred, base, price_ref, df, unit_col):
    ev = df.copy()
    y = ev["y"].values.astype(float)
    pv = np.clip(pred, 0.001, 0.999)
    pp = np.clip(base, 0.001, 0.999)
    pr = np.clip(price_ref, 0.001, 0.999)
    d_pri = (pr - y) ** 2 - (pv - y) ** 2
    d_raw = (pp - y) ** 2 - (pv - y) ** 2
    unit = ev[unit_col].astype(str).values
    pos_p = val = pos_r = 0
    pos_p10 = val10 = 0
    fdp, fdr = [], []
    for u in pd.unique(unit):
        m = unit == u
        fdp.append(float(d_pri[m].mean()))
        fdr.append(float(d_raw[m].mean()))
        if m.sum() >= 20:
            val += 1
            pos_p += int(d_pri[m].mean() > 0)
            pos_r += int(d_raw[m].mean() > 0)
        if m.sum() >= 10:
            val10 += 1
            pos_p10 += int(d_pri[m].mean() > 0)
    return {
        "folds_pos_price": pos_p, "folds_valid_price": val,
        "folds_pos_raw": pos_r, "folds_valid_raw": val,
        "unit_pos_price_n10": pos_p10, "unit_valid_n10": val10,
        "unit_pos_frac_n10": float(pos_p10 / val10) if val10 else float("nan"),
        "fold_d_price": ";".join(f"{v:+.6f}" for v in fdp),
        "fold_d_raw": ";".join(f"{v:+.6f}" for v in fdr),
        "fold_stable_price": bool(val >= 2 and pos_p == val and d_pri.mean() > 0),
        "fold_stable_raw": bool(val >= 2 and pos_r == val and d_raw.mean() > 0),
    }


def evaluate(df, pred, base, price_ref, unit_col):
    y = df["y"].values.astype(float)
    pv = np.clip(np.asarray(pred, float), 0.001, 0.999)
    pp = np.clip(np.asarray(base, float), 0.001, 0.999)
    pr = np.clip(np.asarray(price_ref, float), 0.001, 0.999)
    d_pri = (pr - y) ** 2 - (pv - y) ** 2
    d_raw = (pp - y) ** 2 - (pv - y) ** 2
    out = {
        "n_eval": int(len(df)), "games": int(df["game"].nunique()),
        "dates": int(df["date"].nunique()), "hit": float(y.mean()),
        "base_mean": float(pp.mean()), "price_mean": float(pr.mean()),
        "pred_mean": float(pv.mean()),
        "brier_var": float(np.mean((pv - y) ** 2)),
        "brier_base": float(np.mean((pp - y) ** 2)),
        "brier_price": float(np.mean((pr - y) ** 2)),
        "ll_var": logloss(y, pv), "ll_base": logloss(y, pp), "ll_price": logloss(y, pr),
        "d_brier_vs_raw": float(d_raw.mean()),
        "d_brier_vs_price": float(d_pri.mean()),
        "d_ll_vs_raw": float(logloss(y, pp) - logloss(y, pv)),
        "d_ll_vs_price": float(logloss(y, pr) - logloss(y, pv)),
        "p_cons_raw": cons_p(d_raw, df), "p_cons_price": cons_p(d_pri, df),
    }
    out.update(fold_stability(pv, pp, pr, df, unit_col))
    return out


# ------------------------------------------------------------------ oos
def build_folds(df, scheme):
    n = len(df)
    idx = np.arange(n)
    if scheme == "lodo":
        dates = df["date"].astype(str).values
        folds = []
        for u in sorted(pd.unique(dates)):
            ev = idx[dates == u]
            tr = idx[dates != u]
            folds.append((tr, ev, u))
        return folds
    if scheme in ("wf4", "tb10"):
        if scheme == "wf4":
            fmap = wf4_folds(df["date"])
            unit = df["date"].map(fmap).astype(int).values
            start_k = 2
        else:
            bmap = tb_folds(df["date"], 10)
            unit = df["date"].map(bmap).astype(int).values
            start_k = 1
        folds = []
        for k in range(start_k, unit.max() + 1):
            ev = idx[unit == k]
            tr = idx[unit < k]
            if len(ev):
                folds.append((tr, ev, str(k)))
        return folds
    raise ValueError(scheme)


def oos_predictions(df, specs, scheme):
    preds = {}
    eval_masks = {}
    folds = build_folds(df, scheme)
    for sid, spec in specs:
        pv = np.full(len(df), np.nan)
        if is_fixed(spec):
            pv[:] = apply_spec(spec, spec, df)
        else:
            for tr, ev, _ in folds:
                if len(tr) < 20 or len(ev) == 0:
                    continue
                mp = fit_params(spec, df.iloc[tr])
                if mp is None:
                    continue
                pv[ev] = apply_spec(mp, spec, df.iloc[ev])
        if scheme == "lodo":
            mask = np.isfinite(pv)
        else:
            eval_rows = np.concatenate([ev for _, ev, _ in folds]) if folds else np.array([], dtype=int)
            mask = np.zeros(len(df), bool)
            if len(eval_rows):
                mask[eval_rows] = np.isfinite(pv[eval_rows])
        preds[sid] = pv
        eval_masks[sid] = mask
    return preds, eval_masks


def slice_masks(universe, df):
    pr = df["price"].values
    out = {"all": np.ones(len(df), bool)}
    if universe in ("A_model", "B_price"):
        out["band80_95"] = (pr >= 0.80) & (pr < 0.95)
        out["band85_95"] = (pr >= 0.85) & (pr < 0.95)
        if "prot" in df:
            prot = df["prot"].fillna(False).astype(bool).values
            out["band85_95_protfalse"] = out["band85_95"] & (~prot)
            out["band80_95_protfalse"] = out["band80_95"] & (~prot)
    elif universe == "C_kalshi85":
        q = pd.to_numeric(df["quote_minutes_before_start"], errors="coerce").fillna(999).values
        out["q_le15"] = q <= 15
        out["q_gt15"] = q > 15
        out["player_no"] = df["leg_type"].astype(str).values == "player_no"
        out["game_legs"] = df["leg_type"].astype(str).values != "player_no"
    elif universe == "D_hist_fair":
        main = df["mainline"].values.astype(bool)
        out["mainline"] = main
        out["band80_95"] = (pr >= 0.80) & (pr < 0.95)
        out["mainline_band80_95"] = main & out["band80_95"]
    return out


def run_universe(df, base_col, specs, family, scheme):
    d = df.copy()
    d["p"] = d[base_col].astype(float)
    if scheme == "wf4":
        d["_unit"] = d["date"].map(wf4_folds(d["date"])).astype(str)
    elif scheme == "tb10":
        d["_unit"] = d["date"].map(tb_folds(d["date"], 10)).astype(str)
    else:
        d["_unit"] = d["date"].astype(str)
    preds, masks = oos_predictions(d, specs, scheme)
    rows = []
    refs = []
    smasks = slice_masks(family, d)
    for sname, sm in smasks.items():
        if sm.sum() == 0:
            continue
        sub0 = d.loc[sm].reset_index(drop=True)
        y0 = sub0["y"].values.astype(float)
        refs.append({"family": family, "scheme": scheme, "slice": sname,
                     "reference": "base", "n": int(len(sub0)),
                     "hit": float(y0.mean()), "base_mean": float(sub0["p"].mean()),
                     "price_mean": float(sub0["price"].mean()),
                     "brier_base": float(np.mean((clip_p(sub0["p"].values) - y0) ** 2)),
                     "brier_price": float(np.mean((clip_p(sub0["price"].values) - y0) ** 2)),
                     "ll_base": logloss(y0, sub0["p"].values),
                     "ll_price": logloss(y0, sub0["price"].values)})
        for sid, spec in specs:
            m = sm & masks.get(sid, np.isfinite(preds[sid]))
            if m.sum() == 0:
                continue
            sub = d.loc[m].reset_index(drop=True)
            rec = {"family": family, "scheme": scheme, "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, preds[sid][m], sub["p"].values, sub["price"].values, "_unit"))
            rows.append(rec)
    led = pd.DataFrame(rows)
    if len(led):
        led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
        led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
        V = len(led)
        led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
        led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
        if family == "A_model":
            led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
                                     & (led["d_brier_vs_raw"] > 1e-5) & (led["d_brier_vs_price"] > 1e-5)
                                     & led["fold_stable_price"] & led["fold_stable_raw"]
                                     & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
        else:
            led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_raw"] > 1e-5)
                                     & led["fold_stable_raw"]
                                     & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
    return led, refs, preds, masks, d


# ------------------------------------------------------------------ data prep
def prep_real():
    d = pd.read_parquet(find_file("real_distinct_legs.parquet"))
    c = d[d["sport"].astype(str).str.lower() == "nfl"].copy()
    c["hit"] = pd.to_numeric(c["hit"], errors="coerce")
    c = c[c["hit"].isin([0, 1]) & c["price"].notna()].copy()
    c["y"] = c["hit"].astype(float)
    c["price"] = c["price"].astype(float)
    pdt = pd.to_datetime(c["placed"], utc=True, format="mixed", errors="coerce")
    et = pdt.dt.tz_convert("America/New_York").dt.date.astype(str)
    c["placed_date"] = et.where(pdt.notna(), c["placed_date"].astype(str))
    c["date"] = c["placed_date"]
    c["game"] = c["game_key"].astype(str)
    c["live_seg"] = np.where(c["live"].astype(str).str.lower().isin(["true", "1"]), "live", "pregame")
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    c["prot"] = c["prot"].fillna(False).astype(bool)
    c["mtype2"] = c["mtype2"].fillna("unknown").astype(str)
    inj_raw = c["injury_status"]
    inj = inj_raw.astype(str).str.strip().str.lower()
    c["injury_any"] = (inj_raw.notna() & (~inj.isin(["", "nan", "none", "active", "not listed"]))).values
    c["lead_missing"] = pd.to_numeric(c["lead_h"], errors="coerce").isna().values
    c["side_yes"] = (c["side"].astype(str).str.lower() == "yes").values
    c["is_prop"] = c["mtype2"].str.startswith("prop").values
    return c


def prep_kalshi():
    k = pd.read_csv(find_file("kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["y"] = pd.to_numeric(kn["outcome_hit"], errors="coerce")
    kn = kn[kn["y"].isin([0, 1]) & kn["ask"].notna()].copy()
    kn["y"] = kn["y"].astype(float)
    kn["ask"] = kn["ask"].astype(float)
    kn["bid"] = pd.to_numeric(kn["bid"], errors="coerce")
    kn["price"] = kn["ask"]
    kn["date"] = kn["date"].astype(str)
    kn["game"] = kn["game"].astype(str)
    kn["leg_type"] = kn["leg_type"].fillna("unknown").astype(str)
    kn["stat_family"] = kn["stat_family"].fillna("unknown").astype(str)
    kn["mtype2"] = kn["stat_family"]
    kn["prot"] = False
    return kn


def prep_fs():
    cols = ["sport", "season", "date", "gid", "market", "side", "hit", "ask", "fair",
            "price_source", "alt_dist", "f_abs_spread", "f_spread", "f_snap",
            "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
            "f_implied", "f_total"]
    f = pd.read_parquet(find_file("fs_parlay_legs.parquet"), columns=cols,
                        filters=[("sport", "==", "NFL")])
    f = f[f["price_source"].astype(str) == "book_contract"].copy()
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float)
    fn["p_fair"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float)
    fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str)
    fn["mainline"] = (pd.to_numeric(fn["alt_dist"], errors="coerce").fillna(-1) == 0)
    fn["prot"] = False
    fn["mtype2"] = fn["market"].astype(str)
    pos = np.where(fn["f_is_qb"].fillna(0) == 1, "QB",
                   np.where(fn["f_is_rb"].fillna(0) == 1, "RB",
                            np.where(fn["f_is_wr"].fillna(0) == 1, "WR",
                                     np.where(fn["f_is_te"].fillna(0) == 1, "TE", "other"))))
    fn["pos"] = pos
    return fn


# ------------------------------------------------------------------ screens
def _screen_rows(df, rules, price_col="price", tag="discovery", min_n=50, min_dates=5,
                 min_pos_frac=0.60, phase_col="date", require_band=None):
    rows = []
    y_all = df["y"].values.astype(float)
    pr_all = df[price_col].values.astype(float)
    base_m = np.ones(len(df), bool)
    if require_band is not None:
        base_m = require_band
    for rname, rmask in rules:
        m = base_m & rmask
        sub = df.loc[m].copy()
        if len(sub) == 0:
            rows.append({"phase": tag, "rule": rname, "n": 0})
            continue
        yy = sub["y"].values
        pp = sub[price_col].values.astype(float)
        gap_obs = yy - pp
        dates_pos = dates_val = 0
        for u, g in sub.groupby(sub[phase_col].astype(str)):
            if len(g) >= 3:
                dates_val += 1
                dates_pos += int((g["y"] - g[price_col]).mean() >= 0)
        rec = {"phase": tag, "rule": rname, "n": int(len(sub)),
               "dates": int(sub[phase_col].nunique()), "games": int(sub["game"].nunique()),
               "hit": float(yy.mean()), "price_mean": float(pp.mean()),
               "gap_hit_minus_price": float(gap_obs.mean()),
               "brier_price": float(np.mean((clip_p(pp) - yy) ** 2)),
               "date_pos_frac_n3": float(dates_pos / dates_val) if dates_val else float("nan"),
               "date_valid_n3": int(dates_val)}
        if tag == "discovery":
            rec["p_cons_gap"] = cons_p(gap_obs, sub.assign(date=sub[phase_col]))
        else:
            rec["p_cons_gap"] = float("nan")
        rows.append(rec)
    led = pd.DataFrame(rows)
    if tag == "discovery" and "p_cons_gap" in led:
        led["bh_q_gap"] = bh_qvalues(led["p_cons_gap"].values)
        led["bonf05_gap"] = led["p_cons_gap"] <= 0.05 / max(len(led), 1)
        led["disc_candidate"] = ((led["bh_q_gap"] <= 0.10) & (led["gap_hit_minus_price"] > 0)
                                 & (led["n"] >= min_n) & (led["dates"] >= min_dates)
                                 & (led["date_pos_frac_n3"] >= min_pos_frac))
    return led


def screens_B(df, tag="discovery"):
    pr = df["price"].values
    band85 = (pr >= 0.85) & (pr < 0.95)
    band80 = (pr >= 0.80) & (pr < 0.95)
    prot = df["prot"].fillna(False).astype(bool).values
    mt = df["mtype2"].astype(str).values
    lead = pd.to_numeric(df["lead_h"], errors="coerce").values
    lmiss = df["lead_missing"].values.astype(bool)
    sy = df["side_yes"].values.astype(bool)
    rules = [
        ("band85_95", band85), ("band85_95_protfalse", band85 & ~prot),
        ("band85_95_prot", band85 & prot), ("band80_95", band80),
        ("band80_95_protfalse", band80 & ~prot),
        ("band85_95_mtype_proptd", band85 & (mt == "prop_td")),
        ("band85_95_mtype_recyds", band85 & (mt == "prop_recyds")),
        ("band85_95_mtype_rshyds", band85 & (mt == "prop_rshyds")),
        ("band85_95_mtype_rec", band85 & (mt == "prop_rec")),
        ("band85_95_mtype_passyds", band85 & (mt == "prop_passyds")),
        ("band85_95_gamelines", band85 & ~pd.Series(mt).str.startswith("prop").values),
        ("band85_95_side_yes", band85 & sy), ("band85_95_side_no", band85 & ~sy),
        ("band85_95_lead_missing", band85 & lmiss), ("band85_95_lead_present", band85 & ~lmiss),
        ("band85_95_lead_ge24", band85 & np.isfinite(lead) & (lead >= 24)),
        ("band85_95_lead_lt24", band85 & np.isfinite(lead) & (lead < 24)),
        ("band85_95_clean_recyds", band85 & ~prot & (mt == "prop_recyds")),
        ("band85_95_clean_proptd", band85 & ~prot & (mt == "prop_td")),
        ("band85_95_clean_passyds", band85 & ~prot & (mt == "prop_passyds")),
        ("band85_95_clean_notdid", band85 & ~prot & (mt != "prop_td")),
    ]
    return _screen_rows(df, rules, price_col="price", tag=tag, min_n=50, min_dates=5)


def screens_C(df, tag="discovery"):
    q = pd.to_numeric(df["quote_minutes_before_start"], errors="coerce").fillna(999).values
    lt = df["leg_type"].astype(str).values
    sf = df["stat_family"].astype(str).values
    sy = (df["side"].astype(str).str.lower() == "yes").values
    rules = [
        ("all", np.ones(len(df), bool)),
        ("q_le5", q <= 5), ("q_le15", q <= 15), ("q_le25", q <= 25),
        ("q_gt25", q > 25), ("q_gt60", q > 60),
        ("leg_player_no", lt == "player_no"), ("leg_player_yes", lt == "player_yes"),
        ("leg_game_team", lt == "game_team"), ("leg_game_total", lt == "game_total"),
        ("stat_Receiving", sf == "Receiving"), ("stat_Rushing", sf == "Rushing"),
        ("stat_Passing", sf == "Passing"), ("stat_Spread", sf == "Spread"),
        ("side_yes", sy), ("side_no", ~sy),
        ("q_le15_player_no", (q <= 15) & (lt == "player_no")),
        ("q_le25_player_no", (q <= 25) & (lt == "player_no")),
        ("q_gt25_player_no", (q > 25) & (lt == "player_no")),
        ("q_le15_stat_Receiving", (q <= 15) & (sf == "Receiving")),
    ]
    return _screen_rows(df, rules, price_col="price", tag=tag, min_n=50, min_dates=5,
                        phase_col="date")


def screens_D(df, tag="discovery"):
    pr = df["price"].values
    band = (pr >= 0.80) & (pr < 0.95)
    mk = df["mtype2"].astype(str).values
    pos = df["pos"].astype(str).values
    sp = pd.to_numeric(df["f_abs_spread"], errors="coerce").values
    wind = pd.to_numeric(df["f_wind"], errors="coerce").values
    snap = pd.to_numeric(df["f_snap"], errors="coerce").values
    imp = pd.to_numeric(df["f_implied"], errors="coerce").values
    alt0 = df["mainline"].values.astype(bool)
    rules = [
        ("band80_95", band),
        ("band80_95_mainline", band & alt0),
        ("band80_95_alt", band & ~alt0),
        ("band80_95_mkt_rec", band & (mk == "player_receptions")),
        ("band80_95_mkt_recyds", band & (mk == "player_reception_yds")),
        ("band80_95_mkt_rushyds", band & (mk == "player_rush_yds")),
        ("band80_95_pos_WR", band & (pos == "WR")),
        ("band80_95_pos_RB", band & (pos == "RB")),
        ("band80_95_spread_le3", band & np.isfinite(sp) & (sp <= 3)),
        ("band80_95_spread_ge7", band & np.isfinite(sp) & (sp >= 7)),
        ("band80_95_wind_le5", band & np.isfinite(wind) & (wind <= 5)),
        ("band80_95_wind_ge15", band & np.isfinite(wind) & (wind >= 15)),
        ("band80_95_snap_ge07", band & np.isfinite(snap) & (snap >= 0.7)),
        ("band80_95_snap_lt07", band & np.isfinite(snap) & (snap < 0.7)),
        ("band80_95_implied_ge20", band & np.isfinite(imp) & (imp >= 20)),
        ("band80_95_implied_lt20", band & np.isfinite(imp) & (imp < 20)),
    ]
    led = _screen_rows(df, rules, price_col="price", tag=tag, min_n=100, min_dates=5,
                       phase_col="date")
    return led


# ------------------------------------------------------------------ diagnostics & red-team
def diagnostics(A, B, C, D):
    diag = {}

    def rel(y, p):
        p = clip_p(p); y = np.asarray(y, float)
        bins = np.quantile(p, np.linspace(0, 1, 11)); bins[0] -= 1e-9; bins[-1] += 1e-9
        ece = 0.0
        for i in range(10):
            m = (p >= bins[i]) & (p < bins[i + 1])
            if m.sum():
                ece += m.mean() * abs(p[m].mean() - y[m].mean())
        r = _lr(logit(p).reshape(-1, 1), y, C=1e6)
        return {"ece_decile": float(ece), "slope": float(r[0][0]) if r else float("nan"),
                "intercept": float(r[1]) if r else float("nan")}
    diag["reliability"] = {
        "A_model_p": rel(A["y"], A["model_p_num"]),
        "B_price": rel(B["y"], B["price"]),
        "C_ask": rel(C["y"], C["ask"]),
        "D_fair": rel(D["y"], D["p_fair"]),
    }
    # feature availability
    diag["feature_coverage"] = {
        "A_lead_h": int(pd.to_numeric(A["lead_h"], errors="coerce").notna().sum()),
        "A_lead_missing": int(A["lead_missing"].sum()),
        "B_lead_h": int(pd.to_numeric(B["lead_h"], errors="coerce").notna().sum()),
        "B_lead_missing": int(B["lead_missing"].sum()),
        "A_n": int(len(A)), "B_n": int(len(B)),
        "A_dates": int(A["date"].nunique()), "B_dates": int(B["date"].nunique()),
    }
    # --- RT1: refill2 closest B signal shrink_logit_0.15, census split-half
    rt_b = []
    for w in [0.15, 0.10, 0.05]:
        pv = sigmoid((1 - w) * logit(B["price"].values))
        dv = (B["price"].values - B["y"].values) ** 2 - (pv - B["y"].values) ** 2
        for nm, m in [
            ("band80_95", (B.price.values >= .80) & (B.price.values < .95)),
            ("band85_95", (B.price.values >= .85) & (B.price.values < .95)),
            ("band80_95_protfalse", (B.price.values >= .80) & (B.price.values < .95) & (~B.prot.values)),
            ("band85_95_protfalse", (B.price.values >= .85) & (B.price.values < .95) & (~B.prot.values)),
        ]:
            s = B.loc[m]
            d = dv[m]
            dates = sorted(s["date"].unique())
            mid = len(dates) // 2
            early = s["date"].isin(dates[:mid]).values
            late = s["date"].isin(dates[mid:]).values
            # date-cluster bootstrap CI (200 draws, lightweight)
            rng = np.random.default_rng(SEED)
            dser = pd.Series(d).groupby(s["date"].values)
            date_means = dser.mean().values
            date_n = dser.size().values
            boots = []
            for _ in range(200):
                idx = rng.integers(0, len(date_means), len(date_means))
                boots.append(float(np.average(date_means[idx], weights=date_n[idx])))
            lo, hi = np.percentile(boots, [2.5, 97.5])
            dp = (s["price"].values - s["y"].values) ** 2 - (pv[m] - s["y"].values) ** 2
            s2 = s.assign(_dp=dp)
            dpos = dval = 0
            for _, g in s2.groupby("date"):
                if len(g) >= 10:
                    dval += 1
                    dpos += int(g["_dp"].mean() > 0)
            rt_b.append({"variant": f"B_shrink_logit_{w:.2f}", "slice": nm, "n": int(m.sum()),
                         "d_brier_vs_price": float(d.mean()),
                         "ci_lo": float(lo), "ci_hi": float(hi),
                         "early_delta": float(d[early].mean()) if early.any() else float("nan"),
                         "late_delta": float(d[late].mean()) if late.any() else float("nan"),
                         "dates_pos_n10": int(dpos), "dates_valid_n10": int(dval)})
    pd.DataFrame(rt_b).to_csv(OUT / "rt_refill2_B_signal.csv", index=False)
    diag["rt_refill2_B_signal"] = rt_b

    # --- RT2: refill2 screen raw model_p <= price - 0.03 split-half / clean slice
    rt_s = []
    Aall = A.copy()
    gap = Aall["model_p_num"].values - Aall["price"].values
    band = (Aall.price.values >= .80) & (Aall.price.values < .95)
    for nm, sel in [
        ("all_raw", gap <= -0.03),
        ("band80_95", band & (gap <= -0.03)),
        ("band85_95_protfalse", (Aall.price.values >= .85) & (Aall.price.values < .95) &
         (~Aall.prot.values) & (gap <= -0.03)),
    ]:
        m = band & sel if nm == "band80_95" else sel
        s = Aall.loc[m]
        if len(s) == 0:
            rt_s.append({"rule": nm, "n": 0}); continue
        dates = sorted(Aall["date"].unique())
        mid = len(dates) // 2
        gaps = (s["y"] - s["price"]).values
        early = s["date"].isin(dates[:mid]).values
        late = s["date"].isin(dates[mid:]).values
        by_mt = {}
        for u, g in s.groupby(s["mtype2"]):
            if len(g) >= 10:
                by_mt[u] = [int(len(g)), float((g["y"] - g["price"]).mean())]
        rt_s.append({"rule": nm, "n": int(len(s)), "hit": float(s["y"].mean()),
                     "price_mean": float(s["price"].mean()),
                     "gap": float(gaps.mean()),
                     "early_gap": float(gaps[early].mean()) if early.any() else float("nan"),
                     "late_gap": float(gaps[late].mean()) if late.any() else float("nan"),
                     "dates_pos_n3": float(np.mean([(g["y"] - g["price"]).mean() >= 0
                                                    for _, g in s.groupby("date") if len(g) >= 3]))
                     if sum(1 for _, g in s.groupby("date") if len(g) >= 3) else float("nan"),
                     "by_mtype_n10": json.dumps(by_mt)})
    pd.DataFrame(rt_s).to_csv(OUT / "rt_refill2_screen.csv", index=False)
    diag["rt_refill2_screen"] = rt_s

    # --- RT3: D season-holdout replication of fair overconfidence correction
    rt_d = []
    seasons = sorted(D["season"].astype(str).unique())
    pairs = [(seasons[:1], seasons[1:2]), (seasons[:2], seasons[2:3])]
    for tr_s, te_s in pairs:
        tr = D[D["season"].astype(str).isin(tr_s)].copy()
        te = D[D["season"].astype(str).isin(te_s)].copy()
        tr["p"] = tr["p_fair"]; te["p"] = te["p_fair"]
        band_te = (te["price"].values >= 0.80) & (te["price"].values < 0.95)
        if band_te.sum() == 0:
            continue
        specs = [
            ("fixed_shift_-0.15", {"kind": "fixed_shift", "b": -0.15}),
            ("fixed_shift_-0.30", {"kind": "fixed_shift", "b": -0.30}),
            ("hinge3", {"kind": "fit_hinge", "qs": [0.25, 0.50, 0.75], "C": 1.0}),
            ("probit", {"kind": "fit_probit"}),
        ]
        for nm, sp in specs:
            if sp["kind"] == "fixed_shift":
                pv = sigmoid(logit(te["p"].values) + sp["b"])
            else:
                mp = fit_params(sp, tr)
                pv = apply_spec(mp, sp, te) if mp is not None else np.full(len(te), np.nan)
            m = band_te & np.isfinite(pv)
            s = te.loc[m]
            y = s["y"].values; pr = s["price"].values; pp = s["p"].values
            dd = (pp - y) ** 2 - (pv[m] - y) ** 2
            da = (pr - y) ** 2 - (pv[m] - y) ** 2
            rt_d.append({"train": "+".join(tr_s), "test": "+".join(te_s), "variant": nm,
                         "n_band": int(m.sum()), "hit": float(y.mean()),
                         "fair_mean": float(pp.mean()), "ask_mean": float(pr.mean()),
                         "d_brier_vs_fair": float(dd.mean()),
                         "d_brier_vs_ask": float(da.mean())})
    pd.DataFrame(rt_d).to_csv(OUT / "rt_D_season_holdout.csv", index=False)
    diag["rt_D_season_holdout"] = rt_d
    return diag


# ------------------------------------------------------------------ discovery
def discovery_phase():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"phase": "discovery", "holdout_start": HOLDOUT_START, "seed": SEED}
    frozen = {"phase_created": "discovery_R1_refill3", "holdout_start": HOLDOUT_START,
              "sport": "NFL", "universes": {}}
    real = prep_real()
    kalshi = prep_kalshi()
    fs = prep_fs()
    A = real[(real["is_holdout"] == 0) & real["model_p_num"].notna()].reset_index(drop=True)
    A["model_p"] = A["model_p_num"].astype(float)
    B = real[(real["is_holdout"] == 0) & (real["live_seg"] != "live")].reset_index(drop=True)
    B["price"] = B["price"].astype(float)
    C = kalshi.copy()
    D = fs.copy()
    D = D[D["date"] < HOLDOUT_START].copy()
    A_specs, B_specs, C_specs, D_specs = build_specs()

    all_led, all_refs, stores = [], [], {}

    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(A, "model_p", A_specs, "A_model", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"a_model_{scheme}_ledger.csv", index=False)
        stores[("A", scheme)] = (led, preds, masks, d)
    frozen["universes"]["A_model"] = {
        "base_col": "model_p",
        "specs": [{"id": s, "spec": sp} for s, sp in A_specs],
        "maps": {sid: fit_params(dict(sp, features=sp.get("features", [])), A.assign(p=A["model_p"]))
                 if sp["kind"] == "fit_featlog" else fit_params(sp, A.assign(p=A["model_p"]))
                 for sid, sp in A_specs},
    }
    summary["A_disc_model_rows"] = int(len(A)); summary["A_disc_dates"] = int(A.date.nunique())
    summary["A_disc_games"] = int(A.game.nunique())
    for sname, m in slice_masks("A_model", A).items():
        summary[f"A_slice_{sname}"] = int(m.sum())

    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(B, "price", B_specs, "B_price", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"b_price_{scheme}_ledger.csv", index=False)
        stores[("B", scheme)] = (led, preds, masks, d)
    frozen["universes"]["B_price"] = {
        "base_col": "price",
        "specs": [{"id": s, "spec": sp} for s, sp in B_specs],
        "maps": {sid: fit_params(dict(sp, features=sp.get("features", [])), B.assign(p=B["price"]))
                 if sp["kind"] == "fit_featlog" else fit_params(sp, B.assign(p=B["price"]))
                 for sid, sp in B_specs},
    }
    summary["B_disc_pre_rows"] = int(len(B)); summary["B_disc_dates"] = int(B.date.nunique())
    summary["B_disc_games"] = int(B.game.nunique())
    for sname, m in slice_masks("B_price", B).items():
        summary[f"B_slice_{sname}"] = int(m.sum())

    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(C, "price", C_specs, "C_kalshi85", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"c_kalshi85_{scheme}_ledger.csv", index=False)
        stores[("C", scheme)] = (led, preds, masks, d)
    frozen["universes"]["C_kalshi85"] = {
        "base_col": "price",
        "specs": [{"id": s, "spec": sp} for s, sp in C_specs],
        "maps": {sid: fit_params(dict(sp, features=sp.get("features", [])), C.assign(p=C["price"]))
                 if sp["kind"] == "fit_featlog" else fit_params(sp, C.assign(p=C["price"]))
                 for sid, sp in C_specs},
    }
    summary["C_n"] = int(len(C)); summary["C_dates"] = int(C.date.nunique())
    summary["C_games"] = int(C.game.nunique()); summary["C_date_max"] = str(C.date.max())
    for sname, m in slice_masks("C_kalshi85", C).items():
        summary[f"C_slice_{sname}"] = int(m.sum())

    led, refs, preds, masks, d = run_universe(D, "p_fair", D_specs, "D_hist_fair", "tb10")
    all_led.append(led); all_refs += refs
    led.to_csv(OUT / "d_histfair_tb10_ledger.csv", index=False)
    stores[("D", "tb10")] = (led, preds, masks, d)
    frozen["universes"]["D_hist_fair"] = {
        "base_col": "p_fair",
        "specs": [{"id": s, "spec": sp} for s, sp in D_specs],
        "maps": {sid: fit_params(dict(sp, features=sp.get("features", [])), D.assign(p=D["p_fair"]))
                 if sp["kind"] == "fit_featlog" else fit_params(sp, D.assign(p=D["p_fair"]))
                 for sid, sp in D_specs},
    }
    summary["D_n"] = int(len(D)); summary["D_dates"] = int(D.date.nunique())
    summary["D_games"] = int(D.game.nunique())
    summary["D_ask_minus_fair"] = float((D["price"] - D["p_fair"]).mean())
    for sname, m in slice_masks("D_hist_fair", D).items():
        summary[f"D_slice_{sname}"] = int(m.sum())

    # screens
    sB = screens_B(B, "discovery"); sB["family"] = "screens_B"
    sC = screens_C(C, "discovery"); sC["family"] = "screens_C"
    sD = screens_D(D, "discovery"); sD["family"] = "screens_D"
    sB.to_csv(OUT / "screens_B_discovery.csv", index=False)
    sC.to_csv(OUT / "screens_C_discovery.csv", index=False)
    sD.to_csv(OUT / "screens_D_discovery.csv", index=False)
    for s in (sB, sC, sD):
        all_led.append(s)

    led_all = pd.concat([x for x in all_led if len(x)], ignore_index=True)
    led_all["bh_q_global_raw"] = bh_qvalues(pd.to_numeric(led_all.get("p_cons_raw"), errors="coerce").values)
    led_all["bh_q_global_price"] = bh_qvalues(pd.to_numeric(led_all.get("p_cons_price"), errors="coerce").values)
    led_all.to_csv(OUT / "variant_ledger_discovery.csv", index=False)
    pd.DataFrame(all_refs).to_csv(OUT / "references_discovery.csv", index=False)

    diag = diagnostics(A, B, C, D)
    (OUT / "diagnostics.json").write_text(json.dumps(diag, indent=1, default=float))
    (OUT / "frozen_maps_r3.json").write_text(json.dumps(frozen, indent=1, default=float))

    vc = {}
    for fam, g in led_all.groupby("family"):
        vc[fam] = {
            "variants": int(g["variant_id"].nunique()) if "variant_id" in g and g["variant_id"].notna().any() else 0,
            "tests": int(len(g)),
            "bh_pass_raw": int((pd.to_numeric(g.get("bh_q_raw"), errors="coerce") <= 0.10).sum()),
            "bh_pass_price": int((pd.to_numeric(g.get("bh_q_price"), errors="coerce") <= 0.10).sum()),
            "bonf05_raw": int(pd.to_numeric(g.get("bonf05_raw"), errors="coerce").fillna(0).astype(bool).sum()),
            "candidates": int((g.get("disc_candidate", False) == True).sum()),
        }
    summary["variant_counts"] = vc
    summary["total_variants"] = int(sum(v["variants"] for k, v in vc.items() if not k.startswith("screens")))
    summary["total_tests"] = int(len(led_all))
    summary["global_bh_raw_pass"] = int((pd.to_numeric(led_all["bh_q_global_raw"], errors="coerce") <= 0.10).sum())
    summary["global_bh_price_pass"] = int((pd.to_numeric(led_all["bh_q_global_price"], errors="coerce") <= 0.10).sum())
    top = {}
    for (fam, sch), g in led_all[~led_all["family"].str.startswith("screens")].groupby(["family", "scheme"]):
        g2 = g.sort_values("d_brier_vs_price", ascending=False).head(5)
        top[f"{fam}|{sch}"] = g2[[c for c in ["slice", "variant_id", "n_eval", "d_brier_vs_raw",
                                              "d_brier_vs_price", "p_cons_raw", "p_cons_price",
                                              "bh_q_raw", "bh_q_price", "fold_stable_raw",
                                              "fold_stable_price", "disc_candidate"] if c in g2]].to_dict("records")
    summary["top5_vs_price"] = top
    summary["candidate_variants"] = led_all[led_all.get("disc_candidate", False) == True][
        [c for c in ["family", "scheme", "slice", "variant_id"] if c in led_all]].to_dict("records")
    (OUT / "discovery_summary_r3.json").write_text(json.dumps(summary, indent=1, default=float))
    print("DISCOVERY_DONE", json.dumps({k: summary[k] for k in [
        "A_disc_model_rows", "B_disc_pre_rows", "C_n", "D_n", "total_variants", "total_tests",
        "variant_counts", "candidate_variants"]}, default=float)[:3000])
    print("DIAG_REL", json.dumps(diag["reliability"], default=float)[:1200])
    print("FEATCOV", json.dumps(diag["feature_coverage"], default=float))
    print("RT_B", json.dumps(diag["rt_refill2_B_signal"], default=float)[:1500])
    print("RT_SCREEN", json.dumps(diag["rt_refill2_screen"], default=float)[:1200])
    print("RT_D", json.dumps(diag["rt_D_season_holdout"], default=float)[:1200])


# ------------------------------------------------------------------ holdout
def holdout_phase():
    frozen = json.loads((OUT / "frozen_maps_r3.json").read_text())
    real = prep_real()
    rows = []
    hA = real[(real["is_holdout"] == 1) & real["model_p_num"].notna()].copy()
    hA["model_p"] = hA["model_p_num"].astype(float)
    hA["p"] = hA["model_p"].astype(float)
    uni = frozen["universes"]["A_model"]
    for item in uni["specs"]:
        sid = item["id"]; sp = item["spec"]; mp = uni["maps"][sid]
        if mp is None:
            continue
        pv = apply_spec(mp, sp, hA)
        for sname, m in slice_masks("A_model", hA).items():
            if m.sum() == 0:
                continue
            sub = hA.loc[m].reset_index(drop=True)
            rec = {"family": "A_model", "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv[m], sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    hB = real[(real["is_holdout"] == 1) & (real["live_seg"] != "live")].copy()
    hB["p"] = hB["price"].astype(float)
    uniB = frozen["universes"]["B_price"]
    for item in uniB["specs"]:
        sid = item["id"]; sp = item["spec"]; mp = uniB["maps"][sid]
        if mp is None:
            continue
        pv = apply_spec(mp, sp, hB)
        for sname, m in slice_masks("B_price", hB).items():
            if m.sum() == 0:
                continue
            sub = hB.loc[m].reset_index(drop=True)
            rec = {"family": "B_price", "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv[m], sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    led = pd.DataFrame(rows)
    led.to_csv(OUT / "holdout_ledger_r3.csv", index=False)
    sB = screens_B(hB, "holdout")
    sB.to_csv(OUT / "screens_B_holdout.csv", index=False)
    summary = {
        "A_holdout_model_rows": int(len(hA)), "B_holdout_pre_rows": int(len(hB)),
        "A_holdout_dates": int(hA.date.nunique()), "A_holdout_games": int(hA.game.nunique()),
        "B_holdout_dates": int(hB.date.nunique()), "B_holdout_games": int(hB.game.nunique()),
        "holdout_ledger_rows": int(len(led)),
        "A_reference": {
            "raw_brier": float(np.mean((hA["y"] - hA["p"]) ** 2)),
            "price_brier": float(np.mean((hA["y"] - hA["price"]) ** 2)),
            "hit": float(hA["y"].mean()), "price_mean": float(hA["price"].mean())},
        "B_reference": {
            "hit": float(hB["y"].mean()), "price_mean": float(hB["price"].mean()),
            "brier_price": float(np.mean((hB["y"] - hB["price"]) ** 2))},
    }
    (OUT / "holdout_summary_r3.json").write_text(json.dumps(summary, indent=1, default=float))
    print("HOLDOUT_DONE", json.dumps(summary, default=float)[:1500])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["discovery", "holdout"], required=True)
    args = ap.parse_args()
    if args.phase == "discovery":
        discovery_phase()
    else:
        holdout_phase()


if __name__ == "__main__":
    main()
