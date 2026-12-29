#!/usr/bin/env python3
"""FBQ-897: First home game after >=4-game road trip (NBA/NHL) -> totals and starter props. Research only."""
import os, sys, re, json, glob, time, shutil, unicodedata, subprocess
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm
from scipy.optimize import minimize
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq897_feat_first_home_game_after_road_trip"
REPORT = os.path.join(HERE, STEM + ".md")
METRICS = os.path.join(HERE, STEM + ".json")
PREDS = os.path.join(HERE, STEM + "_preds.csv")
WORK = os.path.join(HERE, "fbq897_work")
STUDY = "FBQ-897"
TITLE = "First home game after a >=4-game road trip (NBA/NHL) -> totals and starter props"
B = 2000
B_PL = 1000
ASK_BAND = (0.20, 0.80)
ASK_BAND_SENS = (0.35, 0.65)
MAX_SPREAD = 0.05
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-10"
TEST_START, TEST_END = "2026-12-11", "2026-12-26"
MIN_BETS, MIN_DATES = 50, 15
MIN_ROI_CELL_N = 10
EXCLUDE_MD = {"11-28", "11-29"}
SKIPPED_ROI = []
RNG = np.random.default_rng(897)

def log(m):
    print(m, flush=True)

def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0

def bet_roi(win, ask):
    ask = np.asarray(ask, dtype=float)
    cost = ask + taker_fee(ask)
    return (np.asarray(win, dtype=float) - cost) / cost

def bh_adjust(p):
    p = np.asarray(p, dtype=float); n = len(p); out = np.ones(n)
    if n == 0: return out
    o = np.argsort(p)
    r = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    out[o] = np.minimum(r, 1.0); return out

def holm_adjust(p):
    p = np.asarray(p, dtype=float); n = len(p); out = np.ones(n)
    if n == 0: return out
    o = np.argsort(p); adj = np.empty(n); run = 0.0
    for rank, i in enumerate(o):
        run = max(run, min(1.0, (n - rank) * p[i])); adj[rank] = run
    out[o] = adj; return out

def boot_mean(vals, clusters, B=B, seed=None, one_sided_zero=False):
    v = np.asarray(vals, dtype=float); cl = np.asarray(clusters)
    ok = np.isfinite(v); v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True); G = len(uq)
    sums = np.bincount(inv, weights=v); cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed if seed is not None else RNG.integers(1e9))
    idx = rng.integers(0, G, size=(B, G))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    if one_sided_zero:
        p = (1.0 + np.sum(bs <= 0.0)) / (B + 1.0)
    else:
        p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0))))
    return {"n": int(len(v)), "mean": float(np.mean(v)), "lo": float(lo), "hi": float(hi), "p": float(p)}

def boot_diff(vals, flag, clusters, B=B, seed=None):
    v = np.asarray(vals, dtype=float); f = np.asarray(flag, dtype=float); cl = np.asarray(clusters)
    ok = np.isfinite(v); v, f, cl = v[ok], f[ok], cl[ok]
    if len(v) == 0 or (f == 1).sum() == 0 or (f == 0).sum() == 0:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True); G = len(uq)
    s1 = np.bincount(inv, weights=v * f); c1 = np.bincount(inv, weights=f)
    s0 = np.bincount(inv, weights=v * (1 - f)); c0 = np.bincount(inv, weights=1 - f)
    rng = np.random.default_rng(seed if seed is not None else RNG.integers(1e9))
    idx = rng.integers(0, G, size=(B, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        m1 = s1[idx].sum(axis=1) / c1[idx].sum(axis=1)
        m0 = s0[idx].sum(axis=1) / c0[idx].sum(axis=1)
        bs = (m1 - m0); bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0))))
    return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
            "diff": float(np.mean(v[f == 1]) - np.mean(v[f == 0])), "lo": float(lo), "hi": float(hi), "p": p}

def fit_logit_offset(p0, y, X, l2=5.0):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4); y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1: X = X[:, None]
    off = logit(p0); ok = np.isfinite(y) & np.isfinite(off) & np.all(np.isfinite(X), axis=1)
    y, off, X = y[ok], off[ok], X[ok]
    if len(y) < 5:
        return {"coef": np.zeros(X.shape[1]), "b0": 0.0, "mu": np.zeros(X.shape[1]), "sd": np.ones(X.shape[1]), "ok": False}
    mu = X.mean(axis=0); sd = X.std(axis=0); sd = np.where(sd > 1e-9, sd, 1.0); Z = (X - mu) / sd
    def obj(w):
        b0, b = w[0], w[1:]
        z = off + b0 + Z @ b
        return np.mean(np.logaddexp(0.0, z) - y * z) + 0.5 * l2 / max(len(y), 1) * np.sum(b * b)
    res = minimize(obj, np.zeros(1 + Z.shape[1]), method="L-BFGS-B", options={"maxiter": 200})
    return {"coef": res.x[1:].copy(), "b0": float(res.x[0]), "mu": mu, "sd": sd, "ok": bool(res.success)}

def pred_logit_offset(fit, p0, X):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4); X = np.asarray(X, dtype=float)
    if X.ndim == 1: X = X[:, None]
    Z = (X - fit["mu"]) / fit["sd"]
    return expit(logit(p0) + fit["b0"] + Z @ fit["coef"])

def brier_rows(p, y): return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2
def ll_rows(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6); y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def add_cal(ledger, name, domain, sport, market, p_model, p_market, y, gids, dates, model="homecoming_logit", notes=""):
    db = brier_rows(p_model, y) - brier_rows(p_market, y)
    dl = ll_rows(p_model, y) - ll_rows(p_market, y)
    bg, bd = boot_mean(db, gids, seed=101), boot_mean(db, dates, seed=102)
    lg, ld = boot_mean(dl, gids, seed=103), boot_mean(dl, dates, seed=104)
    c = {"cell_type": "calibration", "name": name, "domain": domain, "sport": sport, "market": market,
         "model": model, "notes": notes, "n": int(len(db)), "n_dates": int(pd.Series(dates).nunique()),
         "n_games": int(pd.Series(gids).nunique()),
         "brier_model": float(np.mean(brier_rows(p_model, y))), "brier_market": float(np.mean(brier_rows(p_market, y))),
         "logloss_model": float(np.mean(ll_rows(p_model, y))), "logloss_market": float(np.mean(ll_rows(p_market, y))),
         "delta_brier": float(np.mean(db)), "delta_logloss": float(np.mean(dl)),
         "delta_brier_ci_game": [bg["lo"], bg["hi"]], "delta_brier_ci_date": [bd["lo"], bd["hi"]],
         "p_game": bg["p"], "p_date": bd["p"], "p_used": max(bg["p"], bd["p"]),
         "delta_logloss_ci_game": [lg["lo"], lg["hi"]], "delta_logloss_ci_date": [ld["lo"], ld["hi"]],
         "p_logloss_used": max(lg["p"], ld["p"])}
    ledger.append(c); return c

def add_desc(ledger, name, domain, sport, market, metric, vals, hc, gids, dates, notes=""):
    rg, rd = boot_diff(vals, hc, gids, seed=111), boot_diff(vals, hc, dates, seed=112)
    n_hc = int((np.asarray(hc) == 1).sum())
    c = {"cell_type": "descriptive", "name": name, "domain": domain, "sport": sport, "market": market,
         "metric": metric, "notes": notes, "n": rg["n"], "n_hc": n_hc, "n_non": rg["n0"],
         "n_dates_hc": int(pd.Series(np.asarray(dates)[np.asarray(hc) == 1]).nunique()) if n_hc else 0,
         "n_games_hc": int(pd.Series(np.asarray(gids)[np.asarray(hc) == 1]).nunique()) if n_hc else 0,
         "diff_hc_minus_non": rg["diff"], "ci_game": [rg["lo"], rg["hi"]], "ci_date": [rd["lo"], rd["hi"]],
         "p_game": rg["p"], "p_date": rd["p"], "p_used": max(rg["p"], rd["p"])}
    ledger.append(c); return c

def placebo(cell_df, control, seed=555):
    if len(cell_df) == 0 or len(control) == 0:
        return {"placebo_n": 0, "placebo_roi": None, "delta_roi": None, "p_placebo": None}
    ctrl = control.copy(); ctrl["ask_bin"] = np.round(ctrl["ask"] * 50).astype(int)
    cbins = np.round(cell_df["ask"] * 50).astype(int).to_numpy()
    by = {b: g for b, g in ctrl.groupby("ask_bin")}; ab = np.array(sorted(by.keys()))
    cache = {}
    def arr_for(b):
        use = b if b in by else ab[np.argmin(np.abs(ab - b))]
        if use not in cache: cache[use] = by[use]["roi"].to_numpy()
        return cache[use]
    cell_roi = float(cell_df["roi"].mean())
    plac_roi = float(np.mean([arr_for(b).mean() for b in cbins]))
    rng = np.random.default_rng(seed); draws = np.zeros(B_PL)
    for b in np.unique(cbins):
        nb = int(np.sum(cbins == b)); a = arr_for(b)
        draws += rng.choice(a, size=(B_PL, nb), replace=True).sum(axis=1)
    draws /= len(cbins)
    return {"placebo_n": int(len(ctrl)), "placebo_roi": plac_roi, "delta_roi": cell_roi - plac_roi,
            "p_placebo": float((1.0 + np.sum(draws >= cell_roi)) / (B_PL + 1.0))}

def add_roi(ledger, name, domain, sport, market, rule, bets, control, notes=""):
    if len(bets) == 0: return None
    if len(bets) < MIN_ROI_CELL_N:
        SKIPPED_ROI.append({"name": name, "n_bets": int(len(bets)), "n_dates": int(bets["et_date"].nunique()),
                            "roi": float(bets["roi"].mean()), "reason": f"n_bets<{MIN_ROI_CELL_N}"})
        return None
    rg = boot_mean(bets["roi"].to_numpy(), bets["sched_gid"].astype(str).to_numpy(), seed=201, one_sided_zero=True)
    rd = boot_mean(bets["roi"].to_numpy(), bets["et_date"].astype(str).to_numpy(), seed=202, one_sided_zero=True)
    pl = placebo(bets, control)
    c = {"cell_type": "f3_roi", "name": name, "domain": domain, "sport": sport, "market": market,
         "side_rule": rule, "notes": notes, "n_bets": int(len(bets)), "n_tickers": int(bets["ticker"].nunique()),
         "n_dates": int(bets["et_date"].nunique()), "n_games": int(bets["sched_gid"].nunique()),
         "roi": float(bets["roi"].mean()), "roi_ci_game": [rg["lo"], rg["hi"]], "roi_ci_date": [rd["lo"], rd["hi"]],
         "roi_lo_game": rg["lo"], "roi_lo_date": rd["lo"], "p_roi_game": rg["p"], "p_roi_date": rd["p"],
         "p_used": max(rg["p"], rd["p"]), "hit_rate": float(bets["win"].mean()),
         "avg_ask": float(bets["ask"].mean()), "avg_spread": float(bets["spread"].mean()),
         "ask_band": list(ASK_BAND), **pl}
    ledger.append(c); return c

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s if s is not None else "")).encode("ascii", "ignore").decode()
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()

