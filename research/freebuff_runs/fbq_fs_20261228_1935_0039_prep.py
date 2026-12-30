#!/usr/bin/env python3
"""FBQ-FS-20261228-1935-0039 — prop_markets_alt_lines (ALL sports) prep.

Local lightweight prep only (bounded memory, <512 MB): builds compact parquet
inputs for the Agent37 compute job.

Research only. Reads derived files only; no SQLite opened; no bets/APIs;
no live code edits; no git commit/push. All data used <= 2026-12-26.

Inputs
- Historical player-prop alt-line ladders: data/projection_cache/*_scored.pkl
  (NBA pts/reb/ast/tpm, NHL pts/sog, NFL rec_yards/rec/rush_yds). Each file has
  the modal main line + alternate (alt) rungs per player-game-market, with
  real-vig consensus over/under decimal odds and graded outcomes.
- F3 Dec-2026 real Kalshi prop quotes: research/model_continuous/quote_time_log
  /log/snap_*.parquet (NBA 4 prop series + NHL points) + results.jsonl.
- F3 box-score cross-check: batch19_box.parquet (NBA) + nhl_box_player_games
  (NHL) already colocated in research/runpod_gpu/batch18_build/data/.

Outputs (work/inputs/)
- hist_alt_panel.parquet : rung-level historical prop alt-line ladder
- f3_alt_panel.parquet   : rung-level Dec-2026 real Kalshi prop ladder
- coverage_audit.json    : CoS-064 F3 coverage gate
- meta.json              : provenance / checks
"""
from __future__ import annotations

import glob
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUTDIR = ROOT / "research/freebuff_runs"
WORK = OUTDIR / "fbq_fs_20261228_1935_0039_work"
IN_DIR = WORK / "inputs"
IN_DIR.mkdir(parents=True, exist_ok=True)

CACHE = ROOT / "data/projection_cache"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
BOX_NBA = OUTDIR / "fbq_fs_20261228_0809_0009_work/inputs/batch19_box.parquet"
BOX_NHL = ROOT / "research/runpod_gpu/batch18_build/data/nhl_box_player_games.parquet"

MAX_DATE = "2026-12-26"
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
T0 = time.time()

# (file stem, sport, market)
HIST_SPECS = [
    ("nba_points", "NBA", "pts"),
    ("nba_rebounds", "NBA", "reb"),
    ("nba_assists", "NBA", "ast"),
    ("nba_threes", "NBA", "tpm"),
    ("nhl_points", "NHL", "pts"),
    ("nhl_sog", "NHL", "sog"),
    ("nfl_receiving_yards", "NFL", "rec_yds"),
    ("nfl_receptions", "NFL", "rec"),
    ("nfl_rushing_yards", "NFL", "rush_yds"),
]

F3_SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "pts"),
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def season_of(date_s: str) -> str:
    y = int(date_s[:4])
    m = int(date_s[5:7])
    if m >= 7:
        return f"{y}-{str(y + 1)[-2:]}"
    return f"{y - 1}-{str(y)[-2:]}"


