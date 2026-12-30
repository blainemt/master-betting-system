#!/usr/bin/env python3
"""FBQ-FS-20261229-1554-0097: Same-player NBA points + threes joint overs (refill v2).

Local lightweight prep (bounded memory): builds compact input parquets for the
Agent37 compute job. New versus FBQ-FS-20261229-1353-0073: adds directional
near-miss flags, stricter inverse-side subsets, F3 timing/spread features, and
strictly-prior player co-hit history features (keyed by player name for F3).

Research only. Reads derived files only; no SQLite, no bets/APIs, no live edits.
Historical rows -> modal main lines + adjacent rungs. F3 -> real Dec-2026 Kalshi
quotes (ET slate dates from game_start_utc) joined to results.jsonl and box scores,
restricted to dates <= 2026-12-26.
"""
from __future__ import annotations

import glob
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUTDIR = ROOT / "research/freebuff_runs"
WORK = OUTDIR / "fbq_fs_20261229_1554_0097_work"
IN_DIR = WORK / "agent37_inputs"
IN_DIR.mkdir(parents=True, exist_ok=True)

HIST_PTS = ROOT / "data/projection_cache/nba_points_scored.pkl"
HIST_TPM = ROOT / "data/projection_cache/nba_threes_scored.pkl"
BOX_HIST = ROOT / "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet"
OLD_F3_QUOTES = OUTDIR / "fbq794_work/agent37_inputs/f3_nba_quotes.parquet"
BOX = ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"

MAX_DATE = "2026-12-26"
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def devig_p(over_dec, under_dec):
    a = pd.to_numeric(over_dec, errors="coerce").to_numpy(float)
    b = pd.to_numeric(under_dec, errors="coerce").to_numpy(float)
    ok = np.isfinite(a) & np.isfinite(b) & (a > 1) & (b > 1)
    p = np.full(len(a), np.nan)
    inv_a = 1.0 / a[ok]
    inv_b = 1.0 / b[ok]
    p[ok] = inv_a / (inv_a + inv_b)
    return p


def season_of(date_s: str) -> str:
    y = int(date_s[:4])
    m = int(date_s[5:7])
    if m >= 7:
        return f"{y}-{str(y + 1)[-2:]}"
    return f"{y - 1}-{str(y)[-2:]}"