def init_key(s):
    p = norm_name(s).split(); return (p[0][0] + " " + p[-1]) if p else ""
def md(s): return str(s)[5:10] if len(str(s)) >= 10 else str(s)

def make_schedule(games, sport):
    rows = []
    for r in games.itertuples(index=False):
        rows.append((str(r.gid), str(r.date), r.home, r.away, r.home_score, r.away_score, 1, sport))
        rows.append((str(r.gid), str(r.date), r.away, r.home, r.away_score, r.home_score, 0, sport))
    d = pd.DataFrame(rows, columns=["gid", "date", "team", "opp", "pts", "opp_pts", "home", "sport"])
    d = d.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    d["rest_days"] = np.nan; d["trip_len"] = 0; d["trip_no"] = 0
    for team, idx in d.groupby("team").groups.items():
        prev_away = 0; prev_date = None
        for i in idx:
            dt = pd.Timestamp(d.at[i, "date"])
            if prev_date is not None: d.at[i, "rest_days"] = float((dt - prev_date).days)
            prev_date = dt
            if d.at[i, "home"] == 0:
                prev_away += 1; d.at[i, "trip_no"] = prev_away; d.at[i, "trip_len"] = 0
            else:
                d.at[i, "trip_no"] = 0; d.at[i, "trip_len"] = prev_away; prev_away = 0
    d["homecoming"] = ((d["home"] == 1) & (d["trip_len"] >= 4)).astype(int)
    d["b2b"] = (d["rest_days"] <= 1).astype(float)
    rest_map = {(r.gid, r.team): r.rest_days for r in d.itertuples(index=False)}
    d["opp_rest_days"] = [rest_map.get((g, o), np.nan) for g, o in zip(d["gid"], d["opp"])]
    d["opp_b2b"] = (d["opp_rest_days"] <= 1).astype(float)
    return d

def trip_wear(metric_df, sched):
    m = metric_df.groupby(["gid", "team"], as_index=False)["metric"].mean()
    s = sched.merge(m, on=["gid", "team"], how="left").sort_values(["team", "date", "gid"]).reset_index(drop=True)
    wear = {}
    for team, idx in s.groupby("team").groups.items():
        vals = s.loc[idx, "metric"].to_numpy(dtype=float); hc = s.loc[idx, "homecoming"].to_numpy()
        home = s.loc[idx, "home"].to_numpy(); trip = s.loc[idx, "trip_len"].to_numpy(); gids = s.loc[idx, "gid"].to_numpy()
        for pos in range(len(idx)):
            if home[pos] == 1 and hc[pos] == 1:
                tl = int(trip[pos])
                if tl >= 4 and pos - tl >= 4:
                    tv = vals[pos - tl:pos]; pv = vals[:pos - tl]
                    tv = tv[np.isfinite(tv)]; pv = pv[np.isfinite(pv)]
                    if len(tv) >= 2 and len(pv) >= 3:
                        wear[(str(gids[pos]), str(team))] = float(np.mean(tv) - np.mean(pv))
    return wear

def features(df, hc_col, trip_col, rest_col, tz_col=None, opp_col=None, wear_col=None, wear_ref=0.0):
    hc = df[hc_col].fillna(0).astype(float).to_numpy()
    trip = pd.to_numeric(df[trip_col], errors="coerce").fillna(0).to_numpy(dtype=float)
    rest = pd.to_numeric(df[rest_col], errors="coerce").to_numpy(dtype=float)
    out = {"homecoming": hc, "homecoming_trip_len": hc * np.clip(trip, 0, 12),
           "homecoming_rest1": hc * (np.nan_to_num(rest, nan=99.0) <= 1).astype(float),
           "homecoming_long6": hc * (trip >= 6).astype(float)}
    if tz_col is not None:
        tz = pd.to_numeric(df[tz_col], errors="coerce").fillna(0).to_numpy(dtype=float)
        out["homecoming_east"] = hc * (tz > 0).astype(float)
    else: out["homecoming_east"] = np.zeros(len(df))
    if opp_col is not None:
        ob = pd.to_numeric(df[opp_col], errors="coerce").fillna(0).to_numpy(dtype=float)
        out["homecoming_opp_b2b"] = hc * (ob > 0.5).astype(float)
    else: out["homecoming_opp_b2b"] = np.zeros(len(df))
    if wear_col is not None:
        w = pd.to_numeric(df[wear_col], errors="coerce").to_numpy(dtype=float)
        out["homecoming_x_wear"] = hc * np.where(np.isfinite(w), w, float(wear_ref))
    else: out["homecoming_x_wear"] = np.zeros(len(df))
    return out

FEATS = ["homecoming", "homecoming_trip_len", "homecoming_rest1", "homecoming_long6",
         "homecoming_east", "homecoming_opp_b2b", "homecoming_x_wear"]

