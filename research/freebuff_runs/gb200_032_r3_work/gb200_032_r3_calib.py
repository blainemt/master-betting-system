#!/usr/bin/env python3
"""GB200-032-R3 refill pass: NFL calibration (H_calibration) NEW families + red-team.

New this pass (not tested in GB200-032, R1, refill2, refill3):
  N1 normalized ridge-to-identity logistic recalibration:
     eta = b0 + (1+c)*logit(p); penalty lam*(n/1000)/2*(b0^2+c^2), lam grid
     {0.5,1,2,5,10,25,50,100}. Prior maps were unpenalized Platt/beta/isotonic,
     fixed shrink_logit (toward slope 0), prob-space shrink, hinge, probit,
     partial-pooled groups, feature logistic. This is MAP shrinkage toward the
     identity map with sample-size-scaled penalty.
  N2 recency-weighted Platt recalibration (identity-prior 2-param logistic with
     exponential date weights; half-lives 7/14/28 days A/B/C, 90/365/730 D).
  N3 cross-universe transfer: maps fitted on C (Kalshi 85-95 asks, 5,910 rows)
     applied without refitting to B (real pregame prices), and maps fitted on B
     applied to C; plus fixed shrink_logit_0.15 as a transferred rule.
  N4 new outer evaluation scheme LOGO (leave-one-game-out) for A/B/C, replacing
     WF4 in this pass; LODO retained. D keeps TB10 for comparability.
  RT red-team: LOGO + game-cluster bootstrap + exact game sign-flip permutation
     for prior closest signals (B shrink_logit_0.15, B temp_mle_price,
     A fixed_residual_tilt_-0.25, A shrink_price_prob_0.50).

Universes (NFL only, never pooled):
  A model:  real_distinct_legs NFL with model_p (disc 478 / 11 ET dates; holdout 18)
  B price:  real_distinct_legs NFL pregame, base=price (disc 901 / 18 dates; holdout 20)
  C ask:    kalshi_legs_85_95 NFL, base=ask (5,910 / 41 dates; no holdout rows)
  D fair:   fs_parlay_legs NFL book_contract real-vig fair only (82,076 / 145 dates;
            synthetic translated_main_fair excluded; no holdout rows)
Holdout (placed/dated >= 2026-12-28) never read in --phase discovery; frozen maps
applied once in --phase holdout.
"""
import argparse, json, math, os, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out_r3"))
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-4
SEED = 32
HOLDOUT_START = "2026-12-28"


def find_file(name):
    for p in [HERE / "inputs" / name, HERE / name, HERE.parent / "inputs" / name,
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
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 0.001, 0.999)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ---------------------------------------------------------------- maps / fitting
def _newton_lin(z, y, w=None, prior=(0.0, 0.0), lam=(0.0, 0.0), offset_coef=0.0):
    """Weighted logistic regression eta=b0+b1*z+offset_coef*z with Gaussian prior."""
    z = np.asarray(z, float); y = np.asarray(y, float)
    n = len(z)
    if w is None:
        w = np.ones(n)
    w = np.asarray(w, float)
    X = np.column_stack([np.ones(n), z])
    th = np.asarray(prior, float).copy()
    lam = np.asarray(lam, float)
    off = offset_coef * z
    for _ in range(80):
        eta = X @ th + off
        q = sigmoid(eta)
        g = X.T @ (w * (y - q)) - lam * (th - np.asarray(prior, float))
        wv = w * q * (1 - q)
        H = (X * wv[:, None]).T @ X + np.diag(lam + 1e-9)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        th = th + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return float(th[0]), float(th[1])


def _fit_temperature(z, y, w=None):
    """1-param temperature eta=b*z, MLE with negligible prior toward b=1."""
    z = np.asarray(z, float); y = np.asarray(y, float)
    n = len(z)
    if w is None:
        w = np.ones(n)
    w = np.asarray(w, float)
    b = 1.0
    lam = 1e-6 * n
    for _ in range(80):
        eta = b * z
        q = sigmoid(eta)
        g = float(np.sum(w * (y - q) * z)) - lam * (b - 1.0)
        h = float(np.sum(w * q * (1 - q) * z * z)) + lam + 1e-9
        step = g / h
        b += step
        if abs(step) < 1e-9:
            break
    return float(b)


