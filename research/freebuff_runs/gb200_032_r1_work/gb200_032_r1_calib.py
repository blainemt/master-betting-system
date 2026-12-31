#!/usr/bin/env python3
"""GB200-032-R1: NFL calibration REDESIGN / red-team (refill pass 1).

Prior GB200-032 (112 variants / 203 tests) tested, under a 3-fold walk-forward:
global isotonic/Platt/beta/linear, prob-space shrink_base/shrink_price grids,
and FULL per-group (mtype2/family/side/live) refits. 0/76 BH vs raw, 0/76 vs price.

This R1 tests ONLY new families (no identical repeats) + red-teams prior bests:
 A  model_p recal: temperature-MLE (no intercept), logit-space blends toward
    price (a=.25/.50/.75), logistic STACKING [logit(model),logit(price)] (C=inf,1),
    common-slope Platt + group intercepts (side/live/mtype_top), binned
    empirical-Bayes toward bin price (a=20), BAND-ONLY fits (train rows with
    price in [.80,.95) only: platt/beta/temp), logit shrink-to-base w=.25.
 B  price recal (pregame legs, base=price): temp-MLE, logit shrink-base,
    binEB-price, Platt+side, Platt+mtype_top.
 C  Kalshi 85-95c NFL ask: temp-MLE, logit shrink-base, binEB-price, Platt+side.
 D  fs NFL real-vig fair (book_contract ONLY, synthetic excluded):
    temp-MLE, logit shrink-base.
 R  RED-TEAM of prior bests under leave-one-date-out (LODO): shrink_price_prob_.50,
    isotonic, platt, beta-by-side (model); shrink_base_prob_.25-by-side,
    beta-by-side (price). Cluster bootstrap by game/date + leave-one-date-out
    influence on pooled dBrier vs price.
 S  Decision screens on LODO preds (raw + 3 new sources x 5 fixed rules):
    p>=.85, p>=.90, p>=.80 & edge>=.02, edge>=.05, band & p>=price.

Schemes (NEW): LODO by ET slate date (every disc row predicted once, fit on
other dates) and WF4 expanding chronological blocks. Prior used fixed F2/F3.

Candidate (discovery only, frozen BEFORE holdout phase):
 A: BH q<=.10 vs raw AND vs price (within family x scheme, BH over slices),
    dBrier>0 vs both, WF stability (all valid folds >0 vs price) and LODO
    date-positive fraction >=.60 on dates n>=10. Cross-scheme: must be a
    candidate in BOTH schemes to be eligible for CONFIRMED.
 B: BH q<=.10 vs price, d>0, same stability; both schemes.
 C/D: BH q<=.10 vs raw (ask/fair), d>0, WF fold-stable. (support checks)
 S: BH q<=.10 on cluster gap(hit-price)>0, n>=50, dates>=5, date-pos>=.60.
CONFIRMED additionally requires holdout dBrier vs price >0 (A/B) / gap>0 (S).

Holdout discovered rows are never read in the discovery phase. This script is
run in two phases (--phase discovery, then --phase holdout). Note integrity:
holdout was scored once previously in GB200-032 for ITS variants; R1 variants
are new and selection here uses discovery only, but prior holdout aggregates
were visible in the published prior report -- disclosed in the lane report.

Validation guardrails: no synthetic-ask ROI/EDGE claims (D uses book_contract
real-vig only, compared vs raw fair first); ET slate dates via
America/New_York conversion of `placed`; no maker-pricing claim (no maker sim).
NFL only, never pooled.
"""
import argparse, json, math, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out_r1"))
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-4
SEED = 32
HOLDOUT_START = "2026-12-28"


def find_file(name):
    for p in [HERE / "inputs" / name, HERE / name, HERE.parent / "inputs" / name,
              HERE.parent.parent / "gb200_zero_miss" / "inputs" / name,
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
    p = np.clip(np.asarray(p, float), 0.001, 0.999); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ---------------------------------------------------------------- maps
BIN_EDGES = np.array([0.0, 0.5, 0.65, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0001])


def _fit_temp(p, y):
    lp = logit(p)

    def nll(T):
        q = np.clip(sigmoid(lp / T), 1e-9, 1 - 1e-9)
        return -float(np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))
    r = minimize_scalar(nll, bounds=(0.25, 4.0), method="bounded",
                        options={"xatol": 1e-3})
    return float(r.x)


def _lr(X, y, C=1e6):
    m = LogisticRegression(C=C, solver="lbfgs", max_iter=2000).fit(X, y)
    return [float(c) for c in m.coef_[0]], float(m.intercept_[0])


