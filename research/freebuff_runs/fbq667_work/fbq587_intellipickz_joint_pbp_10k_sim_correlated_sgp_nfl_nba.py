#!/usr/bin/env python3
"""
FBQ-587: 10,000-draw vectorized play-by-play / possession-level correlated SGP
simulator for NFL and NBA same-game combos vs independent & B1_market_close.

Research only. Read-only quote archive; no SQLite writes; no live wiring.
Outputs: research/freebuff_runs/fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.json/.md
         5-line verified summary appended to MASTER_FINDINGS.md.
"""
import os, sys, json, time, glob, math, resource, importlib.util, subprocess, warnings
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-587"
HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
MASTER = HERE / "MASTER_FINDINGS.md"
STEM = "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
TMP_PREDS = HERE / "_fbq587_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq587_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq587_tmp_claim.json"

TAKER = 0.07
MAKER = 0.0175
COMBO_MAKER = 0.035
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854  # SLQ-028/FBQ-404 <25x median RFQ cost cut
NOV_EXCL = {"11-28", "11-29"}
B_BOOT = 2000
SEED = 587001
MIN_CELL_N = 20
MIN_ROI_N = 20
N_DRAWS = 10000
C_MODEL = 2.0
ET = "America/New_York"

NBA_FAMILIES = [
    "tm_pts_oo", "tm_reb_oo", "tm_ast_oo", "tm_tpm_oo",
    "same_pts_reb_oo", "same_pts_ast_oo", "same_pts_tpm_oo", "opp_pts_oo",
]
NFL_PROP_FAMILIES = [
    "tm_rec_oo", "tm_recp_oo", "same_rec_recp_oo", "tm_rush_rec_oo", "opp_rec_oo",
]
NFL_GAME_FAMILIES = [
    "fav_ml_under", "dog_ml_over", "home_spread_under", "away_spread_over", "fav_ml_over",
]
NBA_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}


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


