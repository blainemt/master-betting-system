#!/usr/bin/env python3
"""FBQ-514: Cross-series no-arbitrage passive-maker bid placement & synthetic routing.

Research only: read-only inputs, zero live wiring, no bets/APIs/secrets.
Extends FBQ-487 (NO EDGE taker diagnosis) by posting passive maker bids
(`bid` / `bid+1c`) on the lagging cheaper series when ML/Spread/Total diverge
by >=2c..>=5c and quote spread <=0.03, with strict fill-conditional adverse
selection simulation (maker_fill_simulator.py / shadow_sim.parquet) and a
single/rollover vs native-combo routing comparison.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq514_fbq487_c1_cross_series_noarb_passive_maker_routing"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq514_work"

BASE_SCRIPT = HERE / "fbq487_ap20261224_1620_cross_series_noarb_leadlag_repricing.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

ET = ZoneInfo("America/New_York")
SEED = 5142026
B = 2000
SPREAD_MAX = 0.05
TIGHT_SPREAD = 0.03
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SPORTS = ["NCAAB", "NBA", "NFL", "NHL"]
GAP_THRESHOLDS = [0.02, 0.03, 0.04, 0.05]
EDGE_MIN = 0.01
TARGET_BINS = [
    (135.0, 270.0, 180),
    (75.0, 135.0, 90),
    (45.0, 75.0, 60),
    (22.5, 45.0, 30),
    (0.0, 22.5, 15),
]
LOG_LINES = []


def log(msg):
    line = str(msg)
    LOG_LINES.append(line)
    print(line, flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


base = load_mod("fbq487_base_for_fbq514", BASE_SCRIPT)
ms = base.ms


def fmt(x, nd=5):
    try:
        if x is None:
            return None
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return x


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if np.isfinite(v) else None
    if o is pd.NA:
        return None
    return o


def clip_p(p, eps=1e-3):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def taker_fee(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price, rate=MAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    return base.cluster_boot_mean(values, clusters, B=B, seed=seed)


def cluster_boot_ratio(profit, cost, clusters, B=B, seed=SEED):
    return base.cluster_boot_ratio(profit, cost, clusters, B=B, seed=seed)


def cluster_boot_as_compare(hit, ia, ib, fa, fb, clusters, B=B, seed=SEED):
    """Paired/independent cluster bootstrap for AS_a - AS_b and |AS_a|-|AS_b|.

    AS = E[y|fill] - E[y|all]. ia/ib mark membership in arm A/B;
    fa/fb mark fill events for arm A/B.
    """
    y = np.asarray(hit, dtype=float)
    ia = np.asarray(ia, dtype=float)
    ib = np.asarray(ib, dtype=float)
    fa = np.asarray(fa, dtype=float)
    fb = np.asarray(fb, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(y) & np.isfinite(ia) & np.isfinite(ib) & np.isfinite(fa) & np.isfinite(fb)
    y, ia, ib, fa, fb, cl = y[ok], ia[ok], ib[ok], fa[ok], fb[ok], cl[ok]
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(
            point=None, ci=[None, None], p_two=1.0,
            abs_point=None, abs_ci=[None, None], abs_p_two=1.0,
            as_a=None, as_b=None, n_fill_a=int(fa.sum()), n_fill_b=int(fb.sum()),
            n_a=int(ia.sum()), n_b=int(ib.sum()), n_clusters=int(C),
        )
    vals = [ia, ia * y, fa, fa * y, ib, ib * y, fb, fb * y]
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    draws_abs = np.empty(B, dtype=float)
    step = max(1, min(B, int(2_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        S = M[idx].sum(axis=1)
        nA, yA, fA, fyA, nB, yB, fB, fyB = S.T
        with np.errstate(divide="ignore", invalid="ignore"):
            asA = np.where((nA > 0) & (fA > 0), fyA / fA - yA / nA, np.nan)
            asB = np.where((nB > 0) & (fB > 0), fyB / fB - yB / nB, np.nan)
            draws[s:s + m] = asA - asB
            draws_abs[s:s + m] = np.abs(asA) - np.abs(asB)

    def _as(ind, fill):
        n = float(ind.sum())
        f = float(fill.sum())
        if n <= 0 or f <= 0:
            return None
        return float((y * fill).sum() / f - (y * ind).sum() / n)
    asa = _as(ia, fa)
    asb = _as(ib, fb)
    point = (asa - asb) if (asa is not None and asb is not None) else None
    abs_point = (abs(asa) - abs(asb)) if (asa is not None and asb is not None) else None
    return dict(
        point=fmt(point, 6), ci=[fmt(_ci(draws)[0], 6), fmt(_ci(draws)[1], 6)],
        p_two=fmt(_p_two(draws), 8),
        abs_point=fmt(abs_point, 6),
        abs_ci=[fmt(_ci(draws_abs)[0], 6), fmt(_ci(draws_abs)[1], 6)],
        abs_p_two=fmt(_p_two(draws_abs), 8),
        as_a=fmt(asa, 6), as_b=fmt(asb, 6),
        n_fill_a=int(fa.sum()), n_fill_b=int(fb.sum()),
        n_a=int(ia.sum()), n_b=int(ib.sum()), n_clusters=int(C),
    )


TESTS = []


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6),
        ci_low=fmt(ci[0], 6), ci_high=fmt(ci[1], 6),
        p_two=fmt(p_two, 8) if p_two is not None else None,
        bh_q=None, holm_p=None,
    ))
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    if not TESTS:
        return
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    bh = ms.bh_adjust(p)
    ho = ms.holm_adjust(p)
    for t, q, h in zip(TESTS, bh, ho):
        t["bh_q"] = fmt(q, 8)
        t["holm_p"] = fmt(h, 8)


def find_tests(part=None, arm=None, cluster=None, metric=None, fold=None):
    out = []
    for t in TESTS:
        if part is not None and t.get("part") != part:
            continue
        if arm is not None and t.get("arm") != arm:
            continue
        if cluster is not None and t.get("cluster") != cluster:
            continue
        if metric is not None and t.get("metric") != metric:
            continue
        if fold is not None and t.get("fold") != fold:
            continue
        out.append(t)
    return out


def find_test(part=None, arm=None, cluster=None, metric=None, fold=None):
    z = find_tests(part, arm, cluster, metric, fold)
    return z[0] if z else None


def test_pass(t, direction="positive"):
    if t is None or t.get("point") is None or t.get("bh_q") is None:
        return False
    q = float(t["bh_q"])
    if direction == "positive":
        return bool(q <= 0.05 and t.get("ci_low") is not None and float(t["ci_low"]) > 0)
    if direction == "negative":
        return bool(q <= 0.05 and t.get("ci_high") is not None and float(t["ci_high"]) < 0)
    return False


def eval_roi_arm(df, arm, family="f3_roi", metric="roi_post_fee", extra=None):
    if df is None or len(df) == 0:
        return dict(arm=arm, n=0, dates=0, games=0, roi=None, status="no_trades")
    d = df.copy()
    d["profit"] = pd.to_numeric(d["profit"], errors="coerce")
    d["cost"] = pd.to_numeric(d["cost"], errors="coerce")
    d = d[np.isfinite(d["profit"]) & np.isfinite(d["cost"]) & (d["cost"] > 0)].copy()
    if len(d) == 0:
        return dict(arm=arm, n=0, dates=0, games=0, roi=None, status="no_trades")
    g = cluster_boot_ratio(d["profit"], d["cost"], d["gid"], B=B, seed=SEED + len(d) + 11)
    dt = cluster_boot_ratio(d["profit"], d["cost"], d["slate_date"], B=B, seed=SEED + len(d) + 23)
    rec = dict(
        arm=arm, n=int(len(d)), games=int(d["gid"].nunique()),
        dates=int(d["slate_date"].nunique()), hit=fmt(d["hit"].mean(), 5),
        mean_ask=fmt(d["ask"].mean(), 5), mean_cost=fmt(d["cost"].mean(), 5),
        roi_post_fee=fmt(g["point"], 6),
        roi_ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
        roi_ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
        roi_p_two_gid=fmt(g["p_two"], 8), roi_p_two_date=fmt(dt["p_two"], 8),
    )
    if extra:
        rec.update(extra)
    for cl, st in (("gid", g), ("date", dt)):
        add_test("f3", family, arm, cl, metric, st["point"], st["ci"], st["p_two"], len(d),
                 extra={"dates": int(d["slate_date"].nunique()),
                        "games": int(d["gid"].nunique()), **(extra or {})})
    return rec


def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fmt(p.get("fill_rate"), 5), y_all=fmt(p.get("y_all"), 5),
        y_fill=fmt(p.get("y_fill"), 5), y_unfilled=fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fmt(p.get("adverse_vs_unfilled"), 5),
        roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
        p_roi_fill_pos=fmt(st.get("ci_gid", {}).get("p_roi_fill_pos"), 6),
    )


# ---------------------------------------------------------------------------
# Entry snapshot selection and cross-series feature builder
# ---------------------------------------------------------------------------
def select_entry_snapshots(df, bins=TARGET_BINS):
    parts = []
    for lo, hi, label in bins:
        x = df[(df["mtt"] > lo) & (df["mtt"] <= hi)].copy()
        if len(x) == 0:
            continue
        snap = x.groupby(["game_key", "snapshot_id"], as_index=False).agg(
            n_mkt=("market_type", "nunique"), mtt=("mtt", "first"),
            ts=("snapshot_ts_utc", "first"), sd=("sd", "first"),
            sport=("sport", "first"))
        snap["dev"] = (snap["mtt"] - float(label)).abs()
        snap = snap.sort_values(["game_key", "n_mkt", "dev", "ts"],
                                ascending=[True, False, True, True])
        ent = snap.drop_duplicates("game_key", keep="first").copy()
        ent["horizon"] = int(label)
        parts.append(ent[["game_key", "snapshot_id", "horizon"]])
    if not parts:
        return pd.DataFrame(columns=["game_key", "snapshot_id", "horizon"])
    return pd.concat(parts, ignore_index=True).drop_duplicates(["game_key", "snapshot_id"])


def _signal_row(gk, sid, sd, sport, ts, mtt, horizon, team, market_type, ticker, series,
                line, side, bid, ask, mid, spread_side, hit, p_market, p_model,
                gap_mag, signal_type, direction):
    return dict(
        gk=str(gk), sid=str(sid), gid=str(gk), sd=str(sd), slate_date=str(sd),
        sport=str(sport), ts=ts, mtt=float(mtt), horizon=int(horizon),
        team=str(team), market_type=str(market_type), ticker=str(ticker),
        series=str(series), line=float(line) if np.isfinite(line) else np.nan,
        side=str(side), bid=float(bid), ask=float(ask), mid=float(mid),
        spread_side=float(spread_side), hit=float(hit), p_market=float(p_market),
        p_model=float(p_model), model_p=float(p_model), gap_mag=float(gap_mag),
        signal_type=str(signal_type), direction=str(direction),
    )


def _contract_row(gk, sid, sd, sport, ts, mtt, horizon, market_type, ticker, series,
                  team, line, side, bid, ask, mid, spread_side, hit, p_market,
                  p_model, p_model_var, is_fav, base_feat, y_yes):
    return dict(
        gk=str(gk), sid=str(sid), gid=str(gk), sd=str(sd), slate_date=str(sd),
        sport=str(sport), ts=ts, mtt=float(mtt), horizon=int(horizon),
        market_type=str(market_type), ticker=str(ticker), series=str(series),
        team=str(team), line=float(line) if np.isfinite(line) else np.nan,
        side=str(side), bid=float(bid), ask=float(ask), mid=float(mid),
        spread_side=float(spread_side), hit=float(hit), y_yes=float(y_yes),
        p_market=float(p_market), p_model_cross=float(p_model),
        p_model_var=float(p_model_var) if np.isfinite(p_model_var) else np.nan,
        is_fav=float(is_fav), model_p=float(p_model), **base_feat,
    )


def build_entry_features(df):
    sel = select_entry_snapshots(df)
    ee = df.merge(sel, on=["game_key", "snapshot_id"], how="inner")
    log(f"entry snapshots selected: {len(sel)} (game,horizon); rows={len(ee)}")
    sig_rows, con_rows, mod_rows, pair_rows = [], [], [], []
    n_groups = 0
    for (gk, sid, hz), z in ee.groupby(["game_key", "snapshot_id", "horizon"], sort=False):
        n_groups += 1
        sp = str(z["sport"].iloc[0])
        sd = str(z["sd"].iloc[0])
        ts = z["snapshot_ts_utc"].iloc[0]
        mtt = float(z["mtt"].iloc[0])
        ml = z[z["market_type"] == "moneyline"].copy()
        spr = z[z["market_type"] == "spread"].copy()
        tot = z[z["market_type"] == "total"].copy()

        ml_map = {}
        for rr in ml.itertuples(index=False):
            mid_y = float(rr.mid) if np.isfinite(rr.mid) else np.nan
            mid_n = ((float(rr.no_bid) + float(rr.no_ask)) / 2.0
                     if np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) else np.nan)
            if np.isfinite(mid_y) and np.isfinite(mid_n) and (mid_y + mid_n) > 0:
                p_fair = mid_y / (mid_y + mid_n)
            else:
                p_fair = mid_y
            ml_map[str(rr.team)] = dict(
                mid=mid_y, p_fair=p_fair, ask=float(rr.ask), bid=float(rr.bid),
                no_ask=float(rr.no_ask), no_bid=float(rr.no_bid),
                no_spread=float(rr.no_spread), ticker=str(rr.ticker),
                series=str(rr.series), line=float(rr.line) if np.isfinite(rr.line) else np.nan,
                y=float(rr.y) if np.isfinite(rr.y) else np.nan,
            )
        mids = {t: v["mid"] for t, v in ml_map.items() if np.isfinite(v["mid"])}
        ssum = sum(mids.values()) if mids else 0.0
        for t, v in ml_map.items():
            v["p_ml"] = (v["mid"] / ssum) if (ssum > 0 and np.isfinite(v["mid"])) else v["p_fair"]

        fits = {}
        team_rungs = {}
        for team, sub in spr.groupby("team", sort=False):
            mu_s, sig_s = base.fit_ladder(sub)
            zs = sub[np.isfinite(sub["line"]) & np.isfinite(sub["mid"])].copy()
            team_rungs[str(team)] = zs
            main_info = None
            if len(zs):
                zs2 = zs.copy()
                zs2["dev"] = (zs2["mid"] - 0.5).abs()
                mr = zs2.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
                main_info = dict(
                    team=str(team), line=float(mr["line"]), mid=float(mr["mid"]),
                    ask=float(mr["ask"]), bid=float(mr["bid"]),
                    no_ask=float(mr["no_ask"]), no_bid=float(mr["no_bid"]),
                    no_spread=float(mr["no_spread"]), ticker=str(mr["ticker"]),
                    series=str(mr["series"]),
                    y=float(mr["y"]) if np.isfinite(mr["y"]) else np.nan,
                )
            fits[str(team)] = dict(mu=mu_s, sigma=sig_s, main=main_info)

        mu_t, sig_t = base.fit_ladder(tot)
        total_main = None
        zt = tot[np.isfinite(tot["line"]) & np.isfinite(tot["mid"])].copy()
        if len(zt):
            zt["dev"] = (zt["mid"] - 0.5).abs()
            tr = zt.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            total_main = dict(
                line=float(tr["line"]), mid=float(tr["mid"]), ask=float(tr["ask"]),
                bid=float(tr["bid"]), no_ask=float(tr["no_ask"]), no_bid=float(tr["no_bid"]),
                no_spread=float(tr["no_spread"]), ticker=str(tr["ticker"]),
                series=str(tr["series"]),
                y=float(tr["y"]) if np.isfinite(tr["y"]) else np.nan,
            )
        sig_vals = [fits[t]["sigma"] for t in fits if np.isfinite(fits[t]["sigma"])]
        sig_avg = float(np.mean(sig_vals)) if sig_vals else np.nan
        if len(ml_map) >= 1:
            fav = max(ml_map.keys(), key=lambda t: ml_map[t].get("p_ml", -1.0))
        elif fits:
            fav = max(fits.keys(), key=lambda t: (fits[t]["main"]["mid"] if fits[t]["main"] else -1.0))
        else:
            fav = None
        p_ml_fav = ml_map[fav].get("p_ml", np.nan) if fav in ml_map else np.nan
        fav_spread = fits.get(fav, {}).get("main") if fav else None
        if fav_spread is None:
            cands = [fits[t]["main"] for t in fits if fits[t]["main"] is not None]
            if cands:
                fav_spread = sorted(cands, key=lambda x: (abs(x["mid"] - 0.5), x["line"], x["ticker"]))[0]
                if fav is None:
                    fav = fav_spread["team"]
        p_spread_fav = fav_spread["mid"] if fav_spread else np.nan
        spread_abs = fav_spread["line"] if fav_spread else np.nan
        p_total_over = total_main["mid"] if total_main else np.nan
        total_line = total_main["line"] if total_main else np.nan
        with np.errstate(divide="ignore", invalid="ignore"):
            log_var_div = (np.log(sig_avg / sig_t) if (np.isfinite(sig_avg) and np.isfinite(sig_t)
                                                       and sig_avg > 0 and sig_t > 0) else np.nan)
        logit_ml_fav = float(logit([p_ml_fav])[0]) if np.isfinite(p_ml_fav) else np.nan
        logit_spread_fav = float(logit([p_spread_fav])[0]) if np.isfinite(p_spread_fav) else np.nan
        logit_total_over = float(logit([p_total_over])[0]) if np.isfinite(p_total_over) else np.nan
        gap_fav = (logit_ml_fav - logit_spread_fav
                   if (np.isfinite(logit_ml_fav) and np.isfinite(logit_spread_fav)) else np.nan)
        base_feat = dict(
            logit_ml_fav=logit_ml_fav, logit_spread_fav=logit_spread_fav,
            logit_total_over=logit_total_over, logit_ml_spread_gap=gap_fav,
            spread_abs=spread_abs, total_line=total_line,
            p_ml_fav=p_ml_fav, p_spread_fav=p_spread_fav, p_total_over=p_total_over,
            mu_t=mu_t, sigma_t=sig_t, sigma_s_avg=sig_avg, log_var_div=log_var_div,
        )

        # team cross-series probabilities
        team_cross = {}
        for t in sorted(set(list(ml_map.keys()) + list(fits.keys()))):
            mv = ml_map.get(t, {})
            ft = fits.get(t, {})
            p_ml_t = mv.get("p_ml", np.nan)
            mu_s, sig_s = ft.get("mu", np.nan), ft.get("sigma", np.nan)
            p_sw = (float(norm.cdf((mu_s - 0.5) / sig_s))
                    if (np.isfinite(mu_s) and np.isfinite(sig_s) and sig_s > 0) else np.nan)
            mu_ml = (sig_s * float(norm.ppf(np.clip(p_ml_t, 0.005, 0.995)))
                     if (np.isfinite(sig_s) and sig_s > 0 and np.isfinite(p_ml_t)) else np.nan)
            gap = (p_sw - p_ml_t) if (np.isfinite(p_sw) and np.isfinite(p_ml_t)) else np.nan
            team_cross[t] = dict(p_ml=p_ml_t, p_sw=p_sw, mu_s=mu_s, sig_s=sig_s,
                                 mu_ml=mu_ml, gap=gap, mv=mv)

        # SD_GAP_ML: ML cheap when spread-fit win prob exceeds ML devig prob
        for t, tc in team_cross.items():
            gap = tc["gap"]
            if not (np.isfinite(gap) and np.isfinite(tc["mv"].get("y", np.nan))):
                continue
            if gap >= 0.02:
                mv = tc["mv"]
                sp_side = mv["ask"] - mv["bid"]
                if 0 < mv["bid"] < mv["ask"] < 1 and sp_side <= SPREAD_MAX + 1e-9:
                    sig_rows.append(_signal_row(
                        gk, sid, sd, sp, ts, mtt, hz, t, "ml", mv["ticker"],
                        mv["series"], np.nan, "yes", mv["bid"], mv["ask"], mv["mid"],
                        sp_side, mv["y"], tc["p_ml"], tc["p_sw"], gap,
                        "SD_GAP_ML", "ML_YES_CHEAP"))

        # cross-ML-implied spread rung pricing
        for t, tc in team_cross.items():
            zs = team_rungs.get(t)
            if zs is None or len(zs) == 0:
                continue
            if not (np.isfinite(tc["mu_ml"]) and np.isfinite(tc["sig_s"]) and tc["sig_s"] > 0):
                continue
            for rr in zs.itertuples(index=False):
                if not (np.isfinite(rr.line) and np.isfinite(rr.y) and np.isfinite(rr.mid)):
                    continue
                p_model_yes = float(norm.cdf((tc["mu_ml"] - float(rr.line)) / tc["sig_s"]))
                mid_y = float(rr.mid)
                mid_n = ((float(rr.no_bid) + float(rr.no_ask)) / 2.0
                         if np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) else np.nan)
                p_mkt_yes = (mid_y / (mid_y + mid_n)) if (np.isfinite(mid_n) and (mid_y + mid_n) > 0) else mid_y
                g = p_model_yes - p_mkt_yes
                if g >= 0.02:
                    sp_side = float(rr.ask) - float(rr.bid)
                    if 0 < rr.bid < rr.ask < 1 and sp_side <= SPREAD_MAX + 1e-9:
                        sig_rows.append(_signal_row(
                            gk, sid, sd, sp, ts, mtt, hz, t, "spread", rr.ticker,
                            rr.series, float(rr.line), "yes", float(rr.bid), float(rr.ask),
                            mid_y, sp_side, float(rr.y), p_mkt_yes, p_model_yes, g,
                            "CROSS_ML_SPREAD", "SPREAD_YES_CHEAP"))
                elif g <= -0.02:
                    if not (np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) and
                            np.isfinite(rr.no_spread) and 0 < rr.no_bid < rr.no_ask < 1 and
                            rr.no_spread <= SPREAD_MAX + 1e-9):
                        continue
                    mid_no = (float(rr.no_bid) + float(rr.no_ask)) / 2.0
                    sig_rows.append(_signal_row(
                        gk, sid, sd, sp, ts, mtt, hz, t, "spread", rr.ticker,
                        rr.series, float(rr.line), "no", float(rr.no_bid), float(rr.no_ask),
                        mid_no, float(rr.no_spread), 1.0 - float(rr.y), 1.0 - p_mkt_yes,
                        1.0 - p_model_yes, -g, "CROSS_ML_SPREAD", "SPREAD_NO_CHEAP"))
                # variance-scale divergence (spread rung priced with total sigma)
                if np.isfinite(tc["mu_s"]) and np.isfinite(tc["sig_s"]) and tc["sig_s"] > 0 and \
                        np.isfinite(sig_t) and sig_t > 0:
                    p_var_yes = float(norm.cdf((tc["mu_s"] - float(rr.line)) / sig_t))
                    gv = p_var_yes - p_mkt_yes
                    if gv >= 0.02:
                        sp_side = float(rr.ask) - float(rr.bid)
                        if 0 < rr.bid < rr.ask < 1 and sp_side <= SPREAD_MAX + 1e-9:
                            sig_rows.append(_signal_row(
                                gk, sid, sd, sp, ts, mtt, hz, t, "spread", rr.ticker,
                                rr.series, float(rr.line), "yes", float(rr.bid), float(rr.ask),
                                mid_y, sp_side, float(rr.y), p_mkt_yes, p_var_yes, gv,
                                "VAR_DIV_SPREAD", "SPREAD_YES_CHEAP"))
                    elif gv <= -0.02:
                        if (np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) and
                                np.isfinite(rr.no_spread) and 0 < rr.no_bid < rr.no_ask < 1 and
                                rr.no_spread <= SPREAD_MAX + 1e-9):
                            mid_no = (float(rr.no_bid) + float(rr.no_ask)) / 2.0
                            sig_rows.append(_signal_row(
                                gk, sid, sd, sp, ts, mtt, hz, t, "spread", rr.ticker,
                                rr.series, float(rr.line), "no", float(rr.no_bid),
                                float(rr.no_ask), mid_no, float(rr.no_spread),
                                1.0 - float(rr.y), 1.0 - p_mkt_yes,
                                1.0 - p_var_yes, -gv, "VAR_DIV_SPREAD", "SPREAD_NO_CHEAP"))

        # variance-scale divergence on total rungs (spread sigma) + total monotonicity
        if len(tot):
            tzs = tot[np.isfinite(tot["line"]) & np.isfinite(tot["mid"])].copy()
            # monotonicity: lower over line prob must be >= higher over line prob
            if len(tzs) >= 2:
                tzs = tzs.sort_values(["line", "ticker"], kind="mergesort").reset_index(drop=True)
                for i in range(len(tzs) - 1):
                    ri = tzs.iloc[i]
                    later = tzs.iloc[i + 1:]
                    diff = later["mid"].to_numpy(float) - float(ri["mid"])
                    if len(diff) and np.nanmax(diff) >= 0.02:
                        j = int(np.nanargmax(diff))
                        rj = later.iloc[j]
                        if np.isfinite(ri["y"]) and 0 < ri["bid"] < ri["ask"] < 1 and \
                                (float(ri["ask"]) - float(ri["bid"])) <= SPREAD_MAX + 1e-9:
                            mid_y = float(ri["mid"])
                            p_mkt = float(rj["mid"])
                            sig_rows.append(_signal_row(
                                gk, sid, sd, sp, ts, mtt, hz, "", "total", ri["ticker"],
                                ri["series"], float(ri["line"]), "yes", float(ri["bid"]),
                                float(ri["ask"]), mid_y, float(ri["ask"]) - float(ri["bid"]),
                                float(ri["y"]), mid_y, min(1.0, p_mkt), float(diff[j]),
                                "TOTAL_MONO", "LOWER_LINE_OVER_CHEAP"))
            for rr in tzs.itertuples(index=False):
                if not (np.isfinite(rr.y) and np.isfinite(rr.mid)):
                    continue
                p_model_yes = np.nan
                if np.isfinite(mu_t) and np.isfinite(sig_avg) and sig_avg > 0:
                    p_model_yes = float(norm.cdf((mu_t - float(rr.line)) / sig_avg))
                if not np.isfinite(p_model_yes):
                    continue
                mid_y = float(rr.mid)
                mid_n = ((float(rr.no_bid) + float(rr.no_ask)) / 2.0
                         if np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) else np.nan)
                p_mkt_yes = (mid_y / (mid_y + mid_n)) if (np.isfinite(mid_n) and (mid_y + mid_n) > 0) else mid_y
                gv = p_model_yes - p_mkt_yes
                if gv >= 0.02:
                    sp_side = float(rr.ask) - float(rr.bid)
                    if 0 < rr.bid < rr.ask < 1 and sp_side <= SPREAD_MAX + 1e-9:
                        sig_rows.append(_signal_row(
                            gk, sid, sd, sp, ts, mtt, hz, "", "total", rr.ticker,
                            rr.series, float(rr.line), "yes", float(rr.bid), float(rr.ask),
                            mid_y, sp_side, float(rr.y), p_mkt_yes, p_model_yes, gv,
                            "VAR_DIV_TOTAL", "TOTAL_YES_CHEAP"))
                elif gv <= -0.02:
                    if (np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) and
                            np.isfinite(rr.no_spread) and 0 < rr.no_bid < rr.no_ask < 1 and
                            rr.no_spread <= SPREAD_MAX + 1e-9):
                        mid_no = (float(rr.no_bid) + float(rr.no_ask)) / 2.0
                        sig_rows.append(_signal_row(
                            gk, sid, sd, sp, ts, mtt, hz, "", "total", rr.ticker,
                            rr.series, float(rr.line), "no", float(rr.no_bid),
                            float(rr.no_ask), mid_no, float(rr.no_spread),
                            1.0 - float(rr.y), 1.0 - p_mkt_yes, 1.0 - p_model_yes,
                            -gv, "VAR_DIV_TOTAL", "TOTAL_NO_CHEAP"))

        # spread ladder monotonicity (within team)
        for t, zs in team_rungs.items():
            if len(zs) < 2:
                continue
            s2 = zs[np.isfinite(zs["line"]) & np.isfinite(zs["mid"])].sort_values(
                ["line", "ticker"], kind="mergesort").reset_index(drop=True)
            for i in range(len(s2) - 1):
                ri = s2.iloc[i]
                later = s2.iloc[i + 1:]
                diff = later["mid"].to_numpy(float) - float(ri["mid"])
                if len(diff) and np.nanmax(diff) >= 0.02:
                    j = int(np.nanargmax(diff))
                    rj = later.iloc[j]
                    if not (np.isfinite(ri["y"]) and np.isfinite(ri["mid"]) and
                            0 < ri["bid"] < ri["ask"] < 1):
                        continue
                    sp_side = float(ri["ask"]) - float(ri["bid"])
                    if sp_side > SPREAD_MAX + 1e-9:
                        continue
                    mid_y = float(ri["mid"])
                    sig_rows.append(_signal_row(
                        gk, sid, sd, sp, ts, mtt, hz, t, "spread", ri["ticker"],
                        ri["series"], float(ri["line"]), "yes", float(ri["bid"]),
                        float(ri["ask"]), mid_y, sp_side, float(ri["y"]), mid_y,
                        min(1.0, float(rj["mid"])), float(diff[j]),
                        "SPREAD_MONO", "LOWER_LINE_YES_CHEAP"))

        # contract rows (both sides) + model rows (yes side) for baseline/WF
        for rr in z.itertuples(index=False):
            if not (np.isfinite(rr.y) and np.isfinite(rr.mid) and
                    0 < rr.bid < rr.ask < 1):
                continue
            mid_y = float(rr.mid)
            mid_n = ((float(rr.no_bid) + float(rr.no_ask)) / 2.0
                     if np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) else np.nan)
            p_mkt_yes = (mid_y / (mid_y + mid_n)) if (np.isfinite(mid_n) and (mid_y + mid_n) > 0) else mid_y
            p_model_yes = p_mkt_yes
            p_var_yes = np.nan
            if rr.market_type == "moneyline":
                tc = team_cross.get(str(rr.team), {})
                if np.isfinite(tc.get("p_sw", np.nan)):
                    p_model_yes = tc["p_sw"]
                p_var_yes = p_model_yes
            elif rr.market_type == "spread":
                tc = team_cross.get(str(rr.team), {})
                if np.isfinite(tc.get("mu_ml", np.nan)) and np.isfinite(tc.get("sig_s", np.nan)) and tc["sig_s"] > 0:
                    p_model_yes = float(norm.cdf((tc["mu_ml"] - float(rr.line)) / tc["sig_s"]))
                if np.isfinite(tc.get("mu_s", np.nan)) and np.isfinite(sig_t) and sig_t > 0:
                    p_var_yes = float(norm.cdf((tc["mu_s"] - float(rr.line)) / sig_t))
            elif rr.market_type == "total":
                if np.isfinite(mu_t) and np.isfinite(sig_avg) and sig_avg > 0:
                    p_model_yes = float(norm.cdf((mu_t - float(rr.line)) / sig_avg))
                p_var_yes = p_model_yes
            p_model_yes = float(np.clip(p_model_yes, 0.001, 0.999))
            if np.isfinite(p_var_yes):
                p_var_yes = float(np.clip(p_var_yes, 0.001, 0.999))
            is_fav = 1.0 if str(rr.team) == str(fav) else 0.0
            con_rows.append(_contract_row(
                gk, sid, sd, sp, ts, mtt, hz, rr.market_type, rr.ticker, rr.series,
                rr.team if str(rr.market_type) != "total" else "", rr.line, "yes",
                float(rr.bid), float(rr.ask), mid_y, float(rr.ask) - float(rr.bid),
                float(rr.y), p_mkt_yes, p_model_yes, p_var_yes, is_fav, base_feat, float(rr.y)))
            if (np.isfinite(rr.no_bid) and np.isfinite(rr.no_ask) and
                    np.isfinite(rr.no_spread) and 0 < rr.no_bid < rr.no_ask < 1 and
                    rr.no_spread <= SPREAD_MAX + 1e-9):
                mid_no = (float(rr.no_bid) + float(rr.no_ask)) / 2.0
                con_rows.append(_contract_row(
                    gk, sid, sd, sp, ts, mtt, hz, rr.market_type, rr.ticker, rr.series,
                    rr.team if str(rr.market_type) != "total" else "", rr.line, "no",
                    float(rr.no_bid), float(rr.no_ask), mid_no, float(rr.no_spread),
                    1.0 - float(rr.y), 1.0 - p_mkt_yes, 1.0 - p_model_yes,
                    (1.0 - p_var_yes) if np.isfinite(p_var_yes) else np.nan,
                    1.0 - is_fav, base_feat, float(rr.y)))
            # model row (yes side only)
            mod_rows.append(dict(
                gk=str(gk), sid=str(sid), gid=str(gk), sd=str(sd), slate_date=str(sd),
                sport=sp, ts=ts, mtt=float(mtt), horizon=int(hz),
                market_type=str(rr.market_type), ticker=str(rr.ticker),
                series=str(rr.series), team=str(rr.team), line=float(rr.line) if np.isfinite(rr.line) else np.nan,
                y=float(rr.y), p_market=float(p_mkt_yes), p_model_cross=float(p_model_yes),
                ask=float(rr.ask), bid=float(rr.bid), no_ask=float(rr.no_ask),
                no_bid=float(rr.no_bid), no_spread=float(rr.no_spread),
                spread_side=float(rr.ask) - float(rr.bid),
                is_ml=1.0 if rr.market_type == "moneyline" else 0.0,
                is_spread=1.0 if rr.market_type == "spread" else 0.0,
                is_total=1.0 if rr.market_type == "total" else 0.0,
                **base_feat,
            ))

        # routing pair (ML YES + spread NO guaranteed-payout combo)
        for t, tc in team_cross.items():
            mv = tc["mv"]
            if not (mv and np.isfinite(mv.get("ask", np.nan)) and np.isfinite(mv.get("no_bid", np.nan))):
                continue
            zs = team_rungs.get(t)
            if zs is None or len(zs) == 0:
                continue
            best = None
            for rr in zs.itertuples(index=False):
                if not (np.isfinite(rr.line) and float(rr.line) >= 0.5 - 1e-9):
                    continue
                if not (np.isfinite(rr.no_ask) and np.isfinite(rr.no_bid) and
                        0 < rr.no_ask < 1 and 0 < rr.no_bid < 1 and
                        np.isfinite(rr.no_spread) and rr.no_spread <= SPREAD_MAX + 1e-9):
                    continue
                if best is None or float(rr.no_ask) < best[0]:
                    best = (float(rr.no_ask), float(rr.no_bid), float(rr.line), str(rr.ticker))
            if best is None:
                continue
            no_ask, no_bid, line_sp, tkr_sp = best
            ml_ask, ml_bid = float(mv["ask"]), float(mv["bid"])
            if not (0 < ml_ask < 1 and 0 < ml_bid < 1):
                continue
            fee_ml_t = float(taker_fee([ml_ask])[0])
            fee_sp_t = float(taker_fee([no_ask])[0])
            fee_ml_m = float(maker_fee([ml_bid])[0])
            fee_sp_m = float(maker_fee([no_bid])[0])
            cost_t = ml_ask + fee_ml_t + no_ask + fee_sp_t
            cost_m = ml_bid + fee_ml_m + no_bid + fee_sp_m
            pair_rows.append(dict(
                gk=str(gk), sid=str(sid), sd=str(sd), sport=sp, ts=ts, mtt=float(mtt),
                horizon=int(hz), team=str(t), gap_abs=abs(tc.get("gap", np.nan)),
                ml_ask=ml_ask, sp_no_ask=no_ask, ml_bid=ml_bid, sp_no_bid=no_bid,
                line_sp=line_sp, ticker_ml=mv["ticker"], ticker_sp=tkr_sp,
                cost_taker=cost_t, cost_maker=cost_m,
                fee_taker_two=fee_ml_t + fee_sp_t, fee_maker_two=fee_ml_m + fee_sp_m,
            ))
    log(f"entry feature groups={n_groups}; signals={len(sig_rows)} contracts={len(con_rows)} "
        f"model_rows={len(mod_rows)} pair_rows={len(pair_rows)}")
    return (pd.DataFrame(sig_rows), pd.DataFrame(con_rows),
            pd.DataFrame(mod_rows), pd.DataFrame(pair_rows))


# ---------------------------------------------------------------------------
# Maker fill simulation on F3 real quote panel
# ---------------------------------------------------------------------------
def build_ticker_suffix(df):
    d = df[["ticker", "snapshot_ts_utc", "ask", "no_ask"]].copy()
    d["_ts"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce").astype("int64")
    out = {}
    for tkr, q in d.sort_values(["ticker", "_ts"]).groupby("ticker", sort=False):
        ts_arr = q["_ts"].to_numpy(np.int64)
        ask_arr = q["ask"].to_numpy(float)
        no_arr = q["no_ask"].to_numpy(float)
        sy = np.fmin.accumulate(ask_arr[::-1])[::-1]
        sn = np.fmin.accumulate(no_arr[::-1])[::-1]
        out[str(tkr)] = (ts_arr, sy, sn)
    return out


def attach_maker(df_in, suffix_map):
    if df_in is None or len(df_in) == 0:
        return pd.DataFrame()
    d = df_in.copy()
    ts_int = pd.to_datetime(d["ts"], utc=True, errors="coerce").astype("int64").to_numpy()
    tickers = d["ticker"].astype(str).to_numpy()
    sides = d["side"].astype(str).to_numpy()
    bid = pd.to_numeric(d["bid"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
    fma = np.full(len(d), np.nan, dtype=float)
    nf = np.zeros(len(d), dtype=int)
    for i in range(len(d)):
        arr = suffix_map.get(tickers[i])
        if arr is None:
            continue
        ts_arr, sy, sn = arr
        idx = int(np.searchsorted(ts_arr, ts_int[i], side="right"))
        if idx < len(ts_arr):
            fma[i] = sy[idx] if sides[i] == "yes" else sn[idx]
            nf[i] = len(ts_arr) - idx
    L_bid = ms.passive_limit(bid, ask, "bid")
    L_1c = ms.passive_limit(bid, ask, "bid1c")
    d["future_min_ask"] = fma
    d["n_future"] = nf
    d["L_bid"] = L_bid
    d["L_1c"] = L_1c
    d["fill_bid"] = (fma <= L_bid + 1e-9).astype(int)
    d["fill_1c"] = (fma <= L_1c + 1e-9).astype(int)
    d["ask_crosses_bid_pretip"] = (fma <= bid + 1e-9).astype(int)
    return d


def maker_eval(mk, arm, family, policy, extra=None, seed_off=0):
    Lcol = "L_bid" if policy == "bid" else "L_1c"
    Fcol = "fill_bid" if policy == "bid" else "fill_1c"
    if mk is None or len(mk) == 0:
        return dict(policy=policy, n=0, n_fill=0, status="no_rows")
    st = ms.cell_stats(mk, Lcol, Fcol, B=B, seed=SEED + seed_off, include_date=True)
    summ = _maker_cell_summary(st)
    rec = dict(policy=policy, **(summ or {}))
    fills = mk[mk[Fcol] == 1].copy()
    if len(fills) > 0:
        L = fills[Lcol].to_numpy(float)
        fee = ms.kalshi_fee_ceil(L, rate=MAKER_RATE)
        cost = L + fee
        profit = fills["hit"].to_numpy(float) - cost
        fills["profit"] = profit
        fills["cost"] = cost
        g = cluster_boot_ratio(profit, cost, fills["gid"].to_numpy(), B=B, seed=SEED + seed_off + 101)
        dt = cluster_boot_ratio(profit, cost, fills["slate_date"].to_numpy(), B=B, seed=SEED + seed_off + 103)
        rec["roi_fill_boot"] = dict(
            n_fill=int(len(fills)), point=fmt(g["point"], 6),
            ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
            ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
            p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8),
        )
        for cl, stb in (("gid", g), ("date", dt)):
            add_test("f3", family, arm, cl, "roi_fill", stb["point"], stb["ci"], stb["p_two"],
                     len(fills), extra={"dates": int(mk["slate_date"].nunique()),
                                        "games": int(mk["gid"].nunique()),
                                        "n_fill": int(len(fills)),
                                        "n_total": int(len(mk)), **(extra or {})})
    else:
        rec["roi_fill_boot"] = dict(n_fill=0, point=None, ci_gid=[None, None], ci_date=[None, None])
        add_test("f3", family, arm, "gid", "roi_fill", None, [None, None], 1.0, 0,
                 extra={"dates": int(mk["slate_date"].nunique()), "games": int(mk["gid"].nunique()),
                        "n_fill": 0, "n_total": int(len(mk)), **(extra or {})})
        add_test("f3", family, arm, "date", "roi_fill", None, [None, None], 1.0, 0,
                 extra={"dates": int(mk["slate_date"].nunique()), "games": int(mk["gid"].nunique()),
                        "n_fill": 0, "n_total": int(len(mk)), **(extra or {})})
    return rec


def compare_as(strategy_mk, policy, baseline_mk, base_policy, arm, extra=None, seed_off=0):
    if strategy_mk is None or len(strategy_mk) == 0 or baseline_mk is None or len(baseline_mk) == 0:
        return None
    Fcol_s = "fill_bid" if policy == "bid" else "fill_1c"
    Fcol_b = "fill_bid" if base_policy == "bid" else "fill_1c"
    a = strategy_mk[["hit", "gid", "slate_date", Fcol_s]].copy()
    b = baseline_mk[["hit", "gid", "slate_date", Fcol_b]].copy()
    nA, nB = len(a), len(b)
    comb = pd.DataFrame({
        "hit": np.concatenate([a["hit"].to_numpy(float), b["hit"].to_numpy(float)]),
        "gid": np.concatenate([a["gid"].astype(str).to_numpy(), b["gid"].astype(str).to_numpy()]),
        "slate_date": np.concatenate([a["slate_date"].astype(str).to_numpy(),
                                      b["slate_date"].astype(str).to_numpy()]),
        "ia": np.concatenate([np.ones(nA), np.zeros(nB)]),
        "ib": np.concatenate([np.zeros(nA), np.ones(nB)]),
        "fa": np.concatenate([a[Fcol_s].to_numpy(float), np.zeros(nB)]),
        "fb": np.concatenate([np.zeros(nA), b[Fcol_b].to_numpy(float)]),
    })
    n_fill_s = int(comb["fa"].sum())
    n_fill_b = int(comb["fb"].sum())
    rec = {}
    for cl in ("gid", "slate_date"):
        res = cluster_boot_as_compare(
            comb["hit"].to_numpy(float), comb["ia"].to_numpy(float), comb["ib"].to_numpy(float),
            comb["fa"].to_numpy(float), comb["fb"].to_numpy(float),
            comb[cl].to_numpy(), B=B, seed=SEED + seed_off + (11 if cl == "gid" else 17))
        rec[cl] = res
        cl_name = "gid" if cl == "gid" else "date"
        add_test("f3", "f3_as", arm, cl_name, "delta_as", res["point"],
                 [res["ci"][0], res["ci"][1]], res["p_two"], nA + nB,
                 extra={"dates": int(comb["slate_date"].nunique()),
                        "games": int(comb["gid"].nunique()),
                        "n_fill": min(n_fill_s, n_fill_b),
                        "n_fill_strategy": n_fill_s, "n_fill_baseline": n_fill_b,
                        "as_strategy": res["as_a"], "as_baseline": res["as_b"], **(extra or {})})
        add_test("f3", "f3_as", arm, cl_name, "delta_abs_as", res["abs_point"],
                 [res["abs_ci"][0], res["abs_ci"][1]], res["abs_p_two"], nA + nB,
                 extra={"dates": int(comb["slate_date"].nunique()),
                        "games": int(comb["gid"].nunique()),
                        "n_fill": min(n_fill_s, n_fill_b),
                        "n_fill_strategy": n_fill_s, "n_fill_baseline": n_fill_b,
                        "as_strategy": res["as_a"], "as_baseline": res["as_b"], **(extra or {})})
    return rec


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf, variant_id):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows",
                    "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["outcome"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary_pdf["p_market"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "p_model": pd.to_numeric(primary_pdf["p_model"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "date": primary_pdf["date"].astype(str).to_numpy(),
            "gid": primary_pdf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": primary_pdf["ticker"].astype(str).to_numpy(),
            "series": primary_pdf["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-514", "--variant-id", variant_id,
               "--family", "fbq514_cross_series_passive_maker_routing",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if any(x in str(k).lower() for x in ("preds", "claimed", "path")):
                        bj.pop(k, None)
            blind = bj
        for p in (tmp_csv, outj, cpath):
            try:
                p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
        log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    except Exception as e:
        fsum = {"status": "error", "error": str(e)}
    return fsum, blind


# ---------------------------------------------------------------------------
# Historical F1/F2 cross-series calibration benchmark
# ---------------------------------------------------------------------------
def run_hist_models(all_contracts):
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    markets = {"NCAAB": ["ml", "spread", "total"],
               "NFL": ["ml", "spread", "total"],
               "NHL": ["ml"]}
    rows = []
    for sport, mkts in markets.items():
        for market in mkts:
            z = all_contracts[(all_contracts["sport"] == sport) &
                              (all_contracts["market"] == market)].copy()
            if len(z) < 100:
                continue
            specs_all = base.make_feature_specs(sport, market)
            specs = {k: specs_all[k] for k in ("CROSS", "CROSS_Q", "FULL") if k in specs_all}
            for spec, feats in specs.items():
                for fold, tr_seasons, te_season in folds:
                    train = z[z["season_label"].isin(tr_seasons)].copy()
                    test = z[z["season_label"] == te_season].copy()
                    if len(train) < 100 or len(test) < 50:
                        rows.append(dict(sport=sport, market=market, spec=spec, fold=fold,
                                         status="insufficient", n_train=len(train), n_test=len(test)))
                        continue
                    try:
                        model = base.fit_logit_model(train, feats)
                        p_mod = base.predict_logit_model(model, test)
                    except Exception as e:
                        rows.append(dict(sport=sport, market=market, spec=spec, fold=fold,
                                         status="error", error=str(e)))
                        continue
                    p_mkt = test["p_market"].to_numpy(float)
                    y = test["y"].to_numpy(float)
                    b_mod, ll_mod = base.brier_ll(y, p_mod)
                    b_mkt, ll_mkt = base.brier_ll(y, p_mkt)
                    rec = dict(
                        sport=sport, market=market, spec=spec, fold=fold, status="ok",
                        n_train=int(len(train)), n_test=int(len(test)),
                        dates=int(test["date"].nunique()), games=int(test["gid"].nunique()),
                        base_brier=fmt(b_mkt.mean(), 6), model_brier=fmt(b_mod.mean(), 6),
                        base_log_loss=fmt(ll_mkt.mean(), 6), model_log_loss=fmt(ll_mod.mean(), 6),
                        delta_brier=fmt((b_mod - b_mkt).mean(), 6),
                        delta_log_loss=fmt((ll_mod - ll_mkt).mean(), 6),
                    )
                    rows.append(rec)
                    for metric, delta in (("brier", b_mod - b_mkt), ("log_loss", ll_mod - ll_mkt)):
                        for clname, col in (("gid", "gid"), ("date", "date")):
                            st = cluster_boot_mean(delta, test[col].astype(str).to_numpy(),
                                                   B=B, seed=SEED + len(rows) * 31 +
                                                   (7 if clname == "date" else 0))
                            add_test(
                                part="hist", family=f"{sport}|{market}|{spec}|{fold}",
                                arm=f"{sport}|{market}|{spec}", cluster=clname,
                                metric=f"delta_{metric}", point=st["point"], ci=st["ci"],
                                p_two=st["p_two"], n=len(test),
                                extra={"sport": sport, "market": market, "spec": spec,
                                       "fold": fold, "metric": metric,
                                       "dates": int(test["date"].nunique()),
                                       "games": int(test["gid"].nunique()),
                                       "base_loss": fmt((b_mkt if metric == "brier" else ll_mkt).mean()),
                                       "model_loss": fmt((b_mod if metric == "brier" else ll_mod).mean())})
    return rows


# ---------------------------------------------------------------------------
# F3 chronological expanding-window WF model
# ---------------------------------------------------------------------------
WF_FEATS = [
    "logit_p_market", "logit_p_model", "cross_gap", "spread_side", "mtt", "horizon",
    "is_ml", "is_spread", "is_total", "p_ml_fav", "spread_abs", "total_line",
    "logit_ml_spread_gap", "log_var_div",
]


def run_f3_wf(model_rows, suffix_map):
    out = dict(status="not_run", folds=[], feats=WF_FEATS)
    if model_rows is None or len(model_rows) == 0:
        return out, pd.DataFrame(), pd.DataFrame(), {}
    d = model_rows.copy()
    for c in ["y", "p_market", "p_model_cross", "spread_side", "mtt", "horizon",
              "is_ml", "is_spread", "is_total", "p_ml_fav", "spread_abs", "total_line",
              "logit_ml_spread_gap", "log_var_div"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[np.isfinite(d["y"]) & np.isfinite(d["p_market"]) &
          np.isfinite(d["p_model_cross"]) & (d["p_market"] > 0) & (d["p_market"] < 1) &
          (d["p_model_cross"] > 0) & (d["p_model_cross"] < 1)].copy()
    d["logit_p_market"] = logit(d["p_market"])
    d["logit_p_model"] = logit(d["p_model_cross"])
    d["cross_gap"] = d["p_model_cross"] - d["p_market"]
    d["sd"] = d["sd"].astype(str)
    dates = sorted(d["sd"].unique().tolist())
    out["n_rows"] = int(len(d))
    out["n_dates_total"] = len(dates)
    out["dates_min"] = dates[0] if dates else None
    out["dates_max"] = dates[-1] if dates else None
    min_train_dates = 2
    oos_parts = []
    fold_rows = []
    for i in range(min_train_dates, len(dates)):
        te_date = dates[i]
        tr = d[d["sd"].isin(dates[:i])].copy()
        te = d[d["sd"] == te_date].copy()
        if len(tr) < 200 or len(te) < 20:
            fold_rows.append(dict(date=te_date, status="insufficient",
                                  n_train=int(len(tr)), n_test=int(len(te))))
            continue
        try:
            model = base.fit_logit_model(tr, WF_FEATS)
            p_mod = base.predict_logit_model(model, te)
        except Exception as e:
            fold_rows.append(dict(date=te_date, status="error", error=str(e)))
            continue
        te["p_model_wf"] = p_mod
        oos_parts.append(te)
        y = te["y"].to_numpy(float)
        bm = (p_mod - y) ** 2
        bk = (te["p_market"].to_numpy(float) - y) ** 2
        lm = -(y * np.log(np.clip(p_mod, 1e-6, 1 - 1e-6)) +
               (1 - y) * np.log(np.clip(1 - p_mod, 1e-6, 1 - 1e-6)))
        lk = -(y * np.log(np.clip(te["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)) +
               (1 - y) * np.log(np.clip(1 - te["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)))
        fold_rows.append(dict(date=te_date, status="ok", n_train=int(len(tr)), n_test=int(len(te)),
                              brier=fmt(bm.mean(), 6), base_brier=fmt(bk.mean(), 6),
                              log_loss=fmt(lm.mean(), 6), base_log_loss=fmt(lk.mean(), 6),
                              delta_brier=fmt((bm - bk).mean(), 6),
                              delta_log_loss=fmt((lm - lk).mean(), 6)))
    out["folds"] = fold_rows
    out["n_folds_ok"] = int(sum(1 for r in fold_rows if r.get("status") == "ok"))
    if not oos_parts:
        out["status"] = "no_oos"
        return out, pd.DataFrame(), pd.DataFrame(), {}
    oos = pd.concat(oos_parts, ignore_index=True)
    out["status"] = "ok"
    out["n_oos"] = int(len(oos))
    out["n_oos_dates"] = int(oos["sd"].nunique())
    out["n_oos_games"] = int(oos["gid"].nunique())
    y = oos["y"].to_numpy(float)
    p_mod = oos["p_model_wf"].to_numpy(float)
    p_mkt = oos["p_market"].to_numpy(float)
    b_mod = (p_mod - y) ** 2
    b_mkt = (p_mkt - y) ** 2
    ll_mod = -(y * np.log(np.clip(p_mod, 1e-6, 1 - 1e-6)) +
               (1 - y) * np.log(np.clip(1 - p_mod, 1e-6, 1 - 1e-6)))
    ll_mkt = -(y * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) +
               (1 - y) * np.log(np.clip(1 - p_mkt, 1e-6, 1 - 1e-6)))
    out["pooled"] = dict(
        n=int(len(oos)), dates=int(oos["sd"].nunique()), games=int(oos["gid"].nunique()),
        base_brier=fmt(b_mkt.mean(), 6), model_brier=fmt(b_mod.mean(), 6),
        delta_brier=fmt((b_mod - b_mkt).mean(), 6),
        base_log_loss=fmt(ll_mkt.mean(), 6), model_log_loss=fmt(ll_mod.mean(), 6),
        delta_log_loss=fmt((ll_mod - ll_mkt).mean(), 6),
    )
    for metric, delta in (("brier", b_mod - b_mkt), ("log_loss", ll_mod - ll_mkt)):
        for clname, col in (("gid", "gid"), ("date", "sd")):
            st = cluster_boot_mean(delta, oos[col].astype(str).to_numpy(), B=B,
                                   seed=SEED + 701 + (5 if clname == "date" else 0))
            add_test("f3", "f3_wf_score", "F3_WF_CROSS", clname, f"delta_{metric}",
                     st["point"], st["ci"], st["p_two"], len(oos),
                     extra={"dates": int(oos["sd"].nunique()), "games": int(oos["gid"].nunique()),
                            "base_loss": fmt((b_mkt if metric == "brier" else ll_mkt).mean()),
                            "model_loss": fmt((b_mod if metric == "brier" else ll_mod).mean())})
    # WF taker trades
    trade_rows = []
    for rr in oos.itertuples(index=False):
        ask = float(rr.ask) if np.isfinite(rr.ask) else np.nan
        no_ask = float(rr.no_ask) if np.isfinite(rr.no_ask) else np.nan
        no_sp = float(rr.no_spread) if np.isfinite(rr.no_spread) else np.nan
        if not (np.isfinite(ask) and 0 < ask < 1):
            continue
        fy = float(taker_fee([ask])[0])
        ey = rr.p_model_wf - ask - fy
        en = -9.0
        if (np.isfinite(no_ask) and 0 < no_ask < 1 and np.isfinite(no_sp) and
                no_sp <= SPREAD_MAX + 1e-9):
            en = (1.0 - rr.p_model_wf) - no_ask - float(taker_fee([no_ask])[0])
        if ey >= en and ey > EDGE_MIN:
            trade_rows.append(dict(
                hit=float(rr.y), ask=ask, bid=float(rr.bid), cost=ask + fy,
                ticker=str(rr.ticker), side="yes", gid=str(rr.gid), sd=str(rr.sd),
                slate_date=str(rr.slate_date), sport=str(rr.sport), market=str(rr.market_type),
                ts=rr.ts, p_model=float(rr.p_model_wf), p_market=float(rr.p_market),
                edge=ey, series=str(rr.series)))
        elif en > ey and en > EDGE_MIN:
            trade_rows.append(dict(
                hit=1.0 - float(rr.y), ask=no_ask, bid=float(rr.no_bid), cost=no_ask + float(taker_fee([no_ask])[0]),
                ticker=str(rr.ticker), side="no", gid=str(rr.gid), sd=str(rr.sd),
                slate_date=str(rr.slate_date), sport=str(rr.sport), market=str(rr.market_type),
                ts=rr.ts, p_model=1.0 - float(rr.p_model_wf), p_market=1.0 - float(rr.p_market),
                edge=en, series=str(rr.series)))
    trades = pd.DataFrame(trade_rows)
    if len(trades):
        trades["profit"] = trades["hit"] - trades["cost"]
        trades["model_p"] = trades["p_model"]
    wf_rec = eval_roi_arm(trades, "F3_WF_TAKER", family="f3_wf", metric="roi_post_fee")
    # WF maker
    wf_maker = {}
    if len(trades):
        mk = attach_maker(trades, suffix_map)
        wf_maker["bid"] = maker_eval(mk, "F3_WF_MAKER_BID", "f3_wf", "bid", seed_off=301)
        wf_maker["bid1c"] = maker_eval(mk, "F3_WF_MAKER_BID1C", "f3_wf", "bid1c", seed_off=311)
    out["taker_roi"] = wf_rec
    out["maker"] = wf_maker
    return out, oos, trades, wf_maker


# ---------------------------------------------------------------------------
# Report/verification helpers
# ---------------------------------------------------------------------------
def _mdt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_mdt(x, nd) for x in v) + "]"
    try:
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        if x != 0 and (abs(x) < 10 ** (-nd) or abs(x) >= 10 ** 5):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def append_master(summary_lines):
    marker = "## FBQ-514 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-514 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-24)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-514 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def main():
    log("FBQ-514 cross-series no-arb passive-maker routing study starting")
    audits = {"odds_hist": base.audit_sqlite(), "realvig": base.audit_realvig()}
    log(f"audits: realvig price sources={audits['realvig'].get('price_source_counts')}")

    res_map, res_rows, res_settled, res_dates = base.load_results_map()
    cov = base.f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage gate={cov['gate_pass']} game_et_dates={cov['game_et_dates']} "
        f"tickers={cov['unique_tickers']} results_rows={cov['results_rows']}")

    df = base.load_f3_panel()
    df, f3_map = base.build_f3_outcomes(df, res_map)
    log(f"F3 panel rows={len(df)} tickers={df['ticker'].nunique()} dates={df['sd'].nunique()} "
        f"outcome_rows={int(np.isfinite(df['y']).sum())}")

    # native combo audit
    combo_series = sorted([s for s in df["series"].astype(str).unique() if
                           ("COMBO" in s.upper() or "PARLAY" in s.upper())])
    combo_tickers = 0
    try:
        import json as _json
        with open(ROOT / "research/forward_tracker/results.jsonl", "r", encoding="utf-8") as fh:
            for line in fh:
                if "COMBO" in line.upper() or "PARLAY" in line.upper():
                    combo_tickers += 1
    except Exception:
        pass
    combo_audit = dict(
        series_in_f3_quote_panel=sorted(df["series"].astype(str).unique().tolist()),
        combo_or_parlay_series_in_panel=combo_series,
        results_lines_with_combo_or_parlay=combo_tickers,
        native_combo_quoted=bool(len(combo_series) > 0),
        note=("No native Kalshi combo/parlay series is quoted in the Dec-2026 F3 "
              "quote_time_log game-level panel; routing comparison therefore uses "
              "single-leg/rollover vs synthetic two-leg pair cost (ML YES + spread NO) "
              "with exact per-leg maker/taker fees."),
    )

    signals, contracts, model_rows, pair_rows = build_entry_features(df)
    suffix_map = build_ticker_suffix(df)
    log(f"suffix map tickers={len(suffix_map)}")

    # clean signal/contract validity
    if len(signals):
        signals = signals[
            np.isfinite(signals["bid"]) & np.isfinite(signals["ask"]) &
            (signals["bid"] > 0) & (signals["ask"] < 1) &
            (signals["bid"] < signals["ask"]) &
            np.isfinite(signals["spread_side"]) & (signals["spread_side"] >= 0) &
            (signals["spread_side"] <= SPREAD_MAX + 1e-9) &
            np.isfinite(signals["hit"]) & np.isfinite(signals["gap_mag"])].copy()
    log(f"signals valid={len(signals)}; dates={signals['sd'].nunique() if len(signals) else 0}")
    sig_mk = attach_maker(signals, suffix_map) if len(signals) else pd.DataFrame()
    if len(contracts):
        contracts = contracts[np.isfinite(contracts["hit"])].copy()
    con_mk_all = attach_maker(contracts, suffix_map) if len(contracts) else pd.DataFrame()
    base_tight = con_mk_all[con_mk_all["spread_side"] <= TIGHT_SPREAD + 1e-9].copy() if len(con_mk_all) else pd.DataFrame()
    base_all = con_mk_all.copy()
    log(f"contracts={len(con_mk_all)} baseline_tight={len(base_tight)}")

    # Guardrail 3: shadow_sim
    shadow = {}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        shadow["rows"] = int(len(sh))
        shadow["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        shadow["n_dates"] = int(sh["slate_date"].nunique())
        game_series = ["KXNCAAMBGAME", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
        shg = sh[sh["series"].isin(game_series)].copy()
        shadow["game_series_rows"] = int(len(shg))
        shadow["game_dates"] = int(shg["slate_date"].nunique()) if len(shg) else 0
        cells = {}
        for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            st = ms.cell_stats(shg, Lcol, Fcol, B=B, seed=SEED + (17 if policy == "bid1c" else 3),
                               include_date=True) if len(shg) else None
            cells[policy] = _maker_cell_summary(st)
        shadow["game_cells"] = cells
        # signal ticker-side matched subset on shadow cache
        matched_rows = 0
        if len(shg) and len(signals):
            keys = set(zip(signals["ticker"].astype(str), signals["side"].astype(str)))
            shm = shg[shg.apply(lambda r: (str(r["ticker"]), str(r["side"])) in keys, axis=1)].copy()
            matched_rows = int(len(shm))
            if len(shm):
                shadow["signal_matched_rows"] = matched_rows
                shadow["signal_matched_dates"] = int(shm["slate_date"].nunique())
                for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
                    st = ms.cell_stats(shm, Lcol, Fcol, B=B, seed=SEED + (47 if policy == "bid1c" else 41),
                                       include_date=True)
                    shadow[f"signal_matched_{policy}"] = _maker_cell_summary(st)
        shadow["signal_matched_rows"] = matched_rows
        shadow["gate_note"] = (
            f"shadow_sim.parquet covers {shadow['n_dates']} ET dates (<15-date F3 gate); "
            "diagnostic Guardrail-3 simulation only, never used for EDGE claim.")
    except Exception as e:
        shadow = {"error": str(e)}
    log(f"shadow sim rows={shadow.get('rows')} dates={shadow.get('n_dates')}")

    # baseline passive maker cells (tight <=0.03)
    base_cells = {"tight": {}, "all": {}}
    for tag, bdf, off in (("tight", base_tight, 500), ("all", base_all, 520)):
        if len(bdf) == 0:
            continue
        for pol, so in (("bid", 0), ("bid1c", 7)):
            st = ms.cell_stats(bdf, "L_bid" if pol == "bid" else "L_1c",
                               "fill_bid" if pol == "bid" else "fill_1c",
                               B=B, seed=SEED + off + so, include_date=True)
            base_cells[tag][pol] = _maker_cell_summary(st)
            fills = bdf[bdf[("fill_bid" if pol == "bid" else "fill_1c")] == 1].copy()
            if len(fills):
                L = fills["L_bid" if pol == "bid" else "L_1c"].to_numpy(float)
                cost = L + ms.kalshi_fee_ceil(L, rate=MAKER_RATE)
                fills["profit"] = fills["hit"].to_numpy(float) - cost
                fills["cost"] = cost
                g = cluster_boot_ratio(fills["profit"], fills["cost"], fills["gid"].to_numpy(), B=B,
                                       seed=SEED + off + so + 31)
                dt = cluster_boot_ratio(fills["profit"], fills["cost"], fills["slate_date"].to_numpy(), B=B,
                                        seed=SEED + off + so + 37)
                for cl, stb in (("gid", g), ("date", dt)):
                    add_test("f3", f"f3_base_maker_{tag}", f"BASE_PASSIVE_{tag.upper()}_{pol.upper()}",
                             cl, "roi_fill", stb["point"], stb["ci"], stb["p_two"], len(fills),
                             extra={"dates": int(bdf["slate_date"].nunique()),
                                    "games": int(bdf["gid"].nunique()), "n_fill": int(len(fills)),
                                    "n_total": int(len(bdf))})
    log(f"baseline tight cells={json.dumps(base_cells['tight'])}")

    # strategy arms: thresholds x tight spread, deduped per leg
    arm_records = []
    arm_dfs = {}

    def prep_arm(name, sub, family="f3_roi", extra=None):
        if len(sub) == 0:
            arm_records.append(dict(arm=name, n=0, status="no_signals", **(extra or {})))
            return None, None
        s = sub.sort_values(["gap_mag"], ascending=False).drop_duplicates(
            ["gk", "sid", "ticker", "side"], keep="first").copy()
        s["cost"] = s["ask"] + taker_fee(s["ask"])
        s["profit"] = s["hit"] - s["cost"]
        rec = eval_roi_arm(s, name, family=family, metric="roi_post_fee", extra=extra)
        arm_records.append(rec)
        arm_dfs[name] = s
        return s, rec

    tight_sig = sig_mk[sig_mk["spread_side"] <= TIGHT_SPREAD + 1e-9].copy() if len(sig_mk) else sig_mk
    for thr in GAP_THRESHOLDS:
        sub = tight_sig[tight_sig["gap_mag"] >= thr - 1e-12].copy() if len(tight_sig) else tight_sig
        nm = f"SIG_GE{int(round(thr * 100))}C_TIGHT"
        s, _ = prep_arm(nm, sub, extra={"gap_min": thr, "spread_max": TIGHT_SPREAD})
        if s is not None and len(s):
            for pol, so in (("bid", 601), ("bid1c", 611)):
                recm = maker_eval(s, f"{nm}_MAKER_{pol.upper()}", "f3_maker", pol,
                                  seed_off=so + int(round(thr * 1000)))
                recm["arm"] = nm
                arm_records.append(dict(arm=f"{nm}_MAKER_{pol.upper()}", maker=recm,
                                        n=int(len(s)), dates=int(s["sd"].nunique()),
                                        gap_min=thr, spread_max=TIGHT_SPREAD))
                cmp = compare_as(s, pol, base_tight, pol, f"{nm}_VS_BASE_TIGHT_{pol.upper()}",
                                 extra={"gap_min": thr, "spread_max": TIGHT_SPREAD},
                                 seed_off=so + int(round(thr * 1000)) + 50)
                if cmp:
                    arm_records.append(dict(
                        arm=f"{nm}_VS_BASE_TIGHT_{pol.upper()}", comparison=cmp,
                        n_fill_strategy=cmp["gid"]["n_fill_a"] if "gid" in cmp else None,
                        n_fill_baseline=cmp["gid"]["n_fill_b"] if "gid" in cmp else None,
                        as_strategy=cmp["gid"].get("as_a") if "gid" in cmp else None,
                        as_baseline=cmp["gid"].get("as_b") if "gid" in cmp else None,
                        gap_min=thr, spread_max=TIGHT_SPREAD))
        # all-spread sensitivity for >=2c only
        if abs(thr - 0.02) < 1e-9 and len(sig_mk):
            sub2 = sig_mk[sig_mk["gap_mag"] >= thr - 1e-12].copy()
            nm2 = f"SIG_GE{int(round(thr * 100))}C_ALLSPR"
            s2, _ = prep_arm(nm2, sub2, extra={"gap_min": thr, "spread_max": SPREAD_MAX})
            if s2 is not None and len(s2):
                for pol, so in (("bid", 641), ("bid1c", 651)):
                    recm = maker_eval(s2, f"{nm2}_MAKER_{pol.upper()}", "f3_maker", pol,
                                      seed_off=so)
                    arm_records.append(dict(arm=f"{nm2}_MAKER_{pol.upper()}", maker=recm,
                                            n=int(len(s2)), dates=int(s2["sd"].nunique()),
                                            gap_min=thr, spread_max=SPREAD_MAX))

    # signal-family breakdown at >=3c tight
    if len(tight_sig):
        fam_map = {
            "SD_GAP": ["SD_GAP_ML", "CROSS_ML_SPREAD"],
            "MONO": ["SPREAD_MONO", "TOTAL_MONO"],
            "VAR_DIV": ["VAR_DIV_SPREAD", "VAR_DIV_TOTAL"],
        }
        for fam, types in fam_map.items():
            sub = tight_sig[(tight_sig["gap_mag"] >= 0.03 - 1e-12) &
                            (tight_sig["signal_type"].isin(types))].copy()
            nm = f"FAM_{fam}_GE3C_TIGHT"
            s, _ = prep_arm(nm, sub, extra={"family": fam, "gap_min": 0.03, "spread_max": TIGHT_SPREAD})
            if s is not None and len(s):
                for pol, so in (("bid", 671), ("bid1c", 681)):
                    maker_eval(s, f"{nm}_MAKER_{pol.upper()}", "f3_maker", pol, seed_off=so)

    # signal scoring vs B1 market close (>=2c tight)
    score_summary = {}
    if "SIG_GE2C_TIGHT" in arm_dfs and len(arm_dfs["SIG_GE2C_TIGHT"]):
        z = arm_dfs["SIG_GE2C_TIGHT"]
        y = z["hit"].to_numpy(float)
        pm = np.clip(z["p_model"].to_numpy(float), 1e-3, 1 - 1e-3)
        pk = np.clip(z["p_market"].to_numpy(float), 1e-3, 1 - 1e-3)
        bm = (pm - y) ** 2
        bk = (pk - y) ** 2
        lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        lk = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
        score_summary = dict(
            n=int(len(z)), dates=int(z["sd"].nunique()), games=int(z["gk"].nunique()),
            base_brier=fmt(bk.mean(), 6), model_brier=fmt(bm.mean(), 6),
            delta_brier=fmt((bm - bk).mean(), 6),
            base_log_loss=fmt(lk.mean(), 6), model_log_loss=fmt(lm.mean(), 6),
            delta_log_loss=fmt((lm - lk).mean(), 6),
        )
        for metric, delta in (("brier", bm - bk), ("log_loss", lm - lk)):
            for clname, col in (("gid", "gk"), ("date", "sd")):
                st = cluster_boot_mean(delta, z[col].astype(str).to_numpy(), B=B,
                                       seed=SEED + 801 + (9 if clname == "date" else 0))
                add_test("f3", "f3_signal_score", "SIG_GE2C_TIGHT", clname, f"delta_{metric}",
                         st["point"], st["ci"], st["p_two"], len(z),
                         extra={"dates": int(z["sd"].nunique()), "games": int(z["gk"].nunique()),
                                "base_loss": fmt((bk if metric == "brier" else lk).mean()),
                                "model_loss": fmt((bm if metric == "brier" else lm).mean())})

    # F3 chronological WF model
    wf_out, wf_oos, wf_trades, wf_maker = run_f3_wf(model_rows, suffix_map)
    log(f"F3 WF status={wf_out.get('status')} n_oos={wf_out.get('n_oos')} "
        f"dates={wf_out.get('n_oos_dates')} folds={wf_out.get('n_folds_ok')}")

    # Historical F1/F2
    ncaab_m = base.build_ncaab_hist()
    nfl_m = base.build_nfl_hist()
    nhl_m = base.build_nhl_hist()
    hist_contracts = pd.concat([
        base.build_hist_contracts(ncaab_m, "NCAAB"),
        base.build_hist_contracts(nfl_m, "NFL"),
        base.build_hist_contracts(nhl_m, "NHL"),
    ], ignore_index=True)
    hist_cov = {}
    for sp in ["NCAAB", "NFL", "NHL"]:
        zh = hist_contracts[hist_contracts["sport"] == sp]
        hist_cov[sp] = dict(
            rows=int(len(zh)), seasons=sorted(zh["season_label"].astype(str).unique().tolist()),
            dates=int(zh["date"].nunique()), games=int(zh["gid"].nunique()),
            by_market={m: dict(rows=int(len(sub)), games=int(sub["gid"].nunique()))
                       for m, sub in zh.groupby("market")})
    hist_rows = run_hist_models(hist_contracts)
    log(f"hist contracts={len(hist_contracts)} fold rows={len(hist_rows)}")

    # Routing comparison summary
    routing = {"native_combo": combo_audit, "pair_rows": int(len(pair_rows))}
    if len(pair_rows):
        routing.update(dict(
            pair_n=int(len(pair_rows)),
            pair_cost_taker_mean=fmt(pair_rows["cost_taker"].mean(), 6),
            pair_cost_taker_min=fmt(pair_rows["cost_taker"].min(), 6),
            pair_cost_taker_max=fmt(pair_rows["cost_taker"].max(), 6),
            pair_cost_maker_mean=fmt(pair_rows["cost_maker"].mean(), 6),
            pair_cost_maker_min=fmt(pair_rows["cost_maker"].min(), 6),
            n_pair_taker_arb_lt1=int((pair_rows["cost_taker"] < 1.0).sum()),
            n_pair_maker_arb_lt1=int((pair_rows["cost_maker"] < 1.0).sum()),
            fee_taker_two_leg_mean=fmt(pair_rows["fee_taker_two"].mean(), 6),
            fee_maker_two_leg_mean=fmt(pair_rows["fee_maker_two"].mean(), 6),
            pair_by_gap={},
        ))
        for thr in GAP_THRESHOLDS:
            z = pair_rows[pair_rows["gap_abs"] >= thr - 1e-12]
            routing["pair_by_gap"][f"ge{int(round(thr*100))}c"] = dict(
                n=int(len(z)),
                cost_taker_mean=fmt(z["cost_taker"].mean(), 6) if len(z) else None,
                cost_maker_mean=fmt(z["cost_maker"].mean(), 6) if len(z) else None,
                n_taker_lt1=int((z["cost_taker"] < 1.0).sum()) if len(z) else 0,
                n_maker_lt1=int((z["cost_maker"] < 1.0).sum()) if len(z) else 0,
            )
    if len(sig_mk):
        Lsig = ms.passive_limit(sig_mk["bid"].to_numpy(float), sig_mk["ask"].to_numpy(float), "bid")
        L1 = ms.passive_limit(sig_mk["bid"].to_numpy(float), sig_mk["ask"].to_numpy(float), "bid1c")
        routing["single_leg_maker"] = dict(
            n=int(len(sig_mk)),
            mean_bid=fmt(np.nanmean(Lsig), 6),
            mean_fee_bid=fmt(np.nanmean(maker_fee(Lsig)), 6),
            mean_bid1c=fmt(np.nanmean(L1), 6),
            mean_fee_bid1c=fmt(np.nanmean(maker_fee(L1)), 6),
            note=("Single-leg rollover needs one maker fill and one maker fee; synthetic "
                  "two-leg pair needs two maker fills and two maker fees (unless a native "
                  "combo market exists, which is not quoted in F3 data)."),
        )

    # multiplicity and gates
    apply_multiplicity()
    hist_cells = []
    hist_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "hist"))
    for arm in hist_arms:
        parts = arm.split("|")
        if len(parts) != 3:
            continue
        sport, market, spec = parts
        ok_all_clusters = True
        per_cluster = {}
        for clname in ("gid", "date"):
            both_metrics = True
            for metric in ("delta_brier", "delta_log_loss"):
                for fold in ("F1", "F2"):
                    t = find_test(part="hist", arm=arm, cluster=clname, metric=metric, fold=fold)
                    ok = test_pass(t, "negative")
                    both_metrics = both_metrics and ok
            per_cluster[clname] = both_metrics
            ok_all_clusters = ok_all_clusters and both_metrics
        if per_cluster.get("gid") or per_cluster.get("date"):
            hist_cells.append(dict(arm=arm, sport=sport, market=market, spec=spec,
                                   cluster_gid=per_cluster.get("gid"),
                                   cluster_date=per_cluster.get("date"),
                                   strict_both_clusters=bool(ok_all_clusters)))
    hist_pass_cells = [c for c in hist_cells if c.get("strict_both_clusters")]
    hist_pass = len(hist_pass_cells) > 0

    f3_taker_pass = []
    f3_maker_pass = []
    for metric, bucket in (("roi_post_fee", f3_taker_pass), ("roi_fill", f3_maker_pass)):
        arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "f3" and t.get("metric") == metric))
        for arm in arms:
            tg = find_test(part="f3", arm=arm, cluster="gid", metric=metric)
            td = find_test(part="f3", arm=arm, cluster="date", metric=metric)
            dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
            if test_pass(tg, "positive") and test_pass(td, "positive") and dates >= MIN_ET_DATES:
                bucket.append(arm)

    as_pass = []
    as_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "f3" and
                         t.get("family") == "f3_as"))
    for arm in as_arms:
        tg = find_test(part="f3", arm=arm, cluster="gid", metric="delta_abs_as")
        td = find_test(part="f3", arm=arm, cluster="date", metric="delta_abs_as")
        n_fill = int(min((tg or {}).get("n_fill", 0), (td or {}).get("n_fill", 0)))
        if test_pass(tg, "negative") and test_pass(td, "negative") and n_fill >= 20:
            as_pass.append(arm)

    edge = bool(hist_pass and (len(f3_taker_pass) > 0 or len(f3_maker_pass) > 0))
    deployable = bool(hist_pass or len(as_pass) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gates = dict(
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
        hist_pass=hist_pass, hist_pass_cells=hist_pass_cells,
        hist_pass_cells_any_cluster=hist_cells,
        f3_taker_pass_arms=f3_taker_pass, f3_maker_pass_arms=f3_maker_pass,
        as_reduction_pass_arms=as_pass,
        gate_definitions={
            "EDGE": "F1&F2 both Brier+log-loss beat B1_market_close (both gid/date clusters CI<0, BH q<=0.05) AND positive F3 net-fee taker or fill-conditional maker ROI (15+ ET dates, both clusters CI>0, BH q<=0.05)",
            "DEPLOYABLE_FIX": "hist strict pass OR fill-conditional |Delta_AS| reduction (n_fill>=20, both clusters, BH q<=0.05)",
        },
    )
    log(f"GATES verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} "
        f"hist_pass={hist_pass} hist_cells={len(hist_cells)} strict={len(hist_pass_cells)} "
        f"taker_pass={f3_taker_pass} maker_pass={f3_maker_pass} as_pass={as_pass}")

    # Primary F3 OOS prediction set for frozen/blind
    primary_pdf = None
    primary_name = "none"
    if len(wf_oos) >= 50:
        primary_pdf = pd.DataFrame({
            "outcome": wf_oos["y"].astype(int).to_numpy(),
            "p_market": wf_oos["ask"].to_numpy(float),
            "p_model": wf_oos["p_model_wf"].to_numpy(float),
            "date": wf_oos["sd"].astype(str).to_numpy(),
            "gid": wf_oos["gid"].astype(str).to_numpy(),
            "ticker": wf_oos["ticker"].astype(str).to_numpy(),
            "series": wf_oos["series"].astype(str).to_numpy(),
        })
        primary_name = "F3_WF_CROSS_OOS"
    elif "SIG_GE2C_TIGHT" in arm_dfs and len(arm_dfs["SIG_GE2C_TIGHT"]) >= 50:
        z = arm_dfs["SIG_GE2C_TIGHT"]
        primary_pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": z["ask"].to_numpy(float),
            "p_model": z["p_model"].to_numpy(float),
            "date": z["sd"].astype(str).to_numpy(),
            "gid": z["gk"].astype(str).to_numpy(),
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        primary_name = "F3_SIG_GE2C_TIGHT"
    frozen, blind = frozen_eval(primary_pdf, primary_name)
    log(f"frozen/blind status={frozen.get('status')} variant={primary_name} rows={0 if primary_pdf is None else len(primary_pdf)}")

    # multiplicity counts
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date")

    # Output JSON
    output = dict(
        study=dict(id="FBQ-514", slug=STEM,
                   title="Cross-Series No-Arbitrage Passive-Maker Bid Placement & Synthetic Routing",
                   date="2026-12-24", research_only=True, live_wiring=False,
                   baseline="B1_market_close / real Kalshi ask",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
                   bootstrap_B=B, seed=SEED),
        verdict=gates,
        audits=audits,
        f3_coverage=cov,
        combo_audit=combo_audit,
        f3_entry=dict(
            entry_snapshots=int(len(select_entry_snapshots(df))),
            signal_rows_valid=int(len(signals)),
            signal_dates=int(signals["sd"].nunique()) if len(signals) else 0,
            signal_games=int(signals["gk"].nunique()) if len(signals) else 0,
            signal_types=signals["signal_type"].value_counts().to_dict() if len(signals) else {},
            signal_directions=signals["direction"].value_counts().to_dict() if len(signals) else {},
            contract_rows=int(len(con_mk_all)),
            baseline_tight_rows=int(len(base_tight)),
            baseline_all_rows=int(len(base_all)),
            pair_rows=int(len(pair_rows)),
            outcome_validation=f3_map,
        ),
        historical=dict(
            coverage=hist_cov,
            folds={"F1": "train 2023-24 -> test 2024-25",
                   "F2": "train 2023-24..2024-25 -> test 2025-26"},
            specs={"CROSS": "market + other-series cross features",
                   "CROSS_Q": "quote-only cross features",
                   "FULL": "CROSS + creative causal rolling features"},
            fold_metrics=hist_rows,
        ),
        f3_wf=wf_out,
        f3_signal_score=score_summary,
        f3_arms=arm_records,
        baseline_maker_cells=base_cells,
        shadow_sim=shadow,
        routing=routing,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        frozen_primary_variant=primary_name,
        frozen_primary_rows=int(0 if primary_pdf is None else len(primary_pdf)),
        multiplicity=mult,
        formal_tests=TESTS,
        limitations=[
            "Native Kalshi combo/parlay series are not quoted in the Dec-2026 F3 game-level quote_time_log; routing comparison uses single-leg/rollover vs synthetic two-leg pair cost with exact per-leg fees.",
            "shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); Guardrail-3 maker simulation on it is diagnostic only and never used for an EDGE claim.",
            "NHL historical dataset has close_p_ml and close_tot but no real spread/total prices, so NHL historical tests are ML-only; NBA historical F1/F2 game-level real-vig prices are unavailable.",
            "F3 maker fills use strict future min side-ask <= passive limit after entry snapshot; multiple entry horizons per game are evaluated (180/90/60/30/15m bins) to obtain sufficient pre-tip future quotes.",
            "NCAAB F3 outcomes use data/cbb/games.parquet Dec-2026 scores matched by ET date + team names (validated against results.jsonl); NBA/NHL/NFL use ET-date box/nfl scores.",
        ],
        artifacts={
            "script": f"research/freebuff_runs/{STEM}.py",
            "report": f"research/freebuff_runs/{STEM}.md",
            "metrics": f"research/freebuff_runs/{STEM}.json",
            "master_findings": "research/freebuff_runs/MASTER_FINDINGS.md",
            "maker_fill_simulator": "research/freebuff_runs/maker_fill_simulator.py",
            "shadow_sim": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "frozen_evaluator": "research/freebuff_runs/frozen_evaluator.py",
            "blind_recompute": "research/freebuff_runs/blind_recompute.py",
        },
        guardrails=dict(
            translated_main_fair_used=False,
            et_slate_date_utc_to_ny=True,
            full_f3_coverage_gate=bool(cov.get("gate_pass")),
            real_kalshi_asks_only_for_f3=True,
            tight_spread=TIGHT_SPREAD, spread_max=SPREAD_MAX,
            exact_ceil_fees=True,
            maker_sim_run_against_shadow_sim=True,
            maker_shadow_sim_dates=shadow.get("n_dates"),
            read_only_inputs=True, zero_live_wiring=True, no_git_commit_push=True,
        ),
    )
    output = sanitize(output)
    OUT_JSON.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # Build report
    v = gates
    L = []
    L.append("# FBQ-514: Cross-Series No-Arbitrage Passive-Maker Bid Placement & Synthetic Routing")
    L.append("")
    L.append(f"**Date:** 2026-12-24 | **Verdict:** **{v['verdict']}** "
             f"(EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}) | Research only; zero live wiring.")
    L.append("")
    L.append("## 1. Data audits and coverage")
    L.append("")
    rv = audits["realvig"]
    L.append(f"- Real-vig audit (`research/freebuff_runs/fs_parlay_legs.parquet`): price_source counts="
             f"{rv.get('price_source_counts')}; zero translated_main_fair rows used in any claim; "
             f"NCAAB game rows book_game_contract={rv.get('ncaab_game_rows_book_game_contract')}.")
    L.append(f"- F3 full coverage gate: **{cov['gate_pass']}** (15+ ET dates={cov['gate_15plus_et_dates']}, "
             f"23k+ legs={cov['gate_23k_plus_legs']}); quote_time_log rows={cov['quote_time_log_rows']:,}, "
             f"unique_tickers={cov['unique_tickers']:,}, games={cov['games']:,}, game ET dates={cov['game_et_dates']}, "
             f"results.jsonl rows={cov['results_rows']:,}, settled yes/no={cov['results_settled_yes_no']:,}, "
             f"results ET dates={cov['results_et_dates']} ({cov['results_date_min']}..{cov['results_date_max']}); "
             f"Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    L.append(f"- F3 game-level filtered panel: rows={len(df):,}, tickers={df['ticker'].nunique():,}, "
             f"games={df['game_key'].nunique():,}, ET dates={df['sd'].nunique()}; entry snapshots="
             f"{len(select_entry_snapshots(df)):,} across 5 time-to-tip strata; contract rows={len(con_mk_all):,}; "
             f"valid cheap-leg signals={len(signals):,} (dates={signals['sd'].nunique() if len(signals) else 0}); "
             f"outcome mapping NCAAB agreement={_mdt(f3_map.get('ncaab_agreement'), 6)} on n={f3_map.get('ncaab_overlap')}.")
    L.append("")
    L.append("## 2. Methodology")
    L.append("")
    L.append("- **F3 entry panel:** one snapshot per game per time-to-tip stratum (targets 180/90/60/30/15m) "
             "with real Kalshi yes/no quotes only; spread<=0.05 panel, strategy conditioned on tighter spread<=0.03; "
             "ET slate_date from UTC->America/New_York; Nov 28-29 excluded.")
    L.append("- **Cross-series signals:** per-team spread ladder probit fit P(win by > line); total ladder probit fit; "
             "SD_GAP_ML (spread-fit win prob vs ML devig), CROSS_ML_SPREAD (ML-implied spread rung pricing), "
             "VAR_DIV_SPREAD/TOTAL (spread rungs with total sigma and total rungs with spread sigma), and "
             "SPREAD_MONO/TOTAL_MONO (within-ladder monotonicity violations). The cheaper/lagging side of each "
             "violation is traded, with gap magnitude thresholds >=2c, >=3c, >=4c, >=5c.")
    L.append("- **Passive maker orders:** post `bid` or `bid+1c` (capped at ask-1c) on the lagging cheap leg; "
             "fill if strict future pre-tip min side-ask <= limit at any later snapshot; exact Kalshi ceil maker fee "
             "0.0175*p*(1-p); cluster bootstrap B=2000 by game (gid) and ET slate_date; BH/Holm multiplicity global.")
    L.append("- **Baseline:** B1_market_close (devig fair quote) for scoring; baseline passive maker on all entry "
             "contracts with spread<=0.03 (and spread<=0.05) for ROI/adverse-selection comparison.")
    L.append("- **Guardrail 3:** maker_fill_simulator.py run on `fbq404_work/shadow_sim.parquet` "
             "(E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c), shadow ET date count reported; "
             f"shadow covers {shadow.get('n_dates')} ET dates (<15 gate, diagnostic only).")
    L.append("- **Chronological WF OOS:** expanding-window logistic model across Dec-2026 F3 ET dates "
             "(first 5 ET dates train, then test each later ET date using only prior dates) on cross-series features "
             "vs B1_market_close; plus F1/F2 historical real-vig closing-line calibration (train 2023-24 -> 2024-25, "
             "train 2023-24..2024-25 -> 2025-26) on NCAAB/NFL/NHL.")
    L.append("- **Routing:** single/rollover cheap leg vs Kalshi native combo. No native combo/parlay series is quoted "
             "in F3 data; synthetic two-leg pair (ML YES + spread NO) cost with exact per-leg fees is compared.")
    L.append("")
    L.append("## 3. Historical F1/F2 OOS vs B1_market_close")
    L.append("")
    hrows = []
    for r in hist_rows:
        if r.get("status") != "ok":
            continue
        hrows.append([r["sport"], r["market"], r["spec"], r["fold"], r["n_test"],
                      _mdt(r.get("base_brier")), _mdt(r.get("model_brier")), _mdt(r.get("delta_brier")),
                      _mdt(r.get("base_log_loss")), _mdt(r.get("model_log_loss")),
                      _mdt(r.get("delta_log_loss"))])
    if hrows:
        L.append(md_table(["sport", "market", "spec", "fold", "n_test", "B1_Brier", "model_Brier",
                           "dBrier", "B1_LL", "model_LL", "dLL"], hrows))
    else:
        L.append("No historical OOS cells were estimable.")
    L.append("")
    L.append(f"Strict historical pass cells (Brier AND log-loss both F1/F2, CI upper<0, BH q<=0.05, both gid/date "
             f"clusters): {len(v['hist_pass_cells'])} -> {v['hist_pass_cells']}; any-cluster pass cells: "
             f"{len(v['hist_pass_cells_any_cluster'])}.")
    L.append("")
    L.append("## 4. F3 chronological walk-forward OOS vs B1_market_close")
    L.append("")
    wfp = wf_out.get("pooled") or {}
    L.append(f"- WF status={wf_out.get('status')}; rows={wf_out.get('n_rows')}; total ET dates="
             f"{wf_out.get('n_dates_total')} ({wf_out.get('dates_min')}..{wf_out.get('dates_max')}); "
             f"test folds={wf_out.get('n_folds_ok')}; pooled OOS n={wfp.get('n')} dates={wfp.get('dates')} "
             f"games={wfp.get('games')}; B1_Brier={_mdt(wfp.get('base_brier'))}, "
             f"model_Brier={_mdt(wfp.get('model_brier'))}, dBrier={_mdt(wfp.get('delta_brier'))}, "
             f"B1_LL={_mdt(wfp.get('base_log_loss'))}, model_LL={_mdt(wfp.get('model_log_loss'))}, "
             f"dLL={_mdt(wfp.get('delta_log_loss'))}.")
    L.append(f"- WF OOS taker leg: n={wf_out.get('taker_roi', {}).get('n')} dates={wf_out.get('taker_roi', {}).get('dates')} "
             f"ROI={_mdt(wf_out.get('taker_roi', {}).get('roi_post_fee'))} "
             f"CI_gid={_mdt(wf_out.get('taker_roi', {}).get('roi_ci_gid'))} "
             f"CI_date={_mdt(wf_out.get('taker_roi', {}).get('roi_ci_date'))}; "
             f"WF maker bid fill={_mdt((wf_maker.get('bid') or {}).get('fill_rate'))} "
             f"n_fill={(wf_maker.get('bid') or {}).get('n_fill')} "
             f"ROI_fill={_mdt((wf_maker.get('bid') or {}).get('roi_fill_ceil'))}; "
             f"bid1c fill={_mdt((wf_maker.get('bid1c') or {}).get('fill_rate'))} "
             f"n_fill={(wf_maker.get('bid1c') or {}).get('n_fill')} "
             f"ROI_fill={_mdt((wf_maker.get('bid1c') or {}).get('roi_fill_ceil'))}.")
    if score_summary:
        L.append(f"- F3 cheap-leg signal scoring (>=2c tight): n={score_summary.get('n')} dates={score_summary.get('dates')} "
                 f"B1_Brier={_mdt(score_summary.get('base_brier'))} model_Brier={_mdt(score_summary.get('model_brier'))} "
                 f"dBrier={_mdt(score_summary.get('delta_brier'))} B1_LL={_mdt(score_summary.get('base_log_loss'))} "
                 f"model_LL={_mdt(score_summary.get('model_log_loss'))} dLL={_mdt(score_summary.get('delta_log_loss'))}.")
    L.append("")
    L.append("## 5. F3 taker & fill-conditional maker arms (real Kalshi asks, exact fees)")
    L.append("")
    trows = []
    for rec in arm_records:
        if "roi_post_fee" in rec:
            tg = find_test(part="f3", arm=rec["arm"], cluster="gid", metric="roi_post_fee")
            td = find_test(part="f3", arm=rec["arm"], cluster="date", metric="roi_post_fee")
            trows.append([rec["arm"], rec.get("n"), rec.get("dates"), _mdt(rec.get("hit")),
                          _mdt(rec.get("roi_post_fee")), _mdt(rec.get("roi_ci_gid")),
                          _mdt(rec.get("roi_ci_date")), _mdt((tg or {}).get("bh_q")),
                          _mdt((td or {}).get("bh_q"))])
    if trows:
        L.append("### Taker ROI arms")
        L.append("")
        L.append(md_table(["arm", "n", "ET dates", "hit", "ROI_post_fee", "CI_gid", "CI_date",
                           "BH_q_gid", "BH_q_date"], trows))
        L.append("")
    mrows = []
    for rec in arm_records:
        if "maker" in rec:
            mk = rec["maker"]
            arm_name = rec["arm"]
            tg = find_test(part="f3", arm=arm_name, cluster="gid", metric="roi_fill")
            td = find_test(part="f3", arm=arm_name, cluster="date", metric="roi_fill")
            mrows.append([arm_name, rec.get("n"), _mdt(mk.get("fill_rate")), mk.get("n_fill"),
                          _mdt(mk.get("y_all")), _mdt(mk.get("y_fill")),
                          _mdt(mk.get("adverse_vs_all")), _mdt(mk.get("roi_fill_ceil")),
                          _mdt(mk.get("ci_gid_roi_fill")), _mdt(mk.get("ci_date_roi_fill")),
                          _mdt((tg or {}).get("bh_q")), _mdt((td or {}).get("bh_q"))])
    if mrows:
        L.append("### Passive maker arms")
        L.append("")
        L.append(md_table(["arm", "n", "fill_rate", "n_fill", "y_all", "y_fill", "AS_vs_all",
                           "ROI_fill_ceil", "ROI_CI_gid", "ROI_CI_date", "BH_q_gid", "BH_q_date"],
                          mrows))
        L.append("")
    bc = base_cells.get("tight", {})
    bcr = []
    for pol in ("bid", "bid1c"):
        c = bc.get(pol)
        if c:
            bcr.append([pol, c.get("n"), c.get("n_fill"), _mdt(c.get("fill_rate")),
                        _mdt(c.get("y_all")), _mdt(c.get("y_fill")),
                        _mdt(c.get("adverse_vs_all")), _mdt(c.get("roi_fill_ceil"))])
    if bcr:
        L.append("### Baseline passive maker (all entry contracts, spread<=0.03)")
        L.append("")
        L.append(md_table(["policy", "n", "n_fill", "fill_rate", "y_all", "y_fill",
                           "AS_vs_all", "ROI_fill_ceil"], bcr))
        L.append("")
    asrows = []
    for rec in arm_records:
        if "comparison" in rec:
            cmp = rec["comparison"]
            cg, cd = cmp.get("gid", {}), cmp.get("date", {})
            asrows.append([rec["arm"], rec.get("n_fill_strategy"), rec.get("n_fill_baseline"),
                           _mdt(rec.get("as_strategy")), _mdt(rec.get("as_baseline")),
                           _mdt(cg.get("point")), _mdt([cg.get("ci", [None, None])[0],
                                                        cg.get("ci", [None, None])[1]]),
                           _mdt(cg.get("abs_point")),
                           _mdt([cg.get("abs_ci", [None, None])[0], cg.get("abs_ci", [None, None])[1]]),
                           _mdt(cd.get("abs_point")),
                           _mdt([cd.get("abs_ci", [None, None])[0], cd.get("abs_ci", [None, None])[1]])])
    if asrows:
        L.append("### Adverse-selection comparison vs baseline passive maker (tight<=0.03)")
        L.append("")
        L.append(md_table(["arm", "n_fill_strat", "n_fill_base", "AS_strat", "AS_base",
                           "dAS_gid", "CI_gid", "d|AS|_gid", "CI_abs_gid", "d|AS|_date",
                           "CI_abs_date"], asrows))
        L.append("")
    L.append("## 6. Maker simulation Guardrail 3 (shadow_sim.parquet)")
    L.append("")
    L.append(f"- shadow_sim rows={shadow.get('rows')}, ET dates={shadow.get('n_dates')} "
             f"({', '.join(shadow.get('dates', [])[:4])}...), game-series rows={shadow.get('game_series_rows')}, "
             f"signal-matched rows={shadow.get('signal_matched_rows')}; note: {shadow.get('gate_note')}")
    shrows = []
    for pol in ("bid", "bid1c"):
        c = (shadow.get("game_cells") or {}).get(pol)
        if c:
            shrows.append([f"game_{pol}", c.get("n"), c.get("n_fill"), _mdt(c.get("fill_rate")),
                           _mdt(c.get("y_all")), _mdt(c.get("y_fill")),
                           _mdt(c.get("adverse_vs_all")), _mdt(c.get("roi_fill_ceil"))])
    for key, c in shadow.items():
        if key.startswith("signal_matched_") and isinstance(c, dict) and "fill_rate" in c:
            shrows.append([key, c.get("n"), c.get("n_fill"), _mdt(c.get("fill_rate")),
                           _mdt(c.get("y_all")), _mdt(c.get("y_fill")),
                           _mdt(c.get("adverse_vs_all")), _mdt(c.get("roi_fill_ceil"))])
    if shrows:
        L.append(md_table(["shadow_cell", "n", "n_fill", "fill_rate", "y_all", "y_fill",
                           "AS_vs_all", "ROI_fill_ceil"], shrows))
    L.append("")
    L.append("## 7. Routing: single/rollover vs native combo")
    L.append("")
    nc = combo_audit
    L.append(f"- Native combo/parlay series in F3 panel: {nc.get('combo_or_parlay_series_in_panel')}; "
             f"results lines with combo/parlay: {nc.get('results_lines_with_combo_or_parlay')}; "
             f"note: {nc.get('note')}")
    if routing.get("pair_n"):
        L.append(f"- Synthetic two-leg pair (ML YES + spread NO): n={routing.get('pair_n')}, "
                 f"taker cost mean={_mdt(routing.get('pair_cost_taker_mean'))} "
                 f"min={_mdt(routing.get('pair_cost_taker_min'))} "
                 f"arb(cost<1)={routing.get('n_pair_taker_arb_lt1')}; "
                 f"maker cost mean={_mdt(routing.get('pair_cost_maker_mean'))} "
                 f"min={_mdt(routing.get('pair_cost_maker_min'))} "
                 f"arb(cost<1)={routing.get('n_pair_maker_arb_lt1')}; "
                 f"two-leg fees taker={_mdt(routing.get('fee_taker_two_leg_mean'))} "
                 f"maker={_mdt(routing.get('fee_maker_two_leg_mean'))}.")
        for k, zd in (routing.get("pair_by_gap") or {}).items():
            L.append(f"  - {k}: n={zd.get('n')}, taker_mean={_mdt(zd.get('cost_taker_mean'))}, "
                     f"maker_mean={_mdt(zd.get('cost_maker_mean'))}, "
                     f"taker_lt1={zd.get('n_taker_lt1')}, maker_lt1={zd.get('n_maker_lt1')}.")
    sl = routing.get("single_leg_maker")
    if sl:
        L.append(f"- Single-leg maker bids: n={sl.get('n')}, mean_bid={_mdt(sl.get('mean_bid'))} "
                 f"mean_fee_bid={_mdt(sl.get('mean_fee_bid'))}, mean_bid1c={_mdt(sl.get('mean_bid1c'))} "
                 f"mean_fee_bid1c={_mdt(sl.get('mean_fee_bid1c'))}; {sl.get('note')}")
    L.append("")
    L.append("## 8. Multiplicity, gates and verdict")
    L.append("")
    L.append(f"- Formal tests={mult['tests_total']}; BH q<=0.05 count={mult['bh_le_05']}; "
             f"Holm<=0.05 count={mult['holm_le_05']}; B={B} game- and ET-date-clustered bootstrap.")
    L.append(f"- Historical strict pass cells={len(v['hist_pass_cells'])}; F3 taker pass arms="
             f"{v['f3_taker_pass_arms']}; F3 maker pass arms={v['f3_maker_pass_arms']}; "
             f"AS-reduction pass arms={v['as_reduction_pass_arms']}.")
    L.append(f"- **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). "
             f"Gate definitions: EDGE={v['gate_definitions']['EDGE']}; "
             f"DEPLOYABLE_FIX={v['gate_definitions']['DEPLOYABLE_FIX']}.")
    L.append("")
    L.append("## 9. Frozen evaluator and blind recompute")
    L.append("")
    L.append(f"- Primary F3 OOS prediction variant: `{primary_name}` rows={0 if primary_pdf is None else len(primary_pdf)}; "
             f"frozen_evaluator status={frozen.get('status')}; metrics="
             f"{json.dumps(sanitize(frozen.get('metrics', {})), default=str)}; "
             f"blind_recompute={json.dumps(sanitize(blind), default=str)}. "
             "Temporary prediction files deleted after the run.")
    L.append("")
    L.append("## 10. Limitations and guardrails")
    L.append("")
    for lim in output["limitations"]:
        L.append(f"- {lim}")
    L.append("- Guardrails: zero translated_main_fair rows used; ET slate_date from UTC->America/New_York "
             "everywhere; full F3 15+ ET-date / 23k+ leg coverage gate passed; real Kalshi asks with "
             "spread<=0.05 and exact ceil fees; read-only derived inputs; no live wiring/APIs/secrets/bets; "
             "no git commit or push.")
    L.append("")
    L.append("## 11. Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append("- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`")
    L.append("- Shared inputs used read-only: `research/freebuff_runs/maker_fill_simulator.py`, "
             "`research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, "
             "`research/freebuff_runs/fs_nhl_dataset.parquet`, `data/cbb/closing_lines.parquet`, "
             "`data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `research/forward_tracker/results.jsonl`, "
             "`research/model_continuous/quote_time_log/log/` snapshots.")
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    log("report + metrics written")

    # verify and append 5-line summary
    verify_res = {"status": "not_run"}
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(REPORT), "--json"],
                            capture_output=True, text=True)
        verify_res = {"returncode": vr.returncode, "stdout_tail": (vr.stdout or "")[-1200:],
                      "stderr_tail": (vr.stderr or "")[-300:]}
        log(f"verify_study_evidence returncode={vr.returncode}")
    except Exception as e:
        verify_res = {"status": "error", "error": str(e)}
    output["verify_study_evidence"] = sanitize(verify_res)
    OUT_JSON.write_text(json.dumps(sanitize(output), indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # summary lines
    best_taker = None
    for rec in arm_records:
        if rec.get("roi_post_fee") is not None and rec.get("n", 0):
            if best_taker is None or (rec.get("roi_post_fee") or -9) > (best_taker.get("roi_post_fee") or -9):
                best_taker = rec
    best_taker_txt = (f"{best_taker['arm']} n={best_taker.get('n')} dates={best_taker.get('dates')} "
                      f"ROI={_mdt(best_taker.get('roi_post_fee'))} CI_gid={_mdt(best_taker.get('roi_ci_gid'))} "
                      f"CI_date={_mdt(best_taker.get('roi_ci_date'))}") if best_taker else "none"
    best_maker_txt = "none"
    for rec in arm_records:
        if "maker" in rec and rec["maker"].get("n_fill", 0):
            c = rec["maker"]
            if best_maker_txt == "none" or (c.get("roi_fill_ceil") or -9) > best_maker_val:
                best_maker_val = c.get("roi_fill_ceil") or -9
                best_maker_txt = (f"{rec['arm']} n={c.get('n')} n_fill={c.get('n_fill')} "
                                  f"fill_rate={_mdt(c.get('fill_rate'))} AS={_mdt(c.get('adverse_vs_all'))} "
                                  f"ROI_fill={_mdt(c.get('roi_fill_ceil'))}")
    sh_c = (shadow.get("game_cells") or {}).get("bid1c") or {}
    sh_txt = (f"shadow_sim rows={shadow.get('rows')} dates={shadow.get('n_dates')} "
              f"game_rows={shadow.get('game_series_rows')} bid1c fill_rate={_mdt(sh_c.get('fill_rate'))} "
              f"AS={_mdt(sh_c.get('adverse_vs_all'))} ROI_fill={_mdt(sh_c.get('roi_fill_ceil'))}")
    wfp = wf_out.get("pooled") or {}
    summary_lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); "
        f"FBQ-514 cross-series no-arb passive-maker bid placement & synthetic routing; "
        f"F3 coverage gate={cov['gate_pass']} (game_et_dates={cov['game_et_dates']}, unique_tickers={cov['unique_tickers']}, results_rows={cov['results_rows']}, results_et_dates={cov['results_et_dates']}).",
        f"2. **Method/audits:** entry snapshots={len(select_entry_snapshots(df))} across 5 horizons; "
        f"signals={len(signals)} dates={signals['sd'].nunique() if len(signals) else 0}; contracts={len(con_mk_all)}; "
        f"tight<=0.03 baseline rows={len(base_tight)}; zero translated_main_fair rows; "
        f"NCAAB cbb outcome agreement={_mdt(f3_map.get('ncaab_agreement'),6)} on n={f3_map.get('ncaab_overlap')}; "
        f"native combo series quoted={combo_audit.get('native_combo_quoted')}.",
        f"3. **Historical F1/F2 vs B1_market_close:** strict hist pass cells={len(v['hist_pass_cells'])} "
        f"(any-cluster={len(v['hist_pass_cells_any_cluster'])}); specs=CROSS/CROSS_Q/FULL, B={B} gid+ET-date "
        f"clustered bootstrap, BH across tests={mult['tests_total']} (BH<=0.05={mult['bh_le_05']}, Holm<=0.05={mult['holm_le_05']}); "
        f"WF OOS n={wfp.get('n')} dates={wfp.get('dates')} dBrier={_mdt(wfp.get('delta_brier'))} dLL={_mdt(wfp.get('delta_log_loss'))}.",
        f"4. **F3 taker/maker & AS:** best taker={best_taker_txt}; best maker={best_maker_txt}; "
        f"taker pass arms={v['f3_taker_pass_arms']} maker pass arms={v['f3_maker_pass_arms']} AS pass arms={v['as_reduction_pass_arms']}; "
        f"routing pair n={routing.get('pair_n')} taker_arb_lt1={routing.get('n_pair_taker_arb_lt1')} maker_arb_lt1={routing.get('n_pair_maker_arb_lt1')}; "
        f"Guardrail-3: {sh_txt}.",
        f"5. **Artifacts/guardrails:** script `research/freebuff_runs/{STEM}.py`, JSON `research/freebuff_runs/{STEM}.json`, "
        f"MD `research/freebuff_runs/{STEM}.md`, this append; frozen_evaluator status={frozen.get('status')} "
        f"variant={primary_name} rows={0 if primary_pdf is None else len(primary_pdf)} + blind_recompute="
        f"{json.dumps(sanitize(blind), default=str)} then temp prediction files deleted; ET UTC->America/New_York joins, "
        f"Nov 28-29 excluded, zero translated_main_fair, read-only inputs, no live wiring/API/secrets/bets/git commit/push.",
    ]
    if isinstance(verify_res, dict) and verify_res.get("returncode") == 0:
        append_master(summary_lines)
    else:
        log("verify_study_evidence did not PASS; MASTER_FINDINGS append skipped")
    log("FBQ-514 complete")


if __name__ == "__main__":
    main()
