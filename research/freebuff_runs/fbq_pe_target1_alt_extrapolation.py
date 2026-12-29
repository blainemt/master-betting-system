#!/usr/bin/env python3
"""Target 1: Alt-line extrapolation shortcuts of sportsbooks and Kalshi.

Reverse-engineers which parametric distributions (Normal, Poisson, NegBin, LogNormal)
best describe alt-rung implied probability curves, fitting only near-main rungs and
measuring tail residuals at 85-95%+ rungs, plus empirical tail calibration against
box-score outcomes and Kalshi settled results.

Research only. Read-only inputs. No DB opens, no bets, no APIs.
"""
from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize

from fbq_pe_common import (
    ET, INPUTS, RESULTS_JSONL, FR, american_to_prob, devig_pair, dump_json,
    et_date_from_utc, norm_player, sanitize, summary_table,
)

warnings.filterwarnings("ignore")
T0 = time.time()
STEM = "fbq_pe_target1_alt_extrapolation"
OUT_JSON = FR / f"{STEM}.json"
OUT_MD = FR / f"{STEM}.md"
SEED = 20261228
np.random.seed(SEED)


def log(msg):
    print(f"[T1 {time.time()-T0:6.1f}s] {msg}", flush=True)


def fam_predict(fam, p, params):
    p = np.asarray(p, dtype=float)
    if fam == "normal":
        mu, sd = params
        return 1.0 - stats.norm.cdf((p - mu) / sd)
    if fam == "poisson":
        lam = params[0]
        k = np.floor(p)  # over at half-line p: Y >= floor(p)+1 -> sf(floor(p))
        return stats.poisson.sf(k, lam)
    if fam == "negbin":
        mu, alpha = params
        # mean mu, var = mu + alpha*mu^2 -> size n = 1/alpha, prob = n/(n+mu)
        n = 1.0 / max(alpha, 1e-4)
        prob = n / (n + mu)
        k = np.floor(p)
        return stats.nbinom.sf(k, n, prob)
    if fam == "lognormal":
        mu, sd = params
        return 1.0 - stats.norm.cdf((np.log(np.clip(p, 1e-3, None)) - mu) / sd)
    raise ValueError(fam)


def fit_family(fam, pts, qs):
    """Fast closed-form/grid fit on near-main rungs (SSE in probability)."""
    pts = np.asarray(pts, float)
    qs = np.asarray(qs, float)
    if len(pts) < 2:
        return None
    z = stats.norm.ppf(np.clip(qs, 0.02, 0.98))
    # interpolate p at q=0.5 if bracketed
    order = np.argsort(pts)
    ps, qord = pts[order], qs[order]
    p50 = None
    try:
        if qord.min() <= 0.5 <= qord.max() and qord.max() > qord.min():
            p50 = float(np.interp(0.5, qord, ps))
    except Exception:
        p50 = None
    if p50 is None:
        p50 = float(np.median(pts))

    if fam == "normal":
        if len(np.unique(pts)) >= 2:
            b, a = np.polyfit(pts, z, 1)
            if b > 1e-4:
                sd = 1.0 / b
                mu = -a / b
                if np.isfinite(mu) and np.isfinite(sd) and 0.05 < sd < 200 and abs(mu) < 500:
                    return (float(mu), float(sd))
        return (p50, max(1.0, float(np.std(pts)) * 1.5))
    if fam == "lognormal":
        lp = np.log(np.clip(pts, 0.05, None))
        if len(np.unique(lp)) >= 2:
            b, a = np.polyfit(lp, z, 1)
            if b > 1e-4:
                sd = 1.0 / b
                mu = -a / b
                if np.isfinite(mu) and np.isfinite(sd) and 0.02 < sd < 8:
                    return (float(mu), float(sd))
        return (math.log(max(p50, 0.1)), 0.5)
    if fam == "poisson":
        mu0 = max(0.3, p50 + 0.5)
        best = None
        for fac in (0.65, 0.8, 0.9, 1.0, 1.1, 1.25, 1.42):
            lam = mu0 * fac
            if lam < 0.05 or lam > 200:
                continue
            pred = np.clip(fam_predict("poisson", pts, (lam,)), 1e-6, 1 - 1e-6)
            sse = float(np.mean((pred - qs) ** 2))
            if best is None or sse < best[0]:
                best = (sse, lam)
        if best is None:
            return None
        return (float(best[1]),)
    if fam == "negbin":
        # use normal scale estimate for dispersion
        if len(np.unique(pts)) >= 2:
            b, _ = np.polyfit(pts, z, 1)
            sd_est = 1.0 / b if b > 1e-4 else max(1.0, float(np.std(pts)))
        else:
            sd_est = max(1.0, float(np.std(pts)))
        mu0 = max(0.3, p50 + 0.5)
        alpha0 = float(np.clip((sd_est ** 2 - mu0) / max(mu0 ** 2, 1e-6), 0.02, 2.0))
        best = None
        for mf in (0.92, 1.0, 1.08):
            for af in (0.6, 1.0, 1.6):
                mu = mu0 * mf; alpha = float(np.clip(alpha0 * af, 0.01, 3.0))
                if mu < 0.05 or mu > 300:
                    continue
                pred = np.clip(fam_predict("negbin", pts, (mu, alpha)), 1e-6, 1 - 1e-6)
                sse = float(np.mean((pred - qs) ** 2))
                if best is None or sse < best[0]:
                    best = (sse, mu, alpha)
        if best is None:
            return None
        return (float(best[1]), float(best[2]))
    raise ValueError(fam)


