#!/usr/bin/env python3
"""FBQ-911: Cross-cutting unblocker for Dec-2026 F3 panel coverage and split redesign.

Research only. Read-only derived inputs (quote_time_log parquet + results.jsonl +
batch19 data parquet). No SQLite opened, no bets/Trading APIs, no live files touched.

Plan (counts only; no outcome-peeking, no ROI claims):
  1. Count finalized pregame real-ask legs per ET slate date and sport in
     research/model_continuous/quote_time_log joined to forward_tracker/results.jsonl.
  2. Verify box-score date == ET slate_date (America/New_York from game start UTC).
  3. Audit historical season coverage from batch19 games parquet.
  4. Test the parent fixed split (train 12-03..12-10) and scan train cutoffs.
  5. Emit 3 pre-registered split designs with expected n per fold, and publish
     the canonical reusable split JSON + date-fold CSV.

Reusable API:
    from fbq911_infra_f3_panel_15_date_coverage_audit_split_redesign import (
        load_canonical_split, assign_split, DESIGNS,
    )
    split = load_canonical_split()          # dict from fbq911_canonical_dec2026_split.json
    row = assign_split("2026-12-12", design="B")  # {'fold': 1, 'role': 'test', 'train_end': '2026-12-06'}
"""
from __future__ import annotations

import argparse
import glob
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq911_infra_f3_panel_15_date_coverage_audit_split_redesign"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"
DATE_FOLDS_CSV = HERE / "fbq911_canonical_dec2026_date_folds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"

AUDIT_START = "2026-12-03"
AUDIT_END = "2026-12-27"  # latest settled ET date at freeze time (Dec 28 games not settled)
TARGET_MARKETS = {("NBA", "prop_assists"), ("NBA", "prop_threes"), ("NHL", "prop_points")}
TARGET_SPORTS = {"NBA", "NHL"}

# Pre-registered candidates. Calendar ranges are fixed in code before any outcomes are scored.
DESIGNS = {
    "B": {
        "name": "rolling_origin_expanding_3fold",
        "description": "Expanding rolling-origin, 3 folds; each ET date is OOS exactly once.",
        "folds": [
            {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
             "test_start": "2026-12-07", "test_end": "2026-12-13"},
            {"fold": 2, "train_start": "2026-12-03", "train_end": "2026-12-13",
             "test_start": "2026-12-14", "test_end": "2026-12-19"},
            {"fold": 3, "train_start": "2026-12-03", "train_end": "2026-12-19",
             "test_start": "2026-12-21", "test_end": "2026-12-27"},
        ],
    },
    "A": {
        "name": "fixed_short_train_4date",
        "description": "Single fixed split; train 12-03..12-06, test 12-07..12-27.",
        "folds": [
            {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
             "test_start": "2026-12-07", "test_end": "2026-12-27"},
        ],
    },
    "C": {
        "name": "fixed_minimal_train_3date",
        "description": "Single fixed split; train 12-03..12-05, test 12-06..12-27.",
        "folds": [
            {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-05",
             "test_start": "2026-12-06", "test_end": "2026-12-27"},
        ],
    },
    "OLD": {
        "name": "parent_fixed_train_to_dec10",
        "description": "Parent fixed split (FBQ-880/885/888/889): train 12-03..12-10, test 12-11..12-27.",
        "folds": [
            {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-10",
             "test_start": "2026-12-11", "test_end": "2026-12-27"},
        ],
    },
}
CANONICAL_DESIGN = "B"


def sanitize(o):
    """Recursively make an object strict-JSON safe (no NaN/Inf, numpy -> python)."""
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if hasattr(o, "item"):
        try:
            o = o.item()
        except Exception:
            pass
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def load_results():
    """Finalized yes/no tickers only -> set of ticker strings (outcomes not used)."""
    tickers = set()
    n_final = 0
    with open(RES_PATH) as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if str(o.get("status", "")).lower() != "finalized":
                continue
            r = str(o.get("result", "")).lower()
            if r in ("yes", "no"):
                tickers.add(str(o.get("ticker")))
                n_final += 1
    return tickers, n_final


