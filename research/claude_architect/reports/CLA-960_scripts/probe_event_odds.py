#!/usr/bin/env python3
"""CLA-960 probe: layout of the Odds API event-odds parquet (read-only; prices only, no outcomes).

Usage: python3 probe_event_odds.py
Prints per sport/kind: files, columns, tip range, snapshot-to-tip lag quantiles,
market_last_update-to-snapshot lag quantiles, markets and bookmakers.
"""
import glob
import os
import sys

import pandas as pd

BASE = "/workspace/master-betting/data/odds_api_historical/event_odds"


def main():
    for sdir in sorted(glob.glob(os.path.join(BASE, "sport=*"))):
        for kdir in sorted(glob.glob(os.path.join(sdir, "kind=*"))):
            files = sorted(glob.glob(os.path.join(kdir, "*.parquet")))
            tag = sdir.split("=")[-1] + "/" + kdir.split("=")[-1]
            if not files:
                print("==", tag, "files 0")
                continue
            rows = 0
            tips, lags, lulags = [], [], []
            mk, bk = {}, {}
            cols = None
            for f in files:
                df = pd.read_parquet(f)
                if cols is None:
                    cols = list(df.columns)
                if df.empty:
                    continue
                rows += len(df)
                r0 = df.iloc[0]
                tip = pd.Timestamp(r0["commence_time"]).tz_localize(None) if pd.Timestamp(r0["commence_time"]).tzinfo is None else pd.Timestamp(r0["commence_time"]).tz_convert(None)
                snap = pd.Timestamp(r0["snapshot_ts"])
                snap = snap.tz_localize(None) if snap.tzinfo is None else snap.tz_convert(None)
                tips.append(tip)
                lags.append((snap - tip).total_seconds() / 60.0)
                if "market_last_update" in df.columns:
                    lu = pd.to_datetime(df["market_last_update"], utc=True, errors="coerce").dt.tz_convert(None)
                    d = (snap - lu).dt.total_seconds() / 60.0
                    lulags.extend(d.dropna().sample(min(len(d.dropna()), 200), random_state=1).tolist())
                for m, c in df["market"].value_counts().items():
                    mk[m] = mk.get(m, 0) + int(c)
                for b, c in df["bookmaker"].value_counts().items():
                    bk[b] = bk.get(b, 0) + int(c)
            print("==", tag, "files", len(files), "rows", rows)
            print("  cols", cols)
            if tips:
                s = pd.Series(lags)
                print("  tip range", min(tips), max(tips))
                print("  snap-tip min q", [round(x, 1) for x in s.quantile([0, .1, .25, .5, .75, .9, 1]).tolist()])
            if lulags:
                s = pd.Series(lulags)
                print("  snap-lu min q", [round(x, 1) for x in s.quantile([0, .1, .25, .5, .75, .9, .99, 1]).tolist()])
            print("  markets", dict(sorted(mk.items(), key=lambda kv: -kv[1])[:40]))
            print("  books", dict(sorted(bk.items(), key=lambda kv: -kv[1])[:20]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
