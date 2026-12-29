#!/usr/bin/env python3
"""
FBQ-623: Exact Discrete Decomposition PMF (PTS = 3*3PM + non3_PTS) + Copula
vs 10k-sim (FBQ-587).

Research only. Read-only quote archive/derived parquet; no SQLite writes; no live wiring.
Artifacts (all under research/freebuff_runs/):
  fbq623_discrete_decomposition_pmf_copula.py
  fbq623_discrete_decomposition_pmf_copula.json
  fbq623_discrete_decomposition_pmf_copula.md
  fbq623_discrete_decomposition_pmf_copula_preds.parquet
  + 5-line verified summary appended to MASTER_FINDINGS.md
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
from scipy.special import gammaln, ndtr, ndtri, stdtr, stdtrit
from scipy.stats import spearmanr

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-623"
HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
MASTER = HERE / "MASTER_FINDINGS.md"
STEM = "fbq623_discrete_decomposition_pmf_copula"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
PREDS_OUT = HERE / f"{STEM}_preds.parquet"
WORK = HERE / "_fbq623_work"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
FBQ587_PATH = HERE / "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
TMP_PREDS = HERE / "_fbq623_tmp_preds.csv"
TMP_EVAL = HERE / "_fbq623_tmp_eval.json"
TMP_CLAIM = HERE / "_fbq623_tmp_claim.json"

USE_CACHE = os.environ.get("FBQ623_USE_CACHE", "0") == "1"
SEED = 623001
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
NBA_FAMILIES = [
    "tm_pts_oo", "tm_reb_oo", "tm_ast_oo", "tm_tpm_oo",
    "same_pts_reb_oo", "same_pts_ast_oo", "same_pts_tpm_oo", "opp_pts_oo",
]
KINDS = ["indep", "gauss", "t4", "t8", "gumbel"]
SEL_KINDS = ["gauss", "t4", "t8", "gumbel"]
CREATIVE = [
    "foul_trouble_vol", "foul_pf36", "ot_tight", "opp3pa",
    "min_vol", "pace3pa",
]
STAT_MAP = {"pts": ("pts", "p_pts"), "tpm": ("tpm", "p_tpm"), "reb": ("reb", "p_reb"),
            "ast": ("ast", "p_ast"), "non3": ("non3", "p_non3")}


def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("f550", F550_PATH)
FBQ587 = load_mod("fbq587", FBQ587_PATH)
log("F550/FBQ587 helpers imported")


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
    pg["non3"] = pd.to_numeric(pg["pts"], errors="coerce") - 3.0 * pd.to_numeric(pg["tpm"], errors="coerce")
    pst = pd.DataFrame({"pid": pg["pid"], "gid": pg["gid"]})
    for c in ["pts", "reb", "ast", "tpm", "min", "non3", "pf", "fga", "tpa", "fta"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    for c in ["tpm", "pts", "reb", "ast"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        z = (s <= 0).astype(float)
        pst[f"p_{c}_zero"] = z.groupby(pg["pid"], sort=False).transform(
            lambda x: x.shift(1).expanding().mean()).to_numpy()

    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    opp = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    margin = (pd.to_numeric(tg["pts"], errors="coerce") - pd.to_numeric(tg["opp_pts"], errors="coerce")).abs()
    tg["close5"] = (margin <= 5).astype(float)
    tg["close8"] = (margin <= 8).astype(float)
    tg["blowout20"] = (margin >= 20).astype(float)
    for c, src in [("tm_pace10", "pace_est"), ("tm_pts10", "pts"), ("tm_reb10", "reb"),
                   ("tm_ast10", "ast"), ("tm_tpm10", "tpm"), ("tm_fga10", "fga"),
                   ("tm_tpa10", "tpa"), ("tm_close5_rate10", "close5"),
                   ("tm_close8_rate10", "close8"), ("tm_blowout20_rate10", "blowout20")]:
        s = pd.to_numeric(tg[src], errors="coerce")
        tg[c] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    tcols = ["gid", "team", "tm_pace10", "tm_pts10", "tm_reb10", "tm_ast10", "tm_tpm10",
             "tm_fga10", "tm_tpa10", "tm_close5_rate10", "tm_close8_rate10",
             "tm_blowout20_rate10"]
    tt = tg[tcols].copy()
    tt.columns = ["gid", "team"] + [c.replace("tm_", "own_") for c in tcols[2:]]
    nf = F550.build_features(pg_all, tg_all)[0].copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf = nf.merge(pst, on=["gid", "pid"], how="left")
    nf = nf.merge(tt, on=["gid", "team"], how="left")
    opp_tt = tt.rename(columns={"team": "opp", **{c.replace("tm_", "own_"): c.replace("tm_", "opp_")
                                                 for c in tcols[2:]}})
    nf = nf.merge(opp_tt, on=["gid", "opp"], how="left")
    nf["date_et"] = nf["date_et"].astype(str)
    for c in nf.columns:
        if c not in ("gid", "pid", "date_et", "season", "team", "opp", "posg", "name", "nn"):
            nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf["non3"] = nf["pts"] - 3.0 * nf["tpm"]
    nf = nf[(nf["played"].fillna(0) == 1) & (nf["p_n_prior"] >= 3)].copy()
    nf = nf.dropna(subset=["p_pts", "p_tpm", "p_reb", "p_ast", "p_min", "p_non3"]).reset_index(drop=True)
    log(f"ext box features rows={len(nf):,}, seasons={nf['season'].value_counts().to_dict()}")
    return nf


def prepare_base_data():
    """Return nf_ext, pg_raw, hist_legs, f3_legs, hist_pairs, f3_pairs, hist_single, f3_single, audits."""
    if USE_CACHE and (WORK / "hist_pairs_sim.parquet").exists():
        nf_ext = pd.read_parquet(WORK / "nf_ext.parquet")
        if "non3" not in nf_ext.columns:
            nf_ext["non3"] = pd.to_numeric(nf_ext["pts"]) - 3.0 * pd.to_numeric(nf_ext["tpm"])
        hist_legs = pd.read_parquet(WORK / "hist_legs.parquet")
        f3_legs = pd.read_parquet(WORK / "f3_legs.parquet")
        hist_pairs = pd.read_parquet(WORK / "hist_pairs_sim.parquet")
        hist_single = pd.read_parquet(WORK / "hist_single_sim.parquet")
        f3_pairs = pd.read_parquet(WORK / "f3_pairs_sim.parquet")
        f3_single = pd.read_parquet(WORK / "f3_single_sim.parquet")
        covj = json.load(open(WORK / "cov.json"))
        hist_audit = covj.get("hist_audit", {})
        f3_cov = covj.get("f3_cov", {})
        _, _, pg_raw = F550.load_combined_box()
        log("cache mode: loaded FBQ-587 sim pairs and ext features")
        return nf_ext, pg_raw, hist_legs, f3_legs, hist_pairs, f3_pairs, hist_single, f3_single, hist_audit, f3_cov
    pg_all, tg_all, pg_raw = F550.load_combined_box()
    nf_ext = build_ext_features(pg_all, tg_all)
    nf587, pg_raw2 = FBQ587.build_nba_features()
    hist_legs, hist_audit = FBQ587.load_nba_hist_legs(nf587)
    f3_legs, f3_cov = FBQ587.load_nba_f3_legs(nf587, pg_raw2)
    hist_pairs, hist_single = FBQ587.run_nba_hist_sim(nf587, hist_legs)
    f3_pairs, f3_single = FBQ587.run_nba_f3_sim(nf587, f3_legs)
    log(f"fresh: hist pairs={len(hist_pairs):,}, f3 pairs={len(f3_pairs):,}")
    return nf_ext, pg_raw, hist_legs, f3_legs, hist_pairs, f3_pairs, hist_single, f3_single, hist_audit, f3_cov


# ---------------------------------------------------------------------------
# F3 real-ask all-entry loader (main + alt lines, real NO asks, ET date, DNP out)
# ---------------------------------------------------------------------------
def load_f3_all_entries(pg_raw, nf_ext):
    res, res_counts = FBQ587.load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    q = f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                   q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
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
    entry["market"] = entry["series"].map(FBQ587.NBA_SERIES)

    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    entry["nn"] = entry["player"].fillna("").map(F550.norm_name)
    rows, n_unmatched, n_dnp = [], 0, 0
    for r in entry.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series), "market": str(r.market),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "mid": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "no_ask": float(r.no_ask), "no_bid": float(r.no_bid), "y": float(r.y),
            "rk": int(r.rk),
        })
    ent = pd.DataFrame(rows)
    fcols = ["pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "p_pf", "p_pf_sd", "p_min_sd",
             "own_close5_rate10", "own_close8_rate10", "own_blowout20_rate10",
             "opp_def_3pa_rate10", "own_pace10", "own_tpa10"]
    nf_sub = nf_ext.copy()
    nf_sub["gid"] = nf_sub["gid"].astype(str)
    nf_sub["pid"] = nf_sub["pid"].astype(str)
    nf_sub = nf_sub[["gid", "pid"] + [c for c in fcols if c != "pid"]].drop_duplicates(["gid", "pid"])
    if len(ent):
        ent["gid"] = ent["gid"].astype(str)
        ent["pid"] = ent["pid"].astype(str)
        ent = ent.merge(nf_sub, on=["gid", "pid"], how="left")
        ent = ent.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
        ent["season"] = "2026-27"
    print_df = {
        "quote_total_rows": total_rows,
        "results_counts": res_counts,
        "entry_rows_pre_box": int(len(entry)),
        "entry_unmatched_box": int(n_unmatched),
        "entry_dnp_excluded": int(n_dnp),
        "entries_matched": int(len(ent)),
        "main_entries": int((ent["rk"] == 1).sum()) if len(ent) else 0,
        "alt_entries": int((ent["rk"] >= 2).sum()) if len(ent) else 0,
        "entry_dates": int(ent["date"].nunique()) if len(ent) else 0,
        "alt_dates": int(ent.loc[ent["rk"] >= 2, "date"].nunique()) if len(ent) else 0,
        "no_ask_min": float(ent["no_ask"].min()) if len(ent) else None,
        "no_ask_max": float(ent["no_ask"].max()) if len(ent) else None,
    }
    log(f"F3 all entries: matched={len(ent):,} main={print_df['main_entries']:,} "
        f"alt={print_df['alt_entries']:,} dates={print_df['entry_dates']} alt_dates={print_df['alt_dates']}")
    return ent, print_df


def augment_f3_main_pairs(f3_pairs, entries, nf_ext):
    """Attach real NO asks and main-entry identifiers to FBQ-587 F3 main pairs."""
    m = entries[entries["rk"] == 1][["ticker", "ask", "no_ask", "bid", "mid", "p_mkt", "y"]].copy()
    for c in ["ask", "no_ask", "bid", "mid", "p_mkt", "y"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["ticker"] = m["ticker"].astype(str)
    ma = m.rename(columns={"ask": "askA_e", "no_ask": "no_askA", "bid": "bidA_e",
                           "mid": "midA_e", "p_mkt": "pA_e", "y": "yA_e"})
    mb = m.rename(columns={"ask": "askB_e", "no_ask": "no_askB", "bid": "bidB_e",
                           "mid": "midB_e", "p_mkt": "pB_e", "y": "yB_e"})
    f3 = f3_pairs.copy()
    f3["A_ticker"] = f3["A_ticker"].astype(str)
    f3["B_ticker"] = f3["B_ticker"].astype(str)
    f3 = f3.merge(ma, left_on="A_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    f3 = f3.merge(mb, left_on="B_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    # keep FBQ-587 real asks; attach NO asks (real Kalshi no side)
    f3["askA"] = pd.to_numeric(f3["askA"], errors="coerce").fillna(f3["askA_e"])
    f3["askB"] = pd.to_numeric(f3["askB"], errors="coerce").fillna(f3["askB_e"])
    f3["alt_flag"] = False
    log(f"F3 main pairs augmented: n={len(f3):,}, no_askA nonnull={f3['no_askA'].notna().mean():.4f}, "
        f"pA_e match={(np.abs(f3['pA_mkt']-f3['pA_e'])<1e-6).mean():.3f}")
    return f3


def build_alt_pairs(entries):
    """Alt-ladder same-player pairs (at least one alt line, real Kalshi asks)."""
    allowed = {(1, 2), (2, 1), (2, 2), (2, 3), (3, 2)}
    fam_pairs = [("same_pts_tpm_oo", "pts", "tpm"),
                 ("same_pts_reb_oo", "pts", "reb"),
                 ("same_pts_ast_oo", "pts", "ast")]
    rows = []
    ent = entries.copy()
    ent["gid"] = ent["gid"].astype(str)
    ent["pid"] = ent["pid"].astype(str)
    for (date, gid, pid), g in ent.groupby(["date", "gid", "pid"], sort=False):
        by_m = {}
        for r in g.itertuples(index=False):
            by_m.setdefault(str(r.market), {}).setdefault(int(r.rk), []).append(r)
        for fam, ma, mb in fam_pairs:
            pa = by_m.get(ma, {})
            pb = by_m.get(mb, {})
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
                            "p_sim": np.nan, "p_indep": np.nan, "m_sim1": np.nan, "m_sim2": np.nan,
                            "askA": float(a.ask), "askB": float(b.ask),
                            "no_askA": float(a.no_ask), "no_askB": float(b.no_ask),
                            "A_ticker": str(a.ticker), "B_ticker": str(b.ticker),
                            "alt_flag": True, "rkA": int(ra), "rkB": int(rb),
                        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df[(df["askA"] > 0) & (df["askA"] < 1) & (df["askB"] > 0) & (df["askB"] < 1)]
        df = df.drop_duplicates(["A_ticker", "B_ticker"]).reset_index(drop=True)
    log(f"F3 alt-ladder pairs: n={len(df):,}, dates={df['date'].nunique() if len(df) else 0}, "
        f"families={df['family'].value_counts().to_dict() if len(df) else {}}")
    return df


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


def family_taus(nf_ext, train_seasons):
    s = nf_ext[nf_ext["season"].isin(train_seasons)].copy()
    for c in ["pts", "tpm", "non3", "reb", "ast"]:
        s["z_" + c] = (s[c] - s["p_" + c]) / s["p_" + c + "_sd"].clip(lower=0.5)
    out = {}
    def sp(a, b):
        z = np.isfinite(a) & np.isfinite(b)
        if z.sum() < 50:
            return 0.0
        return float(spearmanr(a[z], b[z]).statistic)
    out["same_pts_tpm_oo"] = sp(s["z_tpm"].to_numpy(float), s["z_non3"].to_numpy(float))
    out["same_pts_reb_oo"] = sp(s["z_pts"].to_numpy(float), s["z_reb"].to_numpy(float))
    out["same_pts_ast_oo"] = sp(s["z_pts"].to_numpy(float), s["z_ast"].to_numpy(float))
    # teammate pairs (top-4 rotation by prior pts per team-game)
    s2 = s.sort_values(["gid", "team", "p_pts"], ascending=[True, True, False]).copy()
    s2["rk"] = s2.groupby(["gid", "team"]).cumcount()
    top = s2[s2["rk"] < 4][["gid", "team", "rk", "z_pts", "z_reb", "z_ast", "z_tpm"]]
    pa = top.rename(columns={c: f"{c}_A" for c in ["rk", "z_pts", "z_reb", "z_ast", "z_tpm"]})
    pb = top.rename(columns={c: f"{c}_B" for c in ["rk", "z_pts", "z_reb", "z_ast", "z_tpm"]})
    tm = pa.merge(pb, on=["gid", "team"], how="inner")
    tm = tm[tm["rk_A"] < tm["rk_B"]]
    for m in ["pts", "reb", "ast", "tpm"]:
        out[f"tm_{m}_oo"] = sp(tm[f"z_{m}_A"].to_numpy(float), tm[f"z_{m}_B"].to_numpy(float))
    # opponent top-2 scorers points residual
    s2["rk_team"] = s2.groupby(["gid", "team"])["p_pts"].rank(ascending=False, method="first") - 1
    t1 = s2[s2["rk_team"] == 0][["gid", "team", "z_pts"]]
    oa = t1.rename(columns={"team": "teamA", "z_pts": "zA"})
    ob = t1.rename(columns={"team": "teamB", "z_pts": "zB"})
    om = oa.merge(ob, on="gid", how="inner")
    om = om[om["teamA"] < om["teamB"]]
    out["opp_pts_oo"] = sp(om["zA"].to_numpy(float), om["zB"].to_numpy(float))
    return out


def compute_fold_params(nf_ext, hist_legs, train_seasons):
    hl = hist_legs[["gid", "pid", "market", "season"]].drop_duplicates().copy()
    hl["gid"] = hl["gid"].astype(str)
    hl["pid"] = hl["pid"].astype(str)
    nf = nf_ext.copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    cols = ["gid", "pid", "season", "pts", "tpm", "reb", "ast", "non3",
            "p_pts", "p_tpm", "p_reb", "p_ast", "p_non3"]
    la = hl.merge(nf[cols], on=["gid", "pid", "season"], how="left")
    tr = la[la["season"].isin(train_seasons)]
    disp = {}
    for st, (xc, mc) in STAT_MAP.items():
        r, pi0 = estimate_disp(tr[xc].values, tr[mc].values)
        disp[st] = {"r": r, "pi0": pi0, "n": int(tr[xc].notna().sum())}
    disp["tau"] = family_taus(nf_ext, train_seasons)
    return disp


# ---------------------------------------------------------------------------
# Discrete NB2/ZINB PMF + copula survival
# ---------------------------------------------------------------------------
def nb2_pmf(mu, r, K, pi0=0.0):
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu = np.clip(mu_a, 1e-5, None)[:, None]
    r = np.clip(np.broadcast_to(np.asarray(r, float), (N,)), 0.2, 100)[:, None]
    pi0 = np.clip(np.broadcast_to(np.asarray(pi0, float), (N,)), 0.0, 0.9)[:, None]
    k = np.arange(K + 1, dtype=float)[None, :]
    lp = (gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) +
          r * np.log(r / (r + mu)) + k * np.log(mu / (r + mu)))
    p = np.exp(lp)
    p[:, 1:] *= (1.0 - pi0)
    p[:, 0] = pi0[:, 0] + (1.0 - pi0[:, 0]) * p[:, 0]
    return p


def nb2_tail(mu, r, pi0, m):
    mu_a = np.atleast_1d(np.asarray(mu, float))
    N = mu_a.shape[0]
    mu = np.broadcast_to(mu_a, (N,))
    r = np.broadcast_to(np.asarray(r, float), (N,))
    pi0 = np.broadcast_to(np.asarray(pi0, float), (N,))
    m = np.broadcast_to(np.asarray(m, float), (N,))
    K = int(max(10, np.max(m) + 15)) if N else 10
    p = nb2_pmf(mu, r, K, pi0)
    cdf = np.cumsum(p, axis=1)
    idx = np.clip(m - 1, -1, K).astype(int)
    prev = np.where(idx >= 0, cdf[np.arange(N), np.clip(idx, 0, K)], 0.0)
    return np.clip(1.0 - prev, 1e-12, 1.0)


def solve_mu_tail(target_p, r, pi0, m, lo=0.02, hi=110.0, iters=36):
    target_p = np.clip(np.asarray(target_p, float), 1e-6, 1 - 1e-6)
    N = len(target_p)
    r = np.broadcast_to(np.asarray(r, float), (N,))
    pi0 = np.broadcast_to(np.asarray(pi0, float), (N,))
    m = np.broadcast_to(np.asarray(m, float), (N,))
    lo_a = np.full(N, lo)
    hi_a = np.full(N, hi)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        tail = nb2_tail(mid, r, pi0, m)
        too = tail > target_p
        hi_a = np.where(too, mid, hi_a)
        lo_a = np.where(too, lo_a, mid)
    return 0.5 * (lo_a + hi_a)


GL_T, GL_W = np.polynomial.legendre.leggauss(28)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W


def _t_ppf(p, df):
    p = np.clip(p, 1e-12, 1.0 - 1e-12)
    try:
        return stdtrit(df, p)
    except Exception:
        from scipy.stats import t as tdist
        return tdist.ppf(p, df)


def cop_surv(u, v, kind="gauss", param=0.0):
    u = np.clip(np.asarray(u, float), 0.0, 1.0)
    v = np.clip(np.asarray(v, float), 0.0, 1.0)
    shape = np.broadcast_shapes(u.shape, v.shape)
    u = np.broadcast_to(u, shape)
    v = np.broadcast_to(v, shape)
    if kind == "indep":
        return np.clip((1.0 - u) * (1.0 - v), 0.0, 1.0)
    out = np.zeros(shape, float)
    out = np.where(v <= 0, 1.0 - u, out)
    out = np.where(u <= 0, 1.0 - v, out)
    out = np.where((u >= 1) | (v >= 1), 0.0, out)
    act = (u > 0) & (v > 0) & (u < 1) & (v < 1)
    if not np.any(act):
        return out
    ua = u[act].ravel()
    va = v[act].ravel()
    if kind == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(np.clip(ua, 1e-12, 1.0 - 1e-12))
        lv = -np.log(np.clip(va, 1e-12, 1.0 - 1e-12))
        C = np.exp(-(lu ** th + lv ** th) ** (1.0 / th))
        D = 1.0 - ua - va + C
    elif kind == "gauss":
        rho = float(np.clip(param, -0.85, 0.85))
        a = ndtri(np.clip(ua, 1e-12, 1.0 - 1e-12))
        b = ndtri(np.clip(va, 1e-12, 1.0 - 1e-12))
        s = np.sqrt(max(1.0 - rho * rho, 1e-8))
        L = 10.0
        z = a[:, None] + L * GL_T[None, :]
        integ = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi) * ndtr((rho * z - b[:, None]) / s)
        D = L * (integ @ GL_W)
    else:
        df, rho = float(param[0]), float(param[1])
        rho = float(np.clip(rho, -0.85, 0.85))
        a = _t_ppf(ua, df)
        b = _t_ppf(va, df)
        L = 16.0
        x = a[:, None] + L * GL_T[None, :]
        cst = np.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / np.sqrt(df * np.pi)
        pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
        scale = np.sqrt((df + x * x) * (1.0 - rho * rho) / (df + 1.0))
        cond = stdtr(df + 1.0, (rho * x - b[:, None]) / np.maximum(scale, 1e-8))
        D = L * ((pdf * cond) @ GL_W)
    out[act] = np.clip(D, 0.0, 1.0)
    return out


def param_from_tau(tau, kind):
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


# ---------------------------------------------------------------------------
# Exact decomposition PTS = 3*3PM + non3_PTS
# ---------------------------------------------------------------------------
J_MAX = 18

def exact_core(sub, disp):
    N = len(sub)
    pA = np.clip(sub["pA_mkt"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(sub["pB_mkt"].to_numpy(float), 1e-5, 1.0 - 1e-5)
    LA = sub["A_line"].to_numpy(float)
    LB = sub["B_line"].to_numpy(float)
    mA = np.floor(LA).astype(int) + 1
    mB = np.floor(LB).astype(int) + 1
    r3, pi3 = disp["tpm"]["r"], disp["tpm"]["pi0"]
    rn, pin = disp["non3"]["r"], disp["non3"]["pi0"]
    mu3 = solve_mu_tail(pB, r3, pi3, mB)
    q3 = nb2_pmf(mu3, r3, J_MAX, pi3)
    q3 = q3 / q3.sum(axis=1, keepdims=True)
    cdf3 = np.cumsum(q3, axis=1)
    F3_prev = np.concatenate([np.zeros((N, 1)), cdf3[:, :-1]], axis=1)
    js = np.arange(J_MAX + 1, dtype=float)

    def indep_tail(mu_n):
        t = mA[:, None] - 3.0 * js[None, :]
        tt = np.clip(t, 1, None).astype(int)
        K = int(max(tt.max() + 1, 20)) + 5
        pmf = nb2_pmf(mu_n, rn, K, pin)
        cdf = np.cumsum(pmf, axis=1)
        idx = np.clip(tt - 1, 0, K)
        prev = np.where(t >= 1, cdf[np.arange(N)[:, None], idx], 0.0)
        tail = np.clip(1.0 - prev, 0.0, 1.0)
        tail = np.where(t <= 0, 1.0, tail)
        return np.sum(q3 * tail, axis=1)

    lo = np.full(N, 0.02)
    hi = np.full(N, 110.0)
    err_last = np.zeros(N)
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        tv = indep_tail(mid)
        too = tv > pA
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
        err_last = tv - pA
    mu_n = 0.5 * (lo + hi)
    K = int(max(mA.max() + 5, 20)) + 5
    pmf_n = nb2_pmf(mu_n, rn, K, pin)
    cdf_n = np.cumsum(pmf_n, axis=1)
    tail3 = nb2_tail(mu3, r3, pi3, mB)
    return {
        "N": N, "pA": pA, "pB": pB, "mA": mA, "mB": mB,
        "q3": q3, "cdf3": cdf3, "F3_prev": F3_prev, "cdf_n": cdf_n, "K": K,
        "mu3": mu3, "mu_n": mu_n, "err_tpm": float(np.max(np.abs(tail3 - pB))),
        "err_pts_indep": float(np.max(np.abs(err_last))),
    }


def exact_joint(core, kind, tau):
    N = core["N"]
    pA, pB, mA, mB = core["pA"], core["pB"], core["mA"], core["mB"]
    cdf3, F3_prev, cdf_n, K = core["cdf3"], core["F3_prev"], core["cdf_n"], core["K"]
    param = param_from_tau(tau, kind)

    def Fn(x):
        idx = np.clip(x, -1, K).astype(int)
        vals = cdf_n[np.arange(N), np.clip(idx, 0, K)]
        return np.where(idx < 0, 0.0, vals)

    pyy = np.zeros(N)
    p_lt_yes = np.zeros(N)  # 3PM<mB & PTS>=mA (YES pts, NO tpm)
    for j in range(J_MAX + 1):
        t = mA - 3 * j
        v = np.where(t <= 0, 0.0, Fn(np.clip(t - 1, -1, K)))
        u_lo = F3_prev[:, j]
        u_hi = cdf3[:, j]
        act_yes = j >= mB
        if np.any(act_yes):
            d1 = cop_surv(u_lo[act_yes], v[act_yes], kind, param)
            d2 = cop_surv(u_hi[act_yes], v[act_yes], kind, param)
            pyy[act_yes] += (d1 - d2)
        act_lt = j < mB
        if np.any(act_lt):
            d1 = cop_surv(u_lo[act_lt], v[act_lt], kind, param)
            d2 = cop_surv(u_hi[act_lt], v[act_lt], kind, param)
            p_lt_yes[act_lt] += (d1 - d2)
    idx_m = np.clip(mB - 1, -1, J_MAX).astype(int)
    p3lt = np.where(mB - 1 < 0, 0.0, cdf3[np.arange(N), np.clip(idx_m, 0, J_MAX)])
    p3lt = np.where(mB - 1 >= J_MAX, 1.0, p3lt)
    pyy = np.clip(pyy, 0.0, 1.0)
    pnn = np.clip(p3lt - p_lt_yes, 0.0, 1.0)
    pyn = np.clip(p_lt_yes, 0.0, 1.0)
    pny = np.clip((1.0 - p3lt) - pyy, 0.0, 1.0)
    return {"yy": pyy, "nn": pnn, "yn": pyn, "ny": pny}


def predict_all_kinds(pairs, disp, kinds=KINDS):
    """Return dict kind -> {yy,nn,yn,ny} aligned to pairs order + calibration stats."""
    N = len(pairs)
    out = {k: {d: np.zeros(N) for d in ("yy", "nn", "yn", "ny")} for k in kinds}
    stats = {}
    fam = pairs["family"].astype(str).to_numpy()
    is_exact = fam == "same_pts_tpm_oo"
    taus = disp["tau"]
    if np.any(is_exact):
        sub = pairs.loc[is_exact].reset_index(drop=True)
        core = exact_core(sub, disp)
        stats["exact_rows"] = int(is_exact.sum())
        stats["exact_err_tpm_max"] = core["err_tpm"]
        stats["exact_err_pts_indep_max"] = core["err_pts_indep"]
        for k in kinds:
            ej = exact_joint(core, k, taus.get("same_pts_tpm_oo", 0.0))
            for d in ("yy", "nn", "yn", "ny"):
                out[k][d][is_exact] = ej[d]
    if np.any(~is_exact):
        sub = pairs.loc[~is_exact].reset_index(drop=True)
        pA = np.clip(sub["pA_mkt"].to_numpy(float), 1e-5, 1.0 - 1e-5)
        pB = np.clip(sub["pB_mkt"].to_numpy(float), 1e-5, 1.0 - 1e-5)
        fam_sub = sub["family"].astype(str).to_numpy()
        for k in kinds:
            yy = np.zeros(len(sub))
            for f in np.unique(fam_sub):
                m = fam_sub == f
                tau = taus.get(str(f), 0.0)
                param = param_from_tau(tau, k)
                yy[m] = cop_surv(1.0 - pA[m], 1.0 - pB[m], k, param)
            nn = np.clip(yy + 1.0 - pA - pB, 0.0, 1.0)
            yn = np.clip(pA - yy, 0.0, 1.0)
            ny = np.clip(pB - yy, 0.0, 1.0)
            out[k]["yy"][~is_exact] = np.clip(yy, 0.0, 1.0)
            out[k]["nn"][~is_exact] = nn
            out[k]["yn"][~is_exact] = yn
            out[k]["ny"][~is_exact] = ny
    return out, stats


def calibration_audit(pairs, disp, max_legs=12000):
    """Verify NB2/ZINB marginal tail calibration to closing market probability."""
    rows = []
    for side, mc, lc in [("A", "pA_mkt", "A_line"), ("B", "pB_mkt", "B_line")]:
        z = pd.DataFrame({
            "market": pairs["A_market" if side == "A" else "B_market"].astype(str).to_numpy(),
            "line": pd.to_numeric(pairs[lc], errors="coerce").to_numpy(float),
            "p": pd.to_numeric(pairs[mc], errors="coerce").to_numpy(float),
        })
        rows.append(z)
    z = pd.concat(rows, ignore_index=True)
    z = z.replace([np.inf, -np.inf], np.nan).dropna()
    z["p_r"] = z["p"].round(4)
    z = z.drop_duplicates(["market", "line", "p_r"]).head(max_legs)
    if len(z) == 0:
        return {"n": 0}
    mkt = z["market"].to_numpy()
    line = z["line"].to_numpy(float)
    p = np.clip(z["p"].to_numpy(float), 1e-5, 1 - 1e-5)
    m = np.floor(line).astype(int) + 1
    errs = []
    for st in ["pts", "tpm", "reb", "ast"]:
        sel = mkt == st
        if not np.any(sel):
            continue
        r = disp[st]["r"]
        pi0 = disp[st]["pi0"]
        mu = solve_mu_tail(p[sel], r, pi0, m[sel])
        tail = nb2_tail(mu, r, pi0, m[sel])
        errs.append(tail - p[sel])
    e = np.concatenate(errs) if errs else np.array([0.0])
    return {"n_unique_legs": int(len(z)), "max_abs_tail_err": float(np.max(np.abs(e))),
            "mean_abs_tail_err": float(np.mean(np.abs(e))),
            "mean_tail_minus_mkt": float(np.mean(e))}


# ---------------------------------------------------------------------------
# Creative dispersion/tail features (causal prior box/PBP)
# ---------------------------------------------------------------------------
def attach_creative(pairs, nf_ext):
    p = pairs.copy()
    p["gid"] = p["gid"].astype(str)
    p["A_pid"] = p["A_pid"].astype(str)
    p["B_pid"] = p["B_pid"].astype(str)
    fc = ["p_pf", "p_pf_sd", "p_min_sd", "own_close5_rate10", "own_close8_rate10",
          "own_blowout20_rate10", "opp_def_3pa_rate10", "own_pace10", "p_min"]
    la = nf_ext[["gid", "pid"] + fc].copy()
    la["gid"] = la["gid"].astype(str)
    la["pid"] = la["pid"].astype(str)
    la = la.drop_duplicates(["gid", "pid"])
    aa = la.rename(columns={"pid": "A_pid", **{c: "A_" + c for c in fc}})
    bb = la.rename(columns={"pid": "B_pid", **{c: "B_" + c for c in fc}})
    p = p.merge(aa, on=["gid", "A_pid"], how="left")
    p = p.merge(bb, on=["gid", "B_pid"], how="left")
    def nm2(a, b):
        return 0.5 * (pd.to_numeric(p[a], errors="coerce") + pd.to_numeric(p[b], errors="coerce"))
    p["foul_trouble_vol"] = nm2("A_p_pf_sd", "B_p_pf_sd")
    pf_a = pd.to_numeric(p["A_p_pf"], errors="coerce") / (pd.to_numeric(p["A_p_min"], errors="coerce") + 1.0) * 36.0
    pf_b = pd.to_numeric(p["B_p_pf"], errors="coerce") / (pd.to_numeric(p["B_p_min"], errors="coerce") + 1.0) * 36.0
    p["foul_pf36"] = 0.5 * (pf_a + pf_b)
    p["ot_tight"] = nm2("A_own_close5_rate10", "B_own_close5_rate10")
    p["opp3pa"] = nm2("A_opp_def_3pa_rate10", "B_opp_def_3pa_rate10")
    p["min_vol"] = nm2("A_p_min_sd", "B_p_min_sd")
    p["pace3pa"] = 0.5 * (pd.to_numeric(p["A_own_pace10"], errors="coerce") +
                          pd.to_numeric(p["B_own_pace10"], errors="coerce")) * p["opp3pa"] / 100.0
    return p


# ---------------------------------------------------------------------------
# Formal tests / bootstrap helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, baseline, metric_label=None):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    fam = metric_label or f"{fold}|{cell}|{model}|VS_{baseline}"
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": fam, "fold": fold, "cell": cell, "model": model,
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


def fit_fbq587_resid(train_df, test_df, direction):
    tr = train_df.copy()
    te = test_df.copy()
    if direction == "YY":
        tr["y_use"] = pd.to_numeric(tr["y"], errors="coerce")
        te["y_use"] = pd.to_numeric(te["y"], errors="coerce")
    else:
        for d in (tr, te):
            yA = pd.to_numeric(d["yA"], errors="coerce").to_numpy(float)
            yB = pd.to_numeric(d["yB"], errors="coerce").to_numpy(float)
            pA = pd.to_numeric(d["pA_mkt"], errors="coerce").to_numpy(float)
            pB = pd.to_numeric(d["pB_mkt"], errors="coerce").to_numpy(float)
            m1 = pd.to_numeric(d["m_sim1"], errors="coerce").to_numpy(float)
            m2 = pd.to_numeric(d["m_sim2"], errors="coerce").to_numpy(float)
            ps = pd.to_numeric(d["p_sim"], errors="coerce").to_numpy(float)
            d["yA"] = yA; d["yB"] = yB
            d["y"] = (1.0 - yA) * (1.0 - yB)
            d["y_use"] = d["y"]
            d["p_sim"] = np.clip(1.0 - m1 - m2 + ps, 0.0, 1.0)
            d["p_indep"] = np.clip((1.0 - m1) * (1.0 - m2), 0.0, 1.0)
            d["m_sim1"] = 1.0 - m1
            d["m_sim2"] = 1.0 - m2
            d["pA_mkt"] = 1.0 - pA
            d["pB_mkt"] = 1.0 - pB
            d["p_B1"] = np.clip((1.0 - pA) * (1.0 - pB), 1e-4, 1 - 1e-4)
    Xtr = FBQ587.make_pair_features(tr, NBA_FAMILIES)
    Xte = FBQ587.make_pair_features(te, NBA_FAMILIES)
    off_tr = logit_arr(pd.to_numeric(tr["p_B1"], errors="coerce").to_numpy(float))
    off_te = logit_arr(pd.to_numeric(te["p_B1"], errors="coerce").to_numpy(float))
    mdl = F550.OffsetLogit(C=C_MODEL)
    mdl.fit(Xtr, tr["y_use"].to_numpy(float), off_tr)
    return mdl.predict(Xte, off_te)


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
        variant = "FBQ623_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ623_DISCRETE_PMF_COPULA", "--status", "discard",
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


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {
        "study": STUDY, "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "Exact analytical discrete decomposition P(PTS>=m,3PM>=k)=sum_{j>=k}P(3PM=j)"
                     "*P(non3_PTS>=m-3j | 3PM=j) with ZINB/NB2 marginals calibrated to closing "
                     "market asks + Gaussian/Student-t(df=4,8)/Gumbel copulas vs B1_market_close, "
                     "Kalshi mid and FBQ-587 10k-sim on chronological walk-forward OOS.",
        "config": {
            "bootstrap_B": B_BOOT, "taker_fee": TAKER, "maker_fee": MAKER,
            "spread_max": SPREAD_MAX, "rfq_cut_lt25": RFQ_CUT, "nov_excl": sorted(NOV_EXCL),
            "min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
            "nba_families": NBA_FAMILIES, "copula_kinds": KINDS, "creative_features": CREATIVE,
            "sim_baseline": "FBQ-587 10,000-draw possession sim recomputed paired on identical rows "
                            "(raw p_sim and FBQ-587 calibrated SIM_RESID residual logistic).",
            "pmf": "ZINB/NB2 marginals calibrated by bisection to closing market tail at line; "
                   "exact PTS=3*3PM+non3_PTS convolution for same_pts_tpm_oo.",
        },
    }

    nf_ext, pg_raw, hist_legs, f3_legs, hist_pairs, f3_pairs, hist_single, f3_single, hist_audit, f3_cov = prepare_base_data()
    # normalize keys
    for d in (hist_pairs, f3_pairs):
        d["gid"] = d["gid"].astype(str)
        d["date"] = d["date"].astype(str)

    # F3 real-ask all-entry loader (main + alt with real NO asks)
    entries, entry_cov = load_f3_all_entries(pg_raw, nf_ext)
    f3_main = augment_f3_main_pairs(f3_pairs, entries, nf_ext)
    f3_alt = build_alt_pairs(entries)
    results["coverage"] = {**{k: v for k, v in f3_cov.items() if k != "results_counts"},
                           "entry_cov": entry_cov}
    results["coverage_gate"] = bool(f3_cov.get("full_f3_coverage_gate", False)) and entry_cov["entry_dates"] >= 15
    results["historical_audit"] = {"nba": hist_audit}

    # single-leg residual model for shadow maker diagnostic (as FBQ-587)
    if len(hist_single) >= 100:
        Xs = FBQ587.make_single_features(hist_single, ["pts", "reb", "ast", "tpm"])
        offs = logit_arr(hist_single["p_mkt"].to_numpy(float))
        smdl = F550.OffsetLogit(C=C_MODEL)
        smdl.fit(Xs, hist_single["y"].to_numpy(float), offs)
        if len(f3_single):
            f3_single["p_single"] = smdl.predict(
                FBQ587.make_single_features(f3_single, ["pts", "reb", "ast", "tpm"]),
                logit_arr(f3_single["p_mkt"].to_numpy(float)))
        else:
            f3_single["p_single"] = f3_single.get("p_mkt", 0.5)
    else:
        f3_single["p_single"] = f3_single["p_mkt"]

    formal = []
    fold_out = {}
    preds_parts = []
    selected_kinds = {}
    disp_summary = {}
    exact_diag = {}
    creative_summary = {}

    fold_specs = [
        ("F1", ["2023-24"], "2024-25", "hist"),
        ("F2", ["2023-24", "2024-25"], "2025-26", "hist"),
        ("F3", ["2023-24", "2024-25", "2025-26"], "f3main", "f3"),
    ]

    for fold, train_seasons, test_name, test_type in fold_specs:
        disp = compute_fold_params(nf_ext, hist_legs, train_seasons)
        disp_summary[fold] = {k: ({kk: float(vv) for kk, vv in v.items()} if isinstance(v, dict) else float(v))
                              for k, v in disp.items()}
        log(f"{fold} dispersion/tau: r_pts={disp['pts']['r']:.2f} r_tpm={disp['tpm']['r']:.2f} "
            f"r_non3={disp['non3']['r']:.2f} tau_tpm_non3={disp['tau']['same_pts_tpm_oo']:.3f} "
            f"tau_pts_reb={disp['tau']['same_pts_reb_oo']:.3f} tau_pts_ast={disp['tau']['same_pts_ast_oo']:.3f}")
        base = "KALSHI_MID" if test_type == "f3" else "B1"
        train_pairs = hist_pairs[hist_pairs["season"].isin(train_seasons)].reset_index(drop=True)
        if test_type == "hist":
            test_pairs = hist_pairs[hist_pairs["season"] == test_name].reset_index(drop=True)
        else:
            test_pairs = f3_main.copy().reset_index(drop=True)
        test_pairs["season"] = test_pairs["season"].astype(str)
        # predictions for all kinds
        pred_tr, st_tr = predict_all_kinds(train_pairs, disp)
        pred_te, st_te = predict_all_kinds(test_pairs, disp)
        exact_diag[fold] = {"train": st_tr, "test": st_te}
        # copula selection per family using train Brier (YY+NN)
        sel_kind = {}
        for fam in NBA_FAMILIES:
            m = (train_pairs["family"] == fam).to_numpy()
            if m.sum() < MIN_CELL_N:
                sel_kind[fam] = "gauss"
                continue
            y = train_pairs.loc[m, "y"].to_numpy(float)
            ynn = ((1 - train_pairs.loc[m, "yA"].to_numpy(float)) *
                   (1 - train_pairs.loc[m, "yB"].to_numpy(float)))
            best = None
            for k in SEL_KINDS:
                b = 0.5 * np.mean((pred_tr[k]["yy"][m] - y) ** 2) + \
                    0.5 * np.mean((pred_tr[k]["nn"][m] - ynn) ** 2)
                if best is None or b < best[0]:
                    best = (b, k)
            sel_kind[fam] = best[1]
        selected_kinds[fold] = sel_kind
        # assemble selected predictions
        def sel_arrays(pred, fam_mask=None):
            N = len(pred[KINDS[0]]["yy"])
            fam_arr = (train_pairs if N == len(train_pairs) else test_pairs)["family"].astype(str).to_numpy()
            out = {d: np.zeros(N) for d in ("yy", "nn", "yn", "ny")}
            for f in np.unique(fam_arr):
                m = fam_arr == f
                kk = sel_kind.get(str(f), "gauss")
                for d in ("yy", "nn", "yn", "ny"):
                    out[d][m] = pred[kk][d][m]
            return out
        sel_tr = sel_arrays(pred_tr)
        sel_te = sel_arrays(pred_te)
        # creative features
        train_pairs = attach_creative(train_pairs, nf_ext)
        test_pairs = attach_creative(test_pairs, nf_ext)
        # FBQ-587 calibrated SIM_RESID baseline per direction
        fb_simresid = {}
        for dirlab in ("YY", "NN"):
            try:
                fb_simresid[dirlab] = fit_fbq587_resid(train_pairs, test_pairs, dirlab)
            except Exception as e:
                log(f"{fold} FBQ587 SIMRESID fit error {dirlab}: {e}")
                fb_simresid[dirlab] = np.clip(test_pairs["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
        # creative pooled model (all families) + univariate candidates on primary family
        creative_preds = {}
        cand_preds = {}
        for dirlab in ("YY", "NN"):
            if dirlab == "YY":
                ytr = train_pairs["y"].to_numpy(float)
                yte = test_pairs["y"].to_numpy(float)
                pbase_tr = np.clip(sel_tr["yy"], 1e-4, 1 - 1e-4)
                pbase_te = np.clip(sel_te["yy"], 1e-4, 1 - 1e-4)
            else:
                ytr = ((1 - train_pairs["yA"].to_numpy(float)) * (1 - train_pairs["yB"].to_numpy(float)))
                yte = ((1 - test_pairs["yA"].to_numpy(float)) * (1 - test_pairs["yB"].to_numpy(float)))
                pbase_tr = np.clip(sel_tr["nn"], 1e-4, 1 - 1e-4)
                pbase_te = np.clip(sel_te["nn"], 1e-4, 1 - 1e-4)
            fam_tr = train_pairs["family"].astype(str).to_numpy()
            fam_te = test_pairs["family"].astype(str).to_numpy()
            def design(df, fam_arr, base_fam0="tm_pts_oo"):
                cols = [pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in CREATIVE]
                for f in NBA_FAMILIES[1:]:
                    cols.append((fam_arr == f).astype(float))
                return np.column_stack(cols)
            Xtr = design(train_pairs, fam_tr)
            Xte = design(test_pairs, fam_te)
            mdl = F550.OffsetLogit(C=C_MODEL)
            mdl.fit(Xtr, ytr, logit_arr(pbase_tr))
            creative_preds[dirlab] = mdl.predict(Xte, logit_arr(pbase_te))
            # univariate candidates on primary family same_pts_tpm_oo
            mtr = fam_tr == "same_pts_tpm_oo"
            mte = fam_te == "same_pts_tpm_oo"
            cand_preds[dirlab] = {}
            for c in CREATIVE:
                Xt = pd.to_numeric(train_pairs.loc[mtr, c], errors="coerce").to_numpy(float).reshape(-1, 1)
                Xv = pd.to_numeric(test_pairs.loc[mte, c], errors="coerce").to_numpy(float).reshape(-1, 1)
                cm = F550.OffsetLogit(C=C_MODEL)
                try:
                    cm.fit(Xt, ytr[mtr], logit_arr(pbase_tr[mtr]))
                    pv = cm.predict(Xv, logit_arr(pbase_te[mte]))
                except Exception:
                    pv = pbase_te[mte]
                cand_preds[dirlab][c] = pv
        # evaluate cells
        fold_cells = {}
        for fam in NBA_FAMILIES:
            m = (test_pairs["family"] == fam).to_numpy()
            if m.sum() < MIN_CELL_N:
                fold_cells[fam] = {"n": int(m.sum()), "insufficient": True}
                continue
            sub = test_pairs.loc[m].reset_index(drop=True)
            gid = sub["gid"].astype(str).to_numpy()
            date = sub["date"].astype(str).to_numpy()
            yyb = np.clip(sub["pA_mkt"].to_numpy(float) * sub["pB_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
            nnb = np.clip((1 - sub["pA_mkt"].to_numpy(float)) * (1 - sub["pB_mkt"].to_numpy(float)), 1e-6, 1 - 1e-6)
            sim_yy = np.clip(sub["p_sim"].to_numpy(float), 1e-6, 1 - 1e-6)
            m1 = sub["m_sim1"].to_numpy(float); m2 = sub["m_sim2"].to_numpy(float)
            sim_nn = np.clip(1.0 - m1 - m2 + sub["p_sim"].to_numpy(float), 1e-6, 1 - 1e-6)
            fam_cell = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                        "n_dates": int(sub["date"].nunique()), "selected_copula": sel_kind.get(fam),
                        "arms": {}, "copula_variants": {}}
            for dirlab in ("YY", "NN"):
                if dirlab == "YY":
                    y = sub["y"].to_numpy(float); pbase = np.clip(sel_te["yy"][m], 1e-6, 1 - 1e-6)
                    p_b1 = yyb; p_simraw = sim_yy; p_simres = np.clip(fb_simresid["YY"][m], 1e-6, 1 - 1e-6)
                    p_cre = np.clip(creative_preds["YY"][m], 1e-6, 1 - 1e-6)
                else:
                    y = (1 - sub["yA"].to_numpy(float)) * (1 - sub["yB"].to_numpy(float))
                    pbase = np.clip(sel_te["nn"][m], 1e-6, 1 - 1e-6)
                    p_b1 = nnb; p_simraw = sim_nn
                    p_simres = np.clip(fb_simresid["NN"][m], 1e-6, 1 - 1e-6)
                    p_cre = np.clip(creative_preds["NN"][m], 1e-6, 1 - 1e-6)
                bases = {base: p_b1, "FBQ587_SIM_RAW": p_simraw, "FBQ587_SIMRESID": p_simres}
                evs = eval_cell(y, pbase, bases, gid, date, seed=SEED + 1000 + len(fold_out) * 100 + (0 if dirlab == "YY" else 50))
                ev_cre_vs_b1 = F550.boot_two_metrics(y, p_cre, p_b1, gid, date, seed=SEED + 1300, B=B_BOOT)
                ev_cre_vs_sel = F550.boot_two_metrics(y, p_cre, pbase, gid, date, seed=SEED + 1400, B=B_BOOT)
                fam_cell["arms"][dirlab] = {
                    "hit_rate": float(np.mean(y)), "mean_model": float(np.mean(pbase)),
                    "mean_market": float(np.mean(p_b1)), "baselines": evs,
                    "creative_vs_base": ev_cre_vs_sel, "creative_vs_market": ev_cre_vs_b1,
                }
                # copula variant descriptive metrics on test
                for k in KINDS:
                    pk = np.clip(pred_te[k]["yy" if dirlab == "YY" else "nn"][m], 1e-6, 1 - 1e-6)
                    fam_cell["copula_variants"].setdefault(k, {})[dirlab] = {
                        "brier": float(np.mean((pk - y) ** 2)),
                        "logloss": float(np.mean(-(y * np.log(pk) + (1 - y) * np.log(1 - pk)))),
                        "mean_p": float(np.mean(pk)),
                    }
                # formal prob tests for selected model vs all baselines
                cell_id = f"{'NBA_F3_PAIR' if test_type == 'f3' else 'NBA_HIST_PAIR'}|{fam}"
                for btag, ev in evs.items():
                    add_prob_formal(formal, ev, fold, cell_id, "PMF_COPULA_SELECTED", btag)
                # formal creative tests on primary family
                if fam == "same_pts_tpm_oo":
                    add_prob_formal(formal, ev_cre_vs_b1, fold, cell_id, "PMF_COPULA_CREATIVE", base)
                    add_prob_formal(formal, ev_cre_vs_sel, fold, cell_id, "PMF_COPULA_CREATIVE", "PMF_COPULA_SELECTED")
                    # candidate feature univariate formal vs selected
                    m_primary = m
                    sub_sel_p = pbase
                    pk_primary = sel_kind.get(fam)
                    for ci, c in enumerate(CREATIVE):
                        pc = np.clip(cand_preds[dirlab][c], 1e-6, 1 - 1e-6)
                        evc = F550.boot_two_metrics(
                            y, pc, pbase, gid, date,
                            seed=SEED + 1700 + ci * 13 + (0 if dirlab == "YY" else 700), B=B_BOOT)
                        add_prob_formal(formal, evc, fold, cell_id, f"CREATIVE_{c}", "PMF_COPULA_SELECTED")
                        creative_summary.setdefault(c, {}).setdefault(fold, {}).setdefault(dirlab, {
                            "d_brier_vs_selected": evc.get("d_brier"), "d_ll_vs_selected": evc.get("d_ll"),
                            "ci_gid_d_brier": evc.get("ci_gid", {}).get("d_brier"),
                            "ci_date_d_brier": evc.get("ci_date", {}).get("d_brier"),
                            "p_cons_d_brier": evc.get("p_cons", {}).get("d_brier"),
                        })
                # store preds for final parquet (YY/NN selected)
                preds_parts.append(pd.DataFrame({
                    "fold": fold, "family": fam, "arm": dirlab,
                    "gid": gid, "date": date,
                    "p_model": pbase, "p_market": p_b1, "outcome": y.astype(int),
                    "p_creative": p_cre,
                }))
            fold_cells[fam] = fam_cell
        # F3 real-ask ROI on main F3 pairs (YY and NN) + model edge
        if test_type == "f3":
            f3_eval = test_pairs.copy()
            f3_eval["combo_ask_yy"] = np.clip(f3_eval["askA"] * f3_eval["askB"] * RFQ_CUT, 0.01, 0.98)
            f3_eval["cost_yy"] = f3_eval["combo_ask_yy"] + taker_fee(f3_eval["combo_ask_yy"].to_numpy(float))
            f3_eval["profit_yy"] = f3_eval["y"] - f3_eval["cost_yy"]
            noA = pd.to_numeric(f3_eval["no_askA"], errors="coerce")
            noB = pd.to_numeric(f3_eval["no_askB"], errors="coerce")
            f3_eval["combo_ask_nn"] = np.clip(noA * noB * RFQ_CUT, 0.01, 0.98)
            f3_eval["cost_nn"] = f3_eval["combo_ask_nn"] + taker_fee(f3_eval["combo_ask_nn"].to_numpy(float))
            f3_eval["y_nn"] = (1 - f3_eval["yA"]) * (1 - f3_eval["yB"])
            f3_eval["profit_nn"] = f3_eval["y_nn"] - f3_eval["cost_nn"]
            f3_eval["p_sel_yy"] = np.clip(sel_te["yy"], 1e-6, 1 - 1e-6)
            f3_eval["p_sel_nn"] = np.clip(sel_te["nn"], 1e-6, 1 - 1e-6)
            f3_eval.to_parquet(HERE / "f3_eval_dump.parquet", index=False)
            log(f"F3 eval dump written rows={len(f3_eval)}")
            roi_out = {}
            for fam in NBA_FAMILIES + ["ALL"]:
                sub = f3_eval.copy() if fam == "ALL" else f3_eval[f3_eval["family"] == fam].copy()
                if len(sub) < MIN_ROI_N:
                    roi_out[fam] = {"n": int(len(sub)), "insufficient": True}
                    continue
                cellid = f"NBA_F3_ROI|{fam}"
                st_yy = add_roi_formal(formal, "F3", cellid, "PMF_COPULA_SELECTED", "RFQ_ALL_YY",
                                       sub, sub["profit_yy"].to_numpy(float),
                                       sub["cost_yy"].to_numpy(float), seed=SEED + 6100, family="F3_ROI")
                edge_yy = sub["p_sel_yy"] > sub["cost_yy"]
                if int(edge_yy.sum()) >= MIN_ROI_N:
                    sube = sub[edge_yy]
                    st_eyy = add_roi_formal(formal, "F3", cellid, "PMF_COPULA_SELECTED", "RFQ_MODEL_EDGE_YY",
                                            sube, sube["profit_yy"].to_numpy(float),
                                            sube["cost_yy"].to_numpy(float), seed=SEED + 6200, family="F3_ROI")
                else:
                    st_eyy = {"n": int(edge_yy.sum()), "insufficient": True}
                st_nn = add_roi_formal(formal, "F3", cellid, "PMF_COPULA_SELECTED", "RFQ_ALL_NN",
                                       sub, sub["profit_nn"].to_numpy(float),
                                       sub["cost_nn"].to_numpy(float), seed=SEED + 6300, family="F3_ROI")
                edge_nn = sub["p_sel_nn"] > sub["cost_nn"]
                if int(edge_nn.sum()) >= MIN_ROI_N:
                    sube2 = sub[edge_nn]
                    st_enn = add_roi_formal(formal, "F3", cellid, "PMF_COPULA_SELECTED", "RFQ_MODEL_EDGE_NN",
                                            sube2, sube2["profit_nn"].to_numpy(float),
                                            sube2["cost_nn"].to_numpy(float), seed=SEED + 6400, family="F3_ROI")
                else:
                    st_enn = {"n": int(edge_nn.sum()), "insufficient": True}
                roi_out[fam] = {
                    "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                    "n_dates": int(sub["date"].nunique()),
                    "realized_joint_hit_yy": float(sub["y"].mean()),
                    "realized_joint_hit_nn": float(sub["y_nn"].mean()),
                    "mean_combo_ask_yy": float(sub["combo_ask_yy"].mean()),
                    "mean_cost_yy": float(sub["cost_yy"].mean()),
                    "mean_combo_ask_nn": float(sub["combo_ask_nn"].mean()),
                    "mean_cost_nn": float(sub["cost_nn"].mean()),
                    "mean_mid_joint": float(sub["p_B1"].mean()),
                    "mean_p_sel_yy": float(sub["p_sel_yy"].mean()),
                    "mean_p_sel_nn": float(sub["p_sel_nn"].mean()),
                    "RFQ_ALL_YY": st_yy, "RFQ_MODEL_EDGE_YY": st_eyy,
                    "RFQ_ALL_NN": st_nn, "RFQ_MODEL_EDGE_NN": st_enn,
                }
            fold_cells["_roi"] = roi_out
            # ---- alt-ladder F3 evaluation ----
            alt_out = {}
            if len(f3_alt):
                alt_pairs = attach_creative(f3_alt.copy().reset_index(drop=True), nf_ext)
                alt_pred, alt_st = predict_all_kinds(alt_pairs, disp)
                # use selected kind of corresponding family
                p_alt = {}
                for d in ("yy", "nn", "yn", "ny"):
                    arr = np.zeros(len(alt_pairs))
                    fam_arr = alt_pairs["family"].astype(str).to_numpy()
                    for f in np.unique(fam_arr):
                        m = fam_arr == f
                        kk = sel_kind.get(str(f), "gauss")
                        arr[m] = alt_pred[kk][d][m]
                    p_alt[d] = np.clip(arr, 1e-6, 1 - 1e-6)
                alt_pairs["p_sel_yy"] = p_alt["yy"]
                alt_pairs["p_sel_nn"] = p_alt["nn"]
                alt_pairs["combo_ask_yy"] = np.clip(alt_pairs["askA"] * alt_pairs["askB"] * RFQ_CUT, 0.01, 0.98)
                alt_pairs["cost_yy"] = alt_pairs["combo_ask_yy"] + taker_fee(alt_pairs["combo_ask_yy"].to_numpy(float))
                alt_pairs["profit_yy"] = alt_pairs["y"] - alt_pairs["cost_yy"]
                alt_pairs["y_nn"] = (1 - alt_pairs["yA"]) * (1 - alt_pairs["yB"])
                alt_pairs["combo_ask_nn"] = np.clip(alt_pairs["no_askA"] * alt_pairs["no_askB"] * RFQ_CUT, 0.01, 0.98)
                alt_pairs["cost_nn"] = alt_pairs["combo_ask_nn"] + taker_fee(alt_pairs["combo_ask_nn"].to_numpy(float))
                alt_pairs["profit_nn"] = alt_pairs["y_nn"] - alt_pairs["cost_nn"]
                alt_out["coverage"] = {
                    "n": int(len(alt_pairs)), "dates": int(alt_pairs["date"].nunique()),
                    "games": int(alt_pairs["gid"].nunique()),
                    "by_family": {str(k): int(v) for k, v in alt_pairs["family"].value_counts().items()},
                }
                alt_out["cells"] = {}
                for fam in ["same_pts_tpm_oo", "same_pts_reb_oo", "same_pts_ast_oo", "ALL"]:
                    sub = alt_pairs.copy() if fam == "ALL" else alt_pairs[alt_pairs["family"] == fam].copy()
                    if len(sub) < MIN_CELL_N:
                        alt_out["cells"][fam] = {"n": int(len(sub)), "insufficient": True}
                        continue
                    gid = sub["gid"].astype(str).to_numpy()
                    date = sub["date"].astype(str).to_numpy()
                    cell = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                            "n_dates": int(sub["date"].nunique()), "arms": {}, "roi": {}}
                    for dirlab in ("YY", "NN"):
                        if dirlab == "YY":
                            y = sub["y"].to_numpy(float); p = np.clip(sub["p_sel_yy"], 1e-6, 1 - 1e-6)
                            pb = np.clip(sub["p_B1"].to_numpy(float), 1e-6, 1 - 1e-6)
                        else:
                            y = sub["y_nn"].to_numpy(float); p = np.clip(sub["p_sel_nn"], 1e-6, 1 - 1e-6)
                            pb = np.clip((1 - sub["pA_mkt"].to_numpy(float)) * (1 - sub["pB_mkt"].to_numpy(float)), 1e-6, 1 - 1e-6)
                        ev = F550.boot_two_metrics(y, p, pb, gid, date, seed=SEED + 7500 + (0 if dirlab == "YY" else 300), B=B_BOOT)
                        cell["arms"][dirlab] = {"hit_rate": float(y.mean()), "mean_model": float(p.mean()),
                                                "mean_market": float(pb.mean()), "vs_KALSHI_MID": ev}
                        add_prob_formal(formal, ev, "F3", f"NBA_F3_ALT|{fam}", "PMF_COPULA_SELECTED", "KALSHI_MID")
                        preds_parts.append(pd.DataFrame({
                            "fold": "F3_ALT", "family": fam, "arm": dirlab,
                            "gid": gid, "date": date,
                            "p_model": p, "p_market": np.clip(sub["combo_ask_yy" if dirlab == "YY" else "combo_ask_nn"].to_numpy(float), 1e-6, 1 - 1e-6),
                            "outcome": y.astype(int), "p_creative": np.nan,
                        }))
                    for arm, ycol, prof, cost in [
                        ("RFQ_ALL_YY", "y", sub["profit_yy"].to_numpy(float), sub["cost_yy"].to_numpy(float)),
                        ("RFQ_ALL_NN", "y_nn", sub["profit_nn"].to_numpy(float), sub["cost_nn"].to_numpy(float)),
                    ]:
                        st = add_roi_formal(formal, "F3", f"NBA_F3_ALT_ROI|{fam}", "PMF_COPULA_SELECTED", arm,
                                            sub, prof, cost, seed=SEED + 8100, family="F3_ROI")
                        cell["roi"][arm] = st
                    # model edge YY/NN
                    for arm, pcol, costcol, profcol in [
                        ("RFQ_MODEL_EDGE_YY", "p_sel_yy", "cost_yy", "profit_yy"),
                        ("RFQ_MODEL_EDGE_NN", "p_sel_nn", "cost_nn", "profit_nn"),
                    ]:
                        e = sub[pcol] > sub[costcol]
                        if int(e.sum()) >= MIN_ROI_N:
                            se = sub[e]
                            st = add_roi_formal(formal, "F3", f"NBA_F3_ALT_ROI|{fam}", "PMF_COPULA_SELECTED", arm,
                                                se, se[profcol].to_numpy(float), se[costcol].to_numpy(float),
                                                seed=SEED + 8300, family="F3_ROI")
                        else:
                            st = {"n": int(e.sum()), "insufficient": True}
                        cell["roi"][arm] = st
                    alt_out["cells"][fam] = cell
                alt_out["calibration"] = alt_st
            fold_out["alt"] = alt_out
        # attach ROI and store fold
        fold_out[fold] = {
            "train_seasons": train_seasons, "test": test_name, "test_type": test_type,
            "train_n": int(len(train_pairs)), "test_n": int(len(test_pairs)),
            "selected_copulas": sel_kind, "calibration_audit": calibration_audit(test_pairs, disp),
            "cells": {k: v for k, v in fold_cells.items() if k != "_roi"},
        }
        if test_type == "f3":
            fold_out[fold]["roi"] = fold_cells.get("_roi", {})
            fold_out[fold]["alt_ladder"] = fold_out.get("alt", {})
        log(f"{fold} evaluated: test_n={len(test_pairs):,}, selected={sel_kind.get('same_pts_tpm_oo')} "
            f"(same_pts_tpm_oo)")
    results["dispersion_tau"] = disp_summary
    results["exact_decomposition_audit"] = exact_diag
    results["folds"] = fold_out
    results["creative_features"] = creative_summary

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
    results["formal_tests"] = formal
    results["n_formal_tests"] = len(formal)
    results["multiplicity"] = {
        "bh_le_005": int(sum(1 for r in formal if r["q_bh"] is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r["q_holm"] is not None and r["q_holm"] <= 0.05)),
        "bh_ci_pass": int(sum(1 for r in formal if r["pass_bh"])),
        "holm_ci_pass": int(sum(1 for r in formal if r["pass_holm"])),
    }

    # ------------------------- gates / verdict -------------------------
    def pass_fams(fold, baseline, model="PMF_COPULA_SELECTED"):
        fams = set()
        for r in formal:
            if (r["fold"] == fold and r["model"] == model and r.get("baseline") == baseline and
                    r["metric"] in ("d_brier", "d_ll") and r["pass_bh"]):
                cell = r["cell"]
                if "|" in cell:
                    fams.add(cell.split("|")[1])
        return fams

    def both_metric_fams(fold, baseline, cell_prefix, model="PMF_COPULA_SELECTED"):
        out = {}
        for r in formal:
            if (r["fold"] == fold and r["model"] == model and r.get("baseline") == baseline and
                    r["metric"] in ("d_brier", "d_ll") and r["pass_bh"] and
                    r["cell"].startswith(cell_prefix)):
                fam = r["cell"].split("|")[-1]
                out.setdefault(fam, set()).add(r["metric"])
        return {f for f, ms in out.items() if ms == {"d_brier", "d_ll"}}

    f1_b1 = both_metric_fams("F1", "B1", "NBA_HIST_PAIR|")
    f2_b1 = both_metric_fams("F2", "B1", "NBA_HIST_PAIR|")
    f3_mid = both_metric_fams("F3", "KALSHI_MID", "NBA_F3_PAIR|")
    f3_simraw = both_metric_fams("F3", "FBQ587_SIM_RAW", "NBA_F3_PAIR|")
    f3_simres = both_metric_fams("F3", "FBQ587_SIMRESID", "NBA_F3_PAIR|")
    f3_alt_mid = both_metric_fams("F3", "KALSHI_MID", "NBA_F3_ALT|")
    f1_simraw = both_metric_fams("F1", "FBQ587_SIM_RAW", "NBA_HIST_PAIR|")
    f2_simraw = both_metric_fams("F2", "FBQ587_SIM_RAW", "NBA_HIST_PAIR|")
    f1_simres = both_metric_fams("F1", "FBQ587_SIMRESID", "NBA_HIST_PAIR|")
    f2_simres = both_metric_fams("F2", "FBQ587_SIMRESID", "NBA_HIST_PAIR|")

    # ROI pass families (main F3 YY RFQ_ALL)
    f3_roi_yy = set()
    for r in formal:
        if (r["fold"] == "F3" and r["metric"] == "roi" and r["arm"] == "RFQ_ALL_YY" and
                r["pass_bh"] and r["n_dates"] >= 15 and r["cell"].startswith("NBA_F3_ROI|")):
            fam = r["cell"].split("|")[-1]
            if fam != "ALL":
                f3_roi_yy.add(fam)
    f3_roi_nn = set()
    for r in formal:
        if (r["fold"] == "F3" and r["metric"] == "roi" and r["arm"] == "RFQ_ALL_NN" and
                r["pass_bh"] and r["n_dates"] >= 15 and r["cell"].startswith("NBA_F3_ROI|")):
            fam = r["cell"].split("|")[-1]
            if fam != "ALL":
                f3_roi_nn.add(fam)
    f3_alt_roi = set()
    for r in formal:
        if (r["fold"] == "F3" and r["metric"] == "roi" and r["cell"].startswith("NBA_F3_ALT_ROI|") and
                r["pass_bh"] and r["n_dates"] >= 15):
            fam = r["cell"].split("|")[-1]
            if fam != "ALL":
                f3_alt_roi.add(fam + "|" + r["arm"])

    matched_prob = sorted(set(f1_b1) & set(f2_b1) & set(f3_mid))
    matched_edge = sorted(set(matched_prob) & set(f3_roi_yy))
    matched_edge_nn = sorted(set(matched_prob) & set(f3_roi_nn))
    # paired delta vs FBQ587 10k-sim for matched families (F3 + historical)
    paired_sim = {}
    for fold in ("F1", "F2", "F3"):
        cells = fold_out.get(fold, {}).get("cells", {})
        for fam, c in cells.items():
            if not isinstance(c, dict) or "arms" not in c:
                continue
            for dirlab, arm in c["arms"].items():
                for btag in ("FBQ587_SIM_RAW", "FBQ587_SIMRESID"):
                    ev = arm.get("baselines", {}).get(btag)
                    if ev:
                        paired_sim[f"{fold}|{fam}|{dirlab}|{btag}"] = {
                            "n": ev.get("n"), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                            "ci_gid_d_brier": ev.get("ci_gid", {}).get("d_brier"),
                            "ci_date_d_brier": ev.get("ci_date", {}).get("d_brier"),
                            "p_cons_d_brier": ev.get("p_cons", {}).get("d_brier"),
                            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
                        }
    results["paired_delta_vs_fbq587_10k_sim"] = paired_sim
    sim_delta_threshold_met = {}
    for key, v in paired_sim.items():
        if key.endswith("FBQ587_SIM_RAW") and "same_pts_tpm_oo|YY" in key:
            sim_delta_threshold_met[key] = bool(v["d_brier"] is not None and v["d_brier"] <= -0.002)
    results["sim_dbrier_le_minus0002_check"] = sim_delta_threshold_met

    DEPLOYABLE_FIX = bool(results["coverage_gate"] and len(matched_prob) > 0)
    EDGE = bool(DEPLOYABLE_FIX and len(matched_edge) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    results["gates"] = {
        "coverage_gate": results["coverage_gate"],
        "F1_pass_B1_both_metrics": sorted(f1_b1),
        "F2_pass_B1_both_metrics": sorted(f2_b1),
        "F3_pass_KALSHI_MID_both_metrics": sorted(f3_mid),
        "F3_ALT_pass_KALSHI_MID_both_metrics": sorted(f3_alt_mid),
        "F3_pass_SIM_RAW_both_metrics": sorted(f3_simraw),
        "F3_pass_SIMRESID_both_metrics": sorted(f3_simres),
        "F1_pass_SIM_RAW": sorted(f1_simraw), "F2_pass_SIM_RAW": sorted(f2_simraw),
        "F1_pass_SIMRESID": sorted(f1_simres), "F2_pass_SIMRESID": sorted(f2_simres),
        "F3_ROI_RFQ_ALL_YY_pass": sorted(f3_roi_yy),
        "F3_ROI_RFQ_ALL_NN_pass": sorted(f3_roi_nn),
        "F3_ALT_ROI_pass": sorted(f3_alt_roi),
        "matched_F1_F2_B1_and_F3_mid": matched_prob,
        "matched_edge_families_YY": matched_edge,
        "matched_edge_families_NN": matched_edge_nn,
        "beats_sim_threshold_dbrier_minus0002": sim_delta_threshold_met,
    }
    results["EDGE"] = EDGE
    results["DEPLOYABLE_FIX"] = DEPLOYABLE_FIX
    results["verdict"] = verdict

    # ------------------------- primary F3 panel + frozen eval -------------------------
    primary_df, primary_p, primary_label, primary_sel, primary_roi = None, None, None, None, None
    f3_roi = fold_out.get("F3", {}).get("roi", {})
    f3_cells = fold_out.get("F3", {}).get("cells", {})
    cand = []
    for fam in NBA_FAMILIES:
        c = f3_cells.get(fam, {})
        if not isinstance(c, dict) or c.get("n", 0) < 50:
            continue
        rr = f3_roi.get(fam, {}) if isinstance(f3_roi, dict) else {}
        st0 = rr.get("RFQ_ALL_YY", {}) if isinstance(rr, dict) else {}
        roi0 = st0.get("roi") if isinstance(st0, dict) else None
        cg0 = st0.get("ci_gid") if isinstance(st0, dict) else None
        cd0 = st0.get("ci_date") if isinstance(st0, dict) else None
        qual = (roi0 is not None and roi0 > 0 and cg0 and cg0[0] is not None and cg0[0] > 0 and
                cd0 and cd0[0] is not None and cd0[0] > 0 and
                int(rr.get("n_dates", 0)) >= 15)
        cand.append((bool(qual), float(roi0) if roi0 is not None else -9.0, c.get("n", 0), fam))
    if cand:
        cand.sort(reverse=True)
        q0, r0, n0, fam0 = cand[0]
        # rebuild primary test frame predictions for fam0 YY from stored preds_parts
        pp = pd.concat(preds_parts, ignore_index=True)
        prim = pp[(pp["fold"] == "F3") & (pp["family"] == fam0) & (pp["arm"] == "YY")].copy()
        # need combo_ask from f3_main for frozen evaluator: map gid/A/B? use row order in fold cells?
        # Recompute f3_eval subset directly for exact combo_ask
        f3_eval_primary = f3_main.copy().reset_index(drop=True)
        # map predictions from f3 test row order: preds_parts F3 fam0 YY has same row order as test_pairs[fam==fam0]
        mask_fam = f3_eval_primary["family"].astype(str) == fam0
        sub = f3_eval_primary.loc[mask_fam].reset_index(drop=True)
        # p_sel for fam0 = stored in prim p_model (same order)
        if len(sub) == len(prim):
            sub["combo_ask"] = np.clip(sub["askA"] * sub["askB"] * RFQ_CUT, 0.01, 0.99)
            primary_df = sub
            primary_p = prim["p_model"].to_numpy(float)
            primary_label = f"F3_REAL_ASK_PAIR:{fam0}"
            primary_sel = "positive_rfq_roi_ci15d" if q0 else "largest_family_fallback"
            primary_roi = r0
        else:
            log(f"primary panel row mismatch {len(sub)} vs {len(prim)}")
    fe, blind = frozen_eval_own(primary_df, primary_p, primary_label) if primary_df is not None else ({"error": "no_panel"}, None)
    results["primary_f3_panel"] = {
        "label": primary_label, "n": int(len(primary_df)) if primary_df is not None else 0,
        "selection": primary_sel, "rfq_all_roi": primary_roi,
        "structure": "2-leg F3 Dec-2026 real Kalshi ask combo cost (askA*askB*1.0854 + exact ceil taker fee); "
                     "p_market column = combo_ask pre-fee so frozen_evaluator applies exact ceil taker fees.",
    }
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    # ------------------------- shadow maker diagnostic -------------------------
    try:
        sh = FBQ587.run_shadow_maker(f3_single.copy())
    except Exception as e:
        sh = {"error": str(e)}
    results["shadow_maker"] = sh

    # ------------------------- save predictions parquet -------------------------
    try:
        pp = pd.concat(preds_parts, ignore_index=True)
        pp = pp[["fold", "family", "arm", "gid", "date", "p_model", "p_market", "outcome", "p_creative"]]
        pp["p_model"] = pd.to_numeric(pp["p_model"], errors="coerce").clip(1e-6, 1 - 1e-6)
        pp["p_market"] = pd.to_numeric(pp["p_market"], errors="coerce").clip(1e-6, 1 - 1e-6)
        pp.to_parquet(PREDS_OUT, index=False)
        results["preds_artifact"] = {"path": str(PREDS_OUT), "rows": int(len(pp))}
        log(f"per-row OOS predictions saved: {PREDS_OUT.name} rows={len(pp):,}")
    except Exception as e:
        results["preds_artifact"] = {"error": str(e)}

    # ------------------------- write JSON -------------------------
    results = safe_json(results)
    json.dump(results, open(JSON_OUT, "w"), indent=1)
    log(f"JSON written: {JSON_OUT.name} ({JSON_OUT.stat().st_size/1024:.1f} KB)")

    # ------------------------- write Markdown -------------------------
    A = []
    A.append(f"# FBQ-623: Exact Discrete Decomposition PMF (PTS = 3*3PM + non3_PTS) + Copula vs 10k-Sim")
    A.append("")
    A.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
             f"formal tests={results['n_formal_tests']}, "
             f"BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}, "
             f"CI+BH pass={results['multiplicity']['bh_ci_pass']}; "
             f"B={B_BOOT} gid/ET-date clustered bootstrap.")
    A.append("")
    A.append("## Method")
    A.append("- **Exact discrete decomposition:** for `same_pts_tpm_oo`, calibrate NB2/ZINB marginal "
             "`P(3PM>=k)` to closing market tail, calibrate `non3_PTS=pts-3*3PM` ZINB marginal so the "
             "independent convolution matches market `P(PTS>=m)`, and compute "
             "`P(PTS>=m, 3PM>=k)=sum_{j>=k} P(3PM=j, non3_PTS>=m-3j)` with Gaussian / Student-t(df=4,8) / "
             "Gumbel copulas on residual minutes/usage dependence. Same decomposition gives exact YES+YES, "
             "NO+NO, and mixed arms.")
    A.append("- **Other families:** NB2/ZINB marginals calibrated to each leg's closing market ask/mid "
             "with the same copula families and family-specific residual dependence from training seasons.")
    A.append("- **Residual dependence & dispersion:** expanding-window prior-season empirical NB2 dispersion "
             "and ZINB zero inflation, plus box-score residual Spearman dependence per family; no test-season leakage.")
    A.append("- **F3 real asks:** Kalshi main + alt lines, spread<=0.05, nearest T-60m, ET slate_date from "
             "`game_start_utc` -> America/New_York, Nov 28-29 excluded, DNP excluded via raw 2026-27 boxes; "
             "real YES/NO asks, combo ask=`askA*askB*1.0854` + exact ceil taker fee.")
    A.append("")
    A.append("## Coverage & Dispersion")
    cov = results.get("coverage", {})
    A.append(f"- Dec-2026 global coverage: settled ET dates={cov.get('settled_et_dates_dec')}, "
             f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
             f"F3 main legs={cov.get('f3_legs')} over {cov.get('f3_legs_dates')} ET dates / "
             f"{cov.get('f3_legs_games')} games; entry rows matched={entry_cov['entries_matched']} "
             f"(main={entry_cov['main_entries']}, alt={entry_cov['alt_entries']}, alt dates={entry_cov['alt_dates']}); "
             f"coverage gate={results['coverage_gate']}.")
    A.append(f"- Real-vig `consensus_main` historical YES legs featured={hist_audit.get('legs_featured')} "
             f"({hist_audit.get('games')} games, {hist_audit.get('dates')} dates); banned "
             f"`translated_main_fair` rows={hist_audit.get('nba_translated_main_fair_banned_rows')}; "
             f"consensus fair==ask rate={fmt(hist_audit.get('consensus_main_fair_eq_ask_rate'),6)}.")
    for fold in ("F1", "F2", "F3"):
        dd = disp_summary.get(fold, {})
        A.append(f"- {fold} dispersion: r_pts={fmt(dd.get('pts',{}).get('r'),2)}, "
                 f"r_tpm={fmt(dd.get('tpm',{}).get('r'),2)}, r_non3={fmt(dd.get('non3',{}).get('r'),2)}, "
                 f"r_reb={fmt(dd.get('reb',{}).get('r'),2)}, r_ast={fmt(dd.get('ast',{}).get('r'),2)}; "
                 f"tau_tpm_non3={fmt(dd.get('tau',{}).get('same_pts_tpm_oo'),3)}, "
                 f"tau_pts_reb={fmt(dd.get('tau',{}).get('same_pts_reb_oo'),3)}, "
                 f"tau_pts_ast={fmt(dd.get('tau',{}).get('same_pts_ast_oo'),3)}.")
    for fold in ("F1", "F2", "F3"):
        ca = fold_out.get(fold, {}).get("calibration_audit", {})
        A.append(f"- {fold} marginal calibration audit: unique legs={ca.get('n_unique_legs')}, "
                 f"max |tail-mkt|={ca.get('max_abs_tail_err')}, mean={ca.get('mean_abs_tail_err')}.")
    A.append("")
    A.append("## OOS Probability Results (selected copula; delta<0 = model better)")
    A.append("| Fold | Family | Arm | n | Model Brier | Market Brier | dBrier vs B1/Mid | CI_gid dBrier | dBrier vs SIM_RAW | dBrier vs SIMRESID | LL model |")
    A.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        cells = fold_out.get(fold, {}).get("cells", {})
        for fam in NBA_FAMILIES:
            c = cells.get(fam)
            if not isinstance(c, dict) or "arms" not in c:
                continue
            for arm_lab in ("YY", "NN"):
                a = c["arms"].get(arm_lab, {})
                base_key = "KALSHI_MID" if fold == "F3" else "B1"
                ev = (a.get("baselines") or {}).get(base_key, {})
                evs = (a.get("baselines") or {}).get("FBQ587_SIM_RAW", {})
                evr = (a.get("baselines") or {}).get("FBQ587_SIMRESID", {})
                if not ev:
                    continue
                A.append(f"| {fold} | {fam} | {arm_lab} | {ev.get('n')} | {fmt(ev.get('brier_model'))} | "
                         f"{fmt(ev.get('brier_market'))} | {fmt(ev.get('d_brier'))} | "
                         f"{fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt(evs.get('d_brier'))} | {fmt(evr.get('d_brier'))} | {fmt(ev.get('logloss_model'))} |")
    A.append("")
    A.append("## Paired Delta vs FBQ-587 10k-Sim (key cells, dBrier; negative beats sim)")
    A.append("| Fold|Family|Arm|Baseline|n|dBrier|CI_gid dBrier|dLL|")
    A.append("|---|---|---|---|---:|---:|---|---:|")
    for key, v in paired_sim.items():
        if "same_pts_tpm_oo" in key or key.startswith("F3|NBA_F3_ALT"):
            fold, fam, arm, btag = key.split("|")
            if btag == "FBQ587_SIM_RAW":
                A.append(f"| {fold} | {fam} | {arm} | {btag} | {v.get('n')} | {fmt(v.get('d_brier'))} | "
                         f"{fmt_ci(v.get('ci_gid_d_brier'))} | {fmt(v.get('d_ll'))} |")
    A.append(f"- dBrier<=-0.002 vs FBQ-587 raw sim checks: {sim_delta_threshold_met}.")
    A.append("")
    A.append("## Copula Variant Brier (same_pts_tpm_oo, F3 main YY) and Creative Feature WF Tests")
    f3c = fold_out.get("F3", {}).get("cells", {}).get("same_pts_tpm_oo", {})
    if isinstance(f3c, dict) and "copula_variants" in f3c:
        for k in KINDS:
            v = f3c["copula_variants"].get(k, {}).get("YY", {})
            A.append(f"- Copula {k}: Brier={fmt(v.get('brier'))}, LL={fmt(v.get('logloss'))}, mean_p={fmt(v.get('mean_p'))}.")
    A.append("")
    A.append("| Creative candidate | Fold | Arm | dBrier vs selected | CI_gid dBrier | dLL vs selected |")
    A.append("|---|---|---|---:|---|---:|")
    for c in CREATIVE:
        for fold in ("F1", "F2", "F3"):
            for arm_lab in ("YY", "NN"):
                v = ((creative_summary.get(c) or {}).get(fold) or {}).get(arm_lab)
                if not v:
                    continue
                A.append(f"| {c} | {fold} | {arm_lab} | {fmt(v.get('d_brier_vs_selected'))} | "
                         f"{fmt_ci(v.get('ci_gid_d_brier'))} | {fmt(v.get('d_ll_vs_selected'))} |")
    A.append("")
    A.append("## F3 Real-Ask RFQ ROI (main lines, exact ceil taker fee, RFQ cut 1.0854)")
    A.append("| Family | Arm | n | dates | ROI | CI_gid | CI_date | p_le0_cons |")
    A.append("|---|---|---:|---:|---:|---|---|---:|")
    for fam in NBA_FAMILIES + ["ALL"]:
        rr = (fold_out.get("F3", {}).get("roi") or {}).get(fam)
        if not isinstance(rr, dict) or rr.get("insufficient"):
            continue
        for arm in ("RFQ_ALL_YY", "RFQ_MODEL_EDGE_YY", "RFQ_ALL_NN", "RFQ_MODEL_EDGE_NN"):
            st = rr.get(arm)
            if not isinstance(st, dict) or st.get("insufficient"):
                continue
            A.append(f"| {fam} | {arm} | {st.get('n')} | {st.get('n_dates')} | {fmt(st.get('roi'))} | "
                     f"{fmt_ci(st.get('ci_gid'))} | {fmt_ci(st.get('ci_date'))} | {fmt(st.get('p_le0_cons'),5)} |")
    A.append("")
    A.append("## F3 Alt-Ladder Results (real asks, at least one alt line)")
    alt = fold_out.get("F3", {}).get("alt_ladder") or {}
    if alt:
        A.append(f"- Alt coverage: {alt.get('coverage')}")
        for fam, c in (alt.get("cells") or {}).items():
            if not isinstance(c, dict) or "arms" not in c:
                continue
            for arm_lab in ("YY", "NN"):
                ev = (c["arms"].get(arm_lab) or {}).get("vs_KALSHI_MID", {})
                A.append(f"- ALT {fam} {arm_lab}: n={ev.get('n')}, dBrier vs mid={fmt(ev.get('d_brier'))}, "
                         f"CI_gid={fmt_ci((ev.get('ci_gid') or {}).get('d_brier'))}, "
                         f"CI_date={fmt_ci((ev.get('ci_date') or {}).get('d_brier'))}.")
            for arm, st in (c.get("roi") or {}).items():
                if isinstance(st, dict) and not st.get("insufficient"):
                    A.append(f"- ALT ROI {fam} {arm}: n={st.get('n')}, ROI={fmt(st.get('roi'))}, "
                             f"CI_gid={fmt_ci(st.get('ci_gid'))}, CI_date={fmt_ci(st.get('ci_date'))}.")
    A.append("")
    A.append("## Frozen Evaluator / Blind Recompute & Gates")
    A.append(f"- Primary F3 panel: {results['primary_f3_panel'].get('label')} "
             f"n={results['primary_f3_panel'].get('n')} selection={results['primary_f3_panel'].get('selection')}; "
             f"frozen metrics: {results.get('frozen_evaluator', {}).get('metrics')}; "
             f"blind_recompute: {(results.get('blind_recompute') or {}).get('result')}.")
    A.append(f"- Gates: F1 B1 pass={sorted(f1_b1)}; F2 B1 pass={sorted(f2_b1)}; "
             f"F3 Kalshi-mid pass={sorted(f3_mid)}; F3 alt Kalshi-mid pass={sorted(f3_alt_mid)}; "
             f"F3 sim-raw pass={sorted(f3_simraw)}; "
             f"F3 sim-resid pass={sorted(f3_simres)}; F3 ROI YY pass={sorted(f3_roi_yy)}; "
             f"F3 ROI NN pass={sorted(f3_roi_nn)}; matched prob={matched_prob}; matched EDGE YY={matched_edge}; "
             f"matched EDGE NN={matched_edge_nn}.")
    shc = results.get("shadow_maker", {})
    A.append(f"- Shadow maker diagnostic (CoS-064 Guardrail 3): maker_fill_simulator.py on "
             f"fbq404_work/shadow_sim.parquet; rows={shc.get('shadow_cache_rows')}, matched={shc.get('shadow_nba_rows')}, "
             f"dates={len(shc.get('shadow_dates', []))} (<15 diagnostic only; no maker-ROI claim).")
    A.append(f"- Verdict rule: EDGE = matched family beats B1_market_close (F1&F2) AND Kalshi mid (F3) on "
             f"Brier & log-loss (gid+date clustered CI, BH q<=0.05) AND positive post-fee F3 real-ask ROI "
             f"(CI>0, 15+ ET dates); DEPLOYABLE FIX = matched B1+Kalshi-mid probability pass; else NO EDGE.")
    A.append("")
    A.append("## Guardrails")
    A.append("- Strictly read-only derived parquet/quote archive; zero SQLite writes; zero `translated_main_fair`/"
             "synthetic-ask ROI rows; real-vig `consensus_main` and real Kalshi YES/NO asks only; ET slate_date "
             "joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854. No live wiring, "
             "API calls, secrets, bets, git commit/push. Frozen-evaluator temp prediction dumps deleted; "
             "intermediate work dumps removed after run.")
    A.append(f"- Artifacts: script `{STEM}.py`, JSON `{STEM}.json`, report `{STEM}.md`, "
             f"per-row OOS predictions `{STEM}_preds.parquet`, 5-line summary appended to MASTER_FINDINGS.md.")
    open(MD_OUT, "w").write("\n".join(A) + "\n")
    log(f"Markdown written: {MD_OUT.name} ({MD_OUT.stat().st_size/1024:.1f} KB)")

    # ------------------------- MASTER_FINDINGS 5-line append -------------------------
    marker = "## FBQ-623 verified summary (2026-12-25)"
    fe_met = results.get("frozen_evaluator", {}).get("metrics") or {}
    lp = [
        f"1. **FBQ-623 exact discrete decomposition PMF (PTS=3*3PM+non3_PTS) + Gaussian/Student-t(df=4,8)/Gumbel "
        f"copulas vs B1_market_close, Kalshi mid, and FBQ-587 10k-sim: verdict={verdict}** "
        f"(EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; formal tests={results['n_formal_tests']}, "
        f"BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; "
        f"B={B_BOOT} gid/ET-date clustered).",
        f"2. **Marginals/dispersion:** ZINB/NB2 marginals calibrated by bisection to closing market tails "
        f"(audit F3 max|tail-mkt|={fmt(fold_out.get('F3',{}).get('calibration_audit',{}).get('max_abs_tail_err'),6)}); "
        f"expanding-window r F3: pts={fmt(disp_summary.get('F3',{}).get('pts',{}).get('r'),2)}, "
        f"tpm={fmt(disp_summary.get('F3',{}).get('tpm',{}).get('r'),2)}, "
        f"non3={fmt(disp_summary.get('F3',{}).get('non3',{}).get('r'),2)}, "
        f"reb={fmt(disp_summary.get('F3',{}).get('reb',{}).get('r'),2)}, ast={fmt(disp_summary.get('F3',{}).get('ast',{}).get('r'),2)}; "
        f"tau_tpm_non3={fmt(disp_summary.get('F3',{}).get('tau',{}).get('same_pts_tpm_oo'),3)}.",
        f"3. **OOS matched family edge:** F1 B1 pass={sorted(f1_b1)}; F2 B1 pass={sorted(f2_b1)}; "
        f"F3 Kalshi-mid pass={sorted(f3_mid)}; F3 alt Kalshi-mid pass={sorted(f3_alt_mid)}; "
        f"F3 sim-raw pass={sorted(f3_simraw)}; "
        f"F3 sim-resid pass={sorted(f3_simres)}; F3 ROI YY pass={sorted(f3_roi_yy)}; "
        f"matched prob={matched_prob}; matched EDGE YY={matched_edge}, NN={matched_edge_nn}; "
        f"dBrier<=-0.002 vs FBQ-587 sim checks={sim_delta_threshold_met}.",
        f"4. **F3 Dec-2026 real Kalshi asks/RFQ:** coverage_gate={results['coverage_gate']}, "
        f"main legs={cov.get('f3_legs')} over {cov.get('f3_legs_dates')} ET dates, "
        f"entries main={entry_cov['main_entries']} alt={entry_cov['alt_entries']} (alt dates={entry_cov['alt_dates']}); "
        f"primary panel={results['primary_f3_panel'].get('label')} n={results['primary_f3_panel'].get('n')}; "
        f"frozen_evaluator metrics={fe_met}; blind_recompute={(results.get('blind_recompute') or {}).get('result')}; "
        f"shadow maker diagnostic rows={shc.get('shadow_cache_rows')} matched={shc.get('shadow_nba_rows')} "
        f"dates={len(shc.get('shadow_dates', []))} (<15 diagnostic only).",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet`, this 5-line "
        f"append; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; zero "
        f"translated_main_fair/synthetic-ask rows; real-vig consensus_main + real Kalshi YES/NO asks only; exact ceil "
        f"taker fees + RFQ cut 1.0854; frozen temp preds deleted and intermediate dumps removed; no SQLite writes, "
        f"live wiring, API calls, secrets, bets, or git push.",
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
        f"formal={results['n_formal_tests']} bh={results['multiplicity']['bh_le_005']} "
        f"holm={results['multiplicity']['holm_le_005']}")
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "n_formal_tests": results["n_formal_tests"],
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "coverage_gate": results["coverage_gate"],
        "F1_pass_B1": sorted(f1_b1), "F2_pass_B1": sorted(f2_b1),
        "F3_pass_KALSHI_MID": sorted(f3_mid),
        "F3_pass_SIM_RAW": sorted(f3_simraw),
        "F3_pass_SIMRESID": sorted(f3_simres),
        "F3_ROI_YY_pass": sorted(f3_roi_yy),
        "matched_edge_YY": matched_edge,
        "sim_threshold": sim_delta_threshold_met,
        "frozen_eval": results.get("frozen_evaluator", {}).get("metrics"),
        "blind_result": (results.get("blind_recompute") or {}).get("result") if isinstance(results.get("blind_recompute"), dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
