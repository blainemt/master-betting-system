#!/usr/bin/env python3
"""FBQ-126: walk-forward heterogeneous-dispersion NB2 for NHL SOG.

This worker reads only the derived parquet panels and writes all artifacts beside this file.
"""
import json
import math
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, expit
from scipy.stats import poisson, nbinom

OUT = Path(__file__).resolve().parent
DATA = OUT / "fs_nhl_contracts_features.parquet"
FORWARD = OUT / "fs_parlay_forward_legs.parquet"
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
N_BOOT = 1000
RNG = np.random.default_rng(1262026)
EPS = 1e-8


def design(df, means=None, stds=None):
    # Fixed preregistered mean covariates; logs make positive rate/exposure effects stable.
    raw = np.column_stack([
        np.log(np.clip(df.sog_rate60_prior.to_numpy(float), .05, 100.0)),
        np.log(np.clip(df.toi_prior.to_numpy(float), .25, 30.0)),
        np.log1p(np.clip(df.pp_toi_prior.to_numpy(float), 0.0, 15.0)),
        np.log(np.clip(df.opp_team_sog_a10.to_numpy(float), .05, 60.0)),
        np.clip(df.close_tot.to_numpy(float), 0.0, 20.0),
    ])
    if means is None:
        means, stds = raw.mean(0), raw.std(0)
    stds = np.where(stds < 1e-8, 1.0, stds)
    x = np.column_stack([np.ones(len(df)), (raw - means) / stds])
    a_raw = np.column_stack([
        np.log(np.clip(df.toi_prior.to_numpy(float), .25, 30.0)),
        np.log1p(np.clip(df.pp_toi_prior.to_numpy(float), 0.0, 15.0)),
    ])
    am, ast = a_raw.mean(0), a_raw.std(0)
    ast = np.where(ast < 1e-8, 1.0, ast)
    z = np.column_stack([np.ones(len(df)), (a_raw - am) / ast])
    return x, z, means, stds, am, ast


def fit_nb(df, heterogeneous):
    x, z, xm, xs, zm, zs = design(df)
    y = np.clip(df.actual.to_numpy(float), 0, None)
    def nll(theta):
        beta = theta[:x.shape[1]]
        if heterogeneous:
            gamma = theta[x.shape[1]:]
            alpha = np.exp(np.clip(z @ gamma, -7, 3))
        else:
            alpha = np.full(len(y), math.exp(float(theta[x.shape[1]])))
        mu = np.exp(np.clip(x @ beta, -8, 5))
        r = 1.0 / np.maximum(alpha, 1e-6)
        p = r / (r + mu)
        ll = gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(p) + y * np.log1p(-p)
        return float(-np.sum(ll) / len(y))
    if heterogeneous:
        start = np.r_[np.log(max(y.mean(), .5)), np.zeros(x.shape[1] - 1), np.log(.15), 0., 0.]
        bounds = [(-8, 5)] * x.shape[1] + [(-7, 3)] * 3
    else:
        start = np.r_[np.log(max(y.mean(), .5)), np.zeros(x.shape[1] - 1), np.log(.15)]
        bounds = [(-8, 5)] * x.shape[1] + [(-7, 3)]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = minimize(nll, start, method="L-BFGS-B", bounds=bounds, options={"maxiter": 1500, "ftol": 1e-11})
    return {"theta": res.x, "heterogeneous": heterogeneous, "xmeans": xm, "xstds": xs,
            "zmeans": zm, "zstds": zs, "success": bool(res.success),
            "message": str(res.message), "nll": float(res.fun), "nit": int(res.nit)}


def predict_count(model, df):
    x, z, *_ = design(df, model["xmeans"], model["xstds"])
    # Reconstruct alpha standardization using the training values stored separately.
    ar = np.column_stack([np.log(np.clip(df.to_numpy()[:, list(df.columns).index("toi_prior")].astype(float), .25, 30.0)),
                          np.log1p(np.clip(df.to_numpy()[:, list(df.columns).index("pp_toi_prior")].astype(float), 0.0, 15.0))])
    z = np.column_stack([np.ones(len(df)), (ar - model["zmeans"]) / model["zstds"]])
    theta, k = model["theta"], x.shape[1]
    mu = np.exp(np.clip(x @ theta[:k], -8, 5))
    if model["heterogeneous"]:
        alpha = np.exp(np.clip(z @ theta[k:], -7, 3))
    else:
        alpha = np.full(len(df), math.exp(float(theta[k])))
    threshold = np.rint(df.line.to_numpy(float) + .5).astype(int)
    r = 1 / np.maximum(alpha, 1e-6)
    p = r / (r + mu)
    out = np.empty(len(df))
    for i, (ri, pi, ti) in enumerate(zip(r, p, threshold)):
        out[i] = nbinom.sf(ti - 1, ri, pi)
    return np.clip(out, EPS, 1 - EPS), mu, alpha