def fit_map(spec, tr):
    """tr columns: p (base prob), price, y, side_filled, live_seg, mtype2."""
    p = clip_p(tr["p"].values); y = tr["y"].values.astype(float)
    price = clip_p(tr["price"].values); kind = spec["kind"]
    if kind == "temp_mle":
        return {"kind": kind, "T": _fit_temp(p, y)}
    if kind == "logit_blend_price":
        return {"kind": kind, "a": spec["a"]}
    if kind == "logit_shrink_base":
        return {"kind": kind, "w": spec["w"], "base": float(y.mean())}
    if kind == "stack_logit":
        X = np.c_[logit(p), logit(price)]
        c, b = _lr(X, y, C=spec["C"])
        return {"kind": kind, "coef": c, "intercept": b, "C": spec["C"]}
    if kind == "platt_side":
        X = np.c_[logit(p), (tr["side_filled"].astype(str).str.lower() == "yes").astype(float)]
        c, b = _lr(X, y)
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "platt_live":
        X = np.c_[logit(p), (tr["live_seg"].astype(str) == "live").astype(float)]
        c, b = _lr(X, y)
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "platt_mtype_top":
        cnt = tr["mtype2"].value_counts()
        groups = sorted([g for g, n in cnt.items() if n >= 60])
        cols = [logit(p)]
        mt = tr["mtype2"].astype(str).values
        for g in groups:
            cols.append((mt == g).astype(float))
        X = np.column_stack(cols)
        c, b = _lr(X, y)
        return {"kind": kind, "coef": c, "intercept": b, "groups": groups}
    if kind == "bineb_price":
        a = spec["a"]; glob = float(y.mean()); vals = []
        idx = np.clip(np.digitize(p, BIN_EDGES[1:-1]), 0, len(BIN_EDGES) - 2)
        for b in range(len(BIN_EDGES) - 1):
            m = idx == b
            if m.sum() == 0:
                vals.append(glob)
            else:
                vals.append(float((y[m].sum() + a * price[m].mean()) / (m.sum() + a)))
        return {"kind": kind, "vals": vals, "a": a}
    if kind == "bandfit":
        sub = tr[(tr["price"] >= 0.80) & (tr["price"] < 0.95)]
        inner = spec["inner"]
        use = sub if (len(sub) >= 30 and 0 < sub["y"].sum() < len(sub)) else tr
        mp = fit_map({"kind": inner}, use.rename(columns={}) if False else
                     use.assign(p=use["p"], price=use["price"], y=use["y"]))
        return {"kind": "bandfit", "inner_map": mp, "n_band_fit": int(len(use))}
    # ---- prior methods, only for red-team family R
    if kind == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p, y)
        return {"kind": kind, "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if kind == "platt":
        c, b = _lr(logit(p).reshape(-1, 1), y)
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "beta":
        X = np.c_[np.log(p), -np.log(1 - p)]
        c, b = _lr(X, y)
        return {"kind": kind, "coef": c, "intercept": b}
    if kind == "shrink_price_prob":
        return {"kind": kind, "w": spec["w"]}
    if kind == "shrink_base_prob":
        return {"kind": kind, "w": spec["w"], "base": float(y.mean())}
    if kind == "grouped":
        glob = fit_map(spec["inner_spec"], tr)
        groups = {}
        for g, sub in tr.groupby(spec["group_col"], dropna=False):
            if len(sub) >= 50 and 0 < sub["y"].sum() < len(sub):
                groups[str(g)] = fit_map(spec["inner_spec"], sub)
        return {"kind": kind, "global": glob, "groups": groups,
                "group_col": spec["group_col"]}
    raise ValueError(kind)


def apply_map(mp, df):
    p = clip_p(df["p"].values); price = clip_p(df["price"].values)
    k = mp["kind"]
    if k == "temp_mle":
        out = sigmoid(logit(p) / mp["T"])
    elif k == "logit_blend_price":
        a = mp["a"]; out = sigmoid(a * logit(p) + (1 - a) * logit(price))
    elif k == "logit_shrink_base":
        out = sigmoid((1 - mp["w"]) * logit(p) + mp["w"] * logit(np.array([mp["base"]]))[0])
    elif k == "stack_logit":
        out = sigmoid(mp["coef"][0] * logit(p) + mp["coef"][1] * logit(price) + mp["intercept"])
    elif k == "platt_side":
        s = (df["side_filled"].astype(str).str.lower() == "yes").astype(float).values
        out = sigmoid(mp["coef"][0] * logit(p) + mp["coef"][1] * s + mp["intercept"])
    elif k == "platt_live":
        s = (df["live_seg"].astype(str) == "live").astype(float).values
        out = sigmoid(mp["coef"][0] * logit(p) + mp["coef"][1] * s + mp["intercept"])
    elif k == "platt_mtype_top":
        z = mp["coef"][0] * logit(p) + mp["intercept"]
        mt = df["mtype2"].astype(str).values
        for j, g in enumerate(mp["groups"]):
            z = z + mp["coef"][j + 1] * (mt == g)
        out = sigmoid(z)
    elif k == "bineb_price":
        idx = np.clip(np.digitize(p, BIN_EDGES[1:-1]), 0, len(BIN_EDGES) - 2)
        out = np.asarray(mp["vals"], float)[idx]
    elif k == "bandfit":
        out = apply_map(mp["inner_map"], df)
    elif k == "isotonic":
        out = np.interp(p, np.asarray(mp["x"]), np.asarray(mp["yvals"]))
    elif k == "platt":
        out = sigmoid(mp["coef"][0] * logit(p) + mp["intercept"])
    elif k == "beta":
        out = sigmoid(mp["coef"][0] * np.log(p) + mp["coef"][1] * (-np.log(1 - p)) + mp["intercept"])
    elif k == "shrink_price_prob":
        out = (1 - mp["w"]) * p + mp["w"] * price
    elif k == "shrink_base_prob":
        out = (1 - mp["w"]) * p + mp["w"] * mp["base"]
    elif k == "grouped":
        out = apply_map(mp["global"], df)
        gv = df[mp["group_col"]].astype(str).values
        for g, gmp in mp["groups"].items():
            m = gv == g
            if m.any():
                out[m] = apply_map(gmp, df.loc[m])
    else:
        raise ValueError(k)
    return np.clip(out, 0.001, 0.999)


# specs: (id, spec-dict)
A_SPECS = [
    ("temp_mle", {"kind": "temp_mle"}),
    ("logitblend_price_0.25", {"kind": "logit_blend_price", "a": 0.25}),
    ("logitblend_price_0.50", {"kind": "logit_blend_price", "a": 0.50}),
    ("logitblend_price_0.75", {"kind": "logit_blend_price", "a": 0.75}),
    ("stack_logit_Cinf", {"kind": "stack_logit", "C": 1e6}),
    ("stack_logit_C1", {"kind": "stack_logit", "C": 1.0}),
    ("platt_plus_side", {"kind": "platt_side"}),
    ("platt_plus_live", {"kind": "platt_live"}),
    ("platt_plus_mtype_top", {"kind": "platt_mtype_top"}),
    ("bineb_price_a20", {"kind": "bineb_price", "a": 20.0}),
    ("bandfit_platt", {"kind": "bandfit", "inner": "platt"}),
    ("bandfit_beta", {"kind": "bandfit", "inner": "beta"}),
    ("bandfit_temp", {"kind": "bandfit", "inner": "temp_mle"}),
    ("logit_shrink_base_0.25", {"kind": "logit_shrink_base", "w": 0.25}),
]
B_SPECS = [
    ("temp_mle_price", {"kind": "temp_mle"}),
    ("logit_shrink_base_price_0.25", {"kind": "logit_shrink_base", "w": 0.25}),
    ("bineb_price_a20_price", {"kind": "bineb_price", "a": 20.0}),
    ("platt_plus_side_price", {"kind": "platt_side"}),
    ("platt_plus_mtype_top_price", {"kind": "platt_mtype_top"}),
]
C_SPECS = [
    ("temp_mle_ask", {"kind": "temp_mle"}),
    ("logit_shrink_base_ask_0.25", {"kind": "logit_shrink_base", "w": 0.25}),
    ("bineb_price_a20_ask", {"kind": "bineb_price", "a": 20.0}),
    ("platt_plus_side_ask", {"kind": "platt_side"}),
]
D_SPECS = [
    ("temp_mle_fair", {"kind": "temp_mle"}),
    ("logit_shrink_base_fair_0.25", {"kind": "logit_shrink_base", "w": 0.25}),
]
R_A_SPECS = [
    ("prior_shrink_price_prob_0.50", {"kind": "shrink_price_prob", "w": 0.50}),
    ("prior_isotonic_all", {"kind": "isotonic"}),
    ("prior_platt_all", {"kind": "platt"}),
    ("prior_beta_by_side", {"kind": "grouped", "group_col": "side_filled",
                            "inner_spec": {"kind": "beta"}}),
]
R_B_SPECS = [
    ("prior_shrink_base_prob_0.25_by_side_price", {"kind": "grouped", "group_col": "side_filled",
                                                   "inner_spec": {"kind": "shrink_base_prob", "w": 0.25}}),
    ("prior_beta_by_side_price", {"kind": "grouped", "group_col": "side_filled",
                                  "inner_spec": {"kind": "beta"}}),
]
SCREEN_RULES = [
    ("p_ge_0.85", lambda p, pr: p >= 0.85),
    ("p_ge_0.90", lambda p, pr: p >= 0.90),
    ("p_ge_0.80_edge_ge_0.02", lambda p, pr: (p >= 0.80) & ((p - pr) >= 0.02)),
    ("edge_ge_0.05", lambda p, pr: (p - pr) >= 0.05),
    ("band80_95_and_p_ge_price", lambda p, pr: (pr >= 0.80) & (pr < 0.95) & (p >= pr)),
]


# ---------------------------------------------------------------- stats
def bh_qvalues(pvals):
    p = np.asarray(pvals, float); q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    idx = np.where(ok)[0]; ps = p[idx]; m = len(ps)
    order = np.argsort(ps)
    ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.clip(ranked, 0, 1)
    q[idx] = out
    return q


def cluster_p(delta, clusters):
    delta = np.asarray(delta, float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    g = pd.DataFrame({"d": delta, "c": cl}).groupby("c")["d"].agg(["sum", "size"])
    m = len(g); n = g["size"].sum(); mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if var <= 0:
        return 0.0 if mean > 0 else 1.0
    return float(1.0 - norm.cdf(mean / math.sqrt(var)))


def cons_p(delta, df):
    pg = cluster_p(delta, df["game"].values)
    pd_ = cluster_p(delta, df["date"].values)
    vals = [v for v in (pg, pd_) if np.isfinite(v)]
    return float(np.max(vals)) if vals else float("nan")


def evaluate(df, pred, raw, price_ref):
    """df has y, game, date, fold_i (scheme-specific unit id in 'unit')."""
    y = df["y"].values.astype(float)
    pv = np.clip(np.asarray(pred, float), 0.001, 0.999)
    pr = np.clip(np.asarray(raw, float), 0.001, 0.999)
    pp = np.clip(np.asarray(price_ref, float), 0.001, 0.999)
    d_raw = (pr - y) ** 2 - (pv - y) ** 2
    d_pri = (pp - y) ** 2 - (pv - y) ** 2
    out = {"n_eval": int(len(df)), "games": int(df["game"].nunique()),
           "dates": int(df["date"].nunique()), "hit": float(y.mean()),
           "price_mean": float(pp.mean()), "raw_mean": float(pr.mean()),
           "pred_mean": float(pv.mean()),
           "brier_var": float(np.mean((pv - y) ** 2)),
           "brier_raw": float(np.mean((pr - y) ** 2)),
           "brier_price": float(np.mean((pp - y) ** 2)),
           "ll_var": logloss(y, pv), "ll_raw": logloss(y, pr),
           "ll_price": logloss(y, pp),
           "d_brier_vs_raw": float(d_raw.mean()), "d_brier_vs_price": float(d_pri.mean()),
           "d_ll_vs_raw": float(np.mean((pr - y) ** 2) * 0 + (logloss(y, pr) - logloss(y, pv))),
           "d_ll_vs_price": float(logloss(y, pp) - logloss(y, pv)),
           "p_cons_raw": cons_p(d_raw, df), "p_cons_price": cons_p(d_pri, df)}
    # stability over scheme units (dates for LODO, folds for WF)
    unit = df["unit"].values if "unit" in df else df["date"].values
    pos_p = pos_r = val = pos_p10 = val10 = 0
    fdp, fdr = [], []
    for u in pd.unique(unit):
        m = unit == u
        if m.sum() == 0:
            continue
        fdp.append(float(d_pri[m].mean())); fdr.append(float(d_raw[m].mean()))
        if m.sum() >= 20:
            val += 1; pos_p += int(d_pri[m].mean() > 0); pos_r += int(d_raw[m].mean() > 0)
        if m.sum() >= 10:
            val10 += 1; pos_p10 += int(d_pri[m].mean() > 0)
    out["folds_pos_price"] = pos_p; out["folds_valid_price"] = val
    out["folds_pos_raw"] = pos_r; out["folds_valid_raw"] = val
    out["unit_pos_price_n10"] = pos_p10; out["unit_valid_n10"] = val10
    out["unit_pos_frac_n10"] = float(pos_p10 / val10) if val10 else float("nan")
    out["fold_d_price"] = ";".join(f"{v:+.6f}" for v in fdp)
    out["fold_d_raw"] = ";".join(f"{v:+.6f}" for v in fdr)
    out["fold_stable_price"] = bool(val >= 2 and pos_p == val and d_pri.mean() > 0)
    out["fold_stable_raw"] = bool(val >= 2 and pos_r == val and d_raw.mean() > 0)
    return out


def mark_mt(led):
    led = led.copy()
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    return led


def wf4_folds(dates_series):
    dates = sorted(pd.Series(dates_series).dropna().unique())
    cnt = pd.Series(dates_series).value_counts(); total = cnt.sum(); cum = 0; fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total)); cum += int(cnt[d])
    return fmap