def recency_weights(dates, hl_days):
    d = pd.to_datetime(pd.Series(dates), errors="coerce")
    if d.notna().sum() == 0:
        return np.ones(len(d))
    mx = d.max()
    age = (mx - d).dt.days.fillna(9999).values.astype(float)
    return np.power(0.5, age / float(hl_days))


def fit_params(spec, tr):
    kind = spec["kind"]
    if kind in ("fixed_shrink_logit", "fixed_tilt", "fixed_probblend"):
        return {"kind": kind, "w": float(spec.get("w", 0.0)), "c": float(spec.get("c", 0.0))}
    p = clip_p(tr["p"].values)
    y = tr["y"].values.astype(float)
    if len(tr) < 20 or not (0 < y.sum() < len(y)):
        return None
    z = logit(p)
    n = len(tr)
    if kind == "ridge_id":
        lam = float(spec["lam"]) * n / 1000.0
        b0, c = _newton_lin(z, y, prior=(0.0, 0.0), lam=(lam, lam), offset_coef=1.0)
        return {"kind": "lin", "b0": b0, "b1": 1.0 + c}
    if kind == "wplatt":
        w = recency_weights(tr["date"].values, spec["hl"])
        lam = 0.01 * n / 1000.0
        b0, b1 = _newton_lin(z, y, w=w, prior=(0.0, 1.0), lam=(lam, lam), offset_coef=0.0)
        return {"kind": "lin", "b0": b0, "b1": b1}
    if kind == "platt":
        lam = 1e-6 * n
        b0, b1 = _newton_lin(z, y, prior=(0.0, 1.0), lam=(lam, lam), offset_coef=0.0)
        return {"kind": "lin", "b0": b0, "b1": b1}
    if kind == "temp_mle":
        b = _fit_temperature(z, y)
        return {"kind": "lin", "b0": 0.0, "b1": b}
    raise ValueError(kind)


def apply_spec(mp, spec, df):
    if mp is None:
        return np.full(len(df), np.nan)
    kind = mp["kind"]
    p = clip_p(df["p"].values)
    z = logit(p)
    if kind == "lin":
        out = sigmoid(mp["b0"] + mp["b1"] * z)
    elif kind == "fixed_shrink_logit":
        out = sigmoid((1.0 - mp["w"]) * z)
    elif kind == "fixed_probblend":
        w = mp["w"]
        out = (1.0 - w) * p + w * clip_p(df["price"].values)
    elif kind == "fixed_tilt":
        # sigmoid(logit(price) - c*(logit(model)-logit(price)))
        c = mp["c"]
        zp = logit(df["price"].values)
        out = sigmoid(zp - c * (z - zp))
    else:
        raise ValueError(kind)
    return np.clip(out, 0.001, 0.999)


def is_fixed(spec):
    return spec["kind"].startswith("fixed_")


def build_specs():
    lams = [0.5, 1, 2, 5, 10, 25, 50, 100]
    A = [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in lams]
    A += [(f"wplatt_hl{h}", {"kind": "wplatt", "hl": h}) for h in [7, 14, 28]]
    B = [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in lams]
    B += [(f"wplatt_hl{h}", {"kind": "wplatt", "hl": h}) for h in [7, 14, 28]]
    C = [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in lams]
    C += [(f"wplatt_hl{h}", {"kind": "wplatt", "hl": h}) for h in [7, 14, 28]]
    D = [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in lams]
    D += [(f"wplatt_hl{h}", {"kind": "wplatt", "hl": h}) for h in [90, 365, 730]]
    return A, B, C, D


