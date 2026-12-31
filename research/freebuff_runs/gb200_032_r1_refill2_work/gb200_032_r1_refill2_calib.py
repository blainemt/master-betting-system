#!/usr/bin/env python3
"""GB200-032-R1 refill pass 2: NFL calibration (H_calibration) NEW tests + red-team.

Builds on GB200-032 (112 variants) and R1 (116 tests).  This pass tests ONLY
new families / new evaluation schemes, plus a targeted red-team of R1's closest
price-calibration signal:
  N1 fixed logit-temperature grid (no fitting): p' = sigmoid((1-w) logit(p))
  N2 fixed logit intercept-shift grid: p' = sigmoid(logit(p) + b)
  N3 fixed probability-space shift grid: p' = clip(p - d)
  N4 unpenalized / ridge Logistic(Platt), Kull beta (ridge), cubic-poly logit
     calibration, and 50%-identity-shrunk isotonic, all strictly out-of-fold
  N5 model-only: residual tilt sigmoid(logit(price) + b*(logit(model)-logit(price)))
     (free b and fixed inverse b=-0.25/-0.50)
  N6 Kalshi quote-side calibration on bid and mid (vs ask baseline)
  N7 band-restricted contrarian/residual screens (model below price) on OOF preds
  RT stratum red-team of R1 temp_mle_price band signal (diagnostic, not new variant)

Universes (NFL only, never pooled):
  A model:  real_distinct_legs NFL with model_p (discovery 478 / 11 dates)
  B price:  real_distinct_legs NFL pregame, base=ask price (discovery 901 / 18 dates)
  C ask:    kalshi_legs_85_95 NFL, base=ask (5,910 / 41 dates); also bid/mid
  D fair:   fs_parlay_legs NFL book_contract real-vig fair only (82,076 / 145 dates;
            synthetic translated_main_fair excluded)
Schemes: LODO by ET date and WF4 (A/B/C); TB10 chronological 10-block CV (D).
Holdout (placed >= 2026-12-28) is never read in --phase discovery; frozen maps are
applied once in --phase holdout.

Validation guardrails: NFL only; ET slate date via America/New_York on `placed`;
no synthetic-ask ROI/EDGE claims (D uses book_contract real-vig only, synthetic
translated_main_fair excluded, compared vs raw fair first); no maker-priced claim
(no fill simulator needed); no database access.
"""
import argparse, json, math, os, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out_r2"))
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


# ------------------------------------------------------------------ maps
def make_fixed_specs():
    specs = []
    for w in [0.01, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15, 0.25]:
        specs.append((f"shrink_logit_{w:.2f}", {"kind": "shrink_logit", "w": w}))
    for b in [-0.30, -0.20, -0.10, -0.05, 0.05, 0.10, 0.20]:
        specs.append((f"shift_logit_{b:+.2f}", {"kind": "shift_logit", "b": b}))
    for d in [-0.04, -0.02, -0.01, 0.01, 0.02, 0.03]:
        specs.append((f"shift_prob_{d:+.2f}", {"kind": "shift_prob", "d": d}))
    return specs


FIXED_SPECS = make_fixed_specs()
FITTED_SPECS = [
    ("fit_intercept_logit", {"kind": "fit_intercept_logit"}),
    ("fit_platt", {"kind": "fit_platt"}),
    ("fit_beta_ridge", {"kind": "fit_beta_ridge"}),
    ("fit_poly3_logit_ridge", {"kind": "fit_poly3_logit_ridge"}),
    ("fit_iso_shrunk05", {"kind": "fit_iso_shrunk05"}),
]
A_EXTRA_SPECS = [
    ("fit_residual_tilt", {"kind": "fit_residual_tilt"}),
    ("fixed_residual_tilt_-0.25", {"kind": "fixed_residual_tilt", "b": -0.25}),
    ("fixed_residual_tilt_-0.50", {"kind": "fixed_residual_tilt", "b": -0.50}),
]
C_QUOTE_SPECS = []
for base in ["bid", "mid"]:
    for w in [0.02, 0.05, 0.10]:
        C_QUOTE_SPECS.append((f"{base}_shrink_logit_{w:.2f}", {"kind": "shrink_logit", "w": w}))
    for b in [-0.10, -0.05, 0.05]:
        C_QUOTE_SPECS.append((f"{base}_shift_logit_{b:+.2f}", {"kind": "shift_logit", "b": b}))


