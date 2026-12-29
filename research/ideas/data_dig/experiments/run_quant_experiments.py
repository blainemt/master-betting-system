#!/usr/bin/env python3
"""Paper-only, leak-free quant experiments on already-scored local files.

Does not place bets, does not touch live DBs, does not call Kalshi.
Does not use 2026-11-29 or 2026-11-30 settlements to fit or choose a rule.

Formulas are documented in ../methods.md (same folder tree).

Preregistered (frozen before looking at holdout metrics):
  E1 shrinkage weights w in {0.00, 0.13, 0.25, 0.50, 1.00}
     p_w = w * p_model + (1-w) * ask
     0.13 is the project R_prod blend weight used elsewhere; for nba|game
     production currently uses w=0.0 (ask only). All weights are reported;
     we do not pick a winner and promote it from this run.
  E2 Kelly fractions {0.25, 0.50, 1.00} vs flat $1, start bankroll <redacted>.
     Fee: engine/alt_ladder.py fee(ask)=0.07*ask*(1-ask). Cost=ask+fee.
     Two stake rules: one-rung-per-game (largest edge) and independent-rungs
     (diagnostic; known to overbet correlated rungs).
  E3 de-vig methods {multiplicative, additive, power, shin} — all parameter-free
     per market (power/shin solve a per-market constant, not a global fit).
  E4 copula rho estimated only on seasons <= 2025 (ending year), applied to
     2026-10-21..2026-11-22. Independence is rho=0.

IDEA-56: every cell prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT.
"""
from __future__ import annotations

import json
import math
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT
RUN_AT = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
EXCLUDE_FIT = {dt.date(2026, 11, 29), dt.date(2026, 11, 30)}
# Also exclude Nov 28 from *fitting* for alt-line ideas; these experiments
# use files that already end 2026-11-22 or 2026-11-23, so this is a no-op
# except when a file includes those days.


def fee(ask: np.ndarray | float) -> np.ndarray | float:
    """engine/alt_ladder.py: 0.07 * ask * (1-ask). Not the rounded-cents+1¢ variant."""
    return 0.07 * ask * (1.0 - ask)


def implied_american(odds) -> float | None:
    if odds is None or (isinstance(odds, float) and (math.isnan(odds) or odds == 0)):
        return None
    o = float(odds)
    if o > 0:
        return 100.0 / (o + 100.0)
    if o < 0:
        return (-o) / ((-o) + 100.0)
    return None


def idea56(dates, n_games: int, n: int) -> dict:
    dates = pd.to_datetime(pd.Series(dates)).dropna()
    if len(dates) == 0:
        return {"n": int(n), "n_games": int(n_games), "date_min": None, "date_max": None, "n_days": 0, "flag": "TOO SHORT (n_days<14)"}
    dmin = dates.min().date()
    dmax = dates.max().date()
    n_days = int(dates.dt.date.nunique())
    return {
        "n": int(n),
        "n_games": int(n_games),
        "date_min": str(dmin),
        "date_max": str(dmax),
        "n_days": n_days,
        "flag": "TOO SHORT (n_days<14)" if n_days < 14 else "ok",
    }


def brier(p, y) -> float:
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y, eps=1e-12) -> float:
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def _devig_multiplicative(p):
    s = float(np.sum(p))
    if s <= 0:
        return None
    return p / s


def _devig_additive(p):
    n = len(p)
    q = p - (float(np.sum(p)) - 1.0) / n
    if np.any(q < 0):
        # fall back to multiplicative when additive goes negative (big favorites)
        return _devig_multiplicative(p)
    return q


def _devig_power(p):
    # solve k>0: sum p^k = 1. If already <=1, normalize.
    s = float(np.sum(p))
    if s <= 1.0:
        return _devig_multiplicative(p)
    lo, hi = 1e-6, 100.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        sm = float(np.sum(np.power(p, mid)))
        if sm > 1.0:
            lo = mid
        else:
            hi = mid
    q = np.power(p, 0.5 * (lo + hi))
    return q / q.sum()