TRANSFER_SPECS = [
    ("shrink_logit_0.15", {"kind": "fixed_shrink_logit", "w": 0.15}),
    ("platt", {"kind": "platt"}),
    ("ridge_id_1", {"kind": "ridge_id", "lam": 1}),
    ("ridge_id_5", {"kind": "ridge_id", "lam": 5}),
    ("ridge_id_25", {"kind": "ridge_id", "lam": 25}),
]


# ---------------------------------------------------------------- stats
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
    vals = []
    if df["game"].nunique() >= 2:
        vals.append(cluster_p(delta, df["game"].values))
    if df["date"].nunique() >= 2:
        vals.append(cluster_p(delta, df["date"].values))
    vals = [v for v in vals if np.isfinite(v)]
    if not vals or df["game"].nunique() < 2 or df["date"].nunique() < 2:
        return 1.0
    return float(max(vals))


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
        "d_ll_vs_raw": logloss(y, pp) - logloss(y, pv),
        "d_ll_vs_price": logloss(y, pr) - logloss(y, pv),
        "p_cons_raw": cons_p(d_raw, df), "p_cons_price": cons_p(d_pri, df),
    }
    out.update(fold_stability(pv, pp, pr, df, unit_col))
    return out


# ---------------------------------------------------------------- OOS
def build_folds(df, scheme):
    idx = np.arange(len(df))
    if scheme == "lodo":
        dates = df["date"].astype(str).values
        return [(idx[dates != u], idx[dates == u], u) for u in sorted(pd.unique(dates))]
    if scheme == "logo":
        games = df["game"].astype(str).values
        return [(idx[games != u], idx[games == u], u) for u in sorted(pd.unique(games))]
    if scheme in ("wf4", "tb10"):
        if scheme == "wf4":
            fmap = wf4_folds(df["date"]); unit = df["date"].map(fmap).astype(int).values; start_k = 2
        else:
            bmap = tb_folds(df["date"], 10); unit = df["date"].map(bmap).astype(int).values; start_k = 1
        folds = []
        for k in range(start_k, unit.max() + 1):
            ev = idx[unit == k]; tr = idx[unit < k]
            if len(ev):
                folds.append((tr, ev, str(k)))
        return folds
    raise ValueError(scheme)


def oos_predictions(df, specs, scheme):
    preds, eval_masks = {}, {}
    folds = build_folds(df, scheme)
    for sid, spec in specs:
        pv = np.full(len(df), np.nan)
        if is_fixed(spec):
            pv[:] = apply_spec(fit_params(spec, df), spec, df)
        else:
            for tr, ev, _ in folds:
                if len(tr) < 20 or len(ev) == 0:
                    continue
                mp = fit_params(spec, df.iloc[tr])
                if mp is None:
                    continue
                pv[ev] = apply_spec(mp, spec, df.iloc[ev])
        if scheme == "lodo" or scheme == "logo":
            mask = np.isfinite(pv)
        else:
            eval_rows = np.concatenate([ev for _, ev, _ in folds]) if folds else np.array([], dtype=int)
            mask = np.zeros(len(df), bool)
            if len(eval_rows):
                mask[eval_rows] = np.isfinite(pv[eval_rows])
        preds[sid] = pv; eval_masks[sid] = mask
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
    elif universe == "X_C2B_target":
        out["band80_95"] = (pr >= 0.80) & (pr < 0.95)
        out["band85_95"] = (pr >= 0.85) & (pr < 0.95)
        if "prot" in df:
            prot = df["prot"].fillna(False).astype(bool).values
            out["band85_95_protfalse"] = out["band85_95"] & (~prot)
    return out


def mark_candidate(family, led):
    if family == "A_model":
        led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
                                 & (led["d_brier_vs_raw"] > 1e-5) & (led["d_brier_vs_price"] > 1e-5)
                                 & led["fold_stable_price"] & led["fold_stable_raw"]
                                 & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
    elif family == "RT_logo":
        led["disc_candidate"] = False
    else:
        led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_raw"] > 1e-5)
                                 & led["fold_stable_raw"]
                                 & ((led["unit_pos_frac_n10"] >= 0.60) | (led["unit_valid_n10"] == 0)))
    return led