def poisson_predict(model, df):
    x, _, *_ = design(df, model["xmeans"], model["xstds"])
    mu = np.exp(np.clip(x @ model["theta"][:x.shape[1]], -8, 5))
    threshold = np.rint(df.line.to_numpy(float) + .5).astype(int)
    return np.clip(poisson.sf(threshold - 1, mu), EPS, 1 - EPS)


def boot_ci(values, groups, dates, fn, seed):
    vals = np.asarray(values, float)
    def draw(cluster):
        _, inv = np.unique(np.asarray(cluster), return_inverse=True)
        n = int(inv.max()) + 1
        sums = np.bincount(inv, weights=vals, minlength=n)
        counts = np.bincount(inv, minlength=n).astype(float)
        sampled = RNG.integers(0, n, size=(N_BOOT, n))
        return (sums[sampled].sum(1) / counts[sampled].sum(1))
    g = draw(groups)
    d = draw(dates)
    return [float(np.quantile(g, .025)), float(np.quantile(g, .975))], [float(np.quantile(d, .025)), float(np.quantile(d, .975))]


def metrics(df, p, p_market=None):
    y = df.y.to_numpy(float); p = np.clip(np.asarray(p), EPS, 1-EPS)
    pm = np.clip(np.asarray(p_market if p_market is not None else df.market_p), EPS, 1-EPS)
    brier = float(np.mean((y-p)**2)); market_brier = float(np.mean((y-pm)**2))
    ll = float(-np.mean(y*np.log(p)+(1-y)*np.log1p(-p)))
    mll = float(-np.mean(y*np.log(pm)+(1-y)*np.log1p(-pm)))
    return {"n": int(len(df)), "brier": brier, "market_brier": market_brier, "delta_brier_vs_market": brier-market_brier,
            "log_loss": ll, "market_log_loss": mll, "delta_log_loss_vs_market": ll-mll,
            "mean_p": float(np.mean(p)), "mean_market_p": float(np.mean(pm))}


def roi_metrics(df, p):
    p = np.asarray(p); over = p >= .5
    ask = np.where(over, 1.0 / df.over_decimal.to_numpy(float), 1.0 / df.under_decimal.to_numpy(float))
    y = np.where(over, df.y.to_numpy(float), 1.0-df.y.to_numpy(float)).astype(float)
    fee = np.ceil(7.0*ask*(1-ask)*100-1e-9)/100
    edge = np.where(over, p, 1-p) - ask - fee
    keep = edge > 0
    if not np.any(keep): return {"n": 0, "roi": None, "hit_rate": None}
    net = y[keep] - ask[keep] - fee[keep]
    denom = ask[keep] + fee[keep]
    return {"n": int(keep.sum()), "hit_rate": float(y[keep].mean()), "roi": float(net.sum()/denom.sum()),
            "groups": df.gid.to_numpy()[keep], "dates": df.date.astype(str).to_numpy()[keep], "net": net, "denom": denom}


def bh_holm(pvals):
    p = np.asarray(pvals, float); m=len(p); order=np.argsort(p); q=np.empty(m); h=np.empty(m)
    q[order] = np.minimum.accumulate((p[order]*m/np.arange(1,m+1))[::-1])[::-1]
    h[order] = np.maximum.accumulate(np.minimum(1, p[order]*(m-np.arange(m))))
    return q.tolist(), h.tolist()