# ---------------------------------------------------------------------------
# historical alt-line ladder
# ---------------------------------------------------------------------------
def build_hist():
    parts = []
    issues = {}
    for stem, sport, market in HIST_SPECS:
        p = CACHE / f"{stem}_scored.pkl"
        if not p.exists():
            issues[f"{stem}_missing"] = True
            continue
        df = pd.read_pickle(p)
        keep = ["gid", "pid", "player", "market", "line", "modal", "market_p",
                "over_decimal", "under_decimal", "actual", "y", "date", "books"]
        keep = [c for c in keep if c in df.columns]
        df = df[keep].copy()
        for c in ["line", "market_p", "over_decimal", "under_decimal", "actual", "y", "modal"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["date"] = df["date"].astype(str)
        n0 = len(df)
        df = df[df["date"] <= MAX_DATE].copy()
        # binary outcome consistency
        mism = int((df["y"].astype(float) != (df["actual"] > df["line"]).astype(float)).sum())
        issues[f"{stem}_y_mismatch"] = mism
        # keep only half-integer lines (no push ambiguity)
        half = ((df["line"] * 2).round().astype(int) % 2 == 1) & np.isfinite(df["line"])
        n_int = int((~half).sum())
        df = df[half].copy()
        issues[f"{stem}_dropped_nonhalf_lines"] = n_int
        # valid prices / fair
        ok = (df["market_p"].between(1e-4, 1 - 1e-4)
              & (df["over_decimal"] > 1.0) & (df["under_decimal"] > 1.0)
              & np.isfinite(df["over_decimal"]) & np.isfinite(df["under_decimal"])
              & df["y"].isin([0, 1]))
        n_bad = int((~ok).sum())
        df = df[ok].copy()
        issues[f"{stem}_dropped_bad_price"] = n_bad

        # main line per player-game-market = modal row
        modal = df[df["modal"] == 1][["gid", "pid", "market", "line"]]
        modal = modal.rename(columns={"line": "main_line"})
        # in case of duplicate modal rows, take median
        modal = modal.groupby(["gid", "pid", "market"], as_index=False)["main_line"].first()
        df = df.merge(modal, on=["gid", "pid", "market"], how="left")
        issues[f"{stem}_pairs_no_main"] = int(df["main_line"].isna().sum())
        df = df[df["main_line"].notna()].copy()

        df["offset"] = (df["line"] - df["main_line"]).round(3)
        df["abs_off"] = df["offset"].abs()
        # rung bucket relative to main line per player-game-market
        minoff = (df[df["abs_off"] > 0].groupby(["gid", "pid", "market"], as_index=False)["abs_off"]
                  .min().rename(columns={"abs_off": "min_alt_off"}))
        df = df.merge(minoff, on=["gid", "pid", "market"], how="left")

        def bucket(row):
            if row["abs_off"] == 0:
                return "main"
            if np.isfinite(row["min_alt_off"]) and abs(row["abs_off"] - row["min_alt_off"]) < 1e-6:
                return "near"
            return "far"

        df["rung_bucket"] = df.apply(bucket, axis=1)
        df["sign"] = np.where(df["offset"] < 0, "lower", np.where(df["offset"] > 0, "higher", "main"))
        df["ask_yes"] = (1.0 / df["over_decimal"]).clip(0.0001, 0.9999)
        df["ask_no"] = (1.0 / df["under_decimal"]).clip(0.0001, 0.9999)
        df["fair_yes"] = df["market_p"].clip(1e-4, 1 - 1e-4)
        df["y_yes"] = df["y"].astype(float)
        df["season"] = df["date"].map(season_of)
        df["sport"] = sport
        df["market"] = market
        df["src"] = "hist"
        df["player"] = df.get("player", "").astype(str) if "player" in df.columns else ""
        df["books"] = df["books"] if "books" in df.columns else np.nan
        out = df[["src", "sport", "market", "gid", "pid", "player", "date", "season",
                  "line", "main_line", "offset", "rung_bucket", "sign",
                  "ask_yes", "ask_no", "fair_yes", "y_yes", "actual", "books"]].copy()
        parts.append(out)
        log(f"hist {stem}: rows={len(out):,} (in {n0:,}) alt={int((out.offset!=0).sum()):,} "
            f"pairs={out.groupby(['gid','pid','market']).ngroups:,} "
            f"buckets={out.rung_bucket.value_counts().to_dict()}")
        del df, out

    hist = pd.concat(parts, ignore_index=True)
    hist["gid"] = hist["gid"].astype(str)
    hist["pid"] = hist["pid"].astype(str)
    hist.to_parquet(IN_DIR / "hist_alt_panel.parquet", index=False)
    log(f"wrote hist_alt_panel.parquet rows={len(hist):,} dates={hist.date.nunique()} "
        f"span={hist.date.min()}..{hist.date.max()} gids={hist.gid.nunique()}")
    return hist, issues


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi prop ladder
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    rows = 0
    dec = 0
    dts = set()
    tickers = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                s = str(o.get("settled", ""))
                if s.startswith("2026-12"):
                    dec += 1
                    dts.add(s[:10])
                    tickers.add(t)
                if t:
                    res[t] = int(o["result"] == "yes")
    return res, {"results_rows": rows, "dec2026_finalized": dec,
                 "dec2026_settled_dates": len(dts), "dec2026_unique_tickers": len(tickers)}


def build_f3():
    import duckdb

    res, res_summary = load_results()
    log(f"results: {res_summary}")

    files = sorted(glob.glob(QUOTE_GLOB))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect(config={"memory_limit": "300MB", "threads": 1})

    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame
    """).fetchdf().iloc[0].to_dict()

    series_list = "('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')"
    q = f"""
      WITH b AS (
        SELECT ticker, series, sport, player, team, game_key, game_id, line,
               side, yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
               snapshot_ts_utc, game_start_utc,
               CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
               row_number() OVER (
                   PARTITION BY ticker
                   ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC
               ) rn
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN {series_list} AND pregame AND ask_valid
          AND lower(side) = 'yes'
          AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE(rn) FROM b WHERE rn = 1
    """
    qdf = con.execute(q).fetchdf()
    con.close()
    log(f"F3 prop quote rows (latest pregame, side=yes): {len(qdf):,}")

    qdf["slate_date"] = pd.to_datetime(qdf["slate_date"]).dt.strftime("%Y-%m-%d")
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["yes_ask"] = qdf["yes_ask"].round(4)
    qdf["no_ask"] = qdf["no_ask"].round(4)
    qdf["yes_bid"] = qdf["yes_bid"].round(4)
    qdf["no_bid"] = qdf["no_bid"].round(4)
    qdf["spr_yes"] = qdf["yes_ask"] - qdf["yes_bid"]
    qdf["spr_no"] = qdf["no_ask"] - qdf["no_bid"]

    n_paired_raw = len(qdf)
    ok = (qdf["yes_ask"].between(0.05, 0.95) & qdf["no_ask"].between(0.05, 0.95)
          & (qdf["yes_bid"] >= 0.01) & (qdf["no_bid"] >= 0.01)
          & (qdf["spr_yes"] >= -1e-9) & (qdf["spr_yes"] <= SPREAD_MAX + 1e-9)
          & (qdf["spr_no"] >= -1e-9) & (qdf["spr_no"] <= SPREAD_MAX + 1e-9))
    qdf = qdf[ok].copy()
    log(f"F3 prop rows after spreads/asks filter: {len(qdf):,}")

    qdf["result_yes"] = qdf["ticker"].map(res)
    qdf = qdf[qdf["result_yes"].notna()].copy()
    qdf["result_yes"] = qdf["result_yes"].astype(int)

    qdf = qdf[(qdf["slate_date"] >= "2026-12-03") & (qdf["slate_date"] <= MAX_DATE)
              & (~qdf["slate_date"].str[5:10].isin(BAD_MMDD))].copy()

    qdf["market"] = qdf["series"].map(lambda s: F3_SERIES_MAP[s][1])
    qdf["sport"] = qdf["series"].map(lambda s: F3_SERIES_MAP[s][0])
    qdf["yes_mid"] = (qdf["yes_bid"] + qdf["yes_ask"]) / 2.0
    qdf["no_mid"] = (qdf["no_bid"] + qdf["no_ask"]) / 2.0
    qdf["mid_yes"] = 0.5 * (qdf["yes_mid"] + (1.0 - qdf["no_mid"]))
    qdf["fair_yes"] = (qdf["yes_ask"] / (qdf["yes_ask"] + qdf["no_ask"])).clip(1e-4, 1 - 1e-4)

    # ladder: group per (game_id, player, series)
    qdf["grp_key"] = (qdf["game_id"].astype(str) + "|" + qdf["player"].astype(str).str.strip().str.lower()
                      + "|" + qdf["series"].astype(str))
    # main line = rung with |mid_yes - 0.5| minimum per group (tie: lower line)
    qdf["mid_dist"] = (qdf["mid_yes"] - 0.5).abs()
    qdf = qdf.sort_values(["grp_key", "mid_dist", "line"])
    main = qdf.groupby("grp_key", as_index=False).first()[["grp_key", "line"]].rename(columns={"line": "main_line"})
    qdf = qdf.merge(main, on="grp_key", how="left")
    qdf["offset"] = (qdf["line"] - qdf["main_line"]).round(3)
    qdf["abs_off"] = qdf["offset"].abs()
    minoff = (qdf[qdf["abs_off"] > 0].groupby("grp_key", as_index=False)["abs_off"]
              .min().rename(columns={"abs_off": "min_alt_off"}))
    qdf = qdf.merge(minoff, on="grp_key", how="left")

    def bucket(row):
        if row["abs_off"] == 0:
            return "main"
        if np.isfinite(row["min_alt_off"]) and abs(row["abs_off"] - row["min_alt_off"]) < 1e-6:
            return "near"
        return "far"

    qdf["rung_bucket"] = qdf.apply(bucket, axis=1)
    qdf["sign"] = np.where(qdf["offset"] < 0, "lower", np.where(qdf["offset"] > 0, "higher", "main"))

    # cross-check settlement vs box score (NBA + NHL)
    checks = {}
    try:
        b = pd.read_parquet(BOX_NBA)
        b = b[["game_id", "date", "player", "dnp", "minutes", "pts", "reb", "ast", "tpm"]].copy()
        b["game_id"] = b["game_id"].astype(str)
        b["date"] = b["date"].astype(str)
        b["player"] = b["player"].astype(str).str.strip().str.lower()
        b = b[(b["dnp"] != True)]
        stat_col = {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"}
        qn = qdf[qdf["sport"] == "NBA"].copy()
        qn["game_id"] = qn["game_id"].astype(str)
        qn["player"] = qn["player"].astype(str).str.strip().str.lower()
        qn["stat"] = qn["market"].map(stat_col)
        # merge on game_id+player+date
        b_long = b.melt(id_vars=["game_id", "date", "player"], value_vars=list(set(stat_col.values())),
                        var_name="stat", value_name="actual")
        m = qn.merge(b_long, on=["game_id", "date", "player", "stat"], how="left")
        matched = m["actual"].notna()
        agree = (m.loc[matched, "result_yes"] == (m.loc[matched, "actual"] > m.loc[matched, "line"]).astype(int))
        checks["nba_box_matched"] = int(matched.sum())
        checks["nba_box_agree_rate"] = float(agree.mean()) if matched.sum() else None
        checks["nba_box_unmatched"] = int((~matched).sum())
    except Exception as e:
        checks["nba_box_error"] = str(e)
    try:
        b = pd.read_parquet(BOX_NHL)
        b = b[["game_id", "date", "player", "pts", "sog"]].copy()
        b["game_id"] = b["game_id"].astype(str)
        b["date"] = b["date"].astype(str)
        b["player"] = b["player"].astype(str).str.strip().str.lower()
        stat_col = {"pts": "pts", "sog": "sog"}
        qn = qdf[qdf["sport"] == "NHL"].copy()
        qn["game_id"] = qn["game_id"].astype(str)
        qn["player"] = qn["player"].astype(str).str.strip().str.lower()
        qn["stat"] = qn["market"].map(stat_col)
        b_long = b.melt(id_vars=["game_id", "date", "player"], value_vars=list(set(stat_col.values())),
                        var_name="stat", value_name="actual")
        m = qn.merge(b_long, on=["game_id", "date", "player", "stat"], how="left")
        matched = m["actual"].notna()
        agree = (m.loc[matched, "result_yes"] == (m.loc[matched, "actual"] > m.loc[matched, "line"]).astype(int))
        checks["nhl_box_matched"] = int(matched.sum())
        checks["nhl_box_agree_rate"] = float(agree.mean()) if matched.sum() else None
        checks["nhl_box_unmatched"] = int((~matched).sum())
    except Exception as e:
        checks["nhl_box_error"] = str(e)

    out = qdf[["ticker", "series", "sport", "market", "game_id", "grp_key", "player", "team",
               "slate_date", "line", "main_line", "offset", "rung_bucket", "sign",
               "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "fair_yes",
               "result_yes", "minutes_to_tip", "snapshot_ts_utc"]].copy()
    out = out.rename(columns={"slate_date": "date", "result_yes": "y_yes",
                              "yes_ask": "ask_yes", "no_ask": "ask_no"})
    out["fair_yes"] = out["fair_yes"].astype(float)
    out["y_yes"] = out["y_yes"].astype(float)
    out["src"] = "f3"
    out["season"] = "2026-27"
    out.to_parquet(IN_DIR / "f3_alt_panel.parquet", index=False)

    cov = {
        "quote_files": len(files),
        "pregame_rows": int(qcov["rows"]),
        "unique_legs": int(qcov["legs"]),
        "et_dates": int(qcov["et_dates"]),
        "et_min": str(qcov["d0"])[:10],
        "et_max": str(qcov["d1"])[:10],
        "multi_date_gate_15dates_23klegs": bool(int(qcov["et_dates"]) >= 15
                                               and int(qcov["legs"]) >= 23000
                                               and res_summary["dec2026_finalized"] >= 23000),
        "results": res_summary,
        "date_definition": "game_start_utc converted to America/New_York before ET date grouping",
        "f3_prop_quote_rows_latest_pregame": int(n_paired_raw),
        "f3_prop_rows_valid": int(len(out)),
        "f3_prop_tickers": int(out["ticker"].nunique()),
        "f3_prop_dates": int(out["date"].nunique()),
        "f3_prop_date_min": str(out["date"].min()) if len(out) else None,
        "f3_prop_date_max": str(out["date"].max()) if len(out) else None,
        "f3_prop_games": int(out["game_id"].nunique()),
        "f3_prop_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in out.groupby(["sport", "market"]).agg(
            rows=("ticker", "size"), tickers=("ticker", "nunique")).to_dict("index").items()},
        "f3_prop_buckets": out["rung_bucket"].value_counts().to_dict(),
        "box_crosscheck": checks,
        "max_date_filter": MAX_DATE,
    }
    with open(IN_DIR / "coverage_audit.json", "w") as fh:
        json.dump(cov, fh, indent=2)
    log(f"F3 panel: rows={len(out):,} tickers={out.ticker.nunique():,} dates={out.date.nunique()} "
        f"span={out.date.min()}..{out.date.max()} buckets={out.rung_bucket.value_counts().to_dict()}")
    log(f"box crosscheck: {checks}")
    return out, cov


def main():
    hist, issues = build_hist()
    f3, cov = build_f3()
    meta = {
        "study": "FBQ-FS-20261228-1935-0039",
        "family": "prop_markets_alt_lines",
        "max_date_used": MAX_DATE,
        "hist_rows": int(len(hist)),
        "hist_alt_rows": int((hist["offset"] != 0).sum()),
        "hist_pairs": int(hist.groupby(["gid", "pid", "market"]).ngroups),
        "hist_dates": int(hist["date"].nunique()),
        "hist_date_min": str(hist["date"].min()),
        "hist_date_max": str(hist["date"].max()),
        "hist_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in hist.groupby(["sport", "market"]).agg(
            rows=("line", "size"), alt=("offset", lambda s: int((s != 0).sum()))).to_dict("index").items()},
        "hist_buckets": hist["rung_bucket"].value_counts().to_dict(),
        "hist_seasons": hist.groupby("seasons")["date"].size().to_dict() if "seasons" in hist else
                        hist.groupby("season")["date"].size().to_dict(),
        "issues": issues,
        "f3_rows": int(len(f3)),
        "f3_buckets": f3["rung_bucket"].value_counts().to_dict(),
        "f3_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in f3.groupby(["sport", "market"]).agg(
            rows=("ticker", "size"), tickers=("ticker", "nunique")).to_dict("index").items()},
        "f3_games": int(f3["game_id"].nunique()),
        "f3_dates": int(f3["date"].nunique()),
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "real_vig_consensus_hist_only": True,
            "real_kalshi_asks_f3_only": True,
            "et_slate_date_joins": True,
            "max_date": MAX_DATE,
        },
    }
    with open(IN_DIR / "meta.json", "w") as fh:
        json.dump(meta, fh, indent=2)
    log("prep done")


if __name__ == "__main__":
    main()