def oos_preds(df, specs, scheme):
    """Return dict id->pred aligned to eval rows; df must have unit/fold_i set."""
    preds = {}
    eval_mask = np.zeros(len(df), bool)
    for sid, spec in specs:
        pv = np.full(len(df), np.nan)
        if scheme == "lodo":
            units = sorted(df["date"].astype(str).unique())
            for u in units:
                tr = df[df["date"].astype(str) != u]
                ev = np.where(df["date"].astype(str).values == u)[0]
                if len(tr) < 20 or not (0 < tr["y"].sum() < len(tr)):
                    continue
                pv[ev] = apply_map(fit_map(spec, tr), df.iloc[ev])
                eval_mask[ev] = True
        else:  # wf4 expanding
            for k in (2, 3, 4):
                tr = df[df["fold_i"] < k]
                ev = np.where(df["fold_i"].values == k)[0]
                if len(ev) == 0 or len(tr) < 20 or not (0 < tr["y"].sum() < len(tr)):
                    continue
                pv[ev] = apply_map(fit_map(spec, tr), df.iloc[ev])
                eval_mask[ev] = True
        preds[sid] = pv
    return preds, eval_mask


# ---------------------------------------------------------------- data prep
def prep_real():
    d = pd.read_parquet(find_file("real_distinct_legs.parquet"))
    c = d[d["sport"].astype(str).str.lower() == "nfl"].copy()
    c["hit"] = pd.to_numeric(c["hit"], errors="coerce")
    c = c[c["hit"].isin([0, 1]) & c["price"].notna()].copy()
    c["y"] = c["hit"].astype(float); c["price"] = c["price"].astype(float)
    pdt = pd.to_datetime(c["placed"], utc=True, format="mixed", errors="coerce")
    et = pdt.dt.tz_convert("America/New_York").dt.date.astype(str)
    c["placed_date"] = et.where(pdt.notna(), c["placed_date"].astype(str))
    c["date"] = c["placed_date"]; c["game"] = c["game_key"].astype(str)
    c["mtype2"] = c["mtype2"].fillna("unknown").astype(str)
    c["side_filled"] = c["side"].fillna("unknown").astype(str).str.lower()
    live = c["live"]
    c["live_seg"] = np.where(live.astype(str).str.lower().isin(["true", "1"]), "live", "pregame")
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    return c