def finish_ledger(led, family):
    led = led.copy()
    if len(led):
        led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
        led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
        V = len(led)
        led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
        led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
        led = mark_candidate(family, led)
    return led


def run_universe(df, base_col, specs, family, scheme):
    d = df.copy()
    d["p"] = d[base_col].astype(float)
    if scheme == "tb10":
        d["_unit"] = d["date"].map(tb_folds(d["date"], 10)).astype(str)
    else:
        d["_unit"] = d["date"].astype(str)
    preds, masks = oos_predictions(d, specs, scheme)
    rows, refs = [], []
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
        led = finish_ledger(led, family)
    return led, refs, preds, masks, d


# ---------------------------------------------------------------- data prep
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
    return fn


# ---------------------------------------------------------------- transfer & red-team
def fit_transfer_maps(src, specs):
    maps = {}
    d = src.copy(); d["p"] = d["price"].astype(float)
    for sid, sp in specs:
        maps[sid] = fit_params(sp, d)
    return maps


def eval_transfer(target, base_col, maps_by_id, specs, family, scheme, slices):
    d = target.copy(); d["p"] = d[base_col].astype(float)
    rows = []
    for sname, m in slices.items():
        if m.sum() == 0:
            continue
        sub = d.loc[m].reset_index(drop=True)
        for sid, sp in specs:
            mp = maps_by_id.get(sid)
            if mp is None:
                continue
            pv = apply_spec(mp, sp, sub)
            rec = {"family": family, "scheme": scheme, "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv, sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    led = pd.DataFrame(rows)
    if len(led):
        led = finish_ledger(led, family)
    return led


def logo_preds_for(df, base_col, specs):
    d = df.copy(); d["p"] = d[base_col].astype(float)
    return d, *oos_predictions(d, specs, "logo")


def perm_and_boot(delta, games, rng, n_boot=1000, n_perm=2000):
    delta = np.asarray(delta, float)
    gser = pd.DataFrame({"d": delta, "g": np.asarray(games).astype(str)})
    agg = gser.groupby("g")["d"].agg(["sum", "size"])
    sums = agg["sum"].values; sizes = agg["size"].values
    m = len(sums); n = sizes.sum()
    obs = float(delta.mean())
    boot = []
    for _ in range(n_boot):
        ix = rng.integers(0, m, m)
        boot.append(float(sums[ix].sum() / sizes[ix].sum()))
    ci_lo, ci_hi = (float(np.percentile(boot, 5)), float(np.percentile(boot, 95))) if len(boot) else (float("nan"), float("nan"))
    cnt = 0
    for _ in range(n_perm):
        sgn = rng.choice([-1.0, 1.0], size=m)
        pm = float(np.sum(sgn * sums) / n)
        if pm >= obs:
            cnt += 1
    p_perm = (cnt + 1) / (n_perm + 1)
    return {"obs": obs, "boot_lo": ci_lo, "boot_hi": ci_hi, "p_perm_game": float(p_perm),
            "n_games": int(m), "n": int(n)}


def run_rt(A, B, stores, specs_A, specs_B):
    rng = np.random.default_rng(SEED)
    rows = []
    # --- B red-team: prior closest signals + new ridge maps under LOGO
    fixed_specs_B = [
        ("prior_shrink_logit_0.15", {"kind": "fixed_shrink_logit", "w": 0.15}),
        ("prior_temp_mle_price", {"kind": "temp_mle"}),
    ]
    d_B, preds_B, masks_B = logo_preds_for(B, "price", fixed_specs_B)
    # pull new ridge/wplatt LOGO predictions from main store
    predsB_store = stores[("B", "logo")][1]
    slices_B = {
        "all": np.ones(len(d_B), bool),
        "band80_95": (d_B["price"].values >= 0.80) & (d_B["price"].values < 0.95),
        "band85_95_protfalse": ((d_B["price"].values >= 0.85) & (d_B["price"].values < 0.95)
                                & (~d_B["prot"].fillna(False).astype(bool).values)),
    }
    pvecs_B = {"prior_shrink_logit_0.15": preds_B["prior_shrink_logit_0.15"],
               "prior_temp_mle_price": preds_B["prior_temp_mle_price"],
               "new_ridge_id_5": predsB_store["ridge_id_5"],
               "new_ridge_id_25": predsB_store["ridge_id_25"],
               "new_wplatt_hl14": predsB_store["wplatt_hl14"]}
    for sname, m in slices_B.items():
        sub = d_B.loc[m].reset_index(drop=True)
        y = sub["y"].values; pr = clip_p(sub["price"].values)
        for vid, pv in pvecs_B.items():
            if pv is None or not np.isfinite(pv[m]).all():
                continue
            dlt = (pr - y) ** 2 - (np.clip(pv[m], 0.001, 0.999) - y) ** 2
            st = perm_and_boot(dlt, sub["game"].values, rng)
            rec = {"family": "RT_logo", "scheme": "logo", "universe": "B_price",
                   "slice": sname, "variant_id": vid, "n_eval": int(len(sub)),
                   "d_brier_vs_price": st["obs"], "d_brier_vs_raw": st["obs"],
                   "ci_lo": st["boot_lo"], "ci_hi": st["boot_hi"],
                   "p_perm_game": st["p_perm_game"], "p_cons_price": st["p_perm_game"],
                   "p_cons_raw": st["p_perm_game"]}
            rows.append(rec)
    # --- A red-team: prior residual tilt, prob blend + new ridge under LOGO
    fixed_specs_A = [
        ("prior_fixed_residual_tilt_-0.25", {"kind": "fixed_tilt", "c": 0.25}),
        ("prior_shrink_price_prob_0.50", {"kind": "fixed_probblend", "w": 0.5}),
    ]
    d_A, preds_A, masks_A = logo_preds_for(A, "model_p", fixed_specs_A)
    predsA_store = stores[("A", "logo")][1]
    slices_A = {
        "all": np.ones(len(d_A), bool),
        "band80_95": (d_A["price"].values >= 0.80) & (d_A["price"].values < 0.95),
        "band85_95_protfalse": ((d_A["price"].values >= 0.85) & (d_A["price"].values < 0.95)
                                & (~d_A["prot"].fillna(False).astype(bool).values)),
    }
    pvecs_A = {"prior_fixed_residual_tilt_-0.25": preds_A["prior_fixed_residual_tilt_-0.25"],
               "prior_shrink_price_prob_0.50": preds_A["prior_shrink_price_prob_0.50"],
               "new_ridge_id_5": predsA_store["ridge_id_5"],
               "new_ridge_id_25": predsA_store["ridge_id_25"]}
    for sname, m in slices_A.items():
        sub = d_A.loc[m].reset_index(drop=True)
        y = sub["y"].values; pr = clip_p(sub["price"].values)
        raw = clip_p(sub["p"].values)
        for vid, pv in pvecs_A.items():
            if pv is None or not np.isfinite(pv[m]).all():
                continue
            pp = np.clip(pv[m], 0.001, 0.999)
            dlt_p = (pr - y) ** 2 - (pp - y) ** 2
            dlt_r = (raw - y) ** 2 - (pp - y) ** 2
            stp = perm_and_boot(dlt_p, sub["game"].values, rng)
            strw = perm_and_boot(dlt_r, sub["game"].values, rng)
            rec = {"family": "RT_logo", "scheme": "logo", "universe": "A_model",
                   "slice": sname, "variant_id": vid, "n_eval": int(len(sub)),
                   "d_brier_vs_price": stp["obs"], "d_brier_vs_raw": strw["obs"],
                   "ci_lo": stp["boot_lo"], "ci_hi": stp["boot_hi"],
                   "p_perm_game": stp["p_perm_game"], "p_cons_price": stp["p_perm_game"],
                   "p_cons_raw": strw["p_perm_game"]}
            rows.append(rec)
    led = pd.DataFrame(rows)
    if len(led):
        led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
        led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
        V = len(led)
        led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
        led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
        led["disc_candidate"] = False
    return led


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
        b0, b1 = _newton_lin(logit(p), y, prior=(0, 0), lam=(1e-6 * len(y), 1e-6 * len(y)),
                             offset_coef=0.0)
        return {"ece_decile": float(ece), "slope": float(b1), "intercept": float(b0)}
    diag["reliability"] = {
        "A_model_p": rel(A["y"], A["model_p_num"]),
        "B_price": rel(B["y"], B["price"]),
        "C_ask": rel(C["y"], C["price"]),
        "D_fair": rel(D["y"], D["p_fair"]),
    }
    diag["sizes"] = {
        "A": int(len(A)), "A_games": int(A.game.nunique()), "A_dates": int(A.date.nunique()),
        "B": int(len(B)), "B_games": int(B.game.nunique()), "B_dates": int(B.date.nunique()),
        "C": int(len(C)), "C_games": int(C.game.nunique()), "C_dates": int(C.date.nunique()),
        "D": int(len(D)), "D_games": int(D.game.nunique()), "D_dates": int(D.date.nunique()),
    }
    return diag


# ---------------------------------------------------------------- phases
def discovery_phase():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"phase": "discovery", "holdout_start": HOLDOUT_START, "seed": SEED}
    frozen = {"phase_created": "R3", "holdout_start": HOLDOUT_START, "sport": "NFL", "universes": {}}
    real = prep_real(); kalshi = prep_kalshi(); fs = prep_fs()
    A = real[(real["is_holdout"] == 0) & real["model_p_num"].notna()].reset_index(drop=True)
    A["model_p"] = A["model_p_num"].astype(float)
    B = real[(real["is_holdout"] == 0) & (real["live_seg"] != "live")].reset_index(drop=True)
    B["price"] = B["price"].astype(float)
    C = kalshi.copy()
    D = fs[fs["date"] < HOLDOUT_START].copy()
    A_specs, B_specs, C_specs, D_specs = build_specs()

    all_led, all_refs, stores = [], [], {}
    for scheme in ["lodo", "logo"]:
        led, refs, preds, masks, d = run_universe(A, "model_p", A_specs, "A_model", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"a_model_{scheme}_ledger.csv", index=False)
        stores[("A", scheme)] = (led, preds, masks, d)
    frozen["universes"]["A_model"] = {
        "base_col": "model_p",
        "specs": [{"id": s, "spec": sp} for s, sp in A_specs],
        "maps": {sid: fit_params(sp, A.assign(p=A["model_p"])) for sid, sp in A_specs},
    }
    summary["A_disc_model_rows"] = int(len(A)); summary["A_disc_dates"] = int(A.date.nunique())
    summary["A_disc_games"] = int(A.game.nunique())
    for sname, m in slice_masks("A_model", A).items():
        summary[f"A_slice_{sname}"] = int(m.sum())

    for scheme in ["lodo", "logo"]:
        led, refs, preds, masks, d = run_universe(B, "price", B_specs, "B_price", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"b_price_{scheme}_ledger.csv", index=False)
        stores[("B", scheme)] = (led, preds, masks, d)
    frozen["universes"]["B_price"] = {
        "base_col": "price",
        "specs": [{"id": s, "spec": sp} for s, sp in B_specs],
        "maps": {sid: fit_params(sp, B.assign(p=B["price"])) for sid, sp in B_specs},
    }
    summary["B_disc_pre_rows"] = int(len(B)); summary["B_disc_dates"] = int(B.date.nunique())
    summary["B_disc_games"] = int(B.game.nunique())
    for sname, m in slice_masks("B_price", B).items():
        summary[f"B_slice_{sname}"] = int(m.sum())

    for scheme in ["lodo", "logo"]:
        led, refs, preds, masks, d = run_universe(C, "price", C_specs, "C_kalshi85", scheme)
        all_led.append(led); all_refs += refs
        led.to_csv(OUT / f"c_kalshi85_{scheme}_ledger.csv", index=False)
        stores[("C", scheme)] = (led, preds, masks, d)
    frozen["universes"]["C_kalshi85"] = {
        "base_col": "price",
        "specs": [{"id": s, "spec": sp} for s, sp in C_specs],
        "maps": {sid: fit_params(sp, C.assign(p=C["price"])) for sid, sp in C_specs},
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
        "maps": {sid: fit_params(sp, D.assign(p=D["p_fair"])) for sid, sp in D_specs},
    }
    summary["D_n"] = int(len(D)); summary["D_dates"] = int(D.date.nunique())
    summary["D_games"] = int(D.game.nunique())
    summary["D_ask_minus_fair"] = float((D["price"] - D["p_fair"]).mean())
    for sname, m in slice_masks("D_hist_fair", D).items():
        summary[f"D_slice_{sname}"] = int(m.sum())

    # ---------------- cross-universe transfer
    maps_C = fit_transfer_maps(C, TRANSFER_SPECS)
    maps_B = fit_transfer_maps(B, TRANSFER_SPECS)
    frozen["transfer"] = {
        "C_to_B": {"source": "C_kalshi85", "target": "B_price",
                   "specs": [{"id": s, "spec": sp} for s, sp in TRANSFER_SPECS],
                   "maps": maps_C},
        "B_to_C": {"source": "B_price", "target": "C_kalshi85",
                   "specs": [{"id": s, "spec": sp} for s, sp in TRANSFER_SPECS],
                   "maps": maps_B},
    }
    # target slices
    sl_B_tr = slice_masks("X_C2B_target", B)
    sl_B_tr.pop("all", None)
    sl_B_tr = {"all": np.ones(len(B), bool), **sl_B_tr}
    led_xcb = eval_transfer(B, "price", maps_C, TRANSFER_SPECS, "X_C2B", "transfer", sl_B_tr)
    all_led.append(led_xcb); led_xcb.to_csv(OUT / "x_c2b_ledger.csv", index=False)
    sl_C = slice_masks("C_kalshi85", C)
    led_xbc = eval_transfer(C, "price", maps_B, TRANSFER_SPECS, "X_B2C", "transfer", sl_C)
    all_led.append(led_xbc); led_xbc.to_csv(OUT / "x_b2c_ledger.csv", index=False)

    # ---------------- red-team
    led_rt = run_rt(A, B, stores, A_specs, B_specs)
    all_led.append(led_rt); led_rt.to_csv(OUT / "rt_logo_permutation.csv", index=False)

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
            "variants": int(g["variant_id"].nunique()),
            "tests": int(len(g)),
            "bh_pass_raw": int((pd.to_numeric(g.get("bh_q_raw"), errors="coerce") <= 0.10).sum()),
            "bh_pass_price": int((pd.to_numeric(g.get("bh_q_price"), errors="coerce") <= 0.10).sum()),
            "bonf05_raw": int(pd.to_numeric(g.get("bonf05_raw"), errors="coerce").fillna(0).astype(bool).sum()),
            "bonf05_price": int(pd.to_numeric(g.get("bonf05_price"), errors="coerce").fillna(0).astype(bool).sum()),
            "candidates": int((g.get("disc_candidate", False) == True).sum()),
        }
    summary["variant_counts"] = vc
    summary["total_variants"] = int(sum(v["variants"] for k, v in vc.items()
                                          if k in ("A_model", "B_price", "C_kalshi85", "D_hist_fair")))
    summary["transfer_variants"] = int(sum(v["variants"] for k, v in vc.items() if k.startswith("X_")))
    summary["total_tests"] = int(len(led_all))
    summary["global_bh_raw_pass"] = int((pd.to_numeric(led_all["bh_q_global_raw"], errors="coerce") <= 0.10).sum())
    summary["global_bh_price_pass"] = int((pd.to_numeric(led_all["bh_q_global_price"], errors="coerce") <= 0.10).sum())
    top = {}
    for (fam, sch), g in led_all[~led_all["family"].str.startswith("RT")].groupby(["family", "scheme"]):
        g2 = g.sort_values("d_brier_vs_price", ascending=False).head(4)
        keep = [c for c in ["slice", "variant_id", "n_eval", "hit", "price_mean",
                            "d_brier_vs_raw", "d_brier_vs_price", "d_ll_vs_price",
                            "p_cons_raw", "p_cons_price", "bh_q_raw", "bh_q_price",
                            "fold_stable_raw", "fold_stable_price", "disc_candidate"] if c in g2]
        top[f"{fam}|{sch}"] = g2[keep].to_dict("records")
    summary["top4_vs_price"] = top
    summary["candidate_variants"] = led_all[led_all.get("disc_candidate", False) == True][
        [c for c in ["family", "scheme", "slice", "variant_id"] if c in led_all]].to_dict("records")
    # candidates require both schemes for A/B/C (same variant x slice)
    if len(led_all):
        cand = led_all[led_all.get("disc_candidate", False) == True]
        if len(cand):
            for fam in ["A_model", "B_price", "C_kalshi85"]:
                g = cand[cand["family"] == fam]
                if len(g):
                    both_schemes = g.groupby(["variant_id", "slice"])["scheme"].nunique()
                    summary[f"{fam}_candidates_both_schemes"] = int((both_schemes >= 2).sum())
    (OUT / "discovery_summary_r3.json").write_text(json.dumps(summary, indent=1, default=float))
    print("DISCOVERY_DONE", json.dumps({k: summary[k] for k in [
        "A_disc_model_rows", "B_disc_pre_rows", "C_n", "D_n", "total_variants",
        "transfer_variants", "total_tests", "variant_counts", "candidate_variants"]}, default=float)[:3000])
    print("DIAG_REL", json.dumps(diag["reliability"], default=float)[:1200])
    print("RT", json.dumps(led_rt[["universe", "slice", "variant_id", "n_eval", "d_brier_vs_price",
                                   "ci_lo", "ci_hi", "p_perm_game"]].to_dict("records"),
                          default=float)[:3000])