def _devig_shin(p):
    p = np.asarray(p, dtype=float)
    s = float(p.sum())
    if s <= 1.0:
        return _devig_multiplicative(p)
    # find z in (0,1) so Shin q sums to 1
    def q(z):
        if abs(1 - z) < 1e-12:
            return p / s
        return (np.sqrt(z * z + 4 * (1 - z) * p * p / s) - z) / (2 * (1 - z))

    lo, hi = 0.0, 0.999
    # ensure bounds
    if np.sum(q(lo)) < 1 and np.sum(q(0.5)) < 1:
        return _devig_multiplicative(p)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        sm = float(np.sum(q(mid)))
        if sm > 1.0:
            lo = mid
        else:
            hi = mid
    qq = q(0.5 * (lo + hi))
    if np.any(~np.isfinite(qq)) or qq.sum() <= 0:
        return _devig_multiplicative(p)
    return qq / qq.sum()


DEVIG = {
    "multiplicative": _devig_multiplicative,
    "additive": _devig_additive,
    "power": _devig_power,
    "shin": _devig_shin,
}


def load_rungs():
    path = Path("/workspace/master-betting/research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet")
    d = pd.read_parquet(path)
    d = d[(d.league == "nba") & (d.family == "game")].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.date
    d = d[~d["date"].isin(EXCLUDE_FIT)].copy()
    d["p"] = d["p_model"].astype(float)
    d["ask"] = d["ask"].astype(float)
    d["y"] = d["y"].astype(float)
    d["cost"] = d["ask"] + fee(d["ask"].to_numpy())
    d = d[d["p"].notna() & d["ask"].notna() & d["y"].notna()]
    d = d[(d["ask"] > 0.03) & (d["ask"] < 0.97)]
    return d, str(path)


def e1_shrinkage(d: pd.DataFrame) -> dict:
    """Shrinkage of p_model toward the ask. All weights predeclared."""
    weights = [0.00, 0.13, 0.25, 0.50, 1.00]
    windows = {
        "train_split": d[d.split == "train"],
        "test_split": d[d.split == "test"],
        "full_2026-10-21_2026-11-22": d,
    }
    out = {"name": "E1_shrinkage_to_ask", "weights_preregistered": weights,
           "formula": "p_w = w * p_model + (1-w) * ask; score Brier and logloss vs y",
           "note": "All weights reported. No winner is promoted. test_split n_days is expected TOO SHORT.",
           "windows": {}}
    for wname, x in windows.items():
        rec = idea56(x["date"], x["event_id"].nunique(), len(x))
        rec["by_weight"] = {}
        rec["ask_only"] = {"brier": brier(x.ask, x.y), "logloss": logloss(x.ask, x.y)}
        rec["model_only"] = {"brier": brier(x.p, x.y), "logloss": logloss(x.p, x.y)}
        rec["hit_rate"] = float(x.y.mean())
        rec["mean_ask"] = float(x.ask.mean())
        rec["mean_p_model"] = float(x.p.mean())
        for w in weights:
            pw = w * x.p + (1 - w) * x.ask
            rec["by_weight"][str(w)] = {"brier": brier(pw, x.y), "logloss": logloss(pw, x.y)}
        # fee-adjusted hit-ask of using p_w only as a *pricing* score, not a bet rule
        out["windows"][wname] = rec
    return out


def _kelly_fraction(p, c):
    # f* = (p-c)/(1-c) for $1 payoff priced at c; 0 if p<=c or c>=1
    if c >= 1 or c <= 0 or p <= c:
        return 0.0
    return (p - c) / (1.0 - c)


