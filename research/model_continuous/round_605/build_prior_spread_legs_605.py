#!/usr/bin/env python3
"""Round 605 light local extract: prior settled NBA spread tickers (from
chalk_capture/data/settled.jsonl + quote_time_log snapshots) for settlement-
rule validation ONLY. Reads no model p/ask; no fitting.

Output: nba_spread_prior_legs_605.csv with ticker, gid, line, game_date_pt,
result (yes/no)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SNAPS = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
CHALK = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"

COLS = ["ticker", "line", "game_id", "game_date_pt", "side", "sport"]


def main():
    results = {}
    with open(CHALK) as fh:
        for line in fh:
            if "KXNBASPREAD" not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker"))
            r = str(o.get("result"))
            if r in ("yes", "no"):
                results[t] = r
    print("chalk KXNBASPREAD yes/no tickers:", len(results))
    need = set(results)
    found = {}
    for f in SNAPS:
        d = pd.read_parquet(f, columns=COLS)
        d = d[d["sport"].astype(str).str.upper() == "NBA"]
        d = d[d["ticker"].astype(str).isin(need)]
        if not len(d):
            continue
        d = d[d["side"].astype(str).str.lower() == "yes"]
        for r in d.itertuples(index=False):
            t = str(r.ticker)
            if t not in found:
                ln = pd.to_numeric(r.line, errors="coerce")
                found[t] = {
                    "ticker": t, "gid": str(r.game_id), "line": float(ln) if pd.notna(ln) else None,
                    "game_date_pt": str(r.game_date_pt), "result": results[t],
                }
    out = pd.DataFrame(list(found.values()))
    out.to_csv(ROUND / "nba_spread_prior_legs_605.csv", index=False)
    print("matched to quote_time_log:", len(out), "of", len(need))
    print(out.head(5).to_string())


if __name__ == "__main__":
    main()