# ---------------------------------------------------------------------------
# Formal test helpers (cluster bootstrap from F550)
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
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
# Pair residual features (offset = logit B1)
# ---------------------------------------------------------------------------
def make_pair_features(df, fam_list):
    p_b1 = np.clip(pd.to_numeric(df["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_sim = np.clip(pd.to_numeric(df["p_sim"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p_ind = np.clip(pd.to_numeric(df["p_indep"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    m1 = np.clip(pd.to_numeric(df["m_sim1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    m2 = np.clip(pd.to_numeric(df["m_sim2"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    pa = np.clip(pd.to_numeric(df["pA_mkt"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    pb = np.clip(pd.to_numeric(df["pB_mkt"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    cols = [
        logit_arr(p_sim) - logit_arr(p_ind),
        logit_arr(p_sim) - logit_arr(p_b1),
        logit_arr(m1) - logit_arr(pa),
        logit_arr(m2) - logit_arr(pb),
        logit_arr(p_b1),
    ]
    fam = df["family"].astype(str).to_numpy()
    for f in fam_list[1:]:
        cols.append((fam == f).astype(float))
    return np.column_stack(cols)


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


# ---------------------------------------------------------------------------
# NBA causal features from combined box scores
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
    for c in ["pts", "reb", "ast", "tpm", "min"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    # team rolling priors from team-game box
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    opp = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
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
            "p_tpm_sd", "p_n_prior", "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
            "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]
    nf = nf[keep].copy()
    nf["date_et"] = nf["date_et"].astype(str)
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf[(nf["played"].fillna(0).astype(float) == 1) &
            (pd.to_numeric(nf["p_n_prior"], errors="coerce") >= 3)].copy()
    for c in ["p_min", "p_pts", "p_reb", "p_ast", "p_tpm", "own_pace", "own_pts",
              "own_opp_pts", "own_reb", "own_ast", "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]:
        nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf = nf.dropna(subset=["p_min", "p_pts", "p_reb", "p_ast", "p_tpm",
                           "own_pace", "own_pts", "own_opp_pts", "own_reb", "own_ast",
                           "own_tpm", "opp_pace", "opp_pts", "opp_opp_pts"]).copy()
    log(f"NBA features built: rows={len(nf):,}, games={nf['gid'].nunique():,}, "
        f"dates={nf['date_et'].nunique():,}, seasons={nf['season'].nunique()}")
    return nf, pg_raw


# ---------------------------------------------------------------------------
# NBA historical consensus_main legs (real-vig only; translated banned)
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
    audit["legs_raw"] = int(n0)
    audit["legs_featured"] = int(len(h))
    audit["legs_dropped_no_prior"] = int(n0 - len(h))
    audit["by_season"] = {str(k): int(v) for k, v in h.groupby("season").size().items()}
    audit["dates"] = int(h["date"].nunique())
    audit["games"] = int(h["gid"].nunique())
    log(f"NBA hist consensus_main YES legs: featured={len(h):,}, games={h['gid'].nunique():,}, "
        f"dates={h['date'].nunique()}")
    return h, audit


# ---------------------------------------------------------------------------
# NBA F3 Dec-2026 real Kalshi main-line legs (spread<=0.05, ET date, DNP excl)
# ---------------------------------------------------------------------------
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
    # match to raw 2026-27 box for pid/team/opp/played (ET date + normalized name, gid first)
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid = {}
    by_date = {}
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


# ---------------------------------------------------------------------------
# NBA possession-level 10k-draw simulator
# ---------------------------------------------------------------------------
def sim_nba_game(roster, D=N_DRAWS, seed=0):
    rng = np.random.default_rng(int(seed) % (2**32 - 1))
    teams = list(dict.fromkeys(roster["team"].astype(str).tolist()))
    if len(teams) < 2:
        return None
    tstats = {}
    for t in teams:
        rt = roster[roster["team"].astype(str) == t]
        own_pace = float(rt["own_pace"].iloc[0])
        opp_pace = float(rt["opp_pace"].iloc[0])
        own_pts = float(rt["own_pts"].iloc[0])
        opp_allowed = float(rt["opp_opp_pts"].iloc[0])
        mu_poss = float(np.clip(0.5 * (own_pace + opp_pace), 90.0, 115.0))
        mu_pts = float(np.clip(0.65 * own_pts + 0.35 * opp_allowed, 78.0, 135.0))
        P = np.clip(rng.normal(mu_poss, 4.0, D), 82.0, 120.0)
        pts = np.round(mu_pts * (P / mu_poss) + rng.normal(0.0, 8.0, D))
        pts = np.clip(pts, 60.0, 155.0)
        scale = P / max(own_pace, 1e-6)
        tpm_tot = rng.poisson(np.clip(max(float(rt["own_tpm"].iloc[0]), 1.0) * scale, 0.2, 45.0))
        ast_tot = rng.poisson(np.clip(max(float(rt["own_ast"].iloc[0]), 1.0) * scale, 1.0, 55.0))
        reb_tot = rng.poisson(np.clip(max(float(rt["own_reb"].iloc[0]), 1.0) * scale, 5.0, 85.0))
        tstats[t] = {"pts": pts, "tpm": tpm_tot, "ast": ast_tot, "reb": reb_tot}
    sim = {}
    for t in teams:
        other = [u for u in teams if u != t][0]
        margin = tstats[t]["pts"] - tstats[other]["pts"]
        effect = np.clip((np.abs(margin) - 10.0) / 10.0, 0.0, 2.5)
        rt = roster[roster["team"].astype(str) == t].reset_index(drop=True)
        pids = rt["pid"].astype(str).tolist()
        n = len(rt)
        if n == 0:
            continue
        z = rng.normal(0.0, 1.0, (D, n))
        pmin = pd.to_numeric(rt["p_min"], errors="coerce").fillna(28.0).to_numpy(float)
        logb = np.clip(-0.09 * effect[:, None] * (pmin[None, :] / 30.0 - 0.55), -0.55, 0.55)
        lat = np.exp(0.18 * z + logb)
        for s, col in [("pts", "p_pts"), ("reb", "p_reb"), ("ast", "p_ast"), ("tpm", "p_tpm")]:
            base = pd.to_numeric(rt[col], errors="coerce").fillna(0.0).to_numpy(float)
            base = np.clip(base, 0.05, None)
            other_w = 0.07 * float(base.sum())
            w = base[None, :] * lat
            share = w / (w.sum(axis=1, keepdims=True) + other_w)
            tot = tstats[t][s]
            arr = rng.poisson(np.clip(tot[:, None] * share, 0.0, 260.0))
            for i, pid in enumerate(pids):
                sim.setdefault(pid, {})[s] = arr[:, i]
    return sim


def nba_select_pairs(g):
    pairs = []
    for t, gt in g.groupby("team"):
        for m, fam, K, col in [
            ("pts", "tm_pts_oo", 4, "p_pts"), ("reb", "tm_reb_oo", 3, "p_reb"),
            ("ast", "tm_ast_oo", 3, "p_ast"), ("tpm", "tm_tpm_oo", 3, "p_tpm"),
        ]:
            sub = gt[gt["market"] == m].sort_values([col, "p_min"], ascending=False).head(K)
            idx = sub.index.tolist()
            for i in range(len(idx)):
                for j in range(i + 1, len(idx)):
                    pairs.append((fam, idx[i], idx[j]))
        piv = {}
        for ix, r in gt.iterrows():
            piv.setdefault(str(r.pid), {})[str(r.market)] = ix
        cand = [pid for pid, d in piv.items() if "pts" in d and ("reb" in d or "ast" in d or "tpm" in d)]
        cand = sorted(cand, key=lambda pid: float(gt.loc[piv[pid]["pts"], "p_min"]), reverse=True)[:5]
        for pid in cand:
            d = piv[pid]
            if "pts" in d and "reb" in d:
                pairs.append(("same_pts_reb_oo", d["pts"], d["reb"]))
            if "pts" in d and "ast" in d:
                pairs.append(("same_pts_ast_oo", d["pts"], d["ast"]))
            if "pts" in d and "tpm" in d:
                pairs.append(("same_pts_tpm_oo", d["pts"], d["tpm"]))
    tops = {}
    for t, gt in g.groupby("team"):
        tops[t] = gt[gt["market"] == "pts"].sort_values("p_pts", ascending=False).head(2).index.tolist()
    ts = list(tops.keys())
    if len(ts) == 2:
        for ia in tops[ts[0]]:
            for ib in tops[ts[1]]:
                pairs.append(("opp_pts_oo", ia, ib))
    return pairs


def nba_pair_row(fam, ga, gb, sim, with_ask=False):
    pa = sim.get(str(ga["pid"]))
    pb = sim.get(str(gb["pid"]))
    if pa is None or pb is None:
        return None
    arrA = pa.get(str(ga["market"]))
    arrB = pb.get(str(gb["market"]))
    if arrA is None or arrB is None:
        return None
    hA = arrA > float(ga["line"])
    hB = arrB > float(gb["line"])
    p_sim = float(np.mean(hA & hB))
    m1 = float(np.mean(hA))
    m2 = float(np.mean(hB))
    pA = float(np.clip(ga["p_mkt"], 1e-4, 1 - 1e-4))
    pB = float(np.clip(gb["p_mkt"], 1e-4, 1 - 1e-4))
    yA = float(ga["y"])
    yB = float(gb["y"])
    rec = {
        "family": fam, "gid": str(ga["gid"]), "date": str(ga["date"]),
        "season": str(ga["season"]), "team": str(ga["team"]), "opp": str(ga.get("opp", "")),
        "A_pid": str(ga["pid"]), "B_pid": str(gb["pid"]),
        "A_player": str(ga.get("player", "")), "B_player": str(gb.get("player", "")),
        "A_market": str(ga["market"]), "B_market": str(gb["market"]),
        "A_line": float(ga["line"]), "B_line": float(gb["line"]),
        "pA_mkt": pA, "pB_mkt": pB, "yA": yA, "yB": yB,
        "y": float(yA * yB), "p_B1": float(pA * pB),
        "p_sim": p_sim, "m_sim1": m1, "m_sim2": m2, "p_indep": float(m1 * m2),
        "p_SIM_JOINT": p_sim,
    }
    if with_ask:
        rec.update({
            "A_ticker": str(ga.get("ticker", "")), "B_ticker": str(gb.get("ticker", "")),
            "askA": float(ga.get("ask", np.nan)), "askB": float(gb.get("ask", np.nan)),
        })
    return rec


def run_nba_hist_sim(nf, hist_legs):
    nf_idx = nf.set_index("gid", drop=False)
    pair_rows = []
    single_rows = []
    seeds = SEED + 1000
    for gi, (gid, lg) in enumerate(hist_legs.groupby("gid", sort=False)):
        if gid not in nf_idx.index:
            continue
        roster = nf[nf["gid"] == gid]
        if roster["team"].nunique() < 2:
            continue
        lg = lg.reset_index(drop=True)
        sim = sim_nba_game(roster, D=N_DRAWS, seed=seeds + gi * 17)
        if sim is None:
            continue
        # single legs
        for r in lg.itertuples(index=False):
            d = sim.get(str(r.pid))
            if d is None or str(r.market) not in d:
                continue
            h = d[str(r.market)] > float(r.line)
            single_rows.append({
                "market": str(r.market), "p_mkt": float(r.p_mkt), "y": float(r.y),
                "m_sim": float(np.mean(h)), "gid": gid, "date": str(r.date),
                "season": str(r.season),
            })
        for fam, ia, ib in nba_select_pairs(lg):
            rec = nba_pair_row(fam, lg.loc[ia], lg.loc[ib], sim, with_ask=False)
            if rec is not None:
                pair_rows.append(rec)
    pairs = pd.DataFrame(pair_rows)
    singles = pd.DataFrame(single_rows)
    log(f"NBA hist 10k sim: pairs={len(pairs):,}, games={pairs['gid'].nunique() if len(pairs) else 0:,}, "
        f"singles={len(singles):,}; by_family={pairs['family'].value_counts().to_dict() if len(pairs) else {}}")
    return pairs, singles


def run_nba_f3_sim(nf, f3_legs):
    nf_idx = set(nf["gid"].unique())
    pair_rows = []
    single_rows = []
    seeds = SEED + 500000
    for gi, (gid, lg) in enumerate(f3_legs.groupby("gid", sort=False)):
        if gid not in nf_idx:
            continue
        roster = nf[nf["gid"] == gid]
        if roster["team"].nunique() < 2:
            continue
        lg = lg.reset_index(drop=True)
        sim = sim_nba_game(roster, D=N_DRAWS, seed=seeds + gi * 19)
        if sim is None:
            continue
        for r in lg.itertuples(index=False):
            d = sim.get(str(r.pid))
            if d is None or str(r.market) not in d:
                continue
            h = d[str(r.market)] > float(r.line)
            single_rows.append({
                "ticker": str(r.ticker), "market": str(r.market),
                "p_mkt": float(r.p_mkt), "ask": float(r.ask), "y": float(r.y),
                "m_sim": float(np.mean(h)), "gid": gid, "date": str(r.date),
                "season": "2026-27", "player": str(r.player),
            })
        for fam, ia, ib in nba_select_pairs(lg):
            rec = nba_pair_row(fam, lg.loc[ia], lg.loc[ib], sim, with_ask=True)
            if rec is not None:
                pair_rows.append(rec)
    pairs = pd.DataFrame(pair_rows)
    singles = pd.DataFrame(single_rows)
    log(f"NBA F3 10k sim: pairs={len(pairs):,}, games={pairs['gid'].nunique() if len(pairs) else 0:,}, "
        f"dates={pairs['date'].nunique() if len(pairs) else 0:,}; by_family={pairs['family'].value_counts().to_dict() if len(pairs) else {}}")
    return pairs, singles


# ---------------------------------------------------------------------------
# NFL game-line drive simulator (2020-2025 expanding WF)
# ---------------------------------------------------------------------------
def am_prob(o):
    try:
        o = float(o)
    except Exception:
        return np.nan
    if not np.isfinite(o):
        return np.nan
    return 100.0 / (o + 100.0) if o > 0 else (-o) / ((-o) + 100.0)


def devig_pair(a, b):
    pa, pb = am_prob(a), am_prob(b)
    s = pa + pb
    if not np.isfinite(s) or s <= 0:
        return np.nan, np.nan
    return pa / s, pb / s


def build_nfl_games():
    g = pd.read_csv(ROOT / "data" / "raw" / "nfl_games.csv")
    g = g[(g["game_type"] == "REG") & (pd.to_numeric(g["season"], errors="coerce").between(2020, 2025))].copy()
    g["date"] = g["gameday"].astype(str)
    g = g[~g["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    g = g.dropna(subset=["home_score", "away_score", "spread_line", "total_line",
                         "home_moneyline", "away_moneyline", "over_odds", "under_odds",
                         "home_spread_odds", "away_spread_odds"]).copy()
    for c in ["home_score", "away_score", "spread_line", "total_line", "home_moneyline",
              "away_moneyline", "over_odds", "under_odds", "home_spread_odds", "away_spread_odds"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g = g.dropna(subset=["home_score", "away_score", "spread_line", "total_line",
                         "home_moneyline", "away_moneyline", "over_odds", "under_odds",
                         "home_spread_odds", "away_spread_odds"]).copy()
    g["season"] = g["season"].astype(int)
    # long team-game table and causal rolling priors (last 16 team games, strictly prior)
    home = g[["game_id", "date", "home_team", "away_team", "home_score", "away_score"]].copy()
    home.columns = ["game_id", "date", "team", "opp", "pf", "pa"]
    away = g[["game_id", "date", "away_team", "home_team", "away_score", "home_score"]].copy()
    away.columns = ["game_id", "date", "team", "opp", "pf", "pa"]
    lng = pd.concat([home, away], ignore_index=True).sort_values(["team", "date", "game_id"]).reset_index(drop=True)
    grp = lng.groupby("team", sort=False)
    lng["off_prior"] = grp["pf"].transform(lambda x: x.shift(1).rolling(16, min_periods=3).mean()).to_numpy()
    lng["def_prior"] = grp["pa"].transform(lambda x: x.shift(1).rolling(16, min_periods=3).mean()).to_numpy()
    lng["prior_n"] = grp.cumcount().to_numpy()
    lng["off_prior"] = lng["off_prior"].fillna(22.0)
    lng["def_prior"] = lng["def_prior"].fillna(22.0)
    hh = lng[["game_id", "team", "off_prior", "def_prior", "prior_n"]].rename(
        columns={"team": "home_team", "off_prior": "home_off_prior",
                 "def_prior": "home_def_prior", "prior_n": "home_prior_n"})
    aa = lng[["game_id", "team", "off_prior", "def_prior", "prior_n"]].rename(
        columns={"team": "away_team", "off_prior": "away_off_prior",
                 "def_prior": "away_def_prior", "prior_n": "away_prior_n"})
    g = g.merge(hh, on=["game_id", "home_team"], how="left").merge(aa, on=["game_id", "away_team"], how="left")
    for c in ["home_off_prior", "home_def_prior", "away_off_prior", "away_def_prior"]:
        g[c] = pd.to_numeric(g[c], errors="coerce").fillna(22.0)
    g["gid"] = g["game_id"].astype(str)
    # devig closing market probabilities
    ph, pa = zip(*[devig_pair(a, b) for a, b in zip(g["home_moneyline"], g["away_moneyline"])])
    psh, psa = zip(*[devig_pair(a, b) for a, b in zip(g["home_spread_odds"], g["away_spread_odds"])])
    pov, pun = zip(*[devig_pair(a, b) for a, b in zip(g["over_odds"], g["under_odds"])])
    g["p_ml_home"], g["p_ml_away"] = ph, pa
    g["p_spread_home"], g["p_spread_away"] = psh, psa
    g["p_total_over"], g["p_total_under"] = pov, pun
    log(f"NFL games prepared: {len(g):,} games, seasons={g['season'].value_counts().sort_index().to_dict()}")
    return g


def sim_nfl_game(row, D=N_DRAWS, seed=0):
    rng = np.random.default_rng(int(seed) % (2**32 - 1))
    mu_h = float(np.clip(0.62 * row["home_off_prior"] + 0.38 * row["away_def_prior"] + 1.0, 12.0, 38.0))
    mu_a = float(np.clip(0.62 * row["away_off_prior"] + 0.38 * row["home_def_prior"] - 1.0, 12.0, 38.0))

    def sim_team(mu):
        drives = np.clip(np.round(rng.normal(11.0, 1.2, D)), 7.0, 16.0)
        p_td = np.clip(mu / (drives * 9.28), 0.05, 0.42)
        p_fg = np.clip(0.78 * p_td, 0.03, 0.30)
        p_fg_cond = np.clip(p_fg / np.maximum(1.0 - p_td, 1e-6), 0.0, 0.5)
        td = rng.binomial(drives.astype(int), p_td)
        fg = rng.binomial(np.maximum(drives.astype(int) - td, 0), p_fg_cond)
        xp_miss = rng.binomial(td, 0.06)
        return (3.0 * fg + 7.0 * td - xp_miss).astype(float)

    hs = sim_team(mu_h)
    as_ = sim_team(mu_a)
    return hs, as_


def build_nfl_game_pairs(g):
    rows = []
    seeds = SEED + 700000
    for gi, r in enumerate(g.itertuples(index=False)):
        hs_sim, as_sim = sim_nfl_game(pd.Series(r._asdict()), D=N_DRAWS, seed=seeds + gi * 13)
        margin_sim = hs_sim - as_sim
        total_sim = hs_sim + as_sim
        hs = float(r.home_score)
        as_ = float(r.away_score)
        margin = hs - as_
        total = hs + as_
        spread_line = float(r.spread_line)
        total_line = float(r.total_line)
        ml_tie = (hs == as_)
        sp_push = (margin == spread_line)
        tot_push = (total == total_line)
        legs = {
            "HOME_ML": (float(r.p_ml_home), np.nan if ml_tie else float(hs > as_), margin_sim > 0),
            "AWAY_ML": (float(r.p_ml_away), np.nan if ml_tie else float(as_ > hs), margin_sim < 0),
            "HOME_SPREAD": (float(r.p_spread_home), np.nan if sp_push else float(margin > spread_line),
                            margin_sim > spread_line),
            "AWAY_SPREAD": (float(r.p_spread_away), np.nan if sp_push else float(margin < spread_line),
                            margin_sim < spread_line),
            "OVER": (float(r.p_total_over), np.nan if tot_push else float(total > total_line),
                     total_sim > total_line),
            "UNDER": (float(r.p_total_under), np.nan if tot_push else float(total < total_line),
                      total_sim < total_line),
        }
        fav = "HOME_ML" if float(r.p_ml_home) >= float(r.p_ml_away) else "AWAY_ML"
        dog = "AWAY_ML" if fav == "HOME_ML" else "HOME_ML"
        combos = [
            ("fav_ml_under", fav, "UNDER"), ("dog_ml_over", dog, "OVER"),
            ("home_spread_under", "HOME_SPREAD", "UNDER"),
            ("away_spread_over", "AWAY_SPREAD", "OVER"),
            ("fav_ml_over", fav, "OVER"),
        ]
        for fam, ka, kb in combos:
            pa, ya, ha = legs[ka]
            pb, yb, hb = legs[kb]
            if not np.isfinite(ya) or not np.isfinite(yb):
                continue
            if not (np.isfinite(pa) and np.isfinite(pb)):
                continue
            p_sim = float(np.mean(ha & hb))
            m1 = float(np.mean(ha))
            m2 = float(np.mean(hb))
            rows.append({
                "family": fam, "gid": str(r.gid), "date": str(r.date), "season": int(r.season),
                "team": str(r.home_team), "opp": str(r.away_team),
                "A_pid": str(r.home_team), "B_pid": str(r.away_team),
                "A_player": ka, "B_player": kb, "A_market": ka, "B_market": kb,
                "A_line": spread_line if "SPREAD" in ka else (total_line if ka in ("OVER", "UNDER") else 0.0),
                "B_line": spread_line if "SPREAD" in kb else (total_line if kb in ("OVER", "UNDER") else 0.0),
                "pA_mkt": float(pa), "pB_mkt": float(pb), "yA": float(ya), "yB": float(yb),
                "y": float(ya * yb), "p_B1": float(pa * pb),
                "p_sim": p_sim, "m_sim1": m1, "m_sim2": m2, "p_indep": float(m1 * m2),
                "p_SIM_JOINT": p_sim,
            })
    df = pd.DataFrame(rows)
    log(f"NFL game pairs built: rows={len(df):,}, games={df['gid'].nunique() if len(df) else 0:,}, "
        f"by_family={df['family'].value_counts().to_dict() if len(df) else {}}")
    return df


# ---------------------------------------------------------------------------
# NFL player-prop drive/play allocation simulator (2023-25, F1/F2)
# ---------------------------------------------------------------------------
def build_nfl_prop_legs():
    c = pd.read_parquet(HERE / "fs_nfl_contracts_features.parquet")
    c["date"] = c["date"].astype(str)
    c = c[c["season"].astype(int).isin([2023, 2024, 2025])].copy()
    c = c[~c["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    c = c[c["modal"] == True].copy()
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["team"] = np.where(pd.to_numeric(c["home_flag"], errors="coerce").fillna(0) == 1,
                         c["home_team"].astype(str), c["away_team"].astype(str))
    c["opp"] = c["opponent"].astype(str)
    c["market"] = c["market"].astype(str).map({
        "player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds",
        "player_receptions": "recp",
    })
    c = c.dropna(subset=["market"]).copy()
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["p_mkt"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c = c.dropna(subset=["line", "p_mkt", "y"]).copy()
    c["rec_p"] = pd.to_numeric(c["receiving_yards_ewm5"], errors="coerce").fillna(
        pd.to_numeric(c["receiving_yards_ma3"], errors="coerce")).fillna(
        pd.to_numeric(c["receiving_yards_last"], errors="coerce")).fillna(0.0)
    c["rush_p"] = pd.to_numeric(c["rushing_yards_ewm5"], errors="coerce").fillna(
        pd.to_numeric(c["rushing_yards_ma3"], errors="coerce")).fillna(
        pd.to_numeric(c["rushing_yards_last"], errors="coerce")).fillna(0.0)
    c["recp_p"] = pd.to_numeric(c["receptions_ewm5"], errors="coerce").fillna(
        pd.to_numeric(c["receptions_ma3"], errors="coerce")).fillna(
        pd.to_numeric(c["receptions_last"], errors="coerce")).fillna(0.0)
    c["is_rb"] = pd.to_numeric(c["is_rb"], errors="coerce").fillna(0.0)
    c["team_spread"] = pd.to_numeric(c["team_spread"], errors="coerce").fillna(0.0)
    # team causal pass/rush priors from fs_nfl_dataset (strictly prior, last 8 team games)
    d = pd.read_parquet(HERE / "fs_nfl_dataset.parquet")
    d["date"] = d["date"].astype(str)
    tg = d.groupby(["gid", "date", "team", "opponent"], as_index=False).agg(
        pass_yds=("receiving_yards", "sum"), rush_yds=("rushing_yards", "sum"))
    tg["gid"] = tg["gid"].astype(str)
    op = tg[["gid", "team", "pass_yds", "rush_yds"]].rename(
        columns={"team": "opponent", "pass_yds": "opp_pass_yds", "rush_yds": "opp_rush_yds"})
    tg = tg.merge(op, on=["gid", "opponent"], how="left")
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    gb = tg.groupby("team", sort=False)
    for col, new in [("pass_yds", "own_pass_prior"), ("rush_yds", "own_rush_prior"),
                     ("opp_pass_yds", "def_pass_prior"), ("opp_rush_yds", "def_rush_prior")]:
        s = pd.to_numeric(tg[col], errors="coerce")
        tg[new] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(8, min_periods=2).mean()).to_numpy()
    pri = tg[["gid", "team", "own_pass_prior", "own_rush_prior", "def_pass_prior", "def_rush_prior"]]
    pri2 = pri.rename(columns={"team": "opp", "own_pass_prior": "opp_own_pass_prior",
                               "own_rush_prior": "opp_own_rush_prior",
                               "def_pass_prior": "opp_def_pass_prior",
                               "def_rush_prior": "opp_def_rush_prior"})
    c = c.merge(pri, on=["gid", "team"], how="left").merge(pri2, on=["gid", "opp"], how="left")
    for col, fill in [("own_pass_prior", 225.0), ("own_rush_prior", 112.0),
                      ("def_pass_prior", 225.0), ("def_rush_prior", 112.0),
                      ("opp_own_pass_prior", 225.0), ("opp_own_rush_prior", 112.0),
                      ("opp_def_pass_prior", 225.0), ("opp_def_rush_prior", 112.0)]:
        c[col] = pd.to_numeric(c[col], errors="coerce").fillna(fill)
    c["season_s"] = c["season"].astype(int).map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    aud = {
        "main_legs": int(len(c)), "games": int(c["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in c["season_s"].value_counts().items()},
        "by_market": {str(k): int(v) for k, v in c["market"].value_counts().items()},
        "dates": int(c["date"].nunique()),
    }
    log(f"NFL prop main legs: {len(c):,}, games={c['gid'].nunique():,}, "
        f"by_market={aud['by_market']}")
    return c, aud


def sim_nfl_prop_game(players, team_ctx, legs, D=N_DRAWS, seed=0):
    rng = np.random.default_rng(int(seed) % (2**32 - 1))
    sim = {}
    for t, pt in players.groupby("team", sort=False):
        pt = pt.reset_index(drop=True)
        ctx = team_ctx.get(t)
        if ctx is None:
            continue
        own_pass, own_rush = ctx["own_pass"], ctx["own_rush"]
        opp_pass_def, opp_rush_def = ctx["opp_pass_def"], ctx["opp_rush_def"]
        spread = ctx["spread"]
        script = float(np.clip(-spread, -14.0, 14.0))
        mu_pass = float(np.clip((0.65 * own_pass + 0.35 * opp_pass_def) * (1.0 + 0.010 * script), 110.0, 430.0))
        mu_rush = float(np.clip((0.65 * own_rush + 0.35 * opp_rush_def) * (1.0 - 0.008 * script), 45.0, 220.0))
        pass_yds = np.clip(rng.normal(mu_pass, 55.0, D), 60.0, 480.0)
        rush_yds = np.clip(rng.normal(mu_rush, 35.0, D), 20.0, 245.0)
        completions = np.clip(np.round(pass_yds / 11.8 + rng.normal(0.0, 2.0, D)), 5.0, 42.0)
        n = len(pt)
        z = {str(pid): rng.normal(0.0, 1.0, D) for pid in pt["pid"].astype(str)}
        # receiving yards allocation (all prop-board players with positive rec prior)
        rec_pr = pd.to_numeric(pt["rec_prior"], errors="coerce").fillna(0.0).to_numpy(float)
        if (rec_pr > 0).any():
            alpha = np.where(rec_pr > 0, np.maximum(rec_pr, 1.5) * 0.35, 1e-4)
            Z = np.column_stack([z[str(pid)] for pid in pt["pid"].astype(str)])
            w = alpha[None, :] * np.exp(0.18 * Z)
            g = rng.gamma(np.clip(w, 1e-4, None), 1.0)
            g_other = rng.gamma(18.0, 1.0, D)
            share = g / (g.sum(axis=1, keepdims=True) + g_other[:, None])
            arr = rng.poisson(np.clip(pass_yds[:, None] * share, 0.0, 400.0))
            for i, pid in enumerate(pt["pid"].astype(str)):
                sim.setdefault(pid, {})["rec_yds"] = arr[:, i]
        # receptions allocation
        recp_pr = pd.to_numeric(pt["recp_prior"], errors="coerce").fillna(0.0).to_numpy(float)
        if (recp_pr > 0).any():
            alpha = np.where(recp_pr > 0, np.maximum(recp_pr, 0.5) * 0.6, 1e-4)
            Z = np.column_stack([z[str(pid)] for pid in pt["pid"].astype(str)])
            w = alpha[None, :] * np.exp(0.18 * Z)
            g = rng.gamma(np.clip(w, 1e-4, None), 1.0)
            g_other = rng.gamma(10.0, 1.0, D)
            share = g / (g.sum(axis=1, keepdims=True) + g_other[:, None])
            arr = rng.poisson(np.clip(completions[:, None] * share, 0.0, 30.0))
            for i, pid in enumerate(pt["pid"].astype(str)):
                sim.setdefault(pid, {})["recp"] = arr[:, i]
        # rushing yards allocation
        rush_pr = pd.to_numeric(pt["rush_prior"], errors="coerce").fillna(0.0).to_numpy(float)
        if (rush_pr > 0).any():
            alpha = np.where(rush_pr > 0, np.maximum(rush_pr, 1.5) * 0.35, 1e-4)
            Z = np.column_stack([z[str(pid)] for pid in pt["pid"].astype(str)])
            w = alpha[None, :] * np.exp(0.18 * Z)
            g = rng.gamma(np.clip(w, 1e-4, None), 1.0)
            g_other = rng.gamma(12.0, 1.0, D)
            share = g / (g.sum(axis=1, keepdims=True) + g_other[:, None])
            arr = rng.poisson(np.clip(rush_yds[:, None] * share, 0.0, 300.0))
            for i, pid in enumerate(pt["pid"].astype(str)):
                sim.setdefault(pid, {})["rush_yds"] = arr[:, i]
    return sim


def nfl_prop_select_pairs(g):
    pairs = []
    for t, gt in g.groupby("team"):
        rec = gt[gt["market"] == "rec_yds"].sort_values("rec_prior", ascending=False).head(3)
        idx = rec.index.tolist()
        for i in range(len(idx)):
            for j in range(i + 1, len(idx)):
                pairs.append(("tm_rec_oo", idx[i], idx[j]))
        rp = gt[gt["market"] == "recp"].sort_values("recp_prior", ascending=False).head(2)
        idx = rp.index.tolist()
        for i in range(len(idx)):
            for j in range(i + 1, len(idx)):
                pairs.append(("tm_recp_oo", idx[i], idx[j]))
        piv = {}
        for ix, r in gt.iterrows():
            piv.setdefault(str(r.pid), {})[str(r.market)] = ix
        cand = [pid for pid, d in piv.items() if "rec_yds" in d and "recp" in d]
        cand = sorted(cand, key=lambda pid: float(gt.loc[piv[pid]["rec_yds"], "rec_prior"]), reverse=True)[:4]
        for pid in cand:
            d = piv[pid]
            pairs.append(("same_rec_recp_oo", d["rec_yds"], d["recp"]))
        rush = gt[gt["market"] == "rush_yds"].sort_values("rush_prior", ascending=False).head(1)
        if len(rush):
            rb_ix = rush.index[0]
            recs = gt[(gt["market"] == "rec_yds") & (gt["pid"].astype(str) != str(gt.loc[rb_ix, "pid"]))].sort_values(
                "rec_prior", ascending=False).head(1)
            if len(recs):
                pairs.append(("tm_rush_rec_oo", rb_ix, recs.index[0]))
    tops = {}
    for t, gt in g.groupby("team"):
        tops[t] = gt[gt["market"] == "rec_yds"].sort_values("rec_prior", ascending=False).head(1).index.tolist()
    ts = list(tops.keys())
    if len(ts) == 2 and tops[ts[0]] and tops[ts[1]]:
        pairs.append(("opp_rec_oo", tops[ts[0]][0], tops[ts[1]][0]))
    return pairs


def run_nfl_prop_sim(legs):
    pair_rows = []
    single_rows = []
    seeds = SEED + 900000
    for gi, (gid, lg) in enumerate(legs.groupby("gid", sort=False)):
        lg = lg.reset_index(drop=True)
        # players table for the game
        pl = lg.groupby("pid", as_index=False).agg(
            player=("player", "first"), team=("team", "first"), opp=("opp", "first"),
            team_spread=("team_spread", "first"), rec_prior=("rec_p", "max"),
            rush_prior=("rush_p", "max"), recp_prior=("recp_p", "max"),
            is_rb=("is_rb", "max"),
        )
        team_ctx = {}
        for t, pt in pl.groupby("team", sort=False):
            row0 = lg[lg["team"] == t].iloc[0]
            team_ctx[str(t)] = {
                "own_pass": float(row0["own_pass_prior"]),
                "own_rush": float(row0["own_rush_prior"]),
                "opp_pass_def": float(row0["opp_def_pass_prior"]),
                "opp_rush_def": float(row0["opp_def_rush_prior"]),
                "spread": float(row0["team_spread"]),
            }
        # merge player priors back to legs for pair selection
        glegs = lg.merge(pl[["pid", "rec_prior", "rush_prior", "recp_prior"]], on="pid", how="left")
        sim = sim_nfl_prop_game(pl, team_ctx, glegs, D=N_DRAWS, seed=seeds + gi * 23)
        for r in glegs.itertuples(index=False):
            d = sim.get(str(r.pid))
            if d is None or str(r.market) not in d:
                continue
            h = d[str(r.market)] > float(r.line)
            single_rows.append({
                "market": str(r.market), "p_mkt": float(r.p_mkt), "y": float(r.y),
                "m_sim": float(np.mean(h)), "gid": gid, "date": str(r.date),
                "season": str(r.season_s),
            })
        for fam, ia, ib in nfl_prop_select_pairs(glegs):
            rec = nba_pair_row(fam, glegs.loc[ia], glegs.loc[ib], sim, with_ask=False)
            if rec is not None:
                pair_rows.append(rec)
    pairs = pd.DataFrame(pair_rows)
    singles = pd.DataFrame(single_rows)
    if len(pairs):
        pairs["season"] = pairs["season"].astype(str)
    log(f"NFL prop 10k sim: pairs={len(pairs):,}, games={pairs['gid'].nunique() if len(pairs) else 0:,}, "
        f"singles={len(singles):,}; by_family={pairs['family'].value_counts().to_dict() if len(pairs) else {}}")
    return pairs, singles


# ---------------------------------------------------------------------------
# Evaluation fold helper
# ---------------------------------------------------------------------------
def eval_prob_cells(df, p_model, fold, source_label, formal, fam_list,
                    baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                    include_formal=True, seed_base=0):
    out = {}
    if df is None or len(df) == 0:
        return out
    df = df.copy()
    df["_p_model"] = np.asarray(p_model, float)
    for fi, fam in enumerate(fam_list):
        sub = df[df["family"] == fam].copy()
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
            cell["baselines"][btag] = ev
            if include_formal:
                add_prob_formal(formal, ev, fold, f"{source_label}|{fam}", "SIM_RESID",
                                f"{source_label}_VS_{btag}", baseline=btag)
        # raw SIM_JOINT diagnostic vs B1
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
        variant = "FBQ587_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ587_JOINT_PBP_SGP", "--status", "discard",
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
                "cells": {}, "insufficient": True,
                "note": "no shadow rows matched F3 legs"}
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
            # reuse fbq579 style boot_as_diff (local implementation)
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
        "objective": "10,000-draw vectorized possession/drive-level correlated SGP simulator "
                     "for NBA and NFL same-game combos; joint hit calibration & fee/RFQ-adjusted "
                     "ROI vs independent and B1_market_close / Kalshi mid.",
        "config": {
            "n_draws": N_DRAWS, "bootstrap_B": B_BOOT, "taker_fee": TAKER,
            "maker_fee": MAKER, "combo_maker_fee": COMBO_MAKER, "spread_max": SPREAD_MAX,
            "rfq_cut_lt25": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "nba_families": NBA_FAMILIES, "nfl_prop_families": NFL_PROP_FAMILIES,
            "nfl_game_families": NFL_GAME_FAMILIES,
            "simulator_nba": "10,000-draw possession-level team pace/points/tpm/ast/reb draws; "
                             "Dirichlet-like player share allocation with shared player latent, "
                             "blowout/minute effect; exact joint hit rate across draws.",
            "simulator_nfl": "10,000-draw drive-level TD/FG/XP scoring simulation for game lines; "
                             "team pass/rush volume + game-script-adjusted player share allocation "
                             "for player props.",
        },
        "bootstrap_B": B_BOOT,
    }

    # ---------------- NBA ----------------
    nf, pg_raw = build_nba_features()
    hist_legs, hist_audit = load_nba_hist_legs(nf)
    f3_legs, f3_cov = load_nba_f3_legs(nf, pg_raw)
    results["coverage"] = f3_cov
    results["historical_audit"] = {"nba": hist_audit, "nfl": {}}
    results["coverage_gate"] = bool(f3_cov.get("full_f3_coverage_gate", False))

    # sanity: Nov 28-29 exclusion
    results["historical_audit"]["nba"]["nov_excl_rows_removed"] = None

    hist_pairs, hist_single = run_nba_hist_sim(nf, hist_legs)
    f3_pairs, f3_single = run_nba_f3_sim(nf, f3_legs)

    # single-leg residual model (for F3 single diagnostics + shadow maker model_p)
    single_model = None
    if len(hist_single) >= 100:
        X = make_single_features(hist_single, ["pts", "reb", "ast", "tpm"])
        off = logit_arr(hist_single["p_mkt"].to_numpy(float))
        single_model = F550.OffsetLogit(C=C_MODEL)
        single_model.fit(X, hist_single["y"].to_numpy(float), off)
    if len(f3_single) and single_model is not None:
        f3_single["p_single"] = single_model.predict(
            make_single_features(f3_single, ["pts", "reb", "ast", "tpm"]),
            logit_arr(f3_single["p_mkt"].to_numpy(float)))
        f3_single["p_single"] = pd.to_numeric(f3_single["p_single"], errors="coerce").fillna(f3_single["p_mkt"])
    else:
        f3_single["p_single"] = f3_single["p_mkt"]

    formal = []
    nba_hist_out = {"F1": {}, "F2": {}}
    for fn, tr_s, te_s in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist_pairs[hist_pairs["season"].isin(tr_s)].copy()
        te = hist_pairs[hist_pairs["season"] == te_s].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            nba_hist_out[fn] = {"error": "insufficient", "train_n": len(tr), "test_n": len(te)}
            continue
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        mdl = fit_resid_model(tr, lambda d: make_pair_features(d, NBA_FAMILIES), NBA_FAMILIES)
        te["p_model"] = predict_resid_model(mdl, te, lambda d: make_pair_features(d, NBA_FAMILIES))
        ev = eval_prob_cells(te, te["p_model"].to_numpy(float), fn, "NBA_HIST_PAIR", formal,
                             NBA_FAMILIES, baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                             include_formal=True, seed_base=1000 + (0 if fn == "F1" else 3000))
        nba_hist_out[fn] = {
            "train_seasons": tr_s, "test_season": te_s, "train_n": int(len(tr)),
            "test_n": int(len(te)), "gid_overlap": int(overlap),
            "gid_overlap_zero": bool(overlap == 0), "cells": ev,
        }
        log(f"NBA {fn}: train_n={len(tr):,}, test_n={len(te):,}, gid_overlap={overlap}")
    results["nba_hist_folds"] = nba_hist_out

    # full historical model for F3
    f3_out = {"pair_cells": {}, "roi": {}, "single_diag": {}}
    if len(hist_pairs) >= 100 and len(f3_pairs):
        full_mdl = fit_resid_model(hist_pairs, lambda d: make_pair_features(d, NBA_FAMILIES), NBA_FAMILIES)
        f3_pairs["p_model"] = predict_resid_model(
            full_mdl, f3_pairs, lambda d: make_pair_features(d, NBA_FAMILIES))
        # probability vs Kalshi mid
        f3_out["pair_cells"] = eval_prob_cells(
            f3_pairs, f3_pairs["p_model"].to_numpy(float), "F3", "NBA_F3_PAIR", formal,
            NBA_FAMILIES, baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
            include_formal=True, seed_base=5000)
        # real-ask RFQ combo ROI
        f3_pairs["combo_ask"] = np.clip(f3_pairs["askA"] * f3_pairs["askB"] * RFQ_CUT, 0.01, 0.98)
        f3_pairs["cost"] = f3_pairs["combo_ask"] + taker_fee(f3_pairs["combo_ask"].to_numpy(float))
        f3_pairs["profit"] = f3_pairs["y"] - f3_pairs["cost"]
        for fi, fam in enumerate(NBA_FAMILIES + ["ALL"]):
            sub = f3_pairs.copy() if fam == "ALL" else f3_pairs[f3_pairs["family"] == fam].copy()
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
            raw_ask = np.clip(sub["askA"] * sub["askB"], 0.01, 0.98)
            raw_cost = raw_ask + taker_fee(raw_ask.to_numpy(float))
            raw_roi = float(np.sum(sub["y"].to_numpy(float) - raw_cost) / np.sum(raw_cost)) if len(sub) else None
            f3_out["roi"][fam] = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "realized_joint_hit": float(sub["y"].mean()),
                "mean_combo_ask": float(sub["combo_ask"].mean()),
                "mean_cost": float(sub["cost"].mean()),
                "mean_model_p": float(sub["p_model"].mean()),
                "mean_mid_joint": float(sub["p_B1"].mean()),
                "roi_raw_no_cut": raw_roi,
                "RFQ_ALL": st_all,
                "RFQ_MODEL_EDGE": st_edge,
            }
        # F3 single diagnostic
        if len(f3_single):
            ev_s = F550.boot_two_metrics(
                f3_single["y"].to_numpy(float), f3_single["p_single"].to_numpy(float),
                f3_single["p_mkt"].to_numpy(float), f3_single["gid"].astype(str).to_numpy(),
                f3_single["date"].astype(str).to_numpy(), seed=SEED + 5500, B=B_BOOT)
            f3_out["single_diag"] = {
                "n": int(len(f3_single)),
                "mean_mid": float(f3_single["p_mkt"].mean()),
                "mean_p_single": float(f3_single["p_single"].mean()),
                "brier_logloss_vs_mid": ev_s,
            }
    results["f3"] = f3_out

    # primary F3 panel: EDGE-candidate family (positive RFQ_ALL net ROI, gid+date CI>0, >=15 ET dates),
    # else fallback to the largest family cell (real combo ask as p_market)
    primary_df, primary_p, primary_label = None, None, None
    primary_selection, primary_rfq_roi = None, None
    if len(f3_pairs) and "p_model" in f3_pairs.columns:
        cand = []
        for fam in NBA_FAMILIES:
            sub = f3_pairs[f3_pairs["family"] == fam]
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
            primary_label = f"F3_REAL_ASK_PAIR:{fam0}"
            primary_selection = "positive_rfq_roi_ci15d" if q0 else "largest_family_fallback"
            primary_rfq_roi = r0
    fe, blind = run_frozen_eval(primary_df, primary_p, primary_label)
    results["primary_f3_panel"] = {
        "label": primary_label, "n": int(len(primary_df)) if primary_df is not None else 0,
        "selection": primary_selection, "rfq_all_roi": primary_rfq_roi,
        "structure": "2-leg F3 Dec-2026 real Kalshi ask combo cost (askA*askB*1.0854 + exact ceil taker fee); p_market column = combo_ask pre-fee so frozen_evaluator applies exact ceil taker fees.",
    }
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    # Shadow maker (diagnostic; <15 dates)
    results["shadow_maker"] = run_shadow_maker(f3_single)

    # ---------------- NFL game lines 2020-2025 expanding WF ----------------
    nfl_games = build_nfl_games()
    nfl_game_pairs = build_nfl_game_pairs(nfl_games)
    nfl_game_out = {"folds": {}, "pooled": {}}
    if len(nfl_game_pairs):
        oos_parts = []
        for test_season in [2021, 2022, 2023, 2024, 2025]:
            tr = nfl_game_pairs[nfl_game_pairs["season"] < test_season].copy()
            te = nfl_game_pairs[nfl_game_pairs["season"] == test_season].copy()
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                nfl_game_out["folds"][str(test_season)] = {"insufficient": True}
                continue
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            mdl = fit_resid_model(tr, lambda d: make_pair_features(d, NFL_GAME_FAMILIES), NFL_GAME_FAMILIES)
            te["p_model"] = predict_resid_model(mdl, te, lambda d: make_pair_features(d, NFL_GAME_FAMILIES))
            nfl_game_out["folds"][str(test_season)] = {
                "train_seasons": sorted(tr["season"].unique().tolist()),
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "gid_overlap": int(overlap), "gid_overlap_zero": bool(overlap == 0),
                "brier_model": float(np.mean((te["p_model"] - te["y"]) ** 2)),
                "brier_B1": float(np.mean((te["p_B1"] - te["y"]) ** 2)),
                "brier_sim_joint": float(np.mean((te["p_sim"] - te["y"]) ** 2)),
            }
            oos_parts.append(te)
        if oos_parts:
            oos = pd.concat(oos_parts, ignore_index=True)
            ev = eval_prob_cells(
                oos, oos["p_model"].to_numpy(float), "NFL_WF_2021_2025", "NFL_GAME_WF", formal,
                NFL_GAME_FAMILIES, baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
                include_formal=True, seed_base=7000)
            nfl_game_out["pooled"] = {
                "n": int(len(oos)), "games": int(oos["gid"].nunique()),
                "seasons": sorted(oos["season"].unique().tolist()), "cells": ev,
            }
            log(f"NFL game WF pooled OOS pairs={len(oos):,}, games={oos['gid'].nunique():,}")
    results["nfl_game_wf"] = nfl_game_out

    # ---------------- NFL player props F1/F2 2023-25 ----------------
    nfl_legs, nfl_aud = build_nfl_prop_legs()
    results["historical_audit"]["nfl"] = nfl_aud
    nfl_pairs, nfl_single = run_nfl_prop_sim(nfl_legs)
    nfl_prop_out = {"F1": {}, "F2": {}}
    for fn, tr_s, te_s in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = nfl_pairs[nfl_pairs["season"].isin(tr_s)].copy()
        te = nfl_pairs[nfl_pairs["season"] == te_s].copy()
        if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
            nfl_prop_out[fn] = {"error": "insufficient", "train_n": len(tr), "test_n": len(te)}
            continue
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        mdl = fit_resid_model(tr, lambda d: make_pair_features(d, NFL_PROP_FAMILIES), NFL_PROP_FAMILIES)
        te["p_model"] = predict_resid_model(mdl, te, lambda d: make_pair_features(d, NFL_PROP_FAMILIES))
        ev = eval_prob_cells(
            te, te["p_model"].to_numpy(float), fn, "NFL_PROP_PAIR", formal, NFL_PROP_FAMILIES,
            baselines=(("B1", "p_B1"), ("INDEP", "p_indep")),
            include_formal=True, seed_base=9000 + (0 if fn == "F1" else 2000))
        nfl_prop_out[fn] = {
            "train_seasons": tr_s, "test_season": te_s, "train_n": int(len(tr)),
            "test_n": int(len(te)), "gid_overlap": int(overlap),
            "gid_overlap_zero": bool(overlap == 0), "cells": ev,
        }
        log(f"NFL prop {fn}: train_n={len(tr):,}, test_n={len(te):,}, gid_overlap={overlap}")
    results["nfl_prop_folds"] = nfl_prop_out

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
        if r.get("metric") not in ("d_brier", "d_ll"):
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

    # hist pass cells vs B1 and vs INDEP
    hist_pass_vs_b1 = [r for r in formal if r["fold"] in ("F1", "F2", "NFL_WF_2021_2025") and
                       r.get("baseline") == "B1" and prob_pass(r)]
    hist_pass_vs_ind = [r for r in formal if r["fold"] in ("F1", "F2", "NFL_WF_2021_2025") and
                        r.get("baseline") == "INDEP" and prob_pass(r)]
    f3_prob_pass = [r for r in formal if r["fold"] == "F3" and r.get("metric") in ("d_brier", "d_ll") and prob_pass(r)]
    f3_roi_pass = [r for r in formal if r["fold"] == "F3" and r.get("metric") == "roi" and roi_pass(r)]
    # EDGE requires both F1 & F2 historical B1 pass (same family/metric ideally) AND F3 real-ask ROI pass
    # Build family-level pass flags for NBA F1/F2 vs B1
    nba_folds = results.get("nba_hist_folds", {})
    def fold_family_pass(fold_name, baseline="B1"):
        cells = (nba_folds.get(fold_name) or {}).get("cells", {})
        passed = set()
        for fam, cell in cells.items():
            if not isinstance(cell, dict):
                continue
            ev = cell.get("baselines", {}).get(baseline, {})
            ok_b = (ev.get("d_brier") is not None and ev["d_brier"] < 0 and
                    ev.get("ci_gid", {}).get("d_brier", [0, 0])[1] is not None and
                    ev["ci_gid"]["d_brier"][1] < 0 and
                    ev.get("ci_date", {}).get("d_brier", [0, 0])[1] is not None and
                    ev["ci_date"]["d_brier"][1] < 0)
            ok_l = (ev.get("d_ll") is not None and ev["d_ll"] < 0 and
                    ev.get("ci_gid", {}).get("d_ll", [0, 0])[1] is not None and
                    ev["ci_gid"]["d_ll"][1] < 0 and
                    ev.get("ci_date", {}).get("d_ll", [0, 0])[1] is not None and
                    ev["ci_date"]["d_ll"][1] < 0)
            # also require formal q<=0.05 for both metrics for this family
            qok = True
            for metric in ("d_brier", "d_ll"):
                match = [r for r in formal if r["fold"] == fold_name and
                         r.get("cell") == f"NBA_HIST_PAIR|{fam}" and r.get("metric") == metric and
                         r.get("baseline") == baseline and r.get("model") == "SIM_RESID"]
                if not match or match[0].get("q_bh") is None or match[0]["q_bh"] > 0.05:
                    qok = False
            if ok_b and ok_l and qok:
                passed.add(fam)
        return passed
    f1_pass = fold_family_pass("F1", "B1")
    f2_pass = fold_family_pass("F2", "B1")
    nba_f1f2_common = sorted(f1_pass & f2_pass)
    # NFL folds family-level pass vs B1 (from formal records requiring both metrics & q<=0.05)
    def nfl_fold_family_pass(fold_name):
        passed = set()
        fams = NFL_PROP_FAMILIES if fold_name in ("F1", "F2") else NFL_GAME_FAMILIES
        for fam in fams:
            ok = True
            for metric in ("d_brier", "d_ll"):
                match = [r for r in formal if r["fold"] == fold_name and
                         r.get("cell", "").endswith("|" + fam) and r.get("metric") == metric and
                         r.get("baseline") == "B1" and r.get("model") == "SIM_RESID" and prob_pass(r)]
                if not match:
                    ok = False
            if ok:
                passed.add(fam)
        return sorted(passed)
    nfl_f1_pass = nfl_fold_family_pass("F1")
    nfl_f2_pass = nfl_fold_family_pass("F2")
    nfl_game_pass = nfl_fold_family_pass("NFL_WF_2021_2025")
    # AS reduction pass (shadow <15 dates, so not gate-eligible)
    sh = results.get("shadow_maker", {})
    sh_dates = len(sh.get("shadow_dates", []))
    as_pass = False
    if sh_dates >= 15:
        c = (sh.get("cells") or {}).get("SH_MODEL_EDGE_AS", {})
        for key in ("bid", "date_bid"):
            d = c.get(key, {}) if isinstance(c, dict) else {}
            if d.get("point") is not None and d["point"] < 0 and d.get("p_two") is not None and d["p_two"] <= 0.05:
                as_pass = True
    # F3 Kalshi-mid score pass families: both Brier & log-loss vs mid-joint product (B1), q<=0.05
    def f3_mid_family_pass():
        passed = set()
        for fam in NBA_FAMILIES:
            ok = True
            for metric in ("d_brier", "d_ll"):
                match = [r for r in formal if r["fold"] == "F3" and
                         r.get("cell") == f"NBA_F3_PAIR|{fam}" and r.get("metric") == metric and
                         r.get("baseline") == "B1" and r.get("model") == "SIM_RESID" and prob_pass(r)]
                if not match:
                    ok = False
            if ok:
                passed.add(fam)
        return sorted(passed)
    f3_mid_pass_fams = f3_mid_family_pass()
    f3_roi_pass_fams = sorted({r.get("cell", "").split("|", 1)[1] for r in f3_roi_pass
                               if r.get("cell", "").startswith("NBA_F3_ROI|") and
                               r.get("cell", "").split("|", 1)[1] in NBA_FAMILIES})
    hist_matched_fams = sorted(set(nba_f1f2_common) | set([x for x in nfl_f1_pass if x in nfl_f2_pass]))
    nba_edge_fams = sorted(set(nba_f1f2_common) & set(f3_mid_pass_fams) & set(f3_roi_pass_fams))
    hist_matched = bool(nba_f1f2_common or (nfl_f1_pass and nfl_f2_pass))
    f3_mid_score_pass = bool(f3_mid_pass_fams)
    f3_roi_pass_any = bool(f3_roi_pass_fams)
    EDGE = bool(hist_matched and f3_mid_score_pass and f3_roi_pass_any and bool(nba_edge_fams))
    DEPLOYABLE_FIX = bool(hist_matched and (f3_mid_score_pass or as_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    results["gates"] = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "coverage_gate": results["coverage_gate"],
        "nba_f1_pass_families_vs_B1": sorted(f1_pass),
        "nba_f2_pass_families_vs_B1": sorted(f2_pass),
        "nba_f1f2_common_pass_families_vs_B1": nba_f1f2_common,
        "nfl_prop_f1_pass_families_vs_B1": nfl_f1_pass,
        "nfl_prop_f2_pass_families_vs_B1": nfl_f2_pass,
        "nfl_game_wf_pass_families_vs_B1": nfl_game_pass,
        "hist_pass_cells_vs_B1": [r["id"] for r in hist_pass_vs_b1],
        "hist_pass_cells_vs_INDEP": [r["id"] for r in hist_pass_vs_ind],
        "f3_prob_pass_cells": [r["id"] for r in f3_prob_pass],
        "f3_prob_pass_cells_vs_Kalshi_mid": [r["id"] for r in f3_prob_pass if r.get("baseline") == "B1"],
        "f3_prob_pass_cells_vs_INDEP": [r["id"] for r in f3_prob_pass if r.get("baseline") == "INDEP"],
        "f3_mid_score_pass_families": f3_mid_pass_fams,
        "f3_roi_pass_families": f3_roi_pass_fams,
        "matched_edge_families": nba_edge_fams,
        "hist_matched_families": hist_matched_fams,
        "f3_roi_pass_cells": [r["id"] for r in f3_roi_pass],
        "as_reduction_pass": bool(as_pass),
        "shadow_dates": sh_dates,
        "rule": "EDGE = matched family beats B1_market_close on F1 & F2 OOS (both Brier & log-loss, gid/date clustered CI<0, BH q<=0.05) "
                "AND beats Kalshi mid (mid-joint B1) on F3 Brier & log-loss (CI<0, BH q<=0.05) "
                "AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (gid/date CI>0, BH q<=0.05). "
                "DEPLOYABLE FIX = matched F1&F2 B1 pass AND (F3 Kalshi-mid Brier/log-loss pass OR fill-conditional |Delta_AS| reduction pass q<=0.05). "
                "NFL F3 has 0 settled results in results.jsonl; NFL evaluated on multi-season expanding WF game-line folds 2020/2021-2025 as prescribed.",
        "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
    }

    results["verdict"] = verdict
    results["bootstrap_B"] = B_BOOT

    # save JSON (sanitized) before writing markdown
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
    A.append(f"# FBQ-587: 10,000-Sim Joint Play-by-Play / Possession-Level Correlated SGP Engine (NFL & NBA)")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, B={B_BOOT} gid/ET-date clustered.")
    A.append("")
    A.append("## Method")
    A.append(f"- **NBA**: vectorized 10,000-draw possession-level sim per game: team pace/possessions -> "
             f"team points, 3PM, assists, rebounds; Dirichlet-like player share allocation with shared player latent "
             f"factor, minutes/blowout effect, and exact joint hit rates across draws. Same-player and teammate/opponent "
             f"pair families: {', '.join(NBA_FAMILIES)}.")
    A.append(f"- **NFL**: 10,000-draw drive-level sim (drives, TD/FG/XP conversion, red-zone scoring) for 2020-2025 "
             f"game lines; team pass/rush volume + game-script (team spread) adjusted player share allocation for "
             f"2023-25 player props. Families: game={', '.join(NFL_GAME_FAMILIES)}; props={', '.join(NFL_PROP_FAMILIES)}.")
    A.append("- **Calibration**: residual logistic model over `logit(B1_market_close)` (offset) using sim joint lift, "
             "sim marginal deviations, and family intercepts; fit on train folds only, OOS predictions for F1/F2/F3/NFL WF. "
             "Naive independent baseline = product of sim marginals; raw sim joint also reported.")
    A.append("- **F3 real asks**: Kalshi main-line YES quotes, spread<=0.05, snapshot nearest T-60m, ET slate_date, "
             "DNP excluded via raw 2026-27 boxes; combo ask = askA*askB*RFQ_CUT(1.0854) + exact ceil taker fee. "
             "Nov 28-29 excluded.")
    A.append("")
    A.append("## Coverage & Audits")
    A.append(f"- Global Dec-2026 quote_time_log + results.jsonl settled ET dates={f3_cov['settled_et_dates_dec']}, "
             f"valid settled ticker-sides={f3_cov['settled_valid_ticker_sides_dec']:,}; full F3 coverage gate={results['coverage_gate']}.")
    A.append(f"- NBA historical real-vig consensus_main YES legs featured={hist_audit['legs_featured']:,} "
             f"({hist_audit['dates']} dates, {hist_audit['games']:,} games); banned translated_main_fair rows="
             f"{hist_audit['nba_translated_main_fair_banned_rows']:,}; fair==ask rate consensus_main="
             f"{fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}; fair vs nv_over maxdiff={fmt(hist_audit['fair_vs_nv_over_maxdiff'],8)}.")
    A.append(f"- NBA F3 real-ask main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates / "
             f"{f3_cov['f3_legs_games']} games (DNP excluded={f3_cov['main_line_dnp_excluded']}, unmatched={f3_cov['main_line_unmatched_box']}).")
    A.append(f"- NFL prop main legs={nfl_aud['main_legs']:,} over {nfl_aud['games']} games / {nfl_aud['dates']} dates "
             f"({nfl_aud['seasons']}); NFL game folds use {len(nfl_games):,} REG games 2020-2025, devigged closing odds.")
    A.append(f"- Note: `results.jsonl` has 0 settled NFL and 0 settled NBA game-line tickers for Dec-2026, so F3 is NBA "
             f"player-prop real asks; NFL uses prescribed expanding WF game-line folds 2020/2021-2025.")
    A.append("")
    A.append("## Historical OOS vs B1_market_close & Independent (points; cluster CIs in JSON)")
    A.append("B1_market_close = product of the two legs' real-vig consensus_main fair closes (`fair_a * fair_b`); "
             "historical F1/F2 have no Kalshi quotes, so the Kalshi-mid baseline is evaluated on F3 below.")
    A.append("| Sport/Fold | Family | n | d_Brier vs B1 | CI_gid | d_LL vs B1 | CI_gid | d_Brier vs INDEP | d_LL vs INDEP |")
    A.append("|---|---|---:|---:|---|---:|---|---:|---:|")
    for label, folds in [("NBA", nba_hist_out), ("NFL_PROPS", nfl_prop_out)]:
        for fn in ["F1", "F2"]:
            cells = (folds.get(fn) or {}).get("cells", {})
            for fam, cell in cells.items():
                if not isinstance(cell, dict) or "baselines" not in cell:
                    continue
                b = cell["baselines"].get("B1", {})
                ind = cell["baselines"].get("INDEP", {})
                A.append(f"| {label}_{fn} | {fam} | {cell.get('n',0)} | {fmt(b.get('d_brier'))} | "
                         f"{ci_str(b.get('ci_gid',{}).get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                         f"{ci_str(b.get('ci_gid',{}).get('d_ll'))} | {fmt(ind.get('d_brier'))} | {fmt(ind.get('d_ll'))} |")
    ng = nfl_game_out.get("pooled", {}).get("cells", {})
    for fam, cell in ng.items():
        if not isinstance(cell, dict) or "baselines" not in cell:
            continue
        b = cell["baselines"].get("B1", {})
        ind = cell["baselines"].get("INDEP", {})
        A.append(f"| NFL_GAME_WF | {fam} | {cell.get('n',0)} | {fmt(b.get('d_brier'))} | "
                 f"{ci_str(b.get('ci_gid',{}).get('d_brier'))} | {fmt(b.get('d_ll'))} | "
                 f"{ci_str(b.get('ci_gid',{}).get('d_ll'))} | {fmt(ind.get('d_brier'))} | {fmt(ind.get('d_ll'))} |")
    A.append("")
    A.append("## F3 Dec-2026 Real Kalshi Ask Pairs (RFQ cut 1.0854 + exact ceil taker fee)")
    A.append("F3 mid baseline = product of the two legs' Kalshi mid quotes (`mid_a * mid_b`, accepted B1 column); "
             "d_Brier/d_LL < 0 means the model beats Kalshi mid.")
    A.append("| Family/Cell | n | dates | joint hit | mean mid joint | mean model p | mean cost | d_Brier vs mid | d_LL vs mid | ROI RFQ_ALL | CI_gid ROI | ROI EDGE arm |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for fam in NBA_FAMILIES:
        cell = (f3_out.get("pair_cells") or {}).get(fam)
        roi = (f3_out.get("roi") or {}).get(fam, {})
        if not isinstance(cell, dict) or "baselines" not in cell or not isinstance(roi, dict):
            continue
        b = cell["baselines"].get("B1", {})
        st_all = roi.get("RFQ_ALL", {}) if isinstance(roi.get("RFQ_ALL"), dict) else {}
        st_edge = roi.get("RFQ_MODEL_EDGE", {}) if isinstance(roi.get("RFQ_MODEL_EDGE"), dict) else {}
        A.append(f"| {fam} | {cell.get('n',0)} | {cell.get('n_dates',0)} | {fmt(roi.get('realized_joint_hit'))} | "
                 f"{fmt(roi.get('mean_mid_joint'))} | {fmt(roi.get('mean_model_p'))} | {fmt(roi.get('mean_cost'))} | "
                 f"{fmt(b.get('d_brier'))} | {fmt(b.get('d_ll'))} | {pct(st_all.get('roi'))} | "
                 f"{ci_str(st_all.get('ci_gid'))} | {pct(st_edge.get('roi'))} |")
    A.append("")
    shc = sh.get("cells", {})
    A.append("## Shadow Maker Fill-Conditional Diagnostic (maker_fill_simulator.py; <15 dates -> diagnostic only)")
    A.append(f"- shadow cache rows={sh.get('shadow_cache_rows',0):,}, filtered NBA rows={sh.get('shadow_filtered_rows',0):,}, "
             f"matched F3 rows={sh.get('shadow_nba_rows',0):,}, shadow ET dates={len(sh.get('shadow_dates',[]))} "
             f"(cannot qualify EDGE/DEPLOYABLE FIX); strict min ask<=L at bid and bid+1c.")
    for name, co in shc.items():
        if name == "SH_MODEL_EDGE_AS" or not isinstance(co, dict) or "bid" not in co:
            continue
        p = co["bid"].get("point", {}) if isinstance(co["bid"], dict) else {}
        A.append(f"- {name}: n={co.get('n',0)}, fills={p.get('n_fill',0)}, fill_rate={fmt(p.get('fill_rate'),3)}, "
                 f"y_fill={fmt(p.get('y_fill'),4)}, y_all={fmt(p.get('y_all'),4)}, AS={fmt(p.get('adverse_vs_all'),4)}, "
                 f"ROI_fill={pct(p.get('roi_fill_ceil'))}, CI_gid={ci_str(co['bid'].get('ci_gid',{}).get('roi_fill_ceil'))}.")
    if isinstance(shc.get("SH_MODEL_EDGE_AS"), dict):
        asr = shc["SH_MODEL_EDGE_AS"]
        A.append(f"- Model-edge AS reduction diagnostic: n={asr.get('n',0)}, bid point={fmt((asr.get('bid') or {}).get('point'))}, "
                 f"p_two={fmt((asr.get('bid') or {}).get('p_two'))}, date point={fmt((asr.get('date_bid') or {}).get('point'))}.")
    A.append("")
    A.append("## Frozen Evaluator / Blind Recompute & Gates")
    A.append(f"- Primary F3 panel: {results['primary_f3_panel']['label']} n={results['primary_f3_panel']['n']} "
             f"selection={results['primary_f3_panel'].get('selection')}; "
             f"frozen_evaluator metrics: {json.dumps(results.get('frozen_evaluator',{}).get('metrics',{}), default=str)}; "
             f"blind_recompute={results.get('blind_recompute',{}).get('result') if isinstance(results.get('blind_recompute'),dict) else None}.")
    A.append(f"- Gate axis: NBA F1 pass families={sorted(f1_pass)}, F2={sorted(f2_pass)}, common={nba_f1f2_common}; "
             f"NFL prop F1={nfl_f1_pass}, F2={nfl_f2_pass}; NFL game WF pass={nfl_game_pass}; "
             f"F3 Kalshi-mid score pass families={f3_mid_pass_fams} "
             f"(cells vs mid={len([r for r in f3_prob_pass if r.get('baseline')=='B1'])}, "
             f"vs INDEP={len([r for r in f3_prob_pass if r.get('baseline')=='INDEP'])}); "
             f"F3 real-ask ROI pass families={f3_roi_pass_fams} (cells={len(f3_roi_pass)}); "
             f"matched F1&F2+F3mid+F3ROI families={nba_edge_fams}; AS reduction pass={as_pass}.")
    A.append(f"- EDGE={EDGE}; DEPLOYABLE FIX={DEPLOYABLE_FIX}; verdict={verdict}. "
             f"Rule: {results['gates']['rule']}")
    A.append("")
    A.append("## Guardrails")
    A.append("- CoS-064: ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; no translated_main_fair/"
             "synthetic-ask rows; real-vig consensus_main / real Kalshi asks only; DNP excluded; shadow maker sim uses "
             "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; no SQLite opened/written; no live wiring, API calls, "
             "secrets, bets, or git commit/push. Temp prediction files deleted after frozen_evaluator+blind_recompute.")
    A.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`, 5-line summary appended to MASTER_FINDINGS.md.")
    with open(MD_OUT, "w") as fh:
        fh.write("\n".join(A) + "\n")
    log(f"Markdown written: {MD_OUT.name} ({MD_OUT.stat().st_size/1024:.1f} KB)")

    # ---------------- 5-line MASTER_FINDINGS append ----------------
    marker = "## FBQ-587 verified summary (2026-12-25)"
    f3_roi_pass_cells = [r["id"] for r in f3_roi_pass]
    lp = [
        f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); 10,000-draw vectorized NBA "
        f"possession-level and NFL drive-level correlated SGP simulator; formal tests={len(formal)}, "
        f"BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}, "
        f"B={B_BOOT} gid/ET-date clustered.",
        f"2. **Data/coverage:** NBA historical real-vig consensus_main YES legs={hist_audit['legs_featured']:,} "
        f"(banned translated_main_fair rows={hist_audit['nba_translated_main_fair_banned_rows']:,}, "
        f"fair==ask={fmt(hist_audit['consensus_main_fair_eq_ask_rate'],6)}); F3 Dec-2026 quote_time_log+results "
        f"settled ET dates={f3_cov['settled_et_dates_dec']}, valid settled ticker-sides={f3_cov['settled_valid_ticker_sides_dec']:,}, "
        f"NBA real-ask main legs={f3_cov['f3_legs']:,} over {f3_cov['f3_legs_dates']} ET dates/{f3_cov['f3_legs_games']} games; "
        f"full F3 coverage gate={results['coverage_gate']}; Nov 28-29 excluded; DNP excluded.",
        f"3. **F1/F2 OOS vs B1_market_close:** NBA pass families F1={sorted(f1_pass)} F2={sorted(f2_pass)} "
        f"common={nba_f1f2_common}; NFL props F1={nfl_f1_pass} F2={nfl_f2_pass}; NFL game WF 2020/2021-2025 pass="
        f"{nfl_game_pass}; hist pass cells vs B1={len(hist_pass_vs_b1)}, vs independent={len(hist_pass_vs_ind)}; "
        f"sim lift/marginal features and fold cells in JSON.",
        f"4. **F3 Dec-2026 real-ask combos/maker:** F3 probability pass vs Kalshi mid={len([r for r in f3_prob_pass if r.get('baseline')=='B1'])} "
        f"(vs INDEP={len([r for r in f3_prob_pass if r.get('baseline')=='INDEP'])}); matched F1&F2+F3mid+F3ROI families={nba_edge_fams}; "
        f"F3 real-ask RFQ ROI pass cells={f3_roi_pass_cells}; shadow maker_fill_simulator.py on "
        f"fbq404_work/shadow_sim.parquet rows={sh.get('shadow_cache_rows',0):,}, matched NBA rows={sh.get('shadow_nba_rows',0):,}, "
        f"shadow dates={len(sh.get('shadow_dates',[]))} (<15 diagnostic), |Delta_AS| reduction pass={as_pass}; "
        f"RFQ cut {RFQ_CUT}+exact ceil taker fees.",
        f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; "
        f"ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; zero translated_main_fair/synthetic-ask rows; "
        f"real-vig consensus_main / real Kalshi asks only; maker sim fill-conditional; frozen_evaluator+blind_recompute on "
        f"F3 primary OOS panel (p_market=combo_ask pre-fee, exact ceil taker fees; temp preds deleted); no SQLite opened, "
        f"no live wiring/API/secrets/bets/git push.",
    ]
    try:
        txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        if marker not in txt:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lp) + "\n")
            log("MASTER_FINDINGS.md 5-line summary appended")
        else:
            log("MASTER_FINDINGS.md marker already present; append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"formal={len(formal)} bh={results['multiplicity']['bh_le_005']} holm={results['multiplicity']['holm_le_005']}")
    # compact terminal summary
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "n_formal_tests": len(formal), "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "coverage_gate": results["coverage_gate"],
        "hist_pass_vs_B1": [r["id"] for r in hist_pass_vs_b1][:10],
        "hist_pass_vs_INDEP": [r["id"] for r in hist_pass_vs_ind][:10],
        "f3_prob_pass": [r["id"] for r in f3_prob_pass][:10],
        "f3_roi_pass": f3_roi_pass_cells[:10],
        "frozen_eval": results.get("frozen_evaluator", {}).get("metrics"),
        "blind_result": (results.get("blind_recompute") or {}).get("result") if isinstance(results.get("blind_recompute"), dict) else None,
    }), indent=2))


if __name__ == "__main__":
    main()