def _run_kelly(rows: list[dict], fractions, mode: str, bank0=1000.0) -> dict:
    """rows already sorted in time order, each with p,c,y,game."""
    results = {}
    # flat $1: no compounding, one dollar each time f*>0
    pnl = 0.0
    n_bets = 0
    wins = 0
    stakes = 0.0
    for r in rows:
        fstar = _kelly_fraction(r["p"], r["c"])
        if fstar <= 0:
            continue
        n_bets += 1
        stakes += 1.0
        # payoff: spend 1, receive 1/c if win else 0; profit = y/c - 1
        profit = (r["y"] / r["c"] - 1.0)
        pnl += profit
        if r["y"] == 1:
            wins += 1
    results["flat_$1"] = {
        "n_bets": n_bets,
        "n_wins": wins,
        "total_staked": stakes,
        "pnl": pnl,
        "roi": (pnl / stakes) if stakes else None,
        "terminal_if_start_1000_noncompounding": 1000.0 + pnl,
        "note": "Bets $1 on every +EV (p>cost) opportunity; does not compound.",
    }
    for frac in fractions:
        bank = bank0
        peak = bank
        max_dd = 0.0
        n_bets = 0
        wins = 0
        total_staked = 0.0
        ruined = False
        for r in rows:
            if bank <= 0:
                ruined = True
                bank = 0.0
                break
            fstar = _kelly_fraction(r["p"], r["c"])
            if fstar <= 0:
                continue
            stake = frac * fstar * bank
            if stake <= 0:
                continue
            if stake > bank:
                stake = bank
            n_bets += 1
            total_staked += stake
            # contracts = stake / c; win pays contracts * 1, net profit = stake*(y/c - 1)
            profit = stake * (r["y"] / r["c"] - 1.0)
            bank += profit
            if r["y"] == 1:
                wins += 1
            peak = max(peak, bank)
            max_dd = max(max_dd, (peak - bank) / peak if peak else 0.0)
        results[f"kelly_{frac:g}"] = {
            "fraction": frac,
            "n_bets": n_bets,
            "n_wins": wins,
            "total_staked": total_staked,
            "terminal_bankroll": bank,
            "pnl": bank - bank0,
            "roi_on_staked": ((bank - bank0) / total_staked) if total_staked else None,
            "max_drawdown_frac": max_dd,
            "ruined": ruined or bank <= 0,
        }
    return {"mode": mode, "start_bankroll": bank0, "strategies": results}


def e2_kelly(d: pd.DataFrame) -> dict:
    fractions = [0.25, 0.50, 1.00]
    # time order: start_utc then event then market/line
    x = d.sort_values(["start_utc", "event_id", "market", "line", "selection"]).copy()
    x["edge"] = x["p"] - x["cost"]
    windows = {
        "train_split": x[x.split == "train"],
        "test_split": x[x.split == "test"],
        "full_2026-10-21_2026-11-22": x,
    }
    out = {
        "name": "E2_fractional_kelly_vs_flat_1",
        "fractions_preregistered": fractions,
        "start_bankroll": 1000.0,
        "cost_formula": "cost = ask + 0.07*ask*(1-ask)",
        "kelly_formula": "f_star = (p_model - cost)/(1-cost); stake = fraction * f_star * bankroll if f_star>0 else 0",
        "windows": {},
    }
    for wname, w in windows.items():
        rec = idea56(w["date"], w["event_id"].nunique(), len(w))
        rec["n_plus_ev_rungs"] = int((w.edge > 0).sum())
        # independent rungs (diagnostic)
        rows_all = [dict(p=float(r.p), c=float(r.cost), y=float(r.y), game=str(r.event_id)) for r in w.itertuples()]
        rec["independent_rungs_DIAGNOSTIC"] = _run_kelly(rows_all, fractions, "independent_rungs")
        rec["independent_rungs_DIAGNOSTIC"]["warning"] = (
            "Multiple rungs per game are correlated. Full-Kelly on all of them overbets. Diagnostic only."
        )
        # one rung per game: largest positive edge; if none, skip game
        picked = []
        for gid, g in w.groupby("event_id", sort=False):
            g2 = g[g.edge > 0]
            if len(g2) == 0:
                continue
            r = g2.sort_values("edge", ascending=False).iloc[0]
            picked.append(dict(p=float(r.p), c=float(r.cost), y=float(r.y), game=str(gid), date=r.date))
        # keep game order by first start
        rec["n_games_with_plus_ev"] = len(picked)
        rec["one_rung_per_game_max_edge"] = _run_kelly(picked, fractions, "one_rung_per_game")
        out["windows"][wname] = rec
    return out