def _nll(p, y):
    q = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def _lr(X, y, C=1e6):
    if len(np.unique(y)) < 2:
        return None
    try:
        m = LogisticRegression(C=C, solver="lbfgs", max_iter=3000).fit(X, y)
        return [float(c) for c in m.coef_[0]], float(m.intercept_[0])
    except Exception:
        return None


def fit_params(spec, tr):
    """Return JSON-serializable fitted parameters, or None if fit fails."""
    kind = spec["kind"]
    if not kind.startswith("fit_"):
        return dict(spec)
    p = clip_p(tr["p"].values)
    y = tr["y"].values.astype(float)
    if len(tr) < 20 or not (0 < y.sum() < len(y)):
        return None
    z = logit(p)
    if kind == "fit_intercept_logit":
        def f(b):
            return _nll(sigmoid(z + b), y)
        r = minimize_scalar(f, bounds=(-3, 3), method="bounded", options={"xatol": 1e-3})
        return {"kind": kind, "b": float(r.x)}
    if kind == "fit_platt":
        r = _lr(z.reshape(-1, 1), y)
        if r is None:
            return None
        c, b = r
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "fit_beta_ridge":
        X = np.c_[np.log(p), -np.log(1 - p)]
        r = _lr(X, y, C=10.0)
        if r is None:
            return None
        c, b = r
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "fit_poly3_logit_ridge":
        mu = float(z.mean()); sd = float(z.std()) or 1.0
        zs = (z - mu) / sd
        X = np.c_[zs, zs ** 2, zs ** 3]
        r = _lr(X, y, C=1.0)
        if r is None:
            return None
        c, b = r
        return {"kind": kind, "mu": mu, "sd": sd, "coef": c, "intercept": b}
    if kind == "fit_iso_shrunk05":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p, y)
        return {"kind": kind, "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if kind == "fit_residual_tilt":
        pr = clip_p(tr["price"].values)
        zp = logit(pr)
        diff = z - zp
        def f(b):
            return _nll(sigmoid(zp + b * diff), y)
        r = minimize_scalar(f, bounds=(-3, 3), method="bounded", options={"xatol": 1e-3})
        return {"kind": kind, "b": float(r.x)}
    raise ValueError(kind)


def apply_params(mp, df):
    p = clip_p(df["p"].values)
    z = logit(p)
    k = mp["kind"]
    if k == "shrink_logit":
        out = sigmoid((1.0 - mp["w"]) * z)
    elif k == "shift_logit":
        out = sigmoid(z + mp["b"])
    elif k == "shift_prob":
        out = np.clip(p - mp["d"], 0.001, 0.999)
    elif k == "fit_intercept_logit":
        out = sigmoid(z + mp["b"])
    elif k == "fit_platt":
        out = sigmoid(mp["coef"][0] * z + mp["intercept"])
    elif k == "fit_beta_ridge":
        out = sigmoid(mp["coef"][0] * np.log(p) + mp["coef"][1] * (-np.log(1 - p)) + mp["intercept"])
    elif k == "fit_poly3_logit_ridge":
        zs = np.clip((z - mp["mu"]) / mp["sd"], -8, 8)
        X = np.c_[zs, zs ** 2, zs ** 3]
        out = sigmoid(X @ np.asarray(mp["coef"], float) + mp["intercept"])
    elif k == "fit_iso_shrunk05":
        iso = np.interp(p, np.asarray(mp["x"]), np.asarray(mp["yvals"]))
        out = 0.5 * iso + 0.5 * p
    elif k == "fit_residual_tilt" or k == "fixed_residual_tilt":
        zp = logit(clip_p(df["price"].values))
        out = sigmoid(zp + mp["b"] * (z - zp))
    else:
        raise ValueError(k)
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
    # no-op effects (<1e-8 Brier) are not evidence even if numerical variance is tiny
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
    """Return dict of unit positivity/stability for a variant on eval rows."""
    ev = df.copy()
    y = ev["y"].values.astype(float)
    pv = np.clip(pred, 0.001, 0.999)
    pp = np.clip(base, 0.001, 0.999)
    pr = np.clip(price_ref, 0.001, 0.999)
    d_pri = (pr - y) ** 2 - (pv - y) ** 2
    d_raw = (pp - y) ** 2 - (pv - y) ** 2
    unit = ev[unit_col].astype(str).values
    pos_p = val = pos_r = val = 0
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
    out = {
        "folds_pos_price": pos_p, "folds_valid_price": val,
        "folds_pos_raw": pos_r, "folds_valid_raw": val,
        "unit_pos_price_n10": pos_p10, "unit_valid_n10": val10,
        "unit_pos_frac_n10": float(pos_p10 / val10) if val10 else float("nan"),
        "fold_d_price": ";".join(f"{v:+.6f}" for v in fdp),
        "fold_d_raw": ";".join(f"{v:+.6f}" for v in fdr),
        "fold_stable_price": bool(val >= 2 and pos_p == val and d_pri.mean() > 0),
        "fold_stable_raw": bool(val >= 2 and pos_r == val and d_raw.mean() > 0),
    }
    return out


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
    """Return list of (train_index_array, eval_index_array, unit_label)."""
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
            pv[:] = apply_params(spec, df)
        else:
            for tr, ev, _ in folds:
                if len(tr) < 20 or len(ev) == 0:
                    continue
                mp = fit_params(spec, df.iloc[tr])
                if mp is None:
                    continue
                pv[ev] = apply_params(mp, df.iloc[ev])
        if scheme == "lodo":
            # fixed maps evaluated everywhere; fitted maps wherever finite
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
            out["band80_95_protfalse"] = out["band80_95"] & (~prot)
            if universe == "B_price":
                out["band85_95_protfalse"] = out["band85_95"] & (~prot)
    elif universe.startswith("C_kalshi85"):
        out["ask85_90"] = (pr >= 0.85) & (pr < 0.90)
        out["ask90_95"] = (pr >= 0.90) & (pr < 0.95)
    elif universe == "D_hist_fair":
        main = df["mainline"].values.astype(bool)
        out["mainline"] = main
        out["band80_95"] = (pr >= 0.80) & (pr < 0.95)
        out["mainline_band80_95"] = main & out["band80_95"]
    return out


def run_universe(df, base_col, specs, family, scheme, slices=True):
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
    smasks = slice_masks({"A_model": "A_model", "B_price": "B_price",
                          "C_kalshi85": "C_kalshi85", "C_kalshi85_bid": "C_kalshi85_bid",
                          "C_kalshi85_mid": "C_kalshi85_mid",
                          "D_hist_fair": "D_hist_fair"}.get(family, family), d) if slices else {"all": np.ones(len(d), bool)}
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
    return c


def prep_kalshi():
    k = pd.read_csv(find_file("kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["y"] = pd.to_numeric(kn["outcome_hit"], errors="coerce")
    kn = kn[kn["y"].isin([0, 1]) & kn["ask"].notna()].copy()
    kn["y"] = kn["y"].astype(float)
    kn["ask"] = kn["ask"].astype(float)
    kn["bid"] = pd.to_numeric(kn["bid"], errors="coerce")
    kn["mid"] = (kn["ask"] + kn["bid"]) / 2.0
    kn["price"] = kn["ask"]
    kn["date"] = kn["date"].astype(str)
    kn["game"] = kn["game"].astype(str)
    kn["mtype2"] = kn.get("stat_family", pd.Series("unknown", index=kn.index)).fillna("unknown").astype(str)
    return kn


def prep_fs():
    cols = ["sport", "season", "date", "gid", "market", "side", "hit", "ask", "fair",
            "price_source", "alt_dist"]
    f = pd.read_parquet(find_file("fs_parlay_legs.parquet"), columns=cols,
                        filters=[("sport", "==", "NFL")])
    f = f[f["price_source"].astype(str) == "book_contract"].copy()  # real-vig only
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float)
    fn["p_fair"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float)
    fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str)
    fn["mainline"] = (pd.to_numeric(fn["alt_dist"], errors="coerce").fillna(-1) == 0)
    fn["prot"] = False
    fn["mtype2"] = fn["market"].astype(str)
    return fn


# ------------------------------------------------------------------ screens
def screens_eval(df, source_preds, tag):
    rows = []
    y_all = df["y"].values.astype(float)
    pr = df["price"].values.astype(float)
    band = (pr >= 0.80) & (pr < 0.95)
    for src, pv in source_preds.items():
        pv = np.asarray(pv, float)
        gap = pv - pr
        rules = [
            ("gap_le_-0.02", gap <= -0.02),
            ("gap_le_-0.03", gap <= -0.03),
            ("gap_le_-0.04", gap <= -0.04),
            ("gap_le_-0.05", gap <= -0.05),
            ("gap_ge_+0.02", gap >= 0.02),
            ("gap_ge_+0.03", gap >= 0.03),
        ]
        for rname, rmask in rules:
            m = band & rmask & np.isfinite(pv)
            sub = df.loc[m].copy()
            if len(sub) == 0:
                rows.append({"phase": tag, "source": src, "rule": rname, "n": 0})
                continue
            yy = sub["y"].values
            pp = sub["price"].values
            gap_obs = yy - pp
            dates_pos = dates_val = 0
            for u, g in sub.groupby(sub["date"].astype(str)):
                if len(g) >= 3:
                    dates_val += 1
                    dates_pos += int((g["y"] - g["price"]).mean() >= 0)
            rec = {"phase": tag, "source": src, "rule": rname, "n": int(len(sub)),
                   "dates": int(sub["date"].nunique()), "games": int(sub["game"].nunique()),
                   "hit": float(yy.mean()), "price_mean": float(pp.mean()),
                   "pred_mean": float(np.nanmean(pv[m])),
                   "gap_hit_minus_price": float(gap_obs.mean()),
                   "p_cons_gap": cons_p(gap_obs, sub) if tag == "discovery" else float("nan"),
                   "brier_pred": float(np.mean((np.clip(pv[m], .001, .999) - yy) ** 2)),
                   "brier_price": float(np.mean((clip_p(pp) - yy) ** 2)),
                   "d_brier_vs_price": float(np.mean((clip_p(pp) - yy) ** 2) - np.mean((np.clip(pv[m], .001, .999) - yy) ** 2)),
                   "date_pos_frac_n3": float(dates_pos / dates_val) if dates_val else float("nan"),
                   "date_valid_n3": int(dates_val)}
            rows.append(rec)
    led = pd.DataFrame(rows)
    led["family"] = "screens"
    if tag == "discovery" and "p_cons_gap" in led:
        led["bh_q_gap"] = bh_qvalues(led["p_cons_gap"].values)
        led["bonf05_gap"] = led["p_cons_gap"] <= 0.05 / max(len(led), 1)
        led["disc_candidate"] = ((led["bh_q_gap"] <= 0.10) & (led["gap_hit_minus_price"] > 0)
                                 & (led["n"] >= 50) & (led["dates"] >= 5)
                                 & (led["date_pos_frac_n3"] >= 0.60))
    return led


# ------------------------------------------------------------------ diagnostics
def diagnostics_nfl(real, kalshi, fs, A_disc, B_disc):
    diag = {}
    # real price strata decomposition
    rows = []
    strata = [
        ("all_pregame", B_disc),
        ("band80_95", B_disc[(B_disc.price >= .80) & (B_disc.price < .95)]),
        ("band80_85", B_disc[(B_disc.price >= .80) & (B_disc.price < .85)]),
        ("band85_95", B_disc[(B_disc.price >= .85) & (B_disc.price < .95)]),
        ("band85_95_protfalse", B_disc[(B_disc.price >= .85) & (B_disc.price < .95) & (~B_disc.prot)]),
        ("band80_95_protfalse", B_disc[(B_disc.price >= .80) & (B_disc.price < .95) & (~B_disc.prot)]),
        ("band80_95_prot", B_disc[(B_disc.price >= .80) & (B_disc.price < .95) & (B_disc.prot)]),
    ]
    for nm, s in strata:
        if len(s) == 0:
            continue
        y = s["y"].values; p = s["price"].values
        b0 = np.mean((p - y) ** 2)
        best_w = max([(w, b0 - np.mean((sigmoid((1 - w) * logit(p)) - y) ** 2))
                      for w in [0.01, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15, 0.25]],
                     key=lambda t: t[1])
        best_b = max([(b, b0 - np.mean((sigmoid(logit(p) + b) - y) ** 2))
                      for b in [-0.4, -0.3, -0.2, -0.1, -0.05, 0.05, 0.1]],
                     key=lambda t: t[1])
        rows.append({"stratum": nm, "n": int(len(s)), "dates": int(s.date.nunique()),
                     "games": int(s.game.nunique()), "hit": float(y.mean()),
                     "price_mean": float(p.mean()), "gap": float(y.mean() - p.mean()),
                     "brier_price": float(b0),
                     "best_shrink_w": best_w[0], "shrink_gain_oracle": float(best_w[1]),
                     "best_shift_b": best_b[0], "shift_gain_oracle": float(best_b[1])})
    pd.DataFrame(rows).to_csv(OUT / "stratum_decomposition.csv", index=False)
    diag["stratum_decomposition"] = rows

    # R1 replication diagnostic: LODO temp MLE on pregame price (R1 B temp_mle_price)
    from scipy.optimize import minimize_scalar as ms
    def fit_T(p, y):
        lp = logit(p)
        def nll(T):
            q = np.clip(sigmoid(lp / T), 1e-9, 1 - 1e-9)
            return -float(np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))
        r = ms(nll, bounds=(0.25, 4.0), method="bounded", options={"xatol": 1e-3})
        return float(r.x)
    d = B_disc.copy()
    pv = np.full(len(d), np.nan)
    dates = d["date"].astype(str).values
    for u in sorted(pd.unique(dates)):
        tr = d[dates != u]; ev = np.where(dates == u)[0]
        if len(tr) < 20 or not (0 < tr["y"].sum() < len(tr)):
            continue
        T = fit_T(tr["price"].values, tr["y"].values.astype(float))
        pv[ev] = sigmoid(logit(d.iloc[ev]["price"].values) / T)
    rt = []
    for nm, m in [
        ("all", np.ones(len(d), bool)),
        ("band80_95", (d.price.values >= .80) & (d.price.values < .95)),
        ("band85_95", (d.price.values >= .85) & (d.price.values < .95)),
        ("band80_95_protfalse", (d.price.values >= .80) & (d.price.values < .95) & (~d.prot.values)),
        ("band85_95_protfalse", (d.price.values >= .85) & (d.price.values < .95) & (~d.prot.values)),
    ]:
        mm = m & np.isfinite(pv)
        s = d.loc[mm]
        y = s["y"].values.astype(float); p = s["price"].values
        dv = pv[mm]
        dd = (p - y) ** 2 - (dv - y) ** 2
        pos = val = 0
        for u in pd.unique(s["date"].astype(str).values):
            uu = s["date"].astype(str).values == u
            if uu.sum() >= 10:
                val += 1; pos += int(dd[uu].mean() > 0)
        rt.append({"slice": nm, "n": int(mm.sum()), "d_brier_vs_price": float(dd.mean()),
                   "p_cons_price": cons_p(dd, s), "dates_pos_n10": pos, "dates_valid_n10": val})
    diag["r1_temp_mle_price_replication_lodo"] = rt
    pd.DataFrame(rt).to_csv(OUT / "rt_r1_temp_mle_price_strata.csv", index=False)

    # Kalshi quote side + calibration stats
    kn = kalshi.copy()
    quote = []
    for q in ["bid", "mid", "ask"]:
        y = kn["y"].values; p = kn[q].values
        b0 = np.mean((p - y) ** 2)
        best_w = max([(w, b0 - np.mean((sigmoid((1 - w) * logit(p)) - y) ** 2))
                      for w in [0.01, 0.02, 0.05, 0.10]], key=lambda t: t[1])
        quote.append({"quote": q, "n": int(len(kn)), "mean": float(p.mean()),
                      "hit": float(y.mean()), "hit_minus_quote": float(y.mean() - p.mean()),
                      "brier": float(b0), "best_shrink_w": best_w[0],
                      "shrink_gain_oracle": float(best_w[1])})
    diag["kalshi_quote_sides"] = quote
    pd.DataFrame(quote).to_csv(OUT / "kalshi_quote_sides.csv", index=False)

    # reliability ECE + slope for each universe base
    def rel(y, p):
        p = clip_p(p); y = np.asarray(y, float)
        bins = np.quantile(p, np.linspace(0, 1, 11)); bins[0] -= 1e-9; bins[-1] += 1e-9
        ece = 0.0
        for i in range(10):
            m = (p >= bins[i]) & (p < bins[i + 1])
            if m.sum():
                ece += m.mean() * abs(p[m].mean() - y[m].mean())
        r = _lr(logit(p).reshape(-1, 1), y, C=1e6)
        slope = r[0][0] if r else float("nan")
        inter = r[1] if r else float("nan")
        return {"ece_decile": float(ece), "slope": float(slope), "intercept": float(inter)}
    diag["reliability"] = {
        "A_model_p": rel(A_disc["y"], A_disc["model_p"]),
        "B_price": rel(B_disc["y"], B_disc["price"]),
        "C_ask": rel(kn["y"], kn["ask"]),
        "D_fair": rel(fs["y"], fs["p_fair"]),
    }
    # band reliability for A model rows by price
    rows = []
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        m = (A_disc["price"] >= lo) & (A_disc["price"] < hi)
        if m.sum():
            s = A_disc.loc[m]
            rows.append({"band": f"{lo:.2f}-{hi:.2f}", "n": int(len(s)),
                         "hit": float(s["y"].mean()),
                         "model_mean": float(s["model_p"].mean()),
                         "price_mean": float(s["price"].mean())})
    diag["A_model_band_reliability"] = rows
    return diag


