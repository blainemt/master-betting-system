"""FBQ-189: NBA favorite vs underdog alt-spread asymmetry, cushions 6.5-16.5, walk-forward.

Read-only inputs:
  research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv
Outputs (inside research/freebuff_runs/ only):
  fbq189_nba_fav_dog_alt_spread_asymmetry.json
  fbq189_games_clean.csv   (small derived game table)

Definitions
  z = home_margin + home_spread  (home residual vs closing line; home covers closing if z>0)
  Rung k for home  : covers iff z + k > 0       (home line = home_spread + k, own perspective)
  Rung k for away  : covers iff z < k           (away line = -home_spread + k)
  Fav = side with negative closing spread; Dog = positive spread. Spread==0 games excluded from fav/dog.
  Cover probability per model: p_home(k)=P(z>-k), p_away(k)=P(z<k).
  Symmetric Gaussian (mu=0) gives p_home=p_away=Phi(k/s): this is the IDEA-370 baseline.
Folds
  F1: train 2023-24 -> test 2024-25 ; F2: train 2023-24..2024-25 -> test 2025-26
  F3 (2026-27 YTD) is NOT available in permitted sources -> reported as unavailable.
  Nov 28-29 excluded everywhere. Zero event_id overlap asserted.
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy import optimize, stats

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "/workspace/master-betting/research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
OUT_JSON = os.path.join(HERE, "fbq189_nba_fav_dog_alt_spread_asymmetry.json")
OUT_CSV = os.path.join(HERE, "fbq189_games_clean.csv")
B = 2000
RNG = np.random.default_rng(189)
KS_ASYM = [6.5, 8.5, 10.5, 12.5, 14.5, 16.5]
KS_ASYM_FULL = [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5]
KS_MODEL = [8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5]
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = {"F1": (["2023-24"], "2024-25"), "F2": (["2023-24", "2024-25"], "2025-26")}


# ----------------------------------------------------------------- data
def load():
    d = pd.read_csv(SRC)
    n0 = len(d)
    d = d.dropna(subset=["home_spread", "home_score", "away_score"]).copy()
    d["game_date"] = pd.to_datetime(d["game_date"])
    excl_nov = d["game_date"].dt.strftime("%m-%d").isin(["11-28", "11-29"])
    n_nov = int(excl_nov.sum())
    d = d[~excl_nov].copy()
    d["margin"] = d["home_score"].astype(float) - d["away_score"].astype(float)
    d["hs"] = d["home_spread"].astype(float)
    d["z"] = d["margin"] + d["hs"]
    d["date"] = d["game_date"].dt.strftime("%Y-%m-%d")
    d["gid"] = d["event_id"].astype(str)
    assert d["gid"].is_unique, "duplicate event_id"
    info = {"rows_raw": n0, "rows_dropped_missing_spread_or_score": n0 - len(d) - n_nov,
            "nov28_29_excluded": n_nov, "rows_used": len(d)}
    keep_cols = ["season", "gid", "date", "home_team", "away_team", "home_score", "away_score", "hs", "margin", "z", "total"]
    d[keep_cols].to_csv(OUT_CSV, index=False)
    return d, info


# ----------------------------------------------------------------- rows
def rung_rows(d, ks):
    """One row per (game, side, k). side in {home, away}; fav/dog tag from closing spread."""
    recs = []
    z = d["z"].values
    hs = d["hs"].values
    gid = d["gid"].values
    dt = d["date"].values
    season = d["season"].values
    for k in ks:
        for side in ("home", "away"):
            if side == "home":
                cov = (z + k) > 0
                line = hs + k
            else:
                cov = (z - k) < 0
                line = -hs + k
            fav = (hs < 0) if side == "home" else (hs > 0)
            dog = (hs > 0) if side == "home" else (hs < 0)
            push = np.isclose(z, -k) if side == "home" else np.isclose(z, k)
            ok = ~push & (hs != 0)
            recs.append(pd.DataFrame({
                "gid": gid, "date": dt, "season": season, "side": side, "k": k,
                "y": cov.astype(float), "fav": fav, "dog": dog, "line": line, "ok": ok,
                "z": z, "hs": hs,
            }))
    r = pd.concat(recs, ignore_index=True)
    return r[r["ok"]].reset_index(drop=True)


# ----------------------------------------------------------------- distributions
def fs_skewt_logpdf(z, mu, sig, nu, gam):
    u = (z - mu) / sig
    c = 2.0 / (gam + 1.0 / gam)
    g_pos = stats.t.pdf(u * gam, nu)
    g_neg = stats.t.pdf(u / gam, nu)
    f = c * np.where(u >= 0, g_pos, g_neg) / sig
    return np.log(np.maximum(f, 1e-300))


def fs_skewt_cdf(x, mu, sig, nu, gam):
    """Closed-form Fernandez-Steel skew-t CDF (verified to integrate to 1)."""
    u = (np.asarray(x, float) - mu) / sig
    c = 2.0 / (gam + 1.0 / gam)
    F0 = gam * gam / (1.0 + gam * gam)
    left = c * gam * stats.t.cdf(u / gam, nu)
    right = F0 + c / gam * (stats.t.cdf(u * gam, nu) - 0.5)
    return np.where(u < 0, left, right)


def fit_skewt(z):
    def nll(th):
        mu, ls, lnu, lg = th
        sig, nu, gam = math.exp(ls), 2.0 + math.exp(lnu), math.exp(lg)
        return -np.sum(fs_skewt_logpdf(z, mu, sig, nu, gam))
    s0 = np.std(z)
    best = None
    for lg0 in (-0.2, 0.0, 0.2):
        r = optimize.minimize(nll, [np.mean(z), math.log(s0), math.log(6.0), lg0], method="Nelder-Mead",
                              options={"maxiter": 4000, "xatol": 1e-6, "fatol": 1e-8})
        if best is None or r.fun < best.fun:
            best = r
    mu, ls, lnu, lg = best.x
    return {"mu": mu, "sig": math.exp(ls), "nu": 2.0 + math.exp(lnu), "gam": math.exp(lg), "nll": best.fun}


def fit_sym_t(z):
    def nll(th):
        ls, lnu = th
        sig, nu = math.exp(ls), 2.0 + math.exp(lnu)
        return -np.sum(stats.t.logpdf(z / sig, nu) - math.log(sig))
    r = optimize.minimize(nll, [math.log(np.std(z)), math.log(6.0)], method="Nelder-Mead")
    return {"sig": math.exp(r.x[0]), "nu": 2.0 + math.exp(r.x[1]), "nll": r.fun}


def fit_al(z):
    def nll(th):
        lk, loc, ls = th
        k, sc = math.exp(lk), math.exp(ls)
        return -np.sum(stats.laplace_asymmetric.logpdf(z, k, loc=loc, scale=sc))
    best = None
    for k0 in (0.8, 1.0, 1.25):
        r = optimize.minimize(nll, [math.log(k0), np.median(z), math.log(np.std(z) / 1.4)], method="Nelder-Mead",
                              options={"maxiter": 4000})
        if best is None or r.fun < best.fun:
            best = r
    lk, loc, ls = best.x
    return {"kappa": math.exp(lk), "loc": loc, "scale": math.exp(ls), "nll": best.fun}


def fit_gauss(z, zero_mean):
    mu = 0.0 if zero_mean else float(np.mean(z))
    sig = float(np.sqrt(np.mean((z - mu) ** 2)))
    nll = -np.sum(stats.norm.logpdf(z, mu, sig))
    return {"mu": mu, "sig": sig, "nll": float(nll)}


MODELS = ["G0_sym_gauss_mu0", "G1_gauss_fitmu", "T0_sym_t_mu0", "ST_skewt_fitted", "AL_asym_laplace", "EMP_empirical"]


def fit_all(ztr):
    fits = {}
    fits["G0_sym_gauss_mu0"] = fit_gauss(ztr, True)
    fits["G1_gauss_fitmu"] = fit_gauss(ztr, False)
    fits["T0_sym_t_mu0"] = fit_sym_t(ztr)
    fits["ST_skewt_fitted"] = fit_skewt(ztr)
    fits["AL_asym_laplace"] = fit_al(ztr)
    fits["EMP_empirical"] = {"ztr": np.sort(ztr)}
    return fits


def cdf_of(name, fit, x):
    if name == "G0_sym_gauss_mu0":
        return stats.norm.cdf(x, fit["mu"], fit["sig"])
    if name == "G1_gauss_fitmu":
        return stats.norm.cdf(x, fit["mu"], fit["sig"])
    if name == "T0_sym_t_mu0":
        return stats.t.cdf(x / fit["sig"], fit["nu"])
    if name == "ST_skewt_fitted":
        return fs_skewt_cdf(x, fit["mu"], fit["sig"], fit["nu"], fit["gam"])
    if name == "AL_asym_laplace":
        return stats.laplace_asymmetric.cdf(x, fit["kappa"], loc=fit["loc"], scale=fit["scale"])
    if name == "EMP_empirical":
        zt = fit["ztr"]
        return np.searchsorted(zt, x, side="right") / len(zt)
    raise KeyError(name)


def model_prob(name, fit, rows):
    """Per row cover probability. home: P(z > -k) = 1-F(-k); away: P(z < k) = F(k)."""
    k = rows["k"].values
    is_home = (rows["side"].values == "home")
    F_neg = cdf_of(name, fit, -k)
    F_pos = cdf_of(name, fit, k)
    p = np.where(is_home, 1.0 - F_neg, F_pos)
    return np.clip(p, 1e-6, 1 - 1e-6)


# ----------------------------------------------------------------- bootstrap helpers
def boot_mean_diff(vals, groups, B=B, rng=RNG):
    """Cluster bootstrap of the mean of row-level values (rows resampled as whole clusters)."""
    g_codes, g_idx = np.unique(groups, return_inverse=True)
    G = len(g_codes)
    S = np.bincount(g_idx, weights=vals, minlength=G)
    N = np.bincount(g_idx, minlength=G).astype(float)
    W = rng.multinomial(G, np.ones(G) / G, size=B).astype(float)
    num = W @ S
    den = W @ N
    boots = num / np.maximum(den, 1e-12)
    est = S.sum() / N.sum()
    return est, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)), float((boots <= 0).mean()), boots


def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    o = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank, i in reversed(list(enumerate(o, 1))):
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q.tolist()


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    o = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(o):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj.tolist()


def fee_taker(q):
    return math.ceil(0.07 * q * (1 - q) * 100) / 100.0


def fee_maker(q):
    return math.ceil(0.0175 * q * (1 - q) * 100) / 100.0


def breakeven_ask(p, fee_fn):
    """Max ask (cents grid) such that p - ask - fee(ask) >= 0."""
    best = None
    for c in range(1, 100):
        q = c / 100.0
        if p - q - fee_fn(q) >= 0:
            best = q
    return best


# ----------------------------------------------------------------- analysis
def asymmetry_block(d):
    """Per season, per cushion: fav vs dog hit rates (one fav and one dog row per game)."""
    out = {"per_season": {}}
    cells = []
    for s in SEASONS + ["ALL"]:
        ds = d if s == "ALL" else d[d["season"] == s]
        ds = ds[ds["hs"] != 0]
        out["per_season"][s] = {"n_games_nonpickem": int(len(ds))}
        for k in KS_ASYM_FULL:
            # per-game fav / dog cover indicators
            hs = ds["hs"].values
            z = ds["z"].values
            fav_home = hs < 0
            fav_cov = np.where(fav_home, (z + k) > 0, (z - k) < 0)
            dog_cov = np.where(fav_home, (z - k) < 0, (z + k) > 0)
            # pushes: exclude game-level k where z == -k or z == k
            push = np.isclose(z, -k) | np.isclose(z, k)
            keep = ~push
            fc, dc = fav_cov[keep].astype(float), dog_cov[keep].astype(float)
            gids = ds["gid"].values[keep]
            diff = dc - fc
            est, lo, hi, p1, _ = boot_mean_diff(diff, gids)
            dates = ds["date"].values[keep]
            est_d, lo_d, hi_d, p1_d, _ = boot_mean_diff(diff, dates)
            rec = {
                "k": k, "n": int(keep.sum()),
                "fav_hit": float(fc.mean()), "dog_hit": float(dc.mean()),
                "dog_minus_fav": float(est),
                "ci95_game": [lo, hi], "p_le0_game": p1,
                "ci95_date": [lo_d, hi_d], "p_le0_date": p1_d,
            }
            out["per_season"][s][str(k)] = rec
            cells.append(rec)
    # BH across per-season, per-cushion cells (excluding ALL row)
    seasonal = [c for s in SEASONS for c in [out["per_season"][s][str(k)] for k in KS_ASYM_FULL] if True]
    seasonal_keys = [(s, k) for s in SEASONS for k in KS_ASYM_FULL]
    pv = [out["per_season"][s][str(k)]["p_le0_game"] for s, k in seasonal_keys]
    qv = bh(pv)
    for (s, k), q in zip(seasonal_keys, qv):
        out["per_season"][s][str(k)]["bh_q_one_sided_dog_gt_fav"] = q
    return out


def run_fold(d, fold, train_seasons, test_season):
    tr = d[d["season"].isin(train_seasons)]
    te = d[d["season"] == test_season]
    assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap"
    fits = fit_all(tr["z"].values)
    rows_te = rung_rows(te, KS_MODEL)
    probs = {m: model_prob(m, fits[m], rows_te) for m in MODELS}
    # Fixed selection set = symmetric Gaussian p >= 0.80 (paired across models)
    sel = probs["G0_sym_gauss_mu0"] >= 0.80
    rs = rows_te[sel].reset_index(drop=True)
    ps = {m: probs[m][sel] for m in MODELS}
    y = rs["y"].values
    base_brier = (ps["G0_sym_gauss_mu0"] - y) ** 2
    rec = {
        "fold": fold, "train_seasons": train_seasons, "test_season": test_season,
        "n_train_games": int(len(tr)), "n_test_games": int(len(te)),
        "n_test_rows_all": int(len(rows_te)), "n_selected_rows_p_ge_0.80_G0": int(len(rs)),
        "n_selected_games": int(rs["gid"].nunique()),
        "fits": {m: {k: (float(v) if np.isscalar(v) else None) for k, v in fits[m].items() if np.isscalar(v)} for m in MODELS if m != "EMP_empirical"},
        "models": {},
    }
    rec["fits"]["EMP_empirical"] = {"n": int(len(tr))}
    for m in MODELS:
        pm = ps[m]
        brier = (pm - y) ** 2
        ll = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        ll0 = -(y * np.log(ps["G0_sym_gauss_mu0"]) + (1 - y) * np.log(1 - ps["G0_sym_gauss_mu0"]))
        diff_b = brier - base_brier
        est, lo, hi, p1, _ = boot_mean_diff(diff_b, rs["gid"].values)
        est_d, lo_d, hi_d, _, _ = boot_mean_diff(diff_b, rs["date"].values)
        est_ll, lo_ll, hi_ll, _, _ = boot_mean_diff(ll - ll0, rs["gid"].values)
        # model-own selection (secondary)
        own = probs[m] >= 0.80
        own_y = rows_te["y"].values[own]
        own_p = probs[m][own]
        rec["models"][m] = {
            "mean_p_selected": float(pm.mean()),
            "hit_rate_selected": float(y.mean()),
            "brier_selected": float(brier.mean()),
            "brier_G0_selected": float(base_brier.mean()),
            "delta_brier_vs_G0_game": est, "ci95_game": [lo, hi], "p_le0_boot_game": p1,
            "delta_brier_vs_G0_date": est_d, "ci95_date": [lo_d, hi_d],
            "delta_logloss_vs_G0_game": est_ll, "ci95_logloss_game": [lo_ll, hi_ll],
            "brier_all_rows": float(((probs[m] - rows_te["y"].values) ** 2).mean()),
            "brier_all_rows_G0": float(((probs["G0_sym_gauss_mu0"] - rows_te["y"].values) ** 2).mean()),
            "own_selected_p_ge_0.80_n": int(own.sum()),
            "own_selected_brier": float(((own_p - own_y) ** 2).mean()) if own.sum() else None,
        }
    # side split of selected rows, calibration
    side = rs["side"].values
    fav = rs["fav"].values
    rec["side_split_selected"] = {}
    for label, mask in (("fav_side", fav), ("dog_side", rs["dog"].values)):
        rec["side_split_selected"][label] = {}
        for m in MODELS:
            pm = ps[m][mask]
            yy = y[mask]
            rec["side_split_selected"][label][m] = {
                "n": int(mask.sum()), "mean_p": float(pm.mean()) if mask.sum() else None,
                "hit": float(yy.mean()) if mask.sum() else None,
            }
    # Side-specific realized hit rates on the selected rows, game-clustered CIs
    rec["side_hit_ci_game"] = {}
    for label, mask in (("fav_side", fav), ("dog_side", rs["dog"].values)):
        yy = y[mask].astype(float)
        est, lo, hi, p1, _ = boot_mean_diff(yy, rs["gid"].values[mask])
        rec["side_hit_ci_game"][label] = {"n": int(mask.sum()), "hit": est, "ci95_game": [lo, hi]}
    # Break-even ask under taker and maker fee (per-contract).
    # (a) model-implied: max ask where model mean p - ask - fee >= 0 (not an observed price)
    rec["breakeven_ask_taker"] = {m: breakeven_ask(float(ps[m].mean()), fee_taker) for m in MODELS}
    rec["breakeven_ask_maker"] = {m: breakeven_ask(float(ps[m].mean()), fee_maker) for m in MODELS}
    # (b) realized-hit-implied: max ask where observed hit rate - ask - fee >= 0 (still not an observed price)
    rec["breakeven_ask_taker_realized"] = {lbl: breakeven_ask(float(y[mk].mean()), fee_taker)
                                           for lbl, mk in (("all_selected", np.ones(len(y), bool)), ("fav_side", fav), ("dog_side", rs["dog"].values))}
    return rec, fits, rs, ps


def main():
    d, info = load()
    print("data:", info, file=sys.stderr)
    assert d["season"].notna().all()

    asym = asymmetry_block(d)

    # Folds
    folds = {}
    all_p = []
    cells = []
    for fold, (trs, tes) in FOLDS.items():
        rec, fits, rs, ps = run_fold(d, fold, trs, tes)
        folds[fold] = rec
        for m in MODELS:
            if m == "G0_sym_gauss_mu0":
                continue
            cells.append((fold, m, rec["models"][m]["ci95_game"][1], rec["models"][m]["p_le0_boot_game"]))
    # Holm across (fold, model) gate tests: H0 delta_brier >= 0 ; p from bootstrap
    pvals = [c[3] for c in cells]
    holm_adj = holm(pvals)
    for (fold, m, _, p), h in zip(cells, holm_adj):
        folds[fold]["models"][m]["holm_p_vs_G0_game"] = h

    # Gate: DEPLOYABLE FIX if ST (pre-specified primary) beats G0 in F1 and F2 with game-cluster CI upper < 0
    deploy_ok = all(folds[f]["models"]["ST_skewt_fitted"]["ci95_game"][1] < 0 and
                    folds[f]["models"]["ST_skewt_fitted"]["delta_brier_vs_G0_game"] < 0 for f in folds)
    # Any-model variant (secondary, multiplicity-adjusted via Holm above)
    any_model = {}
    for m in MODELS:
        if m == "G0_sym_gauss_mu0":
            continue
        any_model[m] = all(folds[f]["models"][m]["ci95_game"][1] < 0 for f in folds)

    # EDGE gate: requires alt-rung book/Kalshi asks -> NOT AVAILABLE in permitted sources.
    edge_status = "NOT_EVALUABLE_NO_ALT_SPREAD_ASKS"

    verdict = "DEPLOYABLE_FIX" if deploy_ok else "NO_EDGE"
    result = {
        "task": "FBQ-189",
        "source": SRC,
        "data_info": info,
        "seasons_available": SEASONS,
        "F3_2026_27": "UNAVAILABLE: no 2026-27 rows in permitted sources (idea370 data_raw covers 2023-24..2025-26 only)",
        "asymmetry": asym,
        "folds": folds,
        "any_model_both_folds_ci_upper_lt0": any_model,
        "deployable_fix_gate_primary_ST": deploy_ok,
        "edge_gate_status": edge_status,
        "verdict": verdict,
        "B": B, "seed": 189,
        "fee_taker_formula": "ceil(0.07*p*(1-p)*100)/100",
        "fee_maker_stress": "ceil(0.0175*p*(1-p)*100)/100",
        "notes": [
            "Alt-spread ask prices are not present in data/odds_hist.db (only NBA player props + events), nor in the idea370 CSV (closing main spread/total only). ROI vs book/Kalshi ask therefore cannot be computed; EDGE gate cannot pass.",
            "Break-even asks are reported as the maximum ask (cents) at which mean model p minus fee is >= 0; these are not observed prices.",
            "Rows: one per (game, side, cushion). Fav and dog of the same game are distinct lines; they are not complementary (both can cover).",
            "Pushes (z == +/-k) excluded; pick'em (home_spread==0) excluded from fav/dog and rung rows.",
        ],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(result, f, indent=2, default=lambda o: float(o) if isinstance(o, (np.floating,)) else (int(o) if isinstance(o, np.integer) else str(o)))
    print(json.dumps({"verdict": verdict, "deploy_ok": deploy_ok, "any_model": any_model}, indent=2))


if __name__ == "__main__":
    main()