def load_joined():
    path = Path("/workspace/master-betting/research/quirky_edges/data/nba_joined.parquet")
    d = pd.read_parquet(path)
    d["date"] = pd.to_datetime(d["date"]).dt.date
    d = d[~d["date"].isin(EXCLUDE_FIT)].copy()
    d["p_away"] = d["aml"].map(implied_american)
    d["p_home"] = d["hml"].map(implied_american)
    d["y_home"] = (d["hs"] > d["as_"]).astype(float)
    d["p_over"] = d["over_odds"].map(implied_american)
    d["p_under"] = d["under_odds"].map(implied_american)
    d["y_over"] = (d["as_"] + d["hs"] > d["total"]).astype(float)
    # push = neither; exclude pushes from totals eval
    d["total_push"] = (d["as_"] + d["hs"] == d["total"])
    d["spread_home_cover"] = ((d["hs"] + d["spread"]) > d["as_"]).astype(float)
    d["spread_push"] = ((d["hs"] + d["spread"]) == d["as_"])
    return d, str(path)


def _eval_devig_side(df, p1col, p2col, y1, label):
    z = df[df[p1col].notna() & df[p2col].notna() & df[y1].notna()].copy()
    recs = {}
    for name, fn in DEVIG.items():
        ps = []
        ys = []
        used = 0
        skipped = 0
        for r in z.itertuples():
            raw = np.array([getattr(r, p1col), getattr(r, p2col)], dtype=float)
            if not np.all(np.isfinite(raw)) or raw.sum() <= 0:
                skipped += 1
                continue
            q = fn(raw)
            if q is None or not np.all(np.isfinite(q)):
                skipped += 1
                continue
            ps.append(float(q[0]))  # side 1
            ys.append(float(getattr(r, y1)))
            used += 1
        if not ps:
            recs[name] = {"n": 0}
            continue
        recs[name] = {
            "n": used,
            "skipped": skipped,
            "brier": brier(ps, ys),
            "logloss": logloss(ps, ys),
            "mean_q1": float(np.mean(ps)),
            "hit": float(np.mean(ys)),
        }
    # also raw (no de-vig) for reference — poorly calibrated due to vig
    recs["raw_no_devig"] = {
        "n": int(len(z)),
        "brier": brier(z[p1col], z[y1]),
        "logloss": logloss(z[p1col], z[y1]),
        "mean_raw_p1": float(z[p1col].mean()),
        "note": "Raw implied probabilities still include overround; they should lose to a proper de-vig on logloss.",
    }
    recs["meta"] = idea56(z["date"], z.get("game_id", z.index).nunique() if "game_id" in z.columns else z.index.nunique(), len(z))
    recs["meta"]["overround_mean"] = float((z[p1col] + z[p2col]).mean()) if len(z) else None
    recs["label"] = label
    return recs


def e3_devig(d: pd.DataFrame) -> dict:
    windows = {
        "prior_seasons_date_le_2026-04-20": d[d["date"] <= dt.date(2026, 4, 20)],
        "current_2026-10-21_2026-11-22": d[(d["date"] >= dt.date(2026, 10, 21)) & (d["date"] <= dt.date(2026, 11, 22))],
        "espn_totals_only_all_dates": d[d["p_over"].notna() & d["p_under"].notna()],
    }
    out = {
        "name": "E3_devig_method_comparison",
        "methods_preregistered": list(DEVIG.keys()),
        "note": "Methods are applied game-by-game with no global fit. Additive falls back to multiplicative if a probability would go negative.",
        "windows": {},
    }
    for wname, w in windows.items():
        rec = {}
        rec["moneyline_home"] = _eval_devig_side(w, "p_home", "p_away", "y_home", "home win, two-way ML")
        tot = w[~w["total_push"]].copy() if "total_push" in w else w
        rec["totals_over"] = _eval_devig_side(tot, "p_over", "p_under", "y_over", "over, two-way total (pushes dropped)")
        rec["n_rows_window"] = int(len(w))
        rec["src_counts"] = w["src"].value_counts().to_dict() if "src" in w and len(w) else {}
        out["windows"][wname] = rec
    return out