def prep_kalshi():
    k = pd.read_csv(find_file("kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["hit"] = pd.to_numeric(kn["outcome_hit"], errors="coerce")
    kn = kn[kn["hit"].isin([0, 1]) & kn["ask"].notna()].copy()
    kn["y"] = kn["hit"].astype(float); kn["p_ask"] = kn["ask"].astype(float)
    kn["price"] = kn["p_ask"]
    kn["date"] = kn["date"].astype(str); kn["game"] = kn["game"].astype(str)
    kn["side_filled"] = kn["side"].fillna("unknown").astype(str).str.lower()
    kn["mtype2"] = kn.get("stat_family", pd.Series("unknown", index=kn.index)).fillna("unknown").astype(str)
    kn["live_seg"] = "pregame"
    return kn


def prep_fs():
    cols = ["sport", "season", "date", "gid", "market", "side", "hit", "ask", "fair", "price_source"]
    f = pd.read_parquet(find_file("fs_parlay_legs.parquet"), columns=cols,
                        filters=[("sport", "==", "NFL")])
    f = f[f["price_source"].astype(str) == "book_contract"].copy()  # real-vig only
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float); fn["p_fair"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float); fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str); fn["side_filled"] = fn["side"].fillna("unknown").astype(str).str.lower()
    fn["mtype2"] = fn["market"].astype(str); fn["live_seg"] = "pregame"
    return fn