def build_box_priors():
    """Strictly-prior player features from box history (shift(1), played games only)."""
    log("building strictly-prior box features")
    b = pd.read_parquet(BOX_HIST)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b = b[b["date_et"] <= MAX_DATE].copy()
    played = b[(b["dnp"] != 1) & b["min"].notna() & (b["min"] > 0)].copy()
    played = played.sort_values(["pid", "date_et"])
    g = played.groupby("pid", sort=False)
    for src, dst in [("pts", "prior_m10_pts"), ("tpm", "prior_m10_tpm"),
                     ("min", "prior_m10_min"), ("starter", "prior_starter_rate10")]:
        played[dst] = g[src].transform(
            lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    played["prior_n_games"] = g.cumcount()
    played["rest_days"] = g["date_et"].transform(
        lambda s: pd.to_datetime(s).diff().dt.days)
    keep = ["pid", "date_et", "prior_m10_pts", "prior_m10_tpm", "prior_m10_min",
            "prior_starter_rate10", "prior_n_games", "rest_days"]
    out = played[keep].drop_duplicates(["pid", "date_et"], keep="last").copy()
    log(f"box prior rows={len(out):,}, pids={out.pid.nunique():,}, dates={out.date_et.nunique()}")
    return out


def add_player_prior_features(main):
    """Add strictly-prior (shift(1)) player co-hit history features to a pair panel.

    Computes rolling-10 and expanding summaries of the joint-over residual
    y_pts*y_tpm - p_pts*p_tpm over each player's earlier paired games only.
    """
    d = main.sort_values(["date", "gid", "pid"]).copy()
    d["y_js"] = d["y_pts"] * d["y_tpm"]
    d["p_prod"] = d["p_pts"] * d["p_tpm"]
    d["resid_oo"] = d["y_js"] - d["p_prod"]
    d["y_uu"] = (1.0 - d["y_pts"]) * (1.0 - d["y_tpm"])
    d["p_uu_prod"] = (1.0 - d["p_pts"]) * (1.0 - d["p_tpm"])
    d["resid_uu"] = d["y_uu"] - d["p_uu_prod"]
    g = d.groupby("pid", sort=False)
    d["n_prior_pairs"] = g.cumcount()
    d["prior10_cohit_resid"] = g["resid_oo"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    d["prior_all_cohit_resid"] = g["resid_oo"].transform(
        lambda s: s.shift(1).expanding(min_periods=5).mean())
    d["prior10_oo_rate"] = g["y_js"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    d["prior_all_oo_rate"] = g["y_js"].transform(
        lambda s: s.shift(1).expanding(min_periods=5).mean())
    d["prior_all_prod_rate"] = g["p_prod"].transform(
        lambda s: s.shift(1).expanding(min_periods=5).mean())
    d["prior_all_lift"] = np.where(
        d["prior_all_prod_rate"].to_numpy(float) > 0,
        d["prior_all_oo_rate"].to_numpy(float) / d["prior_all_prod_rate"].to_numpy(float), np.nan)
    # rolling-10 prior correlation of y_pts and y_tpm (shifted)
    d["_sp"] = g["y_pts"].shift(1)
    d["_st"] = g["y_tpm"].shift(1)
    d["_sp_st"] = d["_sp"] * d["_st"]
    d["_sp2"] = d["_sp"] ** 2
    d["_st2"] = d["_st"] ** 2
    gg = d.groupby("pid", sort=False)
    def rm(col):
        return gg[col].transform(lambda s: s.rolling(10, min_periods=5).mean())
    msp, mst = rm("_sp"), rm("_st")
    mprod, msp2, mst2 = rm("_sp_st"), rm("_sp2"), rm("_st2")
    var_p = (msp2 - msp ** 2).clip(lower=0.0)
    var_t = (mst2 - mst ** 2).clip(lower=0.0)
    den = np.sqrt(var_p) * np.sqrt(var_t)
    d["prior10_y_corr"] = np.where(den.to_numpy(float) > 1e-9,
                                   (mprod - msp * mst).to_numpy(float) / den.to_numpy(float), np.nan)
    d.drop(columns=["_sp", "_st", "_sp_st", "_sp2", "_st2"], inplace=True)
    return d


def build_player_agg(hist):
    """Player-level historical co-hit summaries for F3 attachment (all <= 2026-04-12)."""
    h = hist.sort_values(["date", "gid", "pid"]).copy()
    h["pname"] = h["player"].astype(str).str.strip().str.lower()
    h["y_js"] = h["y_pts"] * h["y_tpm"]
    h["p_prod"] = h["p_pts"] * h["p_tpm"]
    h["resid_oo"] = h["y_js"] - h["p_prod"]
    h["y_uu"] = (1.0 - h["y_pts"]) * (1.0 - h["y_tpm"])
    h["p_uu_prod"] = (1.0 - h["p_pts"]) * (1.0 - h["p_tpm"])
    h["resid_uu"] = h["y_uu"] - h["p_uu_prod"]
    rows = []
    for name, grp in h.groupby("pname", sort=False):
        tail = grp.tail(10)
        corr = np.nan
        if len(tail) >= 5 and tail["y_pts"].std() > 0 and tail["y_tpm"].std() > 0:
            corr = float(tail["y_pts"].corr(tail["y_tpm"]))
        oo_rate = float(grp["y_js"].mean())
        prod_rate = float(grp["p_prod"].mean())
        rows.append({
            "pname": name,
            "n_prior_pairs": int(len(grp)),
            "prior10_cohit_resid": float(tail["resid_oo"].mean()) if len(tail) >= 5 else np.nan,
            "prior_all_cohit_resid": float(grp["resid_oo"].mean()) if len(grp) >= 5 else np.nan,
            "prior10_oo_rate": float(tail["y_js"].mean()) if len(tail) >= 5 else np.nan,
            "prior_all_oo_rate": oo_rate if len(grp) >= 5 else np.nan,
            "prior_all_prod_rate": prod_rate if len(grp) >= 5 else np.nan,
            "prior_all_lift": (oo_rate / prod_rate) if (len(grp) >= 5 and prod_rate > 0) else np.nan,
            "prior10_y_corr": corr,
        })
    out = pd.DataFrame(rows)
    log(f"player aggregate rows={len(out):,}, mean hist games/player={out.n_prior_pairs.mean():.1f}")
    return out


def build_hist(priors):
    log("loading historical scored props")
    pts = pd.read_pickle(HIST_PTS)
    tpm = pd.read_pickle(HIST_TPM)
    pts["date"] = pts["date"].astype(str)
    tpm["date"] = tpm["date"].astype(str)
    pts = pts[pts["date"] <= MAX_DATE].copy()
    tpm = tpm[tpm["date"] <= MAX_DATE].copy()
    keep = ["gid", "pid", "player", "date", "line", "actual", "y", "market_p",
            "over_decimal", "under_decimal", "modal", "books"]
    pts = pts[keep].copy()
    tpm = tpm[keep].copy()
    pts["p_over"] = devig_p(pts["over_decimal"], pts["under_decimal"])
    tpm["p_over"] = devig_p(tpm["over_decimal"], tpm["under_decimal"])
    for x in (pts, tpm):
        x.dropna(subset=["line", "actual", "p_over"], inplace=True)
        x["y"] = (x["actual"] > x["line"]).astype(int)
    log(f"historic rows pts={len(pts):,} tpm={len(tpm):,}; modal pts={int(pts.modal.sum()):,} tpm={int(tpm.modal.sum()):,}")

    pm = pts[pts["modal"]].drop_duplicates(["gid", "pid"]).copy()
    tm = tpm[tpm["modal"]].drop_duplicates(["gid", "pid"]).copy()
    pm = pm.rename(columns={"line": "line_pts", "actual": "actual_pts", "y": "y_pts",
                            "p_over": "p_pts", "market_p": "market_p_pts",
                            "over_decimal": "over_dec_pts", "under_decimal": "under_dec_pts",
                            "books": "books_pts"}).drop(columns=["modal"])
    tm = tm.rename(columns={"line": "line_tpm", "actual": "actual_tpm", "y": "y_tpm",
                            "p_over": "p_tpm", "market_p": "market_p_tpm",
                            "over_decimal": "over_dec_tpm", "under_decimal": "under_dec_tpm",
                            "books": "books_tpm"}).drop(columns=["modal"])
    main = pm.merge(tm.drop(columns=["player", "date"]), on=["gid", "pid"], how="inner")
    main = main[main["player"].notna()].copy()
    main["date"] = main["date"].astype(str)
    main = main[~main["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    main["season"] = main["date"].map(season_of)
    main["gid"] = main["gid"].astype(str)
    main["pid"] = main["pid"].astype(str)

    # Strictly-prior context features (box history shift(1)); attach by (pid, date).
    pr = priors.copy()
    main = main.merge(pr, left_on=["pid", "date"], right_on=["pid", "date_et"], how="left")
    main = main.drop(columns=[c for c in ["date_et"] if c in main.columns])
    main["books_min"] = np.minimum(main["books_pts"], main["books_tpm"])
    log(f"hist prior feature coverage: m10_pts={main['prior_m10_pts'].notna().mean():.3f}, "
        f"rest={main['rest_days'].notna().mean():.3f}")

    def adj_fields(all_df, tag):
        z = all_df.sort_values(["gid", "pid", "line"]).drop_duplicates(["gid", "pid", "line"]).copy()
        z["gid"] = z["gid"].astype(str)
        z["pid"] = z["pid"].astype(str)
        g = z.groupby(["gid", "pid"], sort=False)
        z[f"prev_line_{tag}"] = g["line"].shift(1)
        z[f"prev_p_over_{tag}"] = g["p_over"].shift(1)
        z[f"next_line_{tag}"] = g["line"].shift(-1)
        z[f"next_p_over_{tag}"] = g["p_over"].shift(-1)
        return z[["gid", "pid", "line", f"prev_line_{tag}", f"prev_p_over_{tag}",
                  f"next_line_{tag}", f"next_p_over_{tag}"]]

    pa = adj_fields(pts, "pts").rename(columns={"line": "line_pts"})
    ta = adj_fields(tpm, "tpm").rename(columns={"line": "line_tpm"})
    main = main.merge(pa, on=["gid", "pid", "line_pts"], how="left")
    main = main.merge(ta, on=["gid", "pid", "line_tpm"], how="left")
    main["has_adj_lower_both"] = main["prev_line_pts"].notna() & main["prev_line_tpm"].notna()
    main["has_adj_upper_both"] = main["next_line_pts"].notna() & main["next_line_tpm"].notna()
    main["near_miss_any"] = (
        (np.abs(main["actual_pts"] - main["line_pts"]) == 0.5) |
        (np.abs(main["actual_tpm"] - main["line_tpm"]) == 0.5)
    )
    mo_pts = (main["line_pts"] - main["actual_pts"]) == 0.5
    mo_tpm = (main["line_tpm"] - main["actual_tpm"]) == 0.5
    ho_pts = (main["actual_pts"] - main["line_pts"]) == 0.5
    ho_tpm = (main["actual_tpm"] - main["line_tpm"]) == 0.5
    main["near_miss_missed_over"] = mo_pts | mo_tpm
    main["near_miss_hit_over"] = ho_pts | ho_tpm
    main["near_miss_missed_over_exact1"] = (mo_pts.astype(int) + mo_tpm.astype(int)) == 1
    main["near_miss_both_legs"] = (
        ((main["actual_pts"] - main["line_pts"]).abs() == 0.5) &
        ((main["actual_tpm"] - main["line_tpm"]).abs() == 0.5)
    )
    main["near_miss_15_any"] = (
        ((main["actual_pts"] - main["line_pts"]).abs() <= 1.5) |
        ((main["actual_tpm"] - main["line_tpm"]).abs() <= 1.5)
    )
    main["spr_pts"] = np.nan
    main["spr_tpm"] = np.nan
    main["minutes_pts"] = np.nan
    main["minutes_tpm"] = np.nan

    # Strictly-prior player co-hit history features (shift(1) per player, chronological).
    main = add_player_prior_features(main)
    log(f"historic main pairs={len(main):,}, by season={main.groupby('season').size().to_dict()}, "
        f"adj lower both={int(main.has_adj_lower_both.sum()):,}, "
        f"adj upper both={int(main.has_adj_upper_both.sum()):,}, near-miss any={int(main.near_miss_any.sum()):,}, "
        f"mo_exact1={int(main.near_miss_missed_over_exact1.sum()):,}, "
        f"both={int(main.near_miss_both_legs.sum()):,}, 1pt={int(main.near_miss_15_any.sum()):,}, "
        f"player10_cov={main['prior10_cohit_resid'].notna().mean():.3f}")
    return main


def extract_f3_quotes():
    """Rebuild Dec-2026 NBA PTS/3PT Kalshi quote panel through MAX_DATE (ET slate dates)."""
    import duckdb
    log("reading results.jsonl")
    res = {}
    res_rows = 0
    dec = 0
    dts = set()
    tickers = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                s = str(o.get("settled", ""))
                if s.startswith("2026-12"):
                    dec += 1
                    dts.add(s[:10])
                    tickers.add(t)
                if t:
                    res[t] = int(o["result"] == "yes")
    log(f"results rows={res_rows:,} dec={dec:,} finalized_map={len(res):,}")

    log("DuckDB quote_time_log audit + F3 quote extraction")
    qfiles = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in qfiles) + "]"
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 2})
    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame
    """).df().iloc[0].to_dict()
    paired_q = f"""
      WITH b AS (
        SELECT ticker, series, snapshot_ts_utc, player, team, game_id, line, side,
               yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
               CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBA3PT') AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
      ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
         n AS (SELECT * FROM b WHERE lower(side)='no'),
         p AS (
           SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id,
                  y.line, y.slate_date, y.yes_bid, y.yes_ask,
                  n.no_bid, n.no_ask, y.minutes_to_tip,
                  row_number() OVER (PARTITION BY y.ticker ORDER BY y.snapshot_ts_utc DESC) rn
           FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
         )
      SELECT * EXCLUDE(rn) FROM p WHERE rn=1
    """
    f3q = con.execute(paired_q).df()
    con.close()
    f3q["slate_date"] = pd.to_datetime(f3q["slate_date"]).dt.strftime("%Y-%m-%d")
    f3q["series"] = f3q["series"].astype(str)
    f3q["market"] = f3q["series"].map({"KXNBAPTS": "pts", "KXNBA3PT": "tpm"})
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        f3q[c] = pd.to_numeric(f3q[c], errors="coerce")
    f3q["game_id"] = f3q["game_id"].astype(str)
    n_paired_raw = len(f3q)
    f3q["spr_yes"] = f3q["yes_ask"] - f3q["yes_bid"]
    f3q["spr_no"] = f3q["no_ask"] - f3q["no_bid"]
    f3q = f3q[
        f3q["yes_ask"].between(0.005, 0.995) & f3q["no_ask"].between(0.005, 0.995) &
        (f3q["yes_bid"] >= 0) & (f3q["no_bid"] >= 0) &
        (f3q["spr_yes"] >= -1e-9) & (f3q["spr_yes"] <= SPREAD_MAX + 1e-9) &
        (f3q["spr_no"] >= -1e-9) & (f3q["spr_no"] <= SPREAD_MAX + 1e-9)
    ].copy()
    f3q["result_yes"] = f3q["ticker"].map(res)
    f3q = f3q[f3q["result_yes"].notna()].copy()
    f3q["date_et"] = f3q["slate_date"].astype(str)
    f3q = f3q[(f3q["date_et"] >= "2026-12-01") & (f3q["date_et"] <= MAX_DATE) &
              ~f3q["date_et"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    yes_mid = (f3q["yes_bid"] + f3q["yes_ask"]) / 2.0
    no_mid = (f3q["no_bid"] + f3q["no_ask"]) / 2.0
    f3q["mid_yes"] = 0.5 * (yes_mid + (1.0 - no_mid))
    f3q["mid_no"] = 1.0 - f3q["mid_yes"]
    f3q["result_yes"] = f3q["result_yes"].astype(int)
    out = f3q[["ticker", "series", "market", "player", "team", "game_id", "line",
               "date_et", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "mid_no",
               "spr_yes", "spr_no", "result_yes", "minutes_to_tip", "snapshot_ts_utc"]].copy()
    cov = {
        "quote_files": len(qfiles),
        "pregame_rows": int(qcov["rows"]),
        "unique_legs": int(qcov["legs"]),
        "et_dates": int(qcov["et_dates"]),
        "et_min": str(qcov["d0"])[:10],
        "et_max": str(qcov["d1"])[:10],
        "results_rows": int(res_rows),
        "dec2026_finalized": int(dec),
        "dec2026_settled_dates": int(len(dts)),
        "dec2026_unique_tickers": int(len(tickers)),
        "multi_date_gate_15plus": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and dec >= 23000),
        "date_definition": "game_start_utc converted to America/New_York before ET date grouping",
        "nba_f3_paired_raw": int(n_paired_raw),
        "nba_f3_paired_valid_settled": int(len(out)),
        "nba_f3_dates": int(out["date_et"].nunique()),
        "nba_f3_date_min": str(out["date_et"].min()) if len(out) else None,
        "nba_f3_date_max": str(out["date_et"].max()) if len(out) else None,
        "max_date_filter": MAX_DATE,
    }
    log(f"F3 quotes rebuilt: rows={len(out):,}, dates={out.date_et.nunique()}, "
        f"min={cov['nba_f3_date_min']}, max={cov['nba_f3_date_max']}")
    return out, cov


def build_f3(q, player_agg):
    log("building F3 paired main-line panel + box match")
    b = pd.read_parquet(BOX)
    q = q.copy()
    b["game_id"] = b["game_id"].astype(str)
    q["player"] = q["player"].astype(str).str.strip()
    b["player"] = b["player"].astype(str).str.strip()
    q = q[q["date_et"].astype(str) <= MAX_DATE].copy()
    q["date_et"] = q["date_et"].astype(str)
    q = q[q["minutes_to_tip"].astype(float) > 0].copy()
    q = q[
        q["spr_yes"].between(-1e-9, 0.05 + 1e-9) &
        q["spr_no"].between(-1e-9, 0.05 + 1e-9) &
        q["yes_ask"].between(0.05, 0.95) &
        q["no_ask"].between(0.05, 0.95) &
        q["mid_yes"].between(0.0, 1.0)
    ].copy()
    bx = b[["game_id", "player", "date", "team", "dnp", "minutes", "pts", "tpm"]].copy()
    bx = bx.rename(columns={"date": "box_date", "team": "box_team", "pts": "actual_pts",
                            "tpm": "actual_tpm"})
    q = q.merge(bx, on=["game_id", "player"], how="left")
    matched = q["minutes"].notna()
    q = q[matched & (q["dnp"] != True) & (pd.to_numeric(q["minutes"], errors="coerce") > 0)].copy()
    q["p_over"] = q["mid_yes"].astype(float)
    q["p_over_ask"] = q["yes_ask"].astype(float)
    q["actual_pts"] = q["actual_pts"].astype(float)
    q["actual_tpm"] = q["actual_tpm"].astype(float)
    q["line"] = q["line"].astype(float)
    q["y_box"] = (np.where(q["series"] == "KXNBAPTS", q["actual_pts"], q["actual_tpm"]) > q["line"]).astype(int)
    match_rate = float((q["y_box"].astype(int) == q["result_yes"].astype(int)).mean())
    log(f"F3 valid non-DNP quotes={len(q):,}, tickers={q.ticker.nunique():,}, dates={q.date_et.nunique()}, "
        f"box-settlement match={match_rate:.6f}")

    q = q.sort_values(["series", "game_id", "player", "line"])
    g = q.groupby(["series", "game_id", "player"], sort=False)
    q["prev_line"] = g["line"].shift(1)
    q["prev_p_over"] = g["p_over"].shift(1)
    q["next_line"] = g["line"].shift(-1)
    q["next_p_over"] = g["p_over"].shift(-1)
    q["dist"] = (q["mid_yes"] - 0.5).abs()
    adj_cols = ["series", "game_id", "player", "line", "prev_line", "prev_p_over", "next_line", "next_p_over"]
    qa = q[adj_cols].copy()
    q_base = q.drop(columns=["prev_line", "prev_p_over", "next_line", "next_p_over"], errors="ignore")
    main_all = q_base.sort_values(["series", "game_id", "player", "dist", "line"]).groupby(
        ["series", "game_id", "player"], as_index=False).first()
    main_all = main_all.merge(qa, on=["series", "game_id", "player", "line"], how="left")
    pts = main_all[main_all["series"] == "KXNBAPTS"].copy()
    tpm = main_all[main_all["series"] == "KXNBA3PT"].copy()
    pcols = ["game_id", "player", "date_et", "line", "p_over", "p_over_ask", "yes_ask", "no_ask",
             "mid_yes", "actual_pts", "result_yes", "minutes", "spr_yes",
             "prev_line", "prev_p_over", "next_line", "next_p_over", "ticker"]
    tcols = pcols + ["actual_tpm"]
    pts = pts[[c for c in pcols if c in pts.columns]].copy()
    tpm = tpm[[c for c in tcols if c in tpm.columns]].copy()
    pts = pts.rename(columns={
        "line": "line_pts", "p_over": "p_pts", "p_over_ask": "ask_pts", "yes_ask": "yes_ask_pts",
        "no_ask": "no_ask_pts", "mid_yes": "mid_pts", "result_yes": "res_pts",
        "minutes": "minutes_pts", "spr_yes": "spr_pts",
        "prev_line": "prev_line_pts", "prev_p_over": "prev_p_pts",
        "next_line": "next_line_pts", "next_p_over": "next_p_pts", "ticker": "ticker_pts",
    })
    tpm = tpm.rename(columns={
        "line": "line_tpm", "p_over": "p_tpm", "p_over_ask": "ask_tpm", "yes_ask": "yes_ask_tpm",
        "no_ask": "no_ask_tpm", "mid_yes": "mid_tpm", "result_yes": "res_tpm",
        "minutes": "minutes_tpm", "spr_yes": "spr_tpm",
        "prev_line": "prev_line_tpm", "prev_p_over": "prev_p_tpm",
        "next_line": "next_line_tpm", "next_p_over": "next_p_tpm", "ticker": "ticker_tpm",
    })
    if "actual_pts" in tpm.columns:
        tpm = tpm.drop(columns=["actual_pts"])
    if "actual_tpm" in pts.columns:
        pts = pts.drop(columns=["actual_tpm"])
    main = pts.merge(tpm.drop(columns=["date_et"]), on=["game_id", "player"], how="inner")
    main["date"] = main["date_et"].astype(str)
    main["season"] = main["date"].map(season_of)
    main["gid"] = main["game_id"].astype(str)
    main["pid"] = main["player"].astype(str)
    main["y_pts"] = (main["actual_pts"] > main["line_pts"]).astype(int)
    main["y_tpm"] = (main["actual_tpm"] > main["line_tpm"]).astype(int)
    ok_pts = float((main["y_pts"] == main["res_pts"].astype(int)).mean())
    ok_tpm = float((main["y_tpm"] == main["res_tpm"].astype(int)).mean())
    main["books_pts"] = np.nan
    main["books_tpm"] = np.nan
    main["books_min"] = np.nan
    main["has_adj_lower_both"] = main["prev_line_pts"].notna() & main["prev_line_tpm"].notna()
    main["has_adj_upper_both"] = main["next_line_pts"].notna() & main["next_line_tpm"].notna()
    main["near_miss_any"] = (
        (np.abs(main["actual_pts"] - main["line_pts"]) == 0.5) |
        (np.abs(main["actual_tpm"] - main["line_tpm"]) == 0.5)
    )
    mo_pts = (main["line_pts"] - main["actual_pts"]) == 0.5
    mo_tpm = (main["line_tpm"] - main["actual_tpm"]) == 0.5
    ho_pts = (main["actual_pts"] - main["line_pts"]) == 0.5
    ho_tpm = (main["actual_tpm"] - main["line_tpm"]) == 0.5
    main["near_miss_missed_over"] = mo_pts | mo_tpm
    main["near_miss_hit_over"] = ho_pts | ho_tpm
    main["near_miss_missed_over_exact1"] = (mo_pts.astype(int) + mo_tpm.astype(int)) == 1
    main["near_miss_both_legs"] = (
        ((main["actual_pts"] - main["line_pts"]).abs() == 0.5) &
        ((main["actual_tpm"] - main["line_tpm"]).abs() == 0.5)
    )
    main["near_miss_15_any"] = (
        ((main["actual_pts"] - main["line_pts"]).abs() <= 1.5) |
        ((main["actual_tpm"] - main["line_tpm"]).abs() <= 1.5)
    )
    main["min_to_tip"] = np.minimum(pd.to_numeric(main["minutes_pts"], errors="coerce"),
                                    pd.to_numeric(main["minutes_tpm"], errors="coerce"))
    main["spr_max"] = np.maximum(pd.to_numeric(main["spr_pts"], errors="coerce"),
                                 pd.to_numeric(main["spr_tpm"], errors="coerce"))
    main["rung_dist_sum"] = (pd.to_numeric(main["mid_pts"], errors="coerce") - 0.5).abs() + \
                            (pd.to_numeric(main["mid_tpm"], errors="coerce") - 0.5).abs()
    main["pname"] = main["player"].astype(str).str.strip().str.lower()
    main = main.merge(player_agg, on="pname", how="left")
    for c in ["prior_m10_pts", "prior_m10_tpm", "prior_m10_min", "prior_starter_rate10",
              "prior_n_games", "rest_days"]:
        main[c] = np.nan
    log(f"F3 player-history feature coverage: n_prior_pairs={main['n_prior_pairs'].notna().mean():.3f}, "
        f"prior10_resid={main['prior10_cohit_resid'].notna().mean():.3f}, "
        f"all_lift={main['prior_all_lift'].notna().mean():.3f}, min_to_tip_med={main['min_to_tip'].median()}")
    log(f"F3 main pairs={len(main):,}, dates={main.date.nunique()}, gids={main.gid.nunique()}, "
        f"outcome match pts/tpm={ok_pts:.6f}/{ok_tpm:.6f}, adj lower both={int(main.has_adj_lower_both.sum()):,}, "
        f"adj upper both={int(main.has_adj_upper_both.sum()):,}, near-miss any={int(main.near_miss_any.sum()):,}")
    stats = {
        "f3_valid_non_dnp_quotes": int(len(q)),
        "f3_tickers": int(q.ticker.nunique()),
        "f3_box_settlement_match": match_rate,
        "f3_outcome_match_pts": ok_pts,
        "f3_outcome_match_tpm": ok_tpm,
    }
    return main, stats


def main():
    priors = build_box_priors()
    hist = build_hist(priors)
    player_agg = build_player_agg(hist)
    q, cov = extract_f3_quotes()
    f3, f3stats = build_f3(q, player_agg)

    # Reproduction sanity check: old shared panel through Dec 25 vs rebuilt quote rows.
    try:
        old = pd.read_parquet(OLD_F3_QUOTES)
        old_t = set(old["ticker"].astype(str))
        new_t25 = set(q.loc[q["date_et"] <= "2026-12-25", "ticker"].astype(str))
        rep = {
            "old_f3_rows": int(len(old)),
            "old_f3_tickers": int(len(old_t)),
            "rebuilt_le_dec25_tickers": int(len(new_t25)),
            "overlap": int(len(old_t & new_t25)),
            "identical_ticker_set_le_dec25": bool(old_t == new_t25),
            "old_max_date": str(old["date_et"].max()),
        }
        log(f"reproduction check vs old shared F3 panel: {rep}")
    except Exception as e:
        rep = {"error": str(e)}
        log(f"reproduction check error: {e}")

    hist.to_parquet(IN_DIR / "hist_pairs.parquet", index=False)
    f3.to_parquet(IN_DIR / "f3_pairs.parquet", index=False)
    meta = {
        "study": "FBQ-FS-20261229-1554-0097",
        "max_date_used": MAX_DATE,
        "f3_coverage": cov,
        "f3_build_stats": f3stats,
        "reproduction_check_vs_old_panel": rep,
        "hist_rows": int(len(hist)),
        "hist_dates": int(hist["date"].nunique()),
        "hist_gids": int(hist["gid"].nunique()),
        "hist_near_miss_any": int(hist["near_miss_any"].sum()),
        "f3_rows": int(len(f3)),
        "f3_dates": int(f3["date"].nunique()),
        "f3_gids": int(f3["gid"].nunique()),
        "f3_near_miss_any": int(f3["near_miss_any"].sum()),
        "f3_tickers": int(f3["ticker_pts"].nunique() + f3["ticker_tpm"].nunique()),
        "hist_prior_feature_coverage": {
            "prior_m10_pts": float(hist["prior_m10_pts"].notna().mean()),
            "prior_m10_tpm": float(hist["prior_m10_tpm"].notna().mean()),
            "prior_m10_min": float(hist["prior_m10_min"].notna().mean()),
            "prior_starter_rate10": float(hist["prior_starter_rate10"].notna().mean()),
            "rest_days": float(hist["rest_days"].notna().mean()),
            "prior10_cohit_resid": float(hist["prior10_cohit_resid"].notna().mean()),
            "prior_all_cohit_resid": float(hist["prior_all_cohit_resid"].notna().mean()),
            "prior10_y_corr": float(hist["prior10_y_corr"].notna().mean()),
            "n_prior_pairs_ge5": float((hist["n_prior_pairs"] >= 5).mean()),
        },
        "f3_prior_feature_coverage": {
            "n_prior_pairs": float(f3["n_prior_pairs"].notna().mean()),
            "prior10_cohit_resid": float(f3["prior10_cohit_resid"].notna().mean()),
            "prior_all_cohit_resid": float(f3["prior_all_cohit_resid"].notna().mean()),
            "prior_all_lift": float(f3["prior_all_lift"].notna().mean()),
            "prior10_y_corr": float(f3["prior10_y_corr"].notna().mean()),
        },
        "new_near_miss_counts": {
            "hist_near_miss_hit_over": int(hist["near_miss_hit_over"].sum()),
            "hist_near_miss_missed_over_exact1": int(hist["near_miss_missed_over_exact1"].sum()),
            "hist_near_miss_both_legs": int(hist["near_miss_both_legs"].sum()),
            "hist_near_miss_15_any": int(hist["near_miss_15_any"].sum()),
            "f3_near_miss_hit_over": int(f3["near_miss_hit_over"].sum()),
            "f3_near_miss_missed_over_exact1": int(f3["near_miss_missed_over_exact1"].sum()),
            "f3_near_miss_both_legs": int(f3["near_miss_both_legs"].sum()),
            "f3_near_miss_15_any": int(f3["near_miss_15_any"].sum()),
        },
        "f3_timing_coverage": {
            "min_to_tip_median": float(f3["min_to_tip"].median()),
            "spr_max_median": float(f3["spr_max"].median()),
            "rung_dist_sum_median": float(f3["rung_dist_sum"].median()),
            "f3_dates_first_half": sorted(f3["date"].unique().tolist())[:9],
            "f3_dates_second_half": sorted(f3["date"].unique().tolist())[9:],
        },
        "source_paths": {
            "historical_pts": str(HIST_PTS),
            "historical_tpm": str(HIST_TPM),
            "box_history_priors": str(BOX_HIST),
            "f3_quote_time_log_glob": QUOTE_GLOB,
            "f3_results_jsonl": str(RESULTS_JSONL),
            "f3_box": str(BOX),
        },
        "guardrails": {
            "sqlite_opened": False,
            "fs_parlay_legs_used": False,
            "translated_main_fair_rows_used": 0,
        },
    }
    with open(IN_DIR / "meta.json", "w") as fh:
        json.dump(meta, fh, indent=2)
    log(f"wrote inputs to {IN_DIR}: hist={len(hist):,} rows, f3={len(f3):,} rows")


if __name__ == "__main__":
    main()
