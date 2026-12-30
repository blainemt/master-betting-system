#!/usr/bin/env python3
"""Round 605 metadata-only inventory: which PT dates/sports in quote_time_log
snapshots have eligible pregame pre-tip canonical-YES tickers that are NOT in
the prior scored union, and which games have grading/score sources on disk.
No outcomes read or computed."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"


def build_union():
    s = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    s.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                s.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_605/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
    return s


def main():
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "event_ticker", "game_start_utc", "side", "ask", "ask_valid",
            "pregame", "minutes_to_tip", "model_p", "model_source", "line", "player", "team"]
    files = sorted(glob.glob(QUOTE_GLOB))
    parts = []
    for f in files:
        try:
            d = pd.read_parquet(f, columns=cols)
        except Exception:
            continue
        d = d[d["game_date_pt"].astype(str).isin(["2026-12-29", "2026-12-30"])]
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    for c in ("ask", "model_p", "minutes_to_tip", "line"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["side"] = q["side"].astype(str).str.lower()
    q["sport"] = q["sport"].astype(str).str.upper()
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    n_raw = len(q)
    e = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
          & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
          & (q["side"].isin(["yes", "no"]))]
    n_elig = len(e)
    e = e.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    qy = e[e["side"] == "yes"].copy()
    union = build_union()
    qy["in_union"] = qy["ticker"].astype(str).isin(union)
    cand = qy[~qy["in_union"]].copy()
    out = {
        "snapshot_files": len(files),
        "raw_rows_29_30": int(n_raw),
        "eligible_rows_both_sides": int(n_elig),
        "yes_side_rows": int(len(qy)),
        "union_size": int(len(union)),
        "yes_in_union": int(qy["in_union"].sum()),
        "unscored_yes": int(len(cand)),
        "by_date_sport_market": {
            f"{d}|{sp}|{mk}": int(v)
            for (d, sp, mk), v in cand.groupby(["game_date_pt", "sport", "market_type"]).size().items()
        },
        "by_date_sport_games": {
            f"{d}|{sp}": {"tickers": int(len(sub)), "games": int(sub["game_id"].nunique())}
            for (d, sp), sub in cand.groupby(["game_date_pt", "sport"])
        },
    }
    # grading file status per game for unscored candidates (status flags only)
    games = []
    for (d, sp, gid), sub in cand.groupby(["game_date_pt", "sport", "game_id"]):
        p = ROOT / f"data/raw/grading/espn_{sp.lower()}_{gid}.json"
        entry = {"date": d, "sport": sp, "game_id": str(gid),
                 "event_ticker": str(sub["event_ticker"].iloc[0]) if "event_ticker" in sub else None,
                 "n_tickers": int(sub["ticker"].nunique()),
                 "grading_exists": p.exists(), "completed": None,
                 "grading_mtime": None, "start_utc": str(sub["game_start_utc"].min())}
        if p.exists():
            try:
                j = json.load(open(p))
                comp = j.get("header", {}).get("competitions", [{}])[0]
                st = comp.get("status", {}).get("type", {})
                entry["completed"] = bool(st.get("completed"))
                entry["status_name"] = str(st.get("name"))
                entry["grading_mtime"] = float(p.stat().st_mtime)
            except Exception as ex:
                entry["read_error"] = str(ex)
        games.append(entry)
    out["games"] = games
    out["snapshot_ts_range_utc"] = [str(q["snapshot_ts_utc"].min()), str(q["snapshot_ts_utc"].max())]
    with open(ROUND / "inventory_605.json", "w") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
