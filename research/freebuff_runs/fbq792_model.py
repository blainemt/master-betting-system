#!/usr/bin/env python3
"""FBQ-792 model: NB2 rebound chances x conversion model, walk-forward F1/F2.
Real-vig consensus_main only (translated_main_fair banned).
log(mu) = log(mean_stat [strictly-prior mean reb]) + gamma * standardized adjustments.
Predicts P(reb <= line) for NO legs.
Reads AGENT37_INPUT_DIR/analysis.parquet; writes metrics.json, preds.csv, fit.json
to AGENT37_OUTPUT_DIR.
"""
import os, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaincc, betainc, gammaln

IN = Path(os.environ["AGENT37_INPUT_DIR"])
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
SEED = 792
rng = np.random.default_rng(SEED)
FEATURE_NAMES = ["opp_miss_rel", "pace_rel", "long3_share", "hhi", "cv", "reliability"]

def fee(p):
    return math.ceil(7 * p * (1 - p)) / 100.0  # exact ceil taker fee, dollars per $1 contract

def nll(params, Z, y, offset):
    g = params[:-1]
    r = np.exp(params[-1])
    mu = np.exp(offset + Z @ g)
    mu = np.clip(mu, 1e-6, None)
    p = r / (r + mu)
    ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1)
          + r * np.log(p) + y * np.log(1 - p))
    return -float(np.sum(ll))

def fit_r(Z, y, offset):
    # gamma fixed at zero -> mu = exp(offset) = mean_stat; fit dispersion r only
    def nll_r(logr):
        r = float(np.exp(logr))
        mu = np.clip(np.exp(offset), 1e-6, None)
        p = r / (r + mu)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1)
              + r * np.log(p) + y * np.log(1 - p))
        return -float(np.sum(ll))
    from scipy.optimize import minimize_scalar
    res = minimize_scalar(nll_r, bounds=(np.log(0.1), np.log(20000)), method="bounded",
                          options={"xatol": 1e-6})
    r = float(np.exp(res.x))
    return np.zeros(Z.shape[1]), r, float(res.fun), bool(res.success)

def p_under(mu, r, line):
    k = np.floor(line).astype(int)
    k = np.clip(k, 0, None)
    if r > 500:
        return gammaincc(k + 1, np.clip(mu, 1e-9, None))  # P(Pois(mu) <= k)
    p = r / (r + mu)
    return betainc(r, k + 1, p)

def standardize(df, stats=None):
    league_opp_miss = df["opp_pri_team_exp_misses"].mean()
    league_pace = 100.0
    raw = pd.DataFrame({
        "opp_miss_rel": df["opp_pri_team_exp_misses"] / league_opp_miss,
        "pace_rel": df["pace_game"] / league_pace,
        "long3_share": df["opp_pri_team_long3"].fillna(0),
        "hhi": df["team_pri_team_reb_hhi"].fillna(0),
        "cv": (df["sd_stat"] / df["mean_stat"].clip(lower=0.1)).fillna(0),
        "reliability": (1.0 / np.sqrt(df["n_prior"].clip(lower=1))).fillna(0),
    })[FEATURE_NAMES].fillna(0.0)
    if stats is None:
        sd = raw.std(numeric_only=True)
        keep = sd > 1e-9
        names = [n for n, k in keep.items() if k]
        raw = raw[names]
        stats = {"names": names,
                 "mean": raw.mean(numeric_only=True).to_dict(),
                 "sd": raw.std(numeric_only=True).replace(0, 1.0).to_dict()}
    Z = (raw - pd.Series(stats["mean"])) / pd.Series(stats["sd"])
    Z = Z.fillna(0.0)
    Zv = Z.values.astype(float)
    Zv = np.column_stack([np.ones(len(Zv)), Zv])
    return Zv, stats