FAMS = ["normal", "poisson", "negbin", "lognormal"]
TAIL_BUCKETS = [(0.85, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 1.0001)]


def analyze_groups(df, group_cols, source_name, book_col="bookmaker"):
    """df has columns: group cols, point, q_over (de-vigged over prob)."""
    n_groups = 0
    n_fit = {f: 0 for f in FAMS}
    tail_rows = []  # per family residual on tail rungs
    group_best = {f: 0 for f in FAMS}
    center_rows = []
    tail_detail = []
    for key, g in df.groupby(group_cols, observed=True):
        if len(g) < 3:
            continue
        q = g["q_over"].to_numpy(float)
        p = g["point"].to_numpy(float)
        ok = np.isfinite(q) & np.isfinite(p) & (q > 0.01) & (q < 0.99)
        q, p = q[ok], p[ok]
        if len(q) < 3:
            continue
        n_groups += 1
        center = (q >= 0.20) & (q <= 0.80)
        tail = (q >= 0.85) | (q <= 0.15)
        if center.sum() < 2 or tail.sum() < 1:
            continue
        n_fit_all = 0
        errs = {}
        for fam in FAMS:
            params = fit_family(fam, p[center], q[center])
            if params is None:
                continue
            n_fit[fam] += 1
            n_fit_all += 1
            pred_center = np.clip(fam_predict(fam, p[center], params), 1e-6, 1 - 1e-6)
            # tail side probability
            pred_all = np.clip(fam_predict(fam, p, params), 1e-6, 1 - 1e-6)
            # for tail rows side adjust
            for pi, qi, qi_pred in zip(p[tail], q[tail], pred_all[tail]):
                if qi >= 0.85:
                    t_book, t_pred = qi, qi_pred
                else:
                    t_book, t_pred = 1.0 - qi, 1.0 - qi_pred
                resid = t_book - t_pred
                errs.setdefault(fam, []).append(abs(resid))
                tail_rows.append({
                    "source": source_name, "market": g["market"].iloc[0] if "market" in g else "",
                    "book": g[book_col].iloc[0] if book_col in g.columns else "",
                    "family": fam, "bucket": bucket_of(t_book), "t_book": t_book,
                    "t_pred": t_pred, "resid": resid, "abs_resid": abs(resid),
                })
            center_rows.append({
                "source": source_name, "market": g["market"].iloc[0] if "market" in g else "",
                "book": g[book_col].iloc[0] if book_col in g.columns else "",
                "family": fam, "center_mae": float(np.mean(np.abs(pred_center - q[center]))),
                "n_tail": int(tail.sum()),
            })
        if errs:
            best = min(errs, key=lambda f: np.mean(errs[f]))
            group_best[best] += 1
    return {
        "n_groups": n_groups, "n_fit": n_fit, "group_best": group_best,
        "tail_rows": pd.DataFrame(tail_rows), "center_rows": pd.DataFrame(center_rows),
    }