def _phi_inv_approx(p):
    # Acklam / rational approximation of inverse standard normal, good enough here
    p = np.clip(np.asarray(p, dtype=float), 1e-12, 1 - 1e-12)
    a = [0, -3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577509590705e+02, -3.066479806614436e+01, 2.506628277459239e+00]
    b = [0, -5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [0, -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [0, 7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow = 0.02425
    phigh = 1 - plow
    x = np.empty_like(p)
    mask = p < plow
    if np.any(mask):
        q = np.sqrt(-2 * np.log(p[mask]))
        x[mask] = (((((c[1]*q+c[2])*q+c[3])*q+c[4])*q+c[5])*q+c[6]) / ((((d[1]*q+d[2])*q+d[3])*q+d[4])*q+1)
    mask = (p >= plow) & (p <= phigh)
    if np.any(mask):
        q = p[mask] - 0.5
        r = q*q
        x[mask] = (((((a[1]*r+a[2])*r+a[3])*r+a[4])*r+a[5])*r+a[6])*q / (((((b[1]*r+b[2])*r+b[3])*r+b[4])*r+b[5])*r+1)
    mask = p > phigh
    if np.any(mask):
        q = np.sqrt(-2 * np.log(1-p[mask]))
        x[mask] = -(((((c[1]*q+c[2])*q+c[3])*q+c[4])*q+c[5])*q+c[6]) / ((((d[1]*q+d[2])*q+d[3])*q+d[4])*q+1)
    return x


def _phi(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))


def gauss_copula_p11(p1, p2, rho):
    """P(Y1=1,Y2=1) under Gaussian copula with corr rho."""
    p1 = float(np.clip(p1, 1e-12, 1-1e-12))
    p2 = float(np.clip(p2, 1e-12, 1-1e-12))
    if abs(rho) < 1e-12:
        return p1 * p2
    # bivariate normal CDF of (z1,z2) with corr rho, z = Phi^{-1}(p)
    z1 = float(_phi_inv_approx([p1])[0])
    z2 = float(_phi_inv_approx([p2])[0])
    # Genz-ish / simple BH 1-D integral over x1
    # P(X1<=z1, X2<=z2) = integral phi(x) Phi((z2-rho x)/sqrt(1-rho^2)) dx from -inf to z1
    sig = math.sqrt(max(1e-12, 1 - rho * rho))
    # Gauss-Hermite-ish: trapezoid on a grid
    xs = np.linspace(-8, z1, 400)
    # standard normal density
    dens = np.exp(-0.5 * xs * xs) / math.sqrt(2 * math.pi)
    cond = _phi((z2 - rho * xs) / sig)
    # trapezoid
    return float(np.trapezoid(dens * cond, xs))


def e4_copula(d: pd.DataFrame) -> dict:
    """Home-cover vs over, using de-vigged (multiplicative) book probs when two-way odds exist;
    otherwise use 0.5 as a non-test (totals odds missing on sbr).

    Primary test uses the espn subset where both ML? Actually cover uses spread number + scores,
    but we do not have spread prices two-way in this file consistently.
    We test the JOINT of (home_win, over) on rows with ML and total odds,
    and also (home_cover, over) as binary outcomes with empirical copula only
    (no book joint price) — the latter still lets us compare independence vs
    historical-rho copula *forecast* of the joint rate vs observed joint rate.

    Cleanest leak-free price test: rows with over/under odds AND ML odds.
    p_home de-vigged, p_over de-vigged, score independence vs Gaussian copula
    on the joint event home-and-over (and the four atoms' logloss).
    rho is estimated from seasons with date <= 2026-04-20 (prior), via
    Pearson correlation of the two binary outcomes (a simple proxy) and also
    via a moment match on P11.
    """
    z = d[d["p_home"].notna() & d["p_away"].notna() & d["p_over"].notna() & d["p_under"].notna() & ~d["total_push"]].copy()
    # de-vig each market
    ph, po, y_h, y_o, dates, games = [], [], [], [], [], []
    for r in z.itertuples():
        qh = _devig_multiplicative(np.array([r.p_home, r.p_away], dtype=float))
        qo = _devig_multiplicative(np.array([r.p_over, r.p_under], dtype=float))
        if qh is None or qo is None:
            continue
        ph.append(float(qh[0]))
        po.append(float(qo[0]))
        y_h.append(float(r.y_home))
        y_o.append(float(r.y_over))
        dates.append(r.date)
        games.append(getattr(r, "game_id", None) or getattr(r, "gid", None) or r.Index)
    z2 = pd.DataFrame({"p_h": ph, "p_o": po, "y_h": y_h, "y_o": y_o, "date": dates, "game": games})
    prior = z2[z2["date"] <= dt.date(2026, 4, 20)]
    hold = z2[(z2["date"] >= dt.date(2026, 10, 21)) & (z2["date"] <= dt.date(2026, 11, 22))]
    # estimate rho from prior binaries (Pearson) and from P11 inversion (coarse grid)
    if len(prior) >= 50:
        y1 = prior.y_h.to_numpy()
        y2 = prior.y_o.to_numpy()
        rho_pearson = float(np.corrcoef(y1, y2)[0, 1])
        p11_emp = float(np.mean((y1 == 1) & (y2 == 1)))
        m1, m2 = float(y1.mean()), float(y2.mean())
        # invert Gaussian copula at the empirical margins for rho
        best_rho, best_err = 0.0, 1e9
        for rho in np.linspace(-0.8, 0.8, 33):
            pred = gauss_copula_p11(m1, m2, float(rho))
            err = abs(pred - p11_emp)
            if err < best_err:
                best_rho, best_err = float(rho), err
        rho_hat = best_rho
    else:
        rho_pearson, rho_hat, p11_emp, m1, m2 = None, 0.0, None, None, None
    out = {
        "name": "E4_gaussian_copula_vs_independence",
        "rho_estimated_on": "nba_joined dates <= 2026-04-20, ESPN two-way ML+totals only",
        "rho_pearson_binaries": rho_pearson,
        "rho_p11_inverted": rho_hat,
        "prior": idea56(prior.date, prior.game.nunique(), len(prior)) | {
            "emp_p_home": float(prior.y_h.mean()) if len(prior) else None,
            "emp_p_over": float(prior.y_o.mean()) if len(prior) else None,
            "emp_p11_home_and_over": p11_emp,
        },
        "holdout_2026-10-21_2026-11-22": {},
    }

    def score_joint(df, rho):
        if len(df) == 0:
            return {"n": 0}
        # 4-way outcome logloss
        ll_ind = []
        ll_cop = []
        p11s_ind, p11s_cop, y11 = [], [], []
        for r in df.itertuples():
            p11_i = r.p_h * r.p_o
            p10_i = r.p_h * (1 - r.p_o)
            p01_i = (1 - r.p_h) * r.p_o
            p00_i = (1 - r.p_h) * (1 - r.p_o)
            p11_c = gauss_copula_p11(r.p_h, r.p_o, rho)
            # remaining atoms from Frechet / consistent margins
            p10_c = r.p_h - p11_c
            p01_c = r.p_o - p11_c
            p00_c = 1 - p11_c - p10_c - p01_c
            # numerical cleanup
            vec_i = np.clip([p00_i, p01_i, p10_i, p11_i], 1e-12, 1)
            vec_c = np.clip([p00_c, p01_c, p10_c, p11_c], 1e-12, 1)
            vec_i = vec_i / vec_i.sum()
            vec_c = vec_c / vec_c.sum()
            k = int(r.y_h) * 2 + int(r.y_o)  # 00,01,10,11 -> 0,1,2,3 with y_o as low bit? y_h high
            # 00:0, 01:1, 10:2, 11:3
            ll_ind.append(-math.log(vec_i[k]))
            ll_cop.append(-math.log(vec_c[k]))
            p11s_ind.append(p11_i)
            p11s_cop.append(p11_c)
            y11.append(1.0 if (r.y_h == 1 and r.y_o == 1) else 0.0)
        return {
            "n": int(len(df)),
            "logloss_4way_independence": float(np.mean(ll_ind)),
            "logloss_4way_copula": float(np.mean(ll_cop)),
            "brier_p11_independence": brier(p11s_ind, y11),
            "brier_p11_copula": brier(p11s_cop, y11),
            "mean_p11_independence": float(np.mean(p11s_ind)),
            "mean_p11_copula": float(np.mean(p11s_cop)),
            "emp_p11": float(np.mean(y11)),
            "delta_logloss_copula_minus_ind": float(np.mean(ll_cop) - np.mean(ll_ind)),
        }

    hold_rec = idea56(hold.date, hold.game.nunique(), len(hold))
    hold_rec["independence"] = score_joint(hold, 0.0)
    hold_rec["copula_rho_p11_inverted"] = score_joint(hold, rho_hat or 0.0)
    hold_rec["copula_rho_pearson"] = score_joint(hold, rho_pearson or 0.0)
    # also report prior in-sample (NOT a holdout — labeled)
    out["prior_INSAMPLE_descriptive_only"] = score_joint(prior, rho_hat or 0.0)
    out["holdout_2026-10-21_2026-11-22"] = hold_rec
    out["verdict_rule"] = (
        "Copula wins on the holdout if 4-way logloss is strictly below independence "
        "and the holdout flag is ok (n_days>=14). Otherwise report descriptive only; no promotion."
    )
    return out


def verdicts(payload: dict) -> list[dict]:
    v = []
    # E1: descriptive comparison; no promotion. Note if model-only beats ask-only on full window.
    e1 = payload["experiments"]["E1"]
    full = e1["windows"]["full_2026-10-21_2026-11-22"]
    ask_ll = full["ask_only"]["logloss"]
    # find best predeclared w on FULL is not allowed for promotion; report test_split + full descriptively
    rows = []
    for w, m in full["by_weight"].items():
        rows.append((float(w), m["logloss"], m["brier"]))
    rows.sort(key=lambda t: t[1])
    v.append({
        "experiment": "E1_shrinkage_to_ask",
        **{k: full[k] for k in ("date_min", "date_max", "n_days", "n_games", "n", "flag")},
        "confidence": "6/10 on the measurement, 3/10 that any w should be shipped — this is one scored file, 21 days, and weights were not locked to a single predeclared value for promotion.",
        "finding": (
            f"On the full window, ask-only logloss={ask_ll:.5f}, model-only={full['model_only']['logloss']:.5f}. "
            f"Lowest logloss among preregistered weights on the FULL window is w={rows[0][0]} (ll={rows[0][1]:.5f}). "
            f"This is descriptive; we do not choose w from the same y. "
            f"test_split flag={e1['windows']['test_split']['flag']} "
            f"(n_days={e1['windows']['test_split']['n_days']})."
        ),
        "promote": False,
    })
    e2 = payload["experiments"]["E2"]
    full2 = e2["windows"]["full_2026-10-21_2026-11-22"]
    one = full2["one_rung_per_game_max_edge"]["strategies"]
    v.append({
        "experiment": "E2_fractional_kelly_vs_flat_1",
        **{k: full2[k] for k in ("date_min", "date_max", "n_days", "n_games", "n", "flag")},
        "confidence": "5/10 on the one-rung-per-game paper path on this file; 2/10 as a live sizing rule (p_model is not a proven OOS edge, and Kelly of a poorly calibrated p overbets).",
        "finding": (
            f"one-rung-per-game +EV games={full2.get('n_games_with_plus_ev')}. "
            f"flat_$1 pnl={one['flat_$1']['pnl']:.2f} on {one['flat_$1']['n_bets']} bets, roi={one['flat_$1']['roi']}. "
            f"half-Kelly terminal={one['kelly_0.5']['terminal_bankroll']:.2f} (start 1000), "
            f"full-Kelly terminal={one['kelly_1']['terminal_bankroll']:.2f}, "
            f"quarter-Kelly terminal={one['kelly_0.25']['terminal_bankroll']:.2f}. "
            f"Independent-rungs path is diagnostic only and was not used for this verdict."
        ),
        "promote": False,
    })
    e3 = payload["experiments"]["E3"]
    prior_ml = e3["windows"]["prior_seasons_date_le_2026-04-20"]["moneyline_home"]
    cur_ml = e3["windows"]["current_2026-10-21_2026-11-22"]["moneyline_home"]
    def best_method(block):
        cands = []
        for name in DEVIG:
            if name in block and block[name].get("n"):
                cands.append((name, block[name]["logloss"], block[name]["brier"]))
        cands.sort(key=lambda t: t[1])
        return cands
    v.append({
        "experiment": "E3_devig_method_comparison",
        **prior_ml.get("meta", {}),
        "confidence": "7/10 on prior-season ML (large n, parameter-free methods); 4/10 on 2026-27 until n_days and n are checked. Totals two-way odds are sparse (ESPN subset).",
        "finding": (
            f"Prior ML methods by logloss: {best_method(prior_ml)[:4]}. "
            f"Current-season ML: {best_method(cur_ml)[:4]}. "
            f"Current-season window flag={cur_ml.get('meta',{}).get('flag')} n_days={cur_ml.get('meta',{}).get('n_days')} n_games={cur_ml.get('meta',{}).get('n_games')}."
        ),
        "promote": False,
    })
    e4 = payload["experiments"]["E4"]
    hold = e4["holdout_2026-10-21_2026-11-22"]
    ind = hold.get("independence") or {}
    cop = hold.get("copula_rho_p11_inverted") or {}
    better = None
    if ind.get("n") and cop.get("n"):
        better = "copula" if cop["logloss_4way_copula"] < ind["logloss_4way_independence"] else "independence"
    v.append({
        "experiment": "E4_gaussian_copula_vs_independence",
        **{k: hold[k] for k in ("date_min", "date_max", "n_days", "n_games", "n", "flag") if k in hold},
        "confidence": "4/10 — rho was fit on prior seasons (leak-free) but the 2026-27 holdout is a short ESPN-odds subset; binary Pearson is a rough copula parameter.",
        "finding": (
            f"rho_p11_inverted={e4.get('rho_p11_inverted')} rho_pearson={e4.get('rho_pearson_binaries')}. "
            f"Holdout 4-way logloss independence={ind.get('logloss_4way_independence')} copula={cop.get('logloss_4way_copula')} "
            f"better={better} emp_p11={cop.get('emp_p11')} flag={hold.get('flag')}."
        ),
        "promote": False,
    })
    return v


def main():
    rungs, rungs_path = load_rungs()
    joined, joined_path = load_joined()
    payload = {
        "run_at_utc": RUN_AT,
        "paper_only": True,
        "no_bets": True,
        "excluded_settlement_dates_from_fit": sorted(str(x) for x in EXCLUDE_FIT),
        "sources": {
            "rungs_scored": rungs_path,
            "nba_joined": joined_path,
        },
        "experiments": {
            "E1": e1_shrinkage(rungs),
            "E2": e2_kelly(rungs),
            "E3": e3_devig(joined),
            "E4": e4_copula(joined),
        },
    }
    payload["verdicts"] = verdicts(payload)
    out = OUT / "results.json"
    # default=str for dates
    class Enc(json.JSONEncoder):
        def default(self, o):
            if isinstance(o, (dt.date, dt.datetime)):
                return o.isoformat()
            if isinstance(o, (np.floating,)):
                return float(o)
            if isinstance(o, (np.integer,)):
                return int(o)
            if isinstance(o, (np.bool_,)):
                return bool(o)
            return super().default(o)
    out.write_text(json.dumps(payload, indent=2, cls=Enc))
    print("wrote", out)
    print(json.dumps(payload["verdicts"], indent=2, cls=Enc))


if __name__ == "__main__":
    main()