def run_universe(df, base_col, specs, family, schemes, slices_band=True):
    """Generic discovery ledger builder. df needs y, price, game, date, base_col."""
    df = df.copy()
    df["p"] = df[base_col].astype(float)
    df["fold_i"] = df["date"].map(wf4_folds(df["date"])).astype(int)
    ledgers = {}; refs = []; pred_store = {}
    for scheme in schemes:
        preds, evmask = oos_preds(df, specs, scheme)
        ev = df.loc[evmask].copy().reset_index(drop=True)
        if scheme == "lodo":
            ev["unit"] = ev["date"].astype(str)
        else:
            ev["unit"] = ev["fold_i"].astype(str)
        pred_store[scheme] = (ev, preds, evmask)
        rows = []
        slice_defs = [("all", np.ones(len(ev), bool))]
        if slices_band:
            slice_defs.append(("band80_95", (ev["price"].values >= 0.80) & (ev["price"].values < 0.95)))
        for sname, mask in slice_defs:
            sub = ev.loc[mask].reset_index(drop=True)
            yy = sub["y"].values
            refs.append({"family": family, "scheme": scheme, "slice": sname,
                         "reference": "raw_base", "n": len(sub),
                         "hit": float(yy.mean()), "raw_mean": float(sub["p"].mean()),
                         "price_mean": float(sub["price"].mean()),
                         "brier_raw": float(np.mean((clip_p(sub["p"].values) - yy) ** 2)),
                         "brier_price": float(np.mean((clip_p(sub["price"].values) - yy) ** 2)),
                         "ll_raw": logloss(yy, sub["p"].values),
                         "ll_price": logloss(yy, sub["price"].values)})
            for sid, spec in specs:
                pv_all = preds[sid][evmask]
                m = evaluate(sub, pv_all[mask], sub["p"].values, sub["price"].values)
                row = {"family": family, "scheme": scheme, "slice": sname, "variant_id": sid}
                row.update(m); rows.append(row)
        led = mark_mt(pd.DataFrame(rows))
        V = len(led)
        if family.startswith("A_model"):
            led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
                                     & (led["d_brier_vs_raw"] > 0) & (led["d_brier_vs_price"] > 0)
                                     & led["fold_stable_price"]
                                     & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
        elif family.startswith("B_price"):
            led["disc_candidate"] = ((led["bh_q_price"] <= 0.10) & (led["d_brier_vs_price"] > 0)
                                     & led["fold_stable_price"]
                                     & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
        else:  # C, D support: vs raw primary
            led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_raw"] > 0)
                                     & led["fold_stable_raw"])
        ledgers[scheme] = led
    return ledgers, refs, pred_store, df


def bootstrap_redteam(ev, pred, raw, price_ref, sid):
    y = ev["y"].values.astype(float)
    dpri = (clip_p(price_ref) - y) ** 2 - (clip_p(pred) - y) ** 2
    draw = (clip_p(raw) - y) ** 2 - (clip_p(pred) - y) ** 2
    out = []
    rng = np.random.default_rng(SEED)
    for sname, mask in [("all", np.ones(len(ev), bool)),
                        ("band80_95", (ev["price"].values >= 0.80) & (ev["price"].values < 0.95))]:
        for cname, ccol in [("game", "game"), ("date", "date")]:
            cl = pd.Series(ev.loc[mask, ccol].astype(str).values)
            dd = dpri[mask]
            groups = {}
            for i, g in enumerate(cl):
                groups.setdefault(g, []).append(i)
            keys = list(groups)
            sums = np.array([dd[groups[k]].sum() for k in keys])
            ns = np.array([len(groups[k]) for k in keys], float)
            reps = 2000
            idx = rng.integers(0, len(keys), size=(reps, len(keys)))
            boot = (sums[idx].sum(axis=1)) / (ns[idx].sum(axis=1))
            # leave-one-date-out influence (pooled d vs price)
            loo = []
            dates = ev.loc[mask, "date"].astype(str).values
            for u in pd.unique(dates):
                mm = dates != u
                if mm.sum():
                    loo.append(float(dd[mm].mean()))
            out.append({"variant_id": sid, "slice": sname, "cluster": cname,
                        "n": int(mask.sum()), "n_clusters": len(keys),
                        "delta_brier_vs_price_obs": float(dd.mean()),
                        "boot_mean": float(boot.mean()),
                        "boot_ci_lo": float(np.percentile(boot, 2.5)),
                        "boot_ci_hi": float(np.percentile(boot, 97.5)),
                        "boot_p_le_0": float((boot <= 0).mean()),
                        "loo_date_min_delta": float(np.min(loo)) if loo else float("nan"),
                        "loo_date_max_delta": float(np.max(loo)) if loo else float("nan")})
    return out