# ------------------------------------------------------------------ discovery
def discovery_phase():
    summary = {"phase": "discovery", "holdout_start": HOLDOUT_START, "seed": SEED}
    frozen = {"phase_created": "discovery_R1_refill2", "holdout_start": HOLDOUT_START,
              "sport": "NFL", "universes": {}}
    real = prep_real()
    kalshi = prep_kalshi()
    fs = prep_fs()
    A = real[(real["is_holdout"] == 0) & real["model_p_num"].notna()].copy()
    A["model_p"] = A["model_p_num"].astype(float)
    B = real[(real["is_holdout"] == 0) & (real["live_seg"] != "live")].copy()
    B["price"] = B["price"].astype(float)
    C = kalshi.copy()
    D = fs.copy()
    C["p_ask"] = C["ask"].astype(float)
    D["p_fair"] = D["p_fair"].astype(float)

    A_specs = FIXED_SPECS + FITTED_SPECS + A_EXTRA_SPECS
    B_specs = FIXED_SPECS + FITTED_SPECS
    C_specs = FIXED_SPECS + FITTED_SPECS
    D_specs = FIXED_SPECS + FITTED_SPECS

    all_led = []
    all_refs = []
    stores = {}

    # A model (LODO + WF4)
    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(A, "model_p", A_specs, "A_model", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"a_model_{scheme}_ledger.csv", index=False)
        stores[("A", scheme)] = (led, preds, masks, d)
    frozen["universes"]["A_model"] = {
        "base_col": "model_p", "specs": [{"id": s, "spec": sp} for s, sp in A_specs],
        "maps": {sid: fit_params(sp, A.assign(p=A["model_p"])) for sid, sp in A_specs}}
    summary["A_disc_model_rows"] = int(len(A)); summary["A_disc_dates"] = int(A.date.nunique())
    summary["A_disc_games"] = int(A.game.nunique())
    for sname, m in slice_masks("A_model", A).items():
        summary[f"A_slice_{sname}"] = int(m.sum())

    # B price (LODO + WF4)
    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(B, "price", B_specs, "B_price", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"b_price_{scheme}_ledger.csv", index=False)
        stores[("B", scheme)] = (led, preds, masks, d)
    frozen["universes"]["B_price"] = {
        "base_col": "price", "specs": [{"id": s, "spec": sp} for s, sp in B_specs],
        "maps": {sid: fit_params(sp, B.assign(p=B["price"])) for sid, sp in B_specs}}
    summary["B_disc_pre_rows"] = int(len(B)); summary["B_disc_dates"] = int(B.date.nunique())
    summary["B_disc_games"] = int(B.game.nunique())
    for sname, m in slice_masks("B_price", B).items():
        summary[f"B_slice_{sname}"] = int(m.sum())

    # C ask (LODO + WF4)
    for scheme in ["lodo", "wf4"]:
        led, refs, preds, masks, d = run_universe(C, "p_ask", C_specs, "C_kalshi85", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"c_kalshi85_{scheme}_ledger.csv", index=False)
        stores[("C", scheme)] = (led, preds, masks, d)
    frozen["universes"]["C_kalshi85"] = {
        "base_col": "p_ask", "specs": [{"id": s, "spec": sp} for s, sp in C_specs],
        "maps": {sid: fit_params(sp, C.assign(p=C["p_ask"])) for sid, sp in C_specs}}
    # C quote sides bid/mid (LODO only)
    for q in ["bid", "mid"]:
        Cq = C[C[q].notna()].copy()
        Cq["price"] = Cq["ask"].astype(float)
        led, refs, preds, masks, d = run_universe(Cq, q, C_QUOTE_SPECS, f"C_kalshi85_{q}", "lodo")
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"c_kalshi85_{q}_lodo_ledger.csv", index=False)
        frozen["universes"][f"C_kalshi85_{q}"] = {
            "base_col": q, "specs": [{"id": s, "spec": sp} for s, sp in C_QUOTE_SPECS],
            "maps": {sid: fit_params(sp, Cq.assign(p=Cq[q])) for sid, sp in C_QUOTE_SPECS}}
    summary["C_n"] = int(len(C)); summary["C_dates"] = int(C.date.nunique())
    summary["C_games"] = int(C.game.nunique()); summary["C_date_max"] = str(C.date.max())
    for sname, m in slice_masks("C_kalshi85", C).items():
        summary[f"C_slice_{sname}"] = int(m.sum())

    # D historical real-vig fair (TB10)
    led, refs, preds, masks, d = run_universe(D, "p_fair", D_specs, "D_hist_fair", "tb10")
    all_led.append(led); all_refs += refs
    led.to_csv(OUT / "d_histfair_tb10_ledger.csv", index=False)
    stores[("D", "tb10")] = (led, preds, masks, d)
    frozen["universes"]["D_hist_fair"] = {
        "base_col": "p_fair", "specs": [{"id": s, "spec": sp} for s, sp in D_specs],
        "maps": {sid: fit_params(sp, D.assign(p=D["p_fair"])) for sid, sp in D_specs}}
    summary["D_n"] = int(len(D)); summary["D_dates"] = int(D.date.nunique())
    summary["D_games"] = int(D.game.nunique())
    summary["D_ask_minus_fair"] = float((D["price"] - D["p_fair"]).mean())
    for sname, m in slice_masks("D_hist_fair", D).items():
        summary[f"D_slice_{sname}"] = int(m.sum())

    # screens S on A LODO (band restricted)
    ledA, predsA, masksA, dA = stores[("A", "lodo")]
    pv_tilt = predsA["fit_residual_tilt"].copy()
    pv_raw = dA["p"].values.astype(float)
    ev_mask = masksA["fit_residual_tilt"] & np.isfinite(pv_raw)
    ev = dA.loc[ev_mask].reset_index(drop=True)
    src = {"raw_model_p": pv_raw[ev_mask], "residual_tilt_lodo": pv_tilt[ev_mask]}
    led_s = screens_eval(ev, src, "discovery")
    led_s.to_csv(OUT / "screens_band_discovery.csv", index=False)
    all_led.append(led_s.rename(columns={"d_brier_vs_price": "d_brier_vs_price"}))

    led_all = pd.concat([x for x in all_led if len(x)], ignore_index=True)
    # global BH sensitivity across all tests in ledger
    led_all["bh_q_global_raw"] = bh_qvalues(led_all["p_cons_raw"].values)
    led_all["bh_q_global_price"] = bh_qvalues(led_all["p_cons_price"].values)
    led_all.to_csv(OUT / "variant_ledger_discovery.csv", index=False)
    pd.DataFrame(all_refs).to_csv(OUT / "references_discovery.csv", index=False)

    diag = diagnostics_nfl(real, kalshi, fs, A, B)
    (OUT / "diagnostics.json").write_text(json.dumps(diag, indent=1, default=float))
    (OUT / "frozen_maps_r2.json").write_text(json.dumps(frozen, indent=1, default=float))

    # summary stats
    vc = {}
    for fam, g in led_all.groupby("family"):
        vc[fam] = {"variants": int(g["variant_id"].nunique()) if "variant_id" in g else 0, "tests": int(len(g)),
                   "bh_pass_raw": int((pd.to_numeric(g["bh_q_raw"], errors="coerce") <= 0.10).sum()) if "bh_q_raw" in g else 0,
                   "bh_pass_price": int((pd.to_numeric(g["bh_q_price"], errors="coerce") <= 0.10).sum()) if "bh_q_price" in g else 0,
                   "bonf05_raw": int(pd.to_numeric(g["bonf05_raw"], errors="coerce").fillna(0).astype(bool).sum()) if "bonf05_raw" in g else 0,
                   "candidates": int((g["disc_candidate"] == True).sum()) if "disc_candidate" in g else 0}
    summary["variant_counts"] = vc
    summary["total_variants"] = int(sum(v["variants"] for k, v in vc.items() if k != "screens"))
    summary["total_tests"] = int(len(led_all))
    summary["global_bh_raw_pass"] = int((led_all["bh_q_global_raw"] <= 0.10).sum())
    summary["global_bh_price_pass"] = int((led_all["bh_q_global_price"] <= 0.10).sum())
    # top calibration results per family/scheme
    top = {}
    for (fam, sch), g in led_all[~led_all["family"].str.startswith("screens")].groupby(["family", "scheme"]):
        g2 = g.sort_values("d_brier_vs_price", ascending=False).head(5)
        top[f"{fam}|{sch}"] = g2[["slice", "variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price",
                                   "p_cons_raw", "p_cons_price", "bh_q_raw", "bh_q_price",
                                   "fold_stable_raw", "fold_stable_price", "disc_candidate"]].to_dict("records")
    summary["top5_vs_price"] = top
    summary["candidate_variants"] = led_all[led_all["disc_candidate"] == True][["family", "scheme", "slice", "variant_id"]].to_dict("records") if "disc_candidate" in led_all else []
    summary["screens_candidates"] = led_s[led_s.get("disc_candidate", False) == True][["source", "rule"]].to_dict("records") if "disc_candidate" in led_s else []
    (OUT / "discovery_summary_r2.json").write_text(json.dumps(summary, indent=1, default=float))
    print("DISCOVERY_DONE", json.dumps({k: summary[k] for k in ["A_disc_model_rows", "B_disc_pre_rows", "C_n", "D_n",
                                                               "total_variants", "total_tests", "variant_counts",
                                                               "candidate_variants", "screens_candidates"]}, default=float)[:3000])
    print("DIAG_REL", json.dumps(diag["reliability"], default=float)[:1200])
    print("STRATA", json.dumps(diag["stratum_decomposition"], default=float)[:2000])