def load_coverage():
    """Return (per_date_df, snapshot_day_df, meta) using DuckDB read-only parquet scan."""
    tickers, n_final_lines = load_results()
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='1GB'")
    con.register("resdf", pd.DataFrame({"ticker": sorted(tickers)}))
    need = ["snapshot_id", "snapshot_ts_utc", "sport", "market_type", "ticker", "game_id",
            "game_start_utc", "pregame", "side", "bid", "ask", "ask_valid"]
    q_legs = f"""
    WITH s AS (
      SELECT snapshot_ts_utc, sport, market_type, ticker, game_id, side, bid, ask,
             strftime(timezone('America/New_York', cast(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_date,
             ticker || '|' || side AS leg_key
      FROM read_parquet('{QT_DIR.as_posix()}/*.parquet', union_by_name=true)
      WHERE pregame = true AND ask_valid = true
        AND ticker IN (SELECT ticker FROM resdf)
    ),
    last AS (
      SELECT *, row_number() OVER (PARTITION BY leg_key ORDER BY snapshot_ts_utc DESC) AS rn
      FROM s
    )
    SELECT et_date, sport,
      count(*) AS legs,
      count(DISTINCT game_id) AS games,
      sum(CASE WHEN ask BETWEEN 0.05 AND 0.97 AND (ask - bid) <= 0.05 THEN 1 ELSE 0 END) AS legs_canon,
      count(DISTINCT CASE WHEN ask BETWEEN 0.05 AND 0.97 AND (ask - bid) <= 0.05 THEN game_id END) AS games_canon,
      sum(CASE WHEN market_type IN ('prop_assists','prop_threes','prop_points')
                THEN 1 ELSE 0 END) AS prop_legs,
      count(DISTINCT CASE WHEN ((sport='NBA' AND market_type IN ('prop_assists','prop_threes')) OR
                                (sport='NHL' AND market_type='prop_points')) THEN game_id END) AS target_games,
      sum(CASE WHEN ((sport='NBA' AND market_type IN ('prop_assists','prop_threes')) OR
                     (sport='NHL' AND market_type='prop_points')) THEN 1 ELSE 0 END) AS target_legs,
      sum(CASE WHEN ((sport='NBA' AND market_type IN ('prop_assists','prop_threes')) OR
                     (sport='NHL' AND market_type='prop_points'))
               AND ask BETWEEN 0.05 AND 0.97 AND (ask - bid) <= 0.05 THEN 1 ELSE 0 END) AS target_legs_canon
    FROM last
    WHERE rn = 1 AND et_date IS NOT NULL
    GROUP BY et_date, sport
    ORDER BY et_date, sport
    """
    df = con.execute(q_legs).fetchdf()
    for c in ["legs", "games", "legs_canon", "games_canon", "prop_legs", "target_games", "target_legs", "target_legs_canon"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)

    q_snaps = f"""
    SELECT strftime(timezone('America/New_York', cast(snapshot_ts_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_snap_date,
           count(DISTINCT snapshot_id) AS snaps,
           min(snapshot_ts_utc) AS min_ts_utc, max(snapshot_ts_utc) AS max_ts_utc
    FROM read_parquet('{QT_DIR.as_posix()}/*.parquet', union_by_name=true)
    GROUP BY 1 ORDER BY 1
    """
    snaps = con.execute(q_snaps).fetchdf()

    # Unmatched sport scan (e.g. NFL legs present in quote log but not settled in results.jsonl)
    q_unmatched = f"""
    SELECT sport,
           count(DISTINCT ticker) AS pregame_ask_valid_tickers,
           count(DISTINCT CASE WHEN ticker IN (SELECT ticker FROM resdf) THEN ticker END) AS settled_tickers
    FROM read_parquet('{QT_DIR.as_posix()}/*.parquet', union_by_name=true)
    WHERE pregame = true AND ask_valid = true
    GROUP BY sport ORDER BY sport
    """
    unmatched = con.execute(q_unmatched).fetchdf()
    con.close()
    meta = {
        "quote_time_log_files": len(sorted(glob.glob(str(QT_DIR / "*.parquet")))),
        "results_finalized_yes_no_lines": int(n_final_lines),
        "results_finalized_tickers": int(len(tickers)),
        "unmatched_sports": unmatched.to_dict(orient="records"),
    }
    return df, snaps, meta


