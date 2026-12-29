#!/usr/bin/env python3
"""
FBQ-610: Quarter-by-Quarter NBA Joint Game-Script / PBP 50,000-Draw Monte Carlo
Simulator (Blowout Pulls, Foul Trouble, Pace & Usage Reallocation) for same-game
2-6 leg parlay hit calibration, simultaneous 80-94c co-bust tail calibration and
real Kalshi ceil-fee + RFQ combo ROI vs independent marginals and B1_market_close.

Research only. Read-only quote archive; no SQLite written (only read-only odds_hist.db schema probe; no rows used); no live wiring.
Artifacts: this script, JSON metrics, MD report, 5-line MASTER_FINDINGS append.
"""
from __future__ import annotations

import glob, json, os, subprocess, time, resource, importlib.util, warnings
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-610"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MASTER = HERE / "MASTER_FINDINGS.md"
STEM = "fbq610_cos085c_joint_nba_pbp_50k_mc_game_script_simulator"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
TMP_PREDS = HERE / "_fbq610_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq610_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq610_tmp_claim.json"

TAKER = 0.07
MAKER = 0.0175
COMBO_MAKER = 0.035
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854  # SLQ-028/FBQ-404 <25x median RFQ cost cut per extra leg
NOV_EXCL = {"11-28", "11-29"}
B_BOOT = 2000
SEED = 610001
MIN_CELL_N = 20
MIN_ROI_N = 20
N_DRAWS = 50000
N_INNER = 10000
MAX_GAMES = int(os.environ.get("FBQ610_MAX_GAMES", "0"))
SMOKE = MAX_GAMES > 0
if SMOKE:
    JSON_OUT = HERE / f"_{STEM}_smoke.json"
    MD_OUT = HERE / f"_{STEM}_smoke.md"
