#!/usr/bin/env python3
"""FBQ-252 step 2: NHL vs NBA (and NFL) passive-maker adverse-selection regime split.

Research only. Consumes fbq252_work/pairs_all.parquet (built by fbq252_build_panel.py
from read-only odds_hist.db + read-only fs_parlay_legs.parquet). Writes only under
research/freebuff_runs/.

Conventions
- Entry = latest quote in an entry window; late = latest pre-tip quote (mtt<60).
- Raw implied prob (FBQ-217 convention) is the reference price p0 = p_entry.
- Maker limit L = p0 - off/100; fill iff p_late <= L (FBQ-217 proxy). off 0 fills all.
- Markout (close - limit) in cents; adverse when negative.
- Realized ROI uses settled outcomes y (matched rows only): maker profit
  y - L - fee_m(L) on fills; taker (same quotes) y - p0 - fee_t(p0).
- Exact fees: maker ceil(0.0175 p(1-p) 100)/100, taker ceil(0.07 p(1-p) 100)/100.
- Spec net advantage = fee_savings_c + conditional_markout_c (markout-based proxy).
- Clustered bootstrap (B=1000) over date and gid clusters; one-sided p = P(diff<=0).
- BH and Holm across all tested cell-level hypotheses.
"""
import datetime as dt
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
WORK = HERE / "fbq252_work"
OUT_JSON = HERE / "fbq252_nhl_vs_nba_passive_maker_adverse_selection.json"
OUT_MD = HERE / "fbq252_nhl_vs_nba_passive_maker_adverse_selection.md"
SEED = 20261222
B = 1000
SPORTS = ["NBA", "NHL", "NFL"]
BANDS = [(0.35, 0.50), (0.50, 0.65), (0.65, 0.80), (0.80, 0.95)]
REG_BAND = (0.40, 0.75)
TIP_ORDER = ["T0_60-120", "T1_120-360", "T2_360-720", "T3_720+"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FEATS = ["p_entry", "nv_entry", "n_books", "p_std", "sr_gap", "vel_c", "mtt_entry", "line_r"]


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.0175 * p * (1 - p) * 100 - 1e-9) / 100.0


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100.0


