#!/usr/bin/env python3
"""Exp 302 availability check (spec: exp302_SPEC_oos_pairs_2g50x.md). Read-only. Refuses to score until gate."""
import glob, os, sys
from collections import defaultdict
import pandas as pd
LOG = '/workspace/master-betting/research/model_continuous/quote_time_log/log'
def main():
    days = defaultdict(lambda: {'PTS': 0, 'AST': 0})
    for f in sorted(glob.glob(os.path.join(LOG, 'snap_*.parquet'))):
        stamp = os.path.basename(f)[5:13]
        if stamp < '20261215':
            continue
        try:
            df = pd.read_parquet(f)
        except Exception:
            continue
        col = 'series' if 'series' in df.columns else next((c for c in df.columns if 'ticker' in c), None)
        if col is None:
            continue
        s = df[col].astype(str)
        days[stamp]['PTS'] += int(s.str.contains('KXNHLPTS').sum())
        days[stamp]['AST'] += int(s.str.contains('KXNHLAST').sum())
    both = sorted(d for d, v in days.items() if v['PTS'] and v['AST'])
    print({'utc_days_scanned': len(days), 'utc_days_with_PTS_and_AST': len(both), 'days': both})
    print('GATE: needs >= 10 held-out slates with >= 3 eligible games and full PTS+AST capture -> REFUSED (scorer not written until capture exists)')
if __name__ == '__main__':
    main()
