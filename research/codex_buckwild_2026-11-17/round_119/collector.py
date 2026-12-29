#!/usr/bin/env python3
"""R119 quote-only forward observer; no order API or settlement access."""
import collections
import datetime as dt
import gzip
import json
import math
import sqlite3
from pathlib import Path

UTC = dt.timezone.utc
REGISTERED = dt.datetime.fromisoformat('2026-11-23T06:51:42+00:00')
START = dt.datetime(2026, 11, 23, 8, tzinfo=UTC)
END = dt.datetime(2026, 12, 22, 8, tzinfo=UTC)
GRADE_AFTER = dt.datetime(2026, 12, 22, 16, tzinfo=UTC)
MARKETS = {'PROP:player_receptions', 'PROP:player_rec_yds', 'PROP:player_rush_yds', 'PROP:player_pass_yds'}
FIELDS = ('league','event_id','start_utc','ticker','kalshi_event','market','player','line','yes_ask','no_ask','yes_ask_size','no_ask_size','fetched_at')
DB = '/workspace/master-betting/data/snapshots.db'
HERE = Path(__file__).resolve().parent

def parse(s):
    t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None: raise ValueError('naive timestamp')
    return t.astimezone(UTC)

def latest(rows, game, start, now):
    """Save latest pregame record per ticker *before* price or depth filtering."""
    grouped = collections.defaultdict(list)
    bad = set()
    for obj in rows:
        r = dict(obj)
        if r.get('market') not in MARKETS or r.get('league') != 'nfl': continue
        tk = r.get('ticker')
        try:
            if not tk or not r.get('kalshi_event') or str(r['event_id']) != game or parse(r['start_utc']) != start:
                raise ValueError('identity')
            t = parse(r['fetched_at'])
        except (ValueError, TypeError, KeyError):
            if tk: bad.add(tk)
            continue
        if REGISTERED <= t <= now and t < start: grouped[tk].append((t,r))
    out=[]
    for tk, candidates in sorted(grouped.items()):
        if tk in bad: continue
        t=max(x[0] for x in candidates)
        same=[x[1] for x in candidates if x[0] == t]
        if len({tuple(x.get(k) for k in FIELDS) for x in same}) != 1:
            bad.add(tk); continue
        out.append({k:same[0].get(k) for k in FIELDS})
    return out, sorted(bad)

def eligible(row, start):
    try:
        t=parse(row['fetched_at']); ya=float(row['yes_ask']); na=float(row['no_ask']); size=float(row['no_ask_size'])
        return (REGISTERED <= t < start and (start-t).total_seconds() <= 21600
                and all(math.isfinite(x) for x in (ya,na,size)) and 0 < ya < 1 and 0 < na < 1 and size > 0
                and any(lo <= na < hi for lo,hi in ((.15,.30),(.30,.45),(.45,.60),(.90,.98))))
    except (TypeError, ValueError, KeyError): return False

def capture(db=DB, directory=HERE/'receipts', now=None):
    now=now or dt.datetime.now(UTC)
    if now >= END: return {'at':now.isoformat(),'status':'WINDOW_CLOSED','games':0}
    c=sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True); c.row_factory=sqlite3.Row
    starts=collections.defaultdict(set)
    for r in c.execute("SELECT DISTINCT event_id,start_utc FROM event_snapshot WHERE league='nfl' AND event_id IS NOT NULL AND start_utc IS NOT NULL"):
        try: st=parse(r['start_utc'])
        except (ValueError,TypeError): continue
        if START <= st < END and now < st <= now+dt.timedelta(hours=6) and str(r['event_id']).isdigit():
            starts[str(r['event_id'])].add(st)
    result={'at':now.isoformat(),'status':'OK','games':len(starts),'receipts':0,'conflicts':[]}
    for game, versions in sorted(starts.items()):
        if len(versions)!=1:
            result['conflicts'].append(game); continue
        st=next(iter(versions))
        rows=c.execute('SELECT '+','.join(FIELDS)+' FROM kalshi_ladder_snapshot WHERE event_id=?',(game,))
        legs,bad=latest(rows,game,st,now)
        obj={'protocol':'R119-LIT-NO','observed_at':now.isoformat(),'game':game,'start_utc':st.isoformat(),'bad_tickers':bad,'quotes':legs}
        directory.mkdir(parents=True, exist_ok=True)
        name=directory/(game+'-'+now.strftime('%Y%m%dT%H%M%S%fZ')+'.json.gz')
        with gzip.open(name,'xt',encoding='utf8') as f: json.dump(obj,f,sort_keys=True,separators=(',',':'),allow_nan=False)
        result['receipts']+=1
    c.close()
    return result

def grade_gate(now=None):
    now=now or dt.datetime.now(UTC)
    if now < GRADE_AFTER: raise RuntimeError('R119 window sealed until 2026-12-22 16:00 UTC; no outcomes accessed')
    # Fail closed until a separately audited completeness and settlement grader exists.
    raise RuntimeError('BLOCKED: independent full-schedule and all-final settlement audit not implemented')

if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['capture']: print(json.dumps(capture(), sort_keys=True))
    elif sys.argv[1:] == ['grade']: grade_gate()
    else: raise SystemExit('usage: collector.py capture|grade')