# ------------------------------------------------------------------ holdout
def holdout_phase():
    frozen = json.loads((OUT / "frozen_maps_r2.json").read_text())
    real = prep_real()
    rows = []
    # A model holdout
    hA = real[(real["is_holdout"] == 1) & real["model_p_num"].notna()].copy()
    hA["model_p"] = hA["model_p_num"].astype(float)
    hA["p"] = hA["model_p"].astype(float)
    uni = frozen["universes"]["A_model"]
    src_h = {"raw_model_p": hA["p"].values.astype(float)}
    for item in uni["specs"]:
        sid = item["id"]; mp = uni["maps"][sid]
        if mp is None:
            continue
        pv = apply_params(mp, hA)
        if sid == "fit_residual_tilt":
            src_h["residual_tilt_frozen"] = pv
        for sname, m in slice_masks("A_model", hA).items():
            if m.sum() == 0:
                continue
            sub = hA.loc[m].reset_index(drop=True)
            rec = {"family": "A_model", "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv[m], sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    # B price holdout
    hB = real[(real["is_holdout"] == 1) & (real["live_seg"] != "live")].copy()
    hB["p"] = hB["price"].astype(float)
    uniB = frozen["universes"]["B_price"]
    for item in uniB["specs"]:
        sid = item["id"]; mp = uniB["maps"][sid]
        if mp is None:
            continue
        pv = apply_params(mp, hB)
        for sname, m in slice_masks("B_price", hB).items():
            if m.sum() == 0:
                continue
            sub = hB.loc[m].reset_index(drop=True)
            rec = {"family": "B_price", "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv[m], sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    led = pd.DataFrame(rows)
    led.to_csv(OUT / "holdout_ledger_r2.csv", index=False)
    # screens holdout
    srows = []
    hA_rows = hA.copy()
    mfin = np.isfinite(hA_rows["p"].values)
    src = {"raw_model_p": hA_rows["p"].values.astype(float)}
    if "residual_tilt_frozen" in src_h:
        src["residual_tilt_frozen"] = src_h["residual_tilt_frozen"]
    led_s = screens_eval(hA_rows, src, "holdout")
    led_s.to_csv(OUT / "screens_band_holdout.csv", index=False)
    summary = {
        "A_holdout_model_rows": int(len(hA)), "B_holdout_pre_rows": int(len(hB)),
        "A_holdout_dates": int(hA.date.nunique()), "A_holdout_games": int(hA.game.nunique()),
        "B_holdout_dates": int(hB.date.nunique()), "B_holdout_games": int(hB.game.nunique()),
        "holdout_ledger_rows": int(len(led)),
        "A_reference": {
            "raw_brier": float(np.mean((hA["y"] - hA["p"]) ** 2)),
            "price_brier": float(np.mean((hA["y"].clip(upper=1) - hA["price"]) ** 2)),
            "hit": float(hA["y"].mean()), "price_mean": float(hA["price"].mean()),
        },
        "B_reference": {
            "hit": float(hB["y"].mean()), "price_mean": float(hB["price"].mean()),
            "brier_price": float(np.mean((hB["y"] - hB["price"]) ** 2)),
        },
    }
    (OUT / "holdout_summary_r2.json").write_text(json.dumps(summary, indent=1, default=float))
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