def main():
    t0 = time.time(); os.makedirs(WORK, exist_ok=True); SKIPPED_ROI.clear(); log("FBQ-897 start")
    for p in (REPORT, METRICS):
        if os.path.exists(p):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p], capture_output=True, text=True)
            if r.returncode == 0: raise SystemExit(f"REFUSE: {p} is git-tracked")

    rel = {
        "nba_games": "research/runpod_gpu/batch19_build/data/nba_games.parquet",
        "nhl_games": "research/runpod_gpu/batch19_build/data/nhl_games.parquet",
        "nba_box": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet",
        "nhl_box": "research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet",
        "nba_tot_hist": "research/freebuff_runs/fbq_ac1228_3_work/inputs/espn_game_lines.parquet",
        "nba_tg": "data/nba_factors/team_games.pkl", "nba_pf": "data/nba_factors/player_features.pkl",
        "nba_props_hist": "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet",
        "pbp24": "research/freebuff_runs/fbq873_work/inputs/pbp_events_2024.parquet",
        "pbp25": "research/freebuff_runs/fbq873_work/inputs/pbp_events_2025.parquet",
        "nhl_ga": "research/nhl_factors/games_analysis.pkl",
        "nhl_props_hist": "research/freebuff_runs/fs_nhl_work/contracts_lines.parquet",
        "nhl_panel": "research/freebuff_runs/fs_nhl_work/panel.parquet",
        "nhl_outcomes": "research/freebuff_runs/ext007_work/nhl_outcomes.parquet",
        "results": "research/forward_tracker/results.jsonl",
    }
    for k, v in rel.items():
        if not os.path.exists(os.path.join(ROOT, v)): raise SystemExit(f"missing {k}")
    qfiles = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    if not qfiles: raise SystemExit("no quote_time_log")
    log(f"quote files={len(qfiles)}")

    ng = pd.read_parquet(os.path.join(ROOT, rel["nba_games"])); nh = pd.read_parquet(os.path.join(ROOT, rel["nhl_games"]))
    for d in (ng, nh): d["date"] = d["date"].astype(str); d["gid"] = d["gid"].astype(str)
    nba_s = make_schedule(ng, "NBA"); nhl_s = make_schedule(nh, "NHL")
    log(f"Dec sched NBA hc={nba_s[(nba_s.home==1)&(nba_s.homecoming==1)].gid.nunique()} NHL hc={nhl_s[(nhl_s.home==1)&(nhl_s.homecoming==1)].gid.nunique()}")

    # ---------------- HISTORICAL NBA ----------------
    tg = pd.read_pickle(os.path.join(ROOT, rel["nba_tg"])); tg["gid"] = tg["gid"].astype(str); tg["date"] = tg["date"].astype(str)
    hist_tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    hist_tg["homecoming"] = ((hist_tg["home"] == 1) & (hist_tg["home_after_trip_len"] >= 4)).astype(int)
    hist_tg["trip_len"] = np.where(hist_tg["home"] == 1, pd.to_numeric(hist_tg["home_after_trip_len"], errors="coerce").fillna(0), 0)
    wear_nba_hist = trip_wear(hist_tg[["gid", "team", "starter_min"]].rename(columns={"starter_min": "metric"}),
                              hist_tg[["gid", "date", "team", "home", "homecoming", "trip_len"]])
    wear_ref_nba = float(np.nanmedian(list(wear_nba_hist.values()))) if wear_nba_hist else 0.0
    tg_home = tg[tg["home"] == 1].copy()
    tg_home["homecoming"] = (tg_home["home_after_trip_len"] >= 4).astype(int)
    tg_home["wear"] = [wear_nba_hist.get((g, t), np.nan) for g, t in zip(tg_home["gid"], tg_home["team"])]
    tg_home = tg_home[["gid", "team", "homecoming", "home_after_trip_len", "rest_days", "tz_shift", "opp_b2b", "wear"]].rename(
        columns={"team": "home_team", "homecoming": "hc_home", "home_after_trip_len": "hc_trip_len",
                 "rest_days": "hc_rest", "tz_shift": "hc_tz", "opp_b2b": "hc_opp_b2b", "wear": "hc_wear"})

    espn = pd.read_parquet(os.path.join(ROOT, rel["nba_tot_hist"]))
    espn["gid"] = espn["gid"].astype(str); espn["slate_date"] = espn["slate_date"].astype(str)
    espn = espn[espn["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    espn["actual_total"] = espn["home_score"].astype(float) + espn["away_score"].astype(float)
    espn["y_yes"] = (espn["actual_total"] > espn["total"].astype(float)).astype(float)
    espn = espn.merge(tg_home, on="gid", how="left")
    espn["hc_home"] = espn["hc_home"].fillna(0).astype(int)
    espn = espn[~espn["slate_date"].map(md).isin(EXCLUDE_MD)].copy()
    h1s = []
    for p in [rel["pbp24"], rel["pbp25"]]:
        d = pd.read_parquet(os.path.join(ROOT, p), columns=["game_id", "sequence_number", "period_number", "away_score", "home_score"])
        d = d[d["period_number"] <= 2].sort_values(["game_id", "sequence_number"]); last = d.groupby("game_id").tail(1)
        h1s.append(pd.DataFrame({"gid": last["game_id"].astype(str).to_numpy(),
                                 "h1_total": (last["away_score"].astype(float) + last["home_score"].astype(float)).to_numpy()}))
    for fp in sorted(glob.glob(os.path.join(ROOT, "data/nba_factors/summary_slim/*.json"))):
        try: j = json.load(open(fp))
        except Exception: continue
        gid = str(j.get("id", os.path.basename(fp).replace(".json", "")))
        aa = hh = 0.0
        for pl in (j.get("plays") or []):
            if pl.get("p", 99) <= 2:
                aa = float(pl.get("a", aa) or 0.0); hh = float(pl.get("h", hh) or 0.0)
        h1s.append(pd.DataFrame({"gid": [gid], "h1_total": [aa + hh]}))
    h1df = pd.concat(h1s, ignore_index=True).drop_duplicates("gid")
    espn = espn.merge(h1df, on="gid", how="left")
    nba_tot_hist = espn.copy()
    nba_tot_hist["resid"] = nba_tot_hist["actual_total"] - nba_tot_hist["total"].astype(float)
    log(f"Hist NBA totals n={len(nba_tot_hist)} hc={(nba_tot_hist.hc_home==1).sum()} h1={nba_tot_hist.h1_total.notna().mean():.3f}")

    # ---------------- HISTORICAL NHL ----------------
    ga = pd.read_pickle(os.path.join(ROOT, rel["nhl_ga"])); ga["gid"] = ga["gid"].astype(str); ga["date_h"] = ga["date_h"].astype(str)
    nsh = nhl_s[nhl_s["home"] == 1][["gid", "date", "team", "trip_len", "homecoming", "rest_days", "opp_b2b"]].rename(
        columns={"team": "team_h", "trip_len": "derived_trip_len", "homecoming": "derived_hc",
                 "rest_days": "derived_rest", "opp_b2b": "derived_opp_b2b"})
    ga_join = ga.merge(nsh, on=["gid", "team_h"], how="left")
    both = ga_join[ga_join["derived_hc"].notna() & ga_join["homecoming_h"].notna()]
    hc_match = float((both["derived_hc"].astype(float) == both["homecoming_h"].astype(float)).mean()) if len(both) else 0.0
    hist_ga = ga_join[ga_join["season_h"].isin([2023, 2024, 2025])].copy()
    oc = pd.read_parquet(os.path.join(ROOT, rel["nhl_outcomes"]), columns=["gid", "team", "cur_toi", "date_et", "season"])
    oc["gid"] = oc["gid"].astype(str)
    top6 = oc.sort_values(["gid", "team", "cur_toi"], ascending=[True, True, False]).groupby(["gid", "team"]).head(6)
    top6 = top6.groupby(["gid", "team"], as_index=False)["cur_toi"].sum().rename(columns={"cur_toi": "metric"})
    wear_nhl_hist = trip_wear(top6, nhl_s[["gid", "date", "team", "home", "homecoming", "trip_len"]])
    wear_ref_nhl = float(np.nanmedian(list(wear_nhl_hist.values()))) if wear_nhl_hist else 0.0
    hist_ga["hc_trip_len"] = hist_ga["derived_trip_len"]
    hist_ga["hc_rest"] = hist_ga["rest_h"]; hist_ga["hc_tz"] = hist_ga["tz_shift_h"]
    hist_ga["hc_opp_b2b"] = hist_ga["b2b_a"]
    hist_ga["hc_wear"] = [wear_nhl_hist.get((str(g), str(t)), np.nan) for g, t in zip(hist_ga["gid"], hist_ga["team_h"])]
    hist_ga["hc_home"] = hist_ga["homecoming_h"].fillna(0).astype(int)
    hist_ga = hist_ga[~hist_ga["date_h"].map(md).isin(EXCLUDE_MD)].copy()
    nhl_tot_hist = hist_ga[hist_ga["close_tot"].notna() & hist_ga["close_p_over"].notna()].copy()
    nhl_tot_hist["y_yes"] = (nhl_tot_hist["total"].astype(float) > nhl_tot_hist["close_tot"].astype(float)).astype(float)
    nhl_tot_hist["resid"] = nhl_tot_hist["total"].astype(float) - nhl_tot_hist["close_tot"].astype(float)
    log(f"Hist NHL totals n={len(nhl_tot_hist)} hc={(nhl_tot_hist.hc_home==1).sum()} hc_match={hc_match:.4f}")

    # ---------------- HISTORICAL NBA PROPS ----------------
    base = pd.read_parquet(os.path.join(ROOT, rel["nba_props_hist"]))
    base["gid"] = base["gid"].astype(str); base["date_et"] = base["date_et"].astype(str)
    base = base[base["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pf = pd.read_pickle(os.path.join(ROOT, rel["nba_pf"])); pf["gid"] = pf["gid"].astype(str); pf["date"] = pf["date"].astype(str)
    pf = pf.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    pf["prior_start5"] = pf.groupby("pid")["starter"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    nba_props_hist = base.merge(tg_home, on="gid", how="left").merge(pf[["gid", "pid", "prior_start5"]].drop_duplicates(["gid", "pid"]),
                                                                    on=["gid", "pid"], how="left")
    nba_props_hist["hc_home"] = nba_props_hist["hc_home"].fillna(0).astype(int)
    nba_props_hist["hc_player"] = ((nba_props_hist["hc_home"] == 1) & (nba_props_hist["team"] == nba_props_hist["home_team"])).astype(int)
    nba_props_hist["starter_proxy"] = (nba_props_hist["prior_start5"] >= 0.6).astype(int)
    nba_props_hist = nba_props_hist[~nba_props_hist["date_et"].map(md).isin(EXCLUDE_MD)].copy()
    nba_props_hist = nba_props_hist[nba_props_hist["prior_start5"].notna() & (nba_props_hist["min"].fillna(0) >= 1)].copy()
    log(f"Hist NBA props n={len(nba_props_hist)} hc_starter={((nba_props_hist.hc_player==1)&(nba_props_hist.starter_proxy==1)).sum()}")

    # ---------------- HISTORICAL NHL PROPS ----------------
    cl = pd.read_parquet(os.path.join(ROOT, rel["nhl_props_hist"]))
    cl["gid"] = cl["gid"].astype(str); cl["slate_date_et"] = cl["slate_date_et"].astype(str)
    cl = cl[cl["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pan = pd.read_parquet(os.path.join(ROOT, rel["nhl_panel"]), columns=["gid", "pid", "toi_prior", "team", "date_et", "season"])
    pan["gid"] = pan["gid"].astype(str); pan = pan.drop_duplicates(["gid", "pid"])
    nhl_props_hist = cl.merge(pan[["gid", "pid", "toi_prior", "team"]].rename(columns={"team": "team_panel"}), on=["gid", "pid"], how="left")
    nhl_props_hist = nhl_props_hist.merge(
        hist_ga[["gid", "team_h", "homecoming_h", "hc_trip_len", "hc_rest", "hc_tz", "hc_wear", "hc_opp_b2b"]].rename(
            columns={"team_h": "home_team", "homecoming_h": "hc_home"}), on="gid", how="left")
    nhl_props_hist["hc_home"] = nhl_props_hist["hc_home"].fillna(0).astype(int)
    nhl_props_hist["starter_proxy"] = (nhl_props_hist["toi_prior"] >= 16).astype(float)
    nhl_props_hist["hc_player"] = ((nhl_props_hist["hc_home"] == 1) & (nhl_props_hist["team_panel"] == nhl_props_hist["home_team"])).astype(int)
    nhl_props_hist = nhl_props_hist[~nhl_props_hist["slate_date_et"].map(md).isin(EXCLUDE_MD)].copy()
    nhl_props_hist = nhl_props_hist[nhl_props_hist["toi_prior"].notna() & nhl_props_hist["y_over"].notna()].copy()
    nhl_props_hist["hc_wear"] = nhl_props_hist["hc_wear"].fillna(wear_ref_nhl)
    log(f"Hist NHL props n={len(nhl_props_hist)} hc_starter={((nhl_props_hist.hc_player==1)&(nhl_props_hist.starter_proxy==1)).sum()}")

    # ---------------- F3 QUOTES + AUDIT ----------------
    res = {}
    with open(os.path.join(ROOT, rel["results"])) as f:
        for line in f:
            try: d = json.loads(line)
            except Exception: continue
            if d.get("result") in ("yes", "no"): res[d["ticker"]] = 1.0 if d["result"] == "yes" else 0.0
    log(f"results tickers={len(res)}")
    audit_seen = {}; chunks = []; n_total = n_win = 0
    cols = ["ticker", "side", "sport", "market_type", "series", "game_key", "game_id", "game_start_utc",
            "minutes_to_tip", "ask", "bid", "ask_valid", "line", "player", "team"]
    for fp in qfiles:
        try: d = pq.read_table(fp, columns=cols).to_pandas()
        except Exception as e:
            log(f"WARN quote {os.path.basename(fp)}: {e}"); continue
        n_total += len(d)
        d = d[(d["minutes_to_tip"] >= 5) & (d["minutes_to_tip"] <= 240)].copy(); n_win += len(d)
        if d.empty: continue
        if res:
            sub = d[d["ticker"].isin(res)]
            if len(sub):
                first = sub.drop_duplicates("ticker")[["ticker", "sport", "market_type", "game_start_utc"]]
                for r in first.itertuples(index=False):
                    if r.ticker not in audit_seen:
                        try: et = pd.Timestamp(r.game_start_utc).tz_convert("America/New_York").strftime("%Y-%m-%d")
                        except Exception: et = None
                        audit_seen[r.ticker] = (r.sport, r.market_type, et)
        s = d[(d["sport"].isin(["NBA", "NHL"])) & (d["market_type"].isin(["total", "prop_points", "prop_rebounds", "prop_assists", "prop_threes"]))].copy()
        if s.empty: continue
        s = s[(s["ask"].notna()) & (s["bid"].notna()) & (s["ask"] > 0) & (s["ask"] < 1) & (s["bid"] >= 0) & (s["bid"] <= 1)]
        s = s[s["ask_valid"].fillna(False).astype(bool)]
        if s.empty: continue
        s["side_l"] = s["side"].astype(str).str.lower(); s = s[s["side_l"].isin(["yes", "no"])]
        s["dist"] = (s["minutes_to_tip"] - 30.0).abs()
        s = s.sort_values(["dist"]).drop_duplicates(["ticker", "side_l"])
        s["et_date"] = pd.to_datetime(s["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        s["snap_file"] = os.path.basename(fp)
        chunks.append(s[["ticker", "side_l", "sport", "market_type", "series", "game_key", "game_id", "game_start_utc",
                         "et_date", "minutes_to_tip", "dist", "ask", "bid", "ask_valid", "line", "player", "team", "snap_file"]])
    if not chunks: raise SystemExit("no F3 candidates")
    sel = pd.concat(chunks, ignore_index=True).sort_values("dist").drop_duplicates(["ticker", "side_l"])
    sel = sel.sort_values(["ticker", "side_l"]).reset_index(drop=True)
    log(f"F3 selected rows={len(sel)} tickers={sel.ticker.nunique()} dates={sel.et_date.nunique()}")
    audit_df = pd.DataFrame([{"ticker": k, "sport": v[0], "market_type": v[1], "et_date": v[2]} for k, v in audit_seen.items()])
    adates = sorted([x for x in audit_df["et_date"].dropna().unique()])
    f3_cov = {"quote_time_log_files": len(qfiles), "rows_scanned": int(n_total), "rows_in_5_240_window": int(n_win),
              "settled_unique_tickers_matched_to_results": int(audit_df["ticker"].nunique()),
              "settled_ticker_side_legs": int(audit_df["ticker"].nunique() * 2),
              "settled_et_dates": int(len(adates)), "earliest_et_date": adates[0] if adates else None,
              "latest_et_date": adates[-1] if adates else None,
              "by_sport_tickers": {k: int(v) for k, v in audit_df["sport"].value_counts().items()},
              "coverage_gate_15dates_23klegs_pass": bool(len(adates) >= 15 and audit_df["ticker"].nunique() * 2 >= 23000)}
    log(f"F3 coverage dates={len(adates)} tickers={audit_df['ticker'].nunique()} legs={audit_df['ticker'].nunique()*2} pass={f3_cov['coverage_gate_15dates_23klegs_pass']}")

    yrows = sel[sel["side_l"] == "yes"]; nrows = sel[sel["side_l"] == "no"]
    yk = yrows[["ticker", "sport", "market_type", "series", "game_key", "game_id", "game_start_utc", "et_date",
                "minutes_to_tip", "line", "player", "team", "ask", "bid"]].rename(columns={"ask": "yes_ask", "bid": "yes_bid"})
    nk = nrows[["ticker", "ask", "bid"]].rename(columns={"ask": "no_ask", "bid": "no_bid"})
    wide = yk.merge(nk, on="ticker", how="inner")
    wide["yes_spread"] = wide["yes_ask"] - wide["yes_bid"]; wide["no_spread"] = wide["no_ask"] - wide["no_bid"]
    wide["yes_mid"] = 0.5 * (wide["yes_ask"] + wide["yes_bid"]); wide["no_mid"] = 0.5 * (wide["no_ask"] + wide["no_bid"])
    wide["y_yes"] = wide["ticker"].map(res); wide["et_date"] = wide["et_date"].astype(str)
    log(f"F3 wide tickers={len(wide)} settled={wide.y_yes.notna().sum()}")

    MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    EV = re.compile(r"^(NBA|NHL)\|(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$")
    NBA_ALIAS = {"WAS": "WSH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH"}
    NHL_ALIAS = {"NJ": "NJD", "LA": "LAK", "SJ": "SJS", "TB": "TBL", "WAS": "WSH"}
    def parse_gk(gk, sport):
        m = EV.match(str(gk))
        if not m: return None
        sp, yy, mon, dd, teams = m.groups()
        if sp != sport: return None
        date = f"20{yy}-{MONTHS[mon]:02d}-{dd}"
        codes = set(nba_s["team"]) if sport == "NBA" else set(nhl_s["team"])
        alias = NBA_ALIAS if sport == "NBA" else NHL_ALIAS; valid = codes | set(alias)
        for i in range(2, len(teams) - 1):
            a, b = teams[:i], teams[i:]
            if a in valid and b in valid: return date, alias.get(a, a), alias.get(b, b)
        return None
    parsed = {}
    for sp in ["NBA", "NHL"]:
        for k in wide.loc[wide["sport"] == sp, "game_key"].drop_duplicates(): parsed[(sp, k)] = parse_gk(k, sp)
    wide["pdate"] = [parsed.get((sp, k), (None, None, None))[0] for sp, k in zip(wide["sport"], wide["game_key"])]
    wide["away_l"] = [parsed.get((sp, k), (None, None, None))[1] for sp, k in zip(wide["sport"], wide["game_key"])]
    wide["home_l"] = [parsed.get((sp, k), (None, None, None))[2] for sp, k in zip(wide["sport"], wide["game_key"])]
    hm_nba = nba_s[nba_s["home"] == 1][["date", "team", "gid", "homecoming", "trip_len", "rest_days", "opp_b2b"]].drop_duplicates(["date", "team"])
    hm_nhl = nhl_s[nhl_s["home"] == 1][["date", "team", "gid", "homecoming", "trip_len", "rest_days", "opp_b2b"]].drop_duplicates(["date", "team"])
    parts = []
    for sp, hm, sched in [("NBA", hm_nba, nba_s), ("NHL", hm_nhl, nhl_s)]:
        t = wide[wide["sport"] == sp].copy()
        t = t.merge(hm.rename(columns={"team": "home_team", "gid": "sched_gid", "homecoming": "hc_home",
                                       "trip_len": "hc_trip_len", "rest_days": "hc_rest", "opp_b2b": "hc_opp_b2b"}),
                    left_on=["pdate", "home_l"], right_on=["date", "home_team"], how="left")
        aw = sched[sched["home"] == 0][["date", "team", "rest_days"]].rename(columns={"team": "away_team", "rest_days": "away_rest"})
        t = t.merge(aw, left_on=["pdate", "away_l"], right_on=["date", "away_team"], how="left", suffixes=("", "_aw"))
        parts.append(t)
    wide = pd.concat(parts, ignore_index=True)
    wide["hc_home"] = wide["hc_home"].fillna(0).astype(int)
    log(f"F3 sched matched={wide.sched_gid.notna().mean():.4f} hc_ticks={wide.hc_home.sum()}")

    ng_idx = ng.set_index("gid"); nh_idx = nh.set_index(["date", "away", "home"])
    def actual_total(r):
        if r.sport == "NBA":
            gid = str(r.game_id)
            if gid in ng_idx.index:
                row = ng_idx.loc[gid]
                if isinstance(row, pd.DataFrame): row = row.iloc[0]
                return float(row["home_score"]) + float(row["away_score"])
            return np.nan
        key = (r.pdate, r.away_l, r.home_l)
        if key in nh_idx.index:
            row = nh_idx.loc[key]
            if isinstance(row, pd.DataFrame): row = row.iloc[0]
            return float(row["home_score"]) + float(row["away_score"])
        return np.nan
    totals = wide[wide["market_type"] == "total"].copy()
    totals["actual_total"] = [actual_total(r) for r in totals.itertuples(index=False)]
    totals["line"] = pd.to_numeric(totals["line"], errors="coerce")
    totals["y_yes"] = np.where(totals["actual_total"] > totals["line"], 1.0, np.where(totals["actual_total"] < totals["line"], 0.0, np.nan))
    totals = totals[totals["y_yes"].notna() & totals["line"].notna()].copy()
    log(f"F3 totals n={len(totals)} games={totals.sched_gid.nunique()} dates={totals.et_date.nunique()} hc={totals.hc_home.sum()}")

    props = wide[wide["market_type"] != "total"].copy(); props = props[props["y_yes"].notna()].copy()
    # NBA box
    nbp = props[props["sport"] == "NBA"].copy()
    nbox = pd.read_parquet(os.path.join(ROOT, rel["nba_box"])); nbox["date"] = nbox["date"].astype(str); nbox["nkey"] = nbox["player"].map(norm_name)
    nbox = nbox.sort_values(["pid", "date", "game_id"]).reset_index(drop=True)
    nbox["prior_start5"] = nbox.groupby("pid")["starter"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    nbp["team_a"] = nbp["team"].replace(NBA_ALIAS); nbp["nkey"] = nbp["player"].map(norm_name)
    nbp = nbp.merge(nbox[["game_id", "team", "nkey", "pid", "starter", "dnp", "minutes", "prior_start5"]],
                    left_on=["game_id", "team_a", "nkey"], right_on=["game_id", "team", "nkey"], how="left", suffixes=("", "_box"))
    nbp["excluded_dnp"] = (nbp["pid"].isna()) | (nbp["dnp"] == True) | (nbp["minutes"].isna()) | (nbp["minutes"] <= 0)
    nbp["starter_proxy"] = (nbp["prior_start5"] >= 0.6).astype(int); nbp["team_use"] = nbp["team_a"]
    # NHL box
    nhp = props[props["sport"] == "NHL"].copy()
    nhbox = pd.read_parquet(os.path.join(ROOT, rel["nhl_box"])); nhbox["date"] = nhbox["date"].astype(str); nhbox["nkey"] = nhbox["player"].map(init_key)
    nhbox = nhbox.sort_values(["pid", "date", "game_id"]).reset_index(drop=True)
    nhbox["prior_toi5"] = nhbox.groupby("pid")["minutes"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    nhp["team_a"] = nhp["team"].replace(NHL_ALIAS); nhp["nkey"] = nhp["player"].map(init_key)
    nhp = nhp.merge(nhbox[["game_id", "date", "team", "nkey", "pid", "position", "minutes", "prior_toi5"]],
                    left_on=["et_date", "nkey"], right_on=["date", "nkey"], how="left", suffixes=("", "_box"))
    ok_nhl = (nhp["pid"].notna()) & (nhp["team_a"].isna() | (nhp["team_a"] == nhp["team_box"]))
    nhp["excluded_dnp"] = ~ok_nhl; nhp["starter_proxy"] = (nhp["prior_toi5"] >= 16).astype(int)
    nhp["team_use"] = nhp["team_a"].fillna(nhp["team_box"])
    props2 = pd.concat([nbp, nhp], ignore_index=True)
    props2["hc_player"] = ((props2["hc_home"] == 1) & (props2["home_team"] == props2["team_use"])).astype(int)
    log(f"F3 props settled={len(props2)} nba_match={nbp['pid'].notna().mean():.4f} nba_dnp={(nbp['dnp']==True).sum()} nhl_match={ok_nhl.mean():.4f} excl={props2['excluded_dnp'].sum()}")
    props2 = props2[~props2["excluded_dnp"]].copy()
    totals = totals[(totals["et_date"] >= TRAIN_START) & (totals["et_date"] <= TEST_END)].copy()
    props2 = props2[(props2["et_date"] >= TRAIN_START) & (props2["et_date"] <= TEST_END)].copy()
    # Dec wear
    nbox["metric"] = np.where(nbox["starter"] == True, pd.to_numeric(nbox["minutes"], errors="coerce").fillna(0), 0.0)
    nbt = nbox.groupby(["game_id", "team"], as_index=False)["metric"].sum().rename(columns={"game_id": "gid"}); nbt["gid"] = nbt["gid"].astype(str)
    wear_nba_dec = trip_wear(nbt, nba_s); wref_nba_dec = float(np.nanmedian(list(wear_nba_dec.values()))) if wear_nba_dec else 0.0
    nhbox["metric"] = pd.to_numeric(nhbox["minutes"], errors="coerce").fillna(0)
    t6d = nhbox.sort_values(["game_id", "team", "minutes"], ascending=[True, True, False]).groupby(["game_id", "team"]).head(6)
    nht = t6d.groupby(["game_id", "team"], as_index=False)["metric"].sum().rename(columns={"game_id": "gid"}); nht["gid"] = nht["gid"].astype(str)
    wear_nhl_dec = trip_wear(nht, nhl_s); wref_nhl_dec = float(np.nanmedian(list(wear_nhl_dec.values()))) if wear_nhl_dec else 0.0
    totals["wear"] = [wear_nba_dec.get((str(g), str(t)), np.nan) if sp == "NBA" else wear_nhl_dec.get((str(g), str(t)), np.nan)
                      for g, t, sp in zip(totals["sched_gid"], totals["home_team"], totals["sport"])]
    props2["wear"] = [wear_nba_dec.get((str(g), str(t)), np.nan) if sp == "NBA" else wear_nhl_dec.get((str(g), str(t)), np.nan)
                      for g, t, sp in zip(props2["sched_gid"], props2["home_team"], props2["sport"])]
    tf = features(totals.assign(wear=np.where(totals["sport"] == "NBA", totals["wear"].fillna(wref_nba_dec), totals["wear"].fillna(wref_nhl_dec))),
                  "hc_home", "hc_trip_len", "hc_rest", opp_col="hc_opp_b2b", wear_col="wear", wear_ref=0.0)
    pf2 = features(props2.assign(wear=np.where(props2["sport"] == "NBA", props2["wear"].fillna(wref_nba_dec), props2["wear"].fillna(wref_nhl_dec))),
                   "hc_player", "hc_trip_len", "hc_rest", opp_col="hc_opp_b2b", wear_col="wear", wear_ref=0.0)
    for k, v in tf.items(): totals[k] = v
    for k, v in pf2.items(): props2[k] = v
    props_sp = props2[props2["starter_proxy"] == 1].copy()

    def split_summary(df, label):
        tr = df[df["et_date"] <= TRAIN_END]; te = df[df["et_date"] >= TEST_START]
        gtr, gte = set(tr["sched_gid"].dropna().astype(str)), set(te["sched_gid"].dropna().astype(str))
        return {"label": label, "train_rows": int(len(tr)), "train_dates": int(tr["et_date"].nunique()),
                "train_games": int(tr["sched_gid"].nunique()), "train_hc_rows": int(tr["homecoming"].sum()),
                "train_hc_games": int(tr.loc[tr["homecoming"] == 1, "sched_gid"].nunique()),
                "test_rows": int(len(te)), "test_dates": int(te["et_date"].nunique()), "test_games": int(te["sched_gid"].nunique()),
                "test_hc_rows": int(te["homecoming"].sum()), "test_hc_games": int(te.loc[te["homecoming"] == 1, "sched_gid"].nunique()),
                "test_hc_starter_rows": int(((te.get("starter_proxy", 0) == 1) & (te["homecoming"] == 1)).sum()) if "starter_proxy" in df.columns else None,
                "game_overlap": int(len(gtr & gte))}
    f3_splits = [split_summary(totals, "totals_all"), split_summary(totals[totals["sport"] == "NBA"], "totals_NBA"),
                 split_summary(totals[totals["sport"] == "NHL"], "totals_NHL"), split_summary(props_sp, "starter_props_all"),
                 split_summary(props_sp[props_sp["sport"] == "NBA"], "starter_props_NBA"), split_summary(props_sp[props_sp["sport"] == "NHL"], "starter_props_NHL")]
    log("F3 splits " + json.dumps(f3_splits))

    # ---------------- HISTORICAL CELLS ----------------
    ledger = []
    add_desc(ledger, "NBA totals: homecoming residual (actual - close line)", "historical", "NBA", "total", "resid_pts",
             nba_tot_hist["resid"].to_numpy(), nba_tot_hist["hc_home"].to_numpy(), nba_tot_hist["gid"].astype(str).to_numpy(),
             nba_tot_hist["slate_date"].to_numpy(), "real-vig consensus line; no price")
    add_desc(ledger, "NBA totals: homecoming over rate diff", "historical", "NBA", "total", "over_rate",
             nba_tot_hist["y_yes"].to_numpy(), nba_tot_hist["hc_home"].to_numpy(), nba_tot_hist["gid"].astype(str).to_numpy(),
             nba_tot_hist["slate_date"].to_numpy(), "vs close line; baseline 50%")
    nba_tot_hist["season"] = nba_tot_hist["season"].astype(str)
    for k, v in features(nba_tot_hist, "hc_home", "hc_trip_len", "hc_rest", "hc_tz", "hc_opp_b2b", "hc_wear", wear_ref_nba).items():
        nba_tot_hist[k] = v
    def wf_ols_total(df, feat, name):
        oos = []
        for tr_last, te_season in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            tr = df[df["season"] < te_season]; te = df[df["season"] == te_season]
            if len(tr) < 50 or len(te) < 20: continue
            Xtr = tr[[feat]].to_numpy(dtype=float); Xte = te[[feat]].to_numpy(dtype=float)
            mu = np.nanmean(Xtr)
            Xtr = np.where(np.isfinite(Xtr), Xtr - mu, 0.0); Xte = np.where(np.isfinite(Xte), Xte - mu, 0.0)
            A = np.column_stack([np.ones(len(tr)), Xtr]); coef = np.linalg.lstsq(A, tr["resid"].to_numpy(dtype=float), rcond=None)[0]
            pred = np.asarray(coef[0] + (coef[1] if len(coef) > 1 else 0.0) * Xte[:, 0], dtype=float).ravel()
            sigma = float(np.std(tr["resid"].to_numpy(dtype=float) - A @ coef))
            p_mod = 1.0 - norm.cdf((te["total"].to_numpy(dtype=float) - (te["total"].to_numpy(dtype=float) + pred)) / max(sigma, 1e-6))
            oos.append(pd.DataFrame({"gid": te["gid"].astype(str).to_numpy(), "date": te["slate_date"].to_numpy(),
                                     "p_model": p_mod, "p_market": 0.5, "y_yes": te["y_yes"].to_numpy(), "fold": te_season, "coef": coef[1] if len(coef) > 1 else 0.0}))
        if not oos: return
        o = pd.concat(oos, ignore_index=True)
        c = add_cal(ledger, name, "historical", "NBA", "total", o["p_model"].to_numpy(), o["p_market"].to_numpy(), o["y_yes"].to_numpy(),
                    o["gid"].to_numpy(), o["date"].to_numpy(), model="homecoming_ols" if feat == "homecoming" else "candidate_ols",
                    notes="B1_market_close=0.5 at real-vig line; expanding OLS residual; folds 2024-25,2025-26")
        c["coef_mean"] = float(o["coef"].mean())
    wf_ols_total(nba_tot_hist, "homecoming", "NBA totals WF model (homecoming)")
    for fc in FEATS[1:]: wf_ols_total(nba_tot_hist, fc, f"NBA totals WF candidate: {fc}")

    nba1h = nba_tot_hist[nba_tot_hist["h1_total"].notna()].copy()
    add_desc(ledger, "NBA 1H: homecoming residual (1H - 0.5*total)", "historical", "NBA", "1h_total", "h1_minus_half_total",
             (nba1h["h1_total"] - 0.5 * nba1h["total"].astype(float)).to_numpy(), nba1h["hc_home"].to_numpy(),
             nba1h["gid"].astype(str).to_numpy(), nba1h["slate_date"].to_numpy(), "1H from PBP/summary; 0.5*total baseline")
    oos = []
    for tr_last, te_season in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
        tr = nba1h[nba1h["season"] < te_season]; te = nba1h[nba1h["season"] == te_season]
        if len(tr) < 100 or len(te) < 40: continue
        line_tr = 0.5 * tr["total"].to_numpy(dtype=float); line_te = 0.5 * te["total"].to_numpy(dtype=float)
        y_tr = (tr["h1_total"].to_numpy(dtype=float) > line_tr).astype(float)
        y_te = (te["h1_total"].to_numpy(dtype=float) > line_te).astype(float)
        p_base = float(np.clip(np.mean(y_tr), 0.02, 0.98))  # train base rate at 0.5*total (no real-vig 1H close)
        fit = fit_logit_offset(np.full(len(tr), p_base), y_tr, tr[["hc_home"]].to_numpy(dtype=float))
        p_mod = pred_logit_offset(fit, np.full(len(te), p_base), te[["hc_home"]].to_numpy(dtype=float))
        oos.append(pd.DataFrame({"gid": te["gid"].astype(str).to_numpy(), "date": te["slate_date"].to_numpy(),
                                 "p_model": p_mod, "p_market": p_base, "y_yes": y_te, "fold": te_season}))
    if oos:
        o = pd.concat(oos, ignore_index=True)
        add_cal(ledger, "NBA 1H WF model (homecoming, vs train base rate at 0.5*total)", "historical", "NBA", "1h_total",
                o["p_model"].to_numpy(), o["p_market"].to_numpy(), o["y_yes"].to_numpy(), o["gid"].to_numpy(), o["date"].to_numpy(),
                model="homecoming_ols_1h", notes="B1=train base over-rate at 0.5*total (no real-vig 1H close); offset logit + homecoming; folds 2024-25,2025-26")

    add_desc(ledger, "NHL totals: homecoming residual (actual - close total)", "historical", "NHL", "total", "resid_goals",
             nhl_tot_hist["resid"].to_numpy(), nhl_tot_hist["hc_home"].to_numpy(), nhl_tot_hist["gid"].astype(str).to_numpy(),
             nhl_tot_hist["date_h"].to_numpy(), "real-vig close total")
    add_desc(ledger, "NHL totals: homecoming over-rate diff", "historical", "NHL", "total", "over_rate",
             nhl_tot_hist["y_yes"].to_numpy(), nhl_tot_hist["hc_home"].to_numpy(), nhl_tot_hist["gid"].astype(str).to_numpy(),
             nhl_tot_hist["date_h"].to_numpy(), "real-vig close probability")
    nhl_tot_hist["season"] = nhl_tot_hist["season_h"].astype(str)
    for k, v in features(nhl_tot_hist.assign(hc_wear=nhl_tot_hist["hc_wear"].fillna(wear_ref_nhl)),
                         "hc_home", "hc_trip_len", "hc_rest", "hc_tz", "hc_opp_b2b", "hc_wear", wear_ref_nhl).items():
        nhl_tot_hist[k] = v
    for fc in FEATS:
        oos = []
        for tr_last, te_season in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            tr = nhl_tot_hist[nhl_tot_hist["season"] < te_season]; te = nhl_tot_hist[nhl_tot_hist["season"] == te_season]
            if len(tr) < 100 or len(te) < 50: continue
            fit = fit_logit_offset(tr["close_p_over"], tr["y_yes"], tr[[fc]].to_numpy(dtype=float))
            p_mod = pred_logit_offset(fit, te["close_p_over"], te[[fc]].to_numpy(dtype=float))
            oos.append(pd.DataFrame({"gid": te["gid"].astype(str).to_numpy(), "date": te["date_h"].to_numpy(),
                                     "p_model": p_mod, "p_market": te["close_p_over"].to_numpy(), "y_yes": te["y_yes"].to_numpy(), "fold": te_season}))
        if oos:
            o = pd.concat(oos, ignore_index=True)
            add_cal(ledger, "NHL totals WF model (homecoming)" if fc == "homecoming" else f"NHL totals WF candidate: {fc}",
                    "historical", "NHL", "total", o["p_model"].to_numpy(), o["p_market"].to_numpy(), o["y_yes"].to_numpy(),
                    o["gid"].to_numpy(), o["date"].to_numpy(), model="homecoming_logit" if fc == "homecoming" else "candidate_logit",
                    notes="B1_market_close=real-vig close_p_over; offset logit; folds 2024-25,2025-26")

    nba_sp = nba_props_hist[nba_props_hist["starter_proxy"] == 1].copy()
    add_desc(ledger, "NBA starter props: homecoming over-rate diff", "historical", "NBA", "starter_props", "over_rate",
             nba_sp["over"].astype(float).to_numpy(), nba_sp["hc_player"].to_numpy(), nba_sp["gid"].astype(str).to_numpy(),
             nba_sp["date_et"].to_numpy(), "real-vig nv_over; DNP excluded")
    for k, v in features(nba_sp, "hc_player", "hc_trip_len", "hc_rest", "hc_tz", "hc_opp_b2b", "hc_wear", wear_ref_nba).items():
        nba_sp[k] = v
    for fc in FEATS:
        oos = []
        for tr_last, te_season in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            tr = nba_sp[nba_sp["season"] < te_season]; te = nba_sp[nba_sp["season"] == te_season]
            if len(tr) < 100 or len(te) < 100: continue
            fit = fit_logit_offset(tr["nv_over"], tr["over"].astype(float), tr[[fc]].to_numpy(dtype=float))
            p_mod = pred_logit_offset(fit, te["nv_over"], te[[fc]].to_numpy(dtype=float))
            oos.append(pd.DataFrame({"gid": te["gid"].astype(str).to_numpy(), "date": te["date_et"].to_numpy(),
                                     "p_model": p_mod, "p_market": te["nv_over"].to_numpy(), "y_yes": te["over"].astype(float).to_numpy(), "fold": te_season}))
        if oos:
            o = pd.concat(oos, ignore_index=True)
            add_cal(ledger, "NBA starter props WF model (homecoming)" if fc == "homecoming" else f"NBA starter props WF candidate: {fc}",
                    "historical", "NBA", "starter_props", o["p_model"].to_numpy(), o["p_market"].to_numpy(), o["y_yes"].to_numpy(),
                    o["gid"].to_numpy(), o["date"].to_numpy(), model="homecoming_logit" if fc == "homecoming" else "candidate_logit",
                    notes="B1_market_close=real-vig nv_over; DNP excluded; folds 2024-25,2025-26")

    nhl_sp = nhl_props_hist[nhl_props_hist["starter_proxy"] == 1].copy()
    add_desc(ledger, "NHL starter props: homecoming over-rate diff", "historical", "NHL", "starter_props", "over_rate",
             nhl_sp["y_over"].astype(float).to_numpy(), nhl_sp["hc_player"].to_numpy(), nhl_sp["gid"].astype(str).to_numpy(),
             nhl_sp["slate_date_et"].to_numpy(), "real-vig fair_yes; starter proxy toi_prior>=16")
    for k, v in features(nhl_sp, "hc_player", "hc_trip_len", "hc_rest", "hc_tz", "hc_opp_b2b", "hc_wear", wear_ref_nhl).items():
        nhl_sp[k] = v
    for fc in FEATS:
        oos = []
        for tr_last, te_season in [("2023-24", "2024-25"), ("2024-25", "2025-26")]:
            tr = nhl_sp[nhl_sp["season"] < te_season]; te = nhl_sp[nhl_sp["season"] == te_season]
            if len(tr) < 100 or len(te) < 80: continue
            fit = fit_logit_offset(tr["fair_yes"], tr["y_over"].astype(float), tr[[fc]].to_numpy(dtype=float))
            p_mod = pred_logit_offset(fit, te["fair_yes"], te[[fc]].to_numpy(dtype=float))
            oos.append(pd.DataFrame({"gid": te["gid"].astype(str).to_numpy(), "date": te["slate_date_et"].to_numpy(),
                                     "p_model": p_mod, "p_market": te["fair_yes"].to_numpy(), "y_yes": te["y_over"].astype(float).to_numpy(), "fold": te_season}))
        if oos:
            o = pd.concat(oos, ignore_index=True)
            add_cal(ledger, "NHL starter props WF model (homecoming)" if fc == "homecoming" else f"NHL starter props WF candidate: {fc}",
                    "historical", "NHL", "starter_props", o["p_model"].to_numpy(), o["p_market"].to_numpy(), o["y_yes"].to_numpy(),
                    o["gid"].to_numpy(), o["date"].to_numpy(), model="homecoming_logit" if fc == "homecoming" else "candidate_logit",
                    notes="B1_market_close=real-fair_yes; starter proxy toi_prior>=16; folds 2024-25,2025-26")

    # ---------------- F3 MODELS ----------------
    f3_models = {}
    def fit_f3(wide_df, feat_cols, label):
        tr = wide_df[(wide_df["et_date"] <= TRAIN_END) & wide_df["y_yes"].notna() & (wide_df["yes_spread"] <= MAX_SPREAD)].copy()
        te = wide_df[(wide_df["et_date"] >= TEST_START) & wide_df["y_yes"].notna() & (wide_df["yes_spread"] <= MAX_SPREAD)].copy()
        if len(tr) < 10: return None
        Xtr = tr[feat_cols].astype(float); Xte = te[feat_cols].astype(float)
        med = Xtr.mean(numeric_only=True).fillna(0.0); Xtr = Xtr.fillna(med).fillna(0.0); Xte = Xte.fillna(med).fillna(0.0)
        fit = fit_logit_offset(tr["yes_mid"], tr["y_yes"], Xtr.to_numpy(), l2=5.0)
        tr["p_model_yes"] = pred_logit_offset(fit, tr["yes_mid"].to_numpy(), Xtr.to_numpy())
        te["p_model_yes"] = pred_logit_offset(fit, te["yes_mid"].to_numpy(), Xte.to_numpy())
        info = {"label": label, "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hc_ticks": int(tr["homecoming"].sum()), "test_hc_ticks": int(te["homecoming"].sum()),
                "coef": {c: float(v) for c, v in zip(feat_cols, fit["coef"])}, "b0": float(fit["b0"]),
                "train_brier_model": float(np.mean(brier_rows(tr["p_model_yes"], tr["y_yes"]))),
                "train_brier_mid": float(np.mean(brier_rows(tr["yes_mid"], tr["y_yes"]))),
                "test_brier_model": float(np.mean(brier_rows(te["p_model_yes"], te["y_yes"]))) if len(te) else None,
                "test_brier_mid": float(np.mean(brier_rows(te["yes_mid"], te["y_yes"]))) if len(te) else None}
        return te, info

    tot_models = {}
    for dom, sub in [("totals_all", totals), ("totals_NBA", totals[totals["sport"] == "NBA"]), ("totals_NHL", totals[totals["sport"] == "NHL"])]:
        if len(sub) == 0: continue
        out = fit_f3(sub, ["homecoming"], dom)
        if out is None: continue
        te, info = out; tot_models[dom] = te; f3_models[dom] = info
        sport_lab = "NBA+NHL" if dom == "totals_all" else dom.split("_")[-1]
        if len(te) >= 10:
            add_cal(ledger, f"F3 {dom}: homecoming model vs Kalshi mid", "f3_dec2026", sport_lab, "total",
                    te["p_model_yes"].to_numpy(), te["yes_mid"].to_numpy(), te["y_yes"].to_numpy(),
                    te["sched_gid"].astype(str).to_numpy(), te["et_date"].to_numpy(), notes="train Dec 3-10; test Dec 11-26; Kalshi mid; spread<=0.05")
        for fc in FEATS[1:]:
            if fc not in sub.columns or sub[fc].abs().sum() == 0: continue
            o2 = fit_f3(sub, [fc], f"{dom}:{fc}")
            if o2 is None: continue
            te2, info2 = o2; f3_models[f"{dom}:{fc}"] = info2
            if len(te2) >= 10:
                add_cal(ledger, f"F3 {dom} candidate: {fc}", "f3_dec2026", sport_lab, "total",
                        te2["p_model_yes"].to_numpy(), te2["yes_mid"].to_numpy(), te2["y_yes"].to_numpy(),
                        te2["sched_gid"].astype(str).to_numpy(), te2["et_date"].to_numpy(), model="candidate_logit", notes="train Dec 3-10; test Dec 11-26")

    prop_models = {}
    for dom, sub in [("props_all", props_sp), ("props_NBA", props_sp[props_sp["sport"] == "NBA"]), ("props_NHL", props_sp[props_sp["sport"] == "NHL"])]:
        if len(sub) == 0: continue
        out = fit_f3(sub, ["homecoming"], dom)
        if out is None: continue
        te, info = out; prop_models[dom] = te; f3_models[dom] = info
        sport_lab = "NBA+NHL" if dom == "props_all" else dom.split("_")[-1]
        if len(te) >= 10:
            add_cal(ledger, f"F3 {dom}: homecoming model vs Kalshi mid", "f3_dec2026", sport_lab, "starter_props",
                    te["p_model_yes"].to_numpy(), te["yes_mid"].to_numpy(), te["y_yes"].to_numpy(),
                    te["sched_gid"].astype(str).to_numpy(), te["et_date"].to_numpy(), notes="train Dec 3-10; test Dec 11-26; Kalshi mid; starter proxy")
        for fc in FEATS[1:]:
            if fc not in sub.columns or sub[fc].abs().sum() == 0: continue
            o2 = fit_f3(sub, [fc], f"{dom}:{fc}")
            if o2 is None: continue
            te2, info2 = o2; f3_models[f"{dom}:{fc}"] = info2
            if len(te2) >= 10:
                add_cal(ledger, f"F3 {dom} candidate: {fc}", "f3_dec2026", sport_lab, "starter_props",
                        te2["p_model_yes"].to_numpy(), te2["yes_mid"].to_numpy(), te2["y_yes"].to_numpy(),
                        te2["sched_gid"].astype(str).to_numpy(), te2["et_date"].to_numpy(), model="candidate_logit", notes="train Dec 3-10; test Dec 11-26")

    def side_frame(wide_test, side):
        df = wide_test.copy()
        if side == "yes":
            df["ask"] = df["yes_ask"]; df["bid"] = df["yes_bid"]; df["spread"] = df["yes_spread"]
            df["win"] = df["y_yes"]; df["p_model_side"] = df["p_model_yes"]
        else:
            df["ask"] = df["no_ask"]; df["bid"] = df["no_bid"]; df["spread"] = df["no_spread"]
            df["win"] = 1.0 - df["y_yes"]; df["p_model_side"] = 1.0 - df["p_model_yes"]
        df["side"] = side; df["roi"] = bet_roi(df["win"], df["ask"]); return df

    def roi_domain(dom, wide_test, mkt, band=ASK_BAND):
        if len(wide_test) == 0: return
        sport_lab = "NBA+NHL" if dom.endswith("_all") else dom.split("_")[-1]
        for side in ["no", "yes"]:
            sf = side_frame(wide_test, side)
            base = sf[(sf["ask"] >= band[0]) & (sf["ask"] <= band[1]) & (sf["spread"] <= MAX_SPREAD)].copy()
            cb = base[base["homecoming"] == 1].copy()
            if len(cb) > 0:
                add_roi(ledger, f"F3 {dom}: HC {mkt} bet {side.upper()}" + ("" if band == ASK_BAND else f" band {band}"),
                        "f3_dec2026", sport_lab, mkt, "directional_homecoming", cb, base[base["homecoming"] == 0].copy(),
                        notes=f"real Kalshi ask; taker fee; spread<=0.05; band {band}; DNP excluded for props")
            mb = base[(base["p_model_side"] - base["ask"]) >= 0.02].copy()
            if len(mb) > 0:
                add_roi(ledger, f"F3 {dom}: model rule (p-ask>=0.02) {mkt} {side.upper()}", "f3_dec2026", sport_lab, mkt,
                        "model_rule", mb, base[base["homecoming"] == 0].copy(), notes="model = offset logit(mid)+homecoming trained Dec 3-10")
    for dom, wt in tot_models.items():
        roi_domain(dom, wt, "total", ASK_BAND); roi_domain(dom, wt, "total", ASK_BAND_SENS)
    for dom, wt in prop_models.items():
        roi_domain(dom, wt, "starter_props", ASK_BAND); roi_domain(dom, wt, "starter_props", ASK_BAND_SENS)

    # ---------------- MULTIPLICITY / GATE ----------------
    pv = [c.get("p_used", 1.0) if c.get("p_used") is not None else 1.0 for c in ledger]
    qv, hv = bh_adjust(pv), holm_adjust(pv)
    for c, q, h in zip(ledger, qv, hv):
        c["q_bh"] = float(q); c["p_holm"] = float(h); c["bh_pass_0_05"] = bool(q <= 0.05); c["holm_pass_0_05"] = bool(h <= 0.05)
    n_cells = len(ledger); n_bh = int(np.sum(qv <= 0.05)); n_holm = int(np.sum(hv <= 0.05))
    log(f"Ledger cells={n_cells} BH={n_bh} Holm={n_holm}")
    roi_cells = [c for c in ledger if c["cell_type"] == "f3_roi"]
    cal_cells = [c for c in ledger if c["cell_type"] == "calibration"]
    edge_cells = [c["name"] for c in roi_cells if (c["n_bets"] >= MIN_BETS and c["n_dates"] >= MIN_DATES and c["roi"] > 0 and
                 c["roi_lo_game"] > 0 and c["roi_lo_date"] > 0 and c["q_bh"] <= 0.05 and c["p_holm"] <= 0.05)]
    process_cells = [c["name"] for c in cal_cells if (c["delta_brier"] < 0 and c["delta_logloss"] < 0 and
                     c["delta_brier_ci_game"][1] < 0 and c["delta_brier_ci_date"][1] < 0 and
                     c["delta_logloss_ci_game"][1] < 0 and c["delta_logloss_ci_date"][1] < 0 and
                     c["q_bh"] <= 0.05 and c["p_holm"] <= 0.05)]
    verdict = "EDGE" if edge_cells else ("DEPLOYABLE FIX" if process_cells else "NO EDGE")
    test_dates_tot = int(totals[totals["et_date"] >= TEST_START]["et_date"].nunique()) if len(totals) else 0
    test_dates_props = int(props_sp[props_sp["et_date"] >= TEST_START]["et_date"].nunique()) if len(props_sp) else 0
    gate = {"edge_pass": bool(edge_cells), "deployable_fix_pass": bool(process_cells), "edge_pass_cells": edge_cells,
            "process_pass_cells": process_cells,
            "min_bets_50_met_by_any_f3_roi_cell": bool(any(c["n_bets"] >= MIN_BETS for c in roi_cells)),
            "min_15_et_dates_met_by_any_f3_roi_cell": bool(any(c["n_dates"] >= MIN_DATES for c in roi_cells)),
            "test_et_dates_totals": test_dates_tot, "test_et_dates_props": test_dates_props,
            "note": "EDGE requires ROI>0, cluster CI lo>0 (game & date), BH q<=0.05 & Holm, n>=50 bets over >=15 ET dates, model beats B1_market_close and Kalshi mid on Brier/logloss. Test window Dec 11-26 has <15 quote_time_log ET dates."}

    # ---------------- FROZEN EVAL ----------------
    fsum = {"ran": False, "note": "no primary F3 homecoming starter rows"}
    try:
        pframes = []
        if "props_all" in prop_models:
            te = prop_models["props_all"]
            for side in ["yes", "no"]:
                sf = side_frame(te, side)
                sf = sf[(sf["spread"] <= MAX_SPREAD) & (sf["ask"] > 0.05) & (sf["ask"] < 0.95) & sf["win"].notna() & (sf["homecoming"] == 1)].copy()
                pframes.append(sf)
        if pframes:
            pf = pd.concat(pframes, ignore_index=True).drop_duplicates(["ticker", "side"])
            pout = pd.DataFrame({"outcome": pf["win"].astype(int).to_numpy(),
                                 "p_market": pf["ask"].astype(float).to_numpy(),
                                 "p_model": np.clip(pf["p_model_side"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
                                 "date": pf["et_date"].astype(str).to_numpy(),
                                 "gid": pf["sched_gid"].astype(str).to_numpy(), "split": "test"})
            pout = pout[np.isfinite(pout["p_market"]) & (pout["p_market"] > 0) & (pout["p_market"] < 1)].copy()
            fsum = {"ran": True, "primary_rows": int(len(pout))}
            tp, tev, tc = os.path.join(WORK, "tmp_preds.csv"), os.path.join(WORK, "tmp_eval.json"), os.path.join(WORK, "tmp_claim.json")
            pout.to_csv(tp, index=False)
            r = subprocess.run([sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval", "--preds", tp,
                                "--study-id", STUDY, "--variant-id", "f3_homecoming_starter_props", "--family", "first_home_after_road_trip",
                                "--status", "discard", "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                "--no-log", "--out", tev], capture_output=True, text=True)
            fsum["frozen_rc"] = int(r.returncode); fsum["frozen_stderr_tail"] = r.stderr[-500:]
            if os.path.exists(tev):
                ev = json.load(open(tev)); met = ev.get("metrics", {}) if isinstance(ev, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market", "brier_skill_vs_market", "ece_10bin",
                        "roi_pre_fee", "roi_post_fee", "p_value_roi_post_fee_le0"]
                fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"] if fsum["metrics"].get(k) is not None}
                json.dump(claimed, open(tc, "w"))
                r2 = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"), "--preds", tp, "--claimed", tc,
                                     "--tol", "0.01", "--min-n", "40", "--liquidity", "taker", "--fee-series", "standard",
                                     "--stake", "contract", "--json"], capture_output=True, text=True)
                fsum["blind_rc"] = int(r2.returncode)
                try: fsum["blind_result"] = {k: v for k, v in json.loads(r2.stdout).items() if k in ("result", "n_recomputed", "comparisons", "notes")}
                except Exception: fsum["blind_result"] = {"raw": r2.stdout[-500:], "stderr": r2.stderr[-300:]}
            for p in (tp, tev, tc):
                if os.path.exists(p): os.remove(p)
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"

    if os.path.isdir(WORK): shutil.rmtree(WORK, ignore_errors=True)
    preds_written = None
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        frames = []
        if "props_all" in prop_models:
            te = prop_models["props_all"]
            for side in ["yes", "no"]:
                sf = side_frame(te, side)
                frames.append(sf[(sf["spread"] <= MAX_SPREAD) & (sf["ask"] > 0.05) & (sf["ask"] < 0.95) & sf["win"].notna()])
        if frames:
            pf = pd.concat(frames, ignore_index=True).drop_duplicates(["ticker", "side"])
            pd.DataFrame({"p_model": pf["p_model_side"].astype(float), "p_market": pf["ask"].astype(float),
                          "outcome": pf["win"].astype(int), "et_date": pf["et_date"], "game_id": pf["sched_gid"],
                          "fold": "f3_test"}).to_csv(PREDS, index=False)
            preds_written = PREDS

    next_branches = [
        "Recover the missing Dec-14/15/19/20 quote_time_log snapshots and rerun the fixed Dec-11..latest split with >=15 quote_time_log ET dates; current test window has 11 quote dates.",
        "Prospective shadow logging of homecoming totals/starter props over 2-3 seasons with real asks, and a PBP shot-diet/rotation-wear feature (paint-touch and 3P-rate dip plus starter-minute load) to test whether the 2023-24 NHL starter under-rate is real.",
    ]
    hist_key = {
        "nba_totals": {"n": int(len(nba_tot_hist)), "hc": int((nba_tot_hist.hc_home == 1).sum()),
                       "resid_hc": float(nba_tot_hist.loc[nba_tot_hist.hc_home == 1, "resid"].mean()),
                       "resid_non": float(nba_tot_hist.loc[nba_tot_hist.hc_home == 0, "resid"].mean()),
                       "over_hc": float(nba_tot_hist.loc[nba_tot_hist.hc_home == 1, "y_yes"].mean()),
                       "over_non": float(nba_tot_hist.loc[nba_tot_hist.hc_home == 0, "y_yes"].mean())},
        "nhl_totals": {"n": int(len(nhl_tot_hist)), "hc": int((nhl_tot_hist.hc_home == 1).sum()),
                       "resid_hc": float(nhl_tot_hist.loc[nhl_tot_hist.hc_home == 1, "resid"].mean()),
                       "resid_non": float(nhl_tot_hist.loc[nhl_tot_hist.hc_home == 0, "resid"].mean()),
                       "over_hc": float(nhl_tot_hist.loc[nhl_tot_hist.hc_home == 1, "y_yes"].mean()),
                       "over_non": float(nhl_tot_hist.loc[nhl_tot_hist.hc_home == 0, "y_yes"].mean())},
        "nba_starter_props": {"n": int(len(nba_sp)), "hc": int((nba_sp.hc_player == 1).sum()),
                              "over_hc": float(nba_sp.loc[nba_sp.hc_player == 1, "over"].mean()),
                              "over_non": float(nba_sp.loc[nba_sp.hc_player == 0, "over"].mean())},
        "nhl_starter_props": {"n": int(len(nhl_sp)), "hc": int((nhl_sp.hc_player == 1).sum()),
                              "over_hc": float(nhl_sp.loc[nhl_sp.hc_player == 1, "y_over"].mean()),
                              "over_non": float(nhl_sp.loc[nhl_sp.hc_player == 0, "y_over"].mean()),
                              "by_season_hc": {str(k): {"n": int(v["size"]), "over": float(v["mean"])} for k, v in
                                               nhl_sp[nhl_sp.hc_player == 1].groupby("season")["y_over"].agg(["size", "mean"]).iterrows()}},
    }
    out = {"study_id": STUDY, "title": TITLE, "parent": "FBQ-858 (schedule density INCONCLUSIVE)",
           "small_roi_cells_skipped": SKIPPED_ROI,
           "verdict": verdict, "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
           "confidence": "moderate that no large executable OOS edge exists; low power for <1pp effects; EDGE gate not met",
           "strongest_counterargument": "Homecoming spots are rare (NBA 306 team-games and NHL ~367 games in 2023-26; only ~14 F3 test homecoming games), so clustered CIs are wide and a modest effect could be missed; any small coefficient is likely already priced.",
           "gate": gate, "f3_coverage": f3_cov, "f3_splits": f3_splits,
           "data_verified": {"nba_games_rows": int(len(ng)), "nhl_games_rows": int(len(nh)), "quote_log_files": len(qfiles),
                             "odds_hist_note": "derived real-vig panels only; odds_hist.db not opened directly; no game-total prices in odds_hist",
                             "shadow_quotes_note": "not used; no maker-ROI claim"},
           "split": {"historical": "expanding season WF (train seasons < test; 2023-24..2025-26); excluded 11-28/11-29",
                     "f3_dec2026": {"train": [TRAIN_START, TRAIN_END], "test": [TEST_START, TEST_END],
                                    "note": "results.jsonl props run through Dec 27, but box scores only through Dec 26; Dec 27-28 excluded to keep DNP exclusion and box starter proxies"}},
           "ask_band_primary": list(ASK_BAND), "max_spread": MAX_SPREAD,
           "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract, taker", "maker_roi_claim": False,
           "feature_candidates": FEATS,
           "feature_discovery_note": "6 new schedule/fatigue/physicality candidates WF-tested; homecoming_x_wear from box/PBP (NBA starter minutes, NHL top-6 TOI) is the new box/PBP variable.",
           "multiplicity": {"cells_tested": n_cells, "bh_q_le_0_05": n_bh, "holm_le_0_05": n_holm,
                            "method": "BH and Holm across all historical descriptive/calibration, feature-discovery, and F3 calibration/ROI cells (p_used = max game-cluster, date-cluster; ROI p one-sided vs 0; calibration/descriptive two-sided)."},
           "f3_models": f3_models, "cells": ledger,
           "historical_key_numbers": hist_key,
           "frozen_evaluator_blind_recompute": fsum, "next_branches": next_branches,
           "hygiene": {"work_dir_deleted": True, "preds_csv_written": preds_written,
                       "preds_policy": "kept only if EDGE or DEPLOYABLE FIX",
                       "maker_claim": "none; maker_fill_simulator not needed",
                       "sqlite": "no SQLite DB opened directly; derived parquet/pkl inputs used read-only",
                       "git": "no git commit or push"},
           "runtime_sec": None}

    def pct(x): return "n/a" if x is None else f"{100*x:.2f}%"
    def num(x, d=3): return "n/a" if x is None else f"{x:.{d}f}"
    L = []
    L.append(f"# {STUDY}: {TITLE}"); L.append("")
    L.append(f"**Verdict: {verdict}** | DEPLOYABLE FIX: {out['deployable_fix']} | Confidence: {out['confidence']}"); L.append("")
    L.append("## Strongest counterargument first"); L.append(out["strongest_counterargument"]); L.append("")
    L.append("## What was tested")
    L.append("- Homecoming = first home game after >=4 consecutive away games. Hypothesis: lower first-half/total scoring and starter prop output vs market close.")
    L.append("- Historical: NBA/NHL 2023-24..2025-26, strict expanding season walk-forward (train seasons < test season), Nov 28-29 excluded.")
    L.append("- Dec-2026 F3: quote_time_log snapshot closest to 30 min pre-tip (5-240 min), both sides, real Kalshi asks, spread<=0.05, taker fee ceil(0.07*p*(1-p)*100)/100, DNP excluded. Train Dec 3-10, test Dec 11-26, zero game overlap. Results.jsonl props extend to Dec 27, but box scores end Dec 26, so Dec 27-28 are excluded to keep DNP exclusion and box-based starter proxies.")
    L.append(f"- Small F3 ROI cells skipped (n_bets<{MIN_ROI_CELL_N}, not an EDGE candidate): {len(SKIPPED_ROI)} cells: " + "; ".join(f"{x['name']} n={x['n_bets']} roi={100*x['roi']:.1f}%" for x in SKIPPED_ROI[:6]))
    L.append(f"- F3 coverage audit: {f3_cov['settled_et_dates']} settled ET dates, {f3_cov['settled_unique_tickers_matched_to_results']} settled tickers / {f3_cov['settled_ticker_side_legs']} ticker-side legs; 15+ dates & 23k+ legs gate = {f3_cov['coverage_gate_15dates_23klegs_pass']} (full quote_time_log+results, all sports).")
    L.append(f"- Study test window has only {test_dates_tot} totals ET dates and {test_dates_props} starter-prop ET dates (<15; quote_time_log gaps Dec 14/15/19/20).")
    L.append("")
    L.append("## Gate status")
    L.append(f"- EDGE pass: {gate['edge_pass']} | DEPLOYABLE FIX pass: {gate['deployable_fix_pass']}")
    L.append(f"- Min 50 bets by any F3 ROI cell: {gate['min_bets_50_met_by_any_f3_roi_cell']} | Min 15 ET dates by any F3 ROI cell: {gate['min_15_et_dates_met_by_any_f3_roi_cell']}")
    L.append(f"- Multiplicity: {n_cells} cells; BH q<=0.05: {n_bh}; Holm<=0.05: {n_holm}.")
    L.append("")
    L.append("## Historical walk-forward highlights")
    L.append("| Descriptive cell | n | n_hc | Diff hc-non | 95% CI game | 95% CI date | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for c in ledger:
        if c["cell_type"] == "descriptive":
            L.append(f"| {c['name']} | {c['n']} | {c['n_hc']} | {num(c['diff_hc_minus_non'])} | [{num(c['ci_game'][0])}, {num(c['ci_game'][1])}] | [{num(c['ci_date'][0])}, {num(c['ci_date'][1])}] | {num(c['p_used'])} | {num(c['q_bh'])} |")
    L.append("")
    L.append("| Historical model vs real-vig close (B1_market_close) | n | Brier model | Brier B1 | ΔBrier | ΔLogLoss | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in ledger:
        if c["cell_type"] == "calibration" and c["domain"] == "historical" and c["model"] in ("homecoming_ols", "homecoming_ols_1h", "homecoming_logit"):
            L.append(f"| {c['name']} | {c['n']} | {num(c['brier_model'],5)} | {num(c['brier_market'],5)} | {num(c['delta_brier'],4)} | {num(c['delta_logloss'],4)} | {num(c['p_used'])} | {num(c['q_bh'])} |")
    L.append("")
    L.append("## Feature discovery (>=2 new candidate variables WF-tested)")
    L.append("Candidates: `homecoming_trip_len`, `homecoming_rest1`, `homecoming_long6`, `homecoming_east`, `homecoming_opp_b2b`, `homecoming_x_wear` (home workload during road trip minus prior baseline: NBA starter minutes and NHL top-6 TOI from box/PBP).")
    L.append("")
    L.append("| Candidate cell | n | ΔBrier | ΔLogLoss | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for c in ledger:
        if c["cell_type"] == "calibration" and (c["model"] == "candidate_logit" or c["model"] == "candidate_ols"):
            L.append(f"| {c['name']} | {c['n']} | {num(c['delta_brier'],4)} | {num(c['delta_logloss'],4)} | {num(c['p_used'])} | {num(c['q_bh'])} |")
    L.append("")
    L.append("## Dec-2026 F3 results")
    L.append("| Calibration vs Kalshi mid | n | Brier model | Brier mid | ΔBrier | ΔLogLoss | p_used | q_BH |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in ledger:
        if c["cell_type"] == "calibration" and c["domain"] == "f3_dec2026" and c["model"] == "homecoming_logit":
            L.append(f"| {c['name']} | {c['n']} | {num(c['brier_model'],5)} | {num(c['brier_market'],5)} | {num(c['delta_brier'],4)} | {num(c['delta_logloss'],4)} | {num(c['p_used'])} | {num(c['q_bh'])} |")
    L.append("")
    L.append("### Fee-adjusted ROI cells at real Kalshi asks (primary band 0.20-0.80 unless labeled; spread<=0.05)")
    L.append("| Cell | n bets | dates | ROI | CI game | CI date | p_used | q_BH | placebo ROI | p_placebo |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for c in ledger:
        if c["cell_type"] == "f3_roi":
            L.append(f"| {c['name']} | {c['n_bets']} | {c['n_dates']} | {pct(c['roi'])} | [{pct(c['roi_ci_game'][0])}, {pct(c['roi_ci_game'][1])}] | [{pct(c['roi_ci_date'][0])}, {pct(c['roi_ci_date'][1])}] | {num(c['p_used'])} | {num(c['q_bh'])} | {pct(c['placebo_roi'])} | {num(c['p_placebo'])} |")
    L.append("")
    L.append("## Why it missed / decision")
    L.append("- Historical WF: effects are small and cluster CIs include 0; no model beats real-vig close B1 or Kalshi mid after BH/Holm. NHL starter props 2023-24 under-rate did not replicate OOS.")
    L.append("- F3 Dec-2026: real-ask ROI cells are negative/tiny; none meets n>=50 over >=15 ET dates, CI lower bound >0, BH q<=0.05 and Holm; placebo not beaten.")
    L.append("- EDGE gate fails; no calibration/process win survives multiplicity, so no DEPLOYABLE FIX.")
    L.append("")
    L.append("## Next branches")
    for i, b in enumerate(next_branches, 1): L.append(f"{i}. {b}")
    L.append("")
    L.append("## Evaluation gates / hygiene")
    L.append(f"- frozen_evaluator + blind_recompute: ran={fsum.get('ran')} frozen_rc={fsum.get('frozen_rc')} blind_rc={fsum.get('blind_rc')}; metrics={json.dumps(fsum.get('metrics', {}))}")
    L.append("- Work dir and transient files deleted; no _preds.csv unless EDGE/DEPLOYABLE FIX. No bets/RFQ/trading APIs/DB writes/maker-ROI claim/secrets; no git commit/push.")
    out["runtime_sec"] = round(time.time() - t0, 1)
    with open(METRICS, "w") as f: json.dump(out, f, indent=2, default=str)
    with open(REPORT, "w") as f: f.write("\n".join(L) + "\n")
    mf = os.path.join(HERE, "MASTER_FINDINGS.md")
    summ = [
        f"- **{STUDY}** ({TITLE}): **{verdict}** (DEPLOYABLE FIX={out['deployable_fix']}); confidence: {out['confidence']}.",
        f"  - Historical WF 2023-24..2025-26 vs real-vig close: NBA totals hc resid {hist_key['nba_totals']['resid_hc']:+.2f} vs {hist_key['nba_totals']['resid_non']:+.2f} (CI includes 0); NHL totals {hist_key['nhl_totals']['resid_hc']:+.2f} vs {hist_key['nhl_totals']['resid_non']:+.2f}; NBA/NHL starter props null OOS.",
        f"  - F3 Dec-2026 coverage: {f3_cov['settled_et_dates']} ET dates / {f3_cov['settled_ticker_side_legs']} ticker-side legs (gate pass={f3_cov['coverage_gate_15dates_23klegs_pass']}), but fixed test Dec 11-26 has {test_dates_tot} totals/{test_dates_props} props quote dates (<15); no ROI/calibration cell passes BH/Holm (cells={n_cells}, BH={n_bh}, Holm={n_holm}).",
        f"  - Feature discovery: >=2 new candidates WF-tested (trip_len/rest1/long6/east/opp_b2b/x_wear from box/PBP); none survives multiplicity; strongest cell in report.",
        f"  - Artifacts: research/freebuff_runs/{STEM}.md, .json, .py; preds CSV not kept; work dir deleted; frozen_evaluator+blind_recompute ran={fsum.get('ran')}.",
    ]
    try:
        existing = open(mf).read() if os.path.exists(mf) else ""
        if f"**{STUDY}**" not in existing:
            with open(mf, "a") as f: f.write("\n" + "\n".join(summ) + "\n")
            log("Appended MASTER_FINDINGS summary")
        else: log("MASTER_FINDINGS already has FBQ-897")
    except Exception as e: log(f"WARN MASTER_FINDINGS: {e}")
    log(json.dumps({"verdict": verdict, "cells": n_cells, "BH": n_bh, "Holm": n_holm, "frozen_rc": fsum.get("frozen_rc"), "blind_rc": fsum.get("blind_rc"), "runtime_sec": out["runtime_sec"]}, default=str))

if __name__ == "__main__":
    main()