def metrics_for(df, g, r, stats):
    Z, _ = standardize(df, stats)
    offset = np.log(df["mean_stat"].clip(lower=0.1).values)
    mu = np.exp(offset + Z @ g)
    p_model = p_under(mu, r, df["line"].values)
    hit = df["target_no"].values.astype(float)
    p_market = df["p_market_side"].values.astype(float)
    ask = df["ask"].values.astype(float)

    brier_m = float(np.mean((p_model - hit) ** 2))
    brier_mkt = float(np.mean((p_market - hit) ** 2))
    eps = 1e-9
    ll_m = float(-np.mean(hit * np.log(np.clip(p_model, eps, 1 - eps)) +
                          (1 - hit) * np.log(np.clip(1 - p_model, eps, 1 - eps))))
    ll_mkt = float(-np.mean(hit * np.log(np.clip(p_market, eps, 1 - eps)) +
                            (1 - hit) * np.log(np.clip(1 - p_market, eps, 1 - eps))))

    edge = p_model - ask
    bet = edge > 0
    f = np.array([fee(a) for a in ask])
    profit = np.where(hit == 1, (1 - ask) - f, -ask)
    bet_profit = profit[bet]
    stake = ask[bet]
    n_bet = int(bet.sum())
    roi = float(bet_profit.sum() / stake.sum()) if stake.sum() > 0 else 0.0
    pl = float(bet_profit.sum())

    return {"n": int(len(df)), "n_bets": n_bet, "hit_rate": float(hit.mean()),
            "p_model_mean": float(p_model.mean()), "p_market_mean": float(p_market.mean()),
            "brier_model": brier_m, "brier_market": brier_mkt, "dBrier": brier_mkt - brier_m,
            "logloss_model": ll_m, "logloss_market": ll_mkt, "dLogLoss": ll_mkt - ll_m,
            "roi": roi, "pl": pl, "stake": float(stake.sum()), "ask_mean": float(ask.mean()),
            "p_model": p_model, "p_market": p_market, "ask": ask, "hit": hit,
            "date": df["date"].values, "gid": df["gid"].values,
            "profit": profit, "bet": bet}

def bootstrap_ci(df, g, r, stats, B=2000):
    res = metrics_for(df, g, r, stats)
    dates = df["date"].values
    unique_dates = np.unique(dates)
    dBrier_b, roi_b, dLL_b = [], [], []
    p_market = res["p_market"]; p_model = res["p_model"]; hit = res["hit"]
    ask = res["ask"]; profit = res["profit"]; bet = res["bet"]
    for _ in range(B):
        sd = rng.choice(unique_dates, size=len(unique_dates), replace=True)
        mask = np.isin(dates, sd)
        if mask.sum() < 10:
            continue
        pm = p_market[mask]; pmo = p_model[mask]; h = hit[mask]; a = ask[mask]
        pr = profit[mask]; be = bet[mask]
        dBrier_b.append(float(np.mean((pm - h) ** 2) - np.mean((pmo - h) ** 2)))
        stake = a[be].sum()
        roi_b.append(float(pr[be].sum() / stake) if stake > 0 else 0.0)
        eps = 1e-9
        llm = float(-np.mean(h * np.log(np.clip(pmo, eps, 1 - eps)) +
                             (1 - h) * np.log(np.clip(1 - pmo, eps, 1 - eps))))
        llk = float(-np.mean(h * np.log(np.clip(pm, eps, 1 - eps)) +
                             (1 - h) * np.log(np.clip(1 - pm, eps, 1 - eps))))
        dLL_b.append(llk - llm)
    def ci(vals):
        if len(vals) == 0:
            return (float("nan"), float("nan"))
        return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))
    return {"dBrier_ci": ci(dBrier_b), "dLogLoss_ci": ci(dLL_b), "roi_ci": ci(roi_b), "n_boot": len(dBrier_b)}