def bh(p):
    p = np.asarray(p, float)
    m = len(p)
    if m == 0:
        return p
    o = np.argsort(p)
    r = p[o] * m / np.arange(1, m + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    out = np.empty(m)
    out[o] = np.clip(r, 0, 1)
    return out


def holm(p):
    p = np.asarray(p, float)
    m = len(p)
    if m == 0:
        return p
    o = np.argsort(p)
    adj = np.maximum.accumulate((m - np.arange(m)) * p[o])
    out = np.empty(m)
    out[o] = np.clip(adj, 0, 1)
    return out


class CB:
    """Cluster bootstrap over a fixed set of rows; weights per draw are shared across cells."""

    def __init__(self, keys, seed):
        codes, uniq = pd.factorize(pd.Series(keys).astype(str).to_numpy())
        self.codes = codes.astype(np.int64)
        self.nc = len(uniq)
        rng = np.random.default_rng(seed)
        draws = rng.integers(0, self.nc, size=(B, self.nc))
        W = np.zeros((B, self.nc))
        for b in range(B):
            W[b] = np.bincount(draws[b], minlength=self.nc)
        self.W = W

    def sums(self, vals, mask):
        v = np.where(mask, np.asarray(vals, float), 0.0)
        return self.W @ np.bincount(self.codes, weights=v, minlength=self.nc)

    def ratio(self, num, den, mask):
        n = self.sums(num, mask)
        d = self.sums(den, mask)
        out = np.full(B, np.nan)
        ok = d > 0
        out[ok] = n[ok] / d[ok]
        return out


def ci(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def p_le0(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    return float((np.sum(d <= 0) + 1) / (len(d) + 1))


def band_label(p):
    for lo, hi in BANDS:
        if lo <= p < hi or (hi == 0.95 and lo <= p <= hi):
            return f"[{lo:.2f},{hi:.2f})"
    return None


# ---------------------------------------------------------------------------
# load + derive per-pair quantities
# ---------------------------------------------------------------------------
m = pd.read_parquet(WORK / "pairs_all.parquet")
m = m[m.p_entry.between(0.01, 0.99) & m.p_late.notna()].copy()
m["band"] = m.p_entry.map(band_label)
m["tox"] = ((m.nv_late - m.nv_entry) < -0.02).astype(int)
m["tip"] = m.tip_bucket
m["fill_0"] = True
for off in (1, 2):
    L = np.clip(m.p_entry - off / 100.0, 0.01, 0.99)
    m[f"L{off}"] = L
    m[f"fill_{off}"] = m.p_late <= L + 1e-12
    m[f"mk_{off}"] = 100.0 * (m.p_late - L)
m["mk_0"] = 100.0 * (m.p_late - m.p_entry)
m["fee_m1"] = maker_fee(m.L1)
m["fee_t0"] = taker_fee(m.p_entry)
m["fee_save1_c"] = 100.0 * (m.fee_t0 - m.fee_m1)
m["has_out"] = m.y_over.notna()
m["y"] = np.where(m.side == "over", m.y_over, 1 - m.y_over)
m["y"] = m["y"].where(m.has_out)
# realized profits per contract (matched only)
for off in (1, 2):
    L = m[f"L{off}"]
    fm = maker_fee(L)
    m[f"pm_{off}"] = m.y - L - fm
    m[f"cm_{off}"] = L + fm
m["pt"] = m.y - m.p_entry - m.fee_t0
m["ct"] = m.p_entry + m.fee_t0
m["gid_s"] = m.gid.astype(str)
m["date_s"] = m.date.astype(str)
season_counts = m.groupby(["sport", "season_odds"]).size().rename("n").reset_index()

log = {"n_pairs_total": int(len(m)), "n_matched": int(m.has_out.sum())}

# ---------------------------------------------------------------------------
# A. Replication of FBQ-217 early->late markout (band 0.45-0.80, raw implied)
# ---------------------------------------------------------------------------
rep = []
for sp in ["NBA", "NHL", "NFL"]:
    x = m[(m.sport == sp) & (m.entry_window == "early") & m.p_entry.between(0.45, 0.80)]
    f1 = x[x.fill_1]
    rep.append({"sport": sp, "n_pairs": int(len(x)), "fill_off1": float(x.fill_1.mean()) if len(x) else None,
                "n_fill_off1": int(x.fill_1.sum()),
                "cond_markout_off1_c": float(f1.mk_1.mean()) if len(f1) else None})
fbq217_ref = {"NBA": {"n_pairs": 5061, "fill_off1": 0.3233, "n_fill_off1": 1636, "cond_markout_off1_c": -2.202},
              "NHL": {"n_pairs": 2786, "fill_off1": 0.1371, "n_fill_off1": 382, "cond_markout_off1_c": -1.188},
              "NFL": {"n_pairs": 7186, "fill_off1": 0.1980, "n_fill_off1": 1423, "cond_markout_off1_c": -1.485}}
log["replication_fbq217_early_late_0.45_0.80"] = {"this_study": rep, "fbq217_reported": fbq217_ref}

# ---------------------------------------------------------------------------
# B. Sport x market x band x tip-bucket markout decomposition (all pairs)
# ---------------------------------------------------------------------------
def summarize_markout(x, cb_date, mask):
    n = int(mask.sum())
    if n == 0:
        return None
    out = {"n_pairs": n, "tox_rate": float(x.tox[mask].mean())}
    for off in (1, 2):
        f = (x[f"fill_{off}"] & mask).to_numpy()
        out[f"fill_off{off}"] = float(f.sum() / n)
        out[f"n_fill_off{off}"] = int(f.sum())
        out[f"cond_markout_off{off}_c"] = float(x.loc[f, f"mk_{off}"].mean()) if f.any() else None
        # conditional mean = sum(mk*fill)/sum(fill) via cluster-bootstrap draws
        num = cb_date.sums(np.where(f, x[f"mk_{off}"].to_numpy(), 0.0), mask)
        den = cb_date.sums(f.astype(float), mask)
        cm = np.full(B, np.nan)
        ok = den > 0
        cm[ok] = num[ok] / den[ok]
        out[f"cond_markout_off{off}_ci_date"] = ci(cm)
    fsv = x["fee_save1_c"].to_numpy()
    f1 = (x.fill_1 & mask).to_numpy()
    out["fee_savings_off1_c"] = float(fsv[f1].mean()) if f1.any() else None
    out["net_advantage_off1_c"] = (out["fee_savings_off1_c"] + out["cond_markout_off1_c"]
                                   if out["fee_savings_off1_c"] is not None and out["cond_markout_off1_c"] is not None else None)
    num = cb_date.sums(np.where(f1, fsv + x["mk_1"].to_numpy(), 0.0), mask)
    den = cb_date.sums(f1.astype(float), mask)
    net = np.full(B, np.nan)
    ok = den > 0
    net[ok] = num[ok] / den[ok]
    out["net_advantage_off1_ci_date"] = ci(net)
    out["p_net_le0_date"] = p_le0(net)
    out["mean_p_entry"] = float(x.p_entry[mask].mean())
    out["mean_fee_gap_off1_c_full"] = float(100.0 * (x.fee_t0 - x.fee_m1)[mask].mean())
    return out


cb_all_date = CB(m.date_s.to_numpy(), SEED + 1)
decomp = []
for sp in SPORTS:
    for mk_ in sorted(m[m.sport == sp].mkt.unique()):
        for band in [f"[{lo:.2f},{hi:.2f})" for lo, hi in BANDS]:
            for tip in TIP_ORDER:
                mask = ((m.sport == sp) & (m.mkt == mk_) & (m.band == band) & (m.tip == tip)).to_numpy()
                s = summarize_markout(m, cb_all_date, mask)
                if s:
                    decomp.append({"sport": sp, "market": mk_, "band": band, "tip_bucket": tip, **s})
# sport x band x tip (pooled markets) and sport x band (pooled)
sport_band = []
for sp in SPORTS:
    for band in [f"[{lo:.2f},{hi:.2f})" for lo, hi in BANDS]:
        mask = ((m.sport == sp) & (m.band == band)).to_numpy()
        s = summarize_markout(m, cb_all_date, mask)
        if s:
            sport_band.append({"sport": sp, "band": band, **s})
sport_tip = []
for sp in SPORTS:
    for tip in TIP_ORDER:
        mask = ((m.sport == sp) & (m.tip == tip)).to_numpy()
        s = summarize_markout(m, cb_all_date, mask)
        if s:
            sport_tip.append({"sport": sp, "tip_bucket": tip, **s})
# regime cell used by hypothesis (NHL + NFL, p in [0.40,0.75])
reg_mask = ((m.sport.isin(["NHL", "NFL"])) & m.p_entry.between(REG_BAND[0], REG_BAND[1])).to_numpy()
regime_sum = summarize_markout(m, cb_all_date, reg_mask)
log["markout_decomposition_rows"] = len(decomp)

# ---------------------------------------------------------------------------
# C. Walk-forward toxicity predictor (per sport), trained on training seasons only
# ---------------------------------------------------------------------------
def design(df, cols_cat_levels):
    X = df[FEATS].astype(float).copy()
    X["p_range"] = (df["p_max"] - df["p_min"]).astype(float)
    X["sr_missing"] = X["sr_gap"].isna().astype(float)
    X["vel_missing"] = X["vel_c"].isna().astype(float)
    cat = pd.get_dummies(df["mkt"].astype(str), prefix="mkt")
    for lev in cols_cat_levels:
        if lev not in cat.columns:
            cat[lev] = 0.0
    cat = cat[cols_cat_levels].astype(float)
    return pd.concat([X.reset_index(drop=True), cat.reset_index(drop=True)], axis=1)


FEAT_FULL = FEATS + ["p_range", "mkt"]
pred_rows = {}
model_info = {}
for sp in SPORTS:
    for fold in FOLDS:
        tr = m[(m.sport == sp) & m.season_odds.isin(fold["train"]) & m.tox.notna()].copy()
        te = m[(m.sport == sp) & (m.season_odds == fold["test"])].copy()
        key = (sp, fold["name"])
        info = {"n_train": int(len(tr)), "n_train_pos": int(tr.tox.sum()), "n_test": int(len(te)),
                "n_test_pos": int(te.tox.sum()) if len(te) else 0}
        estimable = len(tr) >= 50 and tr.tox.sum() >= 10 and len(te) > 0 and tr.tox.nunique() == 2
        info["estimable"] = bool(estimable)
        if not estimable:
            info["reason"] = ("no training pairs in " + ",".join(fold["train"]) if len(tr) == 0 else
                              f"train n={len(tr)} pos={int(tr.tox.sum())} below minimum (n>=50, pos>=10)")
            model_info[key] = info
            continue
        cats = sorted(set(pd.get_dummies(tr["mkt"].astype(str), prefix="mkt").columns))
        Xtr = design(tr, cats)
        Xte = design(te, cats)
        imp = SimpleImputer(strategy="median").fit(Xtr)
        Xtr_i = imp.transform(Xtr)
        Xte_i = imp.transform(Xte)
        sc = StandardScaler().fit(Xtr_i)
        clf = LogisticRegression(C=0.2, class_weight="balanced", max_iter=5000)
        clf.fit(sc.transform(Xtr_i), tr.tox.to_numpy())
        s_tr = clf.predict_proba(sc.transform(Xtr_i))[:, 1]
        s_te = clf.predict_proba(sc.transform(Xte_i))[:, 1]
        info["auc_test"] = float(roc_auc_score(te.tox.to_numpy(), s_te)) if te.tox.nunique() == 2 else None
        info["train_quantiles"] = {str(q): float(np.quantile(s_tr, q)) for q in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]}
        te = te.assign(score=s_te)
        # decile of test score using TRAIN cut-points (zero-refit)
        cuts = np.quantile(s_tr, np.linspace(0.1, 0.9, 9))
        te["tox_decile"] = np.searchsorted(cuts, s_te, side="right") + 1
        te["fold"] = fold["name"]
        pred_rows[key] = te
        model_info[key] = info

# combine predicted rows
pred = pd.concat(pred_rows.values(), ignore_index=True) if pred_rows else pd.DataFrame()
log["model_info"] = {f"{k[0]}|{k[1]}": v for k, v in model_info.items()}

# ---------------------------------------------------------------------------
# D. Filter evaluation (cancel top 30/50/70% predicted toxic) on estimable folds
# ---------------------------------------------------------------------------
def roi_stats(x, mask_fill, off):
    pm = x[f"pm_{off}"].to_numpy()
    cm = x[f"cm_{off}"].to_numpy()
    pt = x["pt"].to_numpy()
    ct = x["ct"].to_numpy()
    f = mask_fill
    if f.sum() == 0:
        return None
    return {"n_fill": int(f.sum()),
            "maker_roi": float(pm[f].sum() / cm[f].sum()),
            "taker_roi_same_quotes": float(pt[f].sum() / ct[f].sum()),
            "maker_minus_taker": float(pm[f].sum() / cm[f].sum() - pt[f].sum() / ct[f].sum())}


def boot_roi(x, mask_quotes, off, cb_d, cb_g):
    """mask_quotes: quote-level selection (matched rows). Returns CIs & p-values for maker, taker, diff."""
    f = mask_quotes & x[f"fill_{off}"].to_numpy()
    out = {}
    if f.sum() == 0:
        return out
    pm = x[f"pm_{off}"].to_numpy()
    cmv = x[f"cm_{off}"].to_numpy()
    pt = x["pt"].to_numpy()
    ct = x["ct"].to_numpy()
    for tag, cb in [("date", cb_d), ("gid", cb_g)]:
        rm = cb.ratio(pm, cmv, f)
        rt = cb.ratio(pt, ct, f)
        d = rm - rt
        out[f"maker_ci_{tag}"] = ci(rm)
        out[f"taker_ci_{tag}"] = ci(rt)
        out[f"diff_ci_{tag}"] = ci(d)
        out[f"p_diff_{tag}"] = p_le0(d)  # one-sided H0: maker - taker <= 0
        out[f"p_maker_{tag}"] = p_le0(rm)
    return out


def clean_nan(o):
    if isinstance(o, dict):
        return {str(k): clean_nan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_nan(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def build_cb_for_fold(x, name):
    xm = x[x.has_out].copy()
    off_seed = {"F1": 11, "F2": 31}[name]
    cb_d = CB(xm.date_s.to_numpy(), SEED + off_seed)
    cb_g = CB(xm.gid_s.to_numpy(), SEED + off_seed + 100)
    return xm, cb_d, cb_g


cells = []
filters = []
for fold in FOLDS:
    fn = fold["name"]
    xp = pred[pred.fold == fn] if len(pred) else pd.DataFrame()
    if len(xp) == 0:
        continue
    xm, cb_d, cb_g = build_cb_for_fold(xp, fn)
    # cell-level: sport x band x decile (matched, both offsets)
    for sp in SPORTS:
        for band in [f"[{lo:.2f},{hi:.2f})" for lo, hi in BANDS]:
            for dec in range(1, 11):
                mask = ((xm.sport == sp) & (xm.band == band) & (xm.tox_decile == dec)).to_numpy()
                for off in (1, 2):
                    fmask = mask & xm[f"fill_{off}"].to_numpy()
                    if fmask.sum() < 1:
                        continue
                    st = roi_stats(xm, fmask, off)
                    bt = boot_roi(xm, mask, off, cb_d, cb_g)
                    cells.append({"fold": fn, "sport": sp, "band": band, "tox_decile": dec, "off_c": off,
                                  "n_quotes": int(mask.sum()), "n_fill": st["n_fill"],
                                  "fill_rate": float(st["n_fill"] / max(mask.sum(), 1)),
                                  "maker_roi": st["maker_roi"], "taker_roi_same_quotes": st["taker_roi_same_quotes"],
                                  "maker_minus_taker": st["maker_minus_taker"], **bt,
                                  "eligible": bool(st["n_fill"] >= 20)})
    # filter evaluation per sport and per pooled NHL+NFL (quote-level, all band)
    for sp_set in [["NBA"], ["NHL"], ["NFL"], ["NHL", "NFL"]]:
        tag = "+".join(sp_set)
        sel = xm.sport.isin(sp_set).to_numpy()
        for pct in [30, 50, 70]:
            # keep quotes whose score < train quantile at (1-pct)
            keep = np.ones(len(xm), bool)
            for sp in sp_set:
                ms = (xm.sport == sp).to_numpy()
                if ms.sum() == 0:
                    continue
                # train-score quantile from model_info cache
                tq = model_info[(sp, fn)]["train_quantiles"]
                thr = tq[str(round(1 - pct / 100.0, 1))]
                keep[ms] = xm.score.to_numpy()[ms] < thr
            for off in (1,):
                base_f = sel & xm[f"fill_{off}"].to_numpy()
                kept_f = base_f & keep
                if base_f.sum() < 5 or kept_f.sum() < 5:
                    continue
                base = roi_stats(xm, base_f, off)
                kept = roi_stats(xm, kept_f, off)
                mk_base = xm.loc[base_f, f"mk_{off}"].mean()
                mk_kept = xm.loc[kept_f, f"mk_{off}"].mean()
                # delta ROI bootstrap (kept vs base) with paired draws
                d_roi_d = cb_d.ratio(xm[f"pm_{off}"].to_numpy(), xm[f"cm_{off}"].to_numpy(), kept_f) - \
                          cb_d.ratio(xm[f"pm_{off}"].to_numpy(), xm[f"cm_{off}"].to_numpy(), base_f)
                d_roi_g = cb_g.ratio(xm[f"pm_{off}"].to_numpy(), xm[f"cm_{off}"].to_numpy(), kept_f) - \
                          cb_g.ratio(xm[f"pm_{off}"].to_numpy(), xm[f"cm_{off}"].to_numpy(), base_f)
                filters.append({"fold": fn, "sports": tag, "cancel_top_pct": pct, "off_c": off,
                                "n_base_fill": int(base_f.sum()), "n_kept_fill": int(kept_f.sum()),
                                "maker_roi_base": base["maker_roi"], "maker_roi_kept": kept["maker_roi"],
                                "delta_roi": kept["maker_roi"] - base["maker_roi"],
                                "delta_roi_ci_date": ci(d_roi_d), "delta_roi_ci_gid": ci(d_roi_g),
                                "p_delta_gt0_date": p_le0(-d_roi_d), "p_delta_gt0_gid": p_le0(-d_roi_g),
                                "markout_base_c": float(mk_base), "markout_kept_c": float(mk_kept),
                                "taker_roi_same_quotes_kept": kept["taker_roi_same_quotes"]})

# ---------------------------------------------------------------------------
# E. Multiplicity (BH/Holm over cell-level gate tests), gate evaluation
# ---------------------------------------------------------------------------
cdf = pd.DataFrame(cells)
if len(cdf):
    cdf["p_gate"] = cdf[["p_diff_date", "p_diff_gid"]].max(axis=1)
    elig = cdf.eligible.to_numpy()
    q = np.full(len(cdf), np.nan)
    h = np.full(len(cdf), np.nan)
    if elig.any():
        q[elig] = bh(cdf.loc[elig, "p_gate"].to_numpy())
        h[elig] = holm(cdf.loc[elig, "p_gate"].to_numpy())
    cdf["q_bh"] = q
    cdf["p_holm"] = h
    cdf["diff_ci_lo_both"] = cdf.apply(lambda r: (r.diff_ci_date[0] or -9) > 0 and (r.diff_ci_gid[0] or -9) > 0, axis=1)
    cdf["gate_fold_pass"] = (cdf.maker_roi > 0) & cdf.diff_ci_lo_both & (cdf.q_bh <= 0.05) & cdf.eligible
    cells = cdf.to_dict(orient="records")  # write p_gate, q_bh, p_holm back into cell records
    passing = cdf[cdf.gate_fold_pass]
    fold_names = set(cdf.fold.unique())
else:
    passing = pd.DataFrame()
    fold_names = set()

both_folds = []
if len(cdf):
    for (sp, band, dec, off), g in cdf.groupby(["sport", "band", "tox_decile", "off_c"]):
        if set(g.fold) >= {"F1", "F2"} and g[g.fold.isin(["F1", "F2"])].gate_fold_pass.all():
            both_folds.append({"sport": sp, "band": band, "tox_decile": int(dec), "off_c": int(off)})

# filter-level multiplicity
fdf = pd.DataFrame(filters)
if len(fdf):
    fdf["q_bh_delta_date"] = bh(fdf.p_delta_gt0_date.to_numpy())
    fdf["holm_delta_date"] = holm(fdf.p_delta_gt0_date.to_numpy())

# ---------------------------------------------------------------------------
# F. Pre-specified hypothesis regime: NHL+NFL, p in [0.40,0.75], bottom-50% toxicity,
#    non-late posting window (tip T1..T3). Estimated on F2 (only estimable OOS fold).
# ---------------------------------------------------------------------------
regime = {"defined_on": "F2 (2025-26 test; predictor trained on 2024-25 only)"}
xp2 = pred[pred.fold == "F2"] if len(pred) else pd.DataFrame()
if len(xp2):
    xm2, cb2d, cb2g = build_cb_for_fold(xp2, "F2")
    rmask = (xm2.sport.isin(["NHL", "NFL"]) & xm2.p_entry.between(REG_BAND[0], REG_BAND[1]) &
             (xm2.tox_decile <= 5) & (xm2.tip != "T0_60-120")).to_numpy()
    rst = roi_stats(xm2, rmask & xm2.fill_1.to_numpy(), 1)
    rb = boot_roi(xm2, rmask, 1, cb2d, cb2g)
    regime.update({"n_quotes_matched": int(rmask.sum()), "n_fill_off1": rst["n_fill"] if rst else 0,
                   "maker_roi_off1": rst["maker_roi"] if rst else None,
                   "taker_roi_same_quotes": rst["taker_roi_same_quotes"] if rst else None,
                   "maker_minus_taker": rst["maker_minus_taker"] if rst else None, **rb})
    # markout-only net advantage on same quotes (spec formula, all rows incl unmatched)
    rall = ((m.sport.isin(["NHL", "NFL"])) & m.p_entry.between(REG_BAND[0], REG_BAND[1]) &
            (m.tip != "T0_60-120")).to_numpy()
    regime["markout_net_advantage_all_quotes_in_band_nonlate"] = summarize_markout(m, cb_all_date, rall)
    regime["n_quotes_markout_band_nonlate"] = int(rall.sum())

# ---------------------------------------------------------------------------
# G. Pre-spec forward secondary (zero-refit): 2026-27 quotes, no outcomes in pool
# ---------------------------------------------------------------------------
fwd = m[m.season_odds == "2026-27"]
fwd_info = {"n_quotes_markout_only": int(len(fwd)), "sports": fwd.sport.value_counts().to_dict(),
            "matched_outcomes": int(fwd.has_out.sum()),
            "note": "fs_parlay_legs ends 2026-04-16; no settled outcomes for 2026-27 -> markout only"}
fwd_real = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet", columns=["sport", "date", "hit", "ask"])
fwd_real = fwd_real[fwd_real.sport.isin(["NBA", "NHL"])]
fwd_info["fs_parlay_forward_legs_nba_nhl"] = {
    "n": int(len(fwd_real)), "date_min": str(fwd_real.date.min()), "date_max": str(fwd_real.date.max()),
    "hit_null_frac": float(fwd_real.hit.isna().mean()), "ask_null_frac": float(fwd_real.ask.isna().mean()),
    "used_for_roi": False,
    "reason": "forward legs carry no pre-quote early/late book quotes; cannot apply the markout-decomposed rule without look-ahead"}

# ---------------------------------------------------------------------------
# G2. Per-season unfiltered realized table (zero-refit; 2024-25 = F1 test, 2025-26 = F2 test)
#     Includes unselected taker ROI on all matched quotes to expose realized adverse selection.
# ---------------------------------------------------------------------------
season_tab = []
mm = m[m.has_out].copy()
for i, s in enumerate(["2024-25", "2025-26"]):
    ms = mm[mm.season_odds == s].reset_index(drop=True)
    if len(ms) == 0:
        continue
    cbx = CB(ms.date_s.to_numpy(), SEED + 500 + i)
    for sp in SPORTS:
        for label, bmask in [("all_bands", ms.p_entry.between(0.01, 0.99)),
                             ("p0.40-0.75", ms.p_entry.between(REG_BAND[0], REG_BAND[1]))]:
            sel = ((ms.sport == sp) & bmask).to_numpy()
            if sel.sum() < 30:
                continue
            fill = sel & ms.fill_1.to_numpy()
            rm = cbx.ratio(ms.pm_1.to_numpy(), ms.cm_1.to_numpy(), fill)
            rt = cbx.ratio(ms.pt.to_numpy(), ms.ct.to_numpy(), fill)
            ru = cbx.ratio(ms.pt.to_numpy(), ms.ct.to_numpy(), sel)
            season_tab.append({
                "season": s, "sport": sp, "price_band": label, "n_matched": int(sel.sum()),
                "fill_rate_off1": float(fill.sum() / sel.sum()), "n_fill_off1": int(fill.sum()),
                "maker_roi_filled": float(ms.pm_1[fill].sum() / ms.cm_1[fill].sum()) if fill.any() else None,
                "taker_roi_same_fills": float(ms.pt[fill].sum() / ms.ct[fill].sum()) if fill.any() else None,
                "taker_roi_all_matched_unselected": float(ms.pt[sel].sum() / ms.ct[sel].sum()),
                "maker_roi_ci_date": ci(rm), "taker_roi_same_fills_ci_date": ci(rt),
                "taker_roi_all_ci_date": ci(ru),
                "p_maker_roi_le0_date": p_le0(rm),
                "cond_markout_off1_c": float(ms.mk_1[fill].mean()) if fill.any() else None,
            })
log["season_split_rows"] = len(season_tab)

# zero-refit taker-only check on Dec 2026 real-ask legs (NBA/NHL), no maker or markout assumptions
fwd = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet", columns=["sport", "date", "gid", "hit", "ask"])
fwd = fwd[fwd.sport.isin(["NBA", "NHL"]) & fwd.ask.notna() & fwd.hit.notna()].copy()
fwd = fwd[fwd.ask.between(0.35, 0.95)].copy()
fwd["fee"] = taker_fee(fwd.ask)
fwd["pr"] = fwd.hit - fwd.ask - fwd.fee
fwd["cap"] = fwd.ask + fwd.fee
forward_taker = []
for sp in ["NBA", "NHL"]:
    x = fwd[fwd.sport == sp].reset_index(drop=True)
    if len(x) == 0:
        continue
    cbf = CB(x.date.astype(str).to_numpy(), SEED + 900)
    rr = cbf.ratio(x.pr.to_numpy(), x.cap.to_numpy(), np.ones(len(x), bool))
    forward_taker.append({"sport": sp, "n": int(len(x)), "date_min": str(x.date.min()),
                          "date_max": str(x.date.max()), "taker_roi_at_real_ask": float(x.pr.sum() / x.cap.sum()),
                          "taker_roi_ci_date": ci(rr), "hit_rate": float(x.hit.mean()),
                          "zero_refit": True, "maker_claim": "not evaluated (no early/late quotes for these legs)"})
log["forward_taker_only"] = forward_taker

# ---------------------------------------------------------------------------
# H. Verdict
# ---------------------------------------------------------------------------
f1_estimable = bool(model_info.get(("NBA", "F1"), {}).get("estimable") or
                    model_info.get(("NHL", "F1"), {}).get("estimable") or
                    model_info.get(("NFL", "F1"), {}).get("estimable"))
if len(both_folds):
    verdict = "EDGE"
else:
    verdict = "NO EDGE"
gate_note = ("F1 toxicity predictor is not estimable (zero 2023-24 early->late pairs), so the two-fold EDGE gate "
             "cannot be satisfied. The verdict rests on F2 cells and the pre-specified regime.")

result = {
    "study_id": "FBQ-252",
    "title": "NHL vs NBA passive-maker adverse-selection regime split",
    "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    "verdict": verdict,
    "gate_note": gate_note,
    "data": {"source": "data/odds_hist.db prop_lines (read-only URI mode=ro); fs_parlay_legs.parquet outcomes",
             "pairs": int(len(m)), "matched_outcome_pairs": int(m.has_out.sum()),
             "season_pair_counts": season_counts.to_dict(orient="records"),
             "excluded_dates": ["11-28", "11-29"], "primary_reference_price": "raw implied p (FBQ-217)",
             "bootstrap_B": B},
    "replication_fbq217": log["replication_fbq217_early_late_0.45_0.80"],
    "adverse_selection_table_by_sport_band": sport_band,
    "adverse_selection_table_by_sport_tip": sport_tip,
    "markout_decomposition_sport_market_band_tip": decomp,
    "pre_specified_regime_NHL_NFL_p0.40-0.75_bottom50_nonlate": regime,
    "toxicity_models": [{"sport": k[0], "fold": k[1], **v} for k, v in model_info.items()],
    "filter_cancel_results": filters,
    "cells": cells,
    "gate": {"both_fold_passing_cells": both_folds,
             "fold_level_passing_cells": passing[["fold", "sport", "band", "tox_decile", "off_c", "maker_roi",
                                                  "diff_ci_date", "diff_ci_gid", "q_bh"]].to_dict(orient="records")
             if len(passing) else []},
    "forward_secondary": fwd_info,
    "season_split_unfiltered": season_tab,
    "forward_taker_only_real_ask": forward_taker,
    "limitations": [
        "Early->late pairs exist only for 2024-25 and later seasons; the spec's F1 training season 2023-24 yields zero pairs, so F1 toxicity predictor is not estimable.",
        "Pairs require a quote >360 min (or 60-360 min) before tip and a pre-tip quote; ~1,180 of 1,298 NBA events are single-snapshot, so the panel covers a minority of games.",
        "NHL outcome join covers ~53% of pairs (2026-27 has no outcomes); NBA ~96%, NFL ~93%.",
        "Fill is a proxy (fill iff closing raw prob <= limit); no order-book queue or fill-time model.",
        "Reference price p0 is the raw implied probability (includes vig) per FBQ-217; taker cost is therefore a lower bound on true ask cost.",
        "Toxicity features omit total/spread regime (not joined to prop quotes); prior line velocity is NaN for entries with no earlier snapshot.",
        "Late-scratch / injury steam is not modeled (no injury timestamps joined); tip-bucket T0 (60-120 min) is the only late-window proxy.",
        "NCAAB has no prop or early/late quotes in odds_hist.db prop_lines; it is excluded from the markout decomposition.",
    ],
}
with open(OUT_JSON, "w") as fh:
    json.dump(clean_nan(result), fh, indent=2, default=str, allow_nan=False)

print("verdict", verdict, "both_folds", both_folds)
print("regime", {k: v for k, v in regime.items() if k in ("n_quotes_matched", "n_fill_off1", "maker_roi_off1", "taker_roi_same_quotes", "maker_minus_taker", "diff_ci_date", "diff_ci_gid")})
print("model_info", {f"{k[0]}|{k[1]}": {kk: vv for kk, vv in v.items() if kk in ('estimable', 'n_train', 'n_train_pos', 'n_test', 'auc_test', 'reason')} for k, v in model_info.items()})
