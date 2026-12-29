#!/usr/bin/env python3
"""MR-65 shadow validation of FBQ-237 (CoS-053, late-stage hedge) and FBQ-251 (CoS-055,
epistemic-gated round robin vs rollover).

Paper / research only. Reads derived files and read-only SQLite (mode=ro). Writes only
into this folder. Seed 20261223, clustered bootstrap B=2000.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = Path(__file__).resolve().parent
FR = ROOT / "research/freebuff_runs"
SEED = 20261223
B = 2000
BANK0 = 100.0
STAKE = 10.0
S0 = 0.10


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


FEES = {"maker": fee_maker, "taker": fee_taker}


def rng_for(label):
    return np.random.default_rng(SEED + (zlib.crc32(str(label).encode()) % 1000000))


def cluster_boot_mean(values, clusters, label):
    v = np.asarray(values, float)
    c = np.asarray(clusters).astype(str)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    if len(v) == 0:
        return {"est": None, "lo": None, "hi": None, "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(c), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    idx = rng_for(label).integers(0, C, size=(B, C))
    draws = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    return {"est": float(v.mean()), "lo": float(lo), "hi": float(hi),
            "p_two_sided": float(min(1.0, p)), "n": int(len(v)), "n_clusters": int(C)}


def _sharpe(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return np.nan
    sd = float(np.std(v, ddof=1))
    return float(np.mean(v) / sd * math.sqrt(len(v))) if sd > 1e-12 else np.nan


def cluster_boot_sharpe_diff(ga, gb, clusters, label):
    ga, gb, c = np.asarray(ga, float), np.asarray(gb, float), np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(pd.Series(c), sort=False)
    C = len(uniq)
    groups = [np.where(codes == k)[0] for k in range(C)]
    rng = rng_for(label)
    draws = []
    for _ in range(B // 2):  # sharpe bootstrap is index-heavy; 1000 draws is enough for CI
        pick = rng.integers(0, C, size=C)
        ii = np.concatenate([groups[k] for k in pick])
        draws.append(_sharpe(ga[ii]) - _sharpe(gb[ii]))
    draws = np.asarray(draws)
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return {"est": _sharpe(ga) - _sharpe(gb), "lo": float(lo), "hi": float(hi),
            "n_boot": int(len(draws)), "n_clusters": int(C)}


def cluster_boot_ratio(num, den, clusters, label):
    num, den, c = np.asarray(num, float), np.asarray(den, float), np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(pd.Series(c), sort=False)
    C = len(uniq)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    idx = rng_for(label).integers(0, C, size=(B, C))
    draws = sn[idx].sum(1) / sd[idx].sum(1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"est": float(num.sum() / den.sum()), "lo": float(lo), "hi": float(hi),
            "n": int(len(num)), "n_clusters": int(C)}


def kelly_fraction(p, c, x, s0=S0):
    num = (1.0 - p) * (1.0 - c) * (1.0 - s0 + x) - p * c * (1.0 - s0)
    den = x * c * (1.0 - c)
    return np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)


def s_max_affordable(x, c, s0=S0):
    sm = np.divide(1.0 - s0, x * c, out=np.ones_like(x), where=(x * c) > 0)
    return np.minimum(1.0, sm)


def wealth(y, x, s, c, bank=BANK0, s0=S0):
    """FBQ-237 wealth equations (bankroll units 'bank')."""
    W_win = bank * ((1.0 - s0) + x - s * x * c)
    W_lose = bank * ((1.0 - s0) + s * x * (1.0 - c))
    return np.where(np.asarray(y) == 1, W_win, W_lose)


# ============================================================================
# FBQ-237
# ============================================================================
def fbq237_hist():
    out = {}
    for fold in ["F1", "F2"]:
        d = pd.read_csv(FR / f"fbq237_work/fbq237_{fold}_test_tickets.csv.gz")
        p = d.p_market.to_numpy(float)
        y = d.outcome.to_numpy(float)
        x = d.x.to_numpy(float)
        dates = d.date.astype(str).to_numpy()
        games = d.gid.astype(str).to_numpy()
        fo = {"n": int(len(d)), "n_dates": int(d.date.nunique()), "n_games": int(d.gid.nunique()),
              "final_leg_hit_rate": float(y.mean()), "mean_p_final": float(p.mean()),
              "mean_M": float(d.M_odds.mean()), "median_M": float(d.M_odds.median()),
              "K_median": float(d.K.median())}
        # calibration of the final leg (market no-vig p) -- clustered
        fo["final_leg_hit_minus_p"] = {
            "date": cluster_boot_mean(y - p, dates, f"237cal|{fold}|d"),
            "game": cluster_boot_mean(y - p, games, f"237cal|{fold}|g")}
        for fee, fn in FEES.items():
            q = 1.0 - p
            c = q + fn(q)
            sstar = kelly_fraction(p, c, x)
            smax = s_max_affordable(x, c)
            sk = np.clip(sstar, 0, smax)
            binds = sstar > smax + 1e-12
            fe = {"frac_tickets_cash_binds": float(binds.mean()),
                  "frac_tickets_kelly_interior": float((~binds & (sstar > 0)).mean()),
                  "n_interior": int((~binds & (sstar > 0)).sum()),
                  "mean_s_kelly": float(sk.mean()), "mean_s_max": float(smax.mean())}
            if fee == "maker":
                fe["saved_csv_s_kelly_matches_maker"] = bool(np.allclose(sk, d.s_kelly.to_numpy(float)))
                fe["saved_csv_g_kelly_matches_maker"] = bool(np.allclose(
                    np.log(wealth(y, x, sk, c) / BANK0), d.g_kelly.to_numpy(float)))
            Wr = wealth(y, x, np.zeros_like(x), c)
            Wk = wealth(y, x, sk, c)
            Wf = wealth(y, x, smax, c)
            gr, gk = np.log(Wr / BANK0), np.log(Wk / BANK0)
            fe["repro_dlogw_kelly_minus_ride"] = {
                "date": cluster_boot_mean(gk - gr, dates, f"237rep|{fold}|{fee}|d"),
                "game": cluster_boot_mean(gk - gr, games, f"237rep|{fold}|{fee}|g")}
            fe["repro_dsharpe_kelly_minus_ride"] = {
                "date": cluster_boot_sharpe_diff(gk, gr, dates, f"237sh|{fold}|{fee}|d")}
            # dollars on the $100 bankroll / $10 stake scale, and per $1 stake (divide by 10)
            fe["dollars_bank100"] = {
                "mean_W_ride": float(Wr.mean()), "mean_W_kelly": float(Wk.mean()),
                "mean_pnl_ride_vs_start": float((Wr - BANK0).mean()),
                "mean_pnl_kelly_vs_start": float((Wk - BANK0).mean()),
                "kelly_minus_ride_realized": {
                    "date": cluster_boot_mean(Wk - Wr, dates, f"237dol|{fold}|{fee}|d"),
                    "game": cluster_boot_mean(Wk - Wr, games, f"237dol|{fold}|{fee}|g")},
                "kelly_minus_ride_expected_under_market_p": float(np.mean(sk * x * BANK0 * (1 - p - c))),
                "mean_hedge_spend": float(np.mean(sk * x * BANK0 * c)),
                "sd_W_ride": float(Wr.std(ddof=1)), "sd_W_kelly": float(Wk.std(ddof=1)),
                "p05_W_ride": float(np.percentile(Wr, 5)), "p05_W_kelly": float(np.percentile(Wk, 5)),
            }
            # same comparison when the hedge is bought at a real opposite ask premium
            fo[fee] = fe
        out[fold] = fo
    return out


def quote_premium():
    """Real Kalshi opposite-side ask vs Kalshi no-vig(mid) opposite price, NBA props."""
    files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["snapshot_ts_utc", "sport", "market_type", "side", "ticker", "game_key", "game_date_pt",
            "game_start_utc", "minutes_to_tip", "pregame", "yes_bid", "yes_ask", "no_bid", "no_ask",
            "yes_bid_size", "yes_ask_size", "series", "line", "player"]
    L = [pd.read_parquet(f, columns=cols) for f in files]
    d = pd.concat(L, ignore_index=True)
    info = {"n_snapshot_files": len(files), "first": os.path.basename(files[0]),
            "last": os.path.basename(files[-1]), "rows_all": int(len(d)),
            "pregame_rows": int(d.pregame.sum()), "non_pregame_rows": int((~d.pregame).sum())}
    y = d[(d.sport == "NBA") & d.market_type.str.startswith("prop") & (d.side == "yes")].copy()
    ok = (y.yes_ask > 0) & (y.yes_ask < 1) & (y.no_ask > 0) & (y.no_ask < 1) & (y.yes_bid > 0) & (y.no_bid > 0)
    info["nba_prop_market_snapshots"] = int(len(y))
    info["nba_prop_two_sided_quoted_frac"] = float(ok.mean())
    y = y[ok].copy()
    y["mid_yes"] = (y.yes_bid + y.yes_ask) / 2
    rows = []
    for held in ["yes", "no"]:
        mh = y.mid_yes if held == "yes" else 1 - y.mid_yes
        opp_ask = y.no_ask if held == "yes" else y.yes_ask
        # size available to buy the opposite: buy NO lifts yes bids (yes_bid_size); buy YES lifts yes asks
        opp_size = y.yes_bid_size if held == "yes" else y.yes_ask_size
        rows.append(pd.DataFrame({"held": held, "p_held_mid": mh.to_numpy(), "opp_ask": opp_ask.to_numpy(),
                                  "prem": (opp_ask - (1 - mh)).to_numpy(), "mtip": y.minutes_to_tip.to_numpy(),
                                  "opp_size": opp_size.to_numpy(), "date": y.game_date_pt.to_numpy(),
                                  "game": y.game_key.to_numpy(), "ticker": y.ticker.to_numpy()}))
    t = pd.concat(rows, ignore_index=True)
    res = {"inventory": info, "n_side_quotes": int(len(t)),
           "premium_opp_ask_minus_novig_opp": {
               "mean": float(t.prem.mean()), "median": float(t.prem.median()),
               "q25": float(t.prem.quantile(.25)), "q75": float(t.prem.quantile(.75)),
               "q90": float(t.prem.quantile(.90)), "frac_le_0": float((t.prem <= 0).mean()),
               "date_clustered_mean": cluster_boot_mean(t.prem, t.date, "prem|all|d"),
               "game_clustered_mean": cluster_boot_mean(t.prem, t.game, "prem|all|g")}}
    near = t[t.mtip <= 60]
    res["premium_within_60min_of_tip"] = {
        "n": int(len(near)), "mean": float(near.prem.mean()), "median": float(near.prem.median()),
        "q75": float(near.prem.quantile(.75)), "q90": float(near.prem.quantile(.90)),
        "date_clustered_mean": cluster_boot_mean(near.prem, near.date, "prem|near|d"),
        "game_clustered_mean": cluster_boot_mean(near.prem, near.game, "prem|near|g"),
        "median_opp_size": float(near.opp_size.median()),
        "frac_opp_size_ge_1": float((near.opp_size >= 1).mean())}
    pb = pd.cut(near.p_held_mid, [0, .2, .35, .5, .65, .8, 1.0])
    res["premium_within_60min_by_held_mid"] = {
        str(k): {"n": int(len(g)), "median": float(g.prem.median()), "mean": float(g.prem.mean())}
        for k, g in near.groupby(pb, observed=True)}
    return res, d


def fbq237_reprice(prem_grid):
    """Reprice the FBQ-237 hedge at no-vig opposite + premium (real opposite ask wider)."""
    out = {}
    for fold in ["F1", "F2"]:
        d = pd.read_csv(FR / f"fbq237_work/fbq237_{fold}_test_tickets.csv.gz")
        p = d.p_market.to_numpy(float)
        y = d.outcome.to_numpy(float)
        x = d.x.to_numpy(float)
        dates = d.date.astype(str).to_numpy()
        games = d.gid.astype(str).to_numpy()
        fo = {}
        for fee, fn in FEES.items():
            fe = {}
            for prem in prem_grid:
                opp = np.clip(1.0 - p + prem, 0.001, 0.999)
                c = opp + fn(opp)
                sstar = kelly_fraction(p, c, x)
                smax = s_max_affordable(x, c)
                sk = np.clip(sstar, 0, smax)
                Wr = wealth(y, x, 0 * x, c)
                Wk = wealth(y, x, sk, c)
                gr, gk = np.log(Wr / BANK0), np.log(Wk / BANK0)
                fe[f"prem_{prem:.4f}"] = {
                    "premium": prem,
                    "frac_cash_binds": float((sstar > smax + 1e-12).mean()),
                    "mean_s_kelly": float(sk.mean()),
                    "dlogw_kelly_minus_ride_date": cluster_boot_mean(gk - gr, dates, f"237rp|{fold}|{fee}|{prem}|d"),
                    "dlogw_kelly_minus_ride_game": cluster_boot_mean(gk - gr, games, f"237rp|{fold}|{fee}|{prem}|g"),
                    "dollars_kelly_minus_ride_bank100_date": cluster_boot_mean(Wk - Wr, dates, f"237rpd|{fold}|{fee}|{prem}|d"),
                    "expected_dollar_change_under_market_p_bank100": float(np.mean(sk * x * BANK0 * (1 - p - c))),
                    "mean_W_ride": float(Wr.mean()), "mean_W_kelly": float(Wk.mean()),
                }
            fo[fee] = fe
        out[fold] = fo
    return out


def fbq237_conditioning():
    """Quantify the effect of sampling early legs conditioned on having won."""
    df = pd.read_parquet(FR / "fs_nba_base.parquet",
                         columns=["event_id", "gid", "date_et", "season", "po", "pu", "over", "line", "actual"])
    con = sqlite3.connect(f"file:{ROOT}/data/odds_hist.db?mode=ro", uri=True)
    ev = pd.read_sql("select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    ev["commence"] = pd.to_datetime(ev.commence_time, utc=True)
    df = df.merge(ev[["event_id", "commence"]], on="event_id", how="left")
    df = df.dropna(subset=["po", "pu", "line", "actual", "commence"])
    df = df[(df.po > 0) & (df.pu > 0)]
    df = df[~df.date_et.astype(str).str[5:10].isin(["11-28", "11-29"])].copy()
    df["qo"] = df.po / (df.po + df.pu)
    df["qwin"] = np.where(df.over == 1, df.qo, 1 - df.qo)
    out = {}
    for s in ["2023-24", "2024-25", "2025-26"]:
        sd = df[df.season == s]
        g = sd.groupby(["date_et", "gid"]).commence.first().reset_index()
        fin, early = [], []
        for dd, dg in g.groupby("date_et"):
            for _, fg in dg.iterrows():
                eg = dg[dg.commence <= fg.commence - pd.Timedelta(hours=2.5)]
                if len(eg) == 0:
                    continue
                fin.append(fg.gid)
                early += eg.gid.tolist()
        e = sd[sd.gid.isin(set(early))]
        f = sd[sd.gid.isin(set(fin))]
        uncond_logodds = ((np.log(1 / e.qo) + np.log(1 / (1 - e.qo))) / 2).mean()
        out[s] = {
            "qualifying_final_games": len(fin),
            "early_leg_pool_rows": int(len(e)),
            "mean_q_of_winning_side": float(e.qwin.mean()),
            "mean_log_odds_winning_side": float(np.log(1 / e.qwin).mean()),
            "mean_log_odds_random_side": float(uncond_logodds),
            "early_over_hit_rate": float(e.over.mean()),
            "final_game_side_candidates_mean_q": float(np.concatenate([f.qo.values, 1 - f.qo.values]).mean()),
            "final_game_side_candidates_hit": float(np.concatenate([f.over.values, 1 - f.over.values]).mean()),
        }
    # survival probability: a ticket reaches the hedge state only if all early legs won.
    surv = {}
    for fold, season in [("F1", "2024-25"), ("F2", "2025-26")]:
        d = pd.read_csv(FR / f"fbq237_work/fbq237_{fold}_test_tickets.csv.gz")
        # early-leg product multiple = M_odds * p_final (M_odds = prod(1/q_early)/p_K * p_K)
        early_mult = d.M_odds * d.p_market
        ps = 1.0 / early_mult  # market-implied prob all early legs win (indep.)
        surv[fold] = {"median_early_multiple": float(early_mult.median()),
                      "median_prob_reach_hedge_state": float(ps.median()),
                      "mean_prob_reach_hedge_state": float(ps.mean()),
                      "uncond_expected_payout_per_10_stake_market": float((10 * d.M_odds * ps * d.p_market).mean()),
                      "cond_expected_payout_per_10_stake_market": float((10 * d.M_odds * d.p_market).mean()),
                      "cond_realized_payout_per_10_stake": float((10 * d.M_odds * d.outcome).mean())}
    out["survival"] = surv
    return out


def load_results_map():
    res = {}
    for l in open(ROOT / "research/forward_tracker/results.jsonl"):
        try:
            r = json.loads(l)
        except Exception:
            continue
        res[r["ticker"]] = r.get("result")
    for l in open(ROOT / "data/real_kalshi_combos.jsonl"):
        try:
            r = json.loads(l)
        except Exception:
            continue
        if isinstance(r.get("legs"), list):
            for lg in r["legs"]:
                if isinstance(lg, dict):
                    t = lg.get("market_ticker") or lg.get("ticker")
                    o = lg.get("result", lg.get("outcome"))
                    if t and o is not None and t not in res:
                        res[t] = o
    return res


def fbq237_forward(qtl):
    """Dec 2026 forward slice on real Kalshi NBA prop quotes (close = last pregame snapshot)."""
    res = load_results_map()
    y = qtl[(qtl.sport == "NBA") & qtl.market_type.str.startswith("prop") & (qtl.side == "yes")].copy()
    y["result"] = y.ticker.map(res)
    y["snap"] = pd.to_datetime(y.snapshot_ts_utc, utc=True)
    y["st"] = pd.to_datetime(y.game_start_utc, utc=True)
    close = y.loc[y.groupby("ticker").snap.idxmax()].copy()
    info = {"nba_prop_tickers": int(close.ticker.nunique()),
            "graded_yes_no": int(close.result.isin(["yes", "no"]).sum()),
            "scalar_or_void": int((close.result == "scalar").sum()),
            "ungraded": int(close.result.isna().sum() + (close.result == "").sum()),
            "close_minutes_to_tip_median": float(close.minutes_to_tip.median())}
    g = y.groupby(["game_date_pt", "game_key"]).st.first().reset_index()
    late = []
    for dd, dg in g.groupby("game_date_pt"):
        for _, fg in dg.iterrows():
            eg = dg[dg.st <= fg.st - pd.Timedelta(hours=2.5)]
            if len(eg) == 0:
                continue
            t_h = eg.st.max() + pd.Timedelta(minutes=150)
            snaps = np.sort(y[y.game_key == fg.game_key].snap.unique())
            inwin = [s for s in snaps if s >= t_h and s < fg.st]
            late.append({"date": dd, "late_game": fg.game_key, "late_tip": fg.st,
                         "early_games": eg.game_key.tolist(), "hedge_time": t_h,
                         "snaps_between_hedge_time_and_tip": len(inwin)})
    info["late_games_stagger_2p5h"] = len(late)
    info["late_games_with_snapshot_between_hedge_time_and_tip"] = int(sum(z["snaps_between_hedge_time_and_tip"] > 0 for z in late))
    info["late_games_dates"] = int(len(set(z["date"] for z in late)))
    ok2 = (close.yes_ask > 0) & (close.yes_ask < 1) & (close.no_ask > 0) & (close.no_ask < 1) & (close.yes_bid > 0) & (close.no_bid > 0)
    info["close_two_sided_quoted_frac"] = float(ok2.mean())
    close = close[ok2 & close.result.isin(["yes", "no"])].copy()
    close["mid_yes"] = (close.yes_bid + close.yes_ask) / 2

    def side_rows(df):
        a = pd.DataFrame({"ticker": df.ticker, "game": df.game_key, "date": df.game_date_pt, "held": "yes",
                          "p_mid": df.mid_yes, "ask_held": df.yes_ask, "opp_ask": df.no_ask,
                          "won": (df.result == "yes").astype(int)})
        b = pd.DataFrame({"ticker": df.ticker, "game": df.game_key, "date": df.game_date_pt, "held": "no",
                          "p_mid": 1 - df.mid_yes, "ask_held": df.no_ask, "opp_ask": df.yes_ask,
                          "won": (df.result == "no").astype(int)})
        return pd.concat([a, b], ignore_index=True)

    S = side_rows(close)
    # early-leg pool: winning sides of earlier games, priced at the real held ask
    targets = [20, 50, 100, 250, 500, 1000]
    recs = []
    uncond = []
    for li, z in enumerate(late):
        lg = S[S.game == z["late_game"]]
        eg = S[S.game.isin(z["early_games"])]
        if len(lg) == 0 or len(eg) == 0:
            continue
        ew = eg[eg.won == 1]
        if len(ew) == 0:
            continue
        for M in targets:
            rng = np.random.default_rng(SEED + 7919 * li + M)
            for t in range(200):
                ci = rng.integers(len(lg))
                row = lg.iloc[ci]
                pK = float(row.p_mid)
                need = math.log(M) + math.log(max(pK, 1e-6))
                ok = False
                for _ in range(30):
                    pl, legs, used = 0.0, 0, set()
                    for _ in range(80):
                        if pl >= need - 0.12:
                            break
                        j = int(rng.integers(len(ew)))
                        if j in used:
                            continue
                        lo = -math.log(float(ew.p_mid.iloc[j]))
                        if pl + lo > need + 0.35 and pl > 0:
                            continue
                        used.add(j)
                        pl += lo
                        legs += 1
                    Mact = math.exp(pl) / max(pK, 1e-6)
                    if 0.65 * M <= Mact <= 1.5 * M:
                        ok = True
                        break
                if not ok:
                    continue
                recs.append({"date": z["date"], "late_game": z["late_game"], "target_M": M, "M": Mact,
                             "p_final": pK, "opp_ask": float(row.opp_ask), "ask_held": float(row.ask_held),
                             "y": int(row.won), "n_early": legs, "ticker": row.ticker, "held": row.held})
    T = pd.DataFrame(recs)
    out = {"info": info, "n_tickets": int(len(T))}
    if len(T) == 0:
        return out
    out.update({"n_dates": int(T.date.nunique()), "n_late_games": int(T.late_game.nunique()),
                "n_distinct_final_legs": int(T.groupby(["ticker", "held"]).ngroups),
                "final_leg_hit_rate": float(T.y.mean()), "mean_p_final_mid": float(T.p_final.mean()),
                "mean_M": float(T.M.mean()), "median_M": float(T.M.median()),
                "median_opp_ask_minus_novig_opp": float((T.opp_ask - (1 - T.p_final)).median()),
                "mean_opp_ask_minus_novig_opp": float((T.opp_ask - (1 - T.p_final)).mean())})
    dates = T.date.astype(str).to_numpy()
    games = T.late_game.astype(str).to_numpy()
    out["final_leg_hit_minus_mid"] = {"date": cluster_boot_mean(T.y - T.p_final, dates, "fwd|cal|d"),
                                      "game": cluster_boot_mean(T.y - T.p_final, games, "fwd|cal|g")}
    p = T.p_final.to_numpy(float)
    yv = T.y.to_numpy(float)
    for scale, stake in [("bank100_stake10", 10.0), ("bank10_stake1", 1.0)]:
        bank = stake / S0
        x = stake * T.M.to_numpy(float) / bank
        sc = {}
        for fee, fn in FEES.items():
            for price_mode in ["novig_plus_fee", "real_opp_ask_plus_fee"]:
                opp = (1 - p) if price_mode == "novig_plus_fee" else T.opp_ask.to_numpy(float)
                c = opp + fn(opp)
                sstar = kelly_fraction(p, c, x)
                smax = s_max_affordable(x, c)
                sk = np.clip(sstar, 0, smax)
                Wr = wealth(yv, x, 0 * x, c, bank=bank)
                Wk = wealth(yv, x, sk, c, bank=bank)
                # integer-contract variant at $1 stake: contracts held = stake*M (payout $1/contract)
                V = stake * T.M.to_numpy(float)
                n_h = sk * V
                n_int = np.floor(n_h + 1e-9)
                cash = bank - stake
                n_int = np.minimum(n_int, np.floor(cash / c + 1e-9))
                Wk_int = np.where(yv == 1, cash + V - n_int * c, cash + n_int * (1 - c))
                key = f"{fee}|{price_mode}"
                sc[key] = {
                    "frac_cash_binds": float((sstar > smax + 1e-12).mean()),
                    "mean_s_kelly": float(sk.mean()),
                    "dlogw_kelly_minus_ride": {"date": cluster_boot_mean(np.log(Wk / bank) - np.log(Wr / bank), dates, f"fwd|{scale}|{key}|d"),
                                               "game": cluster_boot_mean(np.log(Wk / bank) - np.log(Wr / bank), games, f"fwd|{scale}|{key}|g")},
                    "dollars_kelly_minus_ride": {"date": cluster_boot_mean(Wk - Wr, dates, f"fwdD|{scale}|{key}|d"),
                                                 "game": cluster_boot_mean(Wk - Wr, games, f"fwdD|{scale}|{key}|g")},
                    "mean_W_ride": float(Wr.mean()), "mean_W_kelly": float(Wk.mean()),
                    "mean_pnl_ride_vs_start": float((Wr - bank).mean()),
                    "mean_pnl_kelly_vs_start": float((Wk - bank).mean()),
                    "expected_dollar_change_under_mid_p": float(np.mean(sk * V * (1 - p - c))),
                    "sd_W_ride": float(Wr.std(ddof=1)), "sd_W_kelly": float(Wk.std(ddof=1)),
                    "integer_contracts": {
                        "mean_contracts_kelly": float(n_h.mean()),
                        "frac_tickets_hedge_rounds_to_zero": float((n_int < 1).mean()),
                        "mean_W_kelly_integer": float(Wk_int.mean()),
                        "dlogw_integer_minus_ride_date": cluster_boot_mean(np.log(Wk_int / bank) - np.log(Wr / bank), dates, f"fwdI|{scale}|{key}|d"),
                    },
                }
        out[scale] = sc
    T.to_csv(HERE / "fbq237_forward_dec2026_tickets.csv.gz", index=False)
    return out


def real_combo_cashouts():
    rows = [json.loads(l) for l in open(ROOT / "data/real_kalshi_combos.jsonl") if l.strip()]
    closes = [r for r in rows if r.get("event") == "close" and r.get("result") == "sold"]
    stakes = [r["stake"] for r in rows if isinstance(r.get("stake"), (int, float)) and r.get("stake") > 0]
    return {"n_close_sold_rows": len(closes),
            "closes": [{"ref_id": r.get("ref_id"), "stake": r.get("stake"), "contracts": r.get("contracts"),
                        "yes_price_sold": r.get("yes_price"), "revenue": r.get("revenue"), "pnl": r.get("pnl"),
                        "closed_time_utc": r.get("closed_time")} for r in closes],
            "mechanism_note": "Every recorded cash-out is a sale of the combo YES position on the combo market itself; no recorded event buys the opposite side of a single remaining leg.",
            "stake_rows": len(stakes),
            "stake_quantiles": {q: float(np.quantile(stakes, float(q))) for q in ["0.1", "0.25", "0.5", "0.75", "0.9"]},
            "stake_frac_le_1p5": float(np.mean(np.asarray(stakes) <= 1.5))}


# ============================================================================
# FBQ-251
# ============================================================================
def fbq251():
    sys.path.insert(0, str(FR))
    import fbq251_epistemic_gated_rr_vs_rollover_askgap_stress as f
    allg = pd.read_parquet(FR / "fbq258_work/gated_legs.parquet")
    J = json.load(open(FR / "fbq251_epistemic_gated_rr_vs_rollover_askgap_stress.json"))
    out = {"gate_cache": "research/freebuff_runs/fbq258_work/gated_legs.parquet (built by fbq258_build_gate.py reusing fbq251 gate code unchanged)",
           "reported_verdict": J["verdict"], "reported_edge_gate_EDGE": J["edge_gate"]["EDGE"],
           "reported_multiplicity": J["multiplicity"], "cells": {}, "max_abs_roi_diff_vs_json": 0.0}
    legs = pd.read_parquet(FR / "fs_parlay_legs.parquet", columns=["sport", "season", "price_source"])
    legs = legs[legs.sport.isin(["NBA", "NHL", "NFL"])]
    out["historical_price_source_counts"] = {f"{a}|{b}|{c}": int(v) for (a, b, c), v in legs.groupby(["sport", "season", "price_source"]).size().items()}
    fwd = pd.read_parquet(FR / "fs_parlay_forward_legs.parquet", columns=["price_source"])
    out["forward_price_source_counts"] = fwd.price_source.value_counts().to_dict()
    Lp = pd.read_parquet(FR / "fs_parlay_legs.parquet", columns=["leg_id", "price_source", "ask", "fair"])
    Lp["leg_id"] = Lp.leg_id.astype(str)
    gg = allg.copy()
    gg["leg_id"] = gg.leg_id.astype(str)
    ap = gg[gg.accepted & (gg.p_prior >= 0.9) & (gg.p_ens >= 0.9)].merge(
        Lp, on="leg_id", how="left", suffixes=("", "_src"))
    out["portfolio_leg_price_source"] = {
        fn: {"counts": {str(k): int(v) for k, v in sub.price_source.value_counts(dropna=False).items()},
             "mean_ask_minus_fair": (float((sub.ask_src - sub.fair).mean()) if sub.price_source.notna().any() else None)}
        for fn, sub in ap.groupby("fold")}
    fw = pd.read_parquet(FR / "fs_parlay_forward_legs.parquet", columns=["ask", "fair", "date"])
    out["forward_legs_ask_equals_fair_max_abs_diff"] = float((fw.ask - fw.fair).abs().max())
    frames = {}
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        g = allg[(allg.fold == fn) & allg.accepted & (allg.p_prior >= 0.9) & (allg.p_ens >= 0.9)].copy().reset_index(drop=True)
        g["score"] = g.p_ens.astype(float) - (g.ask.astype(float) + f.fee_taker(np.clip(g.ask.astype(float), 0, 1)))
        frames[fn] = g
        out.setdefault("universe", {})[fn] = {
            "legs": int(len(g)), "dates": int(g.date.nunique()), "sports": g.sport.value_counts().to_dict(),
            "leg_hit_rate": float(g.hit.mean()), "mean_ask": float(g.ask.mean()),
            "legs_per_game": float(len(g) / g.groupby(["date", "gid"]).ngroups),
            "median_legs_per_date": float(g.groupby("date").size().median())}
        st = [f.stage_ticket(day, 0.0) for _, day in g.groupby("date")]
        st = [s for s in st if s]
        out["universe"][fn]["rollover_stage_tickets"] = len(st)
        out["universe"][fn]["rollover_stage_median_legs"] = float(np.median([s["n_legs"] for s in st])) if st else None

    # combo haircut scenarios (filled/posted multiplier retention), CoS-052 results.json
    cos = json.load(open(ROOT / "research/model_researcher/cos052_rollover_audit_2026-12-22/results.json"))
    rk = cos["real_kalshi_tickets"]["rfq_fill_over_posted_real_combos"]
    out["cos052_rfq_retention"] = rk
    KB = rk["by_k_bucket"]

    def rr_units(g, thr, k, delta, retention=None, retention_by_ticket=False):
        """Equal-$ slate ROI for C(N,k) parlays; retention scales the payout multiple."""
        df = g.sort_values(["date", "score", "p_ens", "ask"], ascending=[True, False, False, True]).copy()
        ae = np.clip(df.ask.to_numpy(float) + delta, 0.001, 0.999)
        df["cost"] = ae + f.fee_taker(ae)
        units = []
        for dd, day in df.groupby("date", sort=True):
            n = len(day)
            if n < max(thr, k):
                continue
            cost = day.cost.to_numpy(float)
            hit = day.hit.to_numpy(float)
            if retention is None:
                roi, _ = f.rr_mean_roi(hit, cost, k)
            else:
                import itertools
                ci = np.asarray(list(itertools.combinations(range(n), k)), dtype=int)
                cprod = np.prod(cost[ci], axis=1)
                h = hit[ci].min(axis=1)
                if retention_by_ticket:
                    posted = 1.0 / np.prod(np.clip(ae_day := np.clip(day.ask.to_numpy(float) + delta, 0.001, 0.999), 1e-6, 1), axis=0)
                    pm = 1.0 / np.prod(np.clip(day.ask.to_numpy(float)[ci] + delta, 1e-6, 1), axis=1)
                    ret = np.where(pm < 25, KB["lt25"]["median"] if "lt25" in KB else 0.9534,
                                   np.where(pm < 100, 0.6651, 0.6345))
                else:
                    ret = retention
                roi = float(np.mean(ret * h / cprod) - 1.0)
            units.append({"date": str(dd), "gids": sorted(day.gid.astype(str).unique()), "roi": roi})
        return units

    def summarize(units, label):
        if not units:
            return {"n_units": 0}
        r = np.array([u["roi"] for u in units])
        dts = np.array([u["date"] for u in units])
        # game clustering: assign each unit to its first gid (units sharing games are rare across dates)
        gm = np.array([u["gids"][0] if u["gids"] else u["date"] for u in units])
        return {"n_units": int(len(units)), "roi": float(r.mean()),
                "ci_date": cluster_boot_mean(r, dts, label + "|d"),
                "ci_game": cluster_boot_mean(r, gm, label + "|g")}

    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        g = frames[fn]
        for thr in [2, 3, 4]:
            for arch in f.ARCH_NAMES:
                u = f.build_units(g, thr, arch, 0.0, need_prefix=False)
                key = f"{fn}|N>={thr}|{arch}|d0"
                jr = J["cells"][key]
                if not u:
                    out["cells"][key] = {"n_units": 0, "json_n_units": jr.get("n_units")}
                    continue
                rois = np.array([x["slate_roi"] for x in u])
                diff = abs(float(rois.mean()) - jr["roi"])
                out["max_abs_roi_diff_vs_json"] = max(out["max_abs_roi_diff_vs_json"], diff)
                dts = np.array([x["date"] for x in u])
                gm = np.array([x["gids"][0] if x["gids"] else x["date"] for x in u])
                out["cells"][key] = {"n_units": len(u), "roi_recomputed": float(rois.mean()),
                                     "roi_json": jr["roi"], "abs_diff": diff,
                                     "json_ci_date": jr["ci_date"], "json_ci_game": jr["ci_game"],
                                     "ci_date_B2000": cluster_boot_mean(rois, dts, key + "|d"),
                                     "ci_game_B2000": cluster_boot_mean(rois, gm, key + "|g")}
    # haircut sensitivity for RR (only meaningful if RR tickets are combo RFQs)
    scen = {"none": None, "k2_3_bucket_median_0.9854": KB["2-3"]["median"],
            "k4_5_bucket_median_%.4f" % KB["4-5"]["median"]: KB["4-5"]["median"],
            "overall_median_%.4f" % rk["median"]: rk["median"],
            "overall_mean_%.4f" % rk["mean"]: rk["mean"]}
    hc = {}
    for fn in ["F1_2024-25", "F2_2025-26", "F3_Dec2026"]:
        g = frames[fn]
        for thr in [2, 4]:
            for k, arch in [(2, "rr_c2_stagger"), (3, "rr_c3_stagger")]:
                base = rr_units(g, thr, k, 0.0)
                chk = float(np.mean([u["roi"] for u in base]))
                jroi = J["cells"][f"{fn}|N>={thr}|{arch}|d0"].get("roi")
                for sn, ret in scen.items():
                    u = rr_units(g, thr, k, 0.0, retention=ret)
                    s = summarize(u, f"hc|{fn}|{thr}|{k}|{sn}")
                    s["base_check_abs_diff_vs_json"] = abs(chk - jroi) if jroi is not None else None
                    hc[f"{fn}|N>={thr}|{arch}|{sn}"] = s
                u = rr_units(g, thr, k, 0.0, retention=1.0, retention_by_ticket=True)
                s = summarize(u, f"hc|{fn}|{thr}|{k}|fbq233bucket")
                s["note"] = "FBQ-233 posted-multiple bucket medians: <25x 0.9534, 25-100x 0.6651, >=100x 0.6345"
                hc[f"{fn}|N>={thr}|{arch}|fbq233_mult_bucket"] = s
    out["rr_haircut_sensitivity"] = hc
    # break-even retention for RR: roi(h) = h*(roi0+1) - 1 = 0 -> h = 1/(1+roi0)
    be = {}
    for key, c in out["cells"].items():
        if "rr_" in key and c.get("n_units", 0) > 0:
            be[key] = 1.0 / (1.0 + c["roi_recomputed"])
    out["rr_breakeven_retention"] = be
    # F3 summary
    f3 = [v for k, v in J["cells"].items() if k.startswith("F3") and "roi" in v]
    out["f3_all_cells_with_roi"] = len(f3)
    out["f3_cells_roi_ge_0"] = int(sum(v["roi"] >= 0 for v in f3))
    out["f3_cells_date_ci_lo_gt_0"] = int(sum(v["ci_date"][0] > 0 for v in f3))
    return out


def main():
    results = {"meta": {"task": "MR-65 shadow validation FBQ-237 (CoS-053) and FBQ-251 (CoS-055)",
                        "seed": SEED, "bootstrap_B": B, "paper_only": True,
                        "commits": {"FBQ-237": "3ecf77970", "FBQ-251": "7ce176bef", "CoS-052": "29609ac65"}}}
    results["fbq237_historical_reproduction"] = fbq237_hist()
    prem, qtl = quote_premium()
    results["fbq237_real_opposite_quote_premium"] = prem
    grid = [0.0, round(prem["premium_within_60min_of_tip"]["median"], 4),
            round(prem["premium_within_60min_of_tip"]["mean"], 4),
            round(prem["premium_within_60min_of_tip"]["q75"], 4),
            round(prem["premium_within_60min_of_tip"]["q90"], 4)]
    grid = sorted(set(grid))
    results["fbq237_repriced"] = fbq237_reprice(grid)
    results["fbq237_conditioning"] = fbq237_conditioning()
    results["fbq237_forward_dec2026"] = fbq237_forward(qtl)
    results["real_combo_cashouts"] = real_combo_cashouts()
    results["fbq251"] = fbq251()
    with open(HERE / "results.json", "w") as fh:
        json.dump(results, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("written", HERE / "results.json")


if __name__ == "__main__":
    main()