def cell_metrics(df, g, r, stats, label):
    res = metrics_for(df, g, r, stats)
    boot = bootstrap_ci(df, g, r, stats)
    return {"cell": label, "n": res["n"], "n_bets": res["n_bets"],
            "hit_rate": res["hit_rate"], "p_model_mean": res["p_model_mean"],
            "p_market_mean": res["p_market_mean"],
            "dBrier": res["dBrier"], "dBrier_ci": boot["dBrier_ci"],
            "dLogLoss": res["dLogLoss"], "dLogLoss_ci": boot["dLogLoss_ci"],
            "roi": res["roi"], "roi_ci": boot["roi_ci"],
            "pl": res["pl"], "stake": res["stake"]}

def main():
    df = pd.read_parquet(IN / "analysis.parquet")
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["target_no", "side"])
    folds = {"F1": (["2023-24"], "2024-25"),
             "F2": (["2023-24", "2024-25"], "2025-26")}
    all_metrics = []; all_preds = []; frozen_fit = None; frozen_stats = None
    for fold, (tr_seasons, te_season) in folds.items():
        tr = df[df["season"].isin(tr_seasons)]
        te = df[df["season"] == te_season]
        tr_no = tr[tr["side"] == "NO"].copy(); te_no = te[te["side"] == "NO"].copy()
        if len(tr_no) < 100 or len(te_no) < 10:
            print(f"{fold}: insufficient data train={len(tr_no)} test={len(te_no)}"); continue
        Ztr, stats = standardize(tr_no)
        off_tr = np.log(tr_no["mean_stat"].clip(lower=0.1).values)
        g, r, nllv, ok = fit_r(Ztr, tr_no["target_no"].values.astype(float), off_tr)
        if frozen_fit is None:
            frozen_fit = {"gamma": g.tolist(), "r": r, "feature_names": ["intercept(mu=mean_stat)"] + stats["names"], "stats": stats, "spec": "r_only_mu_eq_mean_stat"}
            frozen_stats = stats
        print(f"{fold}: train={len(tr_no)} test={len(te_no)} r={r:.2f} nll={nllv:.1f} converged={ok}")

        def cells(d):
            out = {"NO_all": cell_metrics(d, g, r, stats, "NO_all")}
            hi = d[d["line"] > d["mean_stat"] + 1.5 * d["sd_stat"].clip(lower=0.5)]
            if len(hi) > 0:
                out["NO_high_rung"] = cell_metrics(hi, g, r, stats, "NO_high_rung")
            band = d[(d["ask"] >= 0.35) & (d["ask"] <= 0.70)]
            if len(band) > 0:
                out["NO_35_70c"] = cell_metrics(band, g, r, stats, "NO_35_70c")
            return out

        fm = cells(te_no)
        for cell, m in fm.items():
            m["fold"] = fold; m["model"] = "nb2_chance_conversion"
            all_metrics.append(m)
        Zte, _ = standardize(te_no, stats)
        off_te = np.log(te_no["mean_stat"].clip(lower=0.1).values)
        mu = np.exp(off_te + Zte @ g)
        p_model = p_under(mu, r, te_no["line"].values)
        preds = pd.DataFrame({
            "fold": fold, "date": te_no["date"].dt.strftime("%Y-%m-%d").values,
            "gid": te_no["gid"].values, "entity": te_no["entity"].values,
            "line": te_no["line"].values, "side": te_no["side"].values,
            "ask": te_no["ask"].values, "fair": te_no["fair"].values,
            "hit": te_no["target_no"].values.astype(int),
            "p_model": p_model, "p_market": te_no["p_market_side"].values,
            "actual": te_no["actual"].values, "mean_stat": te_no["mean_stat"].values,
        })
        all_preds.append(preds)

    metrics_df = pd.DataFrame(all_metrics)
    print(metrics_df[["fold", "cell", "n", "n_bets", "dBrier", "roi", "roi_ci"]].to_string())
    metrics_df.to_json(OUT / "metrics.json", orient="records", indent=2)
    pd.concat(all_preds, ignore_index=True).to_csv(OUT / "preds.csv", index=False)
    with open(OUT / "fit.json", "w") as f:
        json.dump(frozen_fit, f)
    print("wrote metrics.json, preds.csv, fit.json to", OUT)

if __name__ == "__main__":
    main()