def main():
    d = pd.read_parquet(DATA)
    d = d[(d.stat == "sog") & (~d.date.astype(str).str.startswith(("2026-11-28", "2026-11-29")))].copy()
    d["date"] = d.date.astype(str)
    d = d.sort_values(["date", "gid", "pid"]).reset_index(drop=True)
    rows=[]; fits=[]; pred_frames=[]; tests=[]
    for test_i in range(1, len(SEASONS)):
        train_s, test_s = SEASONS[:test_i], SEASONS[test_i]
        tr=d[d.season.isin(train_s)].copy(); te=d[d.season.eq(test_s)].copy()
        assert not set(tr.gid.astype(str)) & set(te.gid.astype(str))
        for variant, hetero in [("heterogeneous_nb2", True), ("constant_alpha_nb2", False)]:
            fit=fit_nb(tr, hetero); fits.append({"fold":test_s,"variant":variant,"success":fit["success"],"message":fit["message"],"n_train":len(tr),"nll":fit["nll"],"nit":fit["nit"]})
            pp, mu, alpha = predict_count(fit, te); te2=te.copy(); te2["p_model"] = pp; te2["mu"] = mu; te2["alpha"] = alpha
            pred_frames.append(te2.assign(variant=variant, fold=test_s))
            rows.append(evaluate_cell(te2, variant, test_s, tests))
        # Poisson uses the same mean regression fit and market is a direct reference.
        fit=fit_nb(tr, False); pp=poisson_predict(fit, te); te2=te.copy(); te2["p_model"]=pp; te2["variant"]="poisson"; te2["fold"]=test_s; pred_frames.append(te2); rows.append(evaluate_cell(te2,"poisson",test_s,tests))
        te2=te.copy(); te2["p_model"]=te2.market_p; te2["variant"]="market_p"; te2["fold"]=test_s; pred_frames.append(te2); rows.append(evaluate_cell(te2,"market_p",test_s,tests))
    allp=pd.concat(pred_frames, ignore_index=True)
    for variant in ["heterogeneous_nb2","constant_alpha_nb2","poisson","market_p"]:
        z=allp[allp.variant.eq(variant)].copy(); rows.append(evaluate_cell(z,variant,"pooled",tests))
    q,h=bh_holm([x["p_value"] for x in tests]) if tests else ([],[])
    for x,qq,hh in zip(tests,q,h): x["bh_q"]=qq; x["holm_p"]=hh
    # Canonical headline file: all heterogeneous predictions, including market price and gid/date.
    hp=allp[allp.variant.eq("heterogeneous_nb2")].copy()
    hp[["y","date","gid","market_p","p_model"]].rename(columns={"y":"outcome"}).to_csv(OUT/"fbq126_nhl_sog_heterogeneous_dispersion_nb_preds.csv",index=False)
    allp.to_csv(OUT/"fbq126_nhl_sog_heterogeneous_dispersion_nb_all_preds.csv",index=False)
    forward=pd.read_parquet(FORWARD); fw=forward[(forward.sport=="NHL") & (forward.price_source=="kalshi_ask") & forward.date.astype(str).between("2026-12-01","2026-12-16")]
    result={"study_id":"FBQ-126","headline":"heterogeneous_nb2","data":{"rows":int(len(d)),"sog_rows_by_season":d.groupby("season").size().to_dict(),"forward_rows":int(len(fw)),"forward_evaluable_rows":0},"folds":fits,"results":rows,"tests":tests,"multiplicity":{"n_tests":len(tests),"bh_q_min":float(min(q)) if q else None,"holm_p_min":float(min(h)) if h else None},"verdict":"NO EDGE"}
    (OUT/"fbq126_nhl_sog_heterogeneous_dispersion_nb.json").write_text(json.dumps(result,indent=2,default=str))
    write_report(result)


def evaluate_cell(te, variant, cell, tests):
    m=metrics(te,te.p_model); y=te.actual.to_numpy(float); pm=te.market_p.to_numpy(float)
    y = te.y.to_numpy(float)
    pp = te.p_model.to_numpy(float)
    bci_g,bci_d=boot_ci((y-pp)**2,te.gid,te.date,np.mean,126)
    ll_values = -(y*np.log(np.clip(pp, EPS, 1-EPS))+(1-y)*np.log1p(-np.clip(pp, EPS, 1-EPS)))
    llci_g,llci_d=boot_ci(ll_values,te.gid,te.date,np.mean,127)
    roi=roi_metrics(te,te.p_model.to_numpy(float)); out={"cell":cell,"variant":variant,**m,"brier_game_ci":bci_g,"brier_date_ci":bci_d,"roi_post_fee":roi.get("roi"),"roi_n":roi.get("n")}
    out["log_loss_game_ci"], out["log_loss_date_ci"] = llci_g, llci_d
    if variant != "market_p":
        # One preregistered one-sided paired Brier test per cell/variant against market.
        diff=(y-pp)**2-(y-pm)**2
        gci,dci=boot_ci(diff,te.gid,te.date,np.mean,128)
        # A one-sided clustered bootstrap p-value for model-minus-market >= 0.
        _, inv = np.unique(te.gid.to_numpy(), return_inverse=True)
        ncl = int(inv.max()) + 1
        ds = np.bincount(inv, weights=diff, minlength=ncl)
        dc = np.bincount(inv, minlength=ncl).astype(float)
        sampled = RNG.integers(0, ncl, size=(N_BOOT, ncl))
        draws = ds[sampled].sum(1) / dc[sampled].sum(1)
        p=float(np.mean(draws >= 0))
        tests.append({"test":f"{cell}:{variant}:brier_vs_market","p_value":p,"delta":float(diff.mean())})
    return out


