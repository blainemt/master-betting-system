#!/usr/bin/env python3
"""Regenerate data/MANIFEST.md: every file under data/ (except _work, _drive) with rows, date range, size."""
import os, glob, datetime as dt, zipfile, pandas as pd, pyarrow.parquet as pq
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
DATECOLS = ['official_date', 'game_date', 'date', 'time', 'close_time']
NOTES = {'games': 'MLB Stats API schedule: probables, final lineups, umpires, weather text, line score', 'box_bat': 'batter box lines', 'box_pit': 'pitcher box lines (pitches, BF, outs, K, appearance order)',
         'statcast': 'Baseball Savant pitch-level, 119 cols', 'weather': 'Open-Meteo hourly per venue (UTC)', 'parks': 'Savant park factors (3-yr rolling)', 'lines': 'closing lines (see lines/COVERAGE.md)',
         'kalshi': 'Kalshi settled MLB markets (public API) and hourly candles', 'features': 'as-of feature store / OOS predictions', 'ref': 'reference files'}
rows = []; tot = 0
for f in sorted(glob.glob(f'{D}/**/*', recursive=True)):
    rel = os.path.relpath(f, ROOT)
    if os.path.isdir(f) or '/_work/' in f or '/_drive/' in f or f.endswith('.md'): continue
    sz = os.path.getsize(f); tot += sz; n = rng = ''
    try:
        if f.endswith('.parquet'):
            pf = pq.ParquetFile(f); n = pf.metadata.num_rows; cols = pf.schema_arrow.names
            dc = next((c for c in DATECOLS if c in cols), None)
            if dc:
                s = pd.read_parquet(f, columns=[dc])[dc].dropna().astype(str); rng = f'{s.min()[:10]} .. {s.max()[:10]}'
        elif f.endswith('.zip'):
            z = zipfile.ZipFile(f); n = len(z.read(z.namelist()[0]).splitlines())
        elif f.endswith('.jsonl') or f.endswith('.csv'):
            n = sum(1 for _ in open(f))
    except Exception as e: n = f'err {e}'
    top = rel.split('/')[1]
    rows.append(f'| `{rel}` | {n if n == "" or isinstance(n, str) else f"{n:,}"} | {rng} | {sz/1e6:.2f} | {NOTES.get(top, "")} |')
md = [f'# MLB data manifest (MLB Specialist), regenerated {dt.datetime.now().strftime("%a %b %d %Y, %I:%M %p")} PT', '',
      'All parquet is zstd. Nothing under data/ is git-tracked. Regenerate with `python3 scripts/write_manifest.py`.', '',
      f'**Total size of listed files: {tot/1e6:.0f} MB.**', '', '| File | Rows | Date range | MB | Notes |', '|---|---:|---|---:|---|'] + rows
extra = os.path.join(D, 'MANIFEST_NOTES.md')
if os.path.exists(extra): md += ['', open(extra).read()]
open(f'{D}/MANIFEST.md', 'w').write('\n'.join(md) + '\n'); print(f'{len(rows)} files, {tot/1e6:.0f} MB')
