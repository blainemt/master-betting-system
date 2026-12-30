#!/usr/bin/env python3
"""FBQ-FS-20261229-1353-0073: Same-player NBA points + threes joint overs.

Local lightweight prep (bounded memory): builds compact input parquets for the
Agent37 compute job. New versus prior same-topic runs: adds strictly-prior
box-derived pregame context features and market-only features for conditional
dependence tests.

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
WORK = OUTDIR / "fbq_fs_20261229_1353_0073_work"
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
    main["near_miss_missed_over"] = (
        ((main["line_pts"] - main["actual_pts"]) == 0.5) |
        ((main["line_tpm"] - main["actual_tpm"]) == 0.5)
    )
    main["spr_pts"] = np.nan
    main["spr_tpm"] = np.nan
    main["minutes_pts"] = np.nan
    main["minutes_tpm"] = np.nan
    log(f"historic main pairs={len(main):,}, by season={main.groupby('season').size().to_dict()}, "
        f"adj lower both={int(main.has_adj_lower_both.sum()):,}, "
        f"adj upper both={int(main.has_adj_upper_both.sum()):,}, near-miss any={int(main.near_miss_any.sum()):,}")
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


def build_f3(q):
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
    main["near_miss_missed_over"] = (
        ((main["line_pts"] - main["actual_pts"]) == 0.5) |
        ((main["line_tpm"] - main["actual_tpm"]) == 0.5)
    )
    for c in ["prior_m10_pts", "prior_m10_tpm", "prior_m10_min", "prior_starter_rate10",
              "prior_n_games", "rest_days"]:
        main[c] = np.nan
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
    q, cov = extract_f3_quotes()
    f3, f3stats = build_f3(q)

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
        "study": "FBQ-FS-20261229-1353-0073",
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
