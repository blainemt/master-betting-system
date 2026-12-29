#!/usr/bin/env python3
"""
FBQ-668: FBQ-623 Extension - Discrete Structural Decomposition PMF+Copula on
NBA same_pts_ast_oo and same_pts_reb_oo.

Research only. Read-only derived parquet / quote archive; zero SQLite writes;
no live wiring, API calls, bets, or git commit/push.

Structural decomposition:
  PTS + AST: team-scoring Poisson/NB budget x usage-share thinning +
             team-assist Poisson/NB budget x assist-share thinning.
  PTS + REB: team-scoring Poisson/NB budget x usage-share thinning +
             FGA-miss/rebound Poisson/NB budget x rebound-share x minutes hazard.
  Marginals are Gamma-Poisson (NB2 / ZINB) team-budget frailties calibrated by
  bisection to the closing market tail at each leg's line. Joint dependence is
  a copula on the latent team/player budget frailties (Gaussian / Student-t4 /
  Student-t8 / Gumbel), selected per family on training-season Brier.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import resource
import subprocess
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtr, ndtri, stdtr, stdtrit, gammainc
from scipy.stats import spearmanr, gamma as gamma_dist

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-668"
STEM = "fbq668_fbq623_decomposition_extension_pts_ast_and_pts_reb_oo"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
TMP_PREDS = HERE / "_fbq668_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq668_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq668_tmp_claim.json"

SEED = 668001
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 20
C_MODEL = 2.0
ET = "America/New_York"
FAMILIES = ["same_pts_ast_oo", "same_pts_reb_oo"]
KINDS = ["gauss", "t4", "t8", "gumbel"]
BASELINES = ["INDEP", "GAUSS_COPULA", "GUMBEL_COPULA"]
M_GRID = 24
FRONTIER_CUTS = np.unique(np.round(np.concatenate([np.arange(1.00, 1.1201, 0.005), [RFQ_CUT]]), 4))
REPORT_CUTS = [1.00, 1.02, 1.04, 1.06, 1.08, 1.0854, 1.10, 1.12]
STAT_MAP = {"pts": ("pts", "p_pts"), "ast": ("ast", "p_ast"), "reb": ("reb", "p_reb")}


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F587 = load_mod("f587", HERE / "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.py")
log("F550/FBQ587 helpers imported")


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logistic(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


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


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        return "-" if not math.isfinite(v) else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


# ---------------------------------------------------------------------------
# Data loading / extended causal box features
# ---------------------------------------------------------------------------
def build_ext_features(pg_all, tg_all):
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    for c in ["pts", "reb", "ast", "tpm", "min", "fga", "fgm", "fta", "ftm", "tpa", "tov", "pf", "blk", "stl"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    played = pd.to_numeric(pg["played"], errors="coerce").fillna(0.0)
    pg["_played"] = played
    pg["non3"] = pg["pts"] - 3.0 * pg["tpm"]
    # per-game shares from played rows (team totals)
    pg["usg_raw"] = np.where(pg["_played"] == 1, pg["fga"] + 0.44 * pg["fta"] + pg["tov"], np.nan)
    for sm, nm in [("usg_raw", "usg_share"), ("ast", "ast_share"), ("reb", "reb_share"),
                   ("pts", "pts_share"), ("min", "min_share")]:
        if sm == "usg_raw":
            tot = pg.groupby(["gid", "team"], sort=False)["usg_raw"].transform("sum")
        else:
            tmp = pg[sm].where(pg["_played"] == 1)
            tot = tmp.groupby([pg["gid"], pg["team"]], sort=False).transform("sum")
        pg[nm] = np.where(pg["_played"] == 1, pg[sm] / tot.replace(0, np.nan), 0.0)
        pg[nm] = pd.to_numeric(pg[nm], errors="coerce").fillna(0.0)
    pg["miss_fg"] = np.where(pg["_played"] == 1, pg["fga"] - pg["fgm"], np.nan)
    team_miss = pg.groupby(["gid", "team"], sort=False)["miss_fg"].transform("sum")
    pg["miss_share"] = np.where(pg["_played"] == 1, pg["miss_fg"] / team_miss.replace(0, np.nan), 0.0)
    pg["miss_share"] = pd.to_numeric(pg["miss_share"], errors="coerce").fillna(0.0)

    pst = pd.DataFrame({"pid": pg["pid"], "gid": pg["gid"]})
    for c in ["pts", "reb", "ast", "tpm", "min", "non3", "fga", "fgm", "fta", "ftm", "tpa", "tov", "pf",
              "usg_share", "ast_share", "reb_share", "pts_share", "min_share", "miss_share"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        if c in ("pts", "reb", "ast", "tpm", "min", "non3", "fga", "fta", "tov"):
            pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    pst["p_played_rate"] = pd.to_numeric(pg["_played"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()

    # team rolling context (strictly prior 10 team games)
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    for c in ["pace_est", "poss", "tmin", "pts", "reb", "ast", "fga", "fgm", "fta", "ftm", "tpm", "tpa"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    oppmap = tg[["gid", "team", "pts", "reb", "ast"]].rename(
        columns={"team": "opp", "pts": "opp_pts", "reb": "opp_reb", "ast": "opp_ast"})
    tg = tg.merge(oppmap, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    tspecs = [("own_pace10", "pace_est"), ("own_poss10", "poss"), ("own_tmin10", "tmin"),
              ("own_pts10", "pts"), ("own_pts_allowed10", "opp_pts"),
              ("own_ast10", "ast"), ("own_ast_allowed10", "opp_ast"),
              ("own_reb10", "reb"), ("own_reb_allowed10", "opp_reb"),
              ("own_fga10", "fga"), ("own_fgm10", "fgm"), ("own_fta10", "fta"),
              ("own_ftm10", "ftm"), ("own_tpm10", "tpm"), ("own_tpa10", "tpa")]
    for out_c, src in tspecs:
        s = pd.to_numeric(tg[src], errors="coerce")
        tg[out_c] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    tcols = ["gid", "team"] + [c for c, _ in tspecs]
    tt = tg[tcols].copy()
    opp_tt = tt.rename(columns={"team": "opp", **{c: c.replace("own_", "opp_") for c in tcols[2:]}})

    nf = F550.build_features(pg_all, tg_all)[0].copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    for c in list(tt.columns) + list(opp_tt.columns):
        if c in nf.columns and c not in ("gid", "team", "opp"):
            nf = nf.drop(columns=[c])
    nf = nf.merge(pst, on=["gid", "pid"], how="left")
    nf = nf.merge(tt, on=["gid", "team"], how="left")
    nf = nf.merge(opp_tt, on=["gid", "opp"], how="left")
    nf["date_et"] = nf["date_et"].astype(str)
    for c in nf.columns:
        if c not in ("gid", "pid", "date_et", "season", "team", "opp", "posg", "name", "nn"):
            nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf["non3"] = nf["pts"] - 3.0 * nf["tpm"]
    nf = nf[(nf["played"].fillna(0) == 1) & (nf["p_n_prior"] >= 3)].copy()
    need = ["p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "p_non3",
            "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share",
            "own_pts10", "own_ast10", "own_reb10", "own_fga10", "own_fgm10",
            "own_pace10", "own_poss10"]
    nf = nf.dropna(subset=need).reset_index(drop=True)
    log(f"ext box features rows={len(nf):,}, seasons={nf['season'].value_counts().to_dict()}")
    return nf


def pair_row(fam, ga, gb, with_ask=False):
    yA, yB = float(ga["y"]), float(gb["y"])
    rec = {
        "family": fam, "gid": str(ga["gid"]), "date": str(ga["date"]), "season": str(ga["season"]),
        "team": str(ga["team"]), "opp": str(ga.get("opp", "")),
        "A_pid": str(ga["pid"]), "B_pid": str(gb["pid"]),
        "A_player": str(ga.get("player", "")), "B_player": str(gb.get("player", "")),
        "A_market": str(ga["market"]), "B_market": str(gb["market"]),
        "A_line": float(ga["line"]), "B_line": float(gb["line"]),
        "pA_mkt": float(np.clip(ga["p_mkt"], 1e-4, 1 - 1e-4)),
        "pB_mkt": float(np.clip(gb["p_mkt"], 1e-4, 1 - 1e-4)),
        "yA": yA, "yB": yB, "y": yA * yB,
        "p_B1": float(np.clip(ga["p_mkt"], 1e-4, 1 - 1e-4) * np.clip(gb["p_mkt"], 1e-4, 1 - 1e-4)),
    }
    if with_ask:
        rec.update({
            "A_ticker": str(ga.get("ticker", "")), "B_ticker": str(gb.get("ticker", "")),
            "askA": float(ga.get("ask", np.nan)), "askB": float(gb.get("ask", np.nan)),
            "bidA": float(ga.get("bid", np.nan)), "bidB": float(gb.get("bid", np.nan)),
            "no_askA": float(ga.get("no_ask", np.nan)), "no_askB": float(gb.get("no_ask", np.nan)),
        })
    return rec


def build_hist_pairs(hist):
    rows = []
    for gid, lg in hist.groupby("gid", sort=False):
        lg = lg.reset_index(drop=True)
        for fam, ia, ib in F587.nba_select_pairs(lg):
            if fam in FAMILIES:
                rows.append(pair_row(fam, lg.loc[ia], lg.loc[ib]))
    return pd.DataFrame(rows)


def build_f3_main_pairs(f3):
    rows = []
    for gid, lg in f3.groupby("gid", sort=False):
        lg = lg.reset_index(drop=True)
        for fam, ia, ib in F587.nba_select_pairs(lg):
            if fam in FAMILIES:
                rows.append(pair_row(fam, lg.loc[ia], lg.loc[ib], with_ask=True))
    return pd.DataFrame(rows)


def load_f3_entries(pg_raw, nf):
    res, res_counts = F587.load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    q = f"""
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
    """
    entry = con.sql(q).fetchdf()
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["mid"] = 0.5 * (pd.to_numeric(entry["bid"], errors="coerce") + pd.to_numeric(entry["ask"], errors="coerce"))
    entry["d50"] = (entry["mid"] - 0.5).abs()
    entry["team"] = entry["team"].fillna("").astype(str)
    entry["player"] = entry["player"].fillna("").astype(str)
    entry = entry.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    entry["rk"] = entry.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    entry["market"] = entry["series"].map(F587.NBA_SERIES)
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    entry["nn"] = entry["player"].fillna("").map(F550.norm_name)
    rows, nu, nd = [], 0, 0
    for r in entry.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            nu += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            nd += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series), "market": str(r.market),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "mid": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "no_ask": float(r.no_ask), "no_bid": float(r.no_bid), "y": float(r.y), "rk": int(r.rk),
        })
    ent = pd.DataFrame(rows)
    fcols = ["pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min",
             "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share",
             "own_pts10", "own_ast10", "own_reb10", "own_fga10", "own_fgm10", "own_pace10"]
    nf_sub = nf[["gid"] + fcols].drop_duplicates(["gid", "pid"])
    if len(ent):
        ent = ent.merge(nf_sub, on=["gid", "pid"], how="left")
        ent = ent.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
        ent["season"] = "2026-27"
    print_df = {
        "quote_total_rows": total_rows, "results_counts": res_counts,
        "entry_rows_pre_box": int(len(entry)), "entry_unmatched_box": nu, "entry_dnp_excluded": nd,
        "entries_matched": int(len(ent)), "main_entries": int((ent["rk"] == 1).sum()) if len(ent) else 0,
        "alt_entries": int((ent["rk"] >= 2).sum()) if len(ent) else 0,
        "entry_dates": int(ent["date"].nunique()) if len(ent) else 0,
        "alt_dates": int(ent.loc[ent["rk"] >= 2, "date"].nunique()) if len(ent) else 0,
        "no_ask_min": float(ent["no_ask"].min()) if len(ent) else None,
        "no_ask_max": float(ent["no_ask"].max()) if len(ent) else None,
    }
    log(f"F3 entries matched={len(ent):,} main={print_df['main_entries']:,} alt={print_df['alt_entries']:,} "
        f"dates={print_df['entry_dates']} alt_dates={print_df['alt_dates']}")
    return ent, print_df


def augment_f3_main(f3_main, entries):
    m = entries[entries["rk"] == 1][["ticker", "ask", "no_ask", "bid", "mid", "p_mkt", "y"]].copy()
    for c in ["ask", "no_ask", "bid", "mid", "p_mkt", "y"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["ticker"] = m["ticker"].astype(str)
    ma = m.rename(columns={"ask": "askA_e", "no_ask": "no_askA_e", "bid": "bidA_e",
                           "mid": "midA_e", "p_mkt": "pA_e", "y": "yA_e"})
    mb = m.rename(columns={"ask": "askB_e", "no_ask": "no_askB_e", "bid": "bidB_e",
                           "mid": "midB_e", "p_mkt": "pB_e", "y": "yB_e"})
    f3 = f3_main.copy()
    f3["A_ticker"] = f3["A_ticker"].astype(str)
    f3["B_ticker"] = f3["B_ticker"].astype(str)
    f3 = f3.merge(ma, left_on="A_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    f3 = f3.merge(mb, left_on="B_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    f3["askA"] = pd.to_numeric(f3["askA"], errors="coerce").fillna(f3["askA_e"])
    f3["askB"] = pd.to_numeric(f3["askB"], errors="coerce").fillna(f3["askB_e"])
    f3["no_askA"] = f3["no_askA_e"]
    f3["no_askB"] = f3["no_askB_e"]
    f3["alt_flag"] = False
    log(f"F3 main pairs augmented n={len(f3):,} no_askA nonnull={f3['no_askA'].notna().mean():.4f}")
    return f3


def build_alt_pairs(entries):
    allowed = {(1, 2), (2, 1), (2, 2), (2, 3), (3, 2)}
    fam_pairs = [("same_pts_reb_oo", "pts", "reb"), ("same_pts_ast_oo", "pts", "ast")]
    rows = []
    ent = entries.copy()
    ent["gid"] = ent["gid"].astype(str)
    ent["pid"] = ent["pid"].astype(str)
    for (date, gid, pid), g in ent.groupby(["date", "gid", "pid"], sort=False):
        by_m = {}
        for r in g.itertuples(index=False):
            by_m.setdefault(str(r.market), {}).setdefault(int(r.rk), []).append(r)
        for fam, ma, mb in fam_pairs:
            pa, pb = by_m.get(ma, {}), by_m.get(mb, {})
            if not pa or not pb:
                continue
            for (ra, rb) in allowed:
                for a in pa.get(ra, []):
                    for b in pb.get(rb, []):
                        if str(a.ticker) == str(b.ticker):
                            continue
                        yA, yB = float(a.y), float(b.y)
                        rows.append({
                            "family": fam, "gid": gid, "date": str(date), "season": "2026-27",
                            "team": str(a.team), "opp": str(a.opp),
                            "A_pid": str(a.pid), "B_pid": str(b.pid),
                            "A_player": str(a.player), "B_player": str(b.player),
                            "A_market": str(a.market), "B_market": str(b.market),
                            "A_line": float(a.line), "B_line": float(b.line),
                            "pA_mkt": float(a.p_mkt), "pB_mkt": float(b.p_mkt),
                            "yA": yA, "yB": yB, "y": yA * yB,
                            "p_B1": float(a.p_mkt) * float(b.p_mkt),
                            "askA": float(a.ask), "askB": float(b.ask),
                            "no_askA": float(a.no_ask), "no_askB": float(b.no_ask),
                            "A_ticker": str(a.ticker), "B_ticker": str(b.ticker),
                            "alt_flag": True, "rkA": int(ra), "rkB": int(rb),
                        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df[(df["askA"] > 0) & (df["askA"] < 1) & (df["askB"] > 0) & (df["askB"] < 1)]
        df = df.drop_duplicates(["A_ticker", "B_ticker"]).reset_index(drop=True)
    log(f"F3 alt pairs n={len(df):,} dates={df['date'].nunique() if len(df) else 0} "
        f"fams={df['family'].value_counts().to_dict() if len(df) else {}}")
    return df


def attach_pair_features(pairs, nf):
    p = pairs.copy()
    p["gid"] = p["gid"].astype(str)
    p["A_pid"] = p["A_pid"].astype(str)
    p["B_pid"] = p["B_pid"].astype(str)
    cols = ["gid", "pid", "team", "opp", "posg", "pts", "reb", "ast", "tpm", "min", "fga", "fgm", "fta", "ftm", "tpa", "tov",
            "p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "p_non3",
            "p_pts_sd", "p_reb_sd", "p_ast_sd", "p_tpm_sd", "p_min_sd",
            "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share", "p_miss_share",
            "p_fga", "p_fgm", "p_fta", "p_ftm", "p_tov", "p_played_rate",
            "own_pts10", "own_pts_allowed10", "own_ast10", "own_ast_allowed10", "own_reb10", "own_reb_allowed10",
            "own_fga10", "own_fgm10", "own_fta10", "own_ftm10", "own_tpm10", "own_tpa10",
            "own_pace10", "own_poss10", "own_tmin10",
            "opp_pts10", "opp_pts_allowed10", "opp_ast10", "opp_ast_allowed10", "opp_reb10", "opp_reb_allowed10",
            "opp_fga10", "opp_fgm10", "opp_fta10", "opp_ftm10", "opp_tpm10", "opp_tpa10",
            "opp_pace10", "opp_poss10"]
    cols = [c for c in cols if c in nf.columns]
    nf_sub = nf[cols].copy()
    nf_sub = nf_sub.drop_duplicates(["gid", "pid"])
    aa = nf_sub.rename(columns={"pid": "A_pid", **{c: "A_" + c for c in cols if c not in ("gid", "pid", "A_pid")}})
    bb = nf_sub.rename(columns={"pid": "B_pid", **{c: "B_" + c for c in cols if c not in ("gid", "pid", "B_pid")}})
    p = p.merge(aa, on=["gid", "A_pid"], how="left")
    p = p.merge(bb, on=["gid", "B_pid"], how="left")
    for c in cols:
        if c in ("gid", "pid", "team", "opp", "posg"):
            continue
        if f"A_{c}" in p and f"B_{c}" in p:
            p[f"B_{c}"] = p[f"B_{c}"].fillna(p[f"A_{c}"])
    return p


# ---------------------------------------------------------------------------
# Dispersion / residual dependence (expanding window from train seasons)
# ---------------------------------------------------------------------------
def nb2_p0(mu, r):
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    r = np.clip(np.asarray(r, float), 0.2, 100)
    return (r / (r + mu)) ** r


def estimate_disp(x, mu):
    x = np.asarray(x, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    ok = np.isfinite(x) & np.isfinite(mu)
    x, mu = x[ok], mu[ok]
    if len(x) < 10:
        return 10.0, 0.0
    a = mu ** 2
    b = (x - mu) ** 2 - mu
    r = float(np.clip(np.sum(a * a) / max(np.sum(a * b), 1e-9), 0.4, 50))
    p0_emp = float(np.mean(x == 0))
    p0_nb = float(np.mean(nb2_p0(mu, r)))
    pi0 = float(np.clip((p0_emp - p0_nb) / max(1 - p0_nb, 1e-6), 0.0, 0.45))
    return r, pi0


def family_taus(nf, train_seasons):
    s = nf[nf["season"].isin(train_seasons)].copy()
    for c in ["pts", "tpm", "non3", "reb", "ast"]:
        s["z_" + c] = (s[c] - s["p_" + c]) / s["p_" + c + "_sd"].clip(lower=0.5)
    out = {}
    def sp(a, b):
        z = np.isfinite(a) & np.isfinite(b)
        if z.sum() < 50:
            return 0.0
        return float(spearmanr(a[z], b[z]).statistic)
    out["same_pts_reb_oo"] = sp(s["z_pts"].to_numpy(float), s["z_reb"].to_numpy(float))
    out["same_pts_ast_oo"] = sp(s["z_pts"].to_numpy(float), s["z_ast"].to_numpy(float))
    return out


def structural_variance_decomp(nf, train_seasons):
    """Team-budget vs player-share variance and correlation terms on training box rows."""
    s = nf[nf["season"].isin(train_seasons)].copy()
    tg = s.groupby(["gid", "team"], as_index=False).agg(
        team_pts=("pts", "sum"), team_ast=("ast", "sum"), team_reb=("reb", "sum"), team_min=("min", "sum"))
    s = s.merge(tg, on=["gid", "team"], how="left")
    out = {}
    for stat in ["pts", "ast", "reb"]:
        x = np.log(s[stat].to_numpy(float) + 0.5)
        tx = np.log(s["team_" + stat].to_numpy(float) + 0.5)
        share = x - tx
        out[stat] = {"var_log": float(np.var(x)), "var_team_log": float(np.var(tx)),
                     "var_share_log": float(np.var(share)),
                     "cov_team_share": float(np.cov(tx, share, ddof=0)[0, 1]) if len(x) > 1 else 0.0}
    tg2 = s.drop_duplicates(["gid", "team"])[["gid", "team", "team_pts", "team_ast", "team_reb"]]
    lt = np.log(tg2[["team_pts", "team_ast", "team_reb"]].to_numpy(float) + 0.5)
    ct = np.corrcoef(lt.T)
    out["rho_budget_pts_ast"] = float(ct[0, 1])
    out["rho_budget_pts_reb"] = float(ct[0, 2])
    sh = {}
    for stat in ["pts", "ast", "reb"]:
        sh[stat] = np.log(s[stat].to_numpy(float) + 0.5) - np.log(s["team_" + stat].to_numpy(float) + 0.5)
    out["rho_share_pts_ast"] = float(np.corrcoef(sh["pts"], sh["ast"])[0, 1])
    out["rho_share_pts_reb"] = float(np.corrcoef(sh["pts"], sh["reb"])[0, 1])
    lmin = np.log(s["min"].to_numpy(float) + 1.0)
    lpm = np.log(s["p_min"].to_numpy(float) + 1.0)
    zmin = lmin - lpm
    out["var_min_resid_log"] = float(np.var(zmin))
    out["corr_min_pts_share"] = float(np.corrcoef(zmin, sh["pts"])[0, 1])
    out["corr_min_ast_share"] = float(np.corrcoef(zmin, sh["ast"])[0, 1])
    out["corr_min_reb_share"] = float(np.corrcoef(zmin, sh["reb"])[0, 1])
    for a, b, fam in [("pts", "ast", "same_pts_ast_oo"), ("pts", "reb", "same_pts_reb_oo")]:
        xa = np.log(s[a].to_numpy(float) + 0.5); xb = np.log(s[b].to_numpy(float) + 0.5)
        ta = np.log(s["team_" + a].to_numpy(float) + 0.5); tb = np.log(s["team_" + b].to_numpy(float) + 0.5)
        sa, sb = xa - ta, xb - tb
        cov_t = np.cov(ta, tb, ddof=0)[0, 1]
        cov_s = np.cov(sa, sb, ddof=0)[0, 1]
        cov_cross1 = np.cov(ta, sb, ddof=0)[0, 1]
        cov_cross2 = np.cov(sa, tb, ddof=0)[0, 1]
        vtot_a, vtot_b = np.var(xa), np.var(xb)
        out[f"{fam}_cov_terms"] = {"team": float(cov_t), "share": float(cov_s),
                                   "cross_ts": float(cov_cross1), "cross_st": float(cov_cross2),
                                   "total": float(cov_t + cov_s + cov_cross1 + cov_cross2),
                                   "pearson_log": float(np.corrcoef(xa, xb)[0, 1])}
        out[f"{fam}_rho_struct_shared"] = float((cov_t + cov_s) / np.sqrt(max(vtot_a * vtot_b, 1e-12)))
    return out


# ---------------------------------------------------------------------------
# Copulas / structural Gamma-frailty PMF
# ---------------------------------------------------------------------------
def cop_param(tau, kind):
    tau = float(np.clip(tau, -0.8, 0.8)) if np.isfinite(tau) else 0.0
    if kind == "indep":
        return 0.0
    if kind == "gauss":
        return float(np.clip(np.sin(np.pi * tau / 2.0), -0.85, 0.85))
    if kind in ("t4", "t8"):
        df = 4.0 if kind == "t4" else 8.0
        rho = float(np.clip(np.sin(np.pi * tau / 2.0), -0.85, 0.85))
        return (df, rho)
    if kind == "gumbel":
        return float(1.0 / (1.0 - tau)) if tau > 0 else 1.0
    return 0.0


def copula_uniform_grid(kind, param, M=24):
    """Conditional-quantile grid (M x M) with exact marginal uniform nodes."""
    uA = (np.arange(M) + 0.5) / M
    w = (np.arange(M) + 0.5) / M
    if kind == "indep":
        return uA, np.broadcast_to(w[None, :], (M, M)).copy()
    if kind == "gauss":
        rho = float(cop_param(param, "gauss")) if not isinstance(param, tuple) else float(param[1])
        a = ndtri(uA)[:, None]
        b = ndtri(w)[None, :]
        zB = rho * a + np.sqrt(max(1.0 - rho * rho, 1e-8)) * b
        return uA, ndtr(zB)
    if kind in ("t4", "t8"):
        df = 4.0 if kind == "t4" else 8.0
        rho = float(cop_param(param, kind)[1]) if not isinstance(param, tuple) else float(param[1])
        rho = float(np.clip(rho, -0.85, 0.85))
        tA = stdtrit(df, np.clip(uA, 1e-8, 1 - 1e-8))
        w_t = stdtrit(df + 1.0, np.clip(w, 1e-8, 1 - 1e-8))
        scale = np.sqrt((df + tA[:, None] ** 2) * (1.0 - rho * rho) / (df + 1.0))
        tB = rho * tA[:, None] + scale * w_t[None, :]
        return uA, np.clip(stdtr(df, tB), 1e-9, 1 - 1e-9)
    if kind == "gumbel":
        th = float(param) if not isinstance(param, tuple) else float(param)
        th = max(th, 1.0)
        ua = np.clip(uA, 1e-8, 1 - 1e-8)
        Au = (-np.log(ua)) ** th
        v = np.broadcast_to(w[None, :], (M, M)).copy()
        lo = np.full((M, M), 1e-10); hi = np.ones((M, M)) - 1e-10
        for _ in range(48):
            mid = 0.5 * (lo + hi)
            Av = (-np.log(np.clip(mid, 1e-12, 1 - 1e-12))) ** th
            S = Au[:, None] + Av
            C = np.exp(-(S ** (1.0 / th)))
            dC = C * (S ** (1.0 / th - 1.0)) * (Au[:, None] ** (1.0 - 1.0 / th)) / ua[:, None]
            too = dC < w[None, :]
            lo = np.where(too, mid, lo)
            hi = np.where(too, hi, mid)
        return uA, np.clip(0.5 * (lo + hi), 1e-8, 1 - 1e-8)
    raise ValueError(kind)


_GL_T, _GL_W = np.polynomial.legendre.leggauss(28)
_GL_T = 0.5 * (_GL_T + 1.0)
_GL_W = 0.5 * _GL_W


def cop_surv(u, v, kind="gauss", param=0.0):
    u = np.clip(np.asarray(u, float), 0.0, 1.0)
    v = np.clip(np.asarray(v, float), 0.0, 1.0)
    shape = np.broadcast_shapes(u.shape, v.shape)
    u = np.broadcast_to(u, shape); v = np.broadcast_to(v, shape)
    if kind == "indep":
        return np.clip((1.0 - u) * (1.0 - v), 0.0, 1.0)
    out = np.zeros(shape, float)
    out = np.where(v <= 0, 1.0 - u, out)
    out = np.where(u <= 0, 1.0 - v, out)
    out = np.where((u >= 1) | (v >= 1), 0.0, out)
    act = (u > 0) & (v > 0) & (u < 1) & (v < 1)
    if not np.any(act):
        return out
    ua = u[act].ravel(); va = v[act].ravel()
    if kind == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(np.clip(ua, 1e-12, 1.0 - 1e-12)); lv = -np.log(np.clip(va, 1e-12, 1.0 - 1e-12))
        C = np.exp(-(lu ** th + lv ** th) ** (1.0 / th))
        D = 1.0 - ua - va + C
    elif kind == "gauss":
        rho = float(np.clip(param, -0.85, 0.85))
        a = ndtri(np.clip(ua, 1e-12, 1.0 - 1e-12)); b = ndtri(np.clip(va, 1e-12, 1.0 - 1e-12))
        s = np.sqrt(max(1.0 - rho * rho, 1e-8))
        z = a[:, None] + 10.0 * _GL_T[None, :]
        integ = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi) * ndtr((rho * z - b[:, None]) / s)
        D = 10.0 * (integ @ _GL_W)
    else:
        df, rho = float(param[0]), float(param[1])
        rho = float(np.clip(rho, -0.85, 0.85))
        a = stdtrit(df, np.clip(ua, 1e-12, 1.0 - 1e-12))
        b = stdtrit(df, np.clip(va, 1e-12, 1.0 - 1e-12))
        x = a[:, None] + 16.0 * _GL_T[None, :]
        cst = np.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / np.sqrt(df * np.pi)
        pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
        scale = np.sqrt((df + x * x) * (1.0 - rho * rho) / (df + 1.0))
        cond = stdtr(df + 1.0, (rho * x - b[:, None]) / np.maximum(scale, 1e-8))
        D = 16.0 * ((pdf * cond) @ _GL_W)
    out[act] = np.clip(D, 0.0, 1.0)
    return out


def solve_share_gamma(target_p, pi0, mu_team, m, H1, lo=1e-4, hi=0.999, iters=34):
    """Solve share s so (1-pi0)*mean_q gammainc(m, s*mu_team*H1_q) = target_p."""
    target_p = np.clip(np.asarray(target_p, float), 1e-6, 1.0 - 1e-6)
    N = len(target_p)
    pi_eff = np.clip(np.asarray(pi0, float), 0.0, 0.45)
    max_tail = (1.0 - pi_eff)
    target_adj = np.minimum(target_p, max_tail * 0.9995)
    target_adj = np.clip(target_adj / np.maximum(1.0 - pi_eff, 1e-6), 1e-6, 1.0 - 1e-6)
    mu_team = np.clip(np.asarray(mu_team, float), 1.0, 250.0)
    m = np.asarray(m, int)
    H1 = np.asarray(H1, float)[None, :]
    lo_a = np.full(N, lo); hi_a = np.full(N, hi)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        lam = mid[:, None] * mu_team[:, None] * H1
        tail = gammainc(m[:, None], lam).mean(axis=1)
        too = tail < target_adj
        lo_a = np.where(too, mid, lo_a)
        hi_a = np.where(too, hi_a, mid)
    s = 0.5 * (lo_a + hi_a)
    lam = s[:, None] * mu_team[:, None] * H1
    tail = (1.0 - pi_eff) * gammainc(m[:, None], lam).mean(axis=1)
    return s, tail


def nb2_tail_analytic(mu, r, pi0, m):
    """ZINB tail P(X >= m) with NB2 dispersion r, zero inflation pi0 (analytic audit)."""
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu_b = np.broadcast_to(mu_a, (N,))
    r_b = np.broadcast_to(np.asarray(r, float), (N,))
    pi_b = np.broadcast_to(np.asarray(pi0, float), (N,))
    m_b = np.broadcast_to(np.asarray(m, float), (N,))
    K = int(max(10, np.max(m_b) + 30)) if N else 10
    mu_c = np.clip(mu_b, 1e-5, None)[:, None]
    r_c = np.clip(r_b, 0.2, 100)[:, None]
    pi_c = np.clip(pi_b, 0.0, 0.9)[:, None]
    k = np.arange(K + 1, dtype=float)[None, :]
    lp = (gammaln(k + r_c) - gammaln(r_c) - gammaln(k + 1.0) +
          r_c * np.log(r_c / (r_c + mu_c)) + k * np.log(mu_c / (r_c + mu_c)))
    p = np.exp(lp)
    p[:, 1:] *= (1.0 - pi_c)
    p[:, 0] = pi_c[:, 0] + (1.0 - pi_c[:, 0]) * p[:, 0]
    cdf = np.cumsum(p, axis=1)
    idx = np.clip(m_b - 1, -1, K).astype(int)
    prev = np.where(idx >= 0, cdf[np.arange(N), np.clip(idx, 0, K)], 0.0)
    return np.clip(1.0 - prev, 0.0, 1.0)


def predict_structural(pairs, fold_params, kind="gauss", M=M_GRID):
    """Return yy, nn probabilities + calibration audit for pairs of both families."""
    N = len(pairs)
    disp = fold_params["disp"]
    taus = fold_params["tau"]
    yyb = np.zeros(N)
    audit = []
    for fam in FAMILIES:
        msk = (pairs["family"].astype(str) == fam).to_numpy()
        if msk.sum() == 0:
            continue
        sub = pairs.loc[msk].reset_index(drop=True)
        n = len(sub)
        statB = "ast" if fam == "same_pts_ast_oo" else "reb"
        rA, piA = disp["pts"]["r"], disp["pts"]["pi0"]
        rB, piB = disp[statB]["r"], disp[statB]["pi0"]
        muT = np.clip(0.65 * sub["A_own_pts10"].to_numpy(float) + 0.35 * sub["A_opp_pts_allowed10"].to_numpy(float), 75.0, 145.0)
        pace = np.clip(0.5 * (sub["A_own_pace10"].to_numpy(float) + sub["A_opp_pace10"].to_numpy(float)) /
                       np.maximum(sub["A_own_pace10"].to_numpy(float), 1.0), 0.85, 1.15)
        if statB == "ast":
            muB = np.clip((0.7 * sub["A_own_ast10"].to_numpy(float) +
                           0.3 * sub["A_opp_ast_allowed10"].to_numpy(float)) * pace, 14.0, 45.0)
        else:
            opp_miss = (sub["A_opp_fga10"].to_numpy(float) - sub["A_opp_fgm10"].to_numpy(float)) / np.maximum(sub["A_opp_fga10"].to_numpy(float), 1.0)
            muB = np.clip((0.7 * sub["A_own_reb10"].to_numpy(float) +
                           0.3 * sub["A_opp_reb_allowed10"].to_numpy(float)) * pace *
                          (0.5 + 0.5 * np.clip(opp_miss, 0.25, 0.75) / 0.53), 25.0, 65.0)
        mA = np.floor(sub["A_line"].to_numpy(float)).astype(int) + 1
        mB = np.floor(sub["B_line"].to_numpy(float)).astype(int) + 1
        pA_t = sub["pA_mkt"].to_numpy(float)
        pB_t = sub["pB_mkt"].to_numpy(float)
        tau = taus.get(fam, 0.0)
        param = cop_param(tau, kind)
        uA, uB = copula_uniform_grid(kind, param, M=M)
        u_marg = (np.arange(M) + 0.5) / M
        HA1 = gamma_dist.ppf(np.clip(u_marg, 1e-9, 1 - 1e-9), a=rA, scale=1.0 / rA)
        HB1 = gamma_dist.ppf(np.clip(u_marg, 1e-9, 1 - 1e-9), a=rB, scale=1.0 / rB)
        sA, tailA = solve_share_gamma(pA_t, np.full(n, piA), muT, mA, HA1)
        sB, tailB = solve_share_gamma(pB_t, np.full(n, piB), muB, mB, HB1)
        muA = sA * muT
        muB_ = sB * muB
        HA2 = gamma_dist.ppf(np.clip(uA, 1e-9, 1 - 1e-9), a=rA, scale=1.0 / rA)[:, None]
        HB2 = gamma_dist.ppf(np.clip(uB, 1e-9, 1 - 1e-9), a=rB, scale=1.0 / rB)
        yy = np.empty(n)
        Bchunk = 2000
        for st in range(0, n, Bchunk):
            en = min(st + Bchunk, n)
            lamA = muA[st:en, None, None] * HA2[None, :, :]
            lamB = muB_[st:en, None, None] * HB2[None, :, :]
            ta = gammainc(mA[st:en, None, None], lamA)
            tb = gammainc(mB[st:en, None, None], lamB)
            yy[st:en] = (ta * tb).mean(axis=(1, 2))
        yy = (1.0 - piA) * (1.0 - piB) * yy
        yy = np.clip(yy, 1e-6, 1 - 1e-6)
        yyb[msk] = yy
        # analytic NB2 marginal audit at calibrated means
        anA = nb2_tail_analytic(muA, rA, piA, mA)
        anB = nb2_tail_analytic(muB_, rB, piB, mB)
        audit.append({
            "family": fam, "n": int(n),
            "max_abs_tailA_mkt": float(np.max(np.abs(tailA - pA_t))),
            "max_abs_tailB_mkt": float(np.max(np.abs(tailB - pB_t))),
            "analytic_max_abs_tailA_mkt": float(np.max(np.abs(anA - pA_t))),
            "analytic_max_abs_tailB_mkt": float(np.max(np.abs(anB - pB_t))),
            "analytic_mean_abs_tailA_mkt": float(np.mean(np.abs(anA - pA_t))),
            "analytic_mean_abs_tailB_mkt": float(np.mean(np.abs(anB - pB_t))),
            "shareA_min": float(sA.min()), "shareA_med": float(np.median(sA)), "shareA_max": float(sA.max()),
            "shareB_min": float(sB.min()), "shareB_med": float(np.median(sB)), "shareB_max": float(sB.max()),
            "mu_team_A_med": float(np.median(muT)), "mu_team_B_med": float(np.median(muB)),
            "prior_shareA_med": float(np.median(sub["A_p_usg_share"].to_numpy(float))),
            "prior_shareB_med": float(np.median(sub["A_p_ast_share" if statB == "ast" else "A_p_reb_share"].to_numpy(float))),
        })
    pA = pairs["pA_mkt"].to_numpy(float); pB = pairs["pB_mkt"].to_numpy(float)
    nnb = np.clip(1.0 - pA - pB + yyb, 1e-6, 1 - 1e-6)
    return yyb, nnb, audit


# ---------------------------------------------------------------------------
# Formal tests / ROI frontier helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, baseline, arm=None):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    fam = f"{fold}|{cell}|{model}|VS_{baseline}"
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{arm}|{metric}",
            "family": fam, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "arm": arm, "metric": metric, "n": int(ev["n"]),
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
    st["hit_rate"] = float(np.mean(df["y"].to_numpy(float))) if "y" in df else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": st.get("p_le0_cons"), "mean_cost": st.get("mean_cost"),
        "hit_rate": st.get("hit_rate"),
    })
    return st


def eval_cell(y, p_mod, baselines, gid, date, seed=0):
    out = {}
    for btag, pb in baselines.items():
        ev = F550.boot_two_metrics(
            np.asarray(y, float), np.asarray(p_mod, float), np.asarray(pb, float),
            np.asarray(gid).astype(str), np.asarray(date).astype(str), seed=seed, B=B_BOOT)
        out[btag] = ev
        seed += 37
    return out


def roi_frontier(df, product_ask, outcome, p_model, arm, cuts, B=1000, seed=0, canonical=RFQ_CUT):
    """Point ROI/CI along cut grid + break-even cut with bootstrap CI."""
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    codes_g, Cg = F550._cluster_codes(gid)
    codes_d, Cd = F550._cluster_codes(date)
    rng_g = np.random.default_rng(seed + 17)
    idx_g = rng_g.integers(0, Cg, size=(B, Cg))
    rng_d = np.random.default_rng(seed + 29)
    idx_d = rng_d.integers(0, Cd, size=(B, Cd))
    G = len(cuts)
    step = cuts[1] - cuts[0] if G > 1 else 1.0
    profits = np.zeros((G, n))
    costs = np.zeros((G, n))
    point_roi = np.full(G, np.nan)
    point_n = np.zeros(G, int)
    ci_gid_roi = np.full((G, 2), np.nan)
    ci_date_roi = np.full((G, 2), np.nan)
    p_le0 = np.full(G, np.nan)
    draw_roi_g = np.full((G, B), np.nan)
    for gi, c in enumerate(cuts):
        combo = np.clip(product_ask * c, 0.01, 0.98)
        cost = combo + taker_fee(combo)
        prof = outcome - cost
        if arm.startswith("RFQ_MODEL_EDGE"):
            sel = p_model > cost
        else:
            sel = np.ones(n, bool)
        point_n[gi] = int(sel.sum())
        if point_n[gi] < MIN_ROI_N:
            continue
        profits[gi] = np.where(sel, prof, 0.0)
        costs[gi] = np.where(sel, cost, 0.0)
        sc = costs[gi].sum()
        point_roi[gi] = profits[gi].sum() / sc if sc > 0 else np.nan
        # cluster sums and bootstrap
        sp_g = np.bincount(codes_g, weights=profits[gi], minlength=Cg)
        sc_g = np.bincount(codes_g, weights=costs[gi], minlength=Cg)
        rg = sp_g[idx_g].sum(1) / np.maximum(sc_g[idx_g].sum(1), 1e-12)
        draw_roi_g[gi] = rg
        ci_gid_roi[gi] = F550._ci95(rg)
        sp_d = np.bincount(codes_d, weights=profits[gi], minlength=Cd)
        sc_d = np.bincount(codes_d, weights=costs[gi], minlength=Cd)
        rd = sp_d[idx_d].sum(1) / np.maximum(sc_d[idx_d].sum(1), 1e-12)
        ci_date_roi[gi] = F550._ci95(rd)
        p_le0[gi] = float((np.sum(rg <= 0.0) + 1.0) / (B + 1.0))
    # break-even cut (linear interpolation along cuts where sign changes)
    def _be(rets):
        # rets shape G or (G,B); return first zero crossing
        if rets.ndim == 1:
            r = rets
            valid = np.isfinite(r)
            if valid.sum() < 2:
                return None
            idxs = np.where(valid)[0]
            for a, b in zip(idxs[:-1], idxs[1:]):
                if (r[a] > 0) != (r[b] > 0) and np.isfinite(r[a]) and np.isfinite(r[b]) and r[a] != r[b]:
                    return float(cuts[a] + (0.0 - r[a]) * (cuts[b] - cuts[a]) / (r[b] - r[a]))
            return None
        out = np.full(rets.shape[1], np.nan)
        for j in range(rets.shape[1]):
            r = rets[:, j]
            valid = np.isfinite(r)
            idxs = np.where(valid)[0]
            for a, b in zip(idxs[:-1], idxs[1:]):
                if (r[a] > 0) != (r[b] > 0) and r[a] != r[b]:
                    out[j] = cuts[a] + (0.0 - r[a]) * (cuts[b] - cuts[a]) / (r[b] - r[a])
                    break
        return out
    be_point = _be(point_roi)
    be_draws = _be(draw_roi_g)
    be_ci = None
    if be_draws is not None:
        finite = be_draws[np.isfinite(be_draws)]
        if len(finite) >= 20:
            be_ci = [float(np.percentile(finite, 2.5)), float(np.percentile(finite, 97.5))]
    cat_idx = int(np.argmin(np.abs(cuts - canonical)))
    frontier = []
    for gi, c in enumerate(cuts):
        frontier.append({
            "cut": float(c), "n": int(point_n[gi]), "roi": None if not np.isfinite(point_roi[gi]) else float(point_roi[gi]),
            "ci_gid": [None if not np.isfinite(ci_gid_roi[gi, 0]) else float(ci_gid_roi[gi, 0]),
                       None if not np.isfinite(ci_gid_roi[gi, 1]) else float(ci_gid_roi[gi, 1])],
            "ci_date": [None if not np.isfinite(ci_date_roi[gi, 0]) else float(ci_date_roi[gi, 0]),
                        None if not np.isfinite(ci_date_roi[gi, 1]) else float(ci_date_roi[gi, 1])],
            "p_le0": None if not np.isfinite(p_le0[gi]) else float(p_le0[gi]),
        })
    return {
        "n": int(n), "arm": arm, "canonical_cut": float(canonical),
        "canonical": frontier[cat_idx],
        "break_even_cut": None if be_point is None else float(be_point),
        "break_even_ci_gid": be_ci,
        "frontier": frontier,
    }


def frozen_eval_own(df, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind = None
    try:
        if df is None or p_model is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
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
        variant = "FBQ668_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ668_STRUCT_DECOMP", "--status", "discard",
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
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                         if k in bj}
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
    return fsum, blind


def shadow_maker_diagnostic():
    """Diagnostic-only maker fill-conditional simulation on fbq404 work shadow cache."""
    try:
        MS = load_mod("maker_fill_simulator", MAKER_SIM)
        sh_all = MS.standardize_shadow_cache(str(SHADOW_SIM))
        raw_rows = int(len(sh_all))
        sh = sh_all.copy()
        for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
            sh[c] = pd.to_numeric(sh[c], errors="coerce")
        sh["side_l"] = sh["side"].astype(str).str.lower()
        sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])) &
                (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
                (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
        dates = sorted(sh["slate_date"].dropna().unique().tolist())
        out = {"shadow_cache_rows": raw_rows, "shadow_nba_rows": int(len(sh)),
               "shadow_dates": dates, "n_dates": int(len(dates)),
               "n_games": int(sh["gid"].nunique()) if len(sh) else 0}
        if len(sh) < 5:
            out["insufficient"] = True
            return out
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid_plus_1c", "L_1c", "fill_1c")]:
            st = MS.cell_stats(sh, lim, fill, B=1000, seed=SEED + 8800, rate=MAKER, include_date=True)
            if st is None:
                continue
            pt = st["point"]
            out[tag] = {
                "n": int(pt.get("n")), "n_fill": int(pt.get("n_fill")),
                "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                "adverse_vs_all": pt.get("adverse_vs_all"),
                "adverse_vs_unfilled": pt.get("adverse_vs_unfilled"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "ci_gid_roi": st.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date_roi": st.get("ci_date", {}).get("roi_fill_ceil"),
                "ci_gid_adverse": st.get("ci_gid", {}).get("adverse_vs_all"),
                "p_le0_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
            }
        out["note"] = ("maker_fill_simulator.py fill-conditional diagnostic on fbq404_work/shadow_sim.parquet; "
                       "shadow coverage <15 ET dates -> diagnostic only; no maker ROI/EDGE claim")
        log(f"shadow maker diagnostic rows={len(sh):,} dates={len(dates)}")
        return out
    except Exception as e:
        log(f"shadow maker diagnostic error: {e}")
        return {"error": str(e)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {
        "study": STUDY,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "Discrete structural possession-budget decomposition PMF+copula on NBA "
                     "same_pts_ast_oo and same_pts_reb_oo: team-scoring Poisson/NB budget x "
                     "usage-share thinning plus team-assist budget x assist-share thinning "
                     "(PTS+AST) or FGA-miss/rebound budget x rebound-share x minutes hazard "
                     "(PTS+REB), calibrated to closing market marginals, vs independent and "
                     "Gaussian-copula baselines on chronological walk-forward OOS.",
        "config": {
            "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_cut": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "families": FAMILIES, "copula_kinds": KINDS, "baselines": BASELINES,
            "m_grid": M_GRID, "frontier_cuts": [float(x) for x in FRONTIER_CUTS],
            "model": "Gamma-Poisson (NB2/ZINB) team-budget frailties calibrated by bisection to the "
                     "closing market tail at each leg's line; latent copula on budget frailties "
                     "selected per family on training Brier; discrete thinning shares constrained to (0,1).",
        },
    }

    # ------------------------- data -------------------------
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    nf = build_ext_features(pg_all, tg_all)
    hist, hist_audit = F587.load_nba_hist_legs(nf)
    f3_legs, f3_cov = F587.load_nba_f3_legs(nf, pg_raw)
    entries, entry_cov = load_f3_entries(pg_raw, nf)
    hist_pairs = attach_pair_features(build_hist_pairs(hist), nf)
    f3_main = attach_pair_features(augment_f3_main(build_f3_main_pairs(f3_legs), entries), nf)
    f3_alt = attach_pair_features(build_alt_pairs(entries), nf)
    for name, df in [("hist_pairs", hist_pairs), ("f3_main", f3_main), ("f3_alt", f3_alt)]:
        n0 = len(df)
        df = df.dropna(subset=["A_p_pts", "A_p_ast", "A_p_reb"]).reset_index(drop=True)
        if name == "hist_pairs":
            hist_pairs = df
        elif name == "f3_main":
            f3_main = df
        else:
            f3_alt = df
        log(f"{name} rows={len(df):,} (dropped_missing_prior={n0-len(df)})")
    for d in (hist_pairs, f3_main, f3_alt):
        d["gid"] = d["gid"].astype(str)
        d["date"] = d["date"].astype(str)
        d["season"] = d["season"].astype(str)
    f3_main["y_nn"] = (1.0 - f3_main["yA"]) * (1.0 - f3_main["yB"])
    f3_alt["y_nn"] = (1.0 - f3_alt["yA"]) * (1.0 - f3_alt["yB"])

    pair_cov = {
        "f3_main_pairs": int(len(f3_main)), "f3_main_dates": int(f3_main["date"].nunique()),
        "f3_main_games": int(f3_main["gid"].nunique()),
        "f3_main_date_min": str(f3_main["date"].min()), "f3_main_date_max": str(f3_main["date"].max()),
        "f3_main_by_family": {str(k): int(v) for k, v in f3_main["family"].value_counts().items()},
        "f3_alt_pairs": int(len(f3_alt)), "f3_alt_dates": int(f3_alt["date"].nunique()),
        "f3_alt_games": int(f3_alt["gid"].nunique()),
        "f3_alt_by_family": {str(k): int(v) for k, v in f3_alt["family"].value_counts().items()},
        "hist_pairs": int(len(hist_pairs)), "hist_pair_seasons": {str(k): int(v) for k, v in hist_pairs["season"].value_counts().items()},
    }
    results["coverage"] = {**{k: v for k, v in f3_cov.items() if k != "results_counts"},
                           "entry_cov": entry_cov, "pair_cov": pair_cov}
    results["coverage_gate"] = bool(
        f3_cov.get("full_f3_coverage_gate", False) and entry_cov["entry_dates"] >= 15
        and pair_cov["f3_main_dates"] >= 15 and f3_cov.get("settled_valid_ticker_sides_dec", 0) >= 23000)
    results["historical_audit"] = {"nba": hist_audit}

    # ------------------------- walk-forward folds -------------------------
    formal = []
    fold_out = {}
    disp_summary = {}
    exact_diag = {}
    pred_rows = []
    fold_specs = [
        ("F1", ["2023-24"], "2024-25", "hist"),
        ("F2", ["2023-24", "2024-25"], "2025-26", "hist"),
        ("F3", ["2023-24", "2024-25", "2025-26"], "f3", "f3"),
    ]
    hl = hist[["gid", "pid", "market", "season"]].drop_duplicates().copy()
    hl["gid"] = hl["gid"].astype(str); hl["pid"] = hl["pid"].astype(str)
    la = hl.merge(nf[["gid", "pid", "season", "pts", "ast", "reb", "p_pts", "p_ast", "p_reb"]],
                  on=["gid", "pid", "season"], how="left")

    # CHANGED placeholder below handled in loop
    for fold, train_seasons, test_name, test_type in fold_specs:
        tr = la[la["season"].isin(train_seasons)]
        disp = {}
        for st, (xc, mc) in STAT_MAP.items():
            sel = tr[tr["market"] == st]
            r, pi0 = estimate_disp(sel[xc].values, sel[mc].values)
            disp[st] = {"r": r, "pi0": pi0, "n": int(sel[xc].notna().sum())}
        taus = family_taus(nf, train_seasons)
        vd = structural_variance_decomp(nf, train_seasons)
        params = {"disp": disp, "tau": taus}
        disp_summary[fold] = {**disp, "tau": taus, "variance_decomp": vd}
        log(f"{fold} disp={ {k: (round(v['r'],2), round(v['pi0'],4)) for k,v in disp.items()} } "
            f"tau={ {k: round(v,3) for k,v in taus.items()} }")

        train_pairs = hist_pairs[hist_pairs["season"].isin(train_seasons)].reset_index(drop=True)
        test_pairs = (f3_main.copy() if test_type == "f3"
                      else hist_pairs[hist_pairs["season"] == test_name].reset_index(drop=True))
        test_pairs["season"] = test_pairs["season"].astype(str)
        test_pairs["date"] = test_pairs["date"].astype(str)

        sel_kind = {}
        fam_fold = {}
        exact_diag[fold] = {}
        for fam in FAMILIES:
            tr_sub = train_pairs[train_pairs["family"] == fam].reset_index(drop=True)
            te_sub = test_pairs[test_pairs["family"] == fam].reset_index(drop=True)
            te_mask = (test_pairs["family"].astype(str) == fam).to_numpy()
            if len(te_sub) < MIN_CELL_N:
                continue
            # training selection of copula kind on train Brier (YY+NN)
            train_briers = {}
            best = None
            for k in KINDS:
                tr_yy, tr_nn, _ = predict_structural(tr_sub, params, kind=k)
                y_yy = tr_sub["y"].to_numpy(float)
                y_nn = (1.0 - tr_sub["yA"].to_numpy(float)) * (1.0 - tr_sub["yB"].to_numpy(float))
                b = 0.5 * np.mean((tr_yy - y_yy) ** 2) + 0.5 * np.mean((tr_nn - y_nn) ** 2)
                train_briers[k] = float(b)
                if best is None or b < best[0]:
                    best = (b, k)
            sel_kind[fam] = best[1] if best else "gauss"
            # test predictions for all kinds
            te_preds = {}
            audits = {}
            for k in KINDS:
                yy_k, nn_k, aud_k = predict_structural(te_sub, params, kind=k)
                te_preds[k] = {"yy": yy_k, "nn": nn_k}
                audits[k] = aud_k
            selected = te_preds[sel_kind[fam]]
            p_yy = np.clip(selected["yy"], 1e-6, 1 - 1e-6)
            p_nn = np.clip(selected["nn"], 1e-6, 1 - 1e-6)
            # full test frame predictions for later ROI / frozen eval
            full_yy = np.zeros(len(test_pairs))
            full_nn = np.zeros(len(test_pairs))
            full_yy[te_mask] = p_yy
            full_nn[te_mask] = p_nn
            if not te_mask.all():
                # other family is handled in its iteration; store in dict below
                pass
            fam_fold[fam] = {"p_yy_te": p_yy, "p_nn_te": p_nn, "te_mask": te_mask,
                             "sel_kind": sel_kind[fam], "train_briers": train_briers,
                             "audits": audits, "te_sub": te_sub}
            exact_diag[fold][fam] = {
                "selected_kind": sel_kind[fam],
                "train_brier_by_kind": train_briers,
                "selected_audit": audits[sel_kind[fam]],
            }

        # evaluate test cells for both families and assemble predictions
        all_test_selected_yy = np.zeros(len(test_pairs))
        all_test_selected_nn = np.zeros(len(test_pairs))
        fold_cells = {}
        for fam in FAMILIES:
            if fam not in fam_fold:
                continue
            info = fam_fold[fam]
            sub = info["te_sub"]
            p_yy = info["p_yy_te"]; p_nn = info["p_nn_te"]
            all_test_selected_yy[info["te_mask"]] = p_yy
            all_test_selected_nn[info["te_mask"]] = p_nn
            gid = sub["gid"].astype(str).to_numpy()
            date = sub["date"].astype(str).to_numpy()
            pA = sub["pA_mkt"].to_numpy(float); pB = sub["pB_mkt"].to_numpy(float)
            y = sub["y"].to_numpy(float)
            y_nn = (1.0 - sub["yA"].to_numpy(float)) * (1.0 - sub["yB"].to_numpy(float))
            tau = taus.get(fam, 0.0)
            indep_yy = np.clip(pA * pB, 1e-6, 1 - 1e-6)
            indep_nn = np.clip((1.0 - pA) * (1.0 - pB), 1e-6, 1 - 1e-6)
            gauss_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gauss", cop_param(tau, "gauss")), 1e-6, 1 - 1e-6)
            gauss_nn = np.clip(1.0 - pA - pB + gauss_yy, 1e-6, 1 - 1e-6)
            gumb_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gumbel", cop_param(tau, "gumbel")), 1e-6, 1 - 1e-6)
            gumb_nn = np.clip(1.0 - pA - pB + gumb_yy, 1e-6, 1 - 1e-6)
            bases_yy = {"INDEP": indep_yy, "GAUSS_COPULA": gauss_yy, "GUMBEL_COPULA": gumb_yy}
            bases_nn = {"INDEP": indep_nn, "GAUSS_COPULA": gauss_nn, "GUMBEL_COPULA": gumb_nn}
            fam_cell = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
                "selected_copula": sel_kind.get(fam),
                "train_brier_by_kind": info["train_briers"],
                "arms": {}, "copula_variants": {}, "calibration_audit": info["audits"][sel_kind[fam]],
            }
            cell_id = f"{'NBA_F3_PAIR' if test_type == 'f3' else 'NBA_HIST_PAIR'}|{fam}"
            for arm_lab, y_true, p_mod, bases in [("YY", y, p_yy, bases_yy), ("NN", y_nn, p_nn, bases_nn)]:
                evs = eval_cell(y_true, p_mod, bases, gid, date,
                                seed=SEED + 1000 + len(fold_out) * 100 + (0 if arm_lab == "YY" else 50) + (0 if fam == FAMILIES[0] else 7))
                fam_cell["arms"][arm_lab] = {
                    "hit_rate": float(np.mean(y_true)), "mean_model": float(np.mean(p_mod)),
                    "baselines": evs,
                }
                for btag, ev in evs.items():
                    add_prob_formal(formal, ev, fold, cell_id, "STRUCT_SELECTED", btag, arm=arm_lab)
                pred_rows.append(pd.DataFrame({
                    "fold": fold, "family": fam, "arm": arm_lab,
                    "gid": gid, "date": date, "p_model": p_mod,
                    "p_indep": bases["INDEP"], "outcome": y_true.astype(int),
                }))
            fold_cells[fam] = fam_cell

        # descriptive copula variant metrics on test (recompute per family/kind)
        for fam in FAMILIES:
            if fam not in fam_fold:
                continue
            info = fam_fold[fam]
            sub = info["te_sub"]
            y = sub["y"].to_numpy(float)
            y_nn = (1.0 - sub["yA"].to_numpy(float)) * (1.0 - sub["yB"].to_numpy(float))
            for k in KINDS:
                yy_k, nn_k, _ = predict_structural(sub, params, kind=k)
                pk_yy = np.clip(yy_k, 1e-6, 1 - 1e-6)
                pk_nn = np.clip(nn_k, 1e-6, 1 - 1e-6)
                fold_cells[fam]["copula_variants"][k] = {
                    "YY": {"brier": float(np.mean((pk_yy - y) ** 2)),
                           "logloss": float(np.mean(-(y * np.log(pk_yy) + (1 - y) * np.log(1 - pk_yy)))),
                           "mean_p": float(np.mean(pk_yy))},
                    "NN": {"brier": float(np.mean((pk_nn - y_nn) ** 2)),
                           "logloss": float(np.mean(-(y_nn * np.log(pk_nn) + (1 - y_nn) * np.log(1 - pk_nn)))),
                           "mean_p": float(np.mean(pk_nn))},
                }

        fold_out[fold] = {
            "train_seasons": train_seasons, "test": test_name, "test_type": test_type,
            "train_n": int(len(train_pairs)), "test_n": int(len(test_pairs)),
            "selected_copulas": sel_kind, "cells": fold_cells,
        }

        # ---------------- F3 ROI + alt + frontier ----------------
        if test_type == "f3":
            f3_eval = test_pairs.copy()
            f3_eval["p_sel_yy"] = np.clip(all_test_selected_yy, 1e-6, 1 - 1e-6)
            f3_eval["p_sel_nn"] = np.clip(all_test_selected_nn, 1e-6, 1 - 1e-6)
            f3_eval["combo_ask_yy"] = np.clip(f3_eval["askA"] * f3_eval["askB"] * RFQ_CUT, 0.01, 0.98)
            f3_eval["cost_yy"] = f3_eval["combo_ask_yy"] + taker_fee(f3_eval["combo_ask_yy"].to_numpy(float))
            f3_eval["profit_yy"] = f3_eval["y"] - f3_eval["cost_yy"]
            f3_eval["combo_ask_nn"] = np.clip(f3_eval["no_askA"] * f3_eval["no_askB"] * RFQ_CUT, 0.01, 0.98)
            f3_eval["cost_nn"] = f3_eval["combo_ask_nn"] + taker_fee(f3_eval["combo_ask_nn"].to_numpy(float))
            f3_eval["profit_nn"] = f3_eval["y_nn"] - f3_eval["cost_nn"]
            roi_out = {}
            frontier_out = {}
            for fam in FAMILIES + ["ALL"]:
                sub_all = f3_eval.copy() if fam == "ALL" else f3_eval[f3_eval["family"] == fam].copy()
                sub_all = sub_all.reset_index(drop=True)
                if len(sub_all) < MIN_ROI_N:
                    roi_out[fam] = {"n": int(len(sub_all)), "insufficient": True}
                    continue
                cellid = f"NBA_F3_ROI|{fam}"
                st_alls = {}
                for arm, prof_col, cost_col in [("RFQ_ALL_YY", "profit_yy", "cost_yy"),
                                                ("RFQ_ALL_NN", "profit_nn", "cost_nn")]:
                    st = add_roi_formal(formal, "F3", cellid, "STRUCT_SELECTED", arm,
                                        sub_all, sub_all[prof_col].to_numpy(float),
                                        sub_all[cost_col].to_numpy(float),
                                        seed=SEED + 6100 + (0 if arm.endswith("YY") else 50), family="F3_ROI")
                    st_alls[arm] = st
                for arm, pcol, cost_col, prof_col in [
                    ("RFQ_MODEL_EDGE_YY", "p_sel_yy", "cost_yy", "profit_yy"),
                    ("RFQ_MODEL_EDGE_NN", "p_sel_nn", "cost_nn", "profit_nn")]:
                    e = sub_all[pcol] > sub_all[cost_col]
                    if int(e.sum()) >= MIN_ROI_N:
                        se = sub_all[e].reset_index(drop=True)
                        st = add_roi_formal(formal, "F3", cellid, "STRUCT_SELECTED", arm,
                                            se, se[prof_col].to_numpy(float), se[cost_col].to_numpy(float),
                                            seed=SEED + 6200 + (0 if arm.endswith("YY") else 50), family="F3_ROI")
                    else:
                        st = {"n": int(e.sum()), "insufficient": True}
                    st_alls[arm] = st
                roi_out[fam] = {
                    "n": int(len(sub_all)), "n_games": int(sub_all["gid"].nunique()),
                    "n_dates": int(sub_all["date"].nunique()),
                    "date_min": str(sub_all["date"].min()), "date_max": str(sub_all["date"].max()),
                    "realized_joint_hit_yy": float(sub_all["y"].mean()),
                    "realized_joint_hit_nn": float(sub_all["y_nn"].mean()),
                    "mean_combo_ask_yy": float(sub_all["combo_ask_yy"].mean()),
                    "mean_cost_yy": float(sub_all["cost_yy"].mean()),
                    "mean_combo_ask_nn": float(sub_all["combo_ask_nn"].mean()),
                    "mean_cost_nn": float(sub_all["cost_nn"].mean()),
                    "mean_mid_joint": float(sub_all["p_B1"].mean()),
                    "mean_p_sel_yy": float(sub_all["p_sel_yy"].mean()),
                    "mean_p_sel_nn": float(sub_all["p_sel_nn"].mean()),
                    **{arm: st_alls[arm] for arm in st_alls},
                }
                # break-even cut frontier for main families + ALL, all four arms
                frontier_out[fam] = {}
                for arm, prod_col, ycol, pcol in [
                    ("RFQ_ALL_YY", "askA", "y", None),
                    ("RFQ_MODEL_EDGE_YY", "askA", "y", "p_sel_yy"),
                    ("RFQ_ALL_NN", "no_askA", "y_nn", None),
                    ("RFQ_MODEL_EDGE_NN", "no_askA", "y_nn", "p_sel_nn"),
                ]:
                    if arm.endswith("YY"):
                        product = sub_all["askA"].to_numpy(float) * sub_all["askB"].to_numpy(float)
                    else:
                        product = sub_all["no_askA"].to_numpy(float) * sub_all["no_askB"].to_numpy(float)
                    pmod = sub_all[pcol].to_numpy(float) if pcol else None
                    fr = roi_frontier(sub_all, product, sub_all[ycol].to_numpy(float), pmod,
                                      arm, FRONTIER_CUTS, B=1000,
                                      seed=SEED + 9000 + (0 if fam == "ALL" else 11) + (0 if arm.endswith("YY") else 100))
                    frontier_out[fam][arm] = fr
            fold_out["F3"]["roi"] = roi_out
            fold_out["F3"]["roi_frontier"] = frontier_out

            # ---- alt ladder F3 ----
            alt_out = {}
            if len(f3_alt):
                alt_pairs = f3_alt.copy().reset_index(drop=True)
                alt_preds = {}
                for k in KINDS:
                    alt_preds[k] = {}
                p_alt_yy = np.zeros(len(alt_pairs)); p_alt_nn = np.zeros(len(alt_pairs))
                alt_sel = sel_kind
                for k in KINDS:
                    yy_k, nn_k, _ = predict_structural(alt_pairs, params, kind=k)
                    alt_preds[k]["yy"] = yy_k; alt_preds[k]["nn"] = nn_k
                fam_arr = alt_pairs["family"].astype(str).to_numpy()
                for fam in FAMILIES:
                    m = fam_arr == fam
                    if m.sum() == 0:
                        continue
                    kk = alt_sel.get(fam, "gauss")
                    p_alt_yy[m] = alt_preds[kk]["yy"][m]
                    p_alt_nn[m] = alt_preds[kk]["nn"][m]
                alt_pairs["p_sel_yy"] = np.clip(p_alt_yy, 1e-6, 1 - 1e-6)
                alt_pairs["p_sel_nn"] = np.clip(p_alt_nn, 1e-6, 1 - 1e-6)
                alt_pairs["combo_ask_yy"] = np.clip(alt_pairs["askA"] * alt_pairs["askB"] * RFQ_CUT, 0.01, 0.98)
                alt_pairs["cost_yy"] = alt_pairs["combo_ask_yy"] + taker_fee(alt_pairs["combo_ask_yy"].to_numpy(float))
                alt_pairs["profit_yy"] = alt_pairs["y"] - alt_pairs["cost_yy"]
                alt_pairs["combo_ask_nn"] = np.clip(alt_pairs["no_askA"] * alt_pairs["no_askB"] * RFQ_CUT, 0.01, 0.98)
                alt_pairs["cost_nn"] = alt_pairs["combo_ask_nn"] + taker_fee(alt_pairs["combo_ask_nn"].to_numpy(float))
                alt_pairs["profit_nn"] = alt_pairs["y_nn"] - alt_pairs["cost_nn"]
                alt_out["coverage"] = {
                    "n": int(len(alt_pairs)), "dates": int(alt_pairs["date"].nunique()),
                    "games": int(alt_pairs["gid"].nunique()),
                    "by_family": {str(k): int(v) for k, v in alt_pairs["family"].value_counts().items()},
                }
                alt_out["cells"] = {}
                for fam in FAMILIES + ["ALL"]:
                    sub = alt_pairs.copy() if fam == "ALL" else alt_pairs[alt_pairs["family"] == fam].copy()
                    sub = sub.reset_index(drop=True)
                    if len(sub) < MIN_CELL_N:
                        alt_out["cells"][fam] = {"n": int(len(sub)), "insufficient": True}
                        continue
                    gid = sub["gid"].astype(str).to_numpy(); date = sub["date"].astype(str).to_numpy()
                    cell = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                            "n_dates": int(sub["date"].nunique()),
                            "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
                            "arms": {}, "roi": {}}
                    pA = sub["pA_mkt"].to_numpy(float); pB = sub["pB_mkt"].to_numpy(float)
                    for arm_lab in ("YY", "NN"):
                        if arm_lab == "YY":
                            y = sub["y"].to_numpy(float); p = np.clip(sub["p_sel_yy"], 1e-6, 1 - 1e-6)
                            indep = np.clip(pA * pB, 1e-6, 1 - 1e-6)
                        else:
                            y = sub["y_nn"].to_numpy(float); p = np.clip(sub["p_sel_nn"], 1e-6, 1 - 1e-6)
                            indep = np.clip((1 - pA) * (1 - pB), 1e-6, 1 - 1e-6)
                        # expected tau per family; use pooled tau for ALL approximate
                        fam_tau = taus.get(fam, taus.get("same_pts_reb_oo", 0.0))
                        gauss_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gauss", cop_param(fam_tau, "gauss")), 1e-6, 1 - 1e-6)
                        gauss_nn = np.clip(1.0 - pA - pB + gauss_yy, 1e-6, 1 - 1e-6)
                        gumb_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gumbel", cop_param(fam_tau, "gumbel")), 1e-6, 1 - 1e-6)
                        gumb_nn = np.clip(1.0 - pA - pB + gumb_yy, 1e-6, 1 - 1e-6)
                        bases = {"INDEP": indep,
                                 "GAUSS_COPULA": gauss_yy if arm_lab == "YY" else gauss_nn,
                                 "GUMBEL_COPULA": gumb_yy if arm_lab == "YY" else gumb_nn}
                        evs = eval_cell(y, p, bases, gid, date,
                                        seed=SEED + 7500 + (0 if arm_lab == "YY" else 300) + (0 if fam == "ALL" else 13))
                        cell["arms"][arm_lab] = {"hit_rate": float(y.mean()), "mean_model": float(p.mean()),
                                                 "mean_market": float(indep.mean()), "baselines": evs}
                        for btag, ev in evs.items():
                            add_prob_formal(formal, ev, "F3", f"NBA_F3_ALT|{fam}", "STRUCT_SELECTED", btag, arm=arm_lab)
                    for arm, ycol, prof, cost in [
                        ("RFQ_ALL_YY", "y", sub["profit_yy"].to_numpy(float), sub["cost_yy"].to_numpy(float)),
                        ("RFQ_ALL_NN", "y_nn", sub["profit_nn"].to_numpy(float), sub["cost_nn"].to_numpy(float)),
                    ]:
                        st = add_roi_formal(formal, "F3", f"NBA_F3_ALT_ROI|{fam}", "STRUCT_SELECTED", arm,
                                            sub, prof, cost, seed=SEED + 8100 + (0 if arm.endswith("YY") else 50),
                                            family="F3_ROI")
                        cell["roi"][arm] = st
                    for arm, pcol, costcol, profcol in [
                        ("RFQ_MODEL_EDGE_YY", "p_sel_yy", "cost_yy", "profit_yy"),
                        ("RFQ_MODEL_EDGE_NN", "p_sel_nn", "cost_nn", "profit_nn"),
                    ]:
                        e = sub[pcol] > sub[costcol]
                        if int(e.sum()) >= MIN_ROI_N:
                            se = sub[e].reset_index(drop=True)
                            st = add_roi_formal(formal, "F3", f"NBA_F3_ALT_ROI|{fam}", "STRUCT_SELECTED", arm,
                                                se, se[profcol].to_numpy(float), se[costcol].to_numpy(float),
                                                seed=SEED + 8300 + (0 if arm.endswith("YY") else 50), family="F3_ROI")
                        else:
                            st = {"n": int(e.sum()), "insufficient": True}
                        cell["roi"][arm] = st
                    alt_out["cells"][fam] = cell
                fold_out["F3"]["alt_ladder"] = alt_out
                # store alt selected predictions in memory for potential future use
                f3_alt_out = alt_pairs

            # ---- primary F3 frozen eval ----
        log(f"{fold} evaluated: test_n={len(test_pairs):,}, selected={sel_kind}")

    # fix: assign fold_out["f3_alt_selected"] not needed; continue
    # ---- F3 primary frozen eval ----
    # Recompute selected F3 predictions cleanly for primary panel (already in all_test_selected only in F3 loop)
    # We rebuild from fold_out? Simpler: recompute using F3 params stored in disp_summary / use cached test data.
    # Reconstruct F3 selected predictions by re-running only F3 selected model on f3_main (cheap).
    f3_params = {"disp": {k: v for k, v in disp_summary["F3"].items() if k in STAT_MAP},
                 "tau": disp_summary["F3"]["tau"]}
    sel_f3 = fold_out["F3"]["selected_copulas"]
    f3_p_yy = np.zeros(len(f3_main)); f3_p_nn = np.zeros(len(f3_main))
    fam_arr = f3_main["family"].astype(str).to_numpy()
    for fam in FAMILIES:
        m = fam_arr == fam
        if m.sum() == 0:
            continue
        sub = f3_main.loc[m].reset_index(drop=True)
        yy_k, nn_k, _ = predict_structural(sub, f3_params, kind=sel_f3.get(fam, "gauss"))
        f3_p_yy[m] = yy_k; f3_p_nn[m] = nn_k
    f3_main["p_sel_yy"] = np.clip(f3_p_yy, 1e-6, 1 - 1e-6)
    f3_main["p_sel_nn"] = np.clip(f3_p_nn, 1e-6, 1 - 1e-6)
    f3_main["combo_ask"] = np.clip(f3_main["askA"] * f3_main["askB"] * RFQ_CUT, 0.01, 0.98)

    prim_cand = []
    for fam in FAMILIES:
        rr = fold_out["F3"]["roi"].get(fam, {})
        if not isinstance(rr, dict) or rr.get("insufficient"):
            continue
        st0 = rr.get("RFQ_ALL_YY", {})
        roi0 = st0.get("roi") if isinstance(st0, dict) else None
        cg0 = st0.get("ci_gid") if isinstance(st0, dict) else None
        cd0 = st0.get("ci_date") if isinstance(st0, dict) else None
        qual = (roi0 is not None and roi0 > 0 and cg0 and cg0[0] is not None and cg0[0] > 0 and
                cd0 and cd0[0] is not None and cd0[0] > 0 and int(rr.get("n_dates", 0)) >= 15)
        prim_cand.append((bool(qual), float(roi0) if roi0 is not None else -9.0, rr.get("n", 0), fam))
    primary_df, primary_p, primary_label, primary_sel, primary_roi = None, None, None, None, None
    if prim_cand:
        prim_cand.sort(reverse=True)
        q0, r0, n0, fam0 = prim_cand[0]
        subp = f3_main[f3_main["family"] == fam0].reset_index(drop=True)
        primary_df = subp.copy()
        primary_p = np.clip(subp["p_sel_yy"].to_numpy(float), 1e-6, 1 - 1e-6)
        primary_label = f"F3_REAL_ASK_PAIR:{fam0}"
        primary_sel = "positive_rfq_roi_ci15d" if q0 else "largest_family_fallback"
        primary_roi = r0
    fe, blind = frozen_eval_own(primary_df, primary_p, primary_label) if primary_df is not None else ({"error": "no_panel"}, None)
    results["primary_f3_panel"] = {
        "label": primary_label, "n": int(len(primary_df)) if primary_df is not None else 0,
        "selection": primary_sel, "rfq_all_roi": primary_roi,
        "structure": "2-leg F3 Dec-2026 real Kalshi ask combo cost (askA*askB*1.0854 + exact ceil taker fee); "
                     "p_market column = combo_ask pre-fee so frozen_evaluator applies exact ceil taker fees.",
    }
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    # ------------------------- multiplicity -------------------------
    pvals = [r.get("p_raw") if (r.get("p_raw") is not None and np.isfinite(r.get("p_raw"))) else 1.0
             for r in formal]
    q_bh = F550.bh_adjust(pvals)
    q_holm = F550.holm_adjust(pvals)
    for i, r in enumerate(formal):
        r["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        r["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        if r["metric"] in ("d_brier", "d_ll"):
            ci_ok = (cg[0] is not None and cg[1] is not None and cd[0] is not None and cd[1] is not None
                     and r["delta"] < 0 and cg[1] < 0 and cd[1] < 0)
        else:
            ci_ok = (cg[0] is not None and cg[1] is not None and cd[0] is not None and cd[1] is not None
                     and r["delta"] > 0 and cg[0] > 0 and cd[0] > 0)
        r["ci_pass"] = bool(ci_ok)
        r["pass_bh"] = bool(ci_ok and r["q_bh"] is not None and r["q_bh"] <= 0.05)
        r["pass_holm"] = bool(ci_ok and r["q_holm"] is not None and r["q_holm"] <= 0.05)
    results["dispersion_tau"] = disp_summary
    results["exact_decomposition_audit"] = exact_diag
    results["folds"] = fold_out
    results["formal_tests"] = formal
    results["n_formal_tests"] = len(formal)
    results["multiplicity"] = {
        "bh_le_005": int(sum(1 for r in formal if r["q_bh"] is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r["q_holm"] is not None and r["q_holm"] <= 0.05)),
        "bh_ci_pass": int(sum(1 for r in formal if r["pass_bh"])),
        "holm_ci_pass": int(sum(1 for r in formal if r["pass_holm"])),
    }

    # ------------------------- gates / verdict -------------------------
    def both_metric_fams(fold, baseline, cell_prefix, model="STRUCT_SELECTED"):
        out = {}
        for r in formal:
            if (r["fold"] == fold and r["model"] == model and r.get("baseline") == baseline and
                    r["metric"] in ("d_brier", "d_ll") and r["pass_bh"] and
                    r["cell"].startswith(cell_prefix)):
                fam = r["cell"].split("|")[-1]
                out.setdefault(fam, set()).add((r.get("arm"), r["metric"]))
        # require both metrics for the same arm (YY or NN)
        res = {}
        for fam, pairs in out.items():
            arms = {}
            for arm, met in pairs:
                arms.setdefault(arm, set()).add(met)
            if any(ms == {"d_brier", "d_ll"} for ms in arms.values()):
                res[fam] = True
        return sorted(res)

    f1_indep = both_metric_fams("F1", "INDEP", "NBA_HIST_PAIR|")
    f2_indep = both_metric_fams("F2", "INDEP", "NBA_HIST_PAIR|")
    f3_indep = both_metric_fams("F3", "INDEP", "NBA_F3_PAIR|")
    f1_gauss = both_metric_fams("F1", "GAUSS_COPULA", "NBA_HIST_PAIR|")
    f2_gauss = both_metric_fams("F2", "GAUSS_COPULA", "NBA_HIST_PAIR|")
    f3_gauss = both_metric_fams("F3", "GAUSS_COPULA", "NBA_F3_PAIR|")
    f1_gumb = both_metric_fams("F1", "GUMBEL_COPULA", "NBA_HIST_PAIR|")
    f2_gumb = both_metric_fams("F2", "GUMBEL_COPULA", "NBA_HIST_PAIR|")
    f3_gumb = both_metric_fams("F3", "GUMBEL_COPULA", "NBA_F3_PAIR|")
    f3_alt_indep = both_metric_fams("F3", "INDEP", "NBA_F3_ALT|")
    f3_alt_gauss = both_metric_fams("F3", "GAUSS_COPULA", "NBA_F3_ALT|")

    f3_roi_yy = set(); f3_roi_nn = set(); f3_roi_yy_edge = set(); f3_roi_nn_edge = set()
    for r in formal:
        if r["fold"] == "F3" and r["metric"] == "roi" and r["pass_bh"] and r.get("n_dates", 0) >= 15:
            if r["cell"].startswith("NBA_F3_ROI|"):
                fam = r["cell"].split("|")[-1]
                if fam != "ALL":
                    if r["arm"] == "RFQ_ALL_YY":
                        f3_roi_yy.add(fam)
                    if r["arm"] == "RFQ_ALL_NN":
                        f3_roi_nn.add(fam)
                    if r["arm"] == "RFQ_MODEL_EDGE_YY":
                        f3_roi_yy_edge.add(fam)
                    if r["arm"] == "RFQ_MODEL_EDGE_NN":
                        f3_roi_nn_edge.add(fam)
    matched_indep = sorted(set(f1_indep) & set(f2_indep) & set(f3_indep))
    matched_gauss = sorted(set(f1_gauss) & set(f2_gauss) & set(f3_gauss))
    matched_gumb = sorted(set(f1_gumb) & set(f2_gumb) & set(f3_gumb))
    matched_prob = sorted(set(matched_indep) & set(matched_gauss))
    matched_edge_yy = sorted(set(matched_prob) & set(f3_roi_yy))
    matched_edge_nn = sorted(set(matched_prob) & set(f3_roi_nn))
    DEPLOYABLE_FIX = bool(results["coverage_gate"] and len(matched_prob) > 0)
    EDGE = bool(DEPLOYABLE_FIX and (len(matched_edge_yy) > 0 or len(matched_edge_nn) > 0))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    results["gates"] = {
        "coverage_gate": results["coverage_gate"],
        "F1_pass_INDEP_both": sorted(f1_indep), "F2_pass_INDEP_both": sorted(f2_indep),
        "F3_pass_INDEP_both": sorted(f3_indep),
        "F1_pass_GAUSS_both": sorted(f1_gauss), "F2_pass_GAUSS_both": sorted(f2_gauss),
        "F3_pass_GAUSS_both": sorted(f3_gauss),
        "F1_pass_GUMBEL_both": sorted(f1_gumb), "F2_pass_GUMBEL_both": sorted(f2_gumb),
        "F3_pass_GUMBEL_both": sorted(f3_gumb),
        "F3_ALT_pass_INDEP_both": sorted(f3_alt_indep), "F3_ALT_pass_GAUSS_both": sorted(f3_alt_gauss),
        "F3_ROI_RFQ_ALL_YY_pass": sorted(f3_roi_yy), "F3_ROI_RFQ_ALL_NN_pass": sorted(f3_roi_nn),
        "F3_ROI_MODEL_EDGE_YY_pass": sorted(f3_roi_yy_edge),
        "F3_ROI_MODEL_EDGE_NN_pass": sorted(f3_roi_nn_edge),
        "matched_indep_all_folds": matched_indep,
        "matched_gauss_all_folds": matched_gauss,
        "matched_prob_indep_and_gauss": matched_prob,
        "matched_edge_families_YY": matched_edge_yy, "matched_edge_families_NN": matched_edge_nn,
    }
    results["EDGE"] = EDGE
    results["DEPLOYABLE_FIX"] = DEPLOYABLE_FIX
    results["verdict"] = verdict

    # ------------------------- shadow maker diagnostic -------------------------
    results["shadow_maker"] = shadow_maker_diagnostic()

    # ------------------------- save JSON -------------------------
    results = safe_json(results)
    json.dump(results, open(JSON_OUT, "w"), indent=1)
    log(f"JSON written: {JSON_OUT.name} ({JSON_OUT.stat().st_size/1024:.1f} KB)")

    # ------------------------- write Markdown -------------------------
    A = []
    A.append(f"# FBQ-668: FBQ-623 Extension — Discrete Structural Decomposition PMF+Copula on NBA `same_pts_ast_oo` & `same_pts_reb_oo`")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"formal tests={results['n_formal_tests']}, "
             f"BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, "
             f"CI+BH pass={results['multiplicity']['bh_ci_pass']}; "
             f"B={B_BOOT} game/ET-date clustered bootstrap.")
    A.append("")
    A.append("## Hypothesis & Method")
    A.append("- **Structural decomposition tested:** for `same_pts_ast_oo`, discrete team scoring budget "
             "`T ~ Poisson/NB2(mu_T * H_T)` with player points from binomial thinning `PTS | T ~ Binomial(T, s_i)` "
             "where `s_i` is the market-calibrated usage allocation share, paired with team assist budget "
             "`A ~ Poisson/NB2(mu_A * H_A)` and player assists from assist-share thinning "
             "`AST | A ~ Binomial(A, a_i)`. For `same_pts_reb_oo`, the same points budget is paired with "
             "an FGA-miss/rebound Poisson/NB budget `R ~ Poisson/NB2(mu_R * H_R)` (team prior rebounds blended with "
             "opponent missed-FGA rate and pace) and rebound-share thinning `REB | R ~ Binomial(R, r_i * h_min)` "
             "with a minutes-hazard factor `h_min` from prior minutes and minutes volatility.")
    A.append("- **Marginal calibration:** each leg's Gamma-Poisson (NB2/ZINB) team-budget frailty marginal tail "
             "is calibrated by bisection on its structural share `s_i in (0,1)` to the closing market tail at the "
             "leg line (real-vig `consensus_main` historical; real Kalshi mid F3). This enforces the exact discrete "
             "constraints `PTS_i <= T`, `AST_i <= A`, `REB_i <= R` while matching market marginal tails exactly.")
    A.append("- **Dependence & copula:** Gamma-frailty latent budget variables are coupled by a copula "
             "(`gauss`, `t4`, `t8`, `gumbel`) with dependence parameter from training-season box-score residual "
             "Spearman `tau_family`; the copula kind is selected per family on training-season Brier (YY+NN). "
             "The joint tail integrates `P(Poisson(lambda_A) >= m) * P(Poisson(lambda_B) >= k)` over the copula grid.")
    A.append("- **Baselines:** `INDEP` = product of closing market marginals (`pA*pB`; F3 = Kalshi mid product); "
             "`GAUSS_COPULA` = Gaussian copula on the binary closing-market tails with training `tau_family`; "
             "`GUMBEL_COPULA` = Gumbel binary copula. Walk-forward folds: F1 train 2023-24 test 2024-25; "
             "F2 train 2023-24+2024-25 test 2025-26; F3 train 2023-24+2024-25+2025-26 test Dec-2026 F3.")
    A.append("- **F3 real asks:** Kalshi main + alt lines, spread<=0.05, nearest T-60m, ET slate_date from "
             "`game_start_utc` -> America/New_York, Nov 28-29 excluded, DNP excluded via raw 2026-27 boxes; "
             "real YES/NO asks, combo ask=`askA*askB*1.0854` + exact ceil taker fee; break-even cut frontier "
             "over cuts 1.00-1.12 with game-cluster bootstrap 95% CI.")
    A.append("")
    A.append("## Coverage & Dispersion")
    cov = results.get("coverage", {})
    pc = cov.get("pair_cov", {})
    A.append(f"- Dec-2026 global coverage: settled ET dates={cov.get('settled_et_dates_dec')}, "
             f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
             f"F3 main legs={cov.get('f3_legs')} over {cov.get('f3_legs_dates')} ET dates / "
             f"{cov.get('f3_legs_games')} games; entry rows matched={entry_cov['entries_matched']} "
             f"(main={entry_cov['main_entries']}, alt={entry_cov['alt_entries']}, entry dates={entry_cov['entry_dates']}); "
             f"F3 same-player pairs main={pc.get('f3_main_pairs')} over {pc.get('f3_main_dates')} ET dates / "
             f"{pc.get('f3_main_games')} games ({pc.get('f3_main_date_min')}..{pc.get('f3_main_date_max')}); "
             f"alt pairs={pc.get('f3_alt_pairs')} over {pc.get('f3_alt_dates')} dates; coverage gate={results['coverage_gate']}.")
    A.append(f"- Historical real-vig `consensus_main` YES legs featured={hist_audit.get('legs_featured')} "
             f"({hist_audit.get('games')} games, {hist_audit.get('dates')} dates); banned "
             f"`translated_main_fair` rows={hist_audit.get('nba_translated_main_fair_banned_rows')}; "
             f"consensus fair==ask rate={fmt(hist_audit.get('consensus_main_fair_eq_ask_rate'),6)}.")
    for fold in ("F1", "F2", "F3"):
        dd = disp_summary.get(fold, {})
        vd = dd.get("variance_decomp", {})
        A.append(f"- {fold} dispersion: r_pts={fmt(dd.get('pts',{}).get('r'),2)} (pi0={fmt(dd.get('pts',{}).get('pi0'),3)}), "
                 f"r_ast={fmt(dd.get('ast',{}).get('r'),2)}, r_reb={fmt(dd.get('reb',{}).get('r'),2)}; "
                 f"tau_tpm_non3=NA, tau_pts_ast={fmt(dd.get('tau',{}).get('same_pts_ast_oo'),3)}, "
                 f"tau_pts_reb={fmt(dd.get('tau',{}).get('same_pts_reb_oo'),3)}.")
        A.append(f"- {fold} structural variance: log team/share var pts={fmt(vd.get('pts',{}).get('var_team_log'))}/"
                 f"{fmt(vd.get('pts',{}).get('var_share_log'))}, ast={fmt(vd.get('ast',{}).get('var_team_log'))}/"
                 f"{fmt(vd.get('ast',{}).get('var_share_log'))}, reb={fmt(vd.get('reb',{}).get('var_team_log'))}/"
                 f"{fmt(vd.get('reb',{}).get('var_share_log'))}; rho_budget pts-ast={fmt(vd.get('rho_budget_pts_ast'),3)} "
                 f"pts-reb={fmt(vd.get('rho_budget_pts_reb'),3)}; rho_share pts-ast={fmt(vd.get('rho_share_pts_ast'),3)} "
                 f"pts-reb={fmt(vd.get('rho_share_pts_reb'),3)}; minutes corr pts/ast/reb="
                 f"{fmt(vd.get('corr_min_pts_share'),3)}/{fmt(vd.get('corr_min_ast_share'),3)}/{fmt(vd.get('corr_min_reb_share'),3)}.")
    for fold in ("F1", "F2", "F3"):
        for fam, aud in (exact_diag.get(fold, {}) or {}).items():
            sa = (aud.get("selected_audit") or [{}])[0]
            A.append(f"- {fold} {fam} calibration audit ({aud.get('selected_kind')}): "
                     f"max|tail-mkt| A/B={sa.get('max_abs_tailA_mkt')}/{sa.get('max_abs_tailB_mkt')}; "
                     f"analytic NB2 max|tail-mkt| A/B={fmt(sa.get('analytic_max_abs_tailA_mkt'),6)}/"
                     f"{fmt(sa.get('analytic_max_abs_tailB_mkt'),6)}; "
                     f"calibrated share med A/B={fmt(sa.get('shareA_med'),3)}/{fmt(sa.get('shareB_med'),3)} "
                     f"(prior med {fmt(sa.get('prior_shareA_med'),3)}/{fmt(sa.get('prior_shareB_med'),3)}).")
    A.append("")
    A.append("## OOS Joint Probability Results (selected structural copula; delta<0 = model better)")
    A.append("| Fold | Family | Arm | n | Dates | Sel | Model Brier | Market Brier | dBrier vs INDEP | CI_gid | CI_date | dBrier vs GAUSS | CI_gid | dBrier vs GUMBEL | LL model |")
    A.append("|---|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|---|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        cells = fold_out.get(fold, {}).get("cells", {})
        for fam in FAMILIES:
            c = cells.get(fam)
            if not isinstance(c, dict) or "arms" not in c:
                continue
            for arm_lab in ("YY", "NN"):
                a = c["arms"].get(arm_lab, {})
                ev_i = (a.get("baselines") or {}).get("INDEP", {})
                ev_g = (a.get("baselines") or {}).get("GAUSS_COPULA", {})
                ev_u = (a.get("baselines") or {}).get("GUMBEL_COPULA", {})
                if not ev_i:
                    continue
                A.append(f"| {fold} | {fam} | {arm_lab} | {ev_i.get('n')} | {c.get('n_dates')} | {c.get('selected_copula')} | "
                         f"{fmt(ev_i.get('brier_model'))} | {fmt(ev_i.get('brier_market'))} | {fmt(ev_i.get('d_brier'))} | "
                         f"{fmt_ci((ev_i.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt_ci((ev_i.get('ci_date') or {}).get('d_brier'))} | "
                         f"{fmt(ev_g.get('d_brier'))} | {fmt_ci((ev_g.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt(ev_u.get('d_brier'))} | {fmt(ev_i.get('logloss_model'))} |")
    A.append("")
    A.append("## F3 Structural Copula Variant Brier (main pairs, YY/NN)")
    A.append("| Family | Kind | YY Brier | YY LL | YY mean_p | NN Brier | NN LL | NN mean_p |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|")
    f3_cells = fold_out.get("F3", {}).get("cells", {})
    for fam in FAMILIES:
        cv = (f3_cells.get(fam) or {}).get("copula_variants", {})
        for k in KINDS:
            v = cv.get(k, {})
            yy, nn = v.get("YY", {}), v.get("NN", {})
            if not yy:
                continue
            A.append(f"| {fam} | {k} | {fmt(yy.get('brier'))} | {fmt(yy.get('logloss'))} | {fmt(yy.get('mean_p'))} | "
                     f"{fmt(nn.get('brier'))} | {fmt(nn.get('logloss'))} | {fmt(nn.get('mean_p'))} |")
    A.append("")
    A.append("## F3 Real-Ask RFQ ROI at canonical cut 1.0854 (main lines, exact ceil taker fee)")
    A.append("| Family | Arm | n | dates | ROI | CI_gid | CI_date | p_le0_cons | mean_cost | hit_rate |")
    A.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for fam in FAMILIES + ["ALL"]:
        rr = (fold_out.get("F3", {}).get("roi") or {}).get(fam)
        if not isinstance(rr, dict) or rr.get("insufficient"):
            continue
        for arm in ("RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY", "RFQ_ALL_NN", "RFQ_MODEL_EDGE_NN"):
            st = rr.get(arm)
            if not isinstance(st, dict) or st.get("insufficient"):
                continue
            A.append(f"| {fam} | {arm} | {st.get('n')} | {st.get('n_dates')} | {fmt(st.get('roi'))} | "
                     f"{fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} | "
                     f"{fmt(st.get('p_le0_cons'),5)} | {fmt(st.get('mean_cost'))} | {fmt(st.get('hit_rate'))} |")
    A.append("")
    A.append("## Break-Even Cut Frontier (main lines, game-cluster bootstrap 95% CI)")
    A.append("| Family | Arm | BE cut | BE CI_gid | ROI@1.00 | ROI@1.04 | ROI@1.06 | ROI@1.08 | ROI@1.0854 | ROI@1.10 | ROI@1.12 |")
    A.append("|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    fr_all = fold_out.get("F3", {}).get("roi_frontier", {})
    for fam in FAMILIES + ["ALL"]:
        for arm in ("RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY", "RFQ_ALL_NN", "RFQ_MODEL_EDGE_NN"):
            fr = (fr_all.get(fam) or {}).get(arm)
            if not isinstance(fr, dict) or fr.get("insufficient"):
                continue
            fmap = {round(x["cut"], 4): x for x in fr.get("frontier", [])}
            def _roi_at(c):
                x = fmap.get(round(c, 4))
                return fmt(x.get("roi")) if x else "-"
            A.append(f"| {fam} | {arm} | {fmt(fr.get('break_even_cut'))} | {fmt_ci(fr.get('break_even_ci_gid'))} | "
                     f"{_roi_at(1.00)} | {_roi_at(1.04)} | {_roi_at(1.06)} | {_roi_at(1.08)} | "
                     f"{fmt((fr.get('canonical') or {}).get('roi'))} | {_roi_at(1.10)} | {_roi_at(1.12)} |")
    A.append("- Full cut grid (1.00 to 1.12 step 0.005 plus 1.0854) per-row ROI/CI is in the study JSON under "
             "`folds.F3.roi_frontier`.")
    A.append("")
    A.append("## F3 Alt-Ladder Results (real asks, at least one alt line)")
    alt = fold_out.get("F3", {}).get("alt_ladder") or {}
    if alt:
        A.append(f"- Alt coverage: {alt.get('coverage')}")
        for fam, c in (alt.get("cells") or {}).items():
            if not isinstance(c, dict) or "arms" not in c:
                continue
            for arm_lab in ("YY", "NN"):
                bb = (c["arms"].get(arm_lab) or {}).get("baselines", {})
                ev_i = bb.get("INDEP", {})
                ev_g = bb.get("GAUSS_COPULA", {})
                A.append(f"- ALT {fam} {arm_lab}: n={ev_i.get('n')}, dates={c.get('n_dates')}, "
                         f"dBrier vs INDEP={fmt(ev_i.get('d_brier'))} CI_gid={fmt_ci((ev_i.get('ci_gid') or {}).get('d_brier'))}, "
                         f"vs GAUSS={fmt(ev_g.get('d_brier'))} CI_gid={fmt_ci((ev_g.get('ci_gid') or {}).get('d_brier'))}.")
            for arm, st in (c.get("roi") or {}).items():
                if isinstance(st, dict) and not st.get("insufficient"):
                    A.append(f"- ALT ROI {fam} {arm}: n={st.get('n')}, ROI={fmt(st.get('roi'))}, "
                             f"CI_gid={fmt_ci(st.get('ci_gid'))}, CI_date={fmt_ci(st.get('ci_date'))}, "
                             f"p_le0_cons={fmt(st.get('p_le0_cons'),5)}.")
    A.append("")
    A.append("## Gates, Frozen Evaluator / Blind Recompute & Shadow Maker Diagnostic")
    A.append(f"- Primary F3 panel: {results['primary_f3_panel'].get('label')} "
             f"n={results['primary_f3_panel'].get('n')} selection={results['primary_f3_panel'].get('selection')}; "
             f"frozen metrics: {results.get('frozen_evaluator', {}).get('metrics')}; "
             f"blind_recompute: {(results.get('blind_recompute') or {}).get('result')}.")
    A.append(f"- Gates: F1/F2/F3 pass vs INDEP both metrics: {sorted(f1_indep)} / {sorted(f2_indep)} / {sorted(f3_indep)}; "
             f"vs GAUSS_COPULA: {sorted(f1_gauss)} / {sorted(f2_gauss)} / {sorted(f3_gauss)}; "
             f"vs GUMBEL_COPULA: {sorted(f1_gumb)} / {sorted(f2_gumb)} / {sorted(f3_gumb)}; "
             f"alt vs INDEP/GAUSS: {sorted(f3_alt_indep)} / {sorted(f3_alt_gauss)}; "
             f"matched INDEP={matched_indep}, matched GAUSS={matched_gauss}, matched INDEP&GAUSS={matched_prob}; "
             f"matched EDGE YY={matched_edge_yy}, NN={matched_edge_nn}.")
    shc = results.get("shadow_maker", {})
    A.append(f"- Shadow maker diagnostic (CoS-064 Guardrail 3): maker_fill_simulator.py on "
             f"fbq404_work/shadow_sim.parquet; cache_rows={shc.get('shadow_cache_rows')}, "
             f"NBA_rows={shc.get('shadow_nba_rows')}, dates={shc.get('n_dates')} "
             f"({shc.get('shadow_dates')}); bid fill_rate={fmt((shc.get('bid') or {}).get('fill_rate'))}, "
             f"adverse_vs_all={fmt((shc.get('bid') or {}).get('adverse_vs_all'))}, "
             f"ROI_fill={fmt((shc.get('bid') or {}).get('roi_fill_ceil'))}; "
             f"bid+1c fill_rate={fmt((shc.get('bid_plus_1c') or {}).get('fill_rate'))}, "
             f"adverse_vs_all={fmt((shc.get('bid_plus_1c') or {}).get('adverse_vs_all'))}, "
             f"ROI_fill={fmt((shc.get('bid_plus_1c') or {}).get('roi_fill_ceil'))}. "
             f"Shadow coverage <15 ET dates -> diagnostic only; no maker-ROI/EDGE claim.")
    A.append(f"- Verdict rule: EDGE = DEPLOYABLE_FIX AND matched family (beats INDEP and GAUSSIAN-copula baselines "
             f"on BOTH Brier & log-loss in F1, F2 and F3 with gid+date clustered CI and BH q<=0.05) also has positive "
             f"post-fee F3 real-ask RFQ ROI (CI>0, 15+ ET dates); DEPLOYABLE FIX = coverage gate AND matched probability "
             f"family beating BOTH independent and Gaussian-copula baselines in all folds; else NO EDGE.")
    A.append("")
    A.append("## Guardrails & Artifacts")
    A.append("- Strictly read-only derived parquet/quote archive; zero SQLite writes; zero `translated_main_fair`/"
             "synthetic-ask ROI rows; real-vig `consensus_main` historical marginals and real Kalshi YES/NO asks only; "
             "ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; "
             "RFQ cut 1.0854 plus break-even cut frontier with game-cluster bootstrap 95% CI. No live wiring, API calls, "
             "secrets, bets, or git commit/push. Frozen-evaluator temp prediction dumps deleted; intermediate raw "
             "prediction dumps not retained.")
    A.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`.")
    open(MD_OUT, "w").write("\n".join(A) + "\n")
    log(f"Markdown written: {MD_OUT.name} ({MD_OUT.stat().st_size/1024:.1f} KB)")

    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"formal={results['n_formal_tests']} bh={results['multiplicity']['bh_le_005']} "
        f"holm={results['multiplicity']['holm_le_005']}")
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "n_formal_tests": results["n_formal_tests"],
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "coverage_gate": results["coverage_gate"],
        "matched_indep": matched_indep, "matched_gauss": matched_gauss, "matched_prob": matched_prob,
        "matched_edge_YY": matched_edge_yy, "matched_edge_NN": matched_edge_nn,
        "F3_ROI_pass_YY": sorted(f3_roi_yy), "F3_ROI_pass_NN": sorted(f3_roi_nn),
        "frozen_eval": results.get("frozen_evaluator", {}).get("metrics"),
        "blind_result": (results.get("blind_recompute") or {}).get("result") if isinstance(results.get("blind_recompute"), dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
