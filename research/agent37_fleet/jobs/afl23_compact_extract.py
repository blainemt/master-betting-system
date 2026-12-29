#!/usr/bin/env python3
"""Lightweight local extraction: compact injury rows + lineups snapshot to parquet (streaming, low RAM)."""
import json, hashlib, re, sqlite3, csv, collections
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import pandas as pd
PT = ZoneInfo('America/Los_Angeles')
CUT = datetime(2026, 12, 27, tzinfo=PT).timestamp()
B = Path('afl23_bundle'); O = Path('afl23_compact')
idx = pd.read_csv(B/'inj_archive/index.csv')
mt = {}
for r in idx.itertuples():
    try: mt[r.sha256] = datetime.strptime(str(r.mtime_pt).replace(' PT','').strip(), '%Y-%m-%d %H:%M:%S').replace(tzinfo=PT).timestamp()
    except Exception: pass
def iso(s):
    if not s: return None
    s = str(s).strip()
    if s.endswith('Z'): s = s[:-1] + '+00:00'
    try:
        d = datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except Exception: return None
reps, rows, seen = [], [], {}
st = collections.Counter()
for sub in ['inj_archive', 'inj_raw_nba', 'inj_raw_nfl']:
    for p in sorted((B/sub).rglob('*.json')):
        if 'receipt' in p.name: continue
        b = p.read_bytes(); h = hashlib.sha256(b).hexdigest()
        if h in seen: st['dup'] += 1; continue
        try: d = json.loads(b)
        except Exception: st['unparsable'] += 1; continue
        seen[h] = 1
        ts = iso(d.get('timestamp')) if isinstance(d, dict) else None
        src = 'payload_timestamp'
        if ts is None and h in mt: ts = mt[h]; src = 'index_mtime_pt'
        if ts is None:
            m = re.search(r'(20\d{6})T(\d{4})Z', p.name)
            if m: ts = datetime.strptime(m.group(1)+m.group(2), '%Y%m%d%H%M').replace(tzinfo=timezone.utc).timestamp(); src = 'filename_utc'
        if ts is None: st['no_ts'] += 1; continue
        if ts >= CUT: st['dropped_ge_dec27_pt'] += 1; continue
        rid = len(reps); n0 = len(rows); sport = None
        is_nfl = ('inj_raw_nfl' == sub) or ('injuries_current' in p.name)
        if isinstance(d, dict) and isinstance(d.get('injuries'), list) and d['injuries'] and isinstance(d['injuries'][0], dict) and 'injuries' in d['injuries'][0]:
            sport = 'NFL' if is_nfl else 'NBA'
            for tm in d['injuries']:
                for it in tm.get('injuries') or []:
                    a = it.get('athlete') or {}
                    rows.append((rid, sport, tm.get('displayName'), None, a.get('displayName'), it.get('status'), it.get('date')))
        elif isinstance(d, dict) and isinstance(d.get('injuries'), list):
            sport = 'NFL'
            for tm in d['injuries']:
                ti = tm.get('team') or {}
                for it in tm.get('injuries') or []:
                    a = it.get('athlete') or {}
                    rows.append((rid, 'NFL', ti.get('displayName'), ti.get('abbreviation'), a.get('displayName'), it.get('status'), it.get('date')))
        else:
            st['unknown'] += 1; continue
        reps.append(dict(rid=rid, ts=ts, ts_src=src, sport=sport, src=sub, file=p.name, n=len(rows)-n0,
                         pt_date=datetime.fromtimestamp(ts, PT).strftime('%Y-%m-%d')))
        st['parsed_'+sub] += 1
        del d, b
R = pd.DataFrame(reps); I = pd.DataFrame(rows, columns=['rid','sport','team_name','team_abbr','player','status','item_date'])
R.to_parquet(O/'injury_reports_compact.parquet', index=False, compression='zstd')
I.to_parquet(O/'injury_rows_compact.parquet', index=False, compression='zstd')
print(dict(st), len(R), len(I), R.groupby('sport').pt_date.agg(['min','max']).to_dict())
c = sqlite3.connect(f"file:{B/'lineups_snapshot.sqlite'}?mode=ro&immutable=1", uri=True)
dfo = pd.read_sql('select snapshot_day,captured_at,teamAbbreviation,updatedAt,name,positionIdentifier,groupIdentifier,categoryIdentifier,injuryStatus,gameTimeDecision from dfo_lines', c)
rw = pd.read_sql('select snapshot_day,captured_at,sport,team,name,minutes from rw_proj_minutes', c)
c.close()
print('lineups', len(dfo), dfo.snapshot_day.max(), len(rw), rw.snapshot_day.max())
dfo = dfo[dfo.snapshot_day.astype(str) <= '2026-12-26']; rw = rw[rw.snapshot_day.astype(str) <= '2026-12-26']
dfo.to_parquet(O/'dfo_lines_compact.parquet', index=False, compression='zstd')
rw.to_parquet(O/'rw_proj_minutes_compact.parquet', index=False, compression='zstd')