def screens_eval(df, source_preds, tag):
    """df aligned with source_preds dict source->array (full-length)."""
    rows = []
    y = df["y"].values.astype(float); pr = df["price"].values.astype(float)
    for src, pv in source_preds.items():
        pv = np.asarray(pv, float)
        for rname, fn in SCREEN_RULES:
            m = fn(pv, pr) & np.isfinite(pv)
            sub = df.loc[m].copy()
            if len(sub) == 0:
                rows.append({"phase": tag, "source": src, "rule": rname, "n": 0})
                continue
            yy = sub["y"].values; pp = sub["price"].values
            gap = yy - pp
            dates_pos = dates_val = 0
            for u, g in sub.groupby(sub["date"].astype(str)):
                if len(g) >= 3:
                    dates_val += 1; dates_pos += int((g["y"] - g["price"]).mean() >= 0)
            rows.append({"phase": tag, "source": src, "rule": rname, "n": int(len(sub)),
                         "dates": int(sub["date"].nunique()), "games": int(sub["game"].nunique()),
                         "hit": float(yy.mean()), "price_mean": float(pp.mean()),
                         "pred_mean": float(np.nanmean(pv[m])),
                         "gap_hit_minus_price": float(gap.mean()),
                         "p_cons_gap": cons_p(gap, sub),
                         "brier_pred": float(np.mean((np.clip(pv[m], .001, .999) - yy) ** 2)),
                         "brier_price": float(np.mean((clip_p(pp) - yy) ** 2)),
                         "d_brier_vs_price": float(np.mean((clip_p(pp) - yy) ** 2) - np.mean((np.clip(pv[m], .001, .999) - yy) ** 2)),
                         "date_pos_frac_n3": float(dates_pos / dates_val) if dates_val else float("nan"),
                         "date_valid_n3": int(dates_val)})
    led = pd.DataFrame(rows)
    if tag == "discovery" and "p_cons_gap" in led:
        led["bh_q_gap"] = bh_qvalues(led["p_cons_gap"].values)
        led["bonf05_gap"] = led["p_cons_gap"] <= 0.05 / len(led)
        led["disc_candidate"] = ((led["bh_q_gap"] <= 0.10) & (led["gap_hit_minus_price"] > 0)
                                 & (led["n"] >= 50) & (led["dates"] >= 5)
                                 & (led["date_pos_frac_n3"] >= 0.60))
    return led