def bucket_of(t):
    for lo, hi in TAIL_BUCKETS:
        if lo <= t < hi:
            return f"{int(lo*100)}-{int(min(hi,1.0)*100)}"
    return "other"


def main():
    log("loading sharp_event_odds close rows")
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team",
            "away_team", "bookmaker", "market", "outcome", "player", "point", "price"]
    df = pd.read_parquet(INPUTS / "sharp_event_odds.parquet", columns=cols)
    df = df[(df["kind"] == "close")].copy()
    df["snapshot_ts"] = df["snapshot_ts"].astype(str)
    df = df[df["snapshot_ts"] >= "2026-12-01"].copy()
    log(f"close rows: {len(df)}")

    # ---------- 1A: game alternate totals (both sides present) ----------
    tot = df[df["market"] == "alternate_totals"].copy()
    tot["is_over"] = tot["outcome"].astype(str).str.lower().eq("over")
    piv = tot.pivot_table(index=["sport", "bookmaker", "event_id", "point"],
                          columns="is_over", values="price", aggfunc="mean").reset_index()
    piv = piv.rename(columns={True: "price_over", False: "price_under"})
    piv = piv.dropna(subset=["price_over", "price_under"])
    piv = piv[(piv["price_over"].abs() > 1.01) & (piv["price_under"].abs() > 1.01)]
    piv["p_over_raw"] = american_to_prob(piv["price_over"])
    piv["p_under_raw"] = american_to_prob(piv["price_under"])
    piv["q_over"] = devig_pair(piv["p_over_raw"], piv["p_under_raw"])
    piv["q_over"] = np.where(np.isfinite(piv["q_over"]), piv["q_over"], np.nan)
    piv = piv[piv["q_over"].between(0.01, 0.99)]
    piv["market"] = "game_total"
    log(f"game total alt rungs: {len(piv)} groups={piv.groupby(['sport','bookmaker','event_id']).ngroups}")
    res_tot = analyze_groups(piv, ["sport", "bookmaker", "event_id"], "sportsbook_gameline")
    log("game total analysis done: " + str(res_tot["group_best"]))

    # ---------- 1B: player alt props (Over-only alternate quotes; de-vig via main-line overround) ----------
    p = df[df["market"].str.startswith("player_", na=False)].copy()
    p["is_alt"] = p["market"].str.endswith("_alternate")
    p["base_market"] = p["market"].str.replace("_alternate", "", regex=False)
    # main line over/under pair
    main_rows = p[~p["is_alt"]].copy()
    over = main_rows[main_rows["outcome"].astype(str).str.lower() == "over"]
    under = main_rows[main_rows["outcome"].astype(str).str.lower() == "under"]
    mm = over.merge(under, on=["sport", "bookmaker", "event_id", "player", "base_market", "point"],
                    suffixes=("_o", "_u"))
    if len(mm):
        mm["p_o_raw"] = american_to_prob(mm["price_o"])
        mm["p_u_raw"] = american_to_prob(mm["price_u"])
        mm["vig"] = np.clip(mm["p_o_raw"] + mm["p_u_raw"] - 1.0, 0.0, 0.25)
        mm["q_main"] = mm["p_o_raw"] / (mm["p_o_raw"] + mm["p_u_raw"])
    else:
        mm = pd.DataFrame()
    log(f"player main pairs: {len(mm)} alt rows: {int(p['is_alt'].sum())}")
    alt = p[p["is_alt"]].copy()
    alt = alt[alt["outcome"].astype(str).str.lower() == "over"]
    alt["p_over_raw"] = american_to_prob(alt["price"])
    # merge vig from main pair per group; use mean vig if multiple main lines
    if len(mm):
        vig_map = (mm.groupby(["sport", "bookmaker", "event_id", "player", "base_market"], observed=True)
                   .agg(vig=("vig", "mean"), main_point=("point", "mean")).reset_index())
        alt = alt.merge(vig_map, on=["sport", "bookmaker", "event_id", "player", "base_market"], how="left")
    else:
        alt["vig"] = np.nan
        alt["main_point"] = np.nan
    alt["vig"] = alt["vig"].fillna(0.04).clip(0.0, 0.20)
    alt["q_over"] = np.clip(alt["p_over_raw"] / (1.0 + alt["vig"]), 0.001, 0.999)
    alt["market"] = alt["base_market"]
    alt = alt[alt["p_over_raw"].between(0.005, 0.995) & alt["point"].notna() & (alt["point"] > 0)]
    log(f"player alt over rungs usable: {len(alt)} groups="
        f"{alt.groupby(['sport','bookmaker','event_id','player','base_market'], observed=True).ngroups}")
    res_props = analyze_groups(alt, ["sport", "bookmaker", "event_id", "player", "base_market"], "sportsbook_player")

    # ---------- 1C: Kalshi props alt curves + empirical results ----------
    log("loading Kalshi pregame snapshots for props")
    kcols = ["snapshot_id", "sport", "series", "ticker", "game_start_utc", "minutes_to_tip",
             "pregame", "side", "bid", "ask"]
    k = pd.read_parquet(INPUTS / "kalshi_pregame_snapshots.parquet", columns=kcols)
    prop_series = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
    k = k[k["series"].isin(prop_series) & k["side"].astype(str).str.lower().eq("yes")].copy()
    k["snapshot_id"] = k["snapshot_id"].astype(str)
    k["bid"] = pd.to_numeric(k["bid"], errors="coerce")
    k["ask"] = pd.to_numeric(k["ask"], errors="coerce")
    k["mtt"] = pd.to_numeric(k["minutes_to_tip"], errors="coerce")
    k = k[(k["pregame"].fillna(False).astype(bool)) & (k["mtt"] > 0) &
          (k["bid"] > 0) & (k["ask"] < 1) & (k["ask"] > k["bid"]) &
          ((k["ask"] - k["bid"]) <= 0.10)].copy()
    k["mid"] = (k["bid"] + k["ask"]) / 2.0
    k = k.sort_values("snapshot_id").groupby("ticker", observed=True).tail(1).copy()
    # parse line from suffix (Kalshi count-prop ticker suffix n -> line n-0.5)
    suf = k["ticker"].str.rsplit("-", n=1).str[-1]
    k["line_n"] = pd.to_numeric(suf, errors="coerce")
    k = k[k["line_n"].notna() & (k["line_n"] >= 1)].copy()
    k["point"] = k["line_n"] - 0.5
    k["base_ticker"] = k["ticker"].str.rsplit("-", n=1).str[0]
    k["game_key"] = k["ticker"].str.split("-").str[1]
    k["et_date"] = et_date_from_utc(k["game_start_utc"])
    k = k[~k["et_date"].isin(["2026-11-28", "2026-11-29"]) & (k["et_date"] <= "2026-12-26")]
    # results
    res_map = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker")
            if t and r.get("result") in ("yes", "no"):
                res_map[t] = 1.0 if r["result"] == "yes" else 0.0
    k["y"] = k["ticker"].map(res_map)
    log(f"Kalshi prop final pregame quotes: {len(k)} tickers={k['ticker'].nunique()} "
        f"with result={k['y'].notna().sum()} dates={k['et_date'].nunique()}")
    k["q_over"] = k["mid"]
    k["bookmaker"] = "kalshi_mid"
    k["market"] = k["series"]
    res_kalshi = analyze_groups(k, ["series", "base_ticker"], "kalshi_props", book_col="bookmaker")

    # empirical tail calibration: Kalshi props
    kk = k[k["y"].notna()].copy()
    kk["tail_prob"] = np.maximum(kk["mid"], 1 - kk["mid"])
    kk["tail_hit"] = np.where(kk["mid"] >= 0.5, kk["y"], 1 - kk["y"])
    kk["side"] = np.where(kk["mid"] >= 0.85, "yes_floor", np.where(kk["mid"] <= 0.15, "no_ceiling", "mid"))
    kalshi_cal = []
    for side in ["yes_floor", "no_ceiling", "mid"]:
        sub = kk[kk["side"] == side]
        if len(sub) == 0:
            continue
        for lo, hi in [(0.0, 0.5), (0.5, 0.80), (0.80, 0.85)] + TAIL_BUCKETS:
            if side == "mid" and (lo >= 0.8):
                continue
            if side != "mid" and hi <= 0.80:
                continue
            s = sub[(sub["tail_prob"] >= lo) & (sub["tail_prob"] < hi)]
            if len(s) < 20:
                continue
            kalshi_cal.append({
                "side": side, "bucket": f"{int(lo*100)}-{int(min(hi,1)*100)}",
                "n": int(len(s)), "mean_book_prob": float(s["tail_prob"].mean()),
                "emp_hit_rate": float(s["tail_hit"].mean()),
                "tail_residual_emp_minus_book": float(s["tail_hit"].mean() - s["tail_prob"].mean()),
                "n_dates": int(s["et_date"].nunique()),
            })
    kalshi_cal = pd.DataFrame(kalshi_cal)

    # ---------- 1D: empirical check of sportsbook NBA/NHL player alt tails via box scores ----------
    log("empirical sportsbook player alt tail check")
    bb = pd.concat([
        pd.read_parquet(INPUTS / "nba_box_player_games.parquet")[["date", "player", "pts", "reb", "ast", "tpm"]]
        .assign(sport="nba"),
        pd.read_parquet(INPUTS / "nhl_box_player_games.parquet")[["date", "player", "pts", "sog"]]
        .assign(sport="nhl"),
    ], ignore_index=True)
    bb["pnorm"] = bb["player"].map(norm_player)
    # For NHL map SOG vs points: player_points is goals+assists = pts; player_shots_on_goal = sog
    alt["et_date"] = et_date_from_utc(alt["commence_time"])
    alt["pnorm"] = alt["player"].map(norm_player)
    # map stat column by market
    def stat_col(row):
        m = row["base_market"]
        if row["sport"] == "nba":
            return {"player_points": "pts", "player_rebounds": "reb",
                    "player_assists": "ast", "player_threes": "tpm"}.get(m)
        if row["sport"] == "nhl":
            return {"player_points": "pts", "player_shots_on_goal": "sog"}.get(m)
        return None
    alt["stat_col"] = alt.apply(stat_col, axis=1)
    alt = alt[alt["stat_col"].notna()].copy()
    # create long box keyed by sport/date/pnorm/stat
    box_long = []
    for col in ["pts", "reb", "ast", "tpm", "sog"]:
        if col in bb.columns:
            t = bb[["sport", "date", "pnorm", col]].dropna(subset=[col]).copy()
            t = t.rename(columns={col: "stat_val"})
            t["stat_col"] = col
            box_long.append(t)
    box_long = pd.concat(box_long, ignore_index=True).drop_duplicates(["sport", "date", "pnorm", "stat_col"])
    mm2 = alt.merge(box_long, left_on=["sport", "et_date", "pnorm", "stat_col"],
                    right_on=["sport", "date", "pnorm", "stat_col"], how="inner")
    mm2["over_hit"] = (mm2["stat_val"] >= mm2["point"] + 0.5).astype(float)
    # aggregate across books to median q per event/player/market/point
    agg = (mm2.groupby(["sport", "event_id", "player", "base_market", "point"], observed=True)
           .agg(q_book=("q_over", "median"), q_min=("q_over", "min"), q_max=("q_over", "max"),
                n_books=("q_over", "size"), over_hit=("over_hit", "first"))
           .reset_index())
    cmap = alt.drop_duplicates(["sport", "event_id"])[["sport", "event_id", "commence_time"]]
    agg = agg.merge(cmap, on=["sport", "event_id"], how="left")
    agg["et_date"] = pd.to_datetime(agg["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    book_cal = []
    for side in ["over_floor", "under_ceiling", "mid"]:
        if side == "over_floor":
            s0 = agg[agg["q_book"] >= 0.80].copy()
            s0["tail_prob"] = s0["q_book"]; s0["tail_hit"] = s0["over_hit"]
        elif side == "under_ceiling":
            s0 = agg[agg["q_book"] <= 0.20].copy()
            s0["tail_prob"] = 1 - s0["q_book"]; s0["tail_hit"] = 1 - s0["over_hit"]
        else:
            s0 = agg[(agg["q_book"] > 0.20) & (agg["q_book"] < 0.80)].copy()
            s0["tail_prob"] = s0["q_book"]; s0["tail_hit"] = s0["over_hit"]
        for lo, hi in ([(0.5, 0.80)] if side == "mid" else []) + ([(0.80, 0.85)] + TAIL_BUCKETS if side != "mid" else []):
            s = s0[(s0["tail_prob"] >= lo) & (s0["tail_prob"] < hi)]
            if len(s) < 20:
                continue
            book_cal.append({
                "side": side, "bucket": f"{int(lo*100)}-{int(min(hi,1)*100)}",
                "n": int(len(s)), "mean_book_prob": float(s["tail_prob"].mean()),
                "emp_hit_rate": float(s["tail_hit"].mean()),
                "tail_residual_emp_minus_book": float(s["tail_hit"].mean() - s["tail_prob"].mean()),
                "n_dates": int(s["et_date"].nunique()),
            })
    book_cal = pd.DataFrame(book_cal)

    # ---------- summaries ----------
    def tail_summary(res, source):
        tr = res["tail_rows"]
        if len(tr) == 0:
            return []
        out = []
        for fam in FAMS:
            sub = tr[tr["family"] == fam]
            if len(sub) == 0:
                continue
            out.append({
                "source": source, "family": fam, "n_tail_rungs": int(len(sub)),
                "tail_mae_pp": float(sub["abs_resid"].mean() * 100),
                "tail_bias_pp": float(sub["resid"].mean() * 100),
                "tail_p90_abs_pp": float(sub["abs_resid"].quantile(0.9) * 100),
                "n_groups_fit": int(res["n_fit"][fam]),
                "group_best_count": int(res["group_best"].get(fam, 0)),
            })
        return out

    fam_summary = (tail_summary(res_tot, "sportsbook_gameline")
                   + tail_summary(res_props, "sportsbook_player")
                   + tail_summary(res_kalshi, "kalshi_props"))

    bucket_summary = []
    for res, source in [(res_tot, "sportsbook_gameline"), (res_props, "sportsbook_player"), (res_kalshi, "kalshi_props")]:
        tr = res["tail_rows"]
        if len(tr) == 0:
            continue
        for fam in FAMS:
            for b in ["85-90", "90-95", "95-98", "98-100"]:
                s = tr[(tr["family"] == fam) & (tr["bucket"] == b)]
                if len(s) == 0:
                    continue
                bucket_summary.append({
                    "source": source, "family": fam, "tail_bucket": b, "n": int(len(s)),
                    "mean_t_book": float(s["t_book"].mean()),
                    "mae_pp": float(s["abs_resid"].mean() * 100),
                    "bias_pp": float(s["resid"].mean() * 100),
                    "pct_book_above_model": float((s["resid"] > 0).mean() * 100),
                })

    # by book best family (sportsbook totals)
    book_tbl = []
    for res, source in [(res_tot, "sportsbook_gameline"), (res_props, "sportsbook_player")]:
        tr = res["tail_rows"]
        if len(tr) == 0:
            continue
        g = tr.groupby(["book", "family"], observed=True)["abs_resid"].mean().unstack()
        for b in g.index:
            if g.loc[b].notna().sum() == 0:
                continue
            best = g.loc[b].dropna().idxmin()
            row = {"source": source, "book": b, "best_family": best}
            for fam in FAMS:
                if fam in g.columns and np.isfinite(g.loc[b, fam]):
                    row[f"mae_{fam}_pp"] = float(g.loc[b, fam] * 100)
            book_tbl.append(row)

    # empirical tails pooled
    emp_summary = []
    for name, cal in [("kalshi_props", kalshi_cal), ("sportsbook_player", book_cal)]:
        if len(cal) == 0:
            continue
        for _, r in cal.iterrows():
            emp_summary.append({"source": name, **r.to_dict()})

    out = {
        "study": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "inputs": {
            "sharp_event_odds_close_rows": int(len(df)),
            "sharp_date_min": str(df["snapshot_ts"].min()),
            "sharp_date_max": str(df["snapshot_ts"].max()),
            "game_total_alt_rungs": int(len(piv)),
            "player_alt_rungs": int(len(alt)),
            "kalshi_prop_final_quotes": int(len(k)),
            "kalshi_prop_dates": int(k["et_date"].nunique()) if len(k) else 0,
            "kalshi_prop_with_results": int(k["y"].notna().sum()),
            "nba_box_games": int(pd.read_parquet(INPUTS / "nba_box_player_games.parquet")["game_id"].nunique()),
            "nhl_box_games": int(pd.read_parquet(INPUTS / "nhl_box_player_games.parquet")["game_id"].nunique()),
            "matched_player_alt_rows": int(len(mm2)),
            "matched_player_alt_groups": int(len(agg)),
        },
        "family_tail_summary": fam_summary,
        "tail_bucket_summary": bucket_summary,
        "book_best_family": book_tbl,
        "kalshi_empirical_tail_calibration": kalshi_cal.to_dict("records"),
        "sportsbook_empirical_tail_calibration": book_cal.to_dict("records"),
        "empirical_summary": emp_summary,
        "caveats": [
            "Sportsbook player alternate rows expose Over prices only at close; overround was removed using the main-line Over+Under pair vig (fallback 4%).",
            "Game alternate totals rows are both-sided; de-vigged per point.",
            "Parametric families were fitted only on near-main rungs (0.20<=q<=0.80) and evaluated on tail rungs (q>=0.85 or q<=0.15).",
            "Kalshi prop curves use the final pregame snapshot per ticker; outcomes come from results.jsonl.",
            "No ROI/EDGE claim is made; this is descriptive pricing-engine reverse engineering.",
        ],
    }
    dump_json(out, OUT_JSON)

    # markdown
    md = [f"# Target 1 — Alt-Line Extrapolation Shortcuts\n",
          f"Generated {out['generated_utc']}. Research only; read-only inputs.\n",
          "**What this measures:** which parametric distribution best matches alt-rung implied probabilities when fitted only near the main line, and how large the tail residual is at 85–95%+ rungs. Positive tail bias (`book - model`) means the book prices the tail higher than the shortcut; negative means lower.\n",
          "## Inputs\n",
          summary_table([out["inputs"]]),
          "## Family fit vs book tail probabilities\n",
          "Tail MAE/bias are in probability percentage points across all tail rungs (85–95%+). `group_best_count` counts groups where the family has the lowest tail MAE.\n",
          summary_table(fam_summary),
          "## Tail residual by bucket and family\n",
          summary_table(bucket_summary),
          "## Best-fitting family by book (sportsbook)\n",
          summary_table(book_tbl),
          "## Empirical tail calibration — Kalshi props (settled Dec-2026)\n",
          "`tail_hit` is the outcome on the high-probability side (YES floor if q>=0.5, NO ceiling if q<=0.5). Residual = empirical hit rate − book implied probability. Negative means book tail probability is higher than realized frequency (book overprices tail); positive means true tail is fatter than the book.\n",
          summary_table(kalshi_cal.to_dict("records") if len(kalshi_cal) else []),
          "## Empirical tail calibration — Sportsbook NBA/NHL player props (box outcomes)\n",
          summary_table(book_cal.to_dict("records") if len(book_cal) else []),
          "## Caveats\n",
          "\n".join(f"- {c}" for c in out["caveats"]) + "\n",
          ]
    OUT_MD.write_text("\n".join(md))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")


if __name__ == "__main__":
    main()