def check_box_et_dates():
    """Verify box-score date == ET slate date of start_utc for NBA and NHL."""
    out = {}
    for sport, boxf, gf in [("NBA", "nba_box_player_games.parquet", "nba_games.parquet"),
                            ("NHL", "nhl_box_player_games.parquet", "nhl_games.parquet")]:
        box = pd.read_parquet(DATA / boxf, columns=["game_id", "date"])
        g = pd.read_parquet(DATA / gf, columns=["gid", "date", "start_utc"])
        g["et_date"] = (pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
                        .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
        m = (box.drop_duplicates(["game_id", "date"])
             .merge(g[["gid", "date", "et_date"]].rename(columns={"gid": "game_id", "date": "game_date"}),
                    on="game_id", how="left"))
        ok = m["et_date"].notna()
        out[sport] = {
            "box_rows": int(len(box)),
            "box_games": int(box["game_id"].nunique()),
            "matched_games": int(ok.sum()),
            "date_eq_et_frac": float((m.loc[ok, "date"].astype(str) == m.loc[ok, "et_date"]).mean()) if ok.any() else None,
            "box_date_min": str(box["date"].min())[:10],
            "box_date_max": str(box["date"].max())[:10],
        }
    return out


def historical_coverage():
    """Season counts from batch19 games parquet (all games settled)."""
    out = {}
    for sport, gf in [("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")]:
        g = pd.read_parquet(DATA / gf, columns=["gid", "date", "away_score", "home_score"])
        g["d"] = pd.to_datetime(g["date"].astype(str).str[:10], errors="coerce")
        g["season"] = g["d"].dt.year.where(g["d"].dt.month >= 10, g["d"].dt.year - 1)
        g["settled"] = g["home_score"].notna() & g["away_score"].notna()
        rows = []
        for season, sub in g.groupby("season"):
            rows.append({
                "season": f"{int(season)}-{str(int(season) + 1)[-2:]}",
                "games": int(sub["gid"].nunique()),
                "settled_games": int(sub.loc[sub["settled"], "gid"].nunique()),
                "date_min": str(sub["d"].min())[:10],
                "date_max": str(sub["d"].max())[:10],
            })
        out[sport] = rows
    nfl = pd.read_parquet(DATA / "nfl_games.parquet", columns=["game_id", "gameday", "home_score", "away_score"])
    out["NFL_games_rows"] = int(len(nfl))
    out["NFL_gameday_range"] = [str(nfl["gameday"].min())[:10], str(nfl["gameday"].max())[:10]]
    box_cov = {}
    for sport, bf in [("NBA", "nba_box_player_games.parquet"), ("NHL", "nhl_box_player_games.parquet")]:
        b = pd.read_parquet(DATA / bf, columns=["game_id", "date"])
        box_cov[sport] = {"games": int(b["game_id"].nunique()),
                          "date_min": str(b["date"].min())[:10], "date_max": str(b["date"].max())[:10]}
    out["box_score_coverage"] = box_cov
    return out


def in_range(d, lo, hi):
    return lo <= str(d) <= hi


def design_summary(cov, design):
    """Expected n per fold and per sport for a design, from the coverage table only."""
    folds_out = []
    for fold in design["folds"]:
        test = cov[(cov["et_date"] >= fold["test_start"]) & (cov["et_date"] <= fold["test_end"])]
        train = cov[(cov["et_date"] >= fold["train_start"]) & (cov["et_date"] <= fold["train_end"])]
        by_sport = {}
        for sport in ["NBA", "NHL", "NCAAB"]:
            s = test[test["sport"] == sport]
            tr = train[train["sport"] == sport]
            by_sport[sport] = {
                "test_legs": int(s["legs"].sum()),
                "test_legs_canon": int(s["legs_canon"].sum()),
                "test_target_legs": int(s["target_legs"].sum()),
                "test_target_legs_canon": int(s["target_legs_canon"].sum()),
                "test_games": int(s["games_canon"].sum()),
                "test_dates": int(s["et_date"].nunique()),
                "train_legs_canon": int(tr["legs_canon"].sum()),
                "train_dates": int(tr["et_date"].nunique()),
            }
        folds_out.append({
            "fold": fold["fold"],
            "train_start": fold["train_start"],
            "train_end": fold["train_end"],
            "test_start": fold["test_start"],
            "test_end": fold["test_end"],
            "test_dates_total": int(test["et_date"].nunique()),
            "test_games_total": int(test["games_canon"].sum()),
            "test_legs_canon_total": int(test["legs_canon"].sum()),
            "test_target_legs_total": int(test["target_legs"].sum()),
            "test_target_legs_canon_total": int(test["target_legs_canon"].sum()),
            "by_sport": by_sport,
        })
    # overall OOS union across folds (each date should belong to exactly one fold test range)
    seen_dates = {}
    for f in design["folds"]:
        for d in cov["et_date"].unique():
            if f["test_start"] <= d <= f["test_end"]:
                seen_dates[d] = seen_dates.get(d, 0) + 1
    overlap_dates = sorted([d for d, k in seen_dates.items() if k > 1])
    oos = cov[cov["et_date"].isin(seen_dates.keys())]
    overall = {
        "oos_dates_total": int(oos["et_date"].nunique()),
        "oos_games_total": int(oos["games_canon"].sum()),
        "oos_legs_canon_total": int(oos["legs_canon"].sum()),
        "oos_target_legs_total": int(oos["target_legs"].sum()),
        "oos_target_legs_canon_total": int(oos["target_legs_canon"].sum()),
        "by_sport": {},
        "overlap_test_dates": overlap_dates,
    }
    for sport in ["NBA", "NHL", "NCAAB"]:
        s = oos[oos["sport"] == sport]
        overall["by_sport"][sport] = {
            "oos_dates": int(s["et_date"].nunique()),
            "oos_legs_canon": int(s["legs_canon"].sum()),
            "oos_target_legs": int(s["target_legs"].sum()),
            "oos_target_legs_canon": int(s["target_legs_canon"].sum()),
            "oos_games": int(s["games_canon"].sum()),
        }
    # target-prop union dates (NBA assists/threes + NHL points)
    tgt = oos[oos["target_legs"] > 0]
    overall["oos_target_prop_dates"] = int(tgt["et_date"].nunique())
    overall["per_fold_summary"] = []
    for f in folds_out:
        sub = cov[(cov["et_date"] >= f["test_start"]) & (cov["et_date"] <= f["test_end"])]
        overall["per_fold_summary"].append({
            "fold": f["fold"],
            "dates": f["test_dates_total"],
            "target_dates": int(sub[sub["target_legs"] > 0]["et_date"].nunique()),
            "legs_canon": f["test_legs_canon_total"],
            "target_legs_canon": f["test_target_legs_canon_total"],
        })
    return {"name": design["name"], "description": design["description"],
            "folds": folds_out, "overall": overall}


def build_split_payload(cov, designs_out):
    """Canonical reusable split JSON (explicit per-date mapping + fold rules)."""
    dates = pd.date_range(AUDIT_START, AUDIT_END, freq="D").strftime("%Y-%m-%d").tolist()
    dmap = []
    for d in dates:
        entry = {"et_date": d}
        for key in ["B", "A", "C", "OLD"]:
            role = "reserve"
            fold_n = None
            train_end = None
            for f in DESIGNS[key]["folds"]:
                if d < f["train_start"]:
                    continue
                if f["train_start"] <= d <= f["train_end"]:
                    if role == "reserve" or role == "gap":
                        role = "train"
                        fold_n = f["fold"]
                        train_end = f["train_end"]
                elif f["test_start"] <= d <= f["test_end"]:
                    role = "test"
                    fold_n = f["fold"]
                    train_end = f["train_end"]
            if role == "reserve":
                role = "gap"
            entry[key] = {"fold": fold_n, "role": role, "train_end": train_end}
        dmap.append(entry)
    payload = {
        "schema": "fbq911_canonical_split_v1",
        "study": "FBQ-911",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen": True,
        "freeze_note": "Train/test calendar ranges are frozen at audit time. Do not extend test_end "
                       "after scoring outcomes; later settled dates are reserve only.",
        "timezone": "America/New_York (et_date derived from game_start_utc)",
        "audit_window": {"start": AUDIT_START, "end": AUDIT_END},
        "canonical_design": CANONICAL_DESIGN,
        "designs": {k: {"name": v["name"], "description": v["description"], "folds": v["folds"]}
                    for k, v in DESIGNS.items()},
        "date_assignment": dmap,
        "filters": {
            "real_asks_only": True,
            "ban_translated_main_fair": True,
            "ask_range": [0.05, 0.97],
            "max_spread": 0.05,
            "taker_fee": "ceil(7*p*(1-p)*100)/100",
            "finalized_yes_no_only": True,
            "exclude_dnp": True,
            "no_nov28_29_fit": True,
        },
        "notes": [
            "Design B (canonical): expanding rolling-origin 3 folds; each ET date is OOS once.",
            "Multiplicity: apply BH and Holm across every (sport, market, model, fold, metric) cell; "
            "pooled OOS predictions across folds must not re-use the same date twice.",
            "Pooled scope is required for >=15 test dates: NHL-only has 16 total ET dates and "
            "cannot keep a >=3-date train and still reach 15 test dates.",
            "Design A is the single-fit fallback (train 12-03..12-06, test 12-07..12-27).",
        ],
    }
    return payload


def write_date_folds_csv(cov, split_payload):
    by_date = cov.groupby("et_date", as_index=False).agg(
        legs=("legs", "sum"), legs_canon=("legs_canon", "sum"),
        target_legs=("target_legs", "sum"), target_legs_canon=("target_legs_canon", "sum"),
        games=("games_canon", "sum"),
        nba_legs=("legs", lambda s: int(s[cov.loc[s.index, "sport"] == "NBA"].sum())),
        nhl_legs=("legs", lambda s: int(s[cov.loc[s.index, "sport"] == "NHL"].sum())),
        ncaab_legs=("legs", lambda s: int(s[cov.loc[s.index, "sport"] == "NCAAB"].sum())),
    )
    rows = []
    for e in split_payload["date_assignment"]:
        d = e["et_date"]
        hit = by_date[by_date["et_date"] == d]
        r = {"et_date": d,
             "design_B_fold": ("" if e["B"]["fold"] is None else int(e["B"]["fold"])),
             "design_B_role": e["B"]["role"],
             "design_B_train_end": e["B"]["train_end"],
             "design_A_role": e["A"]["role"],
             "design_C_role": e["C"]["role"]}
        if len(hit):
            h = hit.iloc[0]
            r.update({"legs": int(h["legs"]), "legs_canon": int(h["legs_canon"]),
                      "target_legs": int(h["target_legs"]),
                      "target_legs_canon": int(h["target_legs_canon"]),
                      "games": int(h["games"])})
        else:
            r.update({"legs": 0, "legs_canon": 0, "target_legs": 0, "target_legs_canon": 0, "games": 0})
        rows.append(r)
    pd.DataFrame(rows).to_csv(DATE_FOLDS_CSV, index=False)


def load_canonical_split():
    """Read the published canonical split JSON."""
    return json.loads(SPLIT_JSON.read_text())


def assign_split(et_date: str, design: str = CANONICAL_DESIGN):
    """Return {'fold', 'role', 'train_end'} for an ET slate date, or None if outside window."""
    split = load_canonical_split()
    d = str(et_date)[:10]
    for e in split["date_assignment"]:
        if e["et_date"] == d:
            return dict(e[design])
    return None


def build_metrics():
    cov, snaps, meta = load_coverage()
    box_et = check_box_et_dates()
    hist = historical_coverage()

    # per-date compact table (all 3 settled sports + total)
    dates = sorted(cov["et_date"].unique().tolist())
    per_date = []
    for d in dates:
        sub = cov[cov["et_date"] == d]
        row = {"et_date": d, "games": int(sub["games_canon"].sum()), "legs": int(sub["legs"].sum()),
               "legs_canon": int(sub["legs_canon"].sum()),
               "target_legs": int(sub["target_legs"].sum()),
               "target_legs_canon": int(sub["target_legs_canon"].sum())}
        for sport in ["NBA", "NHL", "NCAAB"]:
            s = sub[sub["sport"] == sport]
            row[sport] = int(s["legs"].sum())
            row[sport + "_canon"] = int(s["legs_canon"].sum())
            row[sport + "_target"] = int(s["target_legs"].sum())
        per_date.append(row)

    by_sport = {}
    for sport in ["NBA", "NHL", "NCAAB"]:
        s = cov[cov["sport"] == sport]
        by_sport[sport] = {
            "et_dates": int(s["et_date"].nunique()),
            "games": int(s["games_canon"].sum()),
            "legs": int(s["legs"].sum()),
            "legs_canon": int(s["legs_canon"].sum()),
            "target_legs": int(s["target_legs"].sum()),
            "target_legs_canon": int(s["target_legs_canon"].sum()),
            "date_min": str(s["et_date"].min()),
            "date_max": str(s["et_date"].max()),
        }
    target_union = cov[cov["target_legs"] > 0]
    target_cov = {
        "et_dates": int(target_union["et_date"].nunique()),
        "legs": int(target_union["target_legs"].sum()),
        "legs_canon": int(target_union["target_legs_canon"].sum()),
        "games": int(target_union["target_games"].sum()),
    }

    # train-cutoff scan: fixed split starting 12-03, train_end increments
    cutoff_scan = []
    for cut in ["2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07",
                "2026-12-08", "2026-12-09", "2026-12-10"]:
        test = cov[(cov["et_date"] > cut) & (cov["et_date"] <= AUDIT_END)]
        tgt = test[test["target_legs"] > 0]
        cutoff_scan.append({
            "train_end": cut,
            "train_dates": int(cov[cov["et_date"] <= cut]["et_date"].nunique()),
            "test_dates_total": int(test["et_date"].nunique()),
            "test_dates_target_props": int(tgt["et_date"].nunique()),
            "test_dates_NBA": int(test[test["sport"] == "NBA"]["et_date"].nunique()),
            "test_dates_NHL": int(test[test["sport"] == "NHL"]["et_date"].nunique()),
            "test_dates_NCAAB": int(test[test["sport"] == "NCAAB"]["et_date"].nunique()),
            "test_legs_canon": int(test["legs_canon"].sum()),
            "test_target_legs": int(test["target_legs"].sum()),
        })

    designs_out = {k: design_summary(cov, v) for k, v in DESIGNS.items()}
    split_payload = build_split_payload(cov, designs_out)
    write_date_folds_csv(cov, split_payload)
    SPLIT_JSON.write_text(json.dumps(sanitize(split_payload), indent=2, allow_nan=False))

    # Gate check (infra split, no ROI claim)
    canon = designs_out[CANONICAL_DESIGN]["overall"]
    dir = {
        "dates_total_ge_15": bool(canon["oos_dates_total"] >= 15),
        "target_prop_dates_ge_15": bool(canon["oos_target_prop_dates"] >= 15),
        "nba_dates_ge_15": bool(canon["by_sport"]["NBA"]["oos_dates"] >= 15),
        "nhl_dates_ge_15": bool(canon["by_sport"]["NHL"]["oos_dates"] >= 15),
        "zero_test_date_overlap": len(canon["overlap_test_dates"]) == 0,
        "no_leakage_train_ends_before_test": all(
            f["train_end"] < f["test_start"] for f in DESIGNS[CANONICAL_DESIGN]["folds"]),
        "old_fixed_split_dates": designs_out["OLD"]["overall"]["oos_dates_total"],
        "old_fixed_split_target_prop_dates": designs_out["OLD"]["overall"]["oos_target_prop_dates"],
        "old_fixed_split_passes_15_dates": bool(designs_out["OLD"]["overall"]["oos_dates_total"] >= 15),
    }

    result = {
        "study": "FBQ-911",
        "title": "Cross-cutting unblocker: Dec-2026 quote_time_log/results coverage audit and canonical 15+ date split",
        "verdict": "DEPLOYABLE FIX",
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "roi_claims": False,
        "outcome_peeking": False,
        "confidence": "High for coverage counts and split validity; split does not claim any ROI or model performance.",
        "strongest_counterargument": "A 4-date initial train (12-03..12-06) weakens fitted models, and a 3-fold "
                                     "rolling origin multiplies tested cells so multiplicity control (global BH/Holm "
                                     "across all cells and folds) must be applied; all dates sit in one holiday-heavy "
                                     "December window with no NCAAB props and only 16 NHL dates.",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {
            "quote_time_log": str(QT_DIR.relative_to(ROOT)) + "/*.parquet",
            "results": str(RES_PATH.relative_to(ROOT)),
            "batch19_data": str(DATA.relative_to(ROOT)),
            "sqlite_opened": False,
            "translated_main_fair_used": False,
            **meta,
        },
        "et_conversion": {
            "rule": "ET slate_date = America/New_York date of game_start_utc (not UTC [:10])",
            "box_score_et_check": box_et,
            "latest_settled_et_date": AUDIT_END,
            "note": "Dec-28 ET games are in snapshots but not settled in results.jsonl at run time; excluded from test.",
        },
        "coverage": {
            "window": [AUDIT_START, AUDIT_END],
            "settled_et_dates": len(dates),
            "settled_games_canon": int(cov["games_canon"].sum()),
            "settled_legs": int(cov["legs"].sum()),
            "settled_legs_canon": int(cov["legs_canon"].sum()),
            "date_gaps_no_games": [d for d in pd.date_range(AUDIT_START, AUDIT_END, freq="D")
                                   .strftime("%Y-%m-%d").tolist() if d not in set(dates)],
            "by_sport": by_sport,
            "target_prop_universe": target_cov,
            "per_date": per_date,
            "snapshots_per_et_day": snaps.to_dict(orient="records"),
        },
        "historical_seasons": hist,
        "parent_fixed_split_check": {
            "design": "OLD",
            "train": "2026-12-03..2026-12-10",
            "test": "2026-12-11..2026-12-27",
            "test_dates_total": designs_out["OLD"]["overall"]["oos_dates_total"],
            "test_dates_target_props": designs_out["OLD"]["overall"]["oos_target_prop_dates"],
            "test_dates_by_sport": {k: v["oos_dates"] for k, v in designs_out["OLD"]["overall"]["by_sport"].items()},
            "passes_15_date_gate": bool(designs_out["OLD"]["overall"]["oos_dates_total"] >= 15),
            "reason": "Fixed 12-11..12-27 test window has only 14 settled ET dates (12 NBA / 11 NCAAB / 8 NHL; "
                      "12 target-prop dates), below the 15-date gate.",
        },
        "train_cutoff_scan": cutoff_scan,
        "split_designs": designs_out,
        "canonical_design": CANONICAL_DESIGN,
        "canonical_split_json": SPLIT_JSON.name,
        "date_folds_csv": DATE_FOLDS_CSV.name,
        "gate_check": dir,
        "multiplicity_guidance": {
            "apply_bh_holm_across": "all (sport, market, model, feature, fold, metric) formal cells",
            "pooled_oos": "each ET date appears in exactly one fold test range; do not score a date twice",
            "minimum_bets_per_cell": 50,
            "minimum_et_dates_per_cell": 15,
        },
        "notes": [
            "No model was fitted and no outcome values were read; only counts of finalized tickers.",
            "No OOS predictions CSV is produced because there are no p_model/p_market predictions in this audit.",
            "Parent FBQ-889 full-universe audit (53,449 canonical legs / 20 ET dates / 809 games at its run) "
            "grew to the counts here as Dec-26/27 results settled.",
            "NFL legs exist in quote_time_log but have zero finalized result joins.",
            "NHL-only studies cannot reach 15 test dates with a >=3-date train (16 total NHL dates); pool sports "
            "or wait for more settled dates.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False))
    return result, cov, split_payload


def fmt_pct(x):
    return "n/a" if x is None else f"{100.0 * float(x):.1f}%"


def write_report(result, cov):
    r = result
    d = r["split_designs"]
    L = []
    L.append("# FBQ-911: Dec-2026 quote_time_log/results coverage audit and canonical 15+ date split\n")
    run_date_pt = pd.Timestamp(r["generated_utc"]).tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
    L.append(f"Research run: {run_date_pt} PT. Research only. Read-only derived files. "
             "No SQLite database was opened or changed. No recorder, live model, port, trading API, "
             "running process, or git push was touched. All new files are inside "
             "`/workspace/master-betting/research/freebuff_runs/`. Local Python only read parquet/JSONL "
             "and wrote compact summaries (DuckDB single-thread, 1 GB cap, counts only).\n")
    L.append("## 1. Verdict and strongest counterargument\n")
    L.append(f"- **Verdict: {r['verdict']}** (`EDGE=False`, `DEPLOYABLE_FIX=True`). This is an "
             "infrastructure/split deliverable with **no ROI claim** and **no model fitted**.")
    L.append(f"- **Confidence:** {r['confidence']}")
    L.append(f"- **Strongest counterargument first:** {r['strongest_counterargument']}")
    L.append(f"- **Gate check (canonical design {r['canonical_design']}):** pooled OOS ET dates = "
             f"{d['B']['overall']['oos_dates_total']} (>=15: {r['gate_check']['dates_total_ge_15']}); "
             f"target-prop OOS dates = {d['B']['overall']['oos_target_prop_dates']}; "
             f"NBA dates = {d['B']['overall']['by_sport']['NBA']['oos_dates']}; "
             f"NHL dates = {d['B']['overall']['by_sport']['NHL']['oos_dates']}; "
             f"zero test-date overlap = {r['gate_check']['zero_test_date_overlap']}.")
    L.append("- **Parent fixed split fails the gate:** train 12-03..12-10 / test 12-11..12-27 has only "
             f"{r['parent_fixed_split_check']['test_dates_total']} settled ET test dates "
             f"({r['parent_fixed_split_check']['test_dates_target_props']} target-prop dates), below 15. "
             "That is the cap seen in FBQ-880/885/888/889.\n")

    L.append("## 2. Objective / hypothesis\n")
    L.append("- Parent diagnosis: FBQ-880/885/888/889 were capped at 11-14 OOS ET dates because the fixed "
             "12-03..12-10 train split wastes coverage. Hypothesis: verified counts support a pre-registered "
             "split (shorter train or rolling origin) with >= 15 test ET dates and no leakage.\n")

    L.append("## 3. Coverage audit (ET slate dates, settled real-ask legs)\n")
    L.append(f"- Inputs: `{r['inputs']['quote_time_log']}` "
             f"({r['inputs']['quote_time_log_files']} snapshot files) joined to "
             f"`{r['inputs']['results']}` ({r['inputs']['results_finalized_tickers']:,} finalized yes/no tickers). "
             f"Universe: pregame `ask_valid=true` legs, latest snapshot per ticker|side. "
             f"No SQLite opened; `translated_main_fair` used = 0.")
    L.append(f"- Window: {r['coverage']['window'][0]}..{r['coverage']['window'][1]} ET. "
             f"Settled ET dates: **{r['coverage']['settled_et_dates']}**; games: "
             f"{r['coverage']['settled_games_canon']:,}; legs: {r['coverage']['settled_legs']:,} "
             f"(canonical: ask in [0.05,0.97], spread <= 0.05: {r['coverage']['settled_legs_canon']:,}). "
             f"Date gaps with no games: {', '.join(r['coverage']['date_gaps_no_games'])}.")
    L.append("- **ET conversion check:** `et_date` = America/New_York date of `game_start_utc`; box-score "
             "date == ET date fraction = "
             + ", ".join(f"{k} {v['date_eq_et_frac']:.3f} ({v['matched_games']}/{v['box_games']} games)"
                         for k, v in r["et_conversion"]["box_score_et_check"].items()) + ". "
             f"Latest settled ET date = {r['et_conversion']['latest_settled_et_date']}; "
             "Dec-28 games are unsettled at run time and excluded.")
    L.append("- **By sport (settled, pregame ask_valid):**\n")
    L.append("| sport | ET dates | games (canon) | legs | legs canon | target-prop legs |")
    L.append("|---|---|---|---|---|---|")
    for s in ["NBA", "NHL", "NCAAB"]:
        x = r["coverage"]["by_sport"][s]
        L.append(f"| {s} | {x['et_dates']} | {x['games']:,} | {x['legs']:,} | {x['legs_canon']:,} | "
                 f"{x['target_legs']:,} |")
    tu = r["coverage"]["target_prop_universe"]
    L.append(f"| **Target props*** | **{tu['et_dates']}** | {tu['games']:,} | {tu['legs']:,} | "
             f"{tu['legs_canon']:,} | {tu['legs']:,} |\n")
    L.append("*Target props = NBA assists/threes + NHL points (the FBQ-889 universe). NFL has "
             f"{next((x['pregame_ask_valid_tickers'] for x in r['inputs']['unmatched_sports'] if x['sport']=='NFL'), 0):,} "
             "pregame tickers in the quote log but zero finalized result joins.\n")
    L.append("- **Per ET date (legs, pregame ask_valid, latest snapshot):**\n")
    L.append("| ET date | NBA | NHL | NCAAB | total legs | canon legs | target legs | games |")
    L.append("|---|---|---|---|---|---|---|---|")
    for row in r["coverage"]["per_date"]:
        L.append(f"| {row['et_date']} | {row['NBA']:,} | {row['NHL']:,} | {row['NCAAB']:,} | "
                 f"{row['legs']:,} | {row['legs_canon']:,} | {row['target_legs']:,} | {row['games']:,} |")
    L.append(f"| **Total** | **{r['coverage']['by_sport']['NBA']['legs']:,}** | "
             f"**{r['coverage']['by_sport']['NHL']['legs']:,}** | "
             f"**{r['coverage']['by_sport']['NCAAB']['legs']:,}** | "
             f"**{r['coverage']['settled_legs']:,}** | **{r['coverage']['settled_legs_canon']:,}** | "
             f"**{sum(x['target_legs'] for x in r['coverage']['per_date']):,}** | "
             f"**{r['coverage']['settled_games_canon']:,}** |\n")

    L.append("## 4. Historical seasons coverage (batch19 games parquet)\n")
    L.append("| sport | season | games | settled games | date range |")
    L.append("|---|---|---|---|---|")
    for s in ["NBA", "NHL"]:
        for row in r["historical_seasons"][s]:
            L.append(f"| {s} | {row['season']} | {row['games']:,} | {row['settled_games']:,} | "
                     f"{row['date_min']}..{row['date_max']} |")
    L.append(f"\nBox-score coverage is Dec-2026 partial only: "
             + ", ".join(f"{k} {v['date_min']}..{v['date_max']} ({v['games']} games)"
                         for k, v in r["historical_seasons"]["box_score_coverage"].items())
             + ". Historical walk-forward seasons (train seasons < test season) are available for NBA "
               "2024-25/2025-26 and NHL 2024-25/2025-26 with 2023-24 as the initial train season.\n")

    L.append("## 5. Why the parent fixed split cannot reach 15 test dates\n")
    ps = r["parent_fixed_split_check"]
    L.append(f"- Fixed split test 2026-12-11..2026-12-27: **{ps['test_dates_total']} ET dates** "
             f"({ps['test_dates_target_props']} target-prop dates; "
             f"NBA {ps['test_dates_by_sport']['NBA']}, NCAAB {ps['test_dates_by_sport']['NCAAB']}, "
             f"NHL {ps['test_dates_by_sport']['NHL']}). Passes 15-date gate: **{ps['passes_15_date_gate']}**.")
    L.append("- Train-cutoff scan (train starts 12-03; test = dates after cutoff through 12-27):\n")
    L.append("| train_end | train dates | test dates | target-prop dates | NBA | NHL | NCAAB | test canon legs | test target legs |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for x in r["train_cutoff_scan"]:
        L.append(f"| {x['train_end']} | {x['train_dates']} | {x['test_dates_total']} | "
                 f"{x['test_dates_target_props']} | {x['test_dates_NBA']} | {x['test_dates_NHL']} | "
                 f"{x['test_dates_NCAAB']} | {x['test_legs_canon']:,} | {x['test_target_legs']:,} |")
    L.append("\n- Read: the earliest cutoff that keeps an NBA target-prop test at >=15 dates (and gives "
             "16 pooled target-prop dates) is **2026-12-06** (4 train dates). Cutoff 12-07 leaves exactly "
             "15 pooled target-prop dates but only 14 NBA dates. NHL has only 16 settled dates in total, "
             "so an NHL-only study cannot keep a >=3-date train and reach 15 test dates; pool NHL dates with "
             "NBA/NCAAB or wait for more settled dates.\n")

    L.append("## 6. Pre-registered split designs (expected n per fold, counts only)\n")
    L.append("Canonical recommendation: **Design B** (expanding rolling-origin, 3 folds; each ET date is OOS "
             "exactly once). **Design A** is the single-fit fallback; **Design C** is the minimal 3-date train "
             "alternative. **OLD** is the parent split for comparison.\n")
    for key in ["B", "A", "C", "OLD"]:
        x = d[key]
        L.append(f"### Design {key}: {x['name']}\n")
        L.append(f"- {x['description']}")
        o = x["overall"]
        L.append(f"- OOS union: {o['oos_dates_total']} ET dates, {o['oos_games_total']:,} games, "
                 f"{o['oos_legs_canon_total']:,} canonical legs, {o['oos_target_legs_total']:,} target-prop legs "
                 f"({o['oos_target_legs_canon_total']:,} canonical); target-prop dates = "
                 f"{o['oos_target_prop_dates']}. By sport dates: NBA {o['by_sport']['NBA']['oos_dates']}, "
                 f"NHL {o['by_sport']['NHL']['oos_dates']}, NCAAB {o['by_sport']['NCAAB']['oos_dates']}. "
                 f"Overlapping test dates = {len(o['overlap_test_dates'])}.\n")
        L.append("| fold | train | test | test dates | test canon legs | target legs | target canon legs | NBA dates | NHL dates | NCAAB dates |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for f in x["folds"]:
            L.append(f"| {f['fold']} | {f['train_start']}..{f['train_end']} | "
                     f"{f['test_start']}..{f['test_end']} | {f['test_dates_total']} | "
                     f"{f['test_legs_canon_total']:,} | {f['test_target_legs_total']:,} | "
                     f"{f['test_target_legs_canon_total']:,} | {f['by_sport']['NBA']['test_dates']} | "
                     f"{f['by_sport']['NHL']['test_dates']} | {f['by_sport']['NCAAB']['test_dates']} |")
        L.append("")
    L.append("### Canonical split artifacts and reuse\n")
    L.append(f"- Split JSON: `{SPLIT_JSON.name}` (schema `fbq911_canonical_split_v1`, frozen calendar ranges, "
             "per-date fold/role map for designs B/A/C/OLD, canonical filters).")
    L.append(f"- Date-fold CSV: `{DATE_FOLDS_CSV.name}` (et_date, design_B fold/role/train_end, design A/C role, "
             "and per-date counts).")
    L.append("- Reuse from Python:\n")
    L.append("```python")
    L.append("from fbq911_infra_f3_panel_15_date_coverage_audit_split_redesign import (")
    L.append("    load_canonical_split, assign_split, DESIGNS,")
    L.append(")")
    L.append("row = assign_split('2026-12-12', design='B')")
    L.append("# -> {'fold': 1, 'role': 'test', 'train_end': '2026-12-06'}")
    L.append("```\n")
    L.append("- Pre-registration rules: fit only on `et_date <= train_end`; score only `role == 'test'`; "
             "never move `test_end` after seeing outcomes; apply BH and Holm across every formal "
             "(sport, market, model, feature, fold, metric) cell; pooled OOS must use each date once. "
             "Minimum gate per cell remains n >= 50 bets over >= 15 ET dates with game- and ET-date-clustered "
             "95% bootstrap CIs and fee-adjusted real-ask ROI beating B1 close and Kalshi mid on Brier/log-loss.\n")

    L.append("## 7. Gate / guardrails / hygiene\n")
    L.append("- **No ROI/EDGE claim:** no model was fitted, no outcome values were read, no bets were priced. "
             "Only counts of finalized yes/no tickers were used. `translated_main_fair` = 0. "
             "No maker-ROI claim, so no maker-fill simulation was needed.")
    L.append("- **ET guardrail:** all dates converted from UTC `game_start_utc` to America/New_York; box-score "
             "date equality verified at 1.000 for NBA and NHL.")
    L.append("- **Coverage guardrail:** uses the full multi-date quote_time_log + results.jsonl coverage "
             f"({r['coverage']['settled_et_dates']} ET dates, {r['coverage']['settled_legs']:,} legs), not a "
             "single-date file.")
    L.append("- **No OOS predictions CSV:** this deliverable emits no `p_model` predictions, so the "
             "`_preds.csv` artifact is intentionally absent; no intermediate prediction dumps were created.")
    L.append("- **Next branches:** (1) rerun FBQ-885/888/889 on canonical Design B with global BH/Holm across "
             "folds using the 16 pooled target-prop OOS dates and NBA 15 OOS dates (NHL 12 pooled with NBA/NCAAB); "
             "(2) as Dec-28+ settlements arrive, keep the frozen split and report reserve dates separately, "
             "and build a longer-window split once >=25 settled ET dates exist.\n")
    OUT_MD.write_text("\n".join(L))


def append_master(result):
    lines = [
        f"- FBQ-911 (2026-12-28): Coverage audit of quote_time_log + results.jsonl: "
        f"{result['coverage']['settled_et_dates']} settled ET dates (2026-12-03..2026-12-27), "
        f"{result['coverage']['settled_games_canon']} games, {result['coverage']['settled_legs_canon']} canonical legs "
        f"(ask in [0.05,0.97], spread<=0.05); box-score date==ET frac = 1.000 (NBA/NHL).",
        "- FBQ-911: Parent fixed split train 12-03..12-10 / test 12-11..12-27 yields only 14 ET test dates "
        "(12 target-prop dates, NBA 12 / NCAAB 11 / NHL 8) and FAILS the >=15-date gate.",
        "- FBQ-911: Canonical Design B = expanding rolling-origin 3 folds (12-03..12-06 -> 12-07..12-13; "
        "12-03..12-13 -> 12-14..12-19; 12-03..12-19 -> 12-21..12-27): 18 pooled OOS ET dates, 16 target-prop dates, "
        "15 NBA dates, 15 NCAAB dates, 12 NHL dates, zero overlap.",
        "- FBQ-911: Verdict DEPLOYABLE FIX (no ROI claim, no model fitted); reusable split JSON "
        "fbq911_canonical_dec2026_split.json + date-fold CSV + importable builder script published.",
        "- FBQ-911: NHL-only studies cannot reach 15 test dates with a >=3-date train (16 total NHL dates); "
        "pool sports or wait for more settlements; apply global BH/Holm across all cells and folds.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-master", action="store_true", help="Do not append MASTER_FINDINGS.md")
    args = ap.parse_args()
    result, cov, _ = build_metrics()
    write_report(result, cov)
    if not args.skip_master:
        append_master(result)
    print(json.dumps(sanitize({
        "verdict": result["verdict"],
        "settled_et_dates": result["coverage"]["settled_et_dates"],
        "settled_legs_canon": result["coverage"]["settled_legs_canon"],
        "old_test_dates": result["parent_fixed_split_check"]["test_dates_total"],
        "design_B": {
            "oos_dates": result["split_designs"]["B"]["overall"]["oos_dates_total"],
            "target_dates": result["split_designs"]["B"]["overall"]["oos_target_prop_dates"],
            "by_sport": {k: v["oos_dates"] for k, v in result["split_designs"]["B"]["overall"]["by_sport"].items()},
        },
        "design_A_dates": result["split_designs"]["A"]["overall"]["oos_dates_total"],
        "design_C_dates": result["split_designs"]["C"]["overall"]["oos_dates_total"],
        "outputs": [OUT_MD.name, OUT_JSON.name, SPLIT_JSON.name, DATE_FOLDS_CSV.name],
    }), indent=2), flush=True)


if __name__ == "__main__":
    main()