def discovery_phase(families):
    summary = {"phase": "discovery", "holdout_start": HOLDOUT_START, "seed": SEED}
    frozen = {"phase_created": "discovery_R1", "holdout_start": HOLDOUT_START,
              "sport": "NFL", "universes": {}}
    all_refs = []
    nfl = prep_real()
    disc_model = nfl[(nfl["is_holdout"] == 0) & nfl["model_p_num"].notna()].copy()
    disc_model["model_p"] = disc_model["model_p_num"]
    disc_pre = nfl[(nfl["is_holdout"] == 0) & (nfl["live_seg"] != "live")].copy()

    A_led = A_store = None
    if "A" in families or "R" in families or "S" in families:
        ledgers, refs, store, dfA = run_universe(disc_model, "model_p", A_SPECS,
                                                 "A_model", ["lodo", "wf4"])
        A_led, A_store = ledgers, store
        all_refs += refs
        for sch, led in ledgers.items():
            led.to_csv(OUT / f"a_model_{sch}_ledger.csv", index=False)
        summary["A_disc_model_rows"] = int(len(dfA))
        summary["A_disc_dates"] = int(dfA["date"].nunique())
        summary["A_disc_games"] = int(dfA["game"].nunique())
        summary["A_frozen"] = {}
        for sid, spec in A_SPECS:
            summary["A_frozen"][sid] = fit_map(spec, dfA.assign(p=dfA["model_p"]))
        frozen["universes"]["A_model"] = {"base_col": "model_p",
                                          "specs": [{"id": s, "spec": sp} for s, sp in A_SPECS],
                                          "maps": summary.pop("A_frozen")}
    if "B" in families or "R" in families:
        ledgers, refs, store, dfB = run_universe(disc_pre, "price", B_SPECS,
                                                 "B_price", ["lodo", "wf4"])
        all_refs += refs
        for sch, led in ledgers.items():
            led.to_csv(OUT / f"b_price_{sch}_ledger.csv", index=False)
        summary["B_disc_pre_rows"] = int(len(dfB)); summary["B_disc_dates"] = int(dfB["date"].nunique())
        frozen["universes"]["B_price"] = {"base_col": "price",
                                          "specs": [{"id": s, "spec": sp} for s, sp in B_SPECS],
                                          "maps": {sid: fit_map(spec, dfB.assign(p=dfB["price"]))
                                                   for sid, spec in B_SPECS}}
    if "C" in families:
        kn = prep_kalshi()
        ledgers, refs, store, dfC = run_universe(kn, "p_ask", C_SPECS, "C_kalshi85", ["wf4"],
                                                 slices_band=False)
        all_refs += refs
        for sch, led in ledgers.items():
            led.to_csv(OUT / f"c_kalshi85_{sch}_ledger.csv", index=False)
        summary["C_n"] = int(len(dfC)); summary["C_dates"] = int(dfC["date"].nunique())
        summary["C_games"] = int(dfC["game"].nunique())
        summary["C_date_max"] = str(dfC["date"].max())
        frozen["universes"]["C_kalshi85"] = {"base_col": "p_ask",
                                             "specs": [{"id": s, "spec": sp} for s, sp in C_SPECS],
                                             "maps": {sid: fit_map(spec, dfC.assign(p=dfC["p_ask"]))
                                                      for sid, spec in C_SPECS}}
    if "D" in families:
        fn = prep_fs()
        ledgers, refs, store, dfD = run_universe(fn, "p_fair", D_SPECS, "D_hist_fair", ["wf4"])
        all_refs += refs
        for sch, led in ledgers.items():
            led.to_csv(OUT / f"d_histfair_{sch}_ledger.csv", index=False)
        summary["D_n"] = int(len(dfD)); summary["D_dates"] = int(dfD["date"].nunique())
        summary["D_games"] = int(dfD["game"].nunique())
        summary["D_ask_minus_fair"] = float((dfD["price"] - dfD["p_fair"]).mean())
        del fn, dfD
        frozen["universes"]["D_hist_fair"] = {"base_col": "p_fair",
                                              "specs": [{"id": s, "spec": sp} for s, sp in D_SPECS],
                                              "maps": {}}
        # D frozen maps refit cheaply is skipped: D is a support check with no
        # 2026-12-28 holdout in fs (historical seasons); recorded for honesty.
    # ---- red-team R (LODO only, prior bests refit)
    if "R" in families:
        ledgers, refs, store, dfA2 = run_universe(disc_model, "model_p", R_A_SPECS,
                                                  "R_redteam_model", ["lodo"])
        all_refs += refs
        ledgers["lodo"].to_csv(OUT / "r_redteam_model_lodo_ledger.csv", index=False)
        ledgers2, refs2, store2, dfB2 = run_universe(disc_pre, "price", R_B_SPECS,
                                                     "R_redteam_price", ["lodo"])
        all_refs += refs2
        ledgers2["lodo"].to_csv(OUT / "r_redteam_price_lodo_ledger.csv", index=False)
        boot = []
        ev, preds, evmask = store["lodo"]
        for sid, spec in R_A_SPECS:
            boot += bootstrap_redteam(ev, preds[sid][evmask], ev["p"].values,
                                      ev["price"].values, sid)
        ev2, preds2, evmask2 = store2["lodo"]
        for sid, spec in R_B_SPECS:
            boot += bootstrap_redteam(ev2, preds2[sid][evmask2], ev2["p"].values,
                                      ev2["price"].values, sid)
        pd.DataFrame(boot).to_csv(OUT / "r_bootstrap.csv", index=False)
        summary["R_boot_rows"] = len(boot)
    # ---- screens S on A LODO preds
    if "S" in families:
        ev, preds, evmask = A_store["lodo"]
        srcs = {"raw_model_p": ev["p"].values.astype(float)}
        for sid in ["stack_logit_C1", "temp_mle", "logitblend_price_0.50"]:
            srcs[sid] = preds[sid][evmask]
        evx = ev.copy()
        led_s = screens_eval(evx, srcs, "discovery")
        led_s.to_csv(OUT / "screens_discovery.csv", index=False)
        summary["S_tests"] = int(len(led_s))
        summary["S_candidates"] = led_s[led_s.get("disc_candidate", False) == True][["source", "rule"]].to_dict("records") if "disc_candidate" in led_s else []
    pd.DataFrame(all_refs).to_csv(OUT / "references_discovery.csv", index=False)
    # diagnostics: reliability + ECE + slope on A LODO raw and stack_C1
    if A_store is not None:
        ev, preds, evmask = A_store["lodo"]
        y = ev["y"].values.astype(float)
        diag = {}
        for nm, pv in [("raw_model_p", ev["p"].values), ("stack_logit_C1_lodo", preds["stack_logit_C1"][evmask])]:
            pv = np.clip(np.asarray(pv, float), 0.001, 0.999)
            bins = np.quantile(pv, np.linspace(0, 1, 11)); bins[0] -= 1e-9; bins[-1] += 1e-9
            ece = 0.0; brows = []
            for i in range(10):
                m = (pv >= bins[i]) & (pv < bins[i + 1])
                if m.sum():
                    ece += m.mean() * abs(pv[m].mean() - y[m].mean())
                    brows.append({"bin": i, "n": int(m.sum()), "pred_mean": float(pv[m].mean()),
                                  "hit": float(y[m].mean())})
            lr = LogisticRegression(C=1e6, max_iter=2000).fit(logit(pv).reshape(-1, 1), y)
            diag[nm] = {"ece_decile": float(ece), "slope": float(lr.coef_[0][0]),
                        "intercept": float(lr.intercept_[0]), "bins": brows}
        band_rows = []
        pr = ev["price"].values
        for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
            m = (pr >= lo) & (pr < hi)
            if m.sum():
                band_rows.append({"band": f"{lo:.2f}-{hi:.2f}", "n": int(m.sum()),
                                  "hit": float(y[m].mean()), "model_mean": float(ev["p"].values[m].mean()),
                                  "price_mean": float(pr[m].mean())})
        diag["reliability_by_price_band_model_rows"] = band_rows
        # per-date LODO dBrier vs price for prior-best shrink_price_prob and raw gap
        pv_sp = preds.get("stack_logit_C1", preds["temp_mle"])[evmask] if False else None
        (OUT / "diagnostics.json").write_text(json.dumps(diag, indent=1, default=float))
        summary["diagnostics"] = {k: {"ece_decile": v.get("ece_decile"), "slope": v.get("slope"),
                                      "intercept": v.get("intercept")} for k, v in diag.items()
                                  if isinstance(v, dict) and "ece_decile" in v}
    (OUT / "frozen_maps_r1.json").write_text(json.dumps(frozen, indent=1, default=float))
    (OUT / "discovery_summary_r1.json").write_text(json.dumps(summary, indent=1, default=float))
    print("DISCOVERY_DONE", json.dumps({k: v for k, v in summary.items()
          if k not in ("diagnostics",)}, default=float)[:2000])
    print("DIAG", json.dumps(summary.get("diagnostics", {}), default=float)[:1000])