C_MODEL = 2.0
ET = "America/New_York"
NBA_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
P_MARKETS = ["pts", "reb", "ast", "tpm"]
PRIOR_COL = {"pts": "p_pts", "reb": "p_reb", "ast": "p_ast", "tpm": "p_tpm"}
NB_K = {"pts": 8.0, "reb": 6.0, "ast": 5.0, "tpm": 5.0}


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("fbq550", F550_PATH)
log("F550 helpers imported")


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logistic(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def ece10(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    if len(y) == 0:
        return None
    idx = np.clip(np.floor(p * 10).astype(int), 0, 9)
    e = 0.0
    for b in range(10):
        m = idx == b
        if m.sum():
            e += (m.sum() / len(y)) * abs(float(np.mean(y[m]) - np.mean(p[m])))
    return float(e)


def boot_ece_diff(y, p_mod, p_base, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    out = {"delta": float(ece10(y, pm) - ece10(y, pb))}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = F550._cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = F550._boot_idx(C, B, rng)
        # precompute per-cluster? ECE is nonlinear in p so recompute per draw (B=2000, C<=1300)
        draws = np.empty(B)
        for b in range(B):
            sel = idx[b]
            mask = np.isin(codes, sel)
            if mask.sum() == 0:
                draws[b] = np.nan
                continue
            draws[b] = ece10(y[mask], pm[mask]) - ece10(y[mask], pb[mask])
        v = draws[np.isfinite(draws)]
        if len(v) < 10:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        out[f"ci_{tag}"] = F550._ci95(v)
        out[f"p_{tag}"] = float((np.sum(v >= 0.0) + 1.0) / (len(v) + 1.0))
    vals = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    return out


# ---------------------------------------------------------------------------
# Formal test helpers (cluster bootstrap from F550)
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll", "d_ece"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": cg, "ci_date": cd,
            "p_raw": ev.get("p_cons", {}).get(metric),
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "ece_model": ev.get("ece_model"), "ece_base": ev.get("ece_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    ycol = "y" if "y" in df.columns else ("y_yes" if "y_yes" in df.columns else None)
    st["hit_rate"] = float(np.mean(pd.to_numeric(df[ycol], errors="coerce"))) if ycol else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


# ---------------------------------------------------------------------------
# Features from combined box scores (+ foul/start priors and team pull coefs)
# ---------------------------------------------------------------------------
def build_nba_features():
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    feat, team_df = F550.build_features(pg_all, tg_all)
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pg.groupby("pid", sort=False)
    pst = pd.DataFrame({"pid": pg["pid"], "gid": pg["gid"]})
    for c in ["pts", "reb", "ast", "tpm", "min", "pf", "starter"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        if c in ("pts", "reb", "ast", "tpm", "min"):
            pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    pmin_prior = pd.to_numeric(pst["p_min"], errors="coerce").clip(lower=1.0)
    pst["p_pf36"] = (pd.to_numeric(pst["p_pf"], errors="coerce") / pmin_prior * 36.0).clip(0.5, 7.5)
    pst["p_starter"] = pd.to_numeric(pst["p_starter"], errors="coerce")
    # team rolling priors from team-game box
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    opp = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    for c in ["pace_est", "pts", "opp_pts", "reb", "ast", "tpm", "fgm", "ftm", "fga", "tpa"]:
        s = pd.to_numeric(tg[c], errors="coerce")
        tg[f"tm_{c}10"] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    tcols = ["gid", "team", "tm_pace_est10", "tm_pts10", "tm_opp_pts10", "tm_reb10",
             "tm_ast10", "tm_tpm10", "tm_fgm10", "tm_ftm10", "tm_fga10", "tm_tpa10"]
    tt = tg[tcols].copy()
    tt.columns = ["gid", "team", "own_pace", "own_pts", "own_opp_pts", "own_reb",
                  "own_ast", "own_tpm", "own_fgm", "own_ftm", "own_fga", "own_tpa"]
    nf = feat.copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf.merge(pst, on=["gid", "pid"], how="left")
    nf = nf.merge(tt, on=["gid", "team"], how="left")
    opp_tt = tt.rename(columns={
        "team": "opp", "own_pace": "opp_pace", "own_pts": "opp_pts", "own_opp_pts": "opp_opp_pts",
        "own_reb": "opp_reb", "own_ast": "opp_ast", "own_tpm": "opp_tpm",
        "own_fgm": "opp_fgm", "own_ftm": "opp_ftm", "own_fga": "opp_fga", "own_tpa": "opp_tpa",
    })
    nf = nf.merge(opp_tt, on=["gid", "opp"], how="left")
    keep = ["gid", "date_et", "season", "team", "opp", "pid", "posg", "played", "starter",
            "p_min", "p_pts", "p_reb", "p_ast", "p_tpm", "p_pts_sd", "p_reb_sd", "p_ast_sd",
            "p_tpm_sd", "p_n_prior", "p_pf36", "p_starter",
            "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
            "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]
    nf = nf[keep].copy()
    nf["date_et"] = nf["date_et"].astype(str)
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf[(nf["played"].fillna(0).astype(float) == 1) &
            (pd.to_numeric(nf["p_n_prior"], errors="coerce") >= 3)].copy()
    for c in ["p_min", "p_pts", "p_reb", "p_ast", "p_tpm", "p_pf36", "p_starter",
              "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast", "own_tpm",
              "opp_pace", "opp_pts", "opp_opp_pts"]:
        nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf["p_pf36"] = nf["p_pf36"].fillna(3.5)
    nf["p_starter"] = nf["p_starter"].fillna(0.5)
    nf = nf.dropna(subset=["p_min", "p_pts", "p_reb", "p_ast", "p_tpm",
                           "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
                           "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]).copy()

    # ---- coach/team-specific blowout pull coefficients (empirical 2023-26 boxes)
    pgm = pg.copy()
    tgm = tg_all.copy(); tgm["gid"] = tgm["gid"].astype(str)
    tgm["pts"] = pd.to_numeric(tgm["pts"], errors="coerce")
    own = tgm[["gid", "team", "pts"]].rename(columns={"pts": "tm_pts"})
    oppm = tgm[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    pgm = pgm.merge(own, on=["gid", "team"], how="left").merge(oppm, on=["gid", "opp"], how="left")
    pgm["margin"] = pd.to_numeric(pgm["tm_pts"], errors="coerce") - pd.to_numeric(pgm["opp_pts"], errors="coerce")
    pgm["min"] = pd.to_numeric(pgm["min"], errors="coerce")
    pgm["starter"] = pd.to_numeric(pgm["starter"], errors="coerce").fillna(0)
    pmin_s = pd.to_numeric(pst["p_min"], errors="coerce")
    pm_map = pd.DataFrame({"gid": pst["gid"], "pid": pst["pid"], "p_min": pmin_s.values})
    pgm = pgm.merge(pm_map, on=["gid", "pid"], how="left")
    hist = pgm[pgm["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    hist["delta_min"] = pd.to_numeric(hist["p_min"], errors="coerce") - hist["min"]
    hist = hist.dropna(subset=["delta_min", "margin"])
    st = hist[(hist["starter"] >= 1) & (hist["p_min"] >= 22)]
    blow = st[st["margin"].abs() >= 15]["delta_min"].mean()
    close = st[st["margin"].abs() <= 7]["delta_min"].mean()
    league_pull = float(max((blow if np.isfinite(blow) else 0) - (close if np.isfinite(close) else 0), 0.5))
    pull_coef = {}
    for t, grp in st.groupby("team"):
        b = grp[grp["margin"].abs() >= 15]["delta_min"].mean()
        c = grp[grp["margin"].abs() <= 7]["delta_min"].mean()
        d = (b if np.isfinite(b) else league_pull) - (c if np.isfinite(c) else 0.0)
        pull_coef[str(t)] = float(np.clip(1.0 + (d - league_pull) / 10.0, 0.5, 1.8))
    # Q3 margin / garbage calibration audit from pbp_team.pkl
    q_audit = {}
    try:
        pt = pd.read_pickle(ROOT / "data" / "nba_factors" / "pbp_team.pkl")
        q_audit = {
            "rows": int(len(pt)), "games": int(pt["gid"].nunique()),
            "q3_margin_sd": float(pd.to_numeric(pt["margin_q3"], errors="coerce").std()),
            "q3_abs_margin_mean": float(pd.to_numeric(pt["margin_q3"], errors="coerce").abs().mean()),
            "garbage_secs_mean": float(pd.to_numeric(pt["garbage_secs"], errors="coerce").mean()),
            "garbage_secs_gt0_rate": float((pd.to_numeric(pt["garbage_secs"], errors="coerce") > 0).mean()),
        }
    except Exception as e:
        q_audit = {"error": str(e)}
    pull_audit = {"league_starter_blowout_minutes_lost": league_pull,
                  "teams": len(pull_coef),
                  "coef_min": float(min(pull_coef.values())) if pull_coef else None,
                  "coef_max": float(max(pull_coef.values())) if pull_coef else None,
                  "coef_sd": float(np.std(list(pull_coef.values()))) if pull_coef else None}
    log(f"NBA features built: rows={len(nf):,}, games={nf['gid'].nunique():,}, "
        f"dates={nf['date_et'].nunique():,}; pull_audit={pull_audit}")
    return nf, pg_raw, pull_coef, {"q3_pbp": q_audit, "pull": pull_audit}


# ---------------------------------------------------------------------------
# Historical consensus_main legs (real-vig only; translated_main_fair banned)
# ---------------------------------------------------------------------------
def load_nba_hist_legs(nf):
    legs = pd.read_parquet(HERE / "fs_parlay_legs.parquet")
    banned = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")]
    cons = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")].copy()
    cons["side_u"] = cons["side"].astype(str).str.upper()
    fair_eq_ask = float((pd.to_numeric(cons["fair"], errors="coerce") ==
                         pd.to_numeric(cons["ask"], errors="coerce")).mean())
    cons = cons[cons["side_u"] == "YES"].copy()
    cons["market"] = cons["market"].astype(str).str.lower()
    mapd = {"pts": "player_points", "reb": "player_rebounds",
            "ast": "player_assists", "tpm": "player_threes"}
    cons["bm"] = cons["market"].map(mapd)
    base = pd.read_parquet(HERE / "fs_nba_base.parquet")
    bb = base[["gid", "player", "market", "line", "pid", "nv_over", "over", "team", "opp",
               "date_et", "season"]].rename(columns={
        "player": "entity", "market": "bm", "team": "base_team", "opp": "base_opp",
        "date_et": "base_date", "season": "base_season", "over": "base_over"})
    mm = cons.merge(bb, on=["gid", "entity", "bm", "line"], how="left")
    audit = {
        "nba_translated_main_fair_banned_rows": int(len(banned)),
        "banned_fair_eq_ask_rate": float((pd.to_numeric(banned["fair"], errors="coerce") ==
                                          pd.to_numeric(banned["ask"], errors="coerce")).mean()) if len(banned) else None,
        "consensus_main_rows": int(len(cons)),
        "consensus_main_fair_eq_ask_rate": fair_eq_ask,
        "consensus_yes_joined_base": int(mm["pid"].notna().sum()),
        "fair_vs_nv_over_maxdiff": float((pd.to_numeric(mm["fair"], errors="coerce") -
                                           pd.to_numeric(mm["nv_over"], errors="coerce")).abs().max()),
        "hit_vs_base_over_match": float((mm["hit"].astype(float) == mm["base_over"].astype(float)).mean()),
    }
    h = pd.DataFrame({
        "gid": mm["gid"].astype(str), "date": mm["date"].astype(str),
        "season": mm["season"].astype(str), "pid": mm["pid"].astype(str),
        "player": mm["entity"].astype(str), "team": mm["base_team"].astype(str),
        "opp": mm["base_opp"].astype(str), "market": mm["market"].astype(str),
        "line": pd.to_numeric(mm["line"], errors="coerce"),
        "p_mkt": pd.to_numeric(mm["fair"], errors="coerce"),
        "y": pd.to_numeric(mm["hit"], errors="coerce"),
    })
    h = h[h["gid"].notna() & h["pid"].notna()].copy()
    h = h[h["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    h = h[~h["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    h = h.dropna(subset=["line", "p_mkt", "y"]).copy()
    pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "posg"]]
    h = h.merge(pr, on=["gid", "pid"], how="left")
    n0 = len(h)
    h = h.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
    h["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in h.iterrows()]
    audit["legs_raw"] = int(n0)
    audit["legs_featured"] = int(len(h))
    audit["legs_dropped_no_prior"] = int(n0 - len(h))
    audit["by_season"] = {str(k): int(v) for k, v in h.groupby("season").size().items()}
    audit["dates"] = int(h["date"].nunique())
    audit["games"] = int(h["gid"].nunique())
    log(f"NBA hist consensus_main YES legs: featured={len(h):,}, games={h['gid'].nunique():,}, "
        f"dates={h['date'].nunique()}")
    return h, audit


def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "other": 0}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                counts[rr] += 1
                res[str(r["ticker"])] = 1 if rr == "yes" else 0
            else:
                counts["other"] += 1
    return res, counts


def load_nba_f3_legs(nf, pg_raw):
    res, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(QUOTE_GLOB))
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND q.side = 'yes' AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["mid"] = 0.5 * (pd.to_numeric(entry["bid"], errors="coerce") + pd.to_numeric(entry["ask"], errors="coerce"))
    entry["d50"] = (entry["mid"] - 0.5).abs()
    entry = entry.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    entry["rk"] = entry.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    main = entry[entry["rk"] == 1].copy()
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    main["nn"] = main["player"].fillna("").map(F550.norm_name)
    rows = []
    n_unmatched = 0
    n_dnp = 0
    for r in main.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series),
            "market": NBA_SERIES.get(str(r.series), ""),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "y": float(r.y),
        })
    legs = pd.DataFrame(rows)
    if len(legs):
        pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
        legs = legs.merge(pr, on=["gid", "pid"], how="left")
        legs = legs.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
        legs["season"] = "2026-27"
        legs["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in legs.iterrows()]
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "results_counts": res_counts, "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "main_line_tickers": int(len(main)), "main_line_unmatched_box": int(n_unmatched),
        "main_line_dnp_excluded": int(n_dnp),
        "f3_legs": int(len(legs)), "f3_legs_dates": int(legs["date"].nunique()) if len(legs) else 0,
        "f3_legs_games": int(legs["gid"].nunique()) if len(legs) else 0,
        "f3_legs_date_min": str(legs["date"].min()) if len(legs) else None,
        "f3_legs_date_max": str(legs["date"].max()) if len(legs) else None,
        "f3_by_market": {str(k): int(v) for k, v in legs["market"].value_counts().items()} if len(legs) else {},
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and
                                       valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(legs["date"].nunique() >= 15) if len(legs) else False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    log(f"NBA F3 real-ask main legs={len(legs):,} over {cov['f3_legs_dates']} ET dates/"
        f"{cov['f3_legs_games']} games; global Dec dates={cov['settled_et_dates_dec']}, "
        f"valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; full_gate={cov['full_f3_coverage_gate']}")
    return legs, cov


def load_hist_alt_tail(nf):
    """Historical 80-94c YES alt-ladder legs derived from real-vig main nv_over
    (fs_nba_base alt_line_yes_k / p_implied_yes_k / hit_yes_k by player-game).
    Diagnostic tail-calibration source only; never used for ROI claims."""
    con = duckdb.connect()
    parts = []
    for k in range(1, 7):
        parts.append(
            f"SELECT gid,date_et,season,pid,player,team,opp,stat AS market,"
            f"alt_line_yes_{k} AS line,p_implied_yes_{k} AS p_mkt,hit_yes_{k} AS y "
            f"FROM read_parquet('{HERE / 'fs_nba_base.parquet'}') "
            f"WHERE alt_line_yes_{k} >= 0.5 AND p_implied_yes_{k} BETWEEN 0.80 AND 0.94 "
            f"AND hit_yes_{k} IS NOT NULL")
    q = " UNION ALL ".join(parts)
    df = con.sql(f"SELECT * FROM ({q}) WHERE season IN ('2023-24','2024-25','2025-26')").fetchdf()
    con.close()
    df["date_et"] = df["date_et"].astype(str)
    df = df[~df["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    n0 = len(df)
    pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
    df["gid"] = df["gid"].astype(str); df["pid"] = df["pid"].astype(str)
    df = df.merge(pr, on=["gid", "pid"], how="inner")
    df = df.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).copy()
    df["date"] = df["date_et"]
    df["team"] = df["team"].astype(str); df["opp"] = df["opp"].astype(str)
    df["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in df.iterrows()]
    df["p_mkt"] = pd.to_numeric(df["p_mkt"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["d87"] = (df["p_mkt"] - 0.87).abs()
    sel = df.sort_values(["gid", "pid", "d87"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    sel["ticker"] = ""
    sel["ask"] = np.nan
    sel["bid"] = np.nan
    sel["quote_team"] = sel["team"]
    audit = {
        "alt_rows_8094": int(n0), "matched_prior_rows": int(len(df)),
        "selected_legs": int(len(sel)), "games": int(sel["gid"].nunique()) if len(sel) else 0,
        "dates": int(sel["date"].nunique()) if len(sel) else 0,
        "legs_per_game": float(len(sel) / max(sel["gid"].nunique(), 1)) if len(sel) else 0,
        "note": "derived alt-ladder probabilities from real-vig main nv_over (normal/Poisson); "
                "used only for historical co-bust tail calibration diagnostic, not ROI claims",
    }
    log(f"Hist alt 80-94c tail legs: selected={len(sel):,} over {audit['games']} games/"
        f"{audit['dates']} dates (from {n0:,} raw alt rows)")
    return sel, audit


def load_f3_tail(nf, pg_raw):
    """F3 Dec-2026 real Kalshi ask 80-94c YES alt legs (all lines, not just main),
    nearest T-60m, ET slate_date, DNP excluded, one leg per player-game closest 0.87."""
    res, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    ent = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND q.side = 'yes' AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
              AND ((q.bid + q.ask) / 2.0) >= 0.80 AND ((q.bid + q.ask) / 2.0) <= 0.94
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    ent["mid"] = 0.5 * (pd.to_numeric(ent["bid"], errors="coerce") + pd.to_numeric(ent["ask"], errors="coerce"))
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str); pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    ent["nn"] = ent["player"].fillna("").map(F550.norm_name)
    rows = []
    n_unmatched, n_dnp = 0, 0
    for r in ent.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series),
            "market": NBA_SERIES.get(str(r.series), ""),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp),
            "p_mkt": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "y": float(r.y),
        })
    sel = pd.DataFrame(rows)
    if len(sel):
        pr = nf[["gid", "pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]]
        sel = sel.merge(pr, on=["gid", "pid"], how="inner")
        sel = sel.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).copy()
        sel["season"] = "2026-27"
        sel["prior_p"] = [float(r[PRIOR_COL[str(r["market"])]]) for _, r in sel.iterrows()]
        sel["d87"] = (sel["p_mkt"] - 0.87).abs()
        sel = sel.sort_values(["gid", "pid", "d87"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    audit = {
        "raw_80_94_legs": int(len(ent)), "selected_legs": int(len(sel)),
        "games": int(sel["gid"].nunique()) if len(sel) else 0,
        "dates": int(sel["date"].nunique()) if len(sel) else 0,
        "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
        "legs_per_game": float(len(sel) / max(sel["gid"].nunique(), 1)) if len(sel) else 0,
    }
    log(f"F3 real-ask 80-94c tail legs: raw={len(ent):,}, selected={len(sel):,} over "
        f"{audit['games']} games/{audit['dates']} dates")
    return sel, audit


# ---------------------------------------------------------------------------
# Quarter-by-quarter NBA joint game-script 50k-draw simulator
# ---------------------------------------------------------------------------
def rank_uniform(counts):
    s = np.sort(counts)
    left = np.searchsorted(s, counts, side="left")
    right = np.searchsorted(s, counts, side="right")
    return (left + 0.5 * (right - left)) / float(len(counts))


def sim_game_counts(roster, lg, D, seed, pull_coef):
    rng = np.random.default_rng(int(seed) % (2**32 - 1))
    teams = list(dict.fromkeys(roster["team"].astype(str).tolist()))
    if len(teams) < 2:
        return None, None
    r_idx = roster.drop_duplicates("pid").set_index("pid")
    tp = {}
    for t in teams:
        row = roster[roster["team"].astype(str) == t].iloc[0]
        tp[t] = {k: float(row[k]) for k in
                 ["own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast", "own_tpm"]}
    tA, tB = teams[0], teams[1]
    pace_g = np.exp(rng.normal(0.0, 0.055, D))
    q_common = rng.normal(0.0, 3.0, (D, 4))
    scores = {}
    for t in teams:
        other = [u for u in teams if u != t][0]
        mu = float(np.clip(0.65 * tp[t]["own_pts"] + 0.35 * tp[other]["own_opp_pts"], 72.0, 135.0))
        eta = np.exp(rng.normal(0.0, 0.03, D))
        indiv = rng.normal(0.0, 5.5, (D, 4))
        q = np.round(np.clip(0.25 * mu * pace_g[:, None] * eta[:, None] + q_common + indiv, 5.0, None))
        scores[t] = q
    diff_q = scores[tA] - scores[tB]
    margin_path = np.cumsum(diff_q, axis=1)
    m4 = margin_path[:, 3]
    tie_idx = np.where(m4 == 0)[0]
    if len(tie_idx):
        ot_diff = np.zeros(len(tie_idx))
        for _ in range(4):
            active = ot_diff == 0
            if not active.any():
                break
            a = np.round(np.clip(rng.normal(11.0, 4.5, int(active.sum())), 0.0, None))
            b = np.round(np.clip(rng.normal(11.0, 4.5, int(active.sum())), 0.0, None))
            ot_diff[active] = a - b
        scores[tA][tie_idx, 3] += np.maximum(ot_diff, 0.0)
        scores[tB][tie_idx, 3] += np.maximum(-ot_diff, 0.0)
        margin_path[tie_idx, 3] += ot_diff
    ptsA = scores[tA].sum(axis=1)
    ptsB = scores[tB].sum(axis=1)
    Tteam = {}
    for t, pts in [(tA, ptsA), (tB, ptsB)]:
        other = [u for u in teams if u != t][0]
        mu = max(0.65 * tp[t]["own_pts"] + 0.35 * tp[other]["own_opp_pts"], 1.0)
        sc = np.clip(pace_g * np.sqrt(np.clip(pts / mu, 0.5, 2.0)), 0.75, 1.35)
        Tteam[t] = {
            "pts": pts.astype(float),
            "reb": rng.poisson(np.clip(tp[t]["own_reb"] * sc, 5.0, 95.0)).astype(float),
            "ast": rng.poisson(np.clip(tp[t]["own_ast"] * sc, 1.0, 60.0)).astype(float),
            "tpm": rng.poisson(np.clip(tp[t]["own_tpm"] * sc, 0.2, 45.0)).astype(float),
        }
    lg2 = lg.drop_duplicates(["pid", "market"]).copy()
    pids = lg2["pid"].astype(str).unique()
    avail = {}
    for pid in pids:
        row = r_idx.loc[pid]
        t = str(row["team"])
        sign = 1.0 if t == tA else -1.0
        pmin = float(row["p_min"]) if np.isfinite(row["p_min"]) else 28.0
        ppf36 = float(row["p_pf36"]) if np.isfinite(row.get("p_pf36", np.nan)) else 3.5
        lamf = float(np.clip(ppf36 / 36.0 * (pmin * 0.8 / 4.0), 0.02, 2.2))
        fq = rng.poisson(lamf, size=(D, 3))
        f1 = fq[:, 0]
        f12 = fq[:, 0] + fq[:, 1]
        f123 = f12 + fq[:, 2]
        foul_loss = np.clip(0.12 * (f1 >= 2) + 0.15 * (f12 >= 3) +
                            0.18 * (f123 >= 4) + 0.10 * (f123 >= 5), 0.0, 0.5)
        m3 = sign * margin_path[:, 2]
        m4s = sign * margin_path[:, 3]
        sev = np.clip(0.55 * np.maximum(0.0, (m3 - 10.0) / 12.0) +
                      0.45 * np.maximum(0.0, (m4s - 14.0) / 14.0), 0.0, 1.6)
        ps = float(row.get("p_starter", 0.5))
        starter = bool(np.isfinite(ps) and ps >= 0.6)
        star = pmin >= 32.0
        pc = float(pull_coef.get(t, 1.0))
        pull_loss = np.clip(pc * sev * (0.55 if star else 0.38 if starter else 0.22), 0.0, 0.75)
        av = np.clip(1.0 - foul_loss - pull_loss, 0.15, 1.0)
        z = rng.normal(0.0, 1.0, D)
        usage_lat = np.exp(0.22 * z - 0.5 * 0.22 * 0.22)
        avail[pid] = (t, av, usage_lat)
    sim = {}
    for t in teams:
        for m in P_MARKETS:
            sub = lg2[(lg2["team"].astype(str) == t) & (lg2["market"].astype(str) == m)]
            if len(sub) == 0:
                continue
            tp_m = max(tp[t][{"pts": "own_pts", "reb": "own_reb",
                              "ast": "own_ast", "tpm": "own_tpm"}[m]], 1e-6)
            wsum = np.zeros(D)
            meta = []
            base_s = []
            for r in sub.itertuples(index=False):
                pid = str(r.pid)
                _, av, ul = avail[pid]
                row = r_idx.loc[pid]
                base = float(row[PRIOR_COL[m]])
                if not np.isfinite(base):
                    base = 0.0
                base = float(np.clip(base, 0.05, None))
                bs = float(np.clip(base / tp_m, 1e-4, 0.6))
                w = bs * av * ul
                meta.append((pid, w))
                wsum += w
                base_s.append(bs)
            residual = max(0.06, 1.0 - float(np.sum(base_s)))
            denom = wsum + residual
            Tarr = Tteam[t][m]
            k = NB_K[m]
            for pid, w in meta:
                lam = np.clip(Tarr * (w / denom), 1e-6, 250.0)
                pnb = k / (k + lam)
                sim[(pid, m)] = rng.negative_binomial(k, pnb)
    info = {
        "margin_q3_sd": float(np.std(margin_path[:, 2])),
        "abs_margin_q3_mean": float(np.mean(np.abs(margin_path[:, 2]))),
        "abs_margin_final_mean": float(np.mean(np.abs(margin_path[:, 3]))),
        "tie_rate": float(len(tie_idx) / D),
        "pts_total_mean": float(np.mean(ptsA + ptsB)),
    }
    return sim, info


def select_combos(lg):
    """Deterministic same-game 2-6 leg SGP families using pre-tip priors only."""
    combos = []
    lg = lg.reset_index(drop=True)
    # map: pid -> {market: idx}, pid -> team, prior_p
    by_pid = {}
    for ix, r in lg.iterrows():
        by_pid.setdefault(str(r["pid"]), {})[str(r["market"])] = ix
    pid_prior = lg.groupby("pid")["prior_p"].max().to_dict()
    pid_team = lg.groupby("pid")["team"].first().to_dict()

    def pref_leg(pid, pref_order=("pts", "reb", "ast", "tpm")):
        d = by_pid.get(pid, {})
        for m in pref_order:
            if m in d:
                return d[m]
        return None

    for t, gt in lg.groupby("team"):
        pids_t = [p for p in by_pid if str(pid_team.get(p)) == str(t)]
        pids_t = sorted(pids_t, key=lambda p: -float(pid_prior.get(p, 0.0)))
        # team top-K mixed (K=2..6)
        for K in range(2, 7):
            if len(pids_t) >= K:
                ids = [pref_leg(p) for p in pids_t[:K]]
                if all(i is not None for i in ids):
                    combos.append((f"tm{K}_oo", ids))
        # same-market top-2 pairs per team
        for m, fam in [("pts", "tm_pts_oo"), ("reb", "tm_reb_oo"),
                       ("ast", "tm_ast_oo"), ("tpm", "tm_tpm_oo")]:
            sub = gt[gt["market"] == m].sort_values("prior_p", ascending=False)
            if len(sub) >= 2:
                combos.append((fam, [sub.index[0], sub.index[1]]))
        # same-player multi-stat families (top 4 players by prior points)
        for p in pids_t[:4]:
            d = by_pid.get(p, {})
            if "pts" in d and "reb" in d:
                combos.append(("same_pts_reb_oo", [d["pts"], d["reb"]]))
            if "pts" in d and "ast" in d:
                combos.append(("same_pts_ast_oo", [d["pts"], d["ast"]]))
            if "pts" in d and "tpm" in d:
                combos.append(("same_pts_tpm_oo", [d["pts"], d["tpm"]]))
            if all(k in d for k in ("pts", "reb", "ast")):
                combos.append(("same_3stat_oo", [d["pts"], d["reb"], d["ast"]]))
            if all(k in d for k in ("pts", "reb", "ast", "tpm")):
                combos.append(("same_4stat_oo", [d["pts"], d["reb"], d["ast"], d["tpm"]]))
    # cross-team families
    team_tops = {}
    for t, gt in lg.groupby("team"):
        pids_t = [p for p in by_pid if str(pid_team.get(p)) == str(t)]
        pids_t = sorted(pids_t, key=lambda p: -float(pid_prior.get(p, 0.0)))[:3]
        team_tops[str(t)] = [pref_leg(p) for p in pids_t if pref_leg(p) is not None]
    ts = list(team_tops.keys())
    if len(ts) == 2:
        a, b = team_tops[ts[0]], team_tops[ts[1]]
        if len(a) >= 1 and len(b) >= 1:
            combos.append(("opp_pts_oo", [a[0], b[0]]))
        if len(a) >= 2 and len(b) >= 2:
            combos.append(("cross2x2_oo", [a[0], a[1], b[0], b[1]]))
        if len(a) >= 3 and len(b) >= 3:
            combos.append(("cross3x3_oo", [a[0], a[1], a[2], b[0], b[1], b[2]]))
    return combos


def mean_from_bits(bit_rows):
    """Mean of AND of boolean arrays in list."""
    m = bit_rows[0].copy()
    for b in bit_rows[1:]:
        m &= b
    return float(np.mean(m))


def run_sim_fold(nf, legs, pull_coef, is_f3, seed_base, tail_legs=None):
    """Simulate all games (main combo legs + optional 80-94c alt tail legs);
    returns combo rows, tail rows, single rows, sim audit."""
    nf_idx = set(nf["gid"].unique())
    nf_by_gid = {g: df for g, df in nf.groupby("gid", sort=False)}
    combo_rows, tail_rows, single_rows = [], [], []
    sim_audit = []
    legs = legs.copy()
    legs["is_main"] = 1
    if tail_legs is not None and len(tail_legs):
        tl = tail_legs.copy()
        tl["is_main"] = 0
        sim_legs = pd.concat([legs, tl], ignore_index=True)
    else:
        sim_legs = legs.copy()
    # collapse exact duplicate leg keys (keep main version)
    sim_legs = sim_legs.sort_values("is_main", ascending=False).drop_duplicates(
        ["gid", "pid", "market", "line"]).reset_index(drop=True)
    # games union keys
    gids = list(dict.fromkeys(pd.concat([legs["gid"].astype(str),
                                         sim_legs["gid"].astype(str)]).tolist()))
    if MAX_GAMES > 0:
        gids = gids[:MAX_GAMES]
    for gi, gid in enumerate(gids):
        if str(gid) not in nf_idx:
            continue
        roster = nf_by_gid.get(gid)
        if roster is None or roster["team"].nunique() < 2:
            continue
        lg_sim = sim_legs[sim_legs["gid"].astype(str) == str(gid)].reset_index(drop=True)
        if len(lg_sim) == 0:
            continue
        sim, info = sim_game_counts(roster, lg_sim, D=N_DRAWS,
                                    seed=seed_base + gi * 19, pull_coef=pull_coef)
        if sim is None:
            continue
        if gi < 25 and info is not None:
            sim_audit.append(info)
        # rank-uniform anchored hits and raw hits per leg (keyed by pid, market, line)
        leg_cache = {}
        for _, r in lg_sim.iterrows():
            pid = str(r["pid"]); m = str(r["market"]); ln = float(r["line"])
            cnt = sim.get((pid, m))
            if cnt is None:
                continue
            u = rank_uniform(cnt)
            p_mkt = float(np.clip(r["p_mkt"], 1e-4, 1.0 - 1e-4))
            anch = u <= p_mkt
            raw = cnt > ln
            key = (pid, m, ln)
            leg_cache[key] = {"u": u, "anch": anch, "raw": raw,
                              "m_raw": float(np.mean(raw)), "p_mkt": p_mkt,
                              "y": float(r["y"]), "date": str(r["date"]),
                              "season": str(r["season"])}
            if int(r["is_main"]) == 1:
                single_rows.append({
                    "market": m, "p_mkt": p_mkt, "y": float(r["y"]),
                    "m_sim": float(np.mean(raw)), "m_anchor": float(np.mean(anch)),
                    "gid": str(gid), "date": str(r["date"]), "season": str(r["season"]),
                    "ticker": str(r.get("ticker", "")), "ask": float(r.get("ask", np.nan)),
                    "player": str(r.get("player", "")),
                })
        # 2-6 leg combo families (main lines only)
        lg_main = legs[legs["gid"].astype(str) == str(gid)].reset_index(drop=True)
        if len(lg_main):
            for fam, ids in select_combos(lg_main):
                keys = [(str(lg_main.loc[i, "pid"]), str(lg_main.loc[i, "market"]),
                         float(lg_main.loc[i, "line"])) for i in ids]
                if not all(k in leg_cache for k in keys):
                    continue
                bits_anch = [leg_cache[k]["anch"] for k in keys]
                p_sim = mean_from_bits(bits_anch)
                bits_raw = [leg_cache[k]["raw"] for k in keys]
                p_raw_joint = mean_from_bits(bits_raw)
                m_raws = [leg_cache[k]["m_raw"] for k in keys]
                p_indep = float(np.prod(m_raws))
                p_b1 = float(np.prod([leg_cache[k]["p_mkt"] for k in keys]))
                y = float(np.prod([leg_cache[k]["y"] for k in keys]))
                rec = {
                    "family": fam, "n_legs": len(ids), "gid": str(gid),
                    "date": str(lg_main.loc[ids[0], "date"]),
                    "season": str(lg_main.loc[ids[0], "season"]),
                    "pA_mkt": float(leg_cache[keys[0]]["p_mkt"]),
                    "y": y, "p_B1": p_b1, "p_indep": p_indep,
                    "p_sim": p_sim, "p_raw_joint": p_raw_joint,
                    "m_sim1": float(m_raws[0]),
                }
                if is_f3:
                    asks = [float(lg_main.loc[i, "ask"]) for i in ids]
                    rec["ask_prod"] = float(np.prod(asks))
                    rec["asks"] = asks
                    rec["tickers"] = [str(lg_main.loc[i, "ticker"]) for i in ids]
                combo_rows.append(rec)
        # 80-94c YES co-bust tail (P(>=2 legs miss))
        tail_idx = [k for k, v in leg_cache.items() if 0.80 <= v["p_mkt"] <= 0.94]
        if len(tail_idx) >= 2:
            miss_draw = np.zeros(N_DRAWS, dtype=np.int16)
            miss_raw = np.zeros(N_DRAWS, dtype=np.int16)
            ps = [leg_cache[k]["p_mkt"] for k in tail_idx]
            y_miss = 0
            for k in tail_idx:
                miss_draw += (~leg_cache[k]["anch"]).astype(np.int16)
                miss_raw += (~leg_cache[k]["raw"]).astype(np.int16)
                y_miss += int(leg_cache[k]["y"] < 0.5)
            p_sim_t = float(np.mean(miss_draw >= 2))
            n_t = len(ps)
            prod_all = float(np.prod(ps))
            p_one = sum((1.0 - ps[i]) * float(np.prod([ps[j] for j in range(n_t) if j != i]))
                        for i in range(n_t))
            p_b1_t = float(np.clip(1.0 - prod_all - p_one, 0.0, 1.0))
            mrs = [leg_cache[k]["m_raw"] for k in tail_idx]
            prod_all_r = float(np.prod(mrs))
            p_one_r = sum((1.0 - mrs[i]) * float(np.prod([mrs[j] for j in range(n_t) if j != i]))
                          for i in range(n_t))
            p_ind_t = float(np.clip(1.0 - prod_all_r - p_one_r, 0.0, 1.0))
            k0 = tail_idx[0]
            tail_rows.append({
                "family": "TAIL_COBUST", "n_legs": n_t, "gid": str(gid),
                "date": str(leg_cache[k0]["date"]), "season": str(leg_cache[k0]["season"]),
                "y": float(y_miss >= 2), "p_B1": p_b1_t, "p_indep": p_ind_t,
                "p_sim": p_sim_t, "p_raw_joint": float(np.mean(miss_raw >= 2)),
                "m_sim1": float(leg_cache[k0]["m_raw"]),
            })
    combo_cols = ["family", "n_legs", "gid", "date", "season", "pA_mkt", "y",
                  "p_B1", "p_indep", "p_sim", "p_raw_joint", "m_sim1",
                  "ask_prod", "asks", "tickers"]
    tail_cols = ["family", "n_legs", "gid", "date", "season", "y", "p_B1",
                 "p_indep", "p_sim", "p_raw_joint", "m_sim1"]
    combos = pd.DataFrame(combo_rows)
    if len(combos) == 0:
        combos = pd.DataFrame(columns=combo_cols)
    tails = pd.DataFrame(tail_rows)
    if len(tails) == 0:
        tails = pd.DataFrame(columns=tail_cols)
    singles = pd.DataFrame(single_rows)
    tag = "F3" if is_f3 else "hist"
    audit_mean = ({k: round(float(np.mean([s[k] for s in sim_audit])), 3)
                   for k in sim_audit[0]}) if sim_audit else {}
    log(f"{tag} 50k MC: combos={len(combos):,} (games={combos['gid'].nunique() if len(combos) else 0}), "
        f"tail_rows={len(tails):,}, singles={len(singles):,}; sim_audit={audit_mean}")
    return combos, tails, singles, sim_audit


# ---------------------------------------------------------------------------
# Residual models & evaluation
# ---------------------------------------------------------------------------
def make_combo_features(df, fam_list):
    p_b1 = np.clip(pd.to_numeric(df["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_sim = np.clip(pd.to_numeric(df["p_sim"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_ind = np.clip(pd.to_numeric(df["p_indep"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    cols = [
        logit_arr(p_sim) - logit_arr(p_ind),
        logit_arr(p_sim) - logit_arr(p_b1),
        logit_arr(p_ind) - logit_arr(p_b1),
        logit_arr(p_b1),
    ]
    fam = df["family"].astype(str).to_numpy()
    for f in fam_list[1:]:
        cols.append((fam == f).astype(float))
    return np.column_stack(cols)


def make_tail_features(df):
    p_b1 = np.clip(pd.to_numeric(df["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_sim = np.clip(pd.to_numeric(df["p_sim"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_ind = np.clip(pd.to_numeric(df["p_indep"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    nl = pd.to_numeric(df["n_legs"], errors="coerce").fillna(2).to_numpy(float)
    return np.column_stack([
        logit_arr(p_sim) - logit_arr(p_b1),
        logit_arr(p_ind) - logit_arr(p_b1),
        logit_arr(p_b1),
        (nl - 3.0) / 2.0,
    ])


def make_single_features(df, market_list):
    p = np.clip(pd.to_numeric(df["p_mkt"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    m = np.clip(pd.to_numeric(df["m_sim"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    cols = [logit_arr(m) - logit_arr(p), logit_arr(p)]
    mk = df["market"].astype(str).to_numpy()
    for f in market_list[1:]:
        cols.append((mk == f).astype(float))
    return np.column_stack(cols)


def fit_resid_model(tr, feat_fn, fam_list, y_col="y"):
    X = feat_fn(tr)
    off = logit_arr(pd.to_numeric(tr["p_B1"], errors="coerce").to_numpy(float))
    mdl = F550.OffsetLogit(C=C_MODEL)
    mdl.fit(X, pd.to_numeric(tr[y_col], errors="coerce").to_numpy(float), off)
    return mdl


def predict_resid_model(mdl, te, feat_fn):
    X = feat_fn(te)
    off = logit_arr(pd.to_numeric(te["p_B1"], errors="coerce").to_numpy(float))
    return mdl.predict(X, off)


def eval_prob_cells(df, p_model, fold, source_label, formal, fam_list,
                    baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                    include_formal=True, seed_base=0):
    out = {}
    if df is None or len(df) == 0:
        return out
    df = df.copy()
    df["_p_model"] = np.asarray(p_model, float)
    for fi, fam in enumerate(fam_list):
        sub = df[df["family"] == fam].copy() if fam != "ALL" else df.copy()
        if len(sub) < MIN_CELL_N:
            out[fam] = {"n": int(len(sub)), "insufficient": True}
            continue
        cell = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "hit_rate": float(sub["y"].mean()), "mean_p_B1": float(sub["p_B1"].mean()),
                "mean_p_model": float(sub["_p_model"].mean()), "baselines": {}}
        for bi, (btag, bcol) in enumerate(baselines):
            ev = F550.boot_two_metrics(
                sub["y"].to_numpy(float), sub["_p_model"].to_numpy(float),
                sub[bcol].to_numpy(float), sub["gid"].astype(str).to_numpy(),
                sub["date"].astype(str).to_numpy(),
                seed=SEED + seed_base + fi * 100 + bi * 17, B=B_BOOT)
            eb = boot_ece_diff(sub["y"].to_numpy(float), sub["_p_model"].to_numpy(float),
                               sub[bcol].to_numpy(float), sub["gid"].astype(str).to_numpy(),
                               sub["date"].astype(str).to_numpy(),
                               seed=SEED + seed_base + fi * 100 + bi * 17 + 5, B=min(B_BOOT, 500))
            ev["ece_model"] = ece10(sub["y"].to_numpy(float), sub["_p_model"].to_numpy(float))
            ev["ece_market"] = ece10(sub["y"].to_numpy(float), sub[bcol].to_numpy(float))
            ev["d_ece"] = eb["delta"]
            ev["ci_gid"]["d_ece"] = eb["ci_gid"]
            ev["ci_date"]["d_ece"] = eb["ci_date"]
            ev["p_gid"]["d_ece"] = eb["p_gid"]
            ev["p_date"]["d_ece"] = eb["p_date"]
            ev["p_cons"]["d_ece"] = eb["p_cons"]
            cell["baselines"][btag] = ev
            if include_formal:
                add_prob_formal(formal, ev, fold, f"{source_label}|{fam}", "SIM_RESID",
                                f"{source_label}_VS_{btag}", baseline=btag)
        ev_raw = F550.boot_two_metrics(
            sub["y"].to_numpy(float), sub["p_sim"].to_numpy(float),
            sub["p_B1"].to_numpy(float), sub["gid"].astype(str).to_numpy(),
            sub["date"].astype(str).to_numpy(),
            seed=SEED + seed_base + fi * 100 + 91, B=B_BOOT)
        cell["raw_sim_joint"] = ev_raw
        out[fam] = cell
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 panel
# ---------------------------------------------------------------------------
def run_frozen_eval(df, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind_summary = None
    try:
        if df is None or p_model is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["combo_ask"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ610_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ610_JOINT_PBP_SGP", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Shadow maker fill-conditional diagnostic (F3 single legs; guardrail 3)
# ---------------------------------------------------------------------------
def run_shadow_maker(f3_single):
    MS = load_mod("maker_fill_simulator", MAKER_SIM)
    sh_all = MS.standardize_shadow_cache(str(SHADOW_SIM))
    raw_rows = int(len(sh_all))
    sh = sh_all.copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
        sh[c] = pd.to_numeric(sh[c], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])) &
            (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
            (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    meta = f3_single.copy()
    meta["ticker"] = meta["ticker"].astype(str)
    meta = meta[["ticker", "market", "p_mkt", "m_sim", "p_single", "date", "gid"]].drop_duplicates("ticker")
    base = sh.merge(meta, on="ticker", how="inner", suffixes=("", "_f"))
    if len(base) == 0:
        return {"shadow_cache_rows": raw_rows, "shadow_nba_rows": 0, "shadow_dates": dates,
                "cells": {}, "insufficient": True, "note": "no shadow rows matched F3 legs"}
    base["date"] = base["slate_date"].astype(str)
    base["gid"] = base["gid"].astype(str)
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").fillna(0).astype(float)
    base["model_p"] = pd.to_numeric(base["p_single"], errors="coerce").fillna(
        pd.to_numeric(base["p_mkt"], errors="coerce"))
    base["side_l"] = base["side_l"].astype(str).str.lower()
    base_pool = base[base["side_l"] == "yes"].copy()
    cells_def = {
        "SH_ALL_NBA_PROPS_YES": base_pool,
        "SH_PTS_YES": base_pool[base_pool["series"] == "KXNBAPTS"],
        "SH_REB_YES": base_pool[base_pool["series"] == "KXNBAREB"],
        "SH_AST_YES": base_pool[base_pool["series"] == "KXNBAAST"],
        "SH_3PT_YES": base_pool[base_pool["series"] == "KXNBA3PT"],
    }
    out_cells = {}
    for name, sub in cells_def.items():
        if len(sub) < 5:
            out_cells[name] = {"n": int(len(sub)), "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 8800 + len(out_cells) * 7,
                                   rate=MAKER, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {k: pt.get(k) for k in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                    "roi_fill_ceil", "roi_fill_ceil_07", "tail_bust_rate", "n_dates", "n_games"]},
                "ci_gid": {k: st.get("ci_gid", {}).get(k) for k in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "ci_date": {k: st.get("ci_date", {}).get(k) for k in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "p_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
        out_cells[name] = co
    # diagnostic model-edge subset AS difference vs base pool
    try:
        arm = base_pool[base_pool["model_p"] > base_pool["ask"] + 0.02].copy()
        if len(arm) >= 10:
            def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
                if len(arm_df) < 5 or len(base_df) < 5:
                    return {"ci": [None, None], "p_two": 1.0, "point": None}
                gids = sorted(set(arm_df[cluster_col].astype(str)) | set(base_df[cluster_col].astype(str)))
                if len(gids) < 3:
                    return {"ci": [None, None], "p_two": 1.0, "point": None}
                code_map = {g: i for i, g in enumerate(gids)}
                C = len(gids)

                def summarize(df):
                    codes = df[cluster_col].astype(str).map(code_map).to_numpy()
                    y = df["hit"].to_numpy(float); f = df[fill_col].to_numpy(float)
                    return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                            np.bincount(codes, weights=y, minlength=C),
                            np.bincount(codes, weights=f, minlength=C),
                            np.bincount(codes, weights=y * f, minlength=C))
                a_n, a_y, a_f, a_yf = summarize(arm_df)
                b_n, b_y, b_f, b_yf = summarize(base_df)

                def as_of(n, y, f, yf):
                    with np.errstate(divide="ignore", invalid="ignore"):
                        return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)
                as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
                as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
                delta_pt = abs(as_a_pt) - abs(as_b_pt)
                rng = np.random.default_rng(seed)
                idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
                An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
                Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
                as_a = as_of(An, Ay, Af, Ayf); as_b = as_of(Bn, By, Bf, Byf)
                draws = (np.abs(as_a) - np.abs(as_b))[np.isfinite(np.abs(as_a) - np.abs(as_b))]
                if len(draws) < 10:
                    return {"ci": [None, None], "p_two": 1.0, "point": delta_pt,
                            "arm_as": as_a_pt, "base_as": as_b_pt}
                p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
                p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
                return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                        "p_two": float(min(1.0, 2 * min(p_lo, p_hi))), "point": delta_pt,
                        "arm_as": as_a_pt, "base_as": as_b_pt}
            out_cells["SH_MODEL_EDGE_AS"] = {
                "n": int(len(arm)),
                "bid": boot_as_diff(arm, base_pool, "fill_bid", "gid"),
                "date_bid": boot_as_diff(arm, base_pool, "fill_bid", "slate_date"),
            }
    except Exception as e:
        out_cells["SH_MODEL_EDGE_AS"] = {"error": str(e)}
    log(f"Shadow maker: cache_rows={raw_rows:,}, filtered NBA rows={len(sh):,}, matched={len(base):,}, "
        f"dates={len(dates)} (<15 diagnostic only)")
    return {"shadow_cache_rows": raw_rows, "shadow_filtered_rows": int(len(sh)),
            "shadow_nba_rows": int(len(base)), "shadow_pair_rows": 0,
            "shadow_dates": dates, "cells": out_cells,
            "note": "maker fill-conditional simulation via maker_fill_simulator.py on "
                    "fbq404_work/shadow_sim.parquet; shadow covers <15 ET dates -> diagnostic only, "
                    "cannot qualify EDGE/DEPLOYABLE FIX maker/AS claim"}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {
        "study": STUDY, "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "Quarter-by-quarter NBA joint game-script / PBP 50k-draw Monte Carlo "
                     "simulator (blowout pulls, foul trouble, pace & usage reallocation) for "
                     "same-game 2-6 leg parlay hit calibration, 80-94c co-bust tail ECE and "
                     "real Kalshi ceil-fee + RFQ combo ROI vs independent & B1/Kalshi mid.",
        "config": {
            "n_draws_eval": N_DRAWS, "n_inner_tuning": N_INNER,
            "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "combo_maker_fee": COMBO_MAKER, "spread_max": SPREAD_MAX,
            "rfq_markup_per_extra_leg": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "simulator": "50,000 draws/game: Q1-Q4 + OT quarter score-margin paths "
                         "(common pace shock + team pace + common/individual quarter noise), "
                         "team pace/points/reb/ast/tpm totals, per-player shared usage latent, "
                         "Q1-Q3 foul-trouble Poisson draws with minute truncation, "
                         "team-coach-specific Q3/Q4 blowout starter-pull loss (empirical 2023-26), "
                         "teammate/opponent share reallocation with residual bench share, "
                         "negative-binomial stat counts; leg marginals anchored to pre-tip "
                         "market/fair probabilities via rank-uniform copula mapping so the "
                         "simulator isolates pure joint game-script structure.",
        },
    }

    nf, pg_raw, pull_coef, feat_audit = build_nba_features()
    hist_legs, hist_audit = load_nba_hist_legs(nf)
    f3_legs, f3_cov = load_nba_f3_legs(nf, pg_raw)
    hist_alt_tail, hist_tail_audit = load_hist_alt_tail(nf)
    f3_alt_tail, f3_tail_audit = load_f3_tail(nf, pg_raw)
    results["coverage"] = f3_cov
    results["historical_audit"] = {"nba": hist_audit, "tail": hist_tail_audit}
    results["f3_tail_audit"] = f3_tail_audit
    results["feature_audit"] = feat_audit
    results["pull_coef_teams"] = pull_coef
    results["coverage_gate"] = bool(f3_cov.get("full_f3_coverage_gate", False))

    hist_combo, hist_tail, hist_single, hist_sim_audit = run_sim_fold(
        nf, hist_legs, pull_coef, is_f3=False, seed_base=SEED + 1000,
        tail_legs=hist_alt_tail)
    f3_combo, f3_tail, f3_single, f3_sim_audit = run_sim_fold(
        nf, f3_legs, pull_coef, is_f3=True, seed_base=SEED + 500000,
        tail_legs=f3_alt_tail)
    results["sim_audit"] = {
        "hist": {k: float(np.mean([s[k] for s in hist_sim_audit])) for k in hist_sim_audit[0]} if hist_sim_audit else {},
        "f3": {k: float(np.mean([s[k] for s in f3_sim_audit])) for k in f3_sim_audit[0]} if f3_sim_audit else {},
    }

    # single-leg residual model
    single_model = None
    if len(hist_single) >= 100:
        X = make_single_features(hist_single, P_MARKETS)
        off = logit_arr(hist_single["p_mkt"].to_numpy(float))
        single_model = F550.OffsetLogit(C=C_MODEL)
        single_model.fit(X, hist_single["y"].to_numpy(float), off)
    if len(f3_single):
        if single_model is not None:
            f3_single["p_single"] = single_model.predict(
                make_single_features(f3_single, P_MARKETS),
                logit_arr(f3_single["p_mkt"].to_numpy(float)))
        else:
            f3_single["p_single"] = f3_single["p_mkt"]
        f3_single["p_single"] = pd.to_numeric(f3_single["p_single"], errors="coerce").fillna(f3_single["p_mkt"])

    combo_fams = sorted(hist_combo["family"].unique().tolist()) if len(hist_combo) else []
    log(f"Combo families ({len(combo_fams)}): {combo_fams}")

    formal = []
    # Historical F1/F2 combo evaluation
    nba_hist_out = {"F1": {}, "F2": {}}
    for fn, tr_s, te_s in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist_combo[hist_combo["season"].isin(tr_s)].copy()
        te = hist_combo[hist_combo["season"] == te_s].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            nba_hist_out[fn] = {"error": "insufficient", "train_n": len(tr), "test_n": len(te)}
            continue
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fams_tr = sorted(tr["family"].unique().tolist())
        # keep only families present in both train and test
        fams_te = set(te["family"].unique().tolist())
        fam_use = [f for f in fams_tr if f in fams_te]
        if len(fam_use) == 0:
            nba_hist_out[fn] = {"error": "no_common_families"}
            continue
        mdl = fit_resid_model(tr, lambda d: make_combo_features(d, fam_use), fam_use)
        te["p_model"] = predict_resid_model(mdl, te, lambda d: make_combo_features(d, fam_use))
        ev = eval_prob_cells(te, te["p_model"].to_numpy(float), fn, "NBA_HIST_COMBO", formal,
                             fam_use, baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                             include_formal=True, seed_base=1000 + (0 if fn == "F1" else 3000))
        nba_hist_out[fn] = {
            "train_seasons": tr_s, "test_season": te_s, "train_n": int(len(tr)),
            "test_n": int(len(te)), "gid_overlap": int(overlap),
            "gid_overlap_zero": bool(overlap == 0), "cells": ev,
        }
        log(f"NBA combo {fn}: train_n={len(tr):,}, test_n={len(te):,}, gid_overlap={overlap}")
    results["nba_hist_folds"] = nba_hist_out

    # Historical tail ECE folds (F1/F2)
    nba_tail_out = {"F1": {}, "F2": {}}
    for fn, tr_s, te_s in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        if len(hist_tail) == 0 or "season" not in hist_tail.columns:
            nba_tail_out[fn] = {"error": "no_tail_legs"}
            continue
        tr = hist_tail[hist_tail["season"].isin(tr_s)].copy()
        te = hist_tail[hist_tail["season"] == te_s].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            nba_tail_out[fn] = {"error": "insufficient", "train_n": len(tr), "test_n": len(te)}
            continue
        mdl = fit_resid_model(tr, make_tail_features, ["TAIL_COBUST"])
        te["p_model"] = predict_resid_model(mdl, te, make_tail_features)
        ev = eval_prob_cells(te, te["p_model"].to_numpy(float), fn, "NBA_HIST_TAIL_COBUST", formal,
                             ["TAIL_COBUST"], baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                             include_formal=True, seed_base=4000 + (0 if fn == "F1" else 1500))
        nba_tail_out[fn] = {
            "train_n": int(len(tr)), "test_n": int(len(te)), "cells": ev,
            "mean_n_legs": float(te["n_legs"].mean()),
            "tail_event_rate": float(te["y"].mean()),
        }
        log(f"NBA tail {fn}: train_n={len(tr):,}, test_n={len(te):,}, event_rate={te['y'].mean():.3f}")
    results["nba_tail_folds"] = nba_tail_out

    # F3 combo evaluation (full historical train)
    f3_out = {"combo_cells": {}, "roi": {}, "tail": {}, "single_diag": {}}
    if len(hist_combo) >= 100 and len(f3_combo):
        fams_hist = sorted(hist_combo["family"].unique().tolist())
        fams_f3 = set(f3_combo["family"].unique().tolist())
        fams_use = [f for f in fams_hist if f in fams_f3]
        full_mdl = fit_resid_model(hist_combo, lambda d: make_combo_features(d, fams_use), fams_use)
        f3_combo["p_model"] = predict_resid_model(
            full_mdl, f3_combo, lambda d: make_combo_features(d, fams_use))
        f3_out["combo_cells"] = eval_prob_cells(
            f3_combo, f3_combo["p_model"].to_numpy(float), "F3", "NBA_F3_COMBO", formal,
            fams_use, baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
            include_formal=True, seed_base=5000)
        # real-ask RFQ combo ROI
        f3_combo["combo_ask"] = np.clip(
            f3_combo["ask_prod"] * (RFQ_CUT ** (f3_combo["n_legs"].astype(float) - 1.0)), 0.01, 0.98)
        f3_combo["cost"] = f3_combo["combo_ask"] + taker_fee(f3_combo["combo_ask"].to_numpy(float))
        f3_combo["profit"] = f3_combo["y"] - f3_combo["cost"]
        for fi, fam in enumerate(fams_use + ["ALL"]):
            sub = f3_combo.copy() if fam == "ALL" else f3_combo[f3_combo["family"] == fam].copy()
            if len(sub) < MIN_ROI_N:
                f3_out["roi"][fam] = {"n": int(len(sub)), "insufficient": True}
                continue
            st_all = add_roi_formal(
                formal, "F3", f"NBA_F3_ROI|{fam}", "SIM_RESID", "RFQ_ALL", sub,
                sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                seed=SEED + 6100 + fi * 13, family="F3_ROI")
            edge = sub["p_model"] > sub["cost"]
            if int(edge.sum()) >= MIN_ROI_N:
                sub_e = sub[edge].copy()
                st_edge = add_roi_formal(
                    formal, "F3", f"NBA_F3_ROI|{fam}", "SIM_RESID", "RFQ_MODEL_EDGE", sub_e,
                    sub_e["profit"].to_numpy(float), sub_e["cost"].to_numpy(float),
                    seed=SEED + 6200 + fi * 17, family="F3_ROI")
            else:
                st_edge = {"n": int(edge.sum()), "insufficient": True}
            raw_ask = np.clip(sub["ask_prod"].to_numpy(float), 0.01, 0.98)
            raw_cost = raw_ask + taker_fee(raw_ask)
            raw_roi = float(np.sum(sub["y"].to_numpy(float) - raw_cost) / np.sum(raw_cost)) if len(sub) else None
            f3_out["roi"][fam] = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "mean_n_legs": float(sub["n_legs"].mean()),
                "realized_joint_hit": float(sub["y"].mean()),
                "mean_combo_ask": float(sub["combo_ask"].mean()),
                "mean_cost": float(sub["cost"].mean()),
                "mean_model_p": float(sub["p_model"].mean()),
                "mean_mid_joint": float(sub["p_B1"].mean()),
                "roi_raw_no_cut": raw_roi,
                "RFQ_ALL": st_all,
                "RFQ_MODEL_EDGE": st_edge,
            }
    # F3 tail evaluation (full historical tail model)
    if len(hist_tail) >= 100 and len(f3_tail) and "season" in f3_tail.columns:
        tail_mdl = fit_resid_model(hist_tail, make_tail_features, ["TAIL_COBUST"])
        f3_tail["p_model"] = predict_resid_model(tail_mdl, f3_tail, make_tail_features)
        f3_out["tail"] = eval_prob_cells(
            f3_tail, f3_tail["p_model"].to_numpy(float), "F3", "NBA_F3_TAIL_COBUST", formal,
            ["TAIL_COBUST"], baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
            include_formal=True, seed_base=5500)
        f3_out["tail"]["_meta"] = {
            "n": int(len(f3_tail)), "n_dates": int(f3_tail["date"].nunique()),
            "n_games": int(f3_tail["gid"].nunique()),
            "tail_event_rate": float(f3_tail["y"].mean()),
            "mean_n_legs": float(f3_tail["n_legs"].mean()),
        }
    if len(f3_single):
        ev_s = F550.boot_two_metrics(
            f3_single["y"].to_numpy(float), f3_single["p_single"].to_numpy(float),
            f3_single["p_mkt"].to_numpy(float), f3_single["gid"].astype(str).to_numpy(),
            f3_single["date"].astype(str).to_numpy(), seed=SEED + 5600, B=B_BOOT)
        f3_out["single_diag"] = {
            "n": int(len(f3_single)),
            "mean_mid": float(f3_single["p_mkt"].mean()),
            "mean_p_single": float(f3_single["p_single"].mean()),
            "mean_m_sim_raw": float(f3_single["m_sim"].mean()),
            "mean_m_anchor": float(f3_single["m_anchor"].mean()),
            "brier_logloss_vs_mid": ev_s,
        }
    results["f3"] = f3_out

    # primary F3 panel for frozen evaluator: positive RFQ ROI family else largest
    primary_df, primary_p, primary_label = None, None, None
    primary_selection, primary_rfq_roi = None, None
    if len(f3_combo) and "p_model" in f3_combo.columns:
        cand = []
        for fam in combo_fams:
            sub = f3_combo[f3_combo["family"] == fam]
            if len(sub) >= 50:
                st0 = ((f3_out.get("roi") or {}).get(fam) or {}).get("RFQ_ALL", {})
                roi0 = st0.get("roi") if isinstance(st0, dict) else None
                cg0 = st0.get("ci_gid") if isinstance(st0, dict) else None
                cd0 = st0.get("ci_date") if isinstance(st0, dict) else None
                qual0 = (roi0 is not None and roi0 > 0 and
                         cg0 and cg0[0] is not None and cg0[0] > 0 and
                         cd0 and cd0[0] is not None and cd0[0] > 0 and
                         int(sub["date"].nunique()) >= 15)
                cand.append((bool(qual0), float(roi0) if roi0 is not None else -9.0,
                             len(sub), fam, sub))
        cand.sort(reverse=True, key=lambda x: (x[0], x[1], x[2]))
        if cand:
            q0, r0, n0, fam0, sub0 = cand[0]
            primary_df = sub0.copy()
            primary_p = sub0["p_model"].to_numpy(float)
            primary_label = f"F3_REAL_ASK_COMBO:{fam0}"
            primary_selection = "positive_rfq_roi_ci15d" if q0 else "largest_family_fallback"
            primary_rfq_roi = r0
    if SMOKE:
        fe, blind = {"smoke_skip": True}, {"result": "SMOKE_SKIP"}
    else:
        fe, blind = run_frozen_eval(primary_df, primary_p, primary_label)
    results["primary_f3_panel"] = {
        "label": primary_label, "n": int(len(primary_df)) if primary_df is not None else 0,
        "selection": primary_selection, "rfq_all_roi": primary_rfq_roi,
        "structure": "2-6 leg F3 Dec-2026 real Kalshi ask combo cost (prod ask * RFQ_CUT^(n-1) "
                     "+ exact ceil taker fee); p_market column = combo_ask pre-fee so "
                     "frozen_evaluator applies exact ceil taker fees.",
    }
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    if SMOKE:
        results["shadow_maker"] = {"smoke_skip": True}
    else:
        results["shadow_maker"] = run_shadow_maker(f3_single)

    # ---------------- Multiplicity & gates ----------------
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)
    results["formal_tests"] = formal
    results["n_formal_tests"] = len(formal)
    results["multiplicity"] = {
        "n_tests": len(formal),
        "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
    }

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll", "d_ece"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return (cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return (cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
                r.get("n_dates", 0) >= 15)

    def fold_family_pass(fold_name, baseline):
        cells = (nba_hist_out.get(fold_name) or {}).get("cells", {})
        passed = set()
        for fam, cell in cells.items():
            if not isinstance(cell, dict):
                continue
            ok = True
            for metric in ("d_brier", "d_ll"):
                match = [r for r in formal if r["fold"] == fold_name and
                         r.get("cell") == f"NBA_HIST_COMBO|{fam}" and r.get("metric") == metric and
                         r.get("baseline") == baseline and r.get("model") == "SIM_RESID"]
                if not match or not prob_pass(match[0]):
                    ok = False
            if ok:
                passed.add(fam)
        return passed

    def tail_pass(fold_name, baseline):
        ok = True
        for metric in ("d_brier", "d_ll", "d_ece"):
            match = [r for r in formal if r["fold"] == fold_name and
                     r.get("cell") == "NBA_HIST_TAIL_COBUST|TAIL_COBUST" and
                     r.get("metric") == metric and r.get("baseline") == baseline and
                     r.get("model") == "SIM_RESID"]
            if not match or not prob_pass(match[0]):
                ok = False
        # F3 uses a different cell label
        if not ok:
            for metric in ("d_brier", "d_ll", "d_ece"):
                match = [r for r in formal if r["fold"] == fold_name and
                         r.get("cell") == "NBA_F3_TAIL_COBUST|TAIL_COBUST" and
                         r.get("metric") == metric and r.get("baseline") == baseline and
                         r.get("model") == "SIM_RESID"]
                if not match or not prob_pass(match[0]):
                    ok = False
        return ok

    f1_b1 = fold_family_pass("F1", "B1")
    f1_ind = fold_family_pass("F1", "INDEP")
    f2_b1 = fold_family_pass("F2", "B1")
    f2_ind = fold_family_pass("F2", "INDEP")
    common_b1 = sorted(f1_b1 & f2_b1)
    common_ind = sorted(f1_ind & f2_ind)
    common_both = sorted(set(common_b1) & set(common_ind))

    def f3_family_pass(baseline):
        passed = set()
        cells = f3_out.get("combo_cells", {})
        for fam in combo_fams:
            if fam not in cells or not isinstance(cells[fam], dict):
                continue
            ok = True
            for metric in ("d_brier", "d_ll"):
                match = [r for r in formal if r["fold"] == "F3" and
                         r.get("cell") == f"NBA_F3_COMBO|{fam}" and r.get("metric") == metric and
                         r.get("baseline") == baseline and r.get("model") == "SIM_RESID"]
                if not match or not prob_pass(match[0]):
                    ok = False
            if ok:
                passed.add(fam)
        return passed

    f3_mid_pass = f3_family_pass("B1")
    f3_ind_pass = f3_family_pass("INDEP")
    f3_roi_pass_fams = set()
    for r in formal:
        if r["fold"] == "F3" and r.get("metric") == "roi" and roi_pass(r) and \
           str(r.get("cell", "")).startswith("NBA_F3_ROI|"):
            f3_roi_pass_fams.add(r["cell"].split("|", 1)[1])

    tail_f1_b1 = tail_pass("F1", "B1")
    tail_f1_ind = tail_pass("F1", "INDEP")
    tail_f2_b1 = tail_pass("F2", "B1")
    tail_f2_ind = tail_pass("F2", "INDEP")
    tail_f3_b1 = tail_pass("F3", "B1")
    tail_f3_ind = tail_pass("F3", "INDEP")

    # EDGE: F1&F2 matched family beats B1 AND INDEP (Brier+LL); tail passes F1&F2&F3
    # vs B1&INDEP (Brier+LL+ECE); F3 matched family beats Kalshi mid; F3 positive ROI CI>0.
    edge_fams = sorted(set(common_both) & set(f3_mid_pass) & set(f3_roi_pass_fams))
    tail_all = bool(tail_f1_b1 and tail_f1_ind and tail_f2_b1 and tail_f2_ind and
                    tail_f3_b1 and tail_f3_ind)
    EDGE = bool(edge_fams and tail_all and f3_mid_pass and f3_roi_pass_fams)
    # DEPLOYABLE FIX: beats both baselines OOS on joint Brier/LL and tail ECE across F1,F2,F3
    deploy_joint = bool(common_both and f3_mid_pass and f3_ind_pass)
    DEPLOYABLE_FIX = bool(deploy_joint and tail_all)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    results["gates"] = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "coverage_gate": results["coverage_gate"],
        "f1_pass_vs_B1": sorted(f1_b1), "f1_pass_vs_INDEP": sorted(f1_ind),
        "f2_pass_vs_B1": sorted(f2_b1), "f2_pass_vs_INDEP": sorted(f2_ind),
        "f1f2_common_vs_B1": common_b1, "f1f2_common_vs_INDEP": common_ind,
        "f1f2_common_both": common_both,
        "f3_mid_pass_families": sorted(f3_mid_pass),
        "f3_indep_pass_families": sorted(f3_ind_pass),
        "f3_roi_pass_families": sorted(f3_roi_pass_fams),
        "matched_edge_families": edge_fams,
        "tail_pass": {
            "F1_vs_B1": tail_f1_b1, "F1_vs_INDEP": tail_f1_ind,
            "F2_vs_B1": tail_f2_b1, "F2_vs_INDEP": tail_f2_ind,
            "F3_vs_B1": tail_f3_b1, "F3_vs_INDEP": tail_f3_ind, "all": tail_all,
        },
        "rule": "EDGE = matched 2-6 leg family beats BOTH B1_market_close and independent "
                "marginals on F1 & F2 OOS (Brier & log-loss, gid/date clustered CI<0, BH q<=0.05) "
                "AND co-bust tail ECE/Brier/log-loss passes F1,F2,F3 vs both baselines (q<=0.05) "
                "AND F3 Kalshi-mid Brier/LL pass AND positive net-of-fee real-ask RFQ combo ROI "
                "on 15+ ET dates (clustered CI>0, BH q<=0.05). DEPLOYABLE FIX = both-baseline "
                "joint + tail calibration OOS across F1,F2,F3.",
        "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
    }
    results["verdict"] = verdict
    results["bootstrap_B"] = B_BOOT

    js = safe_json(results)
    with open(JSON_OUT, "w") as fh:
        json.dump(js, fh, indent=2)
    log(f"JSON written: {JSON_OUT.name} ({JSON_OUT.stat().st_size/1024:.1f} KB)")

    # ---------------- Markdown report ----------------
    def pct(x):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100*x:.2f}%"

    def fmt(x, d=4):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"

    A = []
    A.append("# FBQ-610: Quarter-by-Quarter NBA Joint Game-Script / PBP 50k-Draw Monte Carlo Simulator")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, B={B_BOOT} gid/ET-date clustered.")
    A.append("")
    A.append("## Method")
    A.append("- **Game-script MC (50,000 draws/game):** Q1-Q4 quarter score paths with shared pace shock, "
             "team pace noise, common and individual quarter scoring noise, integer quarter scores and OT; "
             "team points/reb/ast/tpm totals scale with pace and realized points; per-player shared usage "
             "latent; Q1-Q3 Poisson foul draws with minute truncation; team/coach-specific Q3/Q4 blowout "
             "starter-pull loss calibrated on 2023-26 boxes; teammate/opponent and residual-bench share "
             "reallocation; negative-binomial stat counts.")
    A.append("- **Marginal anchoring:** every leg's simulated CDF is mapped by rank-uniform copula to the "
             "pre-tip market/fair probability (`B1_market_close` / Kalshi mid), isolating pure joint "
             "game-script correlation. Residual logistic model over `logit(B1)` uses sim joint lift and "
             "independent-product lift; fit train folds only; OOS F1/F2/F3.")
    A.append("- **Baselines:** (a) `INDEP` = product of raw simulator marginal hit rates; "
             "(b) `B1` = product of real-vig `consensus_main` fair closes (historical) or Kalshi mid "
             "joint (F3). Co-bust tail: `P(>=2 legs miss)` on all 80-94c YES legs in a game.")
    A.append("- **F3 real asks:** Kalshi main-line YES, spread<=0.05, snapshot nearest T-60m, ET "
             "slate_date, DNP excluded; combo ask = prod(asks) * RFQ_CUT^(n-1) + exact ceil taker fee; "
             "Nov 28-29 excluded.")
    A.append("")
    A.append("## Coverage & Audits")
    A.append(f"- Global Dec-2026 quote_time_log + results.jsonl settled ET dates="
             f"{f3_cov['settled_et_dates_dec']}, valid settled ticker-sides="
             f"{f3_cov['settled_valid_ticker_sides_dec']:,}; full F3 coverage gate={results['coverage_gate']}.")
    A.append(f"- NBA historical real-vig consensus_main YES legs={hist_audit['legs_featured']:,} "
             f"({hist_audit['dates']} dates, {hist_audit['games']:,} games); banned translated_main_fair "
             f"rows={hist_audit['nba_translated_main_fair_banned_rows']:,}; fair==ask rate="
             f"{fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}.")
    A.append(f"- NBA F3 real-ask main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates / "
             f"{f3_cov['f3_legs_games']} games (DNP excluded={f3_cov['main_line_dnp_excluded']}, "
             f"unmatched={f3_cov['main_line_unmatched_box']}).")
    q3 = feat_audit.get("q3_pbp", {})
    pa = feat_audit.get("pull", {})
    sa = results.get("sim_audit", {})
    A.append(f"- Simulator calibration audit: empirical PBP Q3 margin sd={fmt(q3.get('q3_margin_sd'),2)} "
             f"vs simulated {fmt((sa.get('hist') or {}).get('margin_q3_sd'),2)}; empirical |Q3 margin| mean="
             f"{fmt(q3.get('q3_abs_margin_mean'),2)} vs simulated "
             f"{fmt((sa.get('hist') or {}).get('abs_margin_q3_mean'),2)}; simulated OT/tie rate="
             f"{fmt((sa.get('hist') or {}).get('tie_rate'),4)}. Team pull coefs: {pa.get('teams')} teams, "
             f"range [{fmt(pa.get('coef_min'),2)}, {fmt(pa.get('coef_max'),2)}], league starter blowout "
             f"minutes lost={fmt(pa.get('league_starter_blowout_minutes_lost'),2)}.")
    A.append(f"- Combo families ({len(combo_fams)}): {', '.join(combo_fams)}; historical combos="
             f"{len(hist_combo):,} ({hist_combo['gid'].nunique() if len(hist_combo) else 0} games), "
             f"tail rows={len(hist_tail):,}; F3 combos={len(f3_combo):,}, F3 tail rows={len(f3_tail):,}.")
    A.append(f"- Tail sources: historical 80-94c legs are alt-ladder probabilities derived from "
             f"real-vig main nv_over in fs_nba_base (diagnostic tail calibration only, never ROI): "
             f"selected={hist_tail_audit.get('selected_legs')} over {hist_tail_audit.get('games')} games; "
             f"F3 80-94c legs are real Kalshi asks: raw={f3_tail_audit.get('raw_80_94_legs')}, "
             f"selected={f3_tail_audit.get('selected_legs')} over {f3_tail_audit.get('games')} games.")
    A.append("")
    A.append("## Historical OOS Joint Hit vs B1 & Independent (Brier vs B1, cluster CI; full cells in JSON)")
    A.append("| Fold | Family | n | legs | d_Brier B1 | CI_gid | d_LL B1 | CI_gid | d_ECE B1 | d_Brier INDEP | d_Brier INDEP CI |")
    A.append("|---|---|---:|---:|---:|---|---:|---|---:|---:|---|")
    for fn in ["F1", "F2"]:
        cells = (nba_hist_out.get(fn) or {}).get("cells", {})
        for fam, cell in cells.items():
            if not isinstance(cell, dict) or "baselines" not in cell:
                continue
            b = cell["baselines"].get("B1", {})
            ind = cell["baselines"].get("INDEP", {})
            A.append(f"| {fn} | {fam} | {cell.get('n',0)} | {fam} | {fmt(b.get('d_brier'))} | "
                     f"{ci_str(b.get('ci_gid',{}).get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                     f"{ci_str(b.get('ci_gid',{}).get('d_ll'))} | {fmt(b.get('d_ece'))} | "
                     f"{fmt(ind.get('d_brier'))} | {ci_str(ind.get('ci_gid',{}).get('d_brier'))} |")
    A.append("")
    A.append("## Simultaneous 80-94c Co-Bust Tail Calibration P(>=2 legs miss)")
    A.append("| Fold | n_games | n_legs_mean | event rate | model ECE | B1 ECE | INDEP ECE | d_Brier B1 | d_Brier INDEP | d_LL B1 | d_LL INDEP | d_ECE B1 CI |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for fn, containers in [("F1", nba_tail_out), ("F2", nba_tail_out), ("F3", f3_out)]:
        if fn == "F3":
            cell = (containers.get("tail") or {}).get("TAIL_COBUST")
            if not isinstance(cell, dict) or "baselines" not in cell:
                continue
            meta = containers.get("tail", {}).get("_meta", {})
        else:
            cell = (containers.get(fn) or {}).get("cells", {}).get("TAIL_COBUST")
            meta = containers.get(fn) or {}
            if not isinstance(cell, dict) or "baselines" not in cell:
                continue
        b = cell["baselines"].get("B1", {}); ind = cell["baselines"].get("INDEP", {})
        A.append(f"| {fn} | {meta.get('n_games', cell.get('n_games',0))} | "
                 f"{fmt(meta.get('mean_n_legs'),2)} | {fmt(cell.get('hit_rate'),3)} | "
                 f"{fmt(b.get('ece_model'))} | {fmt(b.get('ece_market'))} | {fmt(ind.get('ece_market'))} | "
                 f"{fmt(b.get('d_brier'))} | {fmt(ind.get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                 f"{fmt(ind.get('d_ll'))} | {ci_str(b.get('ci_gid',{}).get('d_ece'))} |")
    A.append("")
    A.append("## F3 Dec-2026 Real Kalshi Ask 2-6 Leg Combos (RFQ_CUT^(n-1) + exact ceil taker fee)")
    A.append("| Family | n | dates | legs | hit | mean mid joint | model p | mean cost | d_Brier mid | d_LL mid | ROI RFQ_ALL | CI_gid ROI |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for fam, co in (f3_out.get("roi") or {}).items():
        if not isinstance(co, dict) or co.get("insufficient"):
            continue
        st = co.get("RFQ_ALL", {}) or {}
        cell = (f3_out.get("combo_cells") or {}).get(fam, {})
        b = (cell.get("baselines", {}) or {}).get("B1", {}) if isinstance(cell, dict) else {}
        A.append(f"| {fam} | {co.get('n')} | {co.get('n_dates')} | {fmt(co.get('mean_n_legs'),1)} | "
                 f"{fmt(co.get('realized_joint_hit'),3)} | {fmt(co.get('mean_mid_joint'),3)} | "
                 f"{fmt(co.get('mean_model_p'),3)} | {fmt(co.get('mean_cost'),3)} | "
                 f"{fmt(b.get('d_brier'))} | {fmt(b.get('d_ll'))} | {pct(st.get('roi'))} | "
                 f"{ci_str(st.get('ci_gid'))} |")
    A.append("")
    A.append("## Shadow Maker Fill-Conditional Diagnostic (maker_fill_simulator.py; <15 dates -> diagnostic only)")
    sh = results.get("shadow_maker", {})
    A.append(f"- shadow cache rows={sh.get('shadow_cache_rows',0):,}, filtered NBA rows="
             f"{sh.get('shadow_filtered_rows',0):,}, matched F3 rows={sh.get('shadow_nba_rows',0):,}, "
             f"shadow ET dates={len(sh.get('shadow_dates',[]))}; strict min ask<=L at bid and bid+1c.")
    for name, co in (sh.get("cells") or {}).items():
        if not isinstance(co, dict) or "bid" not in co or not isinstance(co.get("bid"), dict):
            continue
        if not isinstance(co.get("ci_gid"), dict) and not isinstance(co.get("bid").get("point"), dict):
            continue
        pt = (co.get("bid") or {}).get("point", {}) or {}
        if not isinstance(pt, dict):
            continue
        A.append(f"- {name}: n={co.get('n')}, fills={pt.get('n_fill')}, fill_rate={fmt(pt.get('fill_rate'),3)}, "
                 f"y_fill={fmt(pt.get('y_fill'),4)}, AS={fmt(pt.get('adverse_vs_all'),4)}, "
                 f"ROI_fill={pct(pt.get('roi_fill_ceil'))}, CI_gid="
                 f"{ci_str((co.get('bid') or {}).get('ci_gid',{}).get('roi_fill_ceil'))}.")
    A.append("")
    A.append("## Frozen Evaluator / Blind Recompute & Gates")
    A.append(f"- Primary F3 panel: {primary_label} n={len(primary_df) if primary_df is not None else 0} "
             f"selection={primary_selection}; frozen_evaluator metrics="
             f"{json.dumps(fe.get('metrics')) if fe else 'n/a'}; "
             f"blind_recompute={blind.get('result') if isinstance(blind, dict) else None}.")
    A.append(f"- Gate axis: F1 pass vs B1={sorted(f1_b1)}, vs INDEP={sorted(f1_ind)}; "
             f"F2 vs B1={sorted(f2_b1)}, vs INDEP={sorted(f2_ind)}; common both={common_both}; "
             f"F3 mid pass={sorted(f3_mid_pass)}; F3 INDEP pass={sorted(f3_ind_pass)}; "
             f"F3 ROI pass={sorted(f3_roi_pass_fams)}; matched edge families={edge_fams}; "
             f"tail pass={results['gates']['tail_pass']}.")
    A.append(f"- **EDGE={EDGE}; DEPLOYABLE_FIX={DEPLOYABLE_FIX}; verdict={verdict}.** The simulator's "
             f"anchored marginals equal the market marginals by construction, so any OOS edge is pure "
             f"joint game-script correlation; nothing is wired live.")
    A.append("")
    A.append("## Guardrails")
    A.append("- CoS-064: ET slate_date from UTC->America/New_York; Nov 28-29 excluded; zero "
             "translated_main_fair/synthetic-ask rows; real-vig consensus_main / real Kalshi asks only; "
             "DNP excluded; shadow maker sim via maker_fill_simulator.py on "
             "fbq404_work/shadow_sim.parquet; no SQLite written (only read-only odds_hist.db schema probe; no rows used); no live wiring, API calls, "
             "secrets, bets, or git commit/push. Temp prediction files deleted after frozen_evaluator+blind_recompute.")
    A.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`; 5-line summary "
             f"appended to MASTER_FINDINGS.md.")
    with open(MD_OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")
    log(f"Markdown written: {MD_OUT.name}")

    # 5-line verified summary append
    marker = "## FBQ-610 verified summary (2026-12-25)"
    lines = [
        f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); quarter-by-quarter "
        f"50,000-draw/game NBA joint game-script MC with blowout pulls, foul trouble, pace & usage "
        f"reallocation; anchored marginals=B1/mid; formal tests={len(formal)}, "
        f"BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}, "
        f"B={B_BOOT} gid/ET-date clustered.",
        f"2. **OOS vs B1/INDEP:** F1 vs B1={sorted(f1_b1)}, F2 vs B1={sorted(f2_b1)}, "
        f"F1/F2 common both={common_both}; F3 Kalshi-mid pass={sorted(f3_mid_pass)}, "
        f"F3 real-ask RFQ ROI pass={sorted(f3_roi_pass_fams)}; full cells in JSON.",
        f"3. **Co-bust tail 80-94c P(>=2 miss):** tail pass F1={tail_f1_b1}/{tail_f1_ind}, "
        f"F2={tail_f2_b1}/{tail_f2_ind}, F3={tail_f3_b1}/{tail_f3_ind} (vs B1/vs INDEP); "
        f"sim Q3 margin sd={fmt((sa.get('hist') or {}).get('margin_q3_sd'),2)} vs empirical "
        f"{fmt(q3.get('q3_margin_sd'),2)}; team pull coefs {pa.get('teams')} teams.",
        f"4. **Coverage/F3:** Dec-2026 settled ET dates={f3_cov['settled_et_dates_dec']} "
        f"(>=15 gate={f3_cov.get('multi_date_gate_15plus')}), valid ticker-sides="
        f"{f3_cov['settled_valid_ticker_sides_dec']:,}, F3 real-ask main legs={f3_cov['f3_legs']:,} "
        f"over {f3_cov['f3_legs_dates']} dates/{f3_cov['f3_legs_games']} games; historical "
        f"consensus_main YES legs={hist_audit['legs_featured']:,}; zero translated_main_fair used; "
        f"F3 combos={len(f3_combo):,}, tail rows={len(f3_tail):,}.",
        f"5. **Artifacts/guardrails:** `{STEM}.py/.json/.md` + this 5-line append; ET slate_date, "
        f"Nov 28-29 excluded, real-vig/Kalshi asks only, DNP excluded, shadow maker_fill_simulator.py "
        f"on shadow_sim.parquet rows={sh.get('shadow_cache_rows',0):,} dates={len(sh.get('shadow_dates',[]))} "
        f"(<15 diagnostic); frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else None} "
        f"on F3 primary panel; temp preds deleted; no SQLite/live wiring/API/secrets/bets/git push.",
    ]
    try:
        if SMOKE:
            raise RuntimeError("smoke_skip_master_append")
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"formal={len(formal)} bh={results['multiplicity']['bh_le_005']} "
        f"holm={results['multiplicity']['holm_le_005']}")
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "n_formal_tests": len(formal), "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "coverage_gate": results["coverage_gate"],
        "f1_b1": sorted(f1_b1), "f2_b1": sorted(f2_b1), "common_both": common_both,
        "f3_mid_pass": sorted(f3_mid_pass), "f3_roi_pass": sorted(f3_roi_pass_fams),
        "tail_pass": results["gates"]["tail_pass"],
        "frozen_eval": results.get("frozen_evaluator", {}).get("metrics"),
        "blind_result": (results.get("blind_recompute") or {}).get("result")
        if isinstance(results.get("blind_recompute"), dict) else None,
    }), indent=2))



def render_from_json():
    """Render markdown report + 5-line MASTER_FINDINGS append from saved JSON
    (no re-simulation; used to recover report rendering after a formatting fix)."""
    j = json.load(open(JSON_OUT))
    results = j
    STEM_LOCAL = STEM
    def pct(x):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100*x:.2f}%"
    def fmt(x, d=4):
        return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"
    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"
    f3_cov = results["coverage"]
    hist_audit = results["historical_audit"]["nba"]
    hist_tail_audit = results["historical_audit"].get("tail", {})
    f3_tail_audit = results.get("f3_tail_audit", {})
    feat_audit = results.get("feature_audit", {})
    q3 = feat_audit.get("q3_pbp", {})
    pa = feat_audit.get("pull", {})
    sa = results.get("sim_audit", {})
    nba_hist_out = results.get("nba_hist_folds", {})
    nba_tail_out = results.get("nba_tail_folds", {})
    f3_out = results.get("f3", {})
    formal = results.get("formal_tests", [])
    gates = results.get("gates", {})
    verdict = results.get("verdict")
    EDGE = gates.get("EDGE"); DEPLOYABLE_FIX = gates.get("DEPLOYABLE_FIX")
    combo_fams = sorted({fam for fn in ("F1", "F2") for fam in ((nba_hist_out.get(fn) or {}).get("cells", {}) or {}).keys()})
    hist_combo = {"__meta__": True}
    hc_n = sum(((nba_hist_out.get(fn) or {}).get("test_n", 0) or 0) for fn in ("F1", "F2"))
    hist_tail_n = ((nba_tail_out.get("F2") or {}).get("test_n", 0) or 0)
    f3_combo_n = int(results.get("primary_f3_panel", {}).get("n") or 0)
    f3_tail_n = int((f3_out.get("tail", {}).get("_meta", {}) or {}).get("n") or 0)
    primary_label = results.get("primary_f3_panel", {}).get("label")
    primary_selection = results.get("primary_f3_panel", {}).get("selection")
    primary_n = int(results.get("primary_f3_panel", {}).get("n") or 0)
    fe = results.get("frozen_evaluator", {})
    blind = results.get("blind_recompute", {}) or {}
    sh = results.get("shadow_maker", {})
    f1_b1 = gates.get("f1_pass_vs_B1", []); f1_ind = gates.get("f1_pass_vs_INDEP", [])
    f2_b1 = gates.get("f2_pass_vs_B1", []); f2_ind = gates.get("f2_pass_vs_INDEP", [])
    common_both = gates.get("f1f2_common_both", [])
    f3_mid_pass = gates.get("f3_mid_pass_families", [])
    f3_ind_pass = gates.get("f3_indep_pass_families", [])
    f3_roi_pass_fams = gates.get("f3_roi_pass_families", [])
    edge_fams = gates.get("matched_edge_families", [])
    tp = gates.get("tail_pass", {})
    tail_f1_b1 = tp.get("F1_vs_B1"); tail_f1_ind = tp.get("F1_vs_INDEP")
    tail_f2_b1 = tp.get("F2_vs_B1"); tail_f2_ind = tp.get("F2_vs_INDEP")
    tail_f3_b1 = tp.get("F3_vs_B1"); tail_f3_ind = tp.get("F3_vs_INDEP")
    A = []
    A.append("# FBQ-610: Quarter-by-Quarter NBA Joint Game-Script / PBP 50k-Draw Monte Carlo Simulator")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, B={results.get('bootstrap_B', B_BOOT)} gid/ET-date clustered.")
    A.append("")
    A.append("## Method")
    A.append("- **Game-script MC (50,000 draws/game):** Q1-Q4 quarter score paths with shared pace shock, "
             "team pace noise, common and individual quarter scoring noise, integer quarter scores and OT; "
             "team points/reb/ast/tpm totals scale with pace and realized points; per-player shared usage "
             "latent; Q1-Q3 Poisson foul draws with minute truncation; team/coach-specific Q3/Q4 blowout "
             "starter-pull loss calibrated on 2023-26 boxes; teammate/opponent and residual-bench share "
             "reallocation; negative-binomial stat counts.")
    A.append("- **Marginal anchoring:** every leg's simulated CDF is mapped by rank-uniform copula to the "
             "pre-tip market/fair probability (`B1_market_close` / Kalshi mid), isolating pure joint "
             "game-script correlation. Residual logistic model over `logit(B1)` uses sim joint lift and "
             "independent-product lift; fit train folds only; OOS F1/F2/F3.")
    A.append("- **Baselines:** (a) `INDEP` = product of raw simulator marginal hit rates; "
             "(b) `B1` = product of real-vig `consensus_main` fair closes (historical) or Kalshi mid "
             "joint (F3). Co-bust tail: `P(>=2 legs miss)` on all 80-94c YES legs in a game.")
    A.append("- **F3 real asks:** Kalshi main-line YES, spread<=0.05, snapshot nearest T-60m, ET "
             "slate_date, DNP excluded; combo ask = prod(asks) * RFQ_CUT^(n-1) + exact ceil taker fee; "
             "Nov 28-29 excluded.")
    A.append("")
    A.append("## Coverage & Audits")
    A.append(f"- Global Dec-2026 quote_time_log + results.jsonl settled ET dates="
             f"{f3_cov['settled_et_dates_dec']}, valid settled ticker-sides="
             f"{f3_cov['settled_valid_ticker_sides_dec']:,}; full F3 coverage gate={results['coverage_gate']}.")
    A.append(f"- NBA historical real-vig consensus_main YES legs={hist_audit['legs_featured']:,} "
             f"({hist_audit['dates']} dates, {hist_audit['games']:,} games); banned translated_main_fair "
             f"rows={hist_audit['nba_translated_main_fair_banned_rows']:,}; fair==ask rate="
             f"{fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}.")
    A.append(f"- NBA F3 real-ask main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates / "
             f"{f3_cov['f3_legs_games']} games (DNP excluded={f3_cov['main_line_dnp_excluded']}, "
             f"unmatched={f3_cov['main_line_unmatched_box']}).")
    A.append(f"- Simulator calibration audit: empirical PBP Q3 margin sd={fmt(q3.get('q3_margin_sd'),2)} "
             f"vs simulated {fmt((sa.get('hist') or {}).get('margin_q3_sd'),2)}; empirical |Q3 margin| mean="
             f"{fmt(q3.get('q3_abs_margin_mean'),2)} vs simulated "
             f"{fmt((sa.get('hist') or {}).get('abs_margin_q3_mean'),2)}; simulated OT/tie rate="
             f"{fmt((sa.get('hist') or {}).get('tie_rate'),4)}. Team pull coefs: {pa.get('teams')} teams, "
             f"range [{fmt(pa.get('coef_min'),2)}, {fmt(pa.get('coef_max'),2)}], league starter blowout "
             f"minutes lost={fmt(pa.get('league_starter_blowout_minutes_lost'),2)}.")
    A.append(f"- Combo families ({len(combo_fams)}): {', '.join(combo_fams)}; historical OOS combo rows="
             f"{hc_n:,}, tail rows={hist_tail_n:,}; F3 primary combos={f3_combo_n:,}, F3 tail rows={f3_tail_n:,}.")
    A.append(f"- Tail sources: historical 80-94c legs are alt-ladder probabilities derived from "
             f"real-vig main nv_over in fs_nba_base (diagnostic tail calibration only, never ROI): "
             f"selected={hist_tail_audit.get('selected_legs')} over {hist_tail_audit.get('games')} games; "
             f"F3 80-94c legs are real Kalshi asks: raw={f3_tail_audit.get('raw_80_94_legs')}, "
             f"selected={f3_tail_audit.get('selected_legs')} over {f3_tail_audit.get('games')} games.")
    A.append("")
    A.append("## Historical OOS Joint Hit vs B1 & Independent (Brier vs B1, cluster CI; full cells in JSON)")
    A.append("| Fold | Family | n | legs | d_Brier B1 | CI_gid | d_LL B1 | CI_gid | d_ECE B1 | d_Brier INDEP | d_Brier INDEP CI |")
    A.append("|---|---|---:|---:|---:|---|---:|---|---:|---:|---|")
    for fn in ["F1", "F2"]:
        cells = (nba_hist_out.get(fn) or {}).get("cells", {})
        for fam, cell in cells.items():
            if not isinstance(cell, dict) or "baselines" not in cell:
                continue
            b = cell["baselines"].get("B1", {})
            ind = cell["baselines"].get("INDEP", {})
            A.append(f"| {fn} | {fam} | {cell.get('n',0)} | {fam} | {fmt(b.get('d_brier'))} | "
                     f"{ci_str(b.get('ci_gid',{}).get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                     f"{ci_str(b.get('ci_gid',{}).get('d_ll'))} | {fmt(b.get('d_ece'))} | "
                     f"{fmt(ind.get('d_brier'))} | {ci_str(ind.get('ci_gid',{}).get('d_brier'))} |")
    A.append("")
    A.append("## Simultaneous 80-94c Co-Bust Tail Calibration P(>=2 legs miss)")
    A.append("| Fold | n_games | n_legs_mean | event rate | model ECE | B1 ECE | INDEP ECE | d_Brier B1 | d_Brier INDEP | d_LL B1 | d_LL INDEP | d_ECE B1 CI |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for fn in ("F1", "F2", "F3"):
        if fn == "F3":
            cell = (f3_out.get("tail") or {}).get("TAIL_COBUST")
            meta = (f3_out.get("tail") or {}).get("_meta", {})
        else:
            cell = (nba_tail_out.get(fn) or {}).get("cells", {}).get("TAIL_COBUST")
            meta = nba_tail_out.get(fn) or {}
        if not isinstance(cell, dict) or "baselines" not in cell:
            continue
        b = cell["baselines"].get("B1", {}); ind = cell["baselines"].get("INDEP", {})
        A.append(f"| {fn} | {meta.get('n_games', cell.get('n_games',0))} | "
                 f"{fmt(meta.get('mean_n_legs'),2)} | {fmt(cell.get('hit_rate'),3)} | "
                 f"{fmt(b.get('ece_model'))} | {fmt(b.get('ece_market'))} | {fmt(ind.get('ece_market'))} | "
                 f"{fmt(b.get('d_brier'))} | {fmt(ind.get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                 f"{fmt(ind.get('d_ll'))} | {ci_str(b.get('ci_gid',{}).get('d_ece'))} |")
    A.append("")
    A.append("## F3 Dec-2026 Real Kalshi Ask 2-6 Leg Combos (RFQ_CUT^(n-1) + exact ceil taker fee)")
    A.append("| Family | n | dates | legs | hit | mean mid joint | model p | mean cost | d_Brier mid | d_LL mid | ROI RFQ_ALL | CI_gid ROI |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for fam, co in (f3_out.get("roi") or {}).items():
        if not isinstance(co, dict) or co.get("insufficient"):
            continue
        st = co.get("RFQ_ALL", {}) or {}
        cell = (f3_out.get("combo_cells") or {}).get(fam, {})
        b = (cell.get("baselines", {}) or {}).get("B1", {}) if isinstance(cell, dict) else {}
        A.append(f"| {fam} | {co.get('n')} | {co.get('n_dates')} | {fmt(co.get('mean_n_legs'),1)} | "
                 f"{fmt(co.get('realized_joint_hit'),3)} | {fmt(co.get('mean_mid_joint'),3)} | "
                 f"{fmt(co.get('mean_model_p'),3)} | {fmt(co.get('mean_cost'),3)} | "
                 f"{fmt(b.get('d_brier'))} | {fmt(b.get('d_ll'))} | {pct(st.get('roi'))} | "
                 f"{ci_str(st.get('ci_gid'))} |")
    A.append("")
    A.append("## Shadow Maker Fill-Conditional Diagnostic (maker_fill_simulator.py; <15 dates -> diagnostic only)")
    A.append(f"- shadow cache rows={sh.get('shadow_cache_rows',0):,}, filtered NBA rows="
             f"{sh.get('shadow_filtered_rows',0):,}, matched F3 rows={sh.get('shadow_nba_rows',0):,}, "
             f"shadow ET dates={len(sh.get('shadow_dates',[]))}; strict min ask<=L at bid and bid+1c.")
    for name, co in (sh.get("cells") or {}).items():
        if not isinstance(co, dict) or not isinstance(co.get("bid"), dict):
            continue
        pt = co.get("bid", {}).get("point", {})
        if not isinstance(pt, dict):
            continue
        A.append(f"- {name}: n={co.get('n')}, fills={pt.get('n_fill')}, fill_rate={fmt(pt.get('fill_rate'),3)}, "
                 f"y_fill={fmt(pt.get('y_fill'),4)}, AS={fmt(pt.get('adverse_vs_all'),4)}, "
                 f"ROI_fill={pct(pt.get('roi_fill_ceil'))}, CI_gid="
                 f"{ci_str(co.get('bid',{}).get('ci_gid',{}).get('roi_fill_ceil'))}.")
    if isinstance((sh.get("cells") or {}).get("SH_MODEL_EDGE_AS"), dict):
        me = sh["cells"]["SH_MODEL_EDGE_AS"]
        A.append(f"- Model-edge AS diagnostic: n={me.get('n')}, bid={json.dumps(me.get('bid'))}, "
                 f"date_bid={json.dumps(me.get('date_bid'))}.")
    A.append("")
    A.append("## Frozen Evaluator / Blind Recompute & Gates")
    A.append(f"- Primary F3 panel: {primary_label} n={primary_n} selection={primary_selection}; "
             f"frozen_evaluator metrics={json.dumps(fe.get('metrics')) if fe else 'n/a'}; "
             f"blind_recompute={blind.get('result') if isinstance(blind, dict) else None}.")
    A.append(f"- Gate axis: F1 pass vs B1={f1_b1}, vs INDEP={f1_ind}; F2 vs B1={f2_b1}, "
             f"vs INDEP={f2_ind}; common both={common_both}; F3 mid pass={f3_mid_pass}; "
             f"F3 INDEP pass={f3_ind_pass}; F3 ROI pass={f3_roi_pass_fams}; matched edge families={edge_fams}; "
             f"tail pass={tp}.")
    A.append(f"- **EDGE={EDGE}; DEPLOYABLE_FIX={DEPLOYABLE_FIX}; verdict={verdict}.** The simulator's "
             f"anchored marginals equal the market marginals by construction, so any OOS edge is pure "
             f"joint game-script correlation; nothing is wired live.")
    A.append("")
    A.append("## Guardrails")
    A.append("- CoS-064: ET slate_date from UTC->America/New_York; Nov 28-29 excluded; zero "
             "translated_main_fair/synthetic-ask rows; real-vig consensus_main / real Kalshi asks only "
             "(historical tail diagnostic uses alt-ladder probabilities derived from real-vig main "
             "nv_over, never ROI); DNP excluded; shadow maker sim via maker_fill_simulator.py on "
             "fbq404_work/shadow_sim.parquet; no SQLite written (only read-only odds_hist.db schema probe; no rows used); no live wiring, API calls, "
             "secrets, bets, or git commit/push. Temp prediction files deleted after frozen_evaluator+blind_recompute.")
    A.append(f"- Artifacts: script `{STEM_LOCAL}.py`, JSON `{STEM_LOCAL}.json`, report `{STEM_LOCAL}.md`; 5-line summary "
             f"appended to MASTER_FINDINGS.md.")
    with open(MD_OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")
    log(f"Markdown written from JSON: {MD_OUT.name}")
    marker = "## FBQ-610 verified summary (2026-12-25)"
    lines = [
        f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); quarter-by-quarter "
        f"50,000-draw/game NBA joint game-script MC with blowout pulls, foul trouble, pace & usage "
        f"reallocation; anchored marginals=B1/mid; formal tests={len(formal)}, "
        f"BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}, "
        f"B={results.get('bootstrap_B', B_BOOT)} gid/ET-date clustered.",
        f"2. **OOS vs B1/INDEP:** F1 vs B1={sorted(f1_b1)}, F2 vs B1={sorted(f2_b1)}, "
        f"F1/F2 common both={common_both}; F3 Kalshi-mid pass={sorted(f3_mid_pass)}, "
        f"F3 real-ask RFQ ROI pass={sorted(f3_roi_pass_fams)}; full cells in JSON.",
        f"3. **Co-bust tail 80-94c P(>=2 miss):** tail pass F1={tail_f1_b1}/{tail_f1_ind}, "
        f"F2={tail_f2_b1}/{tail_f2_ind}, F3={tail_f3_b1}/{tail_f3_ind} (vs B1/vs INDEP; historical "
        f"tail legs are alt-ladder probabilities derived from real-vig main nv_over, diagnostic only); "
        f"sim Q3 margin sd={fmt((sa.get('hist') or {}).get('margin_q3_sd'),2)} vs empirical "
        f"{fmt(q3.get('q3_margin_sd'),2)}; team pull coefs {pa.get('teams')} teams.",
        f"4. **Coverage/F3:** Dec-2026 settled ET dates={f3_cov['settled_et_dates_dec']} "
        f"(>=15 gate={f3_cov.get('multi_date_gate_15plus')}), valid ticker-sides="
        f"{f3_cov['settled_valid_ticker_sides_dec']:,}, F3 real-ask main legs={f3_cov['f3_legs']:,} "
        f"over {f3_cov['f3_legs_dates']} dates/{f3_cov['f3_legs_games']} games; historical "
        f"consensus_main YES legs={hist_audit['legs_featured']:,}; zero translated_main_fair used; "
        f"F3 primary panel n={f3_combo_n:,}, F3 tail rows={f3_tail_n:,}.",
        f"5. **Artifacts/guardrails:** `{STEM_LOCAL}.py/.json/.md` + this 5-line append; ET slate_date, "
        f"Nov 28-29 excluded, real-vig/Kalshi asks only, DNP excluded, shadow maker_fill_simulator.py "
        f"on shadow_sim.parquet rows={sh.get('shadow_cache_rows',0):,} dates={len(sh.get('shadow_dates',[]))} "
        f"(<15 diagnostic); frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else None} "
        f"on F3 primary panel; temp preds deleted; no SQLite/live wiring/API/secrets/bets/git push.",
    ]
    try:
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")


if __name__ == "__main__":
    if os.environ.get("FBQ610_RENDER_ONLY") == "1":
        render_from_json()
    else:
        main()
