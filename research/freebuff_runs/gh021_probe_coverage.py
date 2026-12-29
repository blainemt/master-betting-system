#!/usr/bin/env python3
"""GH-021 coverage probe: can we align first-seen injury events to price snapshots at
-60/-15/-5/+5/+15/+60 minutes?

Read-only inputs:
  gh021_work/events.parquet                    (built by gh021_build_events.py)
  data/odds_hist.db ?mode=ro  (prop_lines + events, basketball_nba)
  research/model_continuous/quote_time_log/log/snap_*.parquet

Writes gh021_work/coverage_probe.json (small) and prints a compact summary.
"""
import glob
import json
import os
import re
import sqlite3

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "gh021_work")
ODDS = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
QLOG = "/workspace/master-betting/research/model_continuous/quote_time_log/log"

SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b\.?", re.I)
OFFSETS = [-60, -15, -5, 5, 15, 60]
# prescribed windows around each offset (minutes relative to event time);
# pre offsets must stay strictly < 0 to keep pre-report leakage out.
WINDOWS = {
    -60: (-75, -45),
    -15: (-30, -5),
    -5: (-15, -1),
    5: (1, 15),
    15: (10, 30),
    60: (40, 90),
}


def norm_player(s: str) -> str:
    if not isinstance(s, str):
        return ""
    t = s.strip()
    if "," in t:
        last, first = t.split(",", 1)
        t = f"{first.strip()} {last.strip()}"
    t = SUFFIX.sub("", t)
    return re.sub(r"[^A-Za-z]", "", t).lower()


def et_date(ts_utc: str) -> str:
    ts = pd.to_datetime(ts_utc, utc=True)
    return ts.tz_convert("America/New_York").strftime("%Y-%m-%d")


def anchor_coverage(events: pd.DataFrame, snaps: pd.DataFrame, label: str) -> dict:
    """snaps: DataFrame with player_norm, et_date, event_ts (datetime64[ns, UTC])."""
    m = events.merge(snaps, on=["player_norm", "et_date"], how="inner", suffixes=("", "_s"))
    if len(m) == 0:
        return {"label": label, "n_event_price_pairs": 0, "coverage": {str(o): 0 for o in OFFSETS}}
    dt_min = (m["event_ts_s"] - m["event_utc"]).dt.total_seconds() / 60.0
    m = m.assign(dt=dt_min)
    cov = {}
    for o in OFFSETS:
        lo, hi = WINDOWS[o]
        cov[str(o)] = int(((m["dt"] >= lo) & (m["dt"] <= hi)).sum())
    # event-level coverage (>=1 snapshot in window)
    ev_cov = {}
    for o in OFFSETS:
        lo, hi = WINDOWS[o]
        sub = m[(m["dt"] >= lo) & (m["dt"] <= hi)]
        ev_cov[str(o)] = int(sub["event_id"].nunique())
    # paired pre/post: has a pre anchor (-15 window) and a post anchor (+15 window)
    has_pre = m[(m["dt"] >= -30) & (m["dt"] <= -5)]["event_id"].unique()
    has_post = m[(m["dt"] >= 1) & (m["dt"] <= 90)]["event_id"].unique()
    paired = set(has_pre) & set(has_post)
    return {
        "label": label,
        "n_event_price_pairs": int(len(m)),
        "n_events_matched": int(m["event_id"].nunique()),
        "snapshot_rows_in_window": cov,
        "events_with_window": ev_cov,
        "events_with_pre_and_post": int(len(paired)),
        "events_total": int(len(events)),
    }


def main() -> None:
    events = pd.read_parquet(os.path.join(WORK, "events.parquet"))
    events["event_utc"] = pd.to_datetime(events["event_utc"], utc=True)
    out = {}

    # ---------- A: odds_hist.db book snapshots ----------
    con = sqlite3.connect(ODDS, uri=True)
    pl = pd.read_sql_query(
        "select event_id, book, market, player, line, over_price, under_price, snapshot_ts "
        "from prop_lines where sport='basketball_nba'", con)
    ev_tbl = pd.read_sql_query(
        "select event_id, commence_time from events where sport='basketball_nba'", con)
    con.close()
    ev_tbl["et_date"] = ev_tbl["commence_time"].map(et_date)
    pl = pl.merge(ev_tbl, on="event_id", how="left")
    pl["player_norm"] = pl["player"].map(norm_player)
    pl["event_ts_s"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    # snapshots must be pre-start (exclude post-start observations)
    pl_start = pd.to_datetime(pl["commence_time"], utc=True)
    pl = pl[pl["event_ts_s"] < pl_start]

    hist_ev = events[events["game_date"] <= "2026-04-30"].copy()
    out["odds_hist"] = anchor_coverage(hist_ev, pl[["player_norm", "et_date", "event_ts_s"]],
                                       "odds_hist")
    # NOTE: anchor_coverage merges on (player_norm, et_date) itself; pass raw snaps
    out["odds_hist"] = anchor_coverage(hist_ev, pl[["player_norm", "et_date", "event_ts_s"]],
                                       "odds_hist")
    out["odds_hist"]["n_snapshot_rows"] = int(len(pl))
    out["odds_hist"]["n_distinct_snapshot_ts"] = int(pl["event_ts_s"].nunique())

    # ---------- B: Kalshi quote_time_log ----------
    files = sorted(glob.glob(os.path.join(QLOG, "snap_*.parquet")))
    cols = ["snapshot_ts_utc", "sport", "market_type", "ticker", "player", "game_start_utc",
            "line", "yes_ask", "no_ask", "side", "ask_valid", "pregame", "game_key"]
    q = pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True)
    q = q[(q["sport"] == "NBA") & q["market_type"].str.startswith("prop")]
    q["player_norm"] = q["player"].map(norm_player)
    q["et_date"] = q["game_start_utc"].map(et_date)
    q["event_ts_s"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    # exclude post-start observations (pregame flag + explicit check)
    q_start = pd.to_datetime(q["game_start_utc"], utc=True)
    q = q[q["event_ts_s"] < q_start]
    f3_ev = events[events["game_date"] >= "2026-12-01"].copy()
    out["quote_time_log"] = anchor_coverage(f3_ev,
                                            q[["player_norm", "et_date", "event_ts_s"]],
                                            "quote_time_log")
    out["quote_time_log"]["n_snapshot_rows_nba_props"] = int(len(q))
    out["quote_time_log"]["n_files"] = len(files)
    out["quote_time_log"]["n_distinct_snapshot_ts"] = int(q["event_ts_s"].nunique())

    with open(os.path.join(WORK, "coverage_probe.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