def holdout_phase():
    frozen = json.loads((OUT / "frozen_maps_r1.json").read_text())
    nfl = prep_real()
    rows = []; srows = []
    # A: model rows holdout
    hA = nfl[(nfl["is_holdout"] == 1) & nfl["model_p_num"].notna()].copy()
    hA["p"] = hA["model_p_num"].astype(float); hA["model_p"] = hA["p"]
    uni = frozen["universes"]["A_model"]
    src_preds = {"raw_model_p": hA["p"].values.astype(float)}
    for item in uni["specs"]:
        sid = item["id"]; mp = uni["maps"][sid]
        pv = apply_map(mp, hA)
        if sid in ("stack_logit_C1", "temp_mle", "logitblend_price_0.50"):
            src_preds[sid] = pv
        for sname, mask in [("all", np.ones(len(hA), bool)),
                            ("band80_95", (hA["price"].values >= 0.80) & (hA["price"].values < 0.95))]:
            sub = hA.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                continue
            m = evaluate(sub, pv[mask], sub["p"].values, sub["price"].values)
            r = {"family": "A_model", "slice": sname, "variant_id": sid}; r.update(m); rows.append(r)
    # B: pregame holdout, base=price
    hB = nfl[(nfl["is_holdout"] == 1) & (nfl["live_seg"] != "live")].copy()
    hB["p"] = hB["price"].astype(float)
    uniB = frozen["universes"]["B_price"]
    for item in uniB["specs"]:
        sid = item["id"]; pv = apply_map(uniB["maps"][sid], hB)
        for sname, mask in [("all", np.ones(len(hB), bool)),
                            ("band80_95", (hB["price"].values >= 0.80) & (hB["price"].values < 0.95))]:
            sub = hB.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                continue
            m = evaluate(sub, pv[mask], sub["p"].values, sub["price"].values)
            r = {"family": "B_price", "slice": sname, "variant_id": sid}; r.update(m); rows.append(r)
    # screens on A holdout (sources frozen)
    for src, pv in src_preds.items():
        for rname, fn in SCREEN_RULES:
            m = fn(np.asarray(pv, float), hA["price"].values) & np.isfinite(pv)
            sub = hA.loc[m]
            srows.append({"source": src, "rule": rname, "n": int(len(sub)),
                          "hit": float(sub["y"].mean()) if len(sub) else float("nan"),
                          "price_mean": float(sub["price"].mean()) if len(sub) else float("nan"),
                          "pred_mean": float(np.mean(np.asarray(pv)[m])) if len(sub) else float("nan"),
                          "gap_hit_minus_price": float((sub["y"] - sub["price"]).mean()) if len(sub) else float("nan")})
    led = pd.DataFrame(rows)
    led.to_csv(OUT / "holdout_ledger_r1.csv", index=False)
    pd.DataFrame(srows).to_csv(OUT / "screens_holdout.csv", index=False)
    summ = {"A_holdout_model_rows": int(len(hA)), "B_holdout_pre_rows": int(len(hB)),
            "A_holdout_dates": int(hA["date"].nunique()), "A_holdout_games": int(hA["game"].nunique()),
            "holdout_ledger_rows": int(len(led))}
    (OUT / "holdout_summary_r1.json").write_text(json.dumps(summ, indent=1, default=float))
    print("HOLDOUT_DONE", summ)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["discovery", "holdout"], required=True)
    ap.add_argument("--families", default="A,B,C,D,R,S")
    a = ap.parse_args()
    fams = [x.strip() for x in a.families.split(",") if x.strip()]
    if a.phase == "discovery":
        discovery_phase(fams)
    else:
        holdout_phase()


if __name__ == "__main__":
    main()
