#!/usr/bin/env python3
"""Probe the Odds API event-odds parquet layout (read-only, no database).

Usage: python3 probe_parquet.py <event_odds_dir> <sport>
Prints kinds, file counts, columns, date coverage, bookmakers and markets.
"""
import glob
import os
import sys

import pandas as pd


def main():
    base, sport = sys.argv[1], sys.argv[2]
    sdir = os.path.join(base, "sport=%s" % sport)
    for kind in sorted(os.listdir(sdir)):
        files = sorted(glob.glob(os.path.join(sdir, kind, "**", "*.parquet"), recursive=True))
        print("==", sport, kind, "files", len(files))
        if not files:
            continue
        print("  first", files[0].replace(base, ""))
        print("  last ", files[-1].replace(base, ""))
        df = pd.read_parquet(files[-1])
        print("  cols", list(df.columns))
        print("  rows", len(df))
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(df.head(3).to_string())
        for col in ("bookmaker", "book", "bookmaker_key", "market", "market_key"):
            if col in df.columns:
                print("  ", col, sorted(df[col].dropna().unique().tolist())[:60])


if __name__ == "__main__":
    main()
