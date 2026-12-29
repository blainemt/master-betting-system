#!/usr/bin/env python3
"""Pull Baseball Savant Statcast pitch-level CSV one day at a time -> data/statcast/<season>.parquet (zstd).
Usage: pull_statcast.py 2025 [2026 ...]. Regular + postseason. ~1 req / 2.5 s. Resumable via per-day parts."""
import sys, os, io, time, shutil, datetime as dt
import requests, pandas as pd, pyarrow as pa, pyarrow.parquet as pq

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = os.path.join(ROOT, 'data')
REF = os.path.join(ROOT, 'samples', 'sc.csv')
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (research; mlb_specialist)'
URL = ('https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfBBT=&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones='
       '&hfGT=R%7CF%7CD%7CL%7CW%7C&hfC=&hfSea={y}%7C&hfSit=&player_type=pitcher&hfOuts=&opponent=&pitcher_throws=&batter_stands=&hfSA='
       '&game_date_gt={d}&game_date_lt={d}&hfInfield=&team=&position=&hfOutfield=&hfRO=&home_road=&hfFlag=&hfPull=&metric_1=&hfInn='
       '&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&player_event_sort=h_launch_speed&sort_order=desc&min_abs=0&type=details')

ref = pd.read_csv(REF, nrows=2000, low_memory=False)
COLS = list(ref.columns)
NUM = [c for c in COLS if pd.api.types.is_numeric_dtype(ref[c])]
fields = [pa.field(c, pa.float64() if c in NUM else pa.string()) for c in COLS]
SCHEMA = pa.schema(fields)

def fetch(day, y):
    for i in range(6):
        try:
            r = S.get(URL.format(y=y, d=day), timeout=180)
            if r.status_code == 200: return r.text
            time.sleep(5 * (i + 1))
        except requests.RequestException:
            time.sleep(5 * (i + 1))
    raise RuntimeError(f'failed {day}')

def wait_disk(min_free=5e9, nap=180):
    # Disk dips are usually temporary (other agents' big copies); sleep and retry instead of aborting.
    while shutil.disk_usage(D).free < min_free:
        print('disk < 5 GB free; sleeping', nap, 's', flush=True); time.sleep(nap)

def season(y):
    out = f'{D}/statcast/{y}.parquet'
    if os.path.exists(out): print(y, 'exists'); return
    arch = f'{D}/DRIVE_ARCHIVE.csv'
    if os.path.exists(arch) and f'data/statcast/{y}.parquet' in open(arch).read(): print(y, 'already on Drive'); return
    wait_disk()
    tmp = out + '.part'
    w = pq.ParquetWriter(tmp, SCHEMA, compression='zstd', compression_level=9)
    d = dt.date(y, 3, 15); end = dt.date(y, 11, 15); n = 0; extra = set(); t0 = time.time()
    while d <= end:
        txt = fetch(d.isoformat(), y)
        if len(txt) > 200:
            df = pd.read_csv(io.StringIO(txt), dtype=str, low_memory=False)
            extra |= set(df.columns) - set(COLS)
            df = df.reindex(columns=COLS)
            for c in NUM: df[c] = pd.to_numeric(df[c], errors='coerce')
            w.write_table(pa.Table.from_pandas(df, schema=SCHEMA, preserve_index=False)); n += len(df)
        if d.day == 1: wait_disk(); print(y, d, 'rows', n, round(time.time() - t0), 's', flush=True)
        d += dt.timedelta(days=1); time.sleep(2.5)
    w.close(); os.replace(tmp, out)
    print(y, 'DONE rows', n, 'MB', round(os.path.getsize(out) / 1e6, 1), 'cols not in ref:', sorted(extra), flush=True)

for y in sys.argv[1:]: season(int(y))