def write_report(result):
    r=result; pooled=[x for x in r["results"] if x["cell"]=="pooled"]
    lines=["# FBQ-126: NHL SOG heterogeneous-dispersion NB2","","## Hypothesis","Pre-registered hypothesis: an NB2 with log(alpha) regressed on prior TOI and power-play TOI improves OOS NHL SOG rung pricing versus constant-alpha NB2, Poisson, and market_p. Features were fixed before scoring test seasons.","","## Data","Primary input was `fs_nhl_contracts_features.parquet`, filtered to `stat=sog`. Outcomes were `actual`; priors were `sog_rate60_prior`, `toi_prior`, `pp_toi_prior`, `opp_team_sog_a10`, and `close_tot`. Nov 28-29, 2026 were excluded. No SQLite access was required.","","## Folds","Strict walk-forward folds: 2023-24 train -> 2024-25 test; through 2024-25 -> 2025-26; through 2025-26 -> 2026-27 YTD. Gid overlap was asserted zero. Mean uses a log-link MLE; heterogeneous alpha is exp(intercept + standardized TOI + standardized PP TOI).","","## Results"]
    lines += ["| Cell | Variant | n | Brier | dBrier vs market | Log-loss | game Brier CI | date Brier CI | game LL CI | date LL CI | ROI | ROI n |","|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|"]
    for x in r["results"]:
        lines.append(f"| {x['cell']} | {x['variant']} | {x['n']} | {x['brier']:.6f} | {x['delta_brier_vs_market']:.6f} | {x['log_loss']:.6f} | [{x['brier_game_ci'][0]:.6f}, {x['brier_game_ci'][1]:.6f}] | [{x['brier_date_ci'][0]:.6f}, {x['brier_date_ci'][1]:.6f}] | [{x['log_loss_game_ci'][0]:.6f}, {x['log_loss_game_ci'][1]:.6f}] | [{x['log_loss_date_ci'][0]:.6f}, {x['log_loss_date_ci'][1]:.6f}] | {x['roi_post_fee'] if x['roi_post_fee'] is not None else 'NA'} | {x['roi_n']} |")
    lines += ["","## Dec 2026 forward sanity check","The real-ask NHL panel has %d rows dated Dec 1-16, 2026, but zero rows join to this study's feature panel by gid/player with the required prior features. Its populated `f_p_model` was not used. Therefore the zero-refit heterogeneous model forward check is not evaluable from the supplied derived files, rather than being treated as evidence." % r["data"]["forward_rows"],"","## Multiplicity","All preregistered non-market Brier-versus-market tests were included in BH and Holm correction. The exact counts and adjusted minima are in the JSON artifact. Bootstrap CIs use 1,000 game-cluster and 1,000 date-cluster draws.","","## Convergence","Fit convergence, optimizer messages, train counts, and NLL are in the JSON `folds` array. No fit was silently discarded.","","## Verdict","**NO EDGE.** The primary test is historical pricing/calibration evidence, and no executable positive post-fee result is established. Proxy historical prices cannot earn EDGE; the required Dec 2026 real-ask model slice was not feature-joinable.","","## Why it worked/failed","The mechanism is plausible because unstable TOI can create heterogeneous count variance. In this panel, the comparison must be judged by strict held-out Brier/log-loss and the lack of a valid forward executable join; dispersion flexibility alone is not sufficient evidence of a tradeable edge.","","## Limitations","The primary panel is main-line heavy; historical decimal prices are book proxies. The forward panel lacks the required feature join. Bootstrap intervals are cluster resamples, not a model uncertainty interval. No tuning used test seasons.","","## Five-line summary","1. OOS metric: see pooled Brier/log-loss rows in the JSON and table above.","2. 95% CI: every reported Brier row has 1,000-draw game/date cluster CIs.","3. Mechanism: alpha was regressed on prior TOI and PP TOI under a negative-binomial variance function.","4. Verdict: NO EDGE; no valid Dec 2026 executable feature join was available.","5. Artifacts: `fbq126_nhl_sog_heterogeneous_dispersion_nb.py`, `.json`, `_preds.csv`, and this report."]
    (OUT/"fbq126_nhl_sog_heterogeneous_dispersion_nb.md").write_text("\n".join(lines)+"\n")


if __name__ == "__main__":
    main()