def holdout_phase():
    frozen = json.loads((OUT / "frozen_maps_r3.json").read_text())
    real = prep_real()
    rows = []
    # A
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
    # B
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
    # X C->B transfer on holdout B
    tr = frozen["transfer"]["C_to_B"]
    sl = slice_masks("X_C2B_target", hB)
    sl = {"all": np.ones(len(hB), bool), **sl}
    for sname, m in sl.items():
        if m.sum() == 0:
            continue
        sub = hB.loc[m].reset_index(drop=True)
        for item in tr["specs"]:
            sid = item["id"]; sp = item["spec"]; mp = tr["maps"].get(sid)
            if mp is None:
                continue
            pv = apply_spec(mp, sp, sub)
            rec = {"family": "X_C2B", "slice": sname, "variant_id": sid}
            rec.update(evaluate(sub, pv, sub["p"].values, sub["price"].values, "date"))
            rows.append(rec)
    # RT prior shrink on holdout B reference
    for sname, m in slice_masks("B_price", hB).items():
        if m.sum() == 0:
            continue
        sub = hB.loc[m].reset_index(drop=True)
        mp = {"kind": "fixed_shrink_logit", "w": 0.15, "c": 0.0}
        spec = {"kind": "fixed_shrink_logit", "w": 0.15}
        pv = apply_spec(mp, spec, sub)
        rec = {"family": "RT_logo", "slice": sname, "variant_id": "prior_shrink_logit_0.15"}
        rec.update(evaluate(sub, pv, sub["p"].values, sub["price"].values, "date"))
        rows.append(rec)
    led = pd.DataFrame(rows)
    led.to_csv(OUT / "holdout_ledger_r3.csv", index=False)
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
    print("HOLDOUT_DONE", json.dumps(summary, default=float)[:2000])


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
